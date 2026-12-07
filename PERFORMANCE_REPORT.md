# SnitchScope Performance Optimization Report

## 1. Original (Baseline) Performance Measurements

Measured locally in Windows PowerShell (`Python 3.11.7`, `Streamlit 1.68.0`) before optimization:

| Metric | Baseline Measurement |
|---|---|
| Module import time (`from pipeline import run_full_pipeline`) | **16.236s** |
| Cold-start data & pipeline execution (`run_full_pipeline(export_files=True)`) | **41.816s** |
| Total cold-start backend time (`import + pipeline`) | **58.053s** |
| Peak Python traced memory (`tracemalloc`) | **182.8 MB** |
| Heavy library import overhead (`streamlit`, `pandas`, `plotly`, `sklearn`, `nltk`, `matplotlib`, `reportlab`, `docx`) | **4.93s** |

---

## 2. Top 3 Bottlenecks Identified

1. **Synchronous Report & Chart Generation on Every Cold Start (~40s):**
   `app.py` invoked `run_full_pipeline(export_files=True)` on startup, which regenerated all 16 CSV/Excel/Markdown/PDF/DOCX files—including rendering 7 high-DPI Matplotlib charts and running a two-pass ReportLab PDF + `python-docx` build—before rendering Page 1.
2. **Eager Top-Level Imports of Heavy NLP, ML & Document Libraries (16.24s import, 182.8 MB peak traced memory):**
   `app.py` eagerly imported `pipeline` → `analysis.*` (NLTK, scikit-learn) + `utils.report_builder` (Matplotlib, ReportLab, python-docx) at startup, plus `nltk.download("vader_lexicon")` fallback could attempt network I/O on cold containers.
3. **Unoptimized Render Dependencies & Repeated File Reads:**
   `requirements.txt` included `playwright` (~42 MB wheel + browser automation dependencies), `beautifulsoup4`, and `pytest` that are only used by the local CLI scraper, inflating Render build times and slug size. Additionally, `read_bytes()` was called on `.pdf` and `.docx` reports on every Streamlit rerun.

---

## 3. Optimizations Implemented

1. **Precomputed Parquet + JSON Fast-Load Store (`pipeline.py`):**
   - Persisted all 9 processed DataFrames to `data/processed/store/*.parquet` (`pyarrow`) and structured summaries to `data/processed/store/dashboard_meta.json`.
   - Added SHA-256 hash validation of `data/raw/snitch_combined_reviews.xls` (`_raw_dataset_hash()`) so the store automatically invalidates and recomputes if the source workbook changes.
   - `load_precomputed_bundle()` loads the entire validated dataset in **< 0.35s** without importing NLTK, scikit-learn, Matplotlib, ReportLab, or `python-docx`.
2. **Lazy Module & Page Loading (`app.py`, `pipeline.py`):**
   - Replaced eager top-level `pipeline` and `dashboard.*` imports with `_lazy_page()` (`importlib.import_module`) so only the active page module is imported per request.
   - Moved `analysis.*`, `utils.export`, and `utils.report_builder` imports inside `run_full_pipeline()`, so cache-hit dashboard sessions never pay NLP/PDF/DOCX import or memory costs.
3. **Streamlit Caching & File Byte Caching (`ui.py`, `app.py`, `dashboard/overview.py`):**
   - Added `@st.cache_data(ttl=3600)` `get_cached_file_bytes(path, mtime)` so PDF/DOCX download buttons do not re-read files from disk on every rerun.
   - Retained `@st.cache_resource` for the shared immutable data bundle and `@st.cache_data` for logo encoding.
4. **Render Deployment Optimization (`requirements.txt`, `requirements-scraper.txt`, `render.yaml`, `Procfile`):**
   - Separated scraper/test packages (`playwright`, `beautifulsoup4`, `pytest`) into `requirements-scraper.txt`, keeping `requirements.txt` focused on the web dashboard.
   - Added `render.yaml` and `Procfile` binding to `0.0.0.0:$PORT` with `--server.headless true --browser.gatherUsageStats false` and running `python pipeline.py` at **build time** so runtime cold starts hit the precomputed Parquet store immediately.
   - Added graceful startup error handling in `app.py`.
5. **Lightweight Performance Telemetry (`utils/perf.py`):**
   - Added `measure_stage()` logging wall-clock duration and RSS memory (`psutil`) to `logs/perf.log` for `data_load` and per-page `render_<page>` stages.

---

## 4. Performance After Optimization (Measured)

| Metric | Before | After | Improvement |
|---|---|---|---|
| Backend startup + data load (`import + load_precomputed_bundle`) | 58.053s | **4.929s** (`import=3.895s`, `load=1.034s`) | **91.5% faster** |
| Peak Python traced memory (`tracemalloc`) | 182.8 MB | **39.3 MB** | **78.5% lower** |
| Live Streamlit `data_load` stage (`logs/perf.log`) | ~41.8s | **0.3126s** | **99.3% faster** |
| Live browser cold first render (Playwright) | — | **3.91s** | — |
| Live server RSS memory across all pages | — | **149.6–169.1 MB** | Fits 512 MB Render tier |

**Per-Page Server Render Times (`logs/perf.log`):**
- `render_executive`: **0.4733s**
- `render_sentiment`: **0.3401s**
- `render_aspects`: **0.0776s**
- `render_root_cause`: **0.0633s**
- `render_snitch_now`: **0.1054s**
- `render_review_explorer`: **0.0251s**

**Validation:**
- `.\venv\Scripts\pytest.exe -v`: **10 passed in 25.23s** (confirming identical analytical outputs, sentiment counts `Mixed: 61, Negative: 43, Positive: 32, Neutral: 1`, and valid PDF/DOCX exports).
- Live Playwright check across pages confirmed `exc=0` (zero exceptions).

---

## 5. Remaining Infrastructure Limitations (Render Free Tier)

- **Instance Spin-Down Cold Starts (Infrastructure, Not Code):** Render's free tier automatically spins down inactive web services after 15 minutes of zero traffic. The first request after spin-down incurs ~30–50 seconds of platform container provisioning and Python process boot time before Streamlit executes `app.py`.
- **Single-Worker Memory Ceiling (512 MB):** With RSS at ~149–169 MB, the app now has >340 MB of headroom, avoiding OOM crashes on Render free tier.
