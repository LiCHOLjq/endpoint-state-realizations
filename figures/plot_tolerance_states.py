"""Plot the EU Air tolerance intervals from the exact checks in the supplement.

Run this script with Python and Matplotlib from any working directory.
The supplementary certificates and the network artifact provide its inputs.
"""

import json
from fractions import Fraction
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
from matplotlib import pyplot as plt


HERE = Path(__file__).resolve().parent
TEAL = "#0C607F"
OCHRE = "#93460E"
INK = "#243443"
SHADE = "#F6E9D9"


def read_bounds():
    proof = json.loads((HERE.parent / "supplement" / "results.json").read_text("utf-8"))
    records = proof["tolerance_plateaux"]["ordered_witnesses"]
    pivots = [row["pivot"] for row in records]
    bounds = [Fraction(row["numerator"], row["denominator"]) for row in records]
    assert len(set(pivots)) == len(bounds) == 43
    assert bounds == sorted(bounds, reverse=True)
    assert pivots[-1] == 119
    candidate = proof["tolerance_plateaux"]["chain_upper_bound"]
    upper = Fraction(candidate["numerator"], candidate["denominator"])
    limit = Fraction(12, 10000)

    # Check the upper constructions directly against the archived data.
    artifact = HERE.parent / "artifact"
    exact = json.loads((artifact / "exact" / "rational.json").read_text("utf-8"))
    network = exact["graphs"]["EU-Air-Transportation-Multiplex"]
    state_count = network["states_constructible"]
    certificate = artifact / "endpoint" / "air226" / "certificate.json"
    model = json.loads(certificate.read_text("utf-8"))
    assert state_count == 227 and model["hidden_states"] == 226
    assert model["rows"] + len(bounds) == state_count
    assert upper == Fraction(model["max_tv_upper_numerator"], model["bound_denominator"])
    assert 0 < bounds[-1] < upper < limit < bounds[-2]
    return bounds[-1], upper, limit


def draw_plateaux(pivot_bound, candidate_bound, limit, output):
    # Plot all x coordinates in thousandths. The status comparisons above
    # use exact fractions; conversion to float occurs only inside the display.
    d, u, end = (float(1000 * value) for value in (pivot_bound, candidate_bound, limit))
    fig, (full, zoom) = plt.subplots(
        1, 2, figsize=(150 / 25.4, 61 / 25.4), gridspec_kw={"width_ratios": [1.0, 1.05]}
    )
    fig.subplots_adjust(left=0.117, right=0.972, top=0.76, bottom=0.29, wspace=0.32)
    margin = (u - d) * 0.60
    panels = ((full, 0, end), (zoom, d - margin, u + margin))
    for ax, lo, hi in panels:
        ax.axvspan(d, u, color=SHADE, linewidth=0, zorder=0)
        ax.hlines(227, lo, d, lw=2.2, color=TEAL)
        ax.hlines(226, u, hi, lw=2.2, color=TEAL)
        ax.hlines([226, 227], d, u, lw=1.1, linestyle=(0, (3, 2)), color=OCHRE)
        ax.set(xlim=(lo, hi), ylim=(225.68, 227.35), yticks=[226, 227])
        ax.spines["left"].set_bounds(226, 227)
        ax.tick_params(axis="y", length=2.5, pad=3)
    full.set_xticks([0, 0.4, 0.8, 1.2], labels=["0", "0.4", "0.8", "1.2"])
    full.set_ylabel("Minimum states")
    full.set_title("Full tolerance range", loc="left", fontweight="semibold", pad=18)
    zoom.set_title("Transition detail", loc="left", fontweight="semibold", pad=18)
    zoom.set_xticks([d, u], labels=[f"{d:.9f}", f"{u:.9f}"])
    for x, label in [(d, r"$d$"), (u, r"$u$")]:
        zoom.axvline(x, color="#AE9275", linestyle=":", linewidth=0.7, zorder=0)
        zoom.text(x, 1.03, label, transform=zoom.get_xaxis_transform(), ha="center", va="bottom")
    zoom.text((d + u) / 2, 226.5, "226 or 227", ha="center", va="center",
              color=OCHRE, fontsize=8)
    # The 227 plateau excludes d. The 226 plateau includes u.
    zoom.plot(d, 227, "o", mec=TEAL, mfc="white", ms=5, mew=1.2)
    zoom.plot(u, 226, "o", mec=TEAL, mfc=TEAL, ms=5, mew=1.2)
    fig.supxlabel(r"Maximum per-source total variation tolerance $\varepsilon$ ($\times 10^{-3}$)",
                  fontsize=9, y=0.025)
    fig.savefig(
        output, facecolor="white",
        metadata={"Title": "Certified EU Air state counts by tolerance",
                  "Subject": "Exact 227- and 226-state plateaux and unresolved interval",
                  "CreationDate": None},
    )
    plt.close(fig)


if __name__ == "__main__":
    with mpl.rc_context({
        "font.family": "DejaVu Sans", "font.size": 8.5,
        "axes.titlesize": 9, "axes.labelsize": 9, "axes.linewidth": 0.65,
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#6B7981",
        "xtick.color": INK, "ytick.color": INK, "text.color": INK, "axes.labelcolor": INK,
        "xtick.major.size": 2.5, "pdf.fonttype": 42,
    }):
        draw_plateaux(*read_bounds(), HERE / "tolerance_states.pdf")
