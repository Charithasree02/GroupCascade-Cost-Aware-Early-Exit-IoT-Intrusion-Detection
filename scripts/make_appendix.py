"""Generate paper/appendix.tex (per-capture statistics, settings, extra figures) from the result files."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def esc(s):
    return str(s).replace("_", r"\_").replace("&", r"\&")


def capture_rows(ds):
    rows = []
    for f in sorted((ROOT / "data/processed" / ds).glob("*/stats.json")):
        s = json.loads(f.read_text())
        name = s["capture"].replace("CTU-IoT-Malware-Capture-", "M").replace("CTU-Honeypot-Capture-", "H")
        name = name.replace("_Somfy-01", "")
        cls = ", ".join(f"{k} {v:,}" for k, v in sorted(s["classes"].items(), key=lambda kv: -kv[1]))
        rows.append((esc(name), esc(s.get("family", "")), f"{s['pcap_mb']:.1f}", f"{s['packets']:,}",
                     f"{s['sessions']:,}", f"{100 * s['matched_packet_frac']:.2f}", esc(cls)))
    return rows


def table(ds, caption, label):
    head = (r"\begin{table*}[t]" "\n" r"\centering" "\n" rf"\caption{{{caption}}}" "\n" rf"\label{{{label}}}" "\n"
            r"\footnotesize" "\n" r"\begin{tabular}{llrrrrp{7.2cm}}" "\n" r"\toprule" "\n"
            r"Capture & Family / device & MB & Packets & Sessions & Matched \% & Sessions per class \\" "\n"
            r"\midrule")
    body = "\n".join(" & ".join(r) + r" \\" for r in capture_rows(ds))
    return head + "\n" + body + "\n" + r"\bottomrule" + "\n" + r"\end{tabular}" + "\n" + r"\end{table*}"


def main():
    parts = [r"""% ---------------------------------------------------------------------------
\appendices
\section{Datasets in detail}
Tables~\ref{tab:capiot} and~\ref{tab:capmed} list every capture used. IoT-23 captures are named
by their scenario number (M = malware, H = honeypot/benign device); ``Matched'' is the share of
IPv4 packets attributed to a labelled Zeek connection. MedBIoT labels are per file, so every
packet of a file belongs to its class.""",
             table("iot23", "IoT-23 captures (Stratosphere Lab~\\cite{iot23}).", "tab:capiot"),
             table("medbiot", "MedBIoT fine-grained captures~\\cite{medbiot}.", "tab:capmed"),
             r"""
\section{Settings}
\textbf{Sampling.} At most 20\,000 (IoT-23) / 5\,000 (MedBIoT) sessions per (capture, class);
classes with fewer than 200 / 100 sessions are dropped (IoT-23: C\&C of a few captures is kept
because the class is large overall; FileDownload with 3 sessions is dropped).
\textbf{Models.} DT: scikit-learn defaults; RF: 100 trees; KNN: $k{=}5$ on z-scored features (Eq.~6
of~\cite{he2024}); XGB: 200 trees, depth 6, learning rate 0.1; MLP: 128--64 ReLU units, Adam, early
stopping. Cascade stages and CAGS use a light XGB (60 trees, depth 5, learning rate 0.2).
\textbf{GroupCascade.} Depths $\{1,2,3,5,8,\text{full}\}$, at most six stages, $\delta{=}0.003$,
FPR slack 0.2 points, threshold grid $\{0.50,0.55,\dots,0.95,0.97,0.98,0.99,0.995,0.999\}$ for
$\tau_b$ and $\tau_m$ independently, validation = latest 25\,\% of each (capture, class) of the
training data, CAGS search on at most 30\,000 training rows.
\textbf{Host context.} Window $W{=}60$\,s; sessioniser idle timeout 60\,s (MedBIoT).
\textbf{Hardware.} One Windows 11 laptop (16 logical cores, 16\,GB RAM), Python 3.14,
scikit-learn 1.9, XGBoost 3.4; costs measured on a single core.

\section{MedBIoT figures}
\begin{figure*}[!t]
\centering
\begin{minipage}[b]{0.49\textwidth}\centering
\includegraphics[width=\linewidth]{medbiot/fig_depth_heatmap.pdf}\\[2pt]
{\footnotesize (a) Macro-F1 per group and packet depth}
\end{minipage}\hfill
\begin{minipage}[b]{0.49\textwidth}\centering
\includegraphics[width=\linewidth]{medbiot/fig_shap_groups.pdf}\\[2pt]
{\footnotesize (b) Share of mean $|$SHAP$|$ per group and class}
\end{minipage}
\caption{MedBIoT counterparts of Figs.~\ref{fig:depth} and~\ref{fig:shap} (temporal split).}
\label{fig:medbiot}
\end{figure*}
\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{medbiot/fig_protocol_audit.pdf}
\caption{MedBIoT counterpart of Fig.~\ref{fig:audit}: macro-F1 (RF) under the three evaluation protocols.}
\label{fig:auditmed}
\end{figure}
Fig.~\ref{fig:medbiot} and Fig.~\ref{fig:auditmed} repeat the depth, attribution and protocol
analyses on MedBIoT.

\section{Reproducibility}
All code, the dataset download scripts and every result file are in the accompanying
repository (\texttt{iot-groupcascade}). \texttt{scripts/reproduce.sh} re-runs the whole study:
download, parsing, cost measurement, experiments E1--E8, figures, tables and this paper's
Word version. Twelve unit tests check the parser on hand-crafted packets, the causality of the
host context, the temporal split, the cascade, and that the online and offline extractors produce
identical features on real traffic.
"""]
    (ROOT / "paper" / "appendix.tex").write_text("\n".join(parts), encoding="utf-8")
    print("wrote paper/appendix.tex")


if __name__ == "__main__":
    main()
