# Submission guide

## What is in the submission package

| File | Purpose |
|---|---|
| `GroupCascade_overleaf.zip` | Overleaf project (IEEE Transactions template `IEEEtran`, journal mode): `main.tex`, section files, `refs.bib`, all figures as vector PDF + 600-dpi PNG. Compile it on Overleaf to get the IEEE PDF |
| `paper/GroupCascade_paper_draft.docx` | Word version of the same paper |
| `presentation/GroupCascade_presentation.pptx` | 17-slide presentation with speaker notes (File > Export > PDF in PowerPoint for a PDF copy) |
| `outputs/` | Terminal output of every step (tests, parsing, experiments, live demo) — see `outputs/README.md` |
| `results/`, `figures/` | All result files and figures |
| `data/raw/iot23/` | The 7 small IoT-23 captures used by the demo and tests (the rest: `scripts/download_*.py`) |
| `GroupCascade_processed_features.zip` (separate) | Extracted features of all 43 captures; unzip over this folder to rerun every experiment without downloading raw PCAPs |

## 1. Create the Overleaf project and the shareable link (about 2 minutes)

1. Sign in at <https://www.overleaf.com> (your institution may offer a free licence via "Log in with SSO").
2. **New Project → Upload Project →** select `GroupCascade_overleaf.zip`.
3. Open **Menu → Settings**: Compiler = **pdfLaTeX**, Main document = `main.tex`. Click **Recompile**.
4. In `main.tex`, replace `[DEPARTMENT]`, `[INSTITUTION]`, `[CITY]`, `[E-MAIL]`, `[FACULTY NAME]`. Recompile.
5. **Download PDF** (icon next to Recompile) — this is the IEEE-formatted PDF to submit.
6. **Share → Link sharing → Turn on → copy the "view only" link** — this is the Overleaf link to submit.

The sources were checked offline for undefined references, missing citations, missing figures,
unbalanced braces and non-ASCII characters (`python scripts/lint_tex.py overleaf`); they have not
been compiled locally because no TeX installation was available. If Overleaf reports an error, the
log names the file and line.

## 2. Plagiarism report (required: < 20 %)

A plagiarism report must come from an actual checker — it cannot be produced by hand or by an AI.
Use the tool your institution provides (Turnitin, iThenticate, Ouriginal/Urkund or DrillBit; many
Indian universities use DrillBit or Turnitin through the library or the guide):

* Upload the **Overleaf PDF**.
* Exclude the bibliography and quoted material if the tool allows (standard practice).
* The text was written fresh for this project, not copied from the base paper, but similarity is
  still expected in (a) the reference list, (b) standard phrases ("intrusion detection system",
  dataset descriptions), and (c) dataset/feature names. If the score is above 20 %, the report
  highlights the matching passages — paraphrase those passages in your own words and re-check.

## 3. AI-content report

Run the AI-detection report your institution specifies (Turnitin includes one). Be transparent:
large parts of the code and the manuscript text were drafted with an AI assistant (Claude) and the
experiments were run in this project. Many universities and IEEE require disclosing AI assistance;
IEEE's policy asks authors to name the AI system and the sections it was used for in the
acknowledgments. A suggested acknowledgment sentence:

> *The author used Claude (Anthropic) to assist with code development and with drafting and editing the
> manuscript; the author reviewed the experiments, results and text and takes responsibility for the content.*

Do not try to disguise AI-written text to defeat a detector; instead, read the paper carefully,
rewrite sections in your own words where you can, and make sure you can explain every method,
number and figure — that is what your faculty will assess.

## 4. Before presenting

* Fill in the guide name and department on slide 1 of the presentation.
* Run the live demo once beforehand (`python -m gcids.detect run --model models/groupcascade_iot23.pkl --pcap <capture>`; needs the IoT-23 data, see the project README).
