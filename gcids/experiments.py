"""All experiments of the paper. Every result file records dataset, protocol and seed.

    python -m gcids.experiments all --dataset iot23
    python -m gcids.experiments cascade --dataset medbiot --seeds 0 1 2

E1 paper      base-paper reproduction (random 70/30 + 10-fold CV, DT/RF/KNN/XGB + MLP)
E2 ablation   base-paper effective-feature ablation (F1>30%, control-group re-ablation at F1>50%)
E3 protocols  leakage / shortcut audit: random vs de-duplicated vs temporal; with/without identifiers
E4 loco       leave-one-capture/device-out binary detection (unseen malware family / device)
E5 depth      early detection: macro-F1 per group x packet depth
E6 cascade    GroupCascade vs baselines and ablations (cost, delay, F1) + McNemar tests
E7 explain    group-level SHAP "attack mechanism" profile
E8 merge      base-paper session merging k
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold

from .cascade import CostModel, GroupCascade
from .data import DEPTHS, duplicate_rate, load, loco_folds, random_split, save_json, temporal_split
from .groups import ALL_GROUPS, GROUPS, PAPER_GROUPS, SHORTCUT_FEATURES, features_of
from .models import MODELS, latency_us, make, metrics, model_size_kb, per_class_f1

LOCO_COL = {"iot23": "capture", "medbiot": "device"}


def _X(ds, groups, depth="all", drop_shortcuts=False):
    X = ds.features(groups, depth)
    if drop_shortcuts:
        X = X.drop(columns=[c for c in SHORTCUT_FEATURES if c in X.columns])
    return X


def _fit_eval(name, Xtr, ytr, Xte, yte, seed, light=False, timing=False):
    m = make(name, seed, light)
    t = time.perf_counter()
    m.fit(Xtr.to_numpy(np.float32), ytr)
    t_fit = time.perf_counter() - t
    p = m.predict(Xte.to_numpy(np.float32))
    r = metrics(yte, p)
    r["train_s"] = t_fit
    if timing:
        r["size_kb"] = model_size_kb(m)
        r["lat_batch_us"], r["lat_single_us"] = latency_us(m, Xte.to_numpy(np.float32))
    return r, p, m


def mcnemar(y, p1, p2):
    """Exact McNemar test on paired predictions."""
    a = (p1 == y) & (p2 != y)
    b = (p1 != y) & (p2 == y)
    n01, n10 = int(a.sum()), int(b.sum())
    pv = binomtest(n01, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0
    return {"only_first_correct": n01, "only_second_correct": n10, "p_value": pv}


# ----------------------------------------------------------------------------- E1
def exp_paper(ds, seeds, out, log):
    y = ds.meta["cls"].to_numpy()
    X = _X(ds, PAPER_GROUPS)
    rows = []
    for seed in seeds:
        tr, te = random_split(ds.meta, seed=seed)
        for name in MODELS:
            r, _, _ = _fit_eval(name, X.iloc[tr], y[tr], X.iloc[te], y[te], seed, timing=True)
            rows.append({"seed": seed, "model": name, **r})
            log(f"  E1 seed={seed} {name:4s} acc={r['accuracy']:.4f} f1w={r['f1_w']:.4f} f1m={r['f1_macro']:.4f}")
    pd.DataFrame(rows).to_csv(out / "e1_paper_random.csv", index=False)
    # paper: ten-fold cross-validation
    cv = []
    skf = StratifiedKFold(10, shuffle=True, random_state=0)
    for name in ["DT", "RF", "XGB"]:
        for k, (tr, te) in enumerate(skf.split(X, y)):
            r, _, _ = _fit_eval(name, X.iloc[tr], y[tr], X.iloc[te], y[te], 0)
            cv.append({"model": name, "fold": k, **r})
    cv = pd.DataFrame(cv)
    cv.to_csv(out / "e1_paper_cv10.csv", index=False)
    log(cv.groupby("model")[["accuracy", "f1_w", "f1_macro"]].agg(["mean", "std"]).round(4).to_string())


# ----------------------------------------------------------------------------- E2
def exp_ablation(ds, seeds, out, log, eff=0.30, ctrl=0.50):
    """Base-paper ablation (Sec. IV-D3) on the training split only (3-fold CV inside)."""
    y = ds.meta["cls"].to_numpy()
    tr, te = random_split(ds.meta, seed=0)
    Xall = _X(ds, PAPER_GROUPS)
    Xtr, ytr = Xall.iloc[tr], y[tr]

    def cvf1(cols):
        skf = StratifiedKFold(3, shuffle=True, random_state=0)
        s = []
        for a, b in skf.split(Xtr, ytr):
            m = make("RF", 0, light=True).fit(Xtr.iloc[a][cols].to_numpy(), ytr[a])
            s.append(f1_score(ytr[b], m.predict(Xtr.iloc[b][cols].to_numpy()), average="weighted"))
        return float(np.mean(s))

    n_fits = 0
    feat_rows, E, C = [], [], []
    t0 = time.perf_counter()
    for g in PAPER_GROUPS:
        cols = GROUPS[g]["features"]
        gf1 = cvf1(cols)
        n_fits += 1
        Eg, Cg = [], []
        for f in cols:
            f1 = cvf1([f])
            n_fits += 1
            feat_rows.append({"group": g, "feature": f, "f1_w": f1, "effective": f1 > eff})
            (Eg if f1 > eff else Cg).append(f)
        if Cg:
            cf1 = cvf1(Cg)
            n_fits += 1
            if cf1 > ctrl and len(Cg) > 1:  # dependent features hidden in the control group
                for f in list(Cg):
                    drop = cf1 - cvf1([c for c in Cg if c != f])
                    n_fits += 1
                    if drop > 0.05:
                        Cg.remove(f)
                        Eg.append(f)
        E += Eg
        C += Cg
        log(f"  E2 group {g}: groupF1={gf1:.3f} effective={Eg}")
    t_abl = time.perf_counter() - t0
    res = {"effective": E, "control": C, "n_model_fits": n_fits, "seconds": t_abl}
    # Fig. 12 analogue: effective vs control features on the held-out test split
    for name, cols in (("effective", E), ("control", C), ("all_paper", list(Xall.columns))):
        m = make("RF", 0).fit(Xtr[cols].to_numpy(), ytr)
        p = m.predict(Xall.iloc[te][cols].to_numpy())
        res[name + "_test"] = {**metrics(y[te], p), "per_class_f1": per_class_f1(y[te], p), "n_features": len(cols)}
    pd.DataFrame(feat_rows).to_csv(out / "e2_ablation_features.csv", index=False)
    save_json(res, out / "e2_ablation.json")
    log(f"  E2 effective set ({len(E)}): {E}")
    log(f"  E2 test F1m effective={res['effective_test']['f1_macro']:.4f} control={res['control_test']['f1_macro']:.4f}")


# ----------------------------------------------------------------------------- E3
FEATURE_SETS = {
    "paper (B,F,S,C,P)": (PAPER_GROUPS, False),
    "paper w/o identifiers": (PAPER_GROUPS, True),
    "all groups": (ALL_GROUPS, False),
    "all groups w/o identifiers": (ALL_GROUPS, True),
}


def exp_protocols(ds, seeds, out, log):
    y = ds.meta["cls"].to_numpy()
    rows = []
    ident_cols = ["orig_port", "resp_port", "resp_port_class", "ttl_first", "ttl_bwd_first"]
    for seed in seeds:
        splits = {"random (paper)": random_split(ds.meta, seed=seed), "temporal": temporal_split(ds.meta)}
        for prot, (tr, te) in splits.items():
            for fs, (gs, drop) in FEATURE_SETS.items():
                X = _X(ds, gs, drop_shortcuts=drop)
                for model in ("RF", "XGB"):
                    r, p, _ = _fit_eval(model, X.iloc[tr], y[tr], X.iloc[te], y[te], seed)
                    dup = duplicate_rate(X.iloc[tr], X.iloc[te]) if model == "RF" else np.nan
                    rows.append({"seed": seed, "protocol": prot, "features": fs, "model": model, "dup_rate": dup,
                                 **r, **{f"f1_{k}": v for k, v in per_class_f1(y[te], p).items()}})
                    if prot.startswith("random") and model == "RF":
                        # de-duplicated test: drop test rows whose exact vector occurs in training
                        h_tr = set(pd.util.hash_pandas_object(X.iloc[tr].round(6), index=False).tolist())
                        h_te = pd.util.hash_pandas_object(X.iloc[te].round(6), index=False).to_numpy()
                        keep = np.array([h not in h_tr for h in h_te])
                        r2 = metrics(y[te][keep], p[keep])
                        rows.append({"seed": seed, "protocol": "random, de-duplicated test", "features": fs,
                                     "model": model, "dup_rate": 0.0, **r2, "n_test": int(keep.sum())})
            # identifiers alone (shortcut probe)
            Xi = ds.X["all"][ident_cols]
            r, _, _ = _fit_eval("RF", Xi.iloc[tr], y[tr], Xi.iloc[te], y[te], seed)
            rows.append({"seed": seed, "protocol": prot, "features": "identifiers only (ports+TTL)", "model": "RF", **r})
            log(f"  E3 seed={seed} {prot}: done")
    df = pd.DataFrame(rows)
    df.to_csv(out / "e3_protocols.csv", index=False)
    summ = df.groupby(["protocol", "features", "model"])[["f1_macro", "f1_w", "accuracy", "dup_rate"]].mean()
    log(summ.round(4).to_string())


# ----------------------------------------------------------------------------- E4
def exp_loco(ds, seeds, out, log, dataset="iot23", cost=None):
    col = LOCO_COL[dataset]
    yb = np.where(ds.meta["cls"].to_numpy() == "Benign", "Benign", "Malicious")
    rows = []
    for g, tr, te in loco_folds(ds.meta, col):
        if len(np.unique(yb[tr])) < 2:
            continue
        for fs, (gs, drop) in {**FEATURE_SETS,
                               "identifiers only (ports+TTL)": (None, False)}.items():
            if gs is None:
                X = ds.X["all"][["orig_port", "resp_port", "resp_port_class", "ttl_first", "ttl_bwd_first"]]
            else:
                X = _X(ds, gs, drop_shortcuts=drop)
            for seed in seeds[:3]:
                r, p, _ = _fit_eval("XGB", X.iloc[tr], yb[tr], X.iloc[te], yb[te], seed)
                rows.append({"held_out": g, "family": ds.meta["family"].iloc[te[0]], "features": fs, "seed": seed,
                             "n_test": len(te), "n_malicious": int((yb[te] == "Malicious").sum()), **r})
        log(f"  E4 held-out {g}: done")
    df = pd.DataFrame(rows)
    df.to_csv(out / "e4_loco.csv", index=False)
    log(df.groupby("features")[["detection_rate", "fpr", "f1_macro"]].mean().round(4).to_string())


# ----------------------------------------------------------------------------- E5
def exp_depth(ds, seeds, out, log):
    y = ds.meta["cls"].to_numpy()
    tr, te = temporal_split(ds.meta)
    sets = {g: [g] for g in ALL_GROUPS} | {"paper (BFSCP)": PAPER_GROUPS, "all": ALL_GROUPS}
    rows = []
    for name, gs in sets.items():
        for d in DEPTHS:
            if gs == ["H"] and d != "all":
                continue  # H does not depend on packet depth
            X = _X(ds, gs, d)
            r, _, _ = _fit_eval("XGB", X.iloc[tr], y[tr], X.iloc[te], y[te], 0, light=True)
            rows.append({"features": name, "depth": d, "f1_macro": r["f1_macro"], "f1_w": r["f1_w"],
                         "mean_delay_s": float(ds.t_detect[d][te].mean()),
                         "median_delay_s": float(np.median(ds.t_detect[d][te]))})
        log(f"  E5 {name}: " + " ".join(f"{x['depth']}={x['f1_macro']:.3f}" for x in rows if x["features"] == name))
    pd.DataFrame(rows).to_csv(out / "e5_depth.csv", index=False)


# ----------------------------------------------------------------------------- E6
def _baseline(ds, tr, te, y, groups, depth, cost, seed, model="XGB", light=True, drop=False):
    Xtr, Xte = _X(ds.subset(tr), groups, depth, drop), _X(ds.subset(te), groups, depth, drop)
    r, p, m = _fit_eval(model, Xtr, y[tr], Xte, y[te], seed, light=light, timing=True)
    c = cost.extract(groups, depth, ds.n_pkts[te]) + r["lat_batch_us"]
    r.update(cost_us=float(c.mean()), delay_s=float(ds.t_detect[depth][te].mean()),
             delay_med_s=float(np.median(ds.t_detect[depth][te])), n_features=Xtr.shape[1])
    return r, p


def exp_cascade(ds, seeds, out, log, cost: CostModel, protocols=("temporal", "random (paper)")):
    y = ds.meta["cls"].to_numpy()
    rows, extra = [], {}
    tag = "_".join(p.split()[0] for p in protocols)
    for prot in protocols:
        for seed in seeds:
            tr, te = temporal_split(ds.meta) if prot == "temporal" else random_split(ds.meta, seed=seed)
            dtr, dte = ds.subset(tr), ds.subset(te)
            log(f"  E6 {prot} seed={seed}: CAGS search")
            gc = GroupCascade(cost, seed=seed).fit(dtr, y[tr], log=log)
            p, ex, c, dl = gc.predict(dte)
            r = metrics(y[te], p)
            r.update(cost_us=float(c.mean()), delay_s=float(dl.mean()), delay_med_s=float(np.median(dl)),
                     size_kb=gc.size_kb(), tau=gc.tau,
                     exit_frac=json.dumps((np.bincount(ex, minlength=len(gc.stages)) / len(ex)).round(4).tolist()),
                     stages=json.dumps(gc.describe()))
            rows.append({"protocol": prot, "seed": seed, "method": "GroupCascade (ours)", **r})
            # Pareto sweep over tau on test (plot only; tau itself is chosen on validation)
            probs = gc._stage_probs(dte)
            sweep = []
            for tau in np.r_[np.linspace(0.3, 0.95, 14), 0.97, 0.98, 0.99, 0.995, 0.999, 1.01]:
                pp, ee, cc, dd = gc._run(probs, tau, dte)
                sweep.append({"tau": float(tau), "f1_macro": f1_score(y[te], pp, average="macro"),
                              "cost_us": float(cc.mean()), "delay_s": float(dd.mean())})
            extra[f"{prot}|{seed}"] = {"path": gc.path, "stages": gc.describe(), "val_curve": gc.curve,
                                       "test_sweep": sweep, "tau": gc.tau}
            # baselines
            base = {
                "Paper: RF, all paper features": (PAPER_GROUPS, "all", "RF", False),
                "Paper: XGB, all paper features": (PAPER_GROUPS, "all", "XGB", False),
                "All groups, XGB (monolithic)": (ALL_GROUPS, "all", "XGB", True),
            }
            preds = {}
            for name, (gs, d, mdl, light) in base.items():
                rb, pb = _baseline(ds, tr, te, y, gs, d, cost, seed, mdl, light)
                rows.append({"protocol": prot, "seed": seed, "method": name, **rb})
                preds[name] = pb
            # paper effective-feature subset (from E2, if available)
            e2 = out / "e2_ablation.json"
            if e2.exists():
                E = json.loads(e2.read_text())["effective"]
                Xtr, Xte = ds.X["all"].iloc[tr][E], ds.X["all"].iloc[te][E]
                rb, _, _ = _fit_eval("RF", Xtr, y[tr], Xte, y[te], seed, timing=True)
                gs = sorted({g for g in PAPER_GROUPS if set(GROUPS[g]["features"]) & set(E)})
                rb.update(cost_us=float((cost.extract(gs, "all", ds.n_pkts[te]) + rb["lat_batch_us"]).mean()),
                          delay_s=float(ds.t_detect["all"][te].mean()),
                          delay_med_s=float(np.median(ds.t_detect["all"][te])), n_features=len(E))
                rows.append({"protocol": prot, "seed": seed, "method": "Paper: RF, effective features (E)", **rb})
            # budget-matched static model: best path state not costlier than the cascade
            ok = [s for s in gc.path if s["cost_us"] <= r["cost_us"]]
            if ok:
                s = max(ok, key=lambda z: z["val_f1"])
                rb, _ = _baseline(ds, tr, te, y, tuple(s["groups"]), s["depth"], cost, seed)
                rows.append({"protocol": prot, "seed": seed, "method": f"Static, cost-matched ({s['groups']}@{s['depth']})", **rb})
            # ablations: depth-only and group-only cascades
            for name, spec in {
                "Ablation: depth-only cascade (all groups)": [(tuple(ALL_GROUPS), d) for d in DEPTHS],
                "Ablation: group-only cascade (full sessions)": None,
            }.items():
                if spec is None:
                    g2 = GroupCascade(cost, seed=seed, depths=("all",)).fit(dtr, y[tr], log=lambda *_: None)
                else:
                    g2 = GroupCascade(cost, seed=seed).fit(dtr, y[tr], log=lambda *_: None, fixed_stages=spec)
                p2, ex2, c2, d2 = g2.predict(dte)
                r2 = metrics(y[te], p2)
                r2.update(cost_us=float(c2.mean()), delay_s=float(d2.mean()), delay_med_s=float(np.median(d2)),
                          size_kb=g2.size_kb(), tau=g2.tau)
                rows.append({"protocol": prot, "seed": seed, "method": name, **r2})
            # McNemar: cascade vs monolithic and vs paper RF
            for name in ("All groups, XGB (monolithic)", "Paper: RF, all paper features"):
                t = mcnemar(y[te], p, preds[name])
                extra[f"{prot}|{seed}"][f"mcnemar_vs_{name}"] = t
            log(f"  E6 {prot} seed={seed}: cascade F1m={r['f1_macro']:.4f} cost={r['cost_us']:.1f}us "
                f"delay={r['delay_s']:.3f}s | monolithic cost="
                f"{[x for x in rows if x['method'].startswith('All groups') and x['seed'] == seed][-1]['cost_us']:.1f}us")
            pd.DataFrame(rows).to_csv(out / f"e6_cascade_{tag}.csv", index=False)
            save_json(extra, out / f"e6_cascade_details_{tag}.json")
    df = pd.DataFrame(rows)
    log(df.groupby(["protocol", "method"])[["f1_macro", "f1_w", "fpr", "cost_us", "delay_s"]].mean().round(4).to_string())


# ----------------------------------------------------------------------------- E7
def exp_explain(ds, seeds, out, log, n=3000):
    import shap
    y = ds.meta["cls"].to_numpy()
    tr, te = temporal_split(ds.meta)
    X = _X(ds, ALL_GROUPS)
    m = make("XGB", 0).fit(X.iloc[tr].to_numpy(np.float32), y[tr])
    rng = np.random.default_rng(0)
    idx = rng.choice(te, min(n, len(te)), replace=False)
    sv = shap.TreeExplainer(m.est).shap_values(X.iloc[idx].to_numpy(np.float32))
    sv = np.asarray(sv)
    if sv.ndim == 3 and sv.shape[0] == len(m.classes_):
        sv = np.moveaxis(sv, 0, -1)  # -> (n, f, classes)
    cols = list(X.columns)
    rows = []
    for ci, c in enumerate(m.classes_):
        mask = y[idx] == c
        if not mask.any():
            continue
        imp = np.abs(sv[mask, :, ci]).mean(axis=0)
        for g in ALL_GROUPS:
            gi = [cols.index(f) for f in (features_of([g]) if g != "H" else list(ds.H.columns)) if f in cols]
            rows.append({"class": c, "group": g, "mean_abs_shap": float(imp[gi].sum())})
        top = np.argsort(-imp)[:5]
        log(f"  E7 {c}: top features " + ", ".join(f"{cols[i]}({imp[i]:.2f})" for i in top))
    df = pd.DataFrame(rows)
    df["share"] = df["mean_abs_shap"] / df.groupby("class")["mean_abs_shap"].transform("sum")
    df.to_csv(out / "e7_shap_groups.csv", index=False)
    # per-feature global importance
    imp = np.abs(sv).mean(axis=(0, 2)) if sv.ndim == 3 else np.abs(sv).mean(axis=0)
    pd.DataFrame({"feature": cols, "mean_abs_shap": imp}).sort_values("mean_abs_shap", ascending=False) \
        .to_csv(out / "e7_shap_features.csv", index=False)


# ----------------------------------------------------------------------------- E8
def exp_merge(ds_root, seeds, out, log, cap=20000):
    rows = []
    for k in [1, 2, 3, None]:
        ds = load(ds_root, cap_per_class=cap, merge_k=k, min_class=100 if "medbiot" in str(ds_root) else 200)
        y = ds.meta["cls"].to_numpy()
        X = _X(ds, PAPER_GROUPS)
        for split in ("random (paper)", "temporal"):
            tr, te = random_split(ds.meta, seed=0) if split.startswith("random") else temporal_split(ds.meta)
            r, _, _ = _fit_eval("RF", X.iloc[tr], y[tr], X.iloc[te], y[te], 0)
            rows.append({"k": "all" if k is None else k, "split": split, "n_sessions": len(y), **r})
            log(f"  E8 k={k} {split}: n={len(y)} f1m={r['f1_macro']:.4f}")
    pd.DataFrame(rows).to_csv(out / "e8_merge.csv", index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exp", choices=["paper", "ablation", "protocols", "loco", "depth", "cascade", "explain", "merge", "all"])
    ap.add_argument("--dataset", default="iot23", choices=["iot23", "medbiot"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    ap.add_argument("--cap", type=int, default=20000)
    ap.add_argument("--protocol", choices=["temporal", "random", "both"], default="both")
    a = ap.parse_args()
    root = f"data/processed/{a.dataset}"
    out = Path("results") / a.dataset
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / f"log_{a.exp}.txt", "a", encoding="utf-8")

    def log(*m):
        s = " ".join(str(x) for x in m)
        print(s, flush=True)
        logf.write(s + "\n")
        logf.flush()

    t0 = time.perf_counter()
    # MedBIoT Torii yields ~120 long-lived sessions in total; keep it as a class
    ds = load(root, cap_per_class=a.cap, min_class=100 if a.dataset == "medbiot" else 200)
    log(f"[{a.dataset}] {len(ds.meta)} sessions; classes {ds.meta['cls'].value_counts().to_dict()}")
    save_json({"n_sessions": len(ds.meta), "classes": ds.meta["cls"].value_counts().to_dict(),
               "captures": ds.meta.groupby("capture")["cls"].value_counts().unstack(fill_value=0).to_dict("index")},
              out / "dataset_summary.json")
    cost = CostModel.from_json(json.loads(Path("results/costs.json").read_text()))
    exps = ["paper", "ablation", "protocols", "loco", "depth", "cascade", "explain", "merge"] if a.exp == "all" else [a.exp]
    for e in exps:
        log(f"=== {e} ===")
        if e == "paper":
            exp_paper(ds, a.seeds, out, log)
        elif e == "ablation":
            exp_ablation(ds, a.seeds, out, log)
        elif e == "protocols":
            exp_protocols(ds, a.seeds, out, log)
        elif e == "loco":
            exp_loco(ds, a.seeds, out, log, a.dataset)
        elif e == "depth":
            exp_depth(ds, a.seeds, out, log)
        elif e == "cascade":
            prots = {"temporal": ("temporal",), "random": ("random (paper)",),
                     "both": ("temporal", "random (paper)")}[a.protocol]
            exp_cascade(ds, a.seeds, out, log, cost, prots)
        elif e == "explain":
            exp_explain(ds, a.seeds, out, log)
        elif e == "merge":
            exp_merge(root, a.seeds, out, log, a.cap)
    log(f"done in {time.perf_counter() - t0:.0f}s")


if __name__ == "__main__":
    main()
