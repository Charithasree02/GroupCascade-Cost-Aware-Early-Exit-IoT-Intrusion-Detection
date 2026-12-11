"""Paper figures from the result files.   python -m gcids.plots --dataset iot23"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

# validated categorical order (fixed, never cycled) + one-hue sequential ramp
CAT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
SEQ = LinearSegmentedColormap.from_list("blues", ["#f2f7fd", "#a9c9f0", "#2a78d6", "#0d3a73"])

plt.rcParams.update({
    # sized for IEEE two-column print: column = 3.5 in, page = 7.16 in; figures are drawn at
    # their printed width so 8-pt text stays 8 pt in the PDF
    "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "savefig.dpi": 600,
    "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.bbox": "tight", "figure.facecolor": "white", "font.family": "DejaVu Sans",
})


def load_e6(res):
    import glob
    return pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(res / "e6_cascade_*.csv")))], ignore_index=True)


def load_e6_details(res):
    import glob
    out = {}
    for f in sorted(glob.glob(str(res / "e6_cascade_details_*.json"))):
        out.update(json.loads(Path(f).read_text()))
    return out


def _save(fig, out, name):
    fig.savefig(out / f"{name}.png")
    fig.savefig(out / f"{name}.pdf")
    plt.close(fig)


def fig_pareto(res, out, prot="temporal"):
    from .report import _extract_us
    d = load_e6(res)
    d = d[(d.protocol == prot) & ~d.method.str.startswith("Static")].copy()
    d["extract_us"] = d.apply(_extract_us, axis=1)
    smf = res / "e6_static_matched.csv"
    if smf.exists():
        sm = pd.read_csv(smf)
        d = pd.concat([d, sm[sm.protocol == prot]], ignore_index=True)
    series = [("GroupCascade (ours)", CAT[0], "o", "GroupCascade (ours)"),
              ("Paper: RF, all paper features", CAT[1], "s", "Base paper: RF"),
              ("Paper: XGB, all paper features", CAT[3], "D", "Base paper features: XGB"),
              ("All groups, XGB (monolithic)", CAT[6], "^", "All groups, monolithic XGB"),
              ("Static, extraction-matched", CAT[2], "v", "Static model, same extraction budget"),
              ("Ablation: depth-only cascade (all groups)", CAT[4], "P", "Depth-only cascade"),
              ("Ablation: group-only cascade (full sessions)", CAT[5], "X", "Group-only cascade")]
    fig, axes = plt.subplots(1, 2, figsize=(7.16, 2.55), sharey=True)
    for ax, xcol, xlabel in ((axes[0], "extract_us", "Feature-extraction cost per flow (µs, log)"),
                             (axes[1], "delay_s", "Mean time to decision (s, log)")):
        for m, c, mk, lab in series:
            g = d[d.method == m]
            if not len(g):
                continue
            x = np.maximum(g[xcol].to_numpy(float), 1e-3)
            ax.scatter(x, g.f1_macro, s=26, color=c, marker=mk, edgecolor="white", lw=1.2, zorder=4,
                       alpha=0.9, label=lab)
        ax.set_xscale("log")
        ax.set_xlabel(xlabel)
    axes[0].set_ylabel(f"Macro-F1 ({prot.split()[0]} split)")
    lo = d.f1_macro.quantile(0.1)
    axes[0].set_ylim(max(0.9, lo - 0.01) if lo > 0.9 else lo - 0.01, 1.0015)
    ylo = axes[0].get_ylim()[0]
    off = d[d.f1_macro < ylo]
    if len(off):  # never hide runs silently
        txt = "; ".join(f"{(g.method.iloc[0].split(',')[0])}: {len(g)} run(s) off-scale (F1 {g.f1_macro.min():.2f}-{g.f1_macro.max():.2f})"
                        for _, g in off.groupby("method"))
        axes[0].text(0.02, 0.03, "▼ " + txt, transform=axes[0].transAxes, fontsize=6.5, color=INK2)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, fontsize=7, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.97), columnspacing=1.2,
               handletextpad=0.3)
    fig.tight_layout()
    _save(fig, out, f"fig_pareto_{prot.split()[0]}")


def fig_depth(res, out):
    df = pd.read_csv(res / "e5_depth.csv")
    order = ["B", "F", "S", "C", "P", "T", "Z", "H", "paper (BFSCP)", "all"]
    depths = ["1", "2", "3", "5", "8", "all"]
    M = np.full((len(order), len(depths)), np.nan)
    for i, f in enumerate(order):
        for j, dd in enumerate(depths):
            # H is computed at a flow's first packet, so its value holds at every depth
            v = df[(df.features == f) & (df.depth.astype(str) == ("all" if f == "H" else dd))].f1_macro
            if len(v):
                M[i, j] = v.iloc[0]
    fig, ax = plt.subplots(figsize=(3.5, 3.1))
    im = ax.imshow(M, cmap=SEQ, vmin=np.nanmin(M), vmax=1, aspect="auto")
    ax.grid(False)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if not np.isnan(M[i, j]):
                ax.text(j, i, f"{M[i, j]:.3f}", ha="center", va="center", fontsize=6,
                        color="white" if M[i, j] > (np.nanmin(M) + 1) / 2 + 0.1 else INK)
    names = {"B": "B basic", "F": "F flags", "S": "S status", "C": "C comm.", "P": "P payload",
             "T": "T timing*", "Z": "Z size*", "H": "H host ctx.*", "paper (BFSCP)": "paper (B-P)",
             "all": "all groups"}  # * = added in this work
    ax.set_yticks(range(len(order)), [names.get(o, o) for o in order])
    ax.set_xticks(range(len(depths)), ["1", "2", "3", "5", "8", "full"])
    ax.set_xlabel("Packets observed per flow")
    cb = fig.colorbar(im, ax=ax, fraction=0.05, pad=0.03)
    cb.set_label("Macro-F1 (temporal split)")
    cb.ax.tick_params(labelsize=6.5)
    _save(fig, out, "fig_depth_heatmap")


def fig_protocols(res, out):
    df = pd.read_csv(res / "e3_protocols.csv")
    df = df[df.model.isin(["RF"])]
    fsets = ["paper (B,F,S,C,P)", "paper w/o identifiers", "all groups", "all groups w/o identifiers",
             "identifiers only (ports+TTL)"]
    prots = ["random (paper)", "random, de-duplicated test", "temporal"]
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    w = 0.27
    short = {"random (paper)": "Random (paper)", "random, de-duplicated test": "Random, dedup.", "temporal": "Temporal"}
    for k, p in enumerate(prots):
        vals = [df[(df.protocol == p) & (df.features == f)].f1_macro.mean() for f in fsets]
        x = np.arange(len(fsets)) + (k - 1) * w
        ax.bar(x, vals, width=w - 0.02, color=CAT[k], label=short[p])
    ax.set_xticks(range(len(fsets)), ["Paper", "Paper,\nno IDs", "All", "All,\nno IDs", "IDs\nonly"])
    ax.set_ylabel("Macro-F1 (RF)")
    vals = df.f1_macro.dropna()
    ax.set_ylim(max(0, vals.min() - 0.05), 1.0)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), columnspacing=1.0, handlelength=1.2)
    _save(fig, out, "fig_protocol_audit")


def fig_loco(res, out, label="held-out capture"):
    df = pd.read_csv(res / "e4_loco.csv")
    df = df[df.n_malicious > 0]
    sets = ["paper (B,F,S,C,P)", "paper w/o identifiers", "all groups w/o identifiers"]
    agg = df[df.features.isin(sets)].groupby(["held_out", "family", "features"]).detection_rate.mean().unstack()
    agg = agg.sort_values(sets[1])
    fig, ax = plt.subplots(figsize=(3.5, 0.26 * len(agg) + 0.9))
    short = {"paper (B,F,S,C,P)": "Paper", "paper w/o identifiers": "Paper, no IDs",
             "all groups w/o identifiers": "All groups, no IDs"}
    y = np.arange(len(agg))
    for k, s in enumerate(sets):
        ax.scatter(agg[s], y, s=30, color=CAT[k], edgecolor="white", lw=1.2, zorder=3, label=short[s])
    for i in range(len(agg)):
        v = agg.iloc[i][sets]
        ax.plot([v.min(), v.max()], [i, i], color=GRID, lw=2, zorder=1)
    ax.set_yticks(y, [f"{h.replace('CTU-IoT-Malware-Capture-', 'M')} {f}" for h, f in agg.index])
    ax.set_xlabel(f"Detection rate on {label}")
    ax.set_xlim(-0.02, 1.02)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.4, 1.0), columnspacing=0.8, handletextpad=0.2)
    _save(fig, out, "fig_loco")


def fig_shap(res, out):
    df = pd.read_csv(res / "e7_shap_groups.csv")
    M = df.pivot(index="class", columns="group", values="share")[list("BFSCPTZH")]
    fig, ax = plt.subplots(figsize=(3.5, 0.3 * len(M) + 0.85))
    im = ax.imshow(M.to_numpy(), cmap=SEQ, vmin=0, vmax=max(0.5, M.to_numpy().max()), aspect="auto")
    ax.grid(False)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = M.iloc[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6, color="white" if v > 0.3 else INK)
    ax.set_xticks(range(8), list("BFSCPTZH"))
    ax.set_yticks(range(len(M)), M.index)
    ax.set_xlabel("Feature group")
    cb = fig.colorbar(im, ax=ax, fraction=0.05, pad=0.03)
    cb.set_label("Share of |SHAP|")
    cb.ax.tick_params(labelsize=6.5)
    _save(fig, out, "fig_shap_groups")


def fig_delay(res, out, prot="temporal"):
    det = load_e6_details(res)
    d = det[f"{prot}|0"]
    ex = pd.DataFrame(d["stages"])
    df = load_e6(res)
    row = df[(df.protocol == prot) & (df.method == "GroupCascade (ours)") & (df.seed == 0)].iloc[0]
    frac = json.loads(row.exit_frac)
    fig, ax = plt.subplots(figsize=(4.6, 2.6))
    labels = [f"S{i + 1}\n{s['groups']}@{'full' if s['depth'] == 'all' else s['depth']}" for i, s in ex.iterrows()]
    ax.bar(range(len(frac)), np.array(frac) * 100, color=CAT[0], width=0.6)
    for i, v in enumerate(frac):
        ax.text(i, v * 100 + 1, f"{v * 100:.1f}%", ha="center", fontsize=7, color=INK2)
    ax.set_xticks(range(len(frac)), labels, fontsize=7)
    ax.set_ylabel("Flows decided at stage (%)")
    ax.set_ylim(0, 105)
    _save(fig, out, "fig_exit_stages")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="iot23")
    a = ap.parse_args()
    res = Path("results") / a.dataset
    out = Path("figures") / a.dataset
    out.mkdir(parents=True, exist_ok=True)
    for f, need in ((fig_pareto, "e6_cascade_temporal.csv"), (fig_depth, "e5_depth.csv"),
                    (fig_protocols, "e3_protocols.csv"), (fig_loco, "e4_loco.csv"),
                    (fig_shap, "e7_shap_groups.csv"), (fig_delay, "e6_cascade_temporal.csv")):
        if (res / need).exists():
            try:
                f(res, out)
                print("ok", f.__name__)
            except Exception as e:  # keep going; report
                print("FAILED", f.__name__, repr(e))
    if bool(list(res.glob("e6_cascade_*.csv"))):
        fig_pareto(res, out, "random (paper)")


if __name__ == "__main__":
    main()
