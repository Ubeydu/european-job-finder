# European Job Finder

European Job Finder is a personal job search tool built on a snapshot of a public job board that runs on the Getro platform. It narrows roughly 47,000 listings to the 32 countries of the EU, the EEA, Switzerland and the UK. It then reads every description and pulls out what the board's own filters can't see: which languages a job requires, how many years of experience it asks for, the tech stack, the role, near-duplicate postings, and whether it mentions visa sponsorship or relocation.

The full story is in the write-up: https://ubeyd.dev/the-job-finder-that-reads-every-listing

## Working with an undocumented API

The board publishes no API documentation. I found its search endpoint by watching the browser's network requests, then confirmed each behaviour with `curl` before building on it:

- The endpoint returns HTTP 406 unless the request sends `Accept: application/json`.
- It caps `hitsPerPage` at 20 without any error, whatever value you send.
- Pages start at 0. An early crawler started at 1 and silently missed the 20 newest jobs on every run until I traced it.
- An unknown filter key is ignored rather than rejected, so a typo returns the full unfiltered count. I check every new filter against a baseline count before trusting it.

The crawlers in `research/` retry with backoff and resume where they stopped. The full crawl fetched about 22,500 job pages across several sessions with no lost records. Sections 2 and 2.5 of `docs/findings.md` record the API's behaviour in full.

## The pipeline: heuristics first, a language model where they fall short

Most signals come from deterministic rules alone. Only sponsorship, relocation and residency requirements also use an open-weight language model, for the cases the keywords leave open. Language requirements come from `langdetect` plus a keyword pass covering 21 languages. Years of experience come from a regex extractor with vocabulary for 11 languages. The tech stack comes from a curated vocabulary with guards against common-word false positives. Roles come from title keywords. I tested local models on the titles the keywords miss, and the best one got the exact role right 48% of the time, so those titles stay unlabelled. Duplicates are found with content hashing plus MinHash. Sponsorship, relocation and residency requirements come from a keyword layer with a local Gemma 4 12B fallback.

## Measuring a model before trusting it

The extractors are scored against labelled postings, some labelled by me and some by language models. Keeping test examples apart from the ones used for tuning matters: one prompt scored 43% on the examples it was tuned on and 26% on fresh ones, and only the second number described real use.

- A local Gemma 4 12B replaced a cloud model for the sponsorship and relocation signals. On 231 test postings labelled by Claude and Codex, it matched the cloud model's recall (100% on all three axes) and disagreed with the labels once, against the cloud model's five. The keyword rules were written from the same postings and catch nearly all the positive cases, so this shows that the local model was a safe replacement and not that it finds them by itself.
- A newer MLX build of the same model gave identical answers but ran 3.6 times slower on my machine, so I kept the existing build.
- I treat a wrong answer as a bug with a cause, not a one-off. When the tech-stack extractor read cooks as users of the Chef tool and the verb "react" as React, I fixed each failure pattern at its source, which removed 366 false tags across nine terms.

The reports behind these numbers are in `docs/investigation/`.

## Search: SQLite FTS5 with blended ranking

Search runs entirely in SQLite. Structured filters (country, city radius, seniority, language, tech include and exclude, role, salary) narrow the candidate set in SQL. Free text then goes through two FTS5 indexes: a `trigram` index that catches German compound words such as "Postbote", and a `unicode61` index that matches whole words and keeps "Git" from matching "digital". Word-bounded hits rank above substring hits. A composite scorer orders the results; calibrating its weights against labelled queries raised NDCG@10 from 0.690 to 0.848, and it held at 0.827 on queries kept out of tuning. `docs/search-architecture.md` covers the design.

## The front end

The app is Laravel 13 with Inertia and Vue 3, tested with Pest. It renders results as cards, collapses near-duplicate postings into one card that says what varies across them, and keeps all filter state in the URL so any search can be bookmarked or shared. A detail page sanitizes the scraped description HTML before showing it.

## How it was built

I built this alone, working with Claude Code as my AI coding agent. The agent wrote much of the code. The design, the verification of each result and the written record were my part: every decision and finding is written down with the evidence behind it, and the work was tracked as issues and pull requests in the private repository, whose numbers appear throughout the docs. `docs/design-principles.md` explains the reasoning and `docs/findings.md` holds what was learned.

The repository has four parts:

- `research/` holds stdlib-only Python scripts that crawl the board and the exploratory analysis behind each design decision.
- `pipeline/` holds the derived-signal pipeline, in Python with its own virtualenv.
- `web/` is the app.
- `docs/` holds the principles, findings and investigation reports.

## Running it locally

You need PHP 8.3 or newer, Composer and Node.

```bash
cd web
composer install
npm ci
cp .env.example .env
php artisan key:generate
touch database/database.sqlite
php artisan migrate
composer run dev
```

The test suite runs without the data:

```bash
cd web
./vendor/bin/pest
```

Tests that need the real corpus skip themselves when it is absent.

## The data is not included

This repository does not contain the scraped job listings, the SQLite database built from them, or the labelled samples that quote job descriptions. Without the data, the app starts and shows its empty state. `bin/refresh.sh` rebuilds the database from a fresh crawl (see `docs/refresh.md`), but it fetches tens of thousands of pages from a third-party site and runs local models for many hours, so it is not something to run casually.

Some documents still link to the removed data files and labelled samples, so a few of those links lead nowhere.

## Status

Development continues in a private repository. This is a snapshot.

All rights reserved. Published for review only.
