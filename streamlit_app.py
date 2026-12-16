"""FMCG Annual Report Analyzer.

Compares what Coca-Cola and PepsiCo emphasise in their annual reports (10-K)
using three AWS AI services through boto3:

    Textract  -> reads the text of selected PDF pages
    Comprehend -> sentiment and key phrases of each text chunk
    Bedrock   -> tags each chunk with a business theme (Amazon Nova Lite)

Secrets come from environment variables only (Streamlit Cloud: App settings -> Secrets).
Run locally with:  uv run --env-file .env streamlit run streamlit_app.py
"""

import hmac
import io
import json
import math
import os
import re
import time

import boto3
import pandas as pd
import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError
from pypdf import PdfReader, PdfWriter

st.set_page_config(page_title="FMCG Annual Report Analyzer", page_icon="📊", layout="wide")


# --------------------------------------------------------------------------------------
# 1. Login: nothing else runs until the username and password match
# --------------------------------------------------------------------------------------
def require_login() -> None:
    if st.session_state.get("authenticated"):
        return

    expected_user = os.environ.get("APP_USERNAME", "")
    expected_password = os.environ.get("APP_PASSWORD", "")

    st.title("🔒 FMCG Annual Report Analyzer")
    if not expected_user or not expected_password:
        st.error("Login is not configured. Set APP_USERNAME and APP_PASSWORD as environment variables.")
        st.stop()

    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")

    if submitted:
        user_ok = hmac.compare_digest(username.encode(), expected_user.encode())
        password_ok = hmac.compare_digest(password.encode(), expected_password.encode())
        if user_ok and password_ok:
            st.session_state.authenticated = True
            st.rerun()
        st.error("Wrong username or password.")

    st.stop()


require_login()


# --------------------------------------------------------------------------------------
# 2. Settings and price table
# --------------------------------------------------------------------------------------
REGION = "eu-west-1"

# Only these Bedrock models are enabled for the course; the app uses Nova Lite.
ALLOWED_BEDROCK_MODELS = [
    "eu.amazon.nova-micro-v1:0",
    "eu.amazon.nova-lite-v1:0",
    "mistral.ministral-3-3b-instruct",
    "mistral.ministral-3-8b-instruct",
]
BEDROCK_MODEL_ID = "eu.amazon.nova-lite-v1:0"

# Approximate on-demand list prices in USD (checked Dec 2026, eu-west-1).
PRICES = {
    # Textract DetectDocumentText: $1.50 per 1,000 pages
    "textract_page": 0.0015,
    # Comprehend: $0.0001 per unit of 100 characters, minimum 3 units per request
    "comprehend_unit": 0.0001,
    "comprehend_min_units": 3,
    # Bedrock Nova Lite: price per 1,000 tokens
    "nova_lite_input_1k": 0.00006,
    "nova_lite_output_1k": 0.00024,
}

COMPANIES = ["Coca-Cola", "PepsiCo"]
SECTIONS = ["Risk factors (Item 1A)", "MD&A overview (Item 7)", "Shareholder letter", "Other"]
THEMES = [
    "Pricing & inflation",
    "Currency & macroeconomy",
    "Health, sugar & consumer trends",
    "Sustainability & packaging",
    "Supply chain & commodities",
    "Regulation, tax & legal",
    "Growth strategy & brands",
    "Digital & technology",
    "Other",
]

MAX_PAGES_PER_RUN = 10  # protects the $5 budget
MAX_CHUNK_BYTES = 4500  # Comprehend DetectSentiment accepts at most 5,000 bytes
MIN_CHUNK_CHARS = 200  # skip headers, footers and page numbers


# --------------------------------------------------------------------------------------
# 3. AWS calls, logged for the "Under the hood" panel
# --------------------------------------------------------------------------------------
if "calls" not in st.session_state:
    st.session_state.calls = []
if "results" not in st.session_state:
    st.session_state.results = []


@st.cache_resource
def get_client(service: str):
    # No keys in the code: boto3 reads the AWS credentials from environment variables.
    return boto3.client(service, region_name=REGION)


def comprehend_cost(text: str) -> float:
    units = max(PRICES["comprehend_min_units"], math.ceil(len(text) / 100))
    return units * PRICES["comprehend_unit"]


def bedrock_cost(response: dict) -> float:
    usage = response.get("usage", {})
    return (
        usage.get("inputTokens", 0) / 1000 * PRICES["nova_lite_input_1k"]
        + usage.get("outputTokens", 0) / 1000 * PRICES["nova_lite_output_1k"]
    )


def call_aws(service: str, operation: str, cost_fn, **kwargs):
    """Call one AWS operation, record it, and show the error code if it fails."""
    client = get_client(service)
    start = time.perf_counter()
    try:
        response = getattr(client, operation)(**kwargs)
    except ClientError as e:
        latency_ms = (time.perf_counter() - start) * 1000
        code = e.response.get("Error", {}).get("Code", "Unknown")
        message = e.response.get("Error", {}).get("Message", "")
        request_id = e.response.get("ResponseMetadata", {}).get("RequestId", "")
        st.session_state.calls.append(
            {
                "service": service,
                "operation": operation,
                "request_id": request_id,
                "latency_ms": round(latency_ms),
                "est_cost_usd": 0.0,
                "status": f"ERROR: {code}",
            }
        )
        st.error(f"AWS error in {service}.{operation}: **{code}** {message}")
        return None
    except BotoCoreError as e:
        st.error(f"Could not reach AWS ({service}.{operation}): {e}")
        return None

    latency_ms = (time.perf_counter() - start) * 1000
    st.session_state.calls.append(
        {
            "service": service,
            "operation": operation,
            "request_id": response["ResponseMetadata"]["RequestId"],
            "latency_ms": round(latency_ms),
            "est_cost_usd": round(cost_fn(response), 6),
            "status": "OK",
        }
    )
    return response


# --------------------------------------------------------------------------------------
# 4. The three steps of the analysis
# --------------------------------------------------------------------------------------
def page_as_pdf(reader: PdfReader, page_index: int) -> bytes:
    """Textract's synchronous API reads single-page PDFs, so split the page out."""
    writer = PdfWriter()
    writer.add_page(reader.pages[page_index])
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def textract_page(pdf_bytes: bytes) -> str | None:
    response = call_aws(
        "textract",
        "detect_document_text",
        lambda r: PRICES["textract_page"],
        Document={"Bytes": pdf_bytes},
    )
    if response is None:
        return None
    lines = [b["Text"] for b in response["Blocks"] if b["BlockType"] == "LINE"]
    return "\n".join(lines)


def split_into_chunks(text: str) -> list[str]:
    """Group lines into chunks below Comprehend's size limit."""
    chunks, current = [], ""
    for line in text.split("\n"):
        candidate = f"{current}\n{line}" if current else line
        if len(candidate.encode("utf-8")) > MAX_CHUNK_BYTES and current:
            chunks.append(current)
            current = line
        else:
            current = candidate
    if current:
        chunks.append(current)
    return [c for c in chunks if len(c) >= MIN_CHUNK_CHARS]


def comprehend_chunk(text: str) -> dict | None:
    sentiment = call_aws(
        "comprehend",
        "detect_sentiment",
        lambda r: comprehend_cost(text),
        Text=text,
        LanguageCode="en",
    )
    phrases = call_aws(
        "comprehend",
        "detect_key_phrases",
        lambda r: comprehend_cost(text),
        Text=text,
        LanguageCode="en",
    )
    if sentiment is None or phrases is None:
        return None
    scores = sentiment["SentimentScore"]
    top_phrases = sorted(phrases["KeyPhrases"], key=lambda p: p["Score"], reverse=True)[:10]
    return {
        "sentiment": sentiment["Sentiment"],
        "positive": round(scores["Positive"], 4),
        "negative": round(scores["Negative"], 4),
        "neutral": round(scores["Neutral"], 4),
        "mixed": round(scores["Mixed"], 4),
        "key_phrases": "; ".join(p["Text"] for p in top_phrases),
    }


BEDROCK_SYSTEM = (
    "You are an equity analyst reading an excerpt of a beverage and snack company's annual report. "
    "Classify the excerpt. Answer with JSON only, no other text, in this format: "
    '{"theme": "<one theme from the list>", "summary": "<one sentence, max 25 words>"}. '
    "Themes: " + "; ".join(THEMES) + "."
)


def bedrock_theme(text: str) -> dict | None:
    assert BEDROCK_MODEL_ID in ALLOWED_BEDROCK_MODELS
    response = call_aws(
        "bedrock-runtime",
        "converse",
        bedrock_cost,
        modelId=BEDROCK_MODEL_ID,
        system=[{"text": BEDROCK_SYSTEM}],
        messages=[{"role": "user", "content": [{"text": text}]}],
        inferenceConfig={"maxTokens": 150, "temperature": 0},
    )
    if response is None:
        return None
    answer = response["output"]["message"]["content"][0]["text"]
    match = re.search(r"\{.*\}", answer, re.DOTALL)
    try:
        parsed = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        parsed = {}
    theme = parsed.get("theme", "Other")
    return {
        "theme": theme if theme in THEMES else "Other",
        "summary": str(parsed.get("summary", answer))[:300],
    }


def parse_pages(spec: str, total: int) -> list[int]:
    """'3-5, 9' -> [2, 3, 4, 8] (zero-based), limited to the document's pages."""
    pages = []
    for part in spec.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            first, last = part.split("-", 1)
            pages.extend(range(int(first), int(last) + 1))
        else:
            pages.append(int(part))
    return sorted({p - 1 for p in pages if 1 <= p <= total})


# --------------------------------------------------------------------------------------
# 5. User interface
# --------------------------------------------------------------------------------------
st.title("📊 FMCG Annual Report Analyzer")
st.caption(
    "What do Coca-Cola and PepsiCo emphasise in their annual reports, and how has their tone changed? "
    "Textract reads the pages, Comprehend scores sentiment and key phrases, Bedrock (Nova Lite) tags themes."
)
if st.sidebar.button("Log out"):
    st.session_state.authenticated = False
    st.rerun()

tab_run, tab_results = st.tabs(["1. Analyze a report", "2. Results"])

with tab_run:
    col1, col2, col3 = st.columns(3)
    company = col1.selectbox("Company", COMPANIES)
    year = col2.number_input("Fiscal year of the report", min_value=2015, max_value=2026, value=2024, step=1)
    section = col3.selectbox("Section", SECTIONS)

    uploaded = st.file_uploader("Annual report / 10-K (PDF)", type=["pdf"])
    if uploaded is not None:
        reader = PdfReader(io.BytesIO(uploaded.getvalue()))
        total_pages = len(reader.pages)
        st.write(f"The PDF has **{total_pages} pages**. Pick up to {MAX_PAGES_PER_RUN} pages per run.")
        page_spec = st.text_input("Pages to analyze (e.g. `14-17` or `14, 16, 20`)", value="1-3")

        try:
            selected = parse_pages(page_spec, total_pages)
        except ValueError:
            selected = []
            st.warning("Could not read the page list. Use numbers, commas and dashes.")

        if len(selected) > MAX_PAGES_PER_RUN:
            st.warning(f"That's {len(selected)} pages. Only the first {MAX_PAGES_PER_RUN} will be analyzed.")
            selected = selected[:MAX_PAGES_PER_RUN]

        est = len(selected) * PRICES["textract_page"] + len(selected) * 2 * 2 * comprehend_cost("x" * 3500)
        st.caption(f"Estimated cost of this run: about ${est:.3f} (Textract + Comprehend; Bedrock adds < $0.001 per chunk)")

        if st.button("Run analysis", type="primary", disabled=not selected):
            new_rows = []
            progress = st.progress(0.0, text="Starting…")
            for i, page_index in enumerate(selected, start=1):
                progress.progress((i - 1) / len(selected), text=f"Page {page_index + 1}: Textract")
                text = textract_page(page_as_pdf(reader, page_index))
                if not text:
                    continue
                for chunk_no, chunk in enumerate(split_into_chunks(text), start=1):
                    progress.progress((i - 1) / len(selected), text=f"Page {page_index + 1}, chunk {chunk_no}: Comprehend + Bedrock")
                    comp = comprehend_chunk(chunk)
                    theme = bedrock_theme(chunk)
                    if comp is None or theme is None:
                        continue
                    new_rows.append(
                        {
                            "company": company,
                            "year": int(year),
                            "section": section,
                            "source_file": uploaded.name,
                            "page": page_index + 1,
                            "chunk": chunk_no,
                            "chars": len(chunk),
                            **comp,
                            **theme,
                        }
                    )
            progress.progress(1.0, text="Done")
            st.session_state.results.extend(new_rows)
            st.success(f"Analyzed {len(selected)} pages into {len(new_rows)} text chunks.")
            if new_rows:
                st.dataframe(pd.DataFrame(new_rows), use_container_width=True, hide_index=True)

with tab_results:
    st.write(
        "Results live only in this browser session. **Download the CSV after each run** and save it as "
        "`data/results.csv` in the repo; the notebook builds the README charts from it."
    )
    earlier = st.file_uploader("Load an earlier results.csv to continue", type=["csv"], key="earlier")
    if earlier is not None and st.button("Add these rows"):
        st.session_state.results.extend(pd.read_csv(earlier).to_dict("records"))
        st.rerun()

    if st.session_state.results:
        df = pd.DataFrame(st.session_state.results)
        st.download_button("⬇️ Download results.csv", df.to_csv(index=False), "results.csv", "text/csv")
        st.dataframe(df, use_container_width=True, hide_index=True)

        c1, c2 = st.columns(2)
        c1.subheader("Average negative sentiment")
        c1.bar_chart(df.pivot_table(index="year", columns="company", values="negative", aggfunc="mean"))
        c2.subheader("Chunks per theme")
        c2.bar_chart(df.pivot_table(index="theme", columns="company", values="chunk", aggfunc="count").fillna(0))
    else:
        st.info("No results yet. Run an analysis in the first tab.")


# --------------------------------------------------------------------------------------
# 6. Under the hood: every AWS call of this session
# --------------------------------------------------------------------------------------
st.divider()
st.header("🔧 Under the hood")
if st.session_state.calls:
    calls = pd.DataFrame(st.session_state.calls)
    ok = calls[calls["status"] == "OK"]
    m1, m2, m3 = st.columns(3)
    m1.metric("AWS calls", len(calls))
    m2.metric("Successful", len(ok))
    m3.metric("Estimated cost", f"${calls['est_cost_usd'].sum():.4f}")
    st.dataframe(
        calls.groupby(["service", "operation"])
        .agg(calls=("status", "size"), successful=("status", lambda s: (s == "OK").sum()), cost_usd=("est_cost_usd", "sum"))
        .reset_index(),
        use_container_width=True,
        hide_index=True,
    )
    st.dataframe(calls.iloc[::-1], use_container_width=True, hide_index=True)
    st.download_button("⬇️ Download call log (aws_calls.csv)", calls.to_csv(index=False), "aws_calls.csv", "text/csv")
else:
    st.caption("No AWS calls yet in this session.")
st.caption(f"Region: {REGION} · Bedrock model: {BEDROCK_MODEL_ID} · Costs are estimates from the price table in the code.")
