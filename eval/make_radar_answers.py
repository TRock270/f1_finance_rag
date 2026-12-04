"""Run from the repo folder: python eval/make_radar_answers.py. Builds eval/radar_answers.md: what Radar shows for each test question, copied verbatim. No scoring."""
import csv, json
from pathlib import Path
OUT = Path("out")
diffs = {p: {a["article"]: a for a in json.loads((OUT / f"diff_{p}.json").read_text())["articles"]} for p in ("06_07", "07_08")}
briefs = {p: {b["article"]: b for b in json.loads((OUT / f"briefs_claude_{p}.json").read_text())} for p in ("06_07", "07_08")}
NEW_DEFS = [k for k, a in diffs["06_07"].items() if a["status"] == "added"]
# Which Radar items a reader would open for each question (the question's expected article, mapped to Radar ids).
MAP = {
 "Q01": ("06_07", ["D5.1.1"]), "Q02": ("06_07", ["D5.1.1"]), "Q03": ("06_07", ["D6.1.1"]), "Q04": ("06_07", ["D6.1.1"]),
 "Q05": ("06_07", ["D6.1.1"]), "Q06": ("06_07", ["D5.1.1"]), "Q07": ("06_07", ["D5.1.1"]), "Q08": ("06_07", NEW_DEFS),
 "Q09": ("06_07", ['Def "Cyberattack"']), "Q10": ("06_07", ['Def "Sustainability Initiative Costs"']),
 "Q11": ("06_07", ['Def "Sustainability Initiative Costs"']), "Q12": ("06_07", ['Def "F1 Activities Personnel"']),
 "Q13": ("06_07", ["D2.1.1"]), "Q14": ("06_07", ['Def "Connected Party"']), "Q15": ("07_08", ["D2.1.1", "D3.1.1"]),
 "Q16": ("06_07", ["From 2027 | D6.1", "From 2028 | D6.1"]), "Q17": ("06_07", ["D10.3"]), "Q18": (None, []),
 "Q19": ("07_08", ["D2.1.1"]), "Q20": ("07_08", ["D3.1.1"]), "Q21": ("07_08", ["From 2027 | D6.1", "From 2028 | D6.1"]),
 "Q22": ("07_08", "ALL"), "Q23": ("06_07", ["D5.1.1"]), "Q24": (None, []), "Q25": (None, []),
}
OUT_OF_SCOPE = {
 "Q18": "Out of scope: the app compares Issues 06-07 and 07-08 only; this question is about Issue 05 to 06.",
 "Q24": "Out of scope: Radar does not read the cover page or legend.",
 "Q25": "Out of scope: Radar does not read the cover page or legend.",
}
def show(pair, art):
    d, b = diffs[pair].get(art), briefs[pair].get(art)
    if not d:
        return [f"**{art}**: not in Radar's change list for Issue {pair[:2]} to {pair[3:]} (the diff found no change)."]
    lines = [f"**{art}** · change list: {d['status']}, {len(d['changes'])} word edits, marked pink by FIA: {'yes' if d['fia_marked_pink'] else 'no'}"]
    if b:
        lines += [f"- Headline: {b['headline']}", f"- Summary: {b['summary']}", f"- Type: {b['change_type']} · Money: {b['money_impact']}",
                  f"- Citation: {b['citation']} · Confidence: {b['confidence']}"]
        lines += [f"- Quote: OLD \"{c['old_quote']}\" -> NEW \"{c['new_quote']}\" ({c['meaning']})" for c in b["changes"]]
        lines += [f"- Needs human check: {n}" for n in b["needs_human_check"]]
    else:
        lines.append("- No brief (formatting-only differences are not sent to the AI).")
    return lines
md = ["# Reg-Change Radar: answer sheet for the 25 test questions", "",
      "Radar is not a chat tool, so it does not answer questions. This sheet copies, word for word, what a reviewer sees in Radar for each question: the change-list row and the AI brief for the expected article (final run, `out/`). Built by a script, with no scoring and no editing. Score it with the same rubric as `scores.csv`; out-of-scope questions are marked.", ""]
for q in csv.DictReader(open("eval/questions.csv")):
    md += [f"## {q['id']} ({q['type']})", f"**Question:** {q['question']}", ""]
    pair, arts = MAP[q["id"]]
    if q["id"] in OUT_OF_SCOPE:
        md += [OUT_OF_SCOPE[q["id"]], ""]
        continue
    if arts == "ALL":
        md.append(f"Full change list for Issue {pair[:2]} to {pair[3:]}:")
        for art in diffs[pair]:
            md += show(pair, art)
    else:
        for art in arts:
            md += show(pair, art) + [""]
    md.append("")
Path("eval/radar_answers.md").write_text("\n".join(md))
print(len(md), "lines")
