"""GroupCascade: cost-aware, confidence-gated cascades over semantic feature groups.

The base paper uses protocol-role feature groups only *post hoc* (ablation to
explain attacks) and always computes every feature of every whole session.
GroupCascade turns the groups into an *inference-time* resource:

1. Cost model. Every group g has a measured per-packet acquisition cost c_g
   (``gcids.costs``); the host-context group H costs c_H once per flow. A stage
   that uses group set S on the first n packets of a flow of length L costs
       cost(S, n, L) = (c_ft + sum_{g in S, g != H} c_g) * min(n, L) + [H in S] c_H + c_model
   and waits t_n seconds (time until the n-th packet) before it can decide.

2. Cost-Aware Group Selection (CAGS). Starting from nothing, greedily take the
   move (add one group, or deepen to the next packet depth) with the best
   marginal macro-F1 gain per unit of added cost on a validation split. The
   visited states form a nested path of stages
       (n_1, S_1) -> (n_2, S_2) -> ...   with S_i subset S_{i+1}, n_i <= n_{i+1}.

3. Asymmetric confidence gating. Stage i emits a decision when its max class
   probability is >= tau_benign (if it predicts Benign) or >= tau_malicious
   (otherwise); else the flow escalates (packet headers of undecided flows
   are buffered, so the newly activated groups are computed once over the
   first n_{i+1} packets). (tau_benign, tau_malicious) is chosen on validation
   as the cheapest pair whose macro-F1 stays within delta of the last stage and
   whose false-positive rate exceeds the last stage's by at most fpr_slack.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split

from .data import DEPTHS, Dataset
from .models import make

DEPTH_N = {"1": 1, "2": 2, "3": 3, "5": 5, "8": 8, "all": 10**9}


@dataclass
class Stage:
    depth: str
    groups: tuple
    model: object = None
    model_us: float = 0.0
    val_f1: float = 0.0


@dataclass
class CostModel:
    per_pkt: dict           # group -> us per packet
    h_per_flow: float       # us per flow for group H
    flowtable: float        # us per packet (flow table lookup / buffering)

    @classmethod
    def from_json(cls, d):
        g = d["groups"]
        return cls({k: v["us_per_pkt"] for k, v in g.items() if k != "H"}, g["H"]["us_per_flow"],
                   d["flowtable_us_per_pkt"])

    def extract(self, groups, depth, n_pkts):
        n = np.minimum(DEPTH_N[depth], n_pkts).astype(np.float64)
        c = (self.flowtable + sum(self.per_pkt[g] for g in groups if g != "H")) * n
        if "H" in groups:
            c = c + self.h_per_flow
        return c


@dataclass
class GroupCascade:
    cost: CostModel
    groups: tuple = ("B", "F", "S", "C", "P", "T", "Z", "H")
    depths: tuple = tuple(DEPTHS)
    delta: float = 0.003
    fpr_slack: float = 0.002
    benign_label: str = "Benign"
    val_mode: str = "temporal"
    max_stages: int = 6
    search_rows: int = 30000
    seed: int = 0
    stages: list = field(default_factory=list)
    path: list = field(default_factory=list)
    tau: tuple = (0.9, 0.9)
    curve: list = field(default_factory=list)

    # ------------------------------------------------------------------ search
    def _fit_eval(self, ds_tr, y_tr, ds_va, y_va, groups, depth):
        m = make("XGB", self.seed, light=True)
        m.fit(ds_tr.features(groups, depth).to_numpy(), y_tr)
        p = m.predict(ds_va.features(groups, depth).to_numpy())
        return f1_score(y_va, p, average="macro"), m

    def _mean_cost(self, ds, groups, depth):
        return float(self.cost.extract(groups, depth, ds.n_pkts).mean()) if groups else 0.0

    def search(self, ds_tr, y_tr, ds_va, y_va, log=print):
        """Cost-Aware Group Selection: greedy path over (depth, group-set)."""
        cur_g, cur_d = (), self.depths[0]
        cur_f1, cur_c = 0.0, 0.0
        path = []
        cache = {}
        di = 0
        while True:
            moves = []
            for g in self.groups:
                if g not in cur_g:
                    moves.append((tuple(sorted(cur_g + (g,))), self.depths[di], di))
            if cur_g and di + 1 < len(self.depths):
                moves.append((cur_g, self.depths[di + 1], di + 1))
            if not moves:
                break
            best = None
            for gs, d, ndi in moves:
                key = (gs, d)
                if key not in cache:
                    cache[key] = self._fit_eval(ds_tr, y_tr, ds_va, y_va, gs, d)[0]
                f1 = cache[key]
                c = self._mean_cost(ds_va, gs, d)
                gain = (f1 - cur_f1) / max(c - cur_c, 1e-3)
                if best is None or gain > best[0]:
                    best = (gain, gs, d, ndi, f1, c)
            _, cur_g, cur_d, di, cur_f1, cur_c = best
            path.append({"groups": "".join(cur_g), "depth": cur_d, "val_f1": cur_f1, "cost_us": cur_c})
            log(f"  CAGS step {len(path)}: groups={''.join(cur_g):8s} depth={cur_d:>3s} "
                f"valF1={cur_f1:.4f} cost={cur_c:8.2f}us")
        self.path = path
        return path

    def _choose_stages(self):
        """Pick up to max_stages Pareto points of the path (strictly improving F1)."""
        pts, best = [], -1
        for p in self.path:
            if p["val_f1"] > best + 1e-4:
                pts.append(p)
                best = p["val_f1"]
        top = max(p["val_f1"] for p in pts)
        # truncate once (practically) at the best path F1: later stages cost more for no gain
        out = []
        for p in pts:
            out.append(p)
            if p["val_f1"] >= top - 0.001:
                break
        if len(out) > self.max_stages:  # keep the cheapest stage, the final one and evenly spaced ones
            keep = np.unique(np.linspace(0, len(out) - 1, self.max_stages).round().astype(int))
            out = [out[i] for i in keep]
        return out

    # ------------------------------------------------------------------ fit
    def fit(self, ds: Dataset, y, log=print, fixed_stages=None):
        """Fit the cascade. ``fixed_stages`` = [(groups, depth), ...] skips CAGS (ablations)."""
        y = np.asarray(y)
        idx = np.arange(len(y))
        if self.val_mode == "temporal" and {"ts", "capture", "cls"} <= set(ds.meta.columns):
            # validation = latest 25% of each (capture, class): thresholds must survive drift,
            # a random validation split makes early stages look over-reliable
            from .data import temporal_split
            tr, va = temporal_split(ds.meta, test=0.25)
        else:
            tr, va = train_test_split(idx, test_size=0.25, stratify=y, random_state=self.seed)
        if fixed_stages is None:
            rng = np.random.default_rng(self.seed)
            s_tr = tr if len(tr) <= self.search_rows else rng.choice(tr, self.search_rows, replace=False)
            s_va = va if len(va) <= self.search_rows // 2 else rng.choice(va, self.search_rows // 2, replace=False)
            self.search(ds.subset(s_tr), y[s_tr], ds.subset(s_va), y[s_va], log)
            chosen = self._choose_stages()
        else:
            chosen = [{"groups": "".join(g), "depth": d} for g, d in fixed_stages]
        # stage models on the fit part, thresholds on the validation part
        ds_tr, ds_va = ds.subset(tr), ds.subset(va)
        self.stages = []
        for p in chosen:
            gs = tuple(p["groups"])
            st = Stage(p["depth"], gs)
            st.model = make("XGB", self.seed, light=True).fit(ds_tr.features(gs, st.depth).to_numpy(), y[tr])
            self.stages.append(st)
        probs = self._stage_probs(ds_va)
        self._tune_tau(probs, y[va], ds_va)
        # final refit on all training data
        for st in self.stages:
            st.model = make("XGB", self.seed, light=True).fit(ds.features(st.groups, st.depth).to_numpy(), y)
            Xs = ds.features(st.groups, st.depth).to_numpy()[:2000]
            t = time.perf_counter()
            st.model.predict_proba(Xs)
            st.model_us = (time.perf_counter() - t) / len(Xs) * 1e6
        return self

    def _stage_probs(self, ds):
        return [st.model.predict_proba(ds.features(st.groups, st.depth).to_numpy()) for st in self.stages]

    def _run(self, probs, tau, ds):
        """tau = (tau_benign, tau_malicious) or a scalar used for both (asymmetric gating)."""
        tb, tm = (tau, tau) if np.isscalar(tau) else tau
        classes = self.stages[0].model.classes_
        benign = classes == self.benign_label
        n = probs[0].shape[0]
        exit_at = np.full(n, len(self.stages) - 1)
        undecided = np.ones(n, bool)
        for i, p in enumerate(probs[:-1]):
            top = p.argmax(axis=1)
            conf = p.max(axis=1)
            thr = np.where(benign[top], tb, tm)
            take = undecided & (conf >= thr)
            exit_at[take] = i
            undecided &= ~take
        pred = np.empty(n, dtype=object)
        for i, p in enumerate(probs):
            m = exit_at == i
            pred[m] = classes[p[m].argmax(axis=1)]
        cost = np.zeros(n)
        delay = np.zeros(n)
        for i, st in enumerate(self.stages):
            m = exit_at == i
            if m.any():
                cost[m] = self.cost.extract(st.groups, st.depth, ds.n_pkts[m]) +                           sum(s.model_us for s in self.stages[: i + 1])
                delay[m] = ds.t_detect[st.depth][m]
        return pred.astype(str), exit_at, cost, delay

    def _fpr(self, y, pred):
        b = y == self.benign_label
        return float((pred[b] != self.benign_label).mean()) if b.any() else 0.0

    def _tune_tau(self, probs, y, ds):
        """Cheapest (tau_benign, tau_malicious) whose validation macro-F1 is within delta of the
        last stage and whose false-positive rate exceeds the last stage's by at most fpr_slack."""
        for st in self.stages:  # model cost needed for the cost estimate during tuning
            if not st.model_us:
                Xs = ds.features(st.groups, st.depth).to_numpy()[:2000]
                t = time.perf_counter()
                st.model.predict_proba(Xs)
                st.model_us = (time.perf_counter() - t) / len(Xs) * 1e6
        last = self.stages[-1].model.classes_[probs[-1].argmax(1)]
        ref, ref_fpr = f1_score(y, last, average="macro"), self._fpr(y, last)
        grid = np.r_[np.linspace(0.5, 0.95, 10), 0.97, 0.98, 0.99, 0.995, 0.999, 1.01]
        self.curve = []
        for tb in grid:
            for tm in grid:
                pred, ex, cost, delay = self._run(probs, (tb, tm), ds)
                self.curve.append({"tau_benign": float(tb), "tau_malicious": float(tm),
                                   "val_f1": float(f1_score(y, pred, average="macro")),
                                   "val_fpr": self._fpr(y, pred), "cost_us": float(cost.mean()),
                                   "delay_s": float(delay.mean()),
                                   "exit_frac": np.bincount(ex, minlength=len(self.stages)).tolist()})
        ok = [c for c in self.curve if c["val_f1"] >= ref - self.delta and c["val_fpr"] <= ref_fpr + self.fpr_slack]
        if ok:
            best = min(ok, key=lambda c: (round(c["cost_us"], 3), -c["val_f1"]))
            self.tau = (best["tau_benign"], best["tau_malicious"])
        else:
            self.tau = (1.01, 1.01)
        return self.tau

    # ------------------------------------------------------------------ inference
    def predict(self, ds: Dataset, tau=None):
        probs = self._stage_probs(ds)
        return self._run(probs, self.tau if tau is None else tau, ds)

    def describe(self):
        return [{"stage": i + 1, "depth": s.depth, "groups": "".join(s.groups),
                 "n_features": int(len(s.model.est.feature_importances_)), "model_us": s.model_us}
                for i, s in enumerate(self.stages)]

    def size_kb(self):
        import pickle
        return sum(len(pickle.dumps(s.model.est)) for s in self.stages) / 1024
