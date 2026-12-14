<?php

namespace App\Console\Commands;

use App\Imagine\Search\CompositeScorer;
use App\Imagine\Search\FilterState;
use App\Imagine\Search\QueryBuilder;
use App\Imagine\Search\SearchService;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use PDO;
use RuntimeException;

/**
 * Read-only benchmarking harness for the composite scorer.
 *
 * Reads a JSONL file where each line describes a search query (free-text +
 * filter state mirroring App\Imagine\Search\FilterState's public fields),
 * runs each through QueryBuilder + CompositeScorer against the live corpus,
 * and writes top-N results with per-row score_breakdown to a JSONL output.
 *
 * Lives in #85 as the instrumentation layer for the Phase-style calibration
 * pass that follows (queries hand-labelled with ideal orderings; this command
 * produces the actual orderings; a separate script computes NDCG/MRR).
 *
 * Input schema (one JSON object per line):
 *   {
 *     "id":            string|null,  // label for joining results; falls back to line number
 *     "query":         string|null,  // free-text query (FTS5); null = no free-text
 *     "languages":     array|null,   // any FilterState public field is accepted
 *     "countries":     array|null,
 *     "seniority":     array|null,
 *     "roles_top_level": array|null,
 *     "tech_include":  array|null,
 *     ...
 *   }
 *
 * Output schema (one JSON object per (query, listing) pair):
 *   {
 *     "query_id":   string,
 *     "query_text": string|null,
 *     "filters":    object,
 *     "rank":       int (1-indexed within the query's top-N),
 *     "id":         int (listing id),
 *     "title":      string,
 *     "score":      float,
 *     "breakdown":  object (the CompositeScorer score_breakdown)
 *   }
 *
 * Scope: read-only. Does NOT write to the listings DB. The only filesystem
 * write is the output JSONL file.
 */
class ScorerBenchCommand extends Command
{
    protected $signature = 'imagine:scorer-bench
                            {input : Path to input JSONL (one query per line)}
                            {output : Path to write results JSONL}
                            {--top=50 : Top-N results per query (1..500)}
                            {--percentile= : Recency window percentile (1..99); defaults to config}
                            {--weights= : Optional JSON of weight overrides, e.g. {"freetext":1.0,"recency":0.2}}';

    protected $description = 'Run a list of queries through the composite scorer and dump top-N with score_breakdown (calibration harness for #85).';

    public function handle(): int
    {
        $inputPath = (string) $this->argument('input');
        $outputPath = (string) $this->argument('output');
        $topN = max(1, min(500, (int) $this->option('top')));

        if (! is_file($inputPath)) {
            $this->error("Input file not found: {$inputPath}");

            return 1;
        }

        $percentile = $this->option('percentile') !== null
            ? max(1, min(99, (int) $this->option('percentile')))
            : (int) (config('imagine_defaults.recency_window_percentile') ?? 50);

        /** @var PDO $pdo */
        $pdo = DB::connection()->getPdo();

        $params = SearchService::computeRecencyParams($pdo, $percentile);
        $anchor = $params['anchor'];
        $windowSeconds = $params['window_seconds'];

        $this->info(sprintf(
            'Anchor: %d (%s) | Window: %d sec (~%.1f days, p%d)',
            $anchor,
            gmdate('Y-m-d H:i:s', $anchor),
            $windowSeconds,
            $windowSeconds / 86_400,
            $percentile,
        ));

        // Allow per-run weight overrides via --weights=JSON. Used by the
        // calibration tuning loop (Phase 6 / issue #85 Increment 8) so we
        // can try weight vectors without editing config between runs.
        $weightsOverride = $this->option('weights');
        if ($weightsOverride !== null && trim((string) $weightsOverride) !== '') {
            $decoded = json_decode((string) $weightsOverride, true);
            if (! is_array($decoded)) {
                $this->error('--weights must be valid JSON object');

                return 1;
            }
            $configWeights = config('imagine_defaults.sort_weights', []);
            $merged = array_merge(
                is_array($configWeights) ? $configWeights : [],
                $decoded,
            );
            $scorer = new CompositeScorer(
                weights: $merged,
                recencyAnchorUnixTs: $anchor,
                recencyWindowSeconds: $windowSeconds,
            );
            $this->info('Weights override: '.json_encode($merged));
        } else {
            $scorer = CompositeScorer::fromConfig($anchor, $windowSeconds);
        }
        $queryBuilder = new QueryBuilder;

        $queries = $this->readQueries($inputPath);
        $this->info('Read '.count($queries).' queries from '.$inputPath);

        $outHandle = @fopen($outputPath, 'w');
        if ($outHandle === false) {
            $this->error("Cannot open output file for writing: {$outputPath}");

            return 1;
        }

        $bar = $this->output->createProgressBar(count($queries));
        $bar->start();
        $totalRowsWritten = 0;

        foreach ($queries as $queryIndex => $entry) {
            $queryId = isset($entry['id']) && $entry['id'] !== null
                ? (string) $entry['id']
                : (string) ($queryIndex + 1);
            $state = $this->buildFilterState($entry);

            $built = $queryBuilder->buildSelect($state);
            $sql = $built['sql'].' LIMIT '.$topN;
            $stmt = $pdo->prepare($sql);
            $stmt->execute($built['bindings']);
            $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);

            $scored = $scorer->score($rows, $state);
            usort($scored, fn ($a, $b) => $b['score'] <=> $a['score']);

            $filtersForOutput = array_diff_key($entry, ['id' => true, 'query' => true]);

            foreach ($scored as $rank0 => $row) {
                $out = [
                    'query_id' => $queryId,
                    'query_text' => $entry['query'] ?? null,
                    'filters' => (object) $filtersForOutput,
                    'rank' => $rank0 + 1,
                    'id' => isset($row['id']) ? (int) $row['id'] : null,
                    'title' => $row['title'] ?? null,
                    'score' => isset($row['score']) ? (float) $row['score'] : null,
                    'breakdown' => $row['score_breakdown'] ?? new \stdClass,
                ];
                fwrite($outHandle, json_encode($out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)."\n");
                $totalRowsWritten++;
            }

            $bar->advance();
        }

        $bar->finish();
        fclose($outHandle);
        $this->newLine(2);
        $this->info(sprintf(
            'Wrote %d rows across %d queries to %s',
            $totalRowsWritten,
            count($queries),
            $outputPath,
        ));

        return 0;
    }

    /**
     * @return list<array<string, mixed>>
     */
    private function readQueries(string $path): array
    {
        $contents = file_get_contents($path);
        if ($contents === false) {
            throw new RuntimeException("Cannot read input file: {$path}");
        }
        $out = [];
        foreach (explode("\n", $contents) as $lineNum => $line) {
            $trimmed = trim($line);
            if ($trimmed === '' || str_starts_with($trimmed, '#')) {
                continue;
            }
            $entry = json_decode($trimmed, true);
            if (! is_array($entry)) {
                throw new RuntimeException('Invalid JSON at line '.($lineNum + 1)." of {$path}");
            }
            $out[] = $entry;
        }

        return $out;
    }

    /**
     * Build a FilterState from a query-entry array. Only fields present in
     * the entry are passed; FilterState's defaults handle the rest.
     *
     * @param  array<string, mixed>  $entry
     */
    private function buildFilterState(array $entry): FilterState
    {
        $allowed = [
            'query', 'countries', 'country_radius', 'languages', 'years_max',
            'roles_top_level', 'tech_include', 'tech_exclude', 'seniority',
            'work_mode_buckets', 'salary_min_cents', 'salary_currency',
            'salary_period', 'include_without_salary_data', 'equity_only',
            'industries', 'companies', 'company_types', 'imagine_top_choice_only',
            'posted_after_unix_ts', 't19_apply_gate_open_only',
            't19_sponsoring_only', 't19_relocation_provided_only', 'explicit',
        ];
        $args = [];
        foreach ($allowed as $key) {
            if (array_key_exists($key, $entry)) {
                $args[$key] = $entry[$key];
            }
        }

        return new FilterState(...$args);
    }
}
