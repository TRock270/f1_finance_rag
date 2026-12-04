"""Step 2 of Reg-Change Radar: compare two issues article by article.

No AI here. Plain Python (difflib) finds every article that was added,
removed or changed, and the exact words that changed. This part is
deterministic: run it twice and you get the same answer.

Run:  python diff.py 06 07
      python diff.py 07 08
"""
import difflib
import json
import sys
from pathlib import Path

OUT = Path("out")
CONTEXT_WORDS = 8  # words of unchanged text shown around each change


def load(issue):
    return json.loads((OUT / f"issue_{issue}.json").read_text())["articles"]


def bare(text):
    """Text without spaces and hyphen variants (- \u2010 \u2011), for spotting formatting-only differences."""
    for ch in " -\u2010\u2011":
        text = text.replace(ch, "")
    return text


def word_changes(old_text, new_text):
    """List the changed word groups inside one article, with a little context."""
    old_words, new_words = old_text.split(), new_text.split()
    matcher = difflib.SequenceMatcher(a=old_words, b=new_words, autojunk=False)
    changes = []
    for op, a1, a2, b1, b2 in matcher.get_opcodes():
        if op == "equal":
            continue
        changes.append({
            "type": op,  # 'replace', 'delete' or 'insert'
            "old": " ".join(old_words[a1:a2]),
            "new": " ".join(new_words[b1:b2]),
            "before": " ".join(old_words[max(0, a1 - CONTEXT_WORDS):a1]),
            "after": " ".join(old_words[a2:a2 + CONTEXT_WORDS]),
        })
    return changes


def compare(old_issue, new_issue):
    old, new = load(old_issue), load(new_issue)
    results = []
    for art_id in list(old) + [k for k in new if k not in old]:
        a, b = old.get(art_id), new.get(art_id)
        if a and not b:
            status = "removed"
        elif b and not a:
            status = "added"
        elif " ".join(a["text"].split()) == " ".join(b["text"].split()):
            continue  # unchanged
        elif bare(a["text"]) == bare(b["text"]):
            # Only spaces or hyphen characters differ, e.g. 'Regu lations' -> 'Regulations'.
            # These are usually PDF reading quirks, not FIA edits.
            status = "formatting only"
        else:
            status = "changed"
        results.append({
            "article": art_id,
            "status": status,
            "old_page": a["page"] if a else None,
            "new_page": b["page"] if b else None,
            "old_last_page": a["last_page"] if a else None,
            "new_last_page": b["last_page"] if b else None,
            "old_text": a["text"] if a else "",
            "new_text": b["text"] if b else "",
            "changes": word_changes(a["text"] if a else "", b["text"] if b else ""),
            # Kept ONLY for the evaluation answer key. Never sent to the AI.
            "fia_marked_pink": bool(b and b["has_pink"]),
        })
    return results


def main():
    old_issue, new_issue = sys.argv[1], sys.argv[2]
    results = compare(old_issue, new_issue)
    path = OUT / f"diff_{old_issue}_{new_issue}.json"
    path.write_text(json.dumps({"old_issue": old_issue, "new_issue": new_issue, "articles": results},
                               indent=1, ensure_ascii=False))
    print(f"Issue {old_issue} -> {new_issue}: {len(results)} articles differ")
    for r in results:
        pink = "pink" if r["fia_marked_pink"] else "    "
        print(f"  {r['status']:<13} {pink}  {r['article']}  ({len(r['changes'])} edits)")


if __name__ == "__main__":
    main()
