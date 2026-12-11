"""Pipeline overview figure (figures/fig_overview.{png,pdf})."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42})
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

INK, INK2, LINE = "#0b0b0b", "#52514e", "#8a8984"
PAPER, NEW = "#e8f1fb", "#fdeee6"   # light tints of the categorical slots 1 (blue) and 2 (orange)
PAPER_E, NEW_E = "#2a78d6", "#eb6834"

fig, ax = plt.subplots(figsize=(7.2, 3.3))
ax.set_xlim(0, 100)
ax.set_ylim(0, 46)
ax.axis("off")


def box(x, y, w, h, title, sub, new=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                fc=NEW if new else PAPER, ec=NEW_E if new else PAPER_E, lw=1.1))
    ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=7.6, weight="bold", color=INK)
    ax.text(x + w / 2, y + h - 5.6, sub, ha="center", va="top", fontsize=6.2, color=INK2, linespacing=1.3)


def arrow(x0, y0, x1, y1):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=8, color=LINE, lw=1))


# top row: offline pipeline
box(1, 30, 17, 14, "Raw PCAP", "IoT-23, MedBIoT\n(public captures)")
box(22, 30, 18, 14, "Fast parser", "vectorised header\ndecode + IP-fragment\nreassembly")
box(44, 30, 18, 14, "Sessions", "Zeek ground truth /\nlabel-free sessioniser\n(+ merge t, k)")
box(66, 30, 33, 14, "Semantic feature groups", "B basic, F flags, S status,\nC communication, P payload,\nT* timing, Z* size, H* host context\n@ depth n = 1, 2, 3, 5, 8, full")
arrow(18.6, 37, 21.4, 37)
arrow(40.6, 37, 43.4, 37)
arrow(62.6, 37, 65.4, 37)
# bottom row: GroupCascade
box(1, 3, 22, 21, "Cost model*", "online extractor:\nmeasured µs/packet\nper group\n(B 0.37 ... P 2.43)", new=True)
box(27, 3, 22, 21, "CAGS*", "greedy path over\n(group set, depth)\nmax  ΔF1 / Δcost\non temporal validation", new=True)
box(53, 3, 46, 21, "GroupCascade inference*", "", new=True)
for i, (lbl, x) in enumerate((("S1\nB @1", 56), ("S2\nBC @2", 67), ("S3\n... @n", 78), ("Sk\nfull", 89))):
    ax.add_patch(FancyBboxPatch((x, 9.0), 8, 7.0, boxstyle="round,pad=0.25,rounding_size=0.8",
                                fc="white", ec=NEW_E, lw=0.9))
    ax.text(x + 4, 12.5, lbl, ha="center", va="center", fontsize=6.2, color=INK)
    if i < 3:
        arrow(x + 8.5, 12.5, x + 10.5, 12.5)
    ax.text(x + 4, 6.6, "exit if p≥τ" if i < 3 else "always decides", ha="center", va="center", fontsize=5.4, color=INK2)
ax.text(76, 17.9, "asymmetric gating: (τ_benign, τ_malicious)", ha="center", fontsize=6.0, color=INK2)
arrow(82.5, 29.4, 82.5, 24.8)
arrow(23.4, 13.5, 26.4, 13.5)
arrow(49.4, 13.5, 52.4, 13.5)
ax.text(1, 45.6, "Base-paper pipeline (re-implemented)", fontsize=6.5, color=PAPER_E, va="bottom")
ax.text(1, 25.6, "This work (*)", fontsize=6.5, color=NEW_E, va="bottom")
out = Path("figures")
out.mkdir(exist_ok=True)
fig.savefig(out / "fig_overview.png", dpi=600, bbox_inches="tight")
fig.savefig(out / "fig_overview.pdf", bbox_inches="tight")
print("ok")
