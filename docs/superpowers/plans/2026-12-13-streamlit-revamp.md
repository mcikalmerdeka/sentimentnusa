# SentimentNusa Streamlit Revamp — Implementation Plan

> **For agentic workers:** Executed natively in the revamp session. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Replace the Gradio app with a polished Streamlit workspace, harden the scraping/analysis workflow, and deploy cleanly on Streamlit Community Cloud.

**Architecture:** Domain logic lives in `sentimentnusa/`; `streamlit_app.py` is the composition root; `app_pages/` contains thin `st.navigation` wrappers. Session-only run history, per-visitor Apify token, CPU-only torch.

**Tech Stack:** Python 3.14, Streamlit 1.68, pandas 3, transformers 5, torch 2.11 CPU, apify-client 2, wordcloud, openpyxl, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-13-streamlit-revamp-design.md`

## Global Constraints

- Streamlit Community Cloud free tier; main file `streamlit_app.py`.
- No Hugging Face Spaces files or workflows.
- No server-side scraping token; token is per-visitor, session-only.
- Max 5 inputs per run; comment platforms limit 5–500; X limit 20–500.
- No custom CSS; native Streamlit theme only.
- No `print`; module loggers only.
- No token, raw comment text, or URL query strings in logs.
- CPU-only torch resolved through `[tool.uv.sources]`.
- Exports are in-memory bytes; no temp files.
- Ruff and pytest must pass.

## Review Focus

1. A blank/whitespace input must not call Apify or consume credit.
2. A valid token with an actor that returns zero usable items must show a clear empty-data message, not a fake dashboard.
3. An invalid token must fail before the model loads.
4. A model-load failure must not label every comment `neutral`.
5. A deleted active run must leave a valid active state (newest remaining or none).

---

### Task 1: Project configuration and dependencies

**Files:** `pyproject.toml`, `.streamlit/config.toml`, `.gitignore`
- Add `pytest`, `ruff` dev group; remove unused direct dependencies; add CPU torch index; add pytest/ruff config; add Streamlit theme; ignore `.streamlit/secrets.toml`.

### Task 2: Contracts and configuration

**Files:** `sentimentnusa/__init__.py`, `config.py`, `models.py`
- `PlatformSpec`, `AnalysisRequest`, `RunSummary`, `AnalysisRun`, `PipelineEvent`.
- Platform specs, paths, limits, sentiment tokens, secret lookup, environment setup.
- Tests for summary math and platform boundaries.

### Task 3: Scraper and input validation

**Files:** `sentimentnusa/scraper.py`
- Parse/canonicalize inputs, validate domains and limits, preflight token, build per-platform actor inputs, run actor, check status, return raw items, surface error items.
- Tests with a fake Apify client; blank input and invalid token cases.

### Task 4: Normalization and preprocessing

**Files:** `sentimentnusa/normalize.py`, `preprocess.py`
- Per-platform field mapping to curated DataFrame; warnings for error items.
- Cleaning, repeated-character collapse, slang normalization, dedupe, metadata preservation.
- Tests for all four platform shapes.

### Task 5: Analyzer and runtime

**Files:** `sentimentnusa/analyzer.py`, `runtime.py`
- Lazy HF pipeline, injected classifier for tests, batch inference, confidence, label normalization, load failure.
- Cached Streamlit resource; import transformers only inside the resource.
- Tests with fake classifiers.

### Task 6: Pipeline, sample, exports

**Files:** `sentimentnusa/pipeline.py`, `sample.py`, `exports.py`
- Generator pipeline with stage events; sample path; summary construction.
- Excel/CSV/JSON bytes.
- Tests for events, failure propagation, sample, export round-trips.

### Task 7: Session and shared UI

**Files:** `sentimentnusa/session.py`, `ui.py`, `visuals.py`
- Run CRUD, active repair, cap, reset; badge/metric/run-row helpers; chart data; lazy word clouds.
- Tests for session semantics.

### Task 8: Views and entry point

**Files:** `streamlit_app.py`, `app_pages/analyze.py`, `app_pages/workflow.py`, `sentimentnusa/views/analyze.py`, `views/workflow.py`
- Sidebar history/reset; analyze form; progress; dashboard tabs; filters; downloads; workflow page.
- AppTest smoke tests with a fake pipeline.

### Task 9: Remove old app and dead code

**Files:** delete `app.py`, `src/`, stale `requirements.txt`; update docs.
- Verify no imports remain; run ruff.

### Task 10: Live verification and docs

- Run sample AppTest and manual Streamlit boot.
- Run `scripts/live_tiktok_smoke.py` once with 5 comments.
- Update README and `docs/ARCHITECTURE.md`.

## Acceptance

Spec §13. Final gates: `uv run ruff check .`, `uv run pytest -q`, app boot, sample run, live TikTok 5-comment run.

## Execution Notes

- 54 automated tests pass; ruff is clean.
- AppTest covers entrypoint boot, workflow page, sample dashboard, sidebar history, delete, missing-token guidance, and page wrappers.
- Live TikTok smoke run completed with exactly 5 comments: 4 negative, 1 neutral, 0.92 mean confidence, 45.6 s. Approximate cost: $0.03.
- The manual Streamlit UI pass is left to the owner; no browser automation was used.
- Whole-branch review follow-up: literal comment search, formula-safe spreadsheet exports,
  Facebook post-identity query preservation, per-keyword X limit copy, word-cloud empty
  buckets, a cold-start model-loading status, sample raw JSON, and Python-version docs.
  Regression tests were added for each behavior.
