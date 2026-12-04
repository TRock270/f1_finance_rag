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
import re
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

from llm import PROVIDERS, ask_json

OUT = Path("out")
PROMPT = Path("prompts/brief_prompt.txt").read_text()
OWNERS = ["Finance (cost cap reporting)", "Legal & Compliance", "Commercial",
          "Operations & IT", "Technical (car / power unit)", "HR & People"]
MAX_CHARS = 40000  # longer articles are cut around the changes (the longest today, D6.1.1, is ~17,000)
MAX_USES = 6  # for a new definition: at most this many passages that use the term


def today():
    """Today's date in US Eastern time (the cloud server runs on UTC)."""
    return datetime.now(ZoneInfo("America/New_York")).date().isoformat()


def squash(text):
    """Compare text with all spacing normalised."""
    return " ".join(text.split())


MARKER = "[NON-BINDING FIA COMMENT: "


def fia_only(text):
    """Remove our own green-text marker, so quotes are checked against the FIA's words.

    The marker is ours: "[NON-BINDING FIA COMMENT: " plus a closing "]". The
    green text inside can have its own brackets, so we count them to find the
    "]" that closes the marker.
    """
    out, i = [], 0
    while True:
        start = text.find(MARKER, i)
        if start < 0:
            return "".join(out) + text[i:]
        out.append(text[i:start])
        depth, j = 1, start + len(MARKER)
        while j < len(text) and depth:
            depth += {"[": 1, "]": -1}.get(text[j], 0)
            j += 1
        out.append(text[start + len(MARKER): j - 1 if depth == 0 else j])
        i = j


def window(text, changes, side):
    """Keep long articles short: send only the parts around each change."""
    if len(text) <= MAX_CHARS:
        return text
    parts = []
    for c in changes:
        # Search with the words just before the change, so a common phrase is found at the right place.
        changed = c["new"] if side == "new" else c["old"]
        anchor = f"{c['before']} {changed}".strip()
        i = text.find(anchor) if anchor else -1
        if i >= 0:
            parts.append(text[max(0, i - 800): i + 1500])
    return " [...] ".join(parts) or text[:MAX_CHARS]


def term_names(article_id):
    """'Def "Cyberattack"' -> ['Cyberattack']. Also the spelling without the FIA's stray '&'."""
    term = article_id[5:-1]
    names = [term, " ".join(re.sub(r"\s*&\s*", " ", term).split())]
    return list(dict.fromkeys(names))


def passage(text, name, width=700):
    """The part of an article around the first use of a term.

    A long article also keeps its first 300 characters, because the opening
    sentence often says what a list is (for example "must be excluded").
    """
    i = text.find(name)
    start, end = max(0, i - width), i + len(name) + width
    opening = text[:300] + " [...] " if start > 300 else ("..." if start else "")
    return opening + text[start:end] + ("..." if end < len(text) else "")


def where_used(item, articles):
    """For a new definition: which articles of the new issue use the term?

    A definition is often used only by another definition (for example
    'Cyberattack' is used in 'BCDR Infrastructure'), so we follow that chain
    until we reach the rule that matters, up to MAX_USES passages.
    """
    found, queue, seen = [], [item["article"]], {item["article"]}
    while queue and len(found) < MAX_USES:
        art_id = queue.pop(0)
        for name in term_names(art_id):
            for other_id, other in articles.items():
                if other_id in seen or name not in other["text"] or len(found) >= MAX_USES:
                    continue
                seen.add(other_id)
                found.append((other_id, name, other))
                if other_id.startswith("Def "):
                    queue.append(other_id)
    return found


def new_terms_used(item, new_definitions, articles):
    """Other definitions added in the same issue that this new definition uses."""
    return [(d, name, articles[d]) for d in new_definitions if d != item["article"]
            for name in term_names(d)[:1] if name in item["new_text"]]


def page_range(first, last):
    if not first:
        return "no page"
    return f"p. {first}" if not last or first == last else f"pp. {first}-{last}"


def build_user_prompt(item, old_issue, new_issue, uses=(), terms=(), status=None):
    status = status or {}

    def label(aid):
        return {"added": f"new in Issue {new_issue}", "changed": f"changed in Issue {new_issue}",
                "removed": "removed"}.get(status.get(aid), f"unchanged since Issue {old_issue}")

    edits = "\n".join(
        f"- {c['type']}: OLD \"{c['old']}\" -> NEW \"{c['new']}\" (context: ...{c['before']} | {c['after']}...)"
        for c in item["changes"]
    )
    return (
        f"ARTICLE: {item['article']}\n"
        f"STATUS FOUND BY DIFF: {item['status']}\n\n"
        f"OLD TEXT (Issue {old_issue}, PDF {page_range(item['old_page'], item.get('old_last_page'))}):\n{window(item['old_text'], item['changes'], 'old') or '(article did not exist)'}\n\n"
        f"NEW TEXT (Issue {new_issue}, PDF {page_range(item['new_page'], item.get('new_last_page'))}):\n{window(item['new_text'], item['changes'], 'new') or '(article removed)'}\n\n"
        f"WORD CHANGES FOUND BY DIFF:\n{edits}\n"
        + (f"\nWHERE ISSUE {new_issue} USES THIS DEFINED TERM (context for this brief):\n"
           + "\n".join(f"- {aid} ({label(aid)}; PDF {page_range(a['page'], a.get('last_page'))}), uses \"{name}\": {passage(a['text'], name)}" for aid, name, a in uses)
           + "\n" if uses else "")
        + (f"\nOTHER NEW DEFINITIONS IN ISSUE {new_issue} THAT THIS TEXT USES (context for this brief):\n"
           + "\n".join(f"- {aid} ({label(aid)}; PDF p. {a['page']}): {a['text']}" for aid, _, a in terms)
           + "\n" if terms else "")
    )


def check_quotes(brief, item):
    """Every quote must be found word for word in the FIA text. Returns a list of problems."""
    problems = []
    old, new = squash(fia_only(item["old_text"])), squash(fia_only(item["new_text"]))
    for c in brief.get("changes", []):
        if c.get("old_quote") and squash(c["old_quote"]) not in old:
            problems.append(f"Old quote not found in source: \"{c['old_quote'][:80]}\"")
        if c.get("new_quote") and squash(c["new_quote"]) not in new:
            problems.append(f"New quote not found in source: \"{c['new_quote'][:80]}\"")
    return problems


def citation(item, new_issue):
    if item["new_page"]:
        return f"FIA 2026 F1 Regulations, Section D, Issue {new_issue}, {item['article']} (PDF {page_range(item['new_page'], item['new_last_page'])})"
    return f"FIA 2026 F1 Regulations, Section D, {item['article']} (removed; was PDF {page_range(item['old_page'], item['old_last_page'])} in the old issue)"


def make_briefs(old_issue, new_issue, provider="claude", progress=None, only=None):
    """only: an optional set of article ids, to redo just those briefs."""
    diff = json.loads((OUT / f"diff_{old_issue}_{new_issue}.json").read_text())
    articles = json.loads((OUT / f"issue_{new_issue}.json").read_text())["articles"]
    status = {a["article"]: a["status"] for a in diff["articles"]}
    new_definitions = [a["article"] for a in diff["articles"] if a["status"] == "added" and a["article"].startswith("Def ")]
    todo = [a for a in diff["articles"] if a["status"] != "formatting only" and (not only or a["article"] in only)]
    briefs = []
    for n, item in enumerate(todo, start=1):
        if progress:
            progress(n, len(todo), item["article"])
        new_definition = item["status"] == "added" and item["article"].startswith("Def ")
        uses = where_used(item, articles) if new_definition else []
        terms = new_terms_used(item, new_definitions, articles) if new_definition else []
        brief, raw, cut_off = ask_json(provider, PROMPT, build_user_prompt(item, old_issue, new_issue, uses, terms, status))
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
        brief["citation"] = citation(item, new_issue)
        brief["context_articles"] = list(dict.fromkeys(aid for aid, _, _ in uses + terms))
        brief["diff_status"] = item["status"]
        brief["old_issue"], brief["new_issue"] = old_issue, new_issue
        brief["model"] = PROVIDERS[provider]["label"]
        brief["created"] = today()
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
