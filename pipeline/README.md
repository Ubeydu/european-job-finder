# pipeline/

Production-shaped Python module for derived-data analysis. Houses code that uses
third-party dependencies (language detection, Ollama HTTP client, etc.).

For exploration scripts that need only the Python stdlib, see `research/` instead.

## Setup

    cd pipeline
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt

## Why this exists

`research/` is stdlib-only, no virtualenv (per project convention). The descriptive-
analytics work (per `docs/analysis-plan.md`) needs third-party libs. `pipeline/` is
where those live, with their dependencies isolated in a venv.

See `docs/design-principles.md` and `docs/analysis-plan.md` for context.
