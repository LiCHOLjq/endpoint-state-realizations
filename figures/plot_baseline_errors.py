"""Render the reported one-state-per-vertex baseline fits on the four full graphs."""

import json
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
from matplotlib import pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "artifact" / "endpoint" / "results_extended.json"
NETWORKS = {
    "CS-Aarhus": "CS-Aarhus",
    "EU-Air-Transportation-Multiplex": "EU Air",
    "Lazega-Law-Firm": "Lazega",
    "Vickers-Chan-7th-Graders": "Vickers–Chan",
}
MODELS = {
    "pooled_edges": "Edge\nunion",
    "averaged_transitions": "Per-step\naverage",
    "bellman_rows": "Fitted row\nmixture",
    "inverse_projected": "Projected\ninverse",
}


def load_errors():
    rows = json.loads(SOURCE.read_text(encoding="utf-8"))["rows"]
    selected = [row for row in rows if row["scope"] == "full" and row["alpha"] == 0.85]
    controls = {row["network"]: row["controls"] for row in selected}
    if len(selected) != len(NETWORKS) or controls.keys() != NETWORKS.keys():
        raise ValueError("Expected one full-graph record per network at alpha = 0.85.")
    return np.array([[controls[name][model]["maximum"] for model in MODELS] for name in NETWORKS])


def label_color(rgb):
    """Select black or white using the relative luminance of the cell."""
    srgb = np.asarray(rgb[:3])
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    return "black" if linear @ [0.2126, 0.7152, 0.0722] > 0.179 else "white"


def main():
    errors = load_errors()
    norm = mpl.colors.LogNorm(0.001, 1)
    if np.any((errors < norm.vmin) | (errors > norm.vmax)) or not np.isfinite(errors).all():
        raise ValueError("A baseline is outside the displayed color scale.")
    cmap = mpl.colors.LinearSegmentedColormap.from_list(
        "teal", ["#f7fafa", "#c4dfe6", "#73b0c0", "#0c607f", "#143d54"]
    )
    style = {"font.family": "DejaVu Sans", "font.size": 9, "pdf.fonttype": 42,
             "text.color": "#243443", "xtick.color": "#243443", "ytick.color": "#243443"}
    with mpl.rc_context(style):
        fig = plt.figure(figsize=(150 / 25.4, 2.35), facecolor="white")
        grid = fig.add_axes([0.19, 0.29, 0.80, 0.53])
        for row, values in enumerate(errors):
            for col, value in enumerate(values):
                color = cmap(norm(value))
                cell = mpl.patches.Rectangle((col, row), 1, 1, facecolor=color,
                                             edgecolor="white", linewidth=1.15)
                grid.add_patch(cell)
                grid.text(col + 0.5, row + 0.5, f"{value:.5f}", ha="center", va="center",
                          color=label_color(color), fontsize=9)
        grid.set(xlim=(0, len(MODELS)), ylim=(len(NETWORKS), 0))
        grid.set_xticks(np.arange(len(MODELS)) + 0.5, MODELS.values())
        grid.set_yticks(np.arange(len(NETWORKS)) + 0.5, NETWORKS.values())
        grid.xaxis.tick_top()
        grid.tick_params(length=0, pad=4)
        for spine in grid.spines.values():
            spine.set_visible(False)

        # Manual vector swatches keep both the matrix and legend resolution-independent.
        legend = fig.add_axes([0.19, 0.145, 0.80, 0.034])
        edges = np.geomspace(norm.vmin, norm.vmax, 121)
        for lo, hi in zip(edges[:-1], edges[1:]):
            legend.axvspan(lo, hi, color=cmap(norm(np.sqrt(lo * hi))), linewidth=0)
        legend.set(xscale="log", xlim=(norm.vmin, norm.vmax), yticks=[])
        legend.set_xticks([0.001, 0.01, 0.1, 1], ["0.001 (tolerance)", "0.01", "0.1", "1"])
        legend.minorticks_off()
        legend.tick_params(axis="x", length=2, labelsize=8, pad=2)
        legend.get_xticklabels()[0].set_ha("left")
        legend.get_xticklabels()[-1].set_ha("right")
        legend.set_title("Maximum per-source total variation (log scale)", fontsize=8, pad=3)
        for spine in legend.spines.values():
            spine.set_visible(False)
        fig.savefig(HERE / "baseline_errors.pdf", metadata={
            "Title": "One-state-per-vertex baseline errors",
            "Subject": "Maximum per-source total variation on four full graphs at alpha = 0.85",
            "CreationDate": None, "ModDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()
