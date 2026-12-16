# Homework 4: steps to finish (delete this file before submitting, or keep it as notes)

## 1. AWS key and secrets
1. AWS console → IAM → Users → your user → Security credentials → **Create access key**. It must be a new key, created after 1 Dec 2026.
2. Copy `.env.example` to `.env` and fill in the key, a username and a password for the app. `.env` is git-ignored: never commit it, and never paste it into the README or a screenshot.

## 2. Run it locally
```bash
uv sync
uv run --env-file .env streamlit run streamlit_app.py
```
Before you commit, test that a wrong password is rejected.

## 3. GitHub (public repo)
```bash
git init
git add .
git status          # .env must NOT be listed
git commit -m "Homework 4: FMCG annual report analyzer"
gh repo create ecbs5147-hw4-annual-reports --public --source=. --push
```

## 4. Deploy to Streamlit Community Cloud
share.streamlit.io → Create app → pick the repo, branch `main`, file `streamlit_app.py`.
Under **Advanced settings**, pick **Python 3.13** and paste into **Secrets**:
```
AWS_ACCESS_KEY_ID = "..."
AWS_SECRET_ACCESS_KEY = "..."
AWS_DEFAULT_REGION = "eu-west-1"
APP_USERNAME = "..."
APP_PASSWORD = "..."
```

## 5. Get the data
For each company (Coca-Cola, PepsiCo) and fiscal year (2023, 2024, 2025), open the 10-K on SEC EDGAR (links in the README) and save it as a PDF: *Print → Save as PDF*. Put the PDFs in a `reports/` folder; it's git-ignored.
In each PDF, find the page where **Item 1A. Risk Factors** starts, and note the first 4 pages of it.

## 6. Run the analysis in the DEPLOYED app (so the calls use the new key)
- 6 runs: one per company and year, 4 pages each. Each run makes about 4 Textract calls, plus 2 Comprehend calls and 1 Bedrock call per text chunk. Six runs give well over 30 calls, with at least 5 per service.
- After the last run, in the **Results** tab, download `results.csv` → save it as `data/results.csv`.
- In **Under the hood**, download `aws_calls.csv` → save it as `data/aws_calls.csv`.
- Download after each run as well, in case the app restarts. You can load an earlier `results.csv` back in the Results tab.

## 7. Charts and README
```bash
uv run --group analysis jupyter nbconvert --to notebook --execute --inplace analysis.ipynb
```
This writes `charts/*.png` and `charts/top_key_phrases.md`. Fill in every ✏️ in the README, then commit and push.

## 8. Submit on Moodle
Your student ID and AWS user name, the GitHub URL, the Streamlit URL, and the app username and password.
Ask Naida or Zoltan on Teams that working alone is OK.
