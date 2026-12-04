"""Reg-Change Radar: the web app (Streamlit).

The app shows what changed between two FIA Section D issues and the AI's
draft briefs. A human approves, edits or rejects each brief. Nothing is sent
anywhere: the reviewer downloads the approved briefs at the end
(Autonomy Dial setting 3: create a draft, but do not send or finalize).

Run on your Mac:  streamlit run app.py
"""
import difflib
import html
import json
import os
from pathlib import Path

import streamlit as st

from brief import OWNERS, make_briefs, page_range, today
from llm import PROVIDERS

OUT = Path(__file__).parent / "out"
PAIRS = {"Issue 06 → Issue 07 (25 Jun 2026)": ("06", "07"),
         "Issue 07 → Issue 08 (1 Oct 2026)": ("07", "08")}
DISCLAIMER = "Unofficial student project, not affiliated with Williams, the FIA or Formula 1."
# Look only (colors and fonts are in .streamlit/config.toml). Hides Streamlit's top line and Deploy button.
STYLE = """<style>
[data-testid="stDecoration"], .stAppDeployButton, footer {display: none;}
.stApp {font-variant-numeric: tabular-nums;}
[data-testid="stSidebar"] [data-testid="stSelectbox"] input {font-size: 0.875rem; font-stretch: 85%;}
</style>"""

st.set_page_config(page_title="Reg-Change Radar", layout="wide")
st.html(STYLE)


def load_json(name):
    path = OUT / name
    return json.loads(path.read_text()) if path.exists() else None


def highlight(old, new):
    """Old vs new text with deleted words struck through in red and new words in green.

    The colours are see-through, so they turn dark in dark mode and light in
    light mode, and the text stays readable in both.
    """
    a, b = old.split(), new.split()
    parts = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            parts.append(html.escape(" ".join(a[a1:a2])))
        if op in ("delete", "replace"):
            parts.append(f"<del style='background:rgba(220,55,50,0.40)'>{html.escape(' '.join(a[a1:a2]))}</del>")
        if op in ("insert", "replace"):
            parts.append(f"<ins style='background:rgba(40,165,85,0.38);text-decoration:none'>{html.escape(' '.join(b[b1:b2]))}</ins>")
    return " ".join(parts)


def secret(name):
    try:
        return os.getenv(name) or st.secrets.get(name)
    except Exception:
        return os.getenv(name)


# ---------- Sidebar ----------
st.sidebar.title("Reg-Change Radar")
st.sidebar.caption("Tracks changes in the FIA 2026 F1 Financial Regulations (Section D).")
pair_label = st.sidebar.selectbox("Compare", list(PAIRS))
old_issue, new_issue = PAIRS[pair_label]
reviewer = st.sidebar.text_input("Reviewer name", placeholder="Your name")
st.sidebar.warning(DISCLAIMER)

diff = load_json(f"diff_{old_issue}_{new_issue}.json")
key = f"briefs_{old_issue}_{new_issue}"
if key not in st.session_state:
    st.session_state[key] = load_json(f"briefs_claude_{old_issue}_{new_issue}.json") or []
briefs = st.session_state[key]

with st.sidebar.expander("Generate new briefs (live)"):
    st.caption("Password protected, so visitors cannot spend API credits. Uses "
               f"**{PROVIDERS['gemini']['label']}**. The test scores in the report are for Claude, not Gemini.")
    password = st.text_input("Password", type="password")
    if st.button("Run live"):
        if not secret("APP_PASSWORD") or password != secret("APP_PASSWORD"):
            st.error("Wrong password.")
        else:
            bar = st.progress(0.0)
            try:
                st.session_state[key] = make_briefs(old_issue, new_issue, "gemini",
                                                    progress=lambda n, t, a: bar.progress(n / t, text=a))
                st.session_state.pop(f"decisions_{old_issue}_{new_issue}", None)
                st.rerun()
            except Exception as e:
                st.error(f"Live run failed: {e}")

# ---------- Main page ----------
st.title(f"What changed: Issue {old_issue} → Issue {new_issue}")
if not diff:
    st.error("No diff found. Run extract.py and diff.py first.")
    st.stop()

arts = diff["articles"]
real = [a for a in arts if a["status"] != "formatting only"]
unmarked = [a for a in real if not a["fia_marked_pink"]]
st.write(f"**{len(real)}** articles changed (plus {len(arts) - len(real)} formatting-only fixes). "
         f"**{len(unmarked)}** of them are **not** marked in pink by the FIA.")

tab_list, tab_text, tab_briefs, tab_export = st.tabs(["Change list", "Old vs new text", "AI briefs (review)", "Approved briefs"])

with tab_list:
    st.dataframe([{"Article": a["article"], "Status": a["status"], "Word edits": len(a["changes"]),
                   "Marked pink by FIA": "yes" if a["fia_marked_pink"] else "NO",
                   "PDF page (new)": a["new_page"]} for a in arts], width="stretch", hide_index=True)
    st.caption("Found by plain Python (difflib) on text with crossed-out words removed. No AI in this step.")

with tab_text:
    pick = st.selectbox("Article", [a["article"] for a in arts])
    a = next(x for x in arts if x["article"] == pick)
    old_pages = f"PDF {page_range(a['old_page'], a.get('old_last_page'))}" if a["old_page"] else "none"
    new_pages = f"PDF {page_range(a['new_page'], a.get('new_last_page'))}" if a["new_page"] else "none"
    st.markdown(f"**{a['status']}** · old: {old_pages} · new: {new_pages}")
    st.markdown(f"<div style='line-height:1.6'>{highlight(a['old_text'], a['new_text'])}</div>", unsafe_allow_html=True)

with tab_briefs:
    if not briefs:
        st.info("No briefs yet. Run `python brief.py 06 07` on your Mac, or use the live button.")
    dec_key = f"decisions_{old_issue}_{new_issue}"
    decisions = st.session_state.setdefault(dec_key, {})
    for i, b in enumerate(briefs):
        flag = " ⚠️" if b.get("quote_check") or b.get("confidence") == "low" else ""
        with st.expander(f"{b.get('article')}: {b.get('headline', '')}{flag}"):
            st.caption(f"{b.get('citation', '')} · {b.get('model', '')} · confidence: {b.get('confidence', '?')}")
            st.write(b.get("summary", ""))
            if b.get("context_articles"):
                st.caption("Context the AI also got (other articles that use or define these terms; each is labelled new, changed or unchanged in the AI prompt): "
                           + ", ".join(b["context_articles"]))
            for c in b.get("changes", []):
                st.markdown(f"- **Old:** {c.get('old_quote') or '(none)'}  \n  **New:** {c.get('new_quote') or '(none)'}  \n  {c.get('meaning', '')}")
            st.markdown(f"**Type:** {b.get('change_type', '?')} · **Money:** {b.get('money_impact', '?')}  \n"
                        f"**Suggested owner:** {b.get('owner', '?')} ({b.get('owner_reason', '')})")
            for p in b.get("quote_check", []):
                st.error(p)
            for p in b.get("needs_human_check", []):
                st.warning(p)
            choice = st.radio("Decision", ["Pending", "Approve", "Edit", "Reject"], key=f"d{i}{key}", horizontal=True)
            text, owner = b.get("summary", ""), b.get("owner", "")
            if choice == "Edit":
                text = st.text_area("Edited summary", text, key=f"t{i}{key}")
                owner = st.selectbox("Owner", OWNERS, index=OWNERS.index(owner) if owner in OWNERS else 0, key=f"o{i}{key}")
            note = st.text_input("Reviewer note (optional)", key=f"n{i}{key}")
            decisions[b.get("article")] = {"decision": choice, "summary": text, "owner": owner, "note": note, "brief": b}

with tab_export:
    done = {k: v for k, v in st.session_state.get(f"decisions_{old_issue}_{new_issue}", {}).items() if v["decision"] in ("Approve", "Edit")}
    rejected = [k for k, v in st.session_state.get(f"decisions_{old_issue}_{new_issue}", {}).items() if v["decision"] == "Reject"]
    st.write(f"{len(done)} approved or edited · {len(rejected)} rejected")
    lines = [f"# Approved change briefs: Section D, Issue {old_issue} to Issue {new_issue}",
             f"Reviewer: {reviewer or '(not given)'} · Date: {today()}", f"_{DISCLAIMER}_", ""]
    for art, v in done.items():
        b = v["brief"]
        lines += [f"## {art}: {b.get('headline', '')}", v["summary"], "",
                  f"- Owner: {v.get('owner') or b.get('owner', '?')}", f"- Citation: {b.get('citation', '')}",
                  f"- Decision: {v['decision']}" + (f" ({v['note']})" if v["note"] else ""), f"- Drafted by: {b.get('model', '')}", ""]
    if rejected:
        lines += ["## Rejected", ", ".join(rejected)]
    report = "\n".join(lines)
    st.markdown(report)
    st.download_button("Download approved briefs (.md)", report, file_name=f"approved_briefs_{old_issue}_{new_issue}.md",
                       disabled=not reviewer, help="Enter your reviewer name in the sidebar first.")
