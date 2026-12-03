# Evaluation: how we test Reg-Change Radar

**Test set:** `questions.csv` has 25 questions with known answers about what changed between Issues 05/06, 06/07 and 07/08 of Section D.

**Where the answers come from:**
- The FIA's own pink change marks
- The deterministic diff (`diff.py`)
- Checks done by hand in the PDFs (strike-through, cover page)

The pink marks are only used as an answer key. The tool never sees them, so the test is not circular. Tom checks every answer himself and ticks `tom_verified`.

**Question types:**
- `change`: a real change; can the tool find and explain it?
- `unmarked`: a real change the FIA did **not** mark in pink
- `trap-deleted`: wording that is struck through; a tool reading raw PDF text may quote it as live
- `trap-nonbinding`: green comment text, which is not a rule
- `trap-legend`: copy slips in the FIA legend
- `version`: which issue made the change
- `classify`: is the change substantive or editorial?
- `control-nochange`: nothing changed, so any described change is a hallucination

**Scoring, per tool and per question (0 or 1 each):**

| Score | Meaning |
|---|---|
| correct | The answer matches the expected answer |
| right_article | Cites the right article |
| right_issue | Cites the right issue |
| hallucination | 1 if the answer states something not in the text (includes quoting deleted text as live) |

**Tools compared (Tool Fit Test / Build-Buy-Blend):**
1. Reg-Change Radar (Claude Sonnet 5.5 via OpenRouter)
2. Claude Projects (upload the PDFs, ask each question)
3. NotebookLM (upload the PDFs, ask each question)
4. Optional: Reg-Change Radar with Gemini free tier

Record the scores in `scores.csv`, using one row per tool and question.
