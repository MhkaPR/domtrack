# demo.py — domtrack 4-step product pipeline for Streamlit
#
# Install:
#   pip install streamlit "domtrack[llm,tables]" requests
#   playwright install chromium
#
# Run:
#   streamlit run demo.py
#   # then enter your GapGPT key in the sidebar (or export GAPGPT_API_KEY)

import html
import json
import os
import re
import requests
import streamlit as st
from pathlib import Path
from urllib.parse import urljoin

from pydantic import BaseModel, Field, ValidationError
from concurrent.futures import ThreadPoolExecutor, as_completed

from domtrack import TracerConfig, trace
from domtrack.capture import Recorder
from domtrack.tables import discover_tables, label_tables
from domtrack.tables.labeling import LabelConfig

# ──────────────────────────────────────────────────────────────
# Page
# ──────────────────────────────────────────────────────────────
st.set_page_config(page_title="domtrack product extractor", layout="wide")
st.title("🕷️ domtrack product extractor")

# ──────────────────────────────────────────────────────────────
# Sidebar settings
# ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.subheader("⚙️ Settings")
    api_key = st.text_input(
        "OPENAI API key",
        type="password",
        value=os.getenv("OPENAI_API_KEY", ""),
        help="Leave blank to skip the LLM step. Can also be set via OPENAI_API_KEY.",
    )
    api_base = st.text_input("LLM API base URL", value="https://api.gapgpt.app/v1")
    llm_model = st.text_input("LLM model", value=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    batch_size = st.number_input("Rows per LLM request", min_value=5, max_value=40, value=14)
    capture_ms = st.number_input(
        "Capture duration (ms)", min_value=3_000, max_value=60_000,
        value=20_000, step=1_000,
    )

# ──────────────────────────────────────────────────────────────
# Input
# ──────────────────────────────────────────────────────────────
urls_raw = st.text_area(
    "Paste one URL per line", height=120,
    placeholder="https://example.com/products\nhttps://shop.example.com/deals",
)
run = st.button("🚀 Crawl & extract", type="primary")

# ──────────────────────────────────────────────────────────────
# Placeholders  (log lives ABOVE the results, so status text
# does not appear under the cards)
# ──────────────────────────────────────────────────────────────
log_box     = st.empty()
status_box  = st.empty()
progress    = st.progress(0)
results_box = st.container()

_log_lines: list[str] = []
def log(msg: str):
    _log_lines.append(msg)
    log_box.markdown("\n".join(f"- {m}" for m in _log_lines))

def update_status(msg: str, pct: int):
    status_box.info(msg)
    progress.progress(pct)

# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────
def _unwrap(result):
    """discover_tables / label_tables may return a list OR { 'tables': [...] }."""
    if isinstance(result, dict):
        return result.get("tables", [])
    return result or []

# ──────────────────────────────────────────────────────────────
# Step 1 — capture
# ──────────────────────────────────────────────────────────────
def capture_trace(url: str) -> Path:
    cfg = TracerConfig(
        url=url, headless=True,
        duration_ms=capture_ms, snapshot_max_nodes=40_000,
    )
    return Path(Recorder(cfg).run().json_path)

# ──────────────────────────────────────────────────────────────
# Step 2 — discover + filter to price-bearing tables only
# ──────────────────────────────────────────────────────────────
def extract_tables(trace_path: Path):
    return _unwrap(discover_tables(trace.load_raw(trace_path)))

def has_price_column(table: dict) -> bool:
    for col in table.get("columns", []):
        feats = col.get("features") or {}
        if feats.get("is_currency"):
            return True
        hay = ((col.get("label") or "") + " " + (col.get("id") or "")).lower()
        if any(kw in hay for kw in ("price", "cost", "amount", "قیمت", "تومان")):
            return True
    return False

def filter_price_tables(tables):
    return [t for t in tables if isinstance(t, dict) and has_price_column(t)]

# ──────────────────────────────────────────────────────────────
# Step 4 — LLM cleaning + mapping (replaces classify_columns / rows_to_cards rules)
# Same client style as the pipeline's LlmClient: OpenAI-compatible
# /chat/completions, temperature 0, strict JSON schema, schema-validated output.
# ──────────────────────────────────────────────────────────────
class LlmError(Exception):
    pass


class ProductOut(BaseModel):
    row_index: int
    title: str
    price: str | None = Field(description="current price, ASCII digits only, no separators")
    image: str | None


class ProductBatch(BaseModel):
    products: list[ProductOut]


def _chat_json(system: str, user: str, stage: str) -> dict:
    base = (api_base or "").rstrip("/")
    if not base:
        raise LlmError("LLM base URL is not configured")

    def call(fmt):
        return requests.post(
            f"{base}/chat/completions",
            json={
                "model": llm_model,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}],
                "response_format": fmt,
                "temperature": 0,
            },
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=120,
        )

    try:
        # json_object is the safest across gateways; the schema is validated below.
        resp = call({"type": "json_object"})
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise LlmError(f"{stage}: {exc}") from exc

    body = resp.json()
    used = (body.get("usage") or {}).get("total_tokens", 0)
    st.session_state["tokens_used"] = st.session_state.get("tokens_used", 0) + used
    content = body["choices"][0]["message"]["content"]
    try:
        return ProductBatch.model_validate(json.loads(content)).model_dump(mode="json")
    except (ValueError, ValidationError) as exc:
        raise LlmError(f"{stage}: bad LLM response: {content[:200]}") from exc


_MAP_SYSTEM = (
    "You clean and map scraped product-listing rows. Each row is a dict keyed by column aliases "
    "(c0, c1, …); `legend` describes every alias (label / semantic_label, DOM path tail, "
    "attribute type). Map cells by MEANING using the legend and the values, never by fixed "
    "column order. Headers/values may be Persian or English. Produce DATA only.\n"
    "- Return one item per row that is a real purchasable product (echo row_index); skip "
    "non-product rows. Do not invent products.\n"
    "- title: the full product name with whitespace/zero-width characters cleaned. Prefer the "
    "visible heading text over duplicate title attributes.\n"
    "- price: the CURRENT selling price as ASCII digits only (convert Persian/Arabic-Indic "
    "digits, remove separators and currency words). If a row has two prices, the lower main one "
    "is the price, not the higher struck-through one. If the page states a scale (هزار تومان "
    "x1,000; میلیون تومان x1,000,000) multiply it out. Never use 0 or guess; null if no price.\n"
    "- image: the product image src copied verbatim (not an icon, not a link), else null.\n"
    'Return JSON: {"products": [{"row_index","title","price","image"}]}.'
)


def _short(v, limit=400):
    return v[:limit] + "…" if isinstance(v, str) and len(v) > limit else v


def _llm_map_table(table: dict, page_base: str) -> list[dict]:
    legend, alias = {}, {}
    for i, col in enumerate(table.get("columns", [])):
        a = f"c{i}"
        alias[col["id"]] = a
        legend[a] = {
            "label": col.get("semantic_label") or col.get("label"),
            "path_tail": " > ".join((col.get("path") or "").split(" > ")[-3:]),
            "attr": col.get("atype"),
        }

    rows = table.get("rows", [])
    jobs = []
    for start in range(0, len(rows), int(batch_size)):
        chunk = [
            {"row_index": start + i,
             **{alias[k]: _short(v) for k, v in r.items() if v is not None and k in alias}}
            for i, r in enumerate(rows[start:start + int(batch_size)])
        ]
        jobs.append(chunk)

    out: list[dict] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(
            _chat_json, _MAP_SYSTEM,
            json.dumps({"page": page_base, "legend": legend, "rows": chunk}, ensure_ascii=False),
            "product_mapping") for chunk in jobs]
        for fut in futs:
            try:
                out.extend(fut.result()["products"])
            except LlmError as exc:
                log(f"⚠️ LLM mapping batch failed: {exc}")
    return out


def rows_to_cards(tables, page_base: str) -> list[dict]:
    cards: list[dict] = []
    if not isinstance(tables, list):
        return cards
    if not api_key:
        log("⚠️ No API key — LLM mapping is required for Step 4")
        return cards

    for table in tables:
        if not isinstance(table, dict):
            continue
        for p in _llm_map_table(table, page_base):
            title = (p.get("title") or "").strip()
            if not title or not p.get("price"):
                continue
            image = p.get("image")
            image = urljoin(page_base, image) if image and not image.startswith("data:") else None
            cards.append({"title": title, "price": p["price"], "image": image})
    return cards


# ──────────────────────────────────────────────────────────────
# Card rendering
# ──────────────────────────────────────────────────────────────
_CARD_CSS = """
<style>
.pg{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:20px;margin-top:8px}
.pc{display:flex;flex-direction:column;border-radius:18px;overflow:hidden;
    background:rgba(128,128,128,.07);border:1px solid rgba(128,128,128,.22);
    box-shadow:0 2px 10px rgba(0,0,0,.07);transition:transform .18s ease,box-shadow .18s ease}
.pc:hover{transform:translateY(-4px);box-shadow:0 12px 28px rgba(0,0,0,.18)}
.pc-img{position:relative;height:210px;background:#fff;display:flex;align-items:center;justify-content:center;padding:16px}
.pc-img img{max-width:100%;max-height:100%;object-fit:contain}
.pc-ph{font-size:46px;opacity:.25}
.pc-idx{position:absolute;top:10px;left:10px;font-size:11px;font-weight:600;color:#555;
        background:rgba(0,0,0,.06);border-radius:999px;padding:2px 9px}
.pc-body{display:flex;flex-direction:column;gap:12px;padding:14px 16px 16px;flex:1}
.pc-title{font-size:14px;line-height:1.65;font-weight:600;min-height:3.3em;
          display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.pc-price{margin-top:auto;display:flex;align-items:baseline;justify-content:space-between;gap:8px;
          padding-top:10px;border-top:1px dashed rgba(128,128,128,.3)}
.pc-lbl{font-size:11px;opacity:.55;text-transform:uppercase;letter-spacing:.06em}
.pc-amt{font-size:20px;font-weight:800;color:#16a34a;font-variant-numeric:tabular-nums}
.pc-na{opacity:.5;font-size:14px}
</style>
"""


def _fmt_price(price) -> str:
    p = str(price or "").strip()
    return f"{int(p):,}" if p.isdigit() else p


def render_cards(cards: list[dict]) -> str:
    items = []
    for n, c in enumerate(cards, 1):
        title = html.escape(c["title"])
        img = c.get("image")
        pic = (f'<img src="{html.escape(img, quote=True)}" alt="{title}" loading="lazy" '
               f'referrerpolicy="no-referrer">' if img else '<span class="pc-ph">🛍️</span>')
        price = _fmt_price(c.get("price"))
        amt = f'<span class="pc-amt">{html.escape(price)}</span>' if price \
            else '<span class="pc-na">—</span>'
        items.append(
            f'<div class="pc"><div class="pc-img"><span class="pc-idx">#{n}</span>{pic}</div>'
            f'<div class="pc-body"><div class="pc-title" dir="auto" title="{title}">{title}</div>'
            f'<div class="pc-price"><span class="pc-lbl">Price</span>{amt}</div></div></div>'
        )
    return _CARD_CSS + '<div class="pg">' + "".join(items) + "</div>"


# ──────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────
if run and urls_raw.strip():
    urls = [u.strip() for u in urls_raw.splitlines() if u.strip()]
    all_cards: list[dict] = []

    for i, url in enumerate(urls, start=1):
        # Derive page base (scheme + host) so /p/... links become absolute
        try:
            parts     = url.split("/")
            page_base = f"{parts[0]}//{parts[2]}" if len(parts) > 2 else url
        except Exception:
            page_base = url

        try:
            update_status(f"[{i}/{len(urls)}] Step 1/3 · Capturing {url} …", 10)
            trace_path = capture_trace(url)

            update_status(f"[{i}/{len(urls)}] Step 2/3 · Discovering tables …", 30)
            tables = extract_tables(trace_path)
            total  = len(tables)
            tables = filter_price_tables(tables)
            log(f"📊 {url}: kept {len(tables)}/{total} tables (with price)")

            if not tables:
                log(f"⚠️ No price-bearing tables on {url}")
                continue

            update_status(f"[{i}/{len(urls)}] Step 3/3 · LLM cleaning + mapping …", 80)
            cards = rows_to_cards(tables, page_base)
            log(f"📦 {len(cards)} product card(s) built")

            all_cards.extend(cards)

        except Exception as exc:
            log(f"❌ {url}: {exc}")
            continue

    update_status(f"✅ Done.", 100)

    with results_box:
        if not all_cards:
            st.info("No product-like rows were extracted.")
        else:
            st.success(f"Extracted {len(all_cards)} product(s).")
            st.markdown(render_cards(all_cards), unsafe_allow_html=True)