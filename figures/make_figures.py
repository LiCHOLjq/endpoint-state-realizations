"""Rebuild the split-label and EU Air per-source error figures from archived integer certificates.

Run with Python and Matplotlib from any working directory:
    python make_figures.py

The script preserves the supplied study files and writes two adjacent vector PDFs.
"""

import json
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import FormatStrFormatter


OUT = Path(__file__).resolve().parent
ARCHIVE = OUT.parent / "artifact" / "endpoint"
NETWORKS = {
    "CS-Aarhus": "CS-Aarhus",
    "EU-Air-Transportation-Multiplex": "EU Air",
    "Lazega-Law-Firm": "Lazega",
    "Vickers-Chan-7th-Graders": "Vickers–Chan",
}
SCOPES = {
    "full": "Full graph",
    "common_once": "One-pass restriction",
    "common_core": "Fixed-point restriction",
}
INK = "#243443"
BLUE = "#0C607F"
OCHRE = "#93460E"


def export(fig, name, title, subject):
    fig.savefig(
        OUT / name,
        facecolor="white",
        metadata={"Title": title, "Subject": subject, "CreationDate": None},
    )
    plt.close(fig)


def plot_scopes():
    source = json.loads((ARCHIVE / "zero_gates.json").read_text(encoding="utf-8"))
    records = {(r["network"], r["scope"]): r for r in source["scopes"]}
    expected = {(n, s) for n in NETWORKS for s in SCOPES}
    assert len(records) == len(source["scopes"]) and set(records) == expected
    assert source["alpha"] == "17/20"

    fig, axes = plt.subplots(1, 3, figsize=(150 / 25.4, 56 / 25.4), sharey=True)
    fig.subplots_adjust(left=0.165, right=0.995, top=0.80, bottom=0.27, wspace=0.15)
    for ax, (scope, title) in zip(axes, SCOPES.items()):
        ax.set_title(title, fontsize=8.6, weight="semibold", pad=9)
        ax.set_xlim(-3.5, 91)
        ax.set_ylim(3.55, -0.55)
        ax.set_xticks([0, 30, 60])
        ax.set_yticks(range(len(NETWORKS)), labels=NETWORKS.values())
        ax.grid(axis="x", color="#D9DFE2", linewidth=0.65)
        ax.tick_params(axis="y", length=0, pad=6)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_bounds(0, 60)

        for row, network in enumerate(NETWORKS):
            rec = records[network, scope]
            k, n = rec["exact_threshold_certified"], rec["vertices"]
            assert len({w["pivot"] for w in rec["witnesses"]}) == k
            assert k + rec["threshold_rejected"] == n
            percent = 100 * k / n
            ax.hlines(row, 0, percent, color=BLUE, lw=1.6)
            ax.plot(percent, row, "o", ms=4.6, mec=BLUE, mfc=BLUE if k else "white")
            ax.annotate(
                f"{k}/{n}",
                (percent, row),
                xytext=(4.0, 0),
                textcoords="offset points",
                va="center",
                fontsize=7.8,
            )
    fig.supxlabel("Vertices certified to require a split (%)", fontsize=9, y=0.025)
    export(
        fig, "pivots_by_scope.pdf", "Certified split labels across graph restrictions",
        "Source: artifact/endpoint/zero_gates.json. Dots give 100 times certified "
        "pivots divided by the vertices retained in that scope.",
    )


def plot_bounds():
    source = json.loads(
        (ARCHIVE / "air226" / "certificate.json").read_text(encoding="utf-8")
    )
    numerators = sorted(source["upper_numerators_by_source"].values())
    denominator = source["bound_denominator"]
    assert len(numerators) == source["rows"] == 184 and source["hidden_states"] == 226
    assert numerators[0] >= 0
    assert numerators[-1] == source["max_tv_upper_numerator"]
    assert 1000 * numerators[-1] < denominator
    bounds = [v / denominator for v in numerators]
    count = len(bounds)
    tolerance = 0.001

    fig, ax = plt.subplots(figsize=(150 / 25.4, 64 / 25.4))
    fig.subplots_adjust(left=0.171, right=0.974, top=0.955, bottom=0.215)
    ax.set_xlim(-1, count + 2)
    ax.set_ylim(0, 0.001095)
    ax.set_xticks([1, 46, 92, 138, 184])
    ax.set_yticks([0, 0.00025, 0.00050, 0.00075, 0.001])
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.5f"))
    ax.spines["bottom"].set_bounds(1, count)
    ax.spines["left"].set_bounds(0, tolerance)
    ax.set_xlabel("Source rank (ascending bound)")
    ax.set_ylabel("Certified upper bound on TV", labelpad=6)
    ax.grid(axis="y", color="#DEE3E6", lw=0.6)
    ax.plot(range(1, count + 1), bounds, linestyle="none", marker="o",
            color=BLUE, markersize=2.7, markeredgewidth=0)
    ax.axhline(tolerance, color=OCHRE, lw=1.1, ls=(0, (4, 3)))
    ax.text(3, tolerance + 0.000027, "Tolerance  0.001", color=OCHRE, va="bottom")
    ax.annotate(
        f"Maximum  {bounds[-1]:.7f}",
        xy=(count - 5, bounds[-1]),
        xytext=(count - 52, 0.00070),
        ha="center", va="center", color=INK,
        arrowprops={"arrowstyle": "-", "lw": 0.75, "color": INK},
    )
    export(
        fig, "air_row_bounds.pdf", "Per-source error bounds for the EU Air realization",
        "Source: artifact/endpoint/air226/certificate.json. Each dot is an "
        "archived integer upper bound divided by the recorded common denominator.",
    )


if __name__ == "__main__":
    with mpl.rc_context({
        "font.family": "DejaVu Sans", "font.size": 8.5,
        "axes.labelsize": 9, "axes.axisbelow": True, "axes.linewidth": 0.65,
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#6B7981",
        "xtick.color": INK, "ytick.color": INK, "text.color": INK, "axes.labelcolor": INK,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5, "pdf.fonttype": 42,
    }):
        plot_scopes()
        plot_bounds()
