# GroupCascade — cost-aware, early, leakage-audited IoT intrusion detection

Extension of **He et al., "A Lightweight and Efficient IoT Intrusion Detection Method Based on
Feature Grouping", IEEE IoT Journal 11(2):2935–2949, 2024** (the *base paper*), evaluated end-to-end
on **real public PCAPs** — IoT-23 (Stratosphere Lab; 10 captures, Zeek ground truth) and MedBIoT
(TalTech; 33 fine-grained captures, one of the base paper's own datasets). 2.6 GB, 10.5 M packets,
2.6 M labelled sessions. **No synthetic data is used anywhere.**

* Paper draft: [`paper/GroupCascade_paper_draft.docx`](paper/GroupCascade_paper_draft.docx) (Word) and
  [`paper/main.tex`](paper/main.tex) (IEEEtran LaTeX — upload the `paper/` and `figures/` folders to Overleaf).
* All numbers: [`results/tables.md`](results/tables.md); figures: `figures/`.

## Headline results (temporal split, mean of 5 seeds)

| | IoT-23 | MedBIoT |
|---|---|---|
| Base paper reproduced under its own protocol (random split, RF) | 0.9994 macro-F1 | 0.9943 |
| Ports + TTL **alone**, random split → temporal split | 0.984 → 0.796 | 0.948 → 0.897 |
| Paper groups without identifiers (temporal) | 0.872 | 0.990 |
| All groups (ours) without identifiers (temporal) | **0.993** | 0.996 |
| Macro-F1 at the **first packet**: paper groups → all groups | 0.775 → **0.971** | 0.873 → **0.989** |
| **GroupCascade** macro-F1 / FPR | 0.992 / 0.16 % | 0.989 / 0.11 % |
| Extraction cost per flow: cascade vs paper features vs all groups | **17.5** vs 58.7 vs 100.5 µs | **5.6** vs 93.8 vs 150.4 µs |
| Mean time to decision: cascade vs full sessions | **3.2 s** vs 8.1 s | **0.29 s** vs 26.1 s |
| Flows decided at the first packet | 61 % | 44–62 % |
| Cascade vs static model with the same extraction budget | wins 19 / 20 runs (both datasets) | |

Honest caveats (also in the paper): the cascade is 0.3 (IoT-23) / 0.7 (MedBIoT) macro-F1 points
below the best full-session model; CAGS training takes ~2 min instead of seconds; detecting an
entirely unseen malware family (leave-one-capture-out) is limited for **every** feature set.

## What is new compared with the base paper

| | Base paper | This work |
|---|---|---|
| Feature groups (B, F, S, C, P) | used **post hoc** to explain attacks | used **at inference time** as a priced resource |
| Feature cost | not modelled | measured per group (µs/packet) with an online extractor |
| When a flow is classified | after the whole session | as soon as confident — often at the **1st packet** |
| Choosing features | per-feature F1 > 30 % ablation (keeps 28–34 of 43 features) | **CAGS**: greedy cost-aware group/depth selection |
| Groups | B F S C P | + **T** timing, **Z** size/shape, **H** causal cross-flow host context |
| Gating | – | **asymmetric** thresholds (benign / malicious) with an FPR constraint, tuned on **temporal** validation |
| Evaluation | random 70/30 split, 10-fold CV | + de-duplicated test, **temporal split**, **leave-one-capture/device-out**, identifier-shortcut audit, McNemar tests, 5 seeds |

## What changed compared with the previous implementation (`IS-PRO1`)

| IS-PRO1 | this repository |
|---|---|
| all results on a synthetic CSV (`dataset_generator.py`); real datasets never parsed | 43 real captures parsed; labels aligned to released ground truth (99.98–100 % of packets) |
| feature extractor filled ~40 fields, some hard-coded (`PT_status = "ACTIVE"`) | 71 features in 8 groups; online and offline extractors verified identical on real traffic |
| router + experts novelty evaluated only on synthetic data | GroupCascade with measured costs, ablations, cost-matched baselines and significance tests |
| random split only; several CLI commands were stubs | four evaluation protocols; every experiment runnable from the CLI; 12 unit tests |

## Repository layout

```
gcids/
  pcap.py         fast vectorised libpcap parser (+ IP-fragment reassembly, DPI-lite app signatures)
  labels.py       IoT-23 Zeek conn.log.labeled reader, class mapping
  features.py     packet->session assignment, grouped features at any packet depth, host context,
                  label-free sessioniser (MedBIoT), base-paper session merging (t, k)
  groups.py       feature-group registry (paper groups B F S C P + new T Z H)
  stream.py       online per-packet extractor (one state machine per group)
  costs.py        measured per-group acquisition cost
  cascade.py      GroupCascade + CAGS + asymmetric gating
  data.py         dataset assembly, random / temporal / leave-one-out protocols
  models.py       DT, RF, KNN, XGB (paper) + MLP; metrics
  experiments.py  E1–E8 (see below); static_matched.py, bench.py
  plots.py, report.py   figures and tables from the result files
  detect.py       train a deployable cascade; run it online over a PCAP
scripts/          dataset downloaders, reproduce.sh, draw_overview.py, build_docx.py
tests/            unit tests (hand-crafted packets) + online/offline consistency on real traffic
results/  figures/  paper/
```

## Quick start

```bash
pip install -r requirements.txt
python scripts/download_iot23.py            # ~1 GB, no login needed
python scripts/download_medbiot.py          # ~2 GB
python -m gcids.build --dataset iot23
python -m gcids.build --dataset medbiot
python -m pytest -q                         # 12 tests
bash scripts/reproduce.sh                   # everything (several hours on a laptop)
```

Live demo (online, packet by packet):

```bash
python -m gcids.detect train --dataset iot23 --out models/groupcascade_iot23.pkl
python -m gcids.detect run --model models/groupcascade_iot23.pkl --pcap data/raw/iot23/CTU-IoT-Malware-Capture-34-1/capture.pcap
```

## Experiments

| ID | Question | Output |
|---|---|---|
| E1 | Does the base-paper pipeline reproduce on real PCAPs? (random split, 10-fold CV, DT/RF/KNN/XGB/MLP) | `e1_*.csv` |
| E2 | Base-paper effective-feature ablation (F1 > 30 %, control-group re-ablation at 50 %) | `e2_*.{csv,json}` |
| E3 | How much of the score is leakage / identifier shortcut? random vs de-duplicated vs temporal | `e3_protocols.csv` |
| E4 | Does it generalise to an unseen capture / device / malware family? | `e4_loco.csv` |
| E5 | How early can each group detect? (group × packet depth) | `e5_depth.csv` |
| E6 | GroupCascade vs baselines, budget-matched static model, depth-only / group-only ablations, McNemar | `e6_*` |
| E7 | Which group drives each attack class? (group-level SHAP) | `e7_*.csv` |
| E8 | Base-paper session merging k | `e8_merge.csv` |
| – | Efficiency on an idle machine (train time, size, inference µs) | `bench_efficiency.json` |

## Data notes

* IoT-23 labels come from the dataset's Zeek logs (`data/processed/iot23/*/stats.json` records the match rate).
  Per (capture, class) at most 20 000 sessions are sampled for IoT-23 and 5 000 for MedBIoT
  (the base paper caps at 10 000 per attack).
* MedBIoT labels are per capture file (as released); Torii yields only ~120 long-lived sessions.
* Costs are measured on a Python reference extractor; absolute µs will be lower in C — the cascade
  uses only the ratios between groups.
* The base paper's Bot-IoT and MQTT-IoT-IDS2020 require registration and are not included.
