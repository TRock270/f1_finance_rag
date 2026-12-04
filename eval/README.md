# Evaluation: how we test Reg-Change Radar

**Test set:** `questions.csv` has 25 questions with known answers about what changed between Issues 05/06, 06/07 and 07/08 of Section D. Tom wrote the 25 questions and expected answers, with AI assistance.

**Where the answers come from:**
- The FIA's own pink change marks
- The deterministic diff (`diff.py`)
- Checks done by hand in the PDFs (strike-through, cover page)

The pink marks are only used as an answer key. The tool never sees them, so the test is not circular. Tom checked all 25 expected answers; `tom_verified` was set at his request.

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

Tom scored all 72 test answers himself: 25 Claude Projects, 25 NotebookLM, and 22 Radar. Codex's Approve/Edit/Reject brief reviews are separate AI assessments.

## Brief runs

| Folder | What changed | Reviewed? |
|---|---|---|
| `runs/run1_no_color/` | First run. The model could not see colors, so it read the green 50:50 text in D6.1.1 as a rule | No |
| `runs/run2_reviewed/` | Green text marked as `[NON-BINDING FIA COMMENT: ...]`. Tom reviewed all 20 briefs in the app on Dec 3, 2026 (evening, US Eastern): 20 approved, 0 edited, 0 rejected. The exports say Dec 4 because the cloud server used UTC; this is fixed now | Yes |
| `runs/run3_reviewed/` | 6 of the 20 briefs redone, all in Issue 06 to 07. **D6.1.1** is sent whole: run 2 cut it to excerpts and missed the c.ii change. The **5 new definitions** also get the articles that use the term (following the chain to D5.1.1.aa) and the other new definitions they use. The other 14 briefs are unchanged apart from page ranges in the citation. Tom's export covers 12 of the 16 Issue 06 to 07 briefs (11 approved, 1 edited: owner should include Legal & Compliance); 4 were left pending and there is no 07 to 08 export | Yes, 12 of 20 |
| `../out/` (run 4, final) | 9 briefs redone after the Codex second opinion: D2.1.1, From 2028 D6.1 and the 5 new definitions (06 to 07), From 2027 and From 2028 D6.1 (07 to 08). Fixes: the quote check now ignores our own green-text marker (D2.1.1 quoted our closing bracket), context passages are labelled new, changed or unchanged (run 3 called new Issue 07 provisions "unchanged", caused by prompt rule 8), the prompt gets page ranges, and the model is told not to explain why something changed unless the text says so | Yes, in `runs/run4_reviewed/`: Tom approved all 20. Codex reviewed the 9 redone briefs: 8 approved, 1 edit (BCDR Infrastructure: the summary dropped "outside the activation of a recovery activity"). Codex also found that the app's context caption still said "unchanged"; fixed |

**Second opinion:** `second_opinion.csv` is an independent AI review by Codex (OpenAI) of run 2 and run 3. Its "current" rows refer to run 3, now saved in `runs/run3_reviewed/` (SHA-256 checked). Run 2: 13 approve, 7 edit. Run 3: 11 approve, 9 edit. No rejects.

**Test answers:** `answers.md` holds the answers from Claude Projects (Claude Sonnet 5.5) and Gemini Notebook (NotebookLM) to the 25 questions. Both had the four Section D PDFs uploaded and this instruction: "Answer only from the uploaded FIA Section D documents. Cite the article and the issue number." `scores.csv` holds the scores. `radar_answers.md` copies what Radar shows for each question, built by `make_radar_answers.py`, so Radar can be scored with the same rubric.

**Legend check (Q24):** in Issues 05, 06 and 07, the date after "approved by the WMSC on" is that issue's own WMSC approval date. Issue 08 repeats Issue 07's date (23/06/2026) instead of its own (30/09/2026), so the answer key treats it as a copy slip. Issue 06's pink line also names itself ("relative to ... Iss 06") instead of Issue 05; Claude Projects found this one.

See `low_confidence_check.md` for a check of every low-confidence flag in run 2.
