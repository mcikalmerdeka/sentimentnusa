# SentimentNusa

![SentimentNusa](assets/SentimentNusa.png)

**SentimentNusa** is a Streamlit workspace for Indonesian social-media sentiment
analysis. It collects public comments from TikTok, Instagram, Facebook, or X,
cleans the text, scores each comment with an Indonesian RoBERTa model, and turns
the result into a dashboard you can filter and export.

## What you get

- **Four platforms** — TikTok, Instagram, Facebook, and X search.
- **Indonesian-first preprocessing** — URL/mention removal, repeated-character
  collapse, and slang normalization before scoring.
- **Confidence-aware results** — every comment has a sentiment label and a
  model score; filter low-confidence rows in the Comments tab.
- **Richer context** — author, timestamp, likes, and comment URL are kept when
  the platform provides them.
- **Session history** — recent analyses stay in the sidebar for the browser
  session. Reopen, compare, or delete them without re-scraping.
- **Exports** — Excel (Results + Summary sheets), CSV, and raw actor JSON.
- **Token-free sample** — 25 bundled comments run through the real model, so
  you can evaluate the app without an Apify account.
- **Per-visitor token** — visitors paste their own Apify token; the public app
  never spends the owner's credits.

## Quick start

### Prerequisites

- Python 3.14 (the repository's `.python-version`)
- [uv](https://docs.astral.sh/uv/)
- An [Apify account and API token](https://console.apify.com/settings/integrations)
  for live scraping. The sample demo does not need one.

### Install and run

```bash
uv sync
uv run streamlit run streamlit_app.py
```

Open <http://localhost:8501>. The first analysis downloads the sentiment model
(roughly 500 MB) and may take a minute; later analyses reuse it.

### Local token for the live smoke test

The Streamlit app intentionally asks for a token in its form. For the optional
command-line smoke test, copy `.env.example` to `.env` and set:

```env
APIFY_TOKEN=apify_api_...
```

Then run exactly five comments against the configured test video:

```bash
uv run python scripts/live_tiktok_smoke.py
```

This spends a small amount of Apify credit (approximately $0.03 at the time of
writing). The app itself never reads this value.

## Using the app

1. Open **Analyze**.
2. Choose a platform.
3. Paste public post URLs (TikTok, Instagram, Facebook) or search keywords (X).
   Use newlines or commas for up to five inputs.
4. Set the result limit. Comment platforms allow 5–500; X requires 20–500
   because of the actor's minimum.
5. Optionally include replies (TikTok, Instagram, Facebook).
6. Paste your Apify token and run the analysis.
7. Review **Overview**, **Comments**, and **Word clouds**; then export.

### Supported inputs

| Platform | Input | Example |
| --- | --- | --- |
| TikTok | Video URL | `https://www.tiktok.com/@user/video/1234567890` |
| Instagram | Post or reel URL | `https://www.instagram.com/p/ABC123/` |
| Facebook | Post, video, or reel URL | `https://www.facebook.com/page/posts/post-id` |
| X | Search keywords | `prabowo, makan bergizi gratis` |

Only public content is available. Private, deleted, or login-walled posts may
return no usable comments.

## Project structure

```text
streamlit_app.py                 # composition root: page config, sidebar, navigation
app_pages/
  analyze.py                     # thin page wrapper
  workflow.py                    # thin page wrapper
sentimentnusa/
  config.py                      # paths, platform specs, environment, tokens
  models.py                      # typed request, run, summary, and event contracts
  scraper.py                     # Apify validation, actor inputs, errors
  normalize.py                   # actor output -> curated comment DataFrame
  preprocess.py                  # Indonesian cleaning and slang normalization
  analyzer.py                    # RoBERTa pipeline wrapper and confidence
  pipeline.py                    # scrape -> normalize -> clean -> score -> summary
  sample.py                      # token-free demo comments
  session.py                     # in-memory run history and reset
  exports.py                     # Excel, CSV, and raw JSON bytes
  runtime.py                     # cached model resource
  visuals.py                     # chart data and lazy word clouds
  ui.py                          # shared presentation helpers
  views/
    analyze.py
    workflow.py
tests/                           # pytest + Streamlit AppTest
.streamlit/
  config.toml                    # brand theme
  secrets.toml.example           # optional HF_TOKEN documentation
scripts/
  live_tiktok_smoke.py           # one real 5-comment TikTok run
```

## Deploy on Streamlit Community Cloud

1. Push the repository to GitHub.
2. In <https://share.streamlit.io>, create an app from the repository.
3. Set the main file path to `streamlit_app.py`.
4. Select Python 3.14. The uv lock and the CPU torch wheel require it.
5. Leave secrets empty for normal use. A visitor supplies their Apify token in
   the app.
6. Optionally add `HF_TOKEN` under app secrets to reduce model-download rate
   limits. Do **not** add an Apify token to server secrets for a public app.

Community Cloud installs dependencies from the uv project. `uv.lock` points
torch at the CPU-only index, which avoids the CUDA wheels and keeps the app
inside the free-tier memory limit. The first analysis after a cold start
downloads the model; subsequent analyses in that running app reuse it.

## Testing

```bash
uv run ruff check .
uv run pytest -q
```

The suite covers input validation, platform normalization, preprocessing,
sentiment label mapping, pipeline events, session history, exports, and
Streamlit app boot/sample flows with fakes. Network and model calls are not part
of the automated suite. The real TikTok check is the separate
`scripts/live_tiktok_smoke.py` command described above.

## Cost and privacy

- Apify bills per scraped result. The form shows the requested result count;
  start small while testing.
- Only public comments are collected.
- The Apify token is held in browser session state, never written to run
  history, exports, or logs.
- Analyses are in memory. A browser refresh or app restart starts a new session.
- Sentiment models make mistakes, especially with sarcasm, code-switching, and
  local slang. Treat the output as a signal, not ground truth.

## Troubleshooting

### The first analysis is slow

The model downloads on first use and runs on CPU. Wait for the status to
finish; later runs are faster.

### Streamlit logs mention torchvision or transformers image processing

This is Streamlit's file watcher inspecting `transformers`' lazy modules. Those
modules expect `torchvision` for image models this app never uses. The setting
`server.fileWatcherType = "none"` in `.streamlit/config.toml` disables that
scan. Use the Streamlit **Rerun** button after code changes; do not install
torchvision just to silence the log.

### Apify rejects the token

Copy it again from Apify Console → Settings → Integrations. The app performs a
free account lookup before starting a paid actor run.

### No comments were returned

The post may be private, deleted, login-walled, or have comments disabled. Try a
different public post, or lower the requested result count.

### X requires at least 20 results

That minimum comes from the X search actor. The form enforces it.

## License

MIT. See `LICENSE` if present.

## Acknowledgments

- [w11wo](https://huggingface.co/w11wo) for the Indonesian RoBERTa sentiment model
- [Apify](https://apify.com/) for the scraping actors
- [Streamlit](https://streamlit.io/) for the app framework
