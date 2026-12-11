#!/usr/bin/env bash
# End-to-end reproduction: download -> parse/label/features -> costs -> experiments -> figures.
set -euo pipefail
python scripts/download_iot23.py --set core
python scripts/download_medbiot.py
python -m gcids.build --dataset iot23
python -m gcids.build --dataset medbiot
python -m gcids.costs --pcap data/raw/iot23/CTU-IoT-Malware-Capture-34-1/capture.pcap \
    data/raw/iot23/CTU-IoT-Malware-Capture-3-1/capture.pcap data/raw/iot23/CTU-Honeypot-Capture-5-1/capture.pcap \
    data/raw/iot23/CTU-IoT-Malware-Capture-1-1/capture.pcap --limit 200000 --out results/costs.json
for ds in iot23 medbiot; do
  cap=20000; [ "$ds" = medbiot ] && cap=5000
  for e in paper ablation protocols loco depth explain merge; do
    python -m gcids.experiments $e --dataset $ds --cap $cap
  done
  python -m gcids.experiments cascade --dataset $ds --cap $cap --protocol temporal
  python -m gcids.experiments cascade --dataset $ds --cap $cap --protocol random
  python -m gcids.static_matched --dataset $ds
  python -m gcids.bench --dataset $ds          # run on an otherwise idle machine
  python -m gcids.plots --dataset $ds
done
python scripts/draw_overview.py
python -m gcids.report
python scripts/build_docx.py
python -m pytest -q
