# What do Coca-Cola and PepsiCo worry about? Reading annual reports with AWS AI

> ✏️ Everything marked ✏️ is a placeholder: replace it with your own numbers and findings after running the app, then delete the ✏️ notes.

## Team

| Member | AWS user (CEU e-mail) | Owns |
|---|---|---|
| Navruzmo Khayolbekova | ✏️ `username@ceu.edu` | Textract, Comprehend, Bedrock (solo project) |

## App

✏️ https://YOUR-APP-NAME.streamlit.app

The app needs a login. The username and password are in the Moodle submission, not here.

## Problem

Coca-Cola and PepsiCo sell to the same consumers and face the same pressures: input-cost inflation, currency swings, sugar taxes, health trends such as GLP-1 weight-loss drugs, and packaging rules. Their annual reports (Form 10-K) show which of these risks each company emphasises and how its tone changes over time.

**Question:** *What do Coca-Cola and PepsiCo emphasise in their annual reports, and how has their tone on key risks changed between fiscal years 2023 and 2025?*

Reading 300-page reports by hand doesn't scale. This app reads selected pages automatically, scores their tone and tags each passage with a business theme, so the two companies can be compared side by side.

## Data

- **Coca-Cola** Form 10-K for fiscal years 2023, 2024 and 2025: [SEC EDGAR filings (CIK 0000021344)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000021344&type=10-K&dateb=&owner=include&count=40)
- **PepsiCo** Form 10-K for fiscal years 2023, 2024 and 2025: [SEC EDGAR filings (CIK 0000077476)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000077476&type=10-K&dateb=&owner=include&count=40)
- Section analysed: **Item 1A, Risk Factors**, the first ✏️ 4 pages for every company and year, so each report contributes the same amount of text.
- Each 10-K was saved as a PDF (EDGAR's HTML filing → *Print → Save as PDF*) and uploaded into the app. The PDFs themselves are not committed.
- Output of the app: [`data/results.csv`](data/results.csv), one row per text chunk, and [`data/aws_calls.csv`](data/aws_calls.csv), the log of every AWS call.

## Method

| Step | AWS service (boto3) | Operation | What it does |
|---|---|---|---|
| 1 | **Amazon Textract** | `detect_document_text` | Reads the text of each selected PDF page; the app splits the PDF so each call gets one page |
| 2 | **Amazon Comprehend** | `detect_sentiment`, `detect_key_phrases` | Scores each ~4,500-character chunk as positive, negative, neutral or mixed, and extracts its key phrases |
| 3 | **Amazon Bedrock** (`eu.amazon.nova-lite-v1:0`) | `converse` | Tags each chunk with one of 9 themes (pricing & inflation, currency, health & sugar, sustainability, supply chain, regulation, growth strategy, digital, other) and writes a one-line summary |

Everything runs in `eu-west-1`. The app's **Under the hood** panel lists every AWS call with its service, operation, request ID, latency and estimated cost, using the price table in `streamlit_app.py`. `ClientError`s are caught, and their error code is shown on screen.

The charts and tables below come from [`analysis.ipynb`](analysis.ipynb), which reads the CSVs the app exports.

## Results

✏️ Run: 2 companies × 3 years × ✏️ 4 pages = ✏️ 24 pages, which gave ✏️ N text chunks and ✏️ N successful AWS calls (Textract ✏️ N, Comprehend ✏️ N, Bedrock ✏️ N).

### 1. Tone: average sentiment by company and year

![Sentiment by year](charts/sentiment_by_year.png)

✏️ One or two sentences: which company sounds more negative, and does it change over time? Risk-factor text is mostly "neutral" for Comprehend, so compare the *negative* score, not the label.

### 2. Themes: what each company talks about

![Theme heatmap](charts/theme_heatmap.png)

✏️ One or two sentences: which themes dominate for each company? Does health/sugar or pricing grow over time?

### 3. Top key phrases per company

✏️ Paste the table from `charts/top_key_phrases.md` here.

✏️ One sentence: what do the phrases reveal (e.g. currency, bottlers, snacks vs. beverages)?

## Conclusion

✏️ 3–5 sentences answering the question: what each company emphasises, how its tone changed, and one business takeaway.

**Limitations:** only ✏️ 4 pages per report were analysed; Comprehend's sentiment model is trained on general text, not financial filings; Bedrock theme tags come from a small model and were spot-checked, not fully validated.

## Costs

Estimated from the app's call log (`data/aws_calls.csv`) and AWS list prices, including testing and trial runs:

| Service | Usage | Estimated cost |
|---|---|---|
| Textract | ✏️ ~30 pages × $0.0015 | ✏️ $0.05 |
| Comprehend | ✏️ ~90 requests × ~45 units × $0.0001 | ✏️ $0.40 |
| Bedrock (Nova Lite) | ✏️ ~45 calls × ~1,200 tokens | ✏️ $0.01 |
| **Total** | | **✏️ ~$0.46 (under $5)** |

## Repository

- `streamlit_app.py`: the app
- `analysis.ipynb`: charts and tables for this README
- `data/`: CSV exports from the app
- `charts/`: chart images used above
- Run locally: `uv run --env-file .env streamlit run streamlit_app.py`
