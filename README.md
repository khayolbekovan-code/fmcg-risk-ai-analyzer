# What do Coca-Cola and PepsiCo worry about? Reading annual reports with AWS AI

## Team

| Member | AWS user (CEU e-mail) | Owns |
|---|---|---|
| Navruzmo Khayolbekova | `khayolbekova_navruzm@student.ceu.edu` | Textract, Comprehend, Bedrock (solo project) |

## App

https://khayolbekova-hw4.streamlit.app

The app needs a login. The username and password are in the Moodle submission, not here.

## Problem

Coca-Cola and PepsiCo sell to the same consumers and face the same pressures: input-cost inflation, currency swings, sugar taxes, health trends such as GLP-1 weight-loss drugs, and packaging rules. Their annual reports (Form 10-K) show which of these risks each company emphasises and how its tone changes over time.

**Question:** *What do Coca-Cola and PepsiCo emphasise in their annual reports, and how has their tone on key risks changed between fiscal years 2023 and 2025?*

Reading 300-page reports by hand doesn't scale. This app reads selected pages automatically, scores their tone and tags each passage with a business theme, so the two companies can be compared side by side.

## Data

- **Coca-Cola** Form 10-K for fiscal years 2023, 2024 and 2025: [SEC EDGAR filings (CIK 0000021344)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000021344&type=10-K&dateb=&owner=include&count=40)
- **PepsiCo** Form 10-K for fiscal years 2023, 2024 and 2025: [SEC EDGAR filings (CIK 0000077476)](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000077476&type=10-K&dateb=&owner=include&count=40)
- Section analysed: **Item 1A, Risk Factors**, the first 4 pages for every company and year, so each report contributes the same amount of text.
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

Run: 2 companies × 3 years × 4 pages = 24 pages, which gave 24 text chunks and 96 successful AWS calls (Textract 24, Comprehend 48, Bedrock 24). All runs were made in the deployed app.

### 1. Tone: average sentiment by company and year

![Sentiment by year](charts/sentiment_by_year.png)

Coca-Cola's risk factors sound more negative in 2023 and 2024 (average negative score 0.12 and 0.07, against PepsiCo's 0.01), but its tone softens steadily to 0.06 in 2025. PepsiCo moves the other way: almost no negative signal in 2023–2024, then a jump to 0.11 in 2025, overtaking Coca-Cola, driven by passages on product quality, safety and legal exposure.

### 2. Themes: what each company talks about

![Theme heatmap](charts/theme_heatmap.png)

Coca-Cola's risk pages are about the macro environment: currency and macroeconomy, regulation and trade, growth in emerging markets and supply-chain costs, with no chunk tagged health or sugar. PepsiCo's are about the consumer: the share of chunks on health, sugar and consumer trends rises from 33% (2023) to 50% (2024) and 67% (2025).

### 3. Top key phrases per company

|   rank |   Coca-Cola mentions | Coca-Cola phrase      |   PepsiCo mentions | PepsiCo phrase          |
|-------:|---------------------:|:----------------------|-------------------:|:------------------------|
|      1 |                   17 | our products          |                 25 | our products            |
|      2 |                   16 | our business          |                 24 | our business            |
|      3 |                    7 | countries             |                  3 | our reputation          |
|      4 |                    7 | our financial results |                  3 | the price               |
|      5 |                    6 | our industry          |                  3 | an incident             |
|      6 |                    5 | operations            |                  2 | december 30, 2023       |
|      7 |                    4 | times                 |                  2 | time                    |
|      8 |                    4 | our success           |                  1 | a competitive advantage |
|      9 |                    3 | consumers             |                  1 | our culture             |
|     10 |                    3 | 1934                  |                  1 | our ability             |

Beyond the generic "our products" and "our business", Coca-Cola's phrases point outward to countries, the industry and financial results, while PepsiCo's point to reputation, price and incidents, matching its consumer- and product-safety focus.

## Conclusion

Coca-Cola opens its risk factors with the world around it: inflation, geopolitics, trade rules, emerging markets and commodity costs, and its tone became gradually less negative from 2023 to 2025. PepsiCo opens with its consumers: changing health and nutrition preferences, product quality and reputation, and this focus grows every year. PepsiCo's tone was neutral in 2023–2024 but turned noticeably more negative in 2025. The takeaway: for an investor, Coca-Cola's main exposure reads as macro and currency risk, while PepsiCo's reads as demand risk from health trends and product-safety incidents, which its snacks-heavy portfolio makes more pressing.

**Limitations:** only 4 pages per report (3–6 text chunks each, so one chunk can move a yearly average a lot) were analysed; Comprehend's sentiment model is trained on general text, not financial filings; Bedrock theme tags come from a small model and were spot-checked, not fully validated.

## Costs

Estimated from the app's call log (`data/aws_calls.csv`) and AWS list prices. These are all the AWS calls made with the homework key:

| Service | Usage | Estimated cost |
|---|---|---|
| Textract | 24 pages × $0.0015 | $0.036 |
| Comprehend | 48 requests (24 sentiment + 24 key phrases) | $0.151 |
| Bedrock (Nova Lite) | 24 `converse` calls | $0.001 |
| **Total** | 96 calls | **$0.19 (under $5)** |

## Repository

- `streamlit_app.py`: the app
- `analysis.ipynb`: charts and tables for this README
- `data/`: CSV exports from the app
- `charts/`: chart images used above
- Run locally: `uv run --env-file .env streamlit run streamlit_app.py`
