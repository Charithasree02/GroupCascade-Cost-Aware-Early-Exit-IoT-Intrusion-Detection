# Outputs of every step (real runs on this project)

| File | Produced by | What it shows |
|---|---|---|
| `01_tests.txt` | `python -m pytest -v` | 12 / 12 unit tests passed |
| `02_build_iot23.txt` | `python -m gcids.build --dataset iot23` | per capture: packets, sessions, % packets matched to ground truth, parse speed |
| `02_build_medbiot.txt` | `python -m gcids.build --dataset medbiot` | same for the 33 MedBIoT captures |
| `03_feature_group_costs.json` | `python -m gcids.costs ...` | measured cost (µs per packet) of each feature group |
| `04_experiments/<dataset>_<experiment>.txt` | `python -m gcids.experiments <experiment> --dataset <dataset>` | console log of experiments E1–E8 (CAGS search steps, per-seed scores, summaries) |
| `05_demo_mirai_34-1.txt` | `python -m gcids.detect run --pcap .../CTU-IoT-Malware-Capture-34-1/capture.pcap` | live detection on a Mirai capture: 4 275 alerts, decided at the 1st packet |
| `05_demo_benign_echo_5-1.txt` | `python -m gcids.detect run --pcap .../CTU-Honeypot-Capture-5-1/capture.pcap --quiet` | benign Amazon Echo traffic: 1 227 flows, 0 alerts |
| `06_result_tables.md` | `python -m gcids.report` | every result table (mean ± std over 5 seeds) |
| `07_efficiency_<dataset>.json` | `python -m gcids.bench --dataset <dataset>` | training time, model size, inference latency |

Figures are in `../figures/`, raw result files (CSV/JSON) in `../results/`.
The demo model was trained on all IoT-23 captures, so the demo shows how the online detector
operates; the held-out (fair) numbers are in `06_result_tables.md` and the paper.
