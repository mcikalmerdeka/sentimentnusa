# SentimentNusa — Architecture

**Status:** Streamlit revamp
**Target:** Local development and Streamlit Community Cloud

## 1. Goals

1. Collect public comments or search results from TikTok, Instagram, Facebook,
   and X through Apify actors.
2. Clean Indonesian social-media text and score it with a local Indonesian
   RoBERTa model.
3. Present a polished Streamlit dashboard with sentiment counts, confidence,
   per-comment metadata, word clouds, filters, and exports.
4. Keep multiple analyses in browser-session history without a database.
5. Fail loudly and actionably when a token, actor, dataset, or model call fails.
6. Deploy on Streamlit Community Cloud's free tier with a CPU-only PyTorch
   install.

## 2. Non-goals

- No LLM summaries, chat, or RAG layer.
- No authentication, team accounts, or shared history.
- No persistent database or disk archive.
- No Hugging Face Spaces deployment.
- No custom frontend build or custom CSS.

## 3. System overview

```text
Browser (Streamlit)
  │
  ├── sidebar: logo, new analysis, session run history, reset
  ├── Analyze page: platform form + token + progress + dashboard
  └── How it works page: pipeline, inputs, model, costs, limitations
        │
        ▼
sentimentnusa.pipeline
  ├── scraper.py      Apify preflight + actor inputs + dataset items
  ├── normalize.py    platform fields -> curated comment DataFrame
  ├── preprocess.py   clean text + slang + dedupe
  ├── analyzer.py     RoBERTa inference + confidence
  ├── visuals.py      native chart data + lazy word clouds
  ├── exports.py      Excel / CSV / raw JSON bytes
  └── session.py      in-memory AnalysisRun history
        │
        ▼
Streamlit download buttons (no temp files)
```

The app is a modular monolith. Domain modules do not import views, and the
pipeline can be exercised without Streamlit by injecting a fake scraper and
analyzer.

## 4. Stack

| Component | Technology | Role |
| --- | --- | --- |
| UI | Streamlit 1.68+ | Pages, forms, status, native theme |
| Scraping | apify-client 2 + public actors | TikTok, Instagram, Facebook, X |
| NLP | transformers 5 + torch 2.11 CPU | Indonesian sentiment inference |
| Model | w11wo/indonesian-roberta-base-sentiment-classifier | Three-way sentiment |
| Data | pandas 3 | Curated comments, summaries, exports |
| Word clouds | wordcloud 1.9 | Sentiment word-cloud images |
| Excel | openpyxl | Multi-sheet workbooks |
| Config | python-dotenv + st.secrets | Local env and optional HF token |
| Quality | pytest 9 + ruff | Unit, AppTest, lint |
| Deployment | Streamlit Community Cloud | Public app, uv.lock install |

## 5. Project structure

```text
streamlit_app.py                 composition root
app_pages/                       thin st.navigation wrappers
sentimentnusa/
  config.py                      paths, env, platform specs, theme tokens
  models.py                      AnalysisRequest, AnalysisRun, RunSummary, events
  errors.py                      typed user-facing errors
  scraper.py                     Apify client, validation, actor inputs
  normalize.py                   platform field mapping
  preprocess.py                  Indonesian text cleaning
  analyzer.py                    HF pipeline wrapper
  pipeline.py                    orchestration and progress events
  sample.py                      bundled demo comments
  session.py                     run history and active-run repair
  exports.py                     in-memory export builders
  runtime.py                     cached Streamlit model resource
  visuals.py                     chart data and word clouds
  ui.py                          presentation helpers
  views/                         Analyze and How it works
tests/                           unit + AppTest coverage
scripts/live_tiktok_smoke.py     one real 5-comment check
.streamlit/config.toml           brand theme
```

## 6. Analysis workflow

```text
AnalysisRequest
  -> validate platform, count, limits, domains
  -> free Apify user lookup (token preflight)
  -> actor.call(run_input)
  -> check run status and dataset
  -> normalize items (warnings for actor error items)
  -> preprocess (drop empty/duplicate comments)
  -> load cached analyzer (first run downloads model)
  -> batch sentiment inference
  -> RunSummary + AnalysisRun
  -> session.add_run + st.rerun
```

`pipeline.run_analysis` is a generator of `PipelineEvent` objects. The Analyze
view consumes it inside `st.status`, updating the label at each stage. The final
event carries the completed `AnalysisRun`.

The sample flow skips scraping and uses the same preprocessing, analyzer,
summary, dashboard, and export path.

## 7. Data model

`AnalysisRequest`:

```python
AnalysisRequest(
    platform="tiktok",
    inputs=("https://www.tiktok.com/@user/video/1",),
    limit=10,
    include_replies=False,
    x_query_type="Latest",
    is_sample=False,
)
```

`AnalysisRun` stores:

- identity, derived title, platform, source label, requested count;
- curated DataFrame (text, clean_text, sentiment, confidence, platform,
  author, created_at, likes, url, comment_id);
- raw actor items for JSON export;
- `RunSummary` (total, counts, percentages, dominant, mean confidence);
- warnings, parameters, timestamps, duration, sample flag.

`RunSummary` always contains positive, neutral, and negative keys, including
zeros, so the UI and exports never need to guess missing labels.

## 8. Platform input mapping

| Platform | Actor | Inputs | Notes |
| --- | --- | --- | --- |
| TikTok | clockworks/tiktok-comments-scraper | `postURLs` | `commentsPerPost`, optional replies |
| Instagram | apify/instagram-comment-scraper | `directUrls` | `resultsLimit`, optional nested comments |
| Facebook | apify/facebook-comments-scraper | `startUrls` | `resultsLimit`, optional nested comments |
| X | kaitoeasyapi X scraper | `searchTerms` | `maxItems` minimum 20, `queryType`, `lang=in` |

Actor IDs are configurable through environment variables and fall back to the
public defaults in `config.PLATFORMS`.

## 9. Preprocessing

1. Lowercase.
2. Remove URLs, `@mentions`, hashtag symbols, and non-alphabetic characters.
3. Collapse three or more repeated characters ("bagusss" -> "bagus").
4. Normalize common Indonesian slang ("gk" -> "tidak", "bgt" -> "banget").
5. Drop comments that become empty; drop duplicate original text.
6. Preserve author, timestamp, likes, URL, and platform metadata.

Text cleaning is deterministic and unit-tested. The word-cloud renderer uses a
separate curated stopword list; stopwords are not removed from the model input.

## 10. Sentiment analysis

- Model: `w11wo/indonesian-roberta-base-sentiment-classifier`.
- Runs on CPU with truncation at 256 tokens and batch size 16.
- Labels are normalized to positive / neutral / negative; `LABEL_n` outputs are
  mapped through the model config's `id2label`.
- Every prediction keeps its score; the dashboard exposes mean confidence and a
  minimum-confidence filter.
- Unknown labels raise `AnalysisError`; the app does not silently convert them
  to neutral.
- Model loading is lazy and cached with `st.cache_resource`, so app boot does
  not download the model.

## 11. UI

- **Theme:** native Streamlit theme derived from the logo. Deep violet primary,
  warm light surface, accessible sentiment colors, Plus Jakarta Sans. No custom
  CSS.
- **Analyze:** empty state with sample demo; bordered form; platform segmented
  control; result limit; replies toggle; X ranking; per-visitor token; status
  panel; KPI cards; chart; tabs for Overview, Comments, Word clouds; downloads.
- **How it works:** pipeline stages, platform table, model card, cost/privacy,
  and limitations.
- **Sidebar:** logo, New analysis, recent runs (open/delete), session note, reset
  dialog.

## 12. Session state

| Key | Purpose |
| --- | --- |
| `runs` | `dict[str, AnalysisRun]` for the browser session |
| `active_run_id` | Currently displayed run |
| `apify_token` | Per-visitor token, never copied into a run |
| `analysis_inputs` | Last form input |
| `platform` | Last platform |
| `comments_limit` | Last result limit |
| `include_replies` | Last reply toggle |
| `x_query_type` | Latest or Top |
| `pending_sample` | One-shot sample trigger |

Rules:

- Defaults are applied with `setdefault`.
- A missing or deleted active id is repaired to the newest run, or `None`.
- Adding a run selects it and evicts the oldest when the 20-run cap is reached.
- Reset clears all keys, including the token, and reinitializes defaults.

## 13. Errors and security

Typed errors:

- `ConfigurationError` — missing token, bad input, wrong domain, invalid limit.
- `ScraperError` — actor failure, missing dataset, empty dataset.
- `ModelLoadError` — model download/load failure.
- `AnalysisError` — inference failure, unknown label, no usable comments.

Security rules:

- The app never reads a server-side scraping token.
- Token input is a password field and is never logged, exported, or stored in a
  run.
- No stack traces in the default UI; technical details appear only with
  `SENTIMENTNUSA_DEBUG=1`.
- `.streamlit/secrets.toml` is gitignored.
- Optional `HF_TOKEN` is only for model-download rate limits.
- Spreadsheet exports prefix formula-like strings (`=`, `+`, `-`, `@`, tab, CR)
  with an apostrophe so Excel and CSV consumers do not execute untrusted cells.
- Comment search is literal, not regex, so user input cannot break the dataframe.

## 14. Deployment

### Local

```bash
uv sync
uv run streamlit run streamlit_app.py
```

### Streamlit Community Cloud

- Main file: `streamlit_app.py`.
- Dependencies: `pyproject.toml` + `uv.lock`.
- `[tool.uv.sources]` pins torch to the PyTorch CPU index. This avoids the CUDA
  wheel and NVIDIA libraries on Linux.
- No Apify secret is configured. Visitors provide their own token.
- Optional `HF_TOKEN` can be added in app secrets.
- The first analysis downloads the model; `st.cache_resource` keeps it for the
  running process.

## 15. Testing

- `tests/test_scraper.py` — parsing, validation, actor inputs, token preflight,
  actor/dataset failures.
- `tests/test_normalize.py` — four platform mappings, nested X author, error
  items, numeric coercion.
- `tests/test_preprocess.py` — cleaning, repeats, slang, metadata, dedupe.
- `tests/test_analyzer.py` — label normalization, confidence, empty text,
  unknown labels, load failure.
- `tests/test_pipeline.py` — events, warnings, empty data, sample flow.
- `tests/test_session.py` — defaults, active repair, cap, delete fallback.
- `tests/test_exports.py` — CSV, Excel, JSON, filenames.
- AppTest — entry point boot, empty state, sample run, sidebar history,
  workflow page, and failure paths.

`scripts/live_tiktok_smoke.py` is the only live network/model check: it requests
exactly 5 comments from the configured TikTok video. It is not part of pytest.

## 16. Decisions

| Decision | Choice | Why |
| --- | --- | --- |
| UI framework | Streamlit | Native data-app components, Community Cloud, fast iteration |
| Package layout | `sentimentnusa/` domain package | Testable boundaries; avoids generic `src/` |
| History | Session state | No database; works with ephemeral Cloud storage |
| Token | Per visitor | Public app must not spend owner credits |
| Chart | Altair bar chart via st.altair_chart | Sentiment-coded colors with native Streamlit theming |
| Word clouds | PNG bytes, cached | Keeps Dashboard simple; no temp files |
| Exports | In-memory bytes | No disk assumptions; works on Cloud |
| Torch | CPU index | Fits free-tier memory; model is CPU-only anyway |
| Model load | Lazy + cached | Fast boot; one download per running process |

## 17. Known limitations

1. First model load is slow and downloads ~500 MB.
2. CPU inference is slower for very large runs.
3. Session history is lost on refresh or app restart.
4. X requires at least 20 results because of the actor.
5. Public-only access misses private or login-walled comments.
6. Sentiment models misread sarcasm, code-switching, and local slang.
7. Actor output schemas can change; updates may need normalization changes.
