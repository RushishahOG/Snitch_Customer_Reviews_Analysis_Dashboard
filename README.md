# SNITCH Review Scraper & Customer Intelligence Dashboard

A unified, locally executable Python system on Windows with a single virtual environment (`venv`) that:
1. **Extracts SNITCH customer reviews** from saved Trustpilot HTML pages (`html_pages/Trust Pilot Pages/`) and MouthShut (`Playwright` + `BeautifulSoup4`) via `python main.py`.
2. **Analyzes customer intelligence & Snitch Now strategy** (NLP sentiment, aspect-based sentiment, topic clustering, 5-Whys root-cause analysis, 11-stage customer journey, ₹30 Cr 12-month roadmap, KPIs, and PDF/Markdown/Excel exports) via `streamlit run app.py`.

---

## Setup Instructions (Windows PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

> If PowerShell blocks script activation, run:
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

---

## 1. Run the Customer Intelligence Dashboard (Streamlit)

```powershell
streamlit run app.py
```

Or run the analytical pipeline & generate all 14 CSV/Excel/JSON/Markdown/PDF exports from CLI:

```powershell
python pipeline.py
```

## 2. Run the Review Scraper CLI

```powershell
python main.py
```

- **Option 1**: Extracts Trustpilot reviews directly from `html_pages/Trust Pilot Pages/` (`page-1.html` to `page-6.html`).
- **Option 2**: Extracts MouthShut reviews via Playwright (headful/headless).
- **Option 3**: Runs both and exports combined CSV/JSON under `output/`.
- **Option 4**: Exports combined dataset from existing `output/` JSONs.
- **Option 5**: Opens a visible browser for manual session setup.

## 3. Run All Tests

```powershell
pytest -v
```
