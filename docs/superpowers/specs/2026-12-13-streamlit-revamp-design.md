# SentimentNusa Streamlit Revamp — Design Spec

**Date:** 2026-12-13
**Status:** Approved and implemented (2026-12-13)
**Owner:** SentimentNusa
**Target:** Local development + Streamlit Community Cloud free tier

---

## 1. Context

SentimentNusa is an Indonesian social-media sentiment analysis tool. The
current code is a Gradio app (`app.py`) backed by a `src/` package. The UI,
deployment target, and several parts of the workflow are outdated:

- Gradio is the UI and Hugging Face Spaces is the assumed deployment target.
- The scraper swallows failures and returns an empty list, so the UI cannot
  distinguish "no comments" from "actor failed".
- `SentimentAnalyzer` silently returns `neutral` when the model fails to load.
- Raw-data persistence exists only as an uncalled private method.
- Comment metadata (author, likes, timestamp, URL) is discarded before display.
- Several helpers, chart functions, imports, and dependencies are unused.
- The X actor enforces a minimum of 20 results, but the UI allows 10.
- `uv.lock` resolves the CUDA build of PyTorch on Linux; Streamlit Community
  Cloud has a 2.7 GB memory ceiling and would install unnecessary CUDA
  libraries.

The revamp replaces the UI, restructures the application, hardens the
workflow, and prepares a clean Streamlit Community Cloud deployment.

## 2. Goals

1. Ship a polished Streamlit application using native Streamlit theming and
   components, not brittle custom CSS.
2. Keep the existing domain capabilities: TikTok, Instagram, Facebook, and X
   scraping via Apify; Indonesian text preprocessing; Indonesian RoBERTa
   sentiment analysis; word clouds; Excel/CSV/JSON export.
3. Support a token-free sample analysis so visitors can evaluate the app
   without an Apify account.
4. Keep multiple analyses per browser session, with a sidebar history that can
   reopen and delete runs.
5. Surface richer results: author, timestamp, likes, comment URL, sentiment
   confidence, and per-run warnings.
6. Fail loudly and actionably for invalid tokens, actor failures, empty
   datasets, and model-load failures.
7. Remove dead code, unused imports, and unused dependencies.
8. Deploy on Streamlit Community Cloud with a CPU-only PyTorch install and a
   predictable cold-start story.

## 3. Non-Goals

- No LLM-generated summaries, chat interface, or RAG layer.
- No authentication, multi-tenancy, or shared team workspace.
- No database or persistent archive of analyses.
- No Hugging Face Spaces files, workflows, or deployment instructions.
- No custom model training or fine-tuning.
- No custom frontend build, React, or JavaScript components.

## 4. Decisions

| Decision | Choice | Rationale |
|---|---|---|
| App framework | Streamlit 1.68+ | Native fit for a data app, Community Cloud support, reference app pattern. |
| Deployment | Streamlit Community Cloud | User's chosen target; free tier. |
| Scraping token | Per-visitor input, session-only | A public app must not spend the owner's Apify credits. |
| Sample demo | Runs the real model on bundled sample comments | Demonstrates the actual pipeline without Apify cost. |
| History | `st.session_state`, in-memory | Works on ephemeral Community Cloud; no write path or cleanup job. |
| Package layout | `sentimentnusa/` domain package | Clear boundaries and testability; avoids generic `src/`. |
| Pages | Analyze + How it works | Two focused pages; no empty placeholder pages. |
| Charts | Native Streamlit charts | Theme-aware and maintainable; no seaborn/matplotlib UI code. |
| Word clouds | `wordcloud` library, rendered as images | Needed for the product; generated lazily. |
| Exports | In-memory bytes via `st.download_button` | No temp files or disk assumptions. |
| PyTorch | CPU-only index via `[tool.uv.sources]` | Fits Community Cloud memory; avoids CUDA packages on Linux. |
| Token storage | Never in run records or logs | Privacy and least privilege. |

## 5. Architecture

### 5.1 File layout

```text
streamlit_app.py                 # composition root
app_pages/
  analyze.py                     # thin wrapper -> sentimentnusa.views.analyze
  workflow.py                    # thin wrapper -> sentimentnusa.views.workflow
sentimentnusa/
  __init__.py                    # package marker only; no heavy imports
  config.py                      # paths, env, platform specs, theme/sentiment tokens
  models.py                      # dataclasses and typed contracts
  scraper.py                     # Apify client, input building, actor execution
  normalize.py                   # raw items -> curated DataFrame
  preprocess.py                  # Indonesian cleaning and slang normalization
  analyzer.py                    # RoBERTa pipeline wrapper and predictions
  pipeline.py                    # orchestration and progress events
  sample.py                      # bundled sample comments and sample request
  session.py                     # session-state keys and run CRUD
  exports.py                     # Excel/CSV/JSON byte builders
  runtime.py                     # cached Streamlit resources (model)
  visuals.py                     # chart data and lazy word-cloud images
  ui.py                          # shared presentation helpers
  views/
    __init__.py
    analyze.py                   # Analyze page
    workflow.py                  # How it works page
tests/
  conftest.py
  fakes.py
  test_*.py
  pages/
    analyze_app.py
    workflow_app.py
.streamlit/
  config.toml
  secrets.toml.example
```

The old Gradio `app.py`, `src/`, and the stale `requirements.txt` are removed
after the new app passes its gates.

### 5.2 Component responsibilities

- **`config.py`** — Sets `HF_HOME`, `HF_HUB_CACHE`, `TOKENIZERS_PARALLELISM`,
  and `MPLBACKEND` before heavy imports. Owns paths, default limits, platform
  specs, and optional secret lookup. No Streamlit imports.
- **`models.py`** — Frozen dataclasses: `PlatformSpec`, `AnalysisRequest`,
  `RunSummary`, `AnalysisRun`, `PipelineEvent`, `SentimentPrediction`.
  No pandas mutation logic beyond typed fields.
- **`scraper.py`** — Parses inputs, validates URLs/domains, performs a free
  token preflight, builds per-platform actor input, runs the actor, checks
  status, and returns raw items. Raises typed errors.
- **`normalize.py`** — Maps heterogeneous actor output to a stable DataFrame:
  `text`, `clean_text`, `sentiment`, `confidence`, `platform`, `author`,
  `created_at`, `likes`, `url`, `comment_id`. Filters actor error items into
  warnings.
- **`preprocess.py`** — Lowercases, removes URLs/mentions/hashtag symbols,
  strips non-letters, collapses 3+ repeated characters, and applies the
  Indonesian slang dictionary. Keeps all metadata columns.
- **`analyzer.py`** — Loads the Hugging Face pipeline lazily, accepts an
  injected classifier for tests, runs batch inference with truncation, returns
  `(label, score)` predictions, and normalizes labels to
  `positive`/`negative`/`neutral`.
- **`pipeline.py`** — Validates the request, scrapes, normalizes, preprocesses,
  analyzes, summarizes, and yields `PipelineEvent`s ending with the completed
  `AnalysisRun`. Also provides the token-free sample pipeline.
- **`session.py`** — Session keys, defaults, run CRUD, active-run repair,
  title ordering, run cap, and reset. No UI calls.
- **`exports.py`** — Builds Excel (results + summary sheet), CSV, and raw JSON
  bytes. Pure functions.
- **`runtime.py`** — `@st.cache_resource` for the sentiment analyzer; the only
  module that couples Streamlit caching to the model.
- **`visuals.py`** — Builds chart-ready DataFrames and word-cloud images.
  Imports `wordcloud` lazily so app boot stays fast.
- **`ui.py`** — Header badges, metric cards, run rows, sentiment formatting,
  and error rendering. No business logic.
- **`views/analyze.py`** — Owns the form, run execution, progress status,
  active dashboard, filters, and downloads.
- **`views/workflow.py`** — Static explanation of the pipeline, model, input
  formats, costs, privacy, and limitations.
- **`streamlit_app.py`** — Page config, logging, session init, sidebar, and
  `st.navigation`.

### 5.3 Import and startup order

1. `streamlit_app.py` imports `sentimentnusa.config` first. `config.py` sets
   Hugging Face and matplotlib environment variables at module import, before
   any transformers/matplotlib import.
2. `views.analyze` imports `pipeline`, but `pipeline` does not import
   `transformers`; `runtime.get_analyzer()` is the only path to the analyzer and
   it imports `analyzer`/`transformers` inside the cached function.
3. `analyzer.py` also imports `config` before importing transformers, so any
   direct test import preserves the same environment.
4. `visuals` imports `wordcloud` only inside functions.

This keeps the initial app render fast and avoids downloading the model just to
show the empty state.

## 6. Data Model

### 6.1 Platform specs

```python
PlatformSpec(
    key="tiktok",
    label="TikTok",
    input_kind="urls",
    actor_env="APIFY_TIKTOK_ACTOR",
    default_actor="BDec00yAmCm1QbMEI",
    min_results=5,
    supports_replies=True,
    placeholder="https://www.tiktok.com/@user/video/123",
)
```

Platforms: `tiktok`, `instagram`, `facebook`, `x`.

- `x` uses `input_kind="keywords"` and `min_results=20`.
- `x` uses the `Latest`/`Top` query type and Indonesian language filter.
- `supports_replies` is true for TikTok/Instagram/Facebook; X has no reply
  toggle.

### 6.2 Request and run

```python
AnalysisRequest(
    platform: str,
    inputs: tuple[str, ...],
    limit: int,
    include_replies: bool,
    x_query_type: str,
    is_sample: bool = False,
)

AnalysisRun(
    id: str,
    title: str,
    platform: str,
    source_label: str,
    requested: int,
    df: pd.DataFrame,
    raw_items: tuple[dict, ...],
    summary: RunSummary,
    warnings: tuple[str, ...],
    parameters: dict,
    created_at: str,
    updated_at: str,
    duration_ms: int,
    is_sample: bool,
)
```

`RunSummary` contains `total`, `counts` (all three labels, including zeros),
`percentages`, `dominant`, and `mean_confidence`.

### 6.3 Curated DataFrame schema

| Column | Type | Notes |
|---|---|---|
| `text` | string | Original comment/tweet text. |
| `clean_text` | string | Model input after preprocessing. |
| `sentiment` | string | `positive`, `neutral`, or `negative`. |
| `confidence` | float | Model score in `[0, 1]`. |
| `platform` | string | Platform key. |
| `author` | string | Username/display name or `"—"`. |
| `created_at` | datetime/string | Parsed UTC timestamp when available. |
| `likes` | int | Engagement count; `0` when unavailable. |
| `url` | string | Comment/post permalink when available. |
| `comment_id` | string | Platform ID when available. |

Raw actor output is kept separately in `raw_items` for JSON export. It is not
displayed as a wide, mostly-empty DataFrame.

### 6.4 Session state keys

| Key | Type | Purpose |
|---|---|---|
| `runs` | `dict[str, AnalysisRun]` | All completed runs in the session. |
| `active_run_id` | `str \| None` | Currently displayed run. |
| `apify_token` | `str` | Per-visitor token; never copied into a run. |
| `comments_limit` | `int` | Last-used result limit. |
| `include_replies` | `bool` | Last-used reply toggle. |
| `platform` | `str` | Last-used platform. |
| `x_query_type` | `str` | `Latest` or `Top`. |
| `pending_sample` | `bool` | One-shot sample-run trigger. |

Rules:

- `init_state()` applies defaults with `setdefault` and repairs a missing
  active run.
- `add_run()` inserts the run, makes it active, updates timestamps, and evicts
  the oldest run when the cap (20) is exceeded.
- `delete_run()` selects the newest remaining run or clears the active id.
- `reset_session()` clears all keys and reinitializes defaults. The token is
  cleared.
- Sidebar ordering is by `updated_at` descending.

## 7. Workflow

### 7.1 Live analysis

```text
User submits form
  -> validate token (free Apify user lookup)
  -> validate inputs (count, URL domains, platform rules)
  -> build actor input
  -> actor.call(); check run status
  -> fetch dataset items; surface actor error items as warnings
  -> normalize to curated DataFrame
  -> preprocess clean_text; drop empty/duplicate rows
  -> load cached analyzer if needed
  -> batch sentiment inference
  -> summarize and build AnalysisRun
  -> store in session; rerun to render dashboard
```

`pipeline.run_analysis()` is a generator of `PipelineEvent`s:

```python
PipelineEvent(stage="scrape", message="Scraping TikTok comments…", fraction=0.15)
```

The view consumes events inside `st.status`, updating the label as stages
complete. The final event carries the `AnalysisRun`. Expected failures raise
typed exceptions; the view renders a short message and an optional debug
expander.

### 7.2 Sample analysis

- Uses 25 bundled Indonesian comments covering positive, negative, and neutral
  language.
- Skips scraping and token validation.
- Uses the same preprocessing, analyzer, summary, and dashboard path.
- Title: `Sample · 25 comments`; platform badge: `Sample`.

### 7.3 Input rules

- Split on newlines and commas; trim; deduplicate.
- Maximum 5 inputs per run.
- TikTok/Instagram/Facebook: each input must contain the expected domain.
  Canonicalize to scheme + netloc + path to strip tracking query strings.
- X: each input is a search query; no URL validation.
- Result limit:
  - TikTok, Instagram, Facebook: 5–500, step 5, default 10.
  - X: 20–500, step 10, default 20.
- Replies toggle maps to:
  - TikTok: `maxRepliesPerComment = 1`
  - Instagram: `includeNestedComments = True`
  - Facebook: `includeNestedComments = True`
- Caption states that Apify bills per result and links to actor pricing.

## 8. UI Specification

### 8.1 Theme

Native Streamlit theme in `.streamlit/config.toml`:

- Primary: deep violet derived from the logo.
- Light background: warm off-white; secondary surface: light sand.
- Dark background: near-black violet; secondary surface: muted violet-gray.
- Success/negative/neutral tokens: accessible green, red, gray-blue.
- Chart palette: violet, amber, teal, green, red.
- Fonts: Plus Jakarta Sans for body and headings; JetBrains Mono for code.
- Rounded corners (8–10 px), visible widget/sidebar borders.
- No custom CSS file.

### 8.2 Shell

- `st.set_page_config(page_title="SentimentNusa", page_icon="🎭", layout="wide")`.
- Top navigation: **Analyze** (`:material/analytics:`) and **How it works**
  (`:material/route:`).
- Sidebar:
  - Logo (`assets/SentimentNusa.png`, width ~220).
  - **New analysis** primary button.
  - **Recent analyses** list: title button (primary when active) + delete icon.
  - Caption: "Runs are in-memory and reset on refresh."
  - **Reset session** button opening a confirmation dialog.
- Header badges on Analyze: model label, run count, active platform/mode.

### 8.3 Analyze page

Empty state:

- Title and one-sentence value proposition.
- Three short bullets: scrape, clean, score.
- **Try sample data** primary/secondary button.
- Token-free note.

Input form inside a bordered container (expander labeled "Run another
analysis" when a run is active):

- Platform segmented control.
- Text area with platform-specific label and placeholder.
- Result limit slider.
- Replies toggle (hidden for X).
- X query type segmented control (only for X).
- Apify token password input with help link and "stays in this session" note.
- Submit button: `Analyze comments`.

Dashboard:

- Run title + badges: platform, `Live`/`Sample`, comment count, duration.
- KPI cards: Total comments, Positive, Negative, Neutral. Each sentiment card
  shows count and percentage.
- Sentiment distribution chart (horizontal bars, native Streamlit).
- Tabs:
  - **Overview**: chart, dominant sentiment callout, mean confidence.
  - **Comments**: sentiment filter, search, minimum-confidence slider, table
    with text, sentiment, confidence, author, timestamp, likes, URL.
  - **Word clouds**: positive/negative/neutral images side by side; helpful
    empty message when a sentiment has no words.
- Downloads row: Excel, CSV, raw JSON. Each uses `st.download_button` with
  in-memory bytes and a run-specific key.

### 8.4 How it works page

- Pipeline diagram (Mermaid or a simple stage list).
- Supported platforms and input formats table.
- Model card: `w11wo/indonesian-roberta-base-sentiment-classifier`, CPU
  inference, truncation, confidence caveat.
- Cost and privacy notes.
- Limitations: public comments only, no login-walled content, model bias,
  session-only history, cold-start model download.

## 9. Error Handling and Security

### 9.1 Typed errors

- `ConfigurationError` — missing token, invalid input, unsupported platform.
- `ScraperError` — actor failure, dataset unavailable, no usable items.
- `ModelLoadError` — transformer/model download failure.
- `AnalysisError` — unexpected pipeline failure.

The view catches `ConfigurationError`/`ScraperError`/`ModelLoadError` and shows
`st.error` with a concrete next step. Unexpected exceptions log with
`logger.exception` and show a generic message; technical details go into an
expander only when `SENTIMENTNUSA_DEBUG=1`.

### 9.2 Security rules

- Token input is a password field and is never logged, exported, or stored in
  `AnalysisRun`.
- No server-side scraping token is read by the app.
- URL validation prevents accidentally sending arbitrary domains to actors.
- No stack traces in the default UI.
- `.streamlit/secrets.toml` stays gitignored.
- Optional `HF_TOKEN` is read from environment or `st.secrets` only to reduce
  model-download rate limits; it is never displayed.

### 9.3 Logging

- Module-level loggers; no `print`.
- Log unexpected exceptions with context (platform, input count, stage).
- Do not log tokens, full URLs with query strings, or raw comment text.

## 10. Deployment

### 10.1 Streamlit Community Cloud

- Main file: `streamlit_app.py`.
- Python: 3.14 (fall back to 3.13 if a platform package lacks wheels).
- Dependency source: `uv.lock` + `pyproject.toml`, with a CPU-only torch
  source:
  ```toml
  [[tool.uv.index]]
  name = "pytorch-cpu"
  url = "https://download.pytorch.org/whl/cpu"
  explicit = true

  [tool.uv.sources]
  torch = { index = "pytorch-cpu" }
  ```
- `.streamlit/config.toml` committed; `.streamlit/secrets.toml` ignored.
- `.streamlit/secrets.toml.example` documents optional `HF_TOKEN` only.
- No `packages.txt` requirement.

### 10.2 Cold start

- The model is downloaded on the first analysis, not at app boot.
- `@st.cache_resource` keeps it in memory for the session.
- The UI shows "Loading the Indonesian sentiment model (first run only)…"
  while the model loads.
- README explains the first-run delay and approximate model size.

## 11. Testing Strategy

### 11.1 Unit

- `scraper`: input parsing, URL canonicalization/validation, per-platform run
  input, token preflight, actor failure, error items.
- `normalize`: all four platform mappings, missing fields, numeric coercion,
  nested X author, error items.
- `preprocess`: URL/mention removal, repeated characters, slang mapping,
  metadata preservation, deduplication, empty rows.
- `analyzer`: injected fake classifier, label normalization, confidence,
  empty input, load failure.
- `pipeline`: stage events, final run, warnings, empty data, failure
  propagation, sample path.
- `session`: defaults, add/list/delete, active repair, cap, reset.
- `exports`: Excel/CSV/JSON bytes and round-trip content.

### 11.2 Streamlit AppTest

- Entry point boots and renders top navigation.
- Analyze empty state renders and sample button exists.
- Sample run with a monkeypatched pipeline stores a run and renders KPIs.
- Sidebar shows run history; switching/deleting works.
- Missing token on submit shows guidance and does not call the scraper.
- Workflow page renders the pipeline explanation.
- Failed run shows an error and leaves the previous active run intact.

### 11.3 Live smoke (manual, once)

- Script `scripts/live_tiktok_smoke.py` reads `APIFY_TOKEN` from `.env`.
- Input: `https://www.tiktok.com/@bbcnewsindonesia/video/7715367108992929045`
  (canonicalized, query stripped).
- Limit: exactly 5 comments; replies off.
- Runs the real scraper + analyzer, prints counts, and fails loudly on error.
- Not part of `pytest`; expected Apify cost ≈ $0.03.

### 11.4 Gates

```bash
uv run ruff check .
uv run pytest -q
uv run streamlit run streamlit_app.py
```

Manual: sample run, live TikTok run, downloads, run history, reset dialog.

## 12. Cleanup Inventory

Remove after migration:

- `app.py` (Gradio entry point).
- `src/` (all old modules and empty `__init__.py` files).
- `src/sentimentnusa.egg-info/` if present.
- Unused helpers: `save_to_excel`, `save_df_to_temp_excel`,
  `save_raw_data_to_temp_json`, `truncate_text`, `extract_tweet_id`,
  `get_platform_from_url`.
- Unused visualizer methods: `plot_confusion_matrix`,
  `plot_sentiment_by_source`.
- Unused preprocessor methods: `extract_hashtags`, `extract_mentions`,
  `remove_stopwords` (retain a curated word-cloud stopword list).
- Unused imports across all files.
- Dependencies: `seaborn`, `requests`, `urllib3`, `charset-normalizer`, `idna`
  (verify nothing imports them before removal).
- Stale `requirements.txt` (regenerate only if deployment requires it).

Keep `data/` and `models/` as runtime directories, but they remain gitignored.
Old analysis files are not deleted.

## 13. Acceptance Criteria

1. `uv run streamlit run streamlit_app.py` boots with no exceptions.
2. Empty state explains the tool and the sample button works without a token.
3. A sample run produces KPIs, a chart, word clouds, a filterable table, and
   all three downloads.
4. A real TikTok run with 5 comments completes end-to-end and shows the same
   dashboard.
5. Invalid token, invalid URL, actor failure, empty dataset, and model failure
   each show an actionable message; none silently label everything neutral.
6. Run history supports opening, deleting, and resetting without leaving a
   broken active state.
7. `uv run pytest -q` and `uv run ruff check .` pass.
8. `uv.lock` resolves a CPU-only torch wheel for Linux.
9. README and `docs/ARCHITECTURE.md` describe the Streamlit app, the
   per-visitor token policy, and Community Cloud deployment.
10. No Gradio imports, no `src/` imports, and no unused first-party helpers
    remain.

## 14. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Community Cloud memory limit (2.7 GB) | CPU-only torch, lazy model load, no duplicate model instances, curated DataFrames. |
| Cold-start model download is slow | Lazy load with clear status; document first-run wait; `@st.cache_resource`. |
| Apify actor schema changes | Centralize input builders and validate with unit tests; actor docs linked in README. |
| X actor minimum of 20 | Enforce in config and UI; test the boundary. |
| Word-cloud/torch wheel availability on Python 3.14 | Verify cp314 wheels before locking; if unavailable, re-lock the whole project for Python 3.13 rather than only changing the Cloud setting. |
| User token entered into a public app | Session-only, password field, never logged or exported; no server token. |
| Model bias / low-confidence predictions | Show confidence, allow filtering, document limitations; do not silently reclassify. |

## 15. Open Questions

None at design approval time. Any change to scope after this spec requires a
new decision and, if architectural, an updated spec.
