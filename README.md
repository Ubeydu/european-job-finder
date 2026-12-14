# European Job Finder

European Job Finder is a personal job search tool built on a snapshot of a public job board that runs on the Getro platform. It narrows roughly 47,000 listings to the 32 countries of the EU, the EEA, Switzerland and the UK. It then reads every description and pulls out what the board's own filters can't see: which languages a job requires, how many years of experience it asks for, the tech stack, the role, near-duplicate postings, and whether it mentions visa sponsorship or relocation.

The full story of how it was built is in the write-up: https://ubeyd.dev/the-job-finder-that-reads-every-listing

## How it is put together

The repository has four parts:

- `research/` holds stdlib-only Python scripts that crawl the board's search API and per-job pages, plus the exploratory analysis behind each design decision.
- `pipeline/` holds the derived-signal pipeline, in Python with its own virtualenv.
- `web/` is the app: Laravel 13, Inertia, Vue 3 and Tailwind, tested with Pest.
- `docs/` holds the design principles, findings and investigation reports. Start with `docs/design-principles.md` and `docs/findings.md`.

### The pipeline: heuristics first, local models for the rest

Each signal uses deterministic heuristics for the clear cases and a local open-weight model, run through Ollama, for the ambiguous remainder. Language requirements come from `langdetect` plus a multilingual keyword pass covering 21 languages. Years of experience come from a regex extractor with per-language vocabulary in 11 languages. The tech stack comes from a curated vocabulary with proximity guards against common-word false positives. Roles come from title keywords first, with a local model for titles the keywords miss. Duplicates are found with content hashing plus MinHash. Sponsorship, relocation and residency requirements come from a keyword layer with a local Gemma 4 12B fallback.

Every signal was calibrated against hand-labelled samples and then measured on a separate held-out set, so the reported precision and recall are honest numbers rather than tuning artifacts. The reports are under `docs/investigation/`.

### Search: SQLite FTS5 with blended ranking

Search runs entirely in SQLite. Structured filters (country, city radius, seniority, language, tech include and exclude, role, salary) narrow the candidate set in SQL. Free text then goes through two FTS5 indexes: a `trigram` index that catches German compound words such as "Postbote", and a `unicode61` index that matches whole words and keeps "Git" from matching "digital". Word-bounded hits rank above substring hits. A composite scorer, with weights calibrated against labelled queries using NDCG@10, orders the results. `docs/search-architecture.md` covers the design.

### The front end

The Laravel and Vue front end renders the results as cards, collapses near-duplicate postings into one card that says what varies across them, and keeps all filter state in the URL. A detail page sanitizes the scraped description HTML before showing it.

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

This repository does not contain the scraped job listings, the SQLite database built from them, or the hand-labelled samples that quote job descriptions. Without the data, the app starts and shows its empty state. `bin/refresh.sh` rebuilds the database from a fresh crawl (see `docs/refresh.md`), but it fetches tens of thousands of pages from a third-party site and runs local models for many hours, so it is not something to run casually.

Some documents still link to the removed data files and labelled samples, so a few of those links lead nowhere.

## Status

Development continues in a private repository. This is a snapshot.

All rights reserved. Published for review only.
