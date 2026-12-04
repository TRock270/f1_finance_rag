# Were the low-confidence flags right? (run 2)

Run 2 had 5 low-confidence briefs out of 20. Tom's view after his review was that the model flagged them for good reasons. Claude then checked each "needs human check" note against the PDFs (the raw characters, not only the extracted text). Each note falls into one of three kinds:

- **Real:** a real ambiguity or gap a person should look at
- **FIA:** a real drafting slip in the FIA document
- **Ours:** caused by our own pipeline, not by the FIA text

| Brief | Note (short) | Kind | What we found |
|---|---|---|---|
| D2.1.1 | The change is inside a non-binding comment | Real | Correct. The A5.8.2 to A5.7.2 change sits in green text |
| D2.1.1 | Section A is not in the input, so it can't confirm A5.7.2 | Real | Correct. Only Section D is in the tool |
| D2.1.1 | The intro still says "A5.1.1 and A5.8" while the comment now says A5.7.2 | Real | The best catch of the run. Issue 08 changed exactly that intro reference (A5.8 to A5.7) |
| D6.1.1 | 50:50 split and "cannot be amended" are non-binding comments | Real | Correct (green text, checked by Tom in the PDF, pages D18 and D19) |
| D6.1.1 | The excerpts are cut off ("[...]") | Ours | The article (16,893 characters) was over our 12,000 limit and was cut to excerpts. Fixed in run 3: sent whole |
| D6.1.1 | Can't see where "Financial Regulations" was inserted in c.ii | Ours | Our excerpt code looked for the inserted words and found the first of many uses. Fixed in run 3 |
| D6.1.1 | "Regu lations" looks broken | FIA | The space characters are in the PDF's own text layer (Issue 07, p. 18) |
| D6.1.1 | Up to USD 6m of adjustments could fall in 2027 | Real | Correct arithmetic: q.i covers 2026+2027 and q.iii covers 2027+2028, each USD 3m. Tom asked the same question in his review |
| Def "Power Unit Transaction" | "Power Unit Manufacturer" is not defined in the input | Real | Correct. The scope question is fair |
| Def "Power Unit Transaction" | Space before the full stop ("Manufacturer .") | Ours | The PDF reads "Manufacturer ~~supplier~~." Removing the crossed-out word leaves the space behind |
| Def "Sustainability Initiative Costs" | "at any given point in time" reads oddly | Real | A fair question about how the 50-vehicle limit is counted |
| Def "Sustainability Initiative Costs" | What dropping "depreciation, impairment loss, and loss on disposal" means | Real | Correct. The phrase is struck in Issue 07 |
| Def "Sustainability Initiative Costs" | Stray space before ";" ("premises ;") | Ours (most likely) | A crossed-out run starts right after "premises"; removing it leaves a space |
| Def "BCDR" | "And &" in the title | FIA | In the PDF. D5.1.1.aa writes it without "&" |
| Def "BCDR" | "collocation", "a Cyberattacks", "and/or;", "disposal ," | FIA | All in the PDF (Issue 07, p. 42) |
| Def "BCDR" | BCDR Infrastructure, Cyberattack, Hazardous Event not defined; can't tell how the term is used | Real, fixed by design | All are defined in Issue 07 and the term is used in D5.1.1.aa. The model didn't get them. Run 3 adds this context |

**Result:** No note was wrong. Some similar notes are grouped into one row. Of the 16 rows, 9 point at a real ambiguity or gap, 3 at things that really are in the FIA PDF and 4 at problems in our own pipeline. Two of those four (the D6.1.1 excerpts) are fixed. The other two are the spaces left behind by crossed-out text. They are a known limitation and are not fixed, because changing the extraction now would change the text of briefs Tom has already approved.
