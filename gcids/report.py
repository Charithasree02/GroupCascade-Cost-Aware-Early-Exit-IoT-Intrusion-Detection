"""Result tables (Markdown + LaTeX) generated from results/<dataset>/*.   python -m gcids.report"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


def load_e6(res):
    import glob
    return pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(res / "e6_cascade_*.csv")))], ignore_index=True)


def load_e6_details(res):
    import glob
    out = {}
    for f in sorted(glob.glob(str(res / "e6_cascade_details_*.json"))):
        out.update(json.loads(Path(f).read_text()))
    return out


def ms(x, d=4):
    x = pd.Series(x).dropna()
    if not len(x):
        return "–"
    return f"{x.mean():.{d}f} ± {x.std(ddof=0):.{d}f}" if len(x) > 1 else f"{x.mean():.{d}f}"


def to_md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(out)


def to_tex(df, caption, label):
    cols = list(df.columns)
    esc = lambda s: str(s).replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("±", r"$\pm$") \
        .replace("µ", r"$\mu$").replace("τ", r"$\tau$")
    lines = [r"\begin{table}[t]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}",
             r"\resizebox{\columnwidth}{!}{%", r"\begin{tabular}{" + "l" * 1 + "r" * (len(cols) - 1) + "}",
             r"\toprule", " & ".join(esc(c) for c in cols) + r" \\", r"\midrule"]
    lines += [" & ".join(esc(v) for v in r) + r" \\" for r in df.itertuples(index=False)]
    lines += [r"\bottomrule", r"\end{tabular}}", r"\end{table}"]
    return "\n".join(lines)


def _extract_us(r):
    """Feature-extraction part of the cost (deterministic cost model), i.e. cost minus measured
    model inference, which is noisy when experiments share the CPU."""
    if isinstance(r.get("stages"), str) and r["stages"].startswith("["):
        st = json.loads(r["stages"])
        frac = json.loads(r["exit_frac"])
        cum = np.cumsum([s["model_us"] for s in st])
        return r["cost_us"] - float(np.dot(frac, cum[: len(frac)]))
    lat = r.get("lat_batch_us")
    return r["cost_us"] - (lat if pd.notna(lat) else 0.0)


def tables(ds: str):
    res = Path("results") / ds
    T = {}
    f = res / "e1_paper_random.csv"
    if f.exists():
        d = pd.read_csv(f)
        rows = []
        for m, g in d.groupby("model", sort=False):
            rows.append({"Model": m, "Accuracy": ms(g.accuracy), "Precision (w)": ms(g.precision_w),
                         "Recall (w)": ms(g.recall_w), "F1 (w)": ms(g.f1_w), "F1 (macro)": ms(g.f1_macro),
                         "Train s": ms(g.train_s, 2), "Size KB": ms(g.size_kb, 0),
                         "µs/flow": ms(g.lat_batch_us, 2)})
        T["e1"] = (pd.DataFrame(rows), "Base-paper protocol (paper groups B,F,S,C,P; random 70/30; 5 seeds)")
        cv = res / "e1_paper_cv10.csv"
        if cv.exists():
            c = pd.read_csv(cv)
            T["e1cv"] = (pd.DataFrame([{"Model": m, "Accuracy": ms(g.accuracy), "F1 (w)": ms(g.f1_w),
                                        "F1 (macro)": ms(g.f1_macro)} for m, g in c.groupby("model")]),
                         "Ten-fold cross-validation (as in the base paper)")
    f = res / "e3_protocols.csv"
    if f.exists():
        d = pd.read_csv(f)
        d = d[d.model == "RF"]
        rows = []
        for (fs), g in d.groupby("features", sort=False):
            r = {"Features (RF)": fs}
            for p in ["random (paper)", "random, de-duplicated test", "temporal"]:
                r[p] = ms(g[g.protocol == p].f1_macro)
            r["test dup. rate (random)"] = ms(g[g.protocol == "random (paper)"].dup_rate, 3)
            rows.append(r)
        T["e3"] = (pd.DataFrame(rows), "Leakage / shortcut audit: macro-F1 under three evaluation protocols")
    f = res / "e4_loco.csv"
    if f.exists():
        d = pd.read_csv(f)
        rows = []
        for fs, g in d.groupby("features", sort=False):
            gm = g[g.n_malicious > 0]
            gb = g[g.fpr.notna()]
            rows.append({"Features (XGB, binary)": fs, "Mean DR (unseen)": ms(gm.groupby("held_out").detection_rate.mean()),
                         "Min DR": f"{gm.groupby('held_out').detection_rate.mean().min():.4f}",
                         "Mean FPR (unseen)": ms(gb.groupby("held_out").fpr.mean())})
        T["e4"] = (pd.DataFrame(rows), "Leave-one-out generalisation to unseen captures/devices")
    if list(res.glob("e6_cascade_*.csv")):
        d = load_e6(res)
        d["extract_us"] = d.apply(_extract_us, axis=1)
        # the in-line static baseline matched against total (noisy) cost; use the consistent one
        d = d[~d.method.str.startswith("Static")]
        sm = res / "e6_static_matched.csv"
        if sm.exists():
            d = pd.concat([d, pd.read_csv(sm)], ignore_index=True)
        for prot, gp in d.groupby("protocol", sort=False):
            rows = []
            for m, g in gp.groupby("method", sort=False):
                key = m
                rows.append({"Method": key, "F1 (macro)": ms(g.f1_macro), "F1 (w)": ms(g.f1_w),
                             "FPR": ms(g.fpr), "DR": ms(g.detection_rate),
                             "Extraction µs/flow": ms(g.extract_us, 1),
                             "Mean delay s": ms(g.delay_s, 3)})
            rows = pd.DataFrame(rows).drop_duplicates("Method")
            T[f"e6_{prot.split()[0]}"] = (rows, f"GroupCascade vs. baselines ({prot} split, 5 seeds)")
    f = res / "e2_ablation.json"
    if f.exists():
        e = json.loads(f.read_text())
        rows = [{"Set": k, "#features": e[k + "_test"]["n_features"], "F1 (w)": f"{e[k + '_test']['f1_w']:.4f}",
                 "F1 (macro)": f"{e[k + '_test']['f1_macro']:.4f}"} for k in ("effective", "control", "all_paper")]
        T["e2"] = (pd.DataFrame(rows), f"Base-paper ablation: effective set E = {', '.join(e['effective'])}")
    f = res / "e8_merge.csv"
    if f.exists():
        d = pd.read_csv(f)
        T["e8"] = (d[["k", "split", "n_sessions", "f1_macro", "f1_w"]].round(4), "Session merging (k)")
    return T


def main():
    md = ["# Result tables (auto-generated by `python -m gcids.report`)\n"]
    tex = []
    for ds in ("iot23", "medbiot"):
        if not (Path("results") / ds).exists():
            continue
        md.append(f"\n## {ds}\n")
        for k, (df, cap) in tables(ds).items():
            md.append(f"\n### {cap}\n\n{to_md(df)}\n")
            tex.append(to_tex(df, f"{cap} [{ds}]", f"tab:{ds}_{k}"))
    Path("results/tables.md").write_text("\n".join(md), encoding="utf-8")
    Path("paper/tables_auto.tex").parent.mkdir(exist_ok=True)
    Path("paper/tables_auto.tex").write_text("\n\n".join(tex), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
