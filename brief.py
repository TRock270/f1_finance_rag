"""Step 3 of Reg-Change Radar: the AI writes a change brief per changed article.

For every article the diff marked as added, removed or changed, we send the
old text, the new text and the exact word changes to the model. The model
returns a short brief as JSON. Then the code checks every quote: it must
appear word for word in the FIA text. A quote that does not is flagged as
"not found in source", so the human reviewer sees it at once.

Run:  python brief.py 06 07              (Claude via OpenRouter, the default)
      python brief.py 07 08 --gemini    (Gemini free tier)
"""
import json
import sys
from datetime import date
from pathlib import Path

from llm import PROVIDERS, ask_json

OUT = Path("out")
PROMPT = Path("prompts/brief_prompt.txt").read_text()
OWNERS = ["Finance (cost cap reporting)", "Legal & Compliance", "Commercial",
          "Operations & IT", "Technical (car / power unit)", "HR & People"]
MAX_CHARS = 12000  # very long articles (like the D5.1.1 exclusions list) are cut around the changes


def squash(text):
    """Compare text with all spacing normalised."""
    return " ".join(text.split())


def window(text, changes, side):
    """Keep long articles short: send only the parts around each change."""
    if len(text) <= MAX_CHARS:
        return text
    parts = []
    for c in changes:
        anchor = c["new"] if side == "new" and c["new"] else c["before"] or c["old"]
        i = text.find(anchor[:60]) if anchor else -1
        if i >= 0:
            parts.append(text[max(0, i - 800): i + 1500])
    return " [...] ".join(parts) or text[:MAX_CHARS]


def build_user_prompt(item, old_issue, new_issue):
    edits = "\n".join(
        f"- {c['type']}: OLD \"{c['old']}\" -> NEW \"{c['new']}\" (context: ...{c['before']} | {c['after']}...)"
        for c in item["changes"]
    )
    return (
        f"ARTICLE: {item['article']}\n"
        f"STATUS FOUND BY DIFF: {item['status']}\n\n"
        f"OLD TEXT (Issue {old_issue}, PDF page {item['old_page']}):\n{window(item['old_text'], item['changes'], 'old') or '(article did not exist)'}\n\n"
        f"NEW TEXT (Issue {new_issue}, PDF page {item['new_page']}):\n{window(item['new_text'], item['changes'], 'new') or '(article removed)'}\n\n"
        f"WORD CHANGES FOUND BY DIFF:\n{edits}\n"
    )


def check_quotes(brief, item):
    """Every quote must be found word for word in the FIA text. Returns a list of problems."""
    problems = []
    old, new = squash(item["old_text"]), squash(item["new_text"])
    for c in brief.get("changes", []):
        if c.get("old_quote") and squash(c["old_quote"]) not in old:
            problems.append(f"Old quote not found in source: \"{c['old_quote'][:80]}\"")
        if c.get("new_quote") and squash(c["new_quote"]) not in new:
            problems.append(f"New quote not found in source: \"{c['new_quote'][:80]}\"")
    return problems


def make_briefs(old_issue, new_issue, provider="claude", progress=None):
    diff = json.loads((OUT / f"diff_{old_issue}_{new_issue}.json").read_text())
    todo = [a for a in diff["articles"] if a["status"] != "formatting only"]
    briefs = []
    for n, item in enumerate(todo, start=1):
        if progress:
            progress(n, len(todo), item["article"])
        brief, raw, cut_off = ask_json(provider, PROMPT, build_user_prompt(item, old_issue, new_issue))
        if brief is None:
            brief = {"article": item["article"], "headline": "AI answer could not be read",
                     "summary": raw[:500], "changes": [], "confidence": "low",
                     "needs_human_check": ["The model's answer was cut off (too long)." if cut_off
                                           else "The model did not return valid JSON."]}
        # Use our own article id (the model sometimes drops prefixes like 'From 2027 | ').
        brief["article"] = item["article"]
        # Map the owner onto the fixed list, e.g. 'Finance' -> 'Finance (cost cap reporting)'.
        owner = str(brief.get("owner") or "")
        brief["owner"] = next((o for o in OWNERS if owner and o.lower().startswith(owner.split(" (")[0].lower())), owner or "unsure")
        brief["quote_check"] = check_quotes(brief, item)
        brief["citation"] = f"FIA 2026 F1 Regulations, Section D, Issue {new_issue}, {item['article']} (PDF p. {item['new_page'] or item['old_page']})"
        brief["diff_status"] = item["status"]
        brief["old_issue"], brief["new_issue"] = old_issue, new_issue
        brief["model"] = PROVIDERS[provider]["label"]
        brief["created"] = date.today().isoformat()
        briefs.append(brief)
    return briefs


def main():
    old_issue, new_issue = sys.argv[1], sys.argv[2]
    provider = "gemini" if "--gemini" in sys.argv else "claude"
    briefs = make_briefs(old_issue, new_issue, provider,
                         progress=lambda n, total, art: print(f"[{n}/{total}] {art}"))
    path = OUT / f"briefs_{provider}_{old_issue}_{new_issue}.json"
    path.write_text(json.dumps(briefs, indent=1, ensure_ascii=False))
    flagged = sum(1 for b in briefs if b["quote_check"])
    print(f"Saved {len(briefs)} briefs to {path}. {flagged} have quotes that need checking.")


if __name__ == "__main__":
    main()
