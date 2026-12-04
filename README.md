# Reg-Change Radar

*Unofficial student project, not affiliated with Williams, the FIA or Formula 1.*

Reg-Change Radar compares two issues of the FIA 2026 Formula 1 Financial Regulations (Section D, F1 Teams). It lists every article that changed, and an AI model drafts a short change brief for each one with a citation and a suggested owner. A person then approves, edits or rejects each brief. The tool never sends anything on its own.

I built it as the final project for BUAN 415, Introduction to Generative AI, at Lehigh University (Fall 2026). The use case is the finance and compliance team of an F1 team: Section D had 8 issues between October 2024 and October 2026, and someone has to read each one, find what changed and tell the right department.

Live demo: https://reg-change-radar.streamlit.app

## How it works

1. `extract.py` reads each PDF character by character with pdfplumber. The FIA shows deleted words as text with a thin line drawn through it. In the text layer those words are still there, so a normal PDF reader (or a chatbot reading the raw PDF) sees "Power Unit Manufacturer supplier" where the rule now says "Power Unit Manufacturer". The script removes every character that has a strike line through its middle, then splits the text into articles and definitions. Green text, which the FIA uses for comments that are not rules, is wrapped in `[NON-BINDING FIA COMMENT: ...]` because the model can't see colors.
2. `diff.py` compares two issues article by article with Python's difflib. There is no AI in this step, so the list of changes is exact and repeatable.
3. `brief.py` sends each changed article (old text, new text, word changes) to the model with the prompt in `prompts/brief_prompt.txt`. A new definition also gets the articles that use the term, because a definition on its own says little about what it does. The model returns JSON. The code then checks that every quote appears word for word in the FIA text and flags any quote that does not.
4. `app.py` is the Streamlit app for review. The reviewer downloads the approved briefs as a Markdown file.

Models: the demo briefs in `out/` are made with Claude Sonnet 5.5 through OpenRouter (first run 3 Dec 2026). The password-protected live button in the deployed app uses Google's free Gemini tier instead, so visitors can't spend paid credits. Google's terms say free-tier prompts may be used to improve its products and may be read by human reviewers, which is fine for public FIA text and not acceptable for a team's own cost data.

## What the diff found

- Issue 06 to 07: 16 articles changed, including a new BCDR exclusion of up to USD 1.5m (D5.1.1.aa), a new USD 3m Power Unit adjustment (D6.1.1.q) and five new definitions.
- Issue 07 to 08: mostly renumbered cross-references (A5.8 to A5.7).
- Some real changes are not marked pink by the FIA. One example is the Appendix D2 item that Issue 07 relabels from q to r (marked) and Issue 08 changes back to q in black text.
- The legend on Issue 08's cover still carries text from earlier issues (it says black text is unchanged from Iss 06 and gives the WMSC date of Issue 07).

## Run it yourself

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then paste your keys into .env
python extract.py             # PDFs in data/ -> out/issue_XX.json
python diff.py 06 07          # -> out/diff_06_07.json
python brief.py 06 07         # -> out/briefs_claude_06_07.json (needs OPENROUTER_API_KEY)
streamlit run app.py
```

For Streamlit Community Cloud, add `GEMINI_API_KEY` and `APP_PASSWORD` under the app's Secrets. The app works without them in demo mode.

## Evaluation

`eval/questions.csv` has 25 questions with known answers, including trap questions on deleted text, non-binding green text and changes the FIA did not mark. See `eval/README.md`.

## Data

The PDFs in `data/` are © FIA and come from the FIA's public regulations page (https://www.fia.com/regulation/category/110). See `data/SOURCE.md`. Always check fia.com for the current issue. This tool is a drafting aid and not legal or compliance advice.
