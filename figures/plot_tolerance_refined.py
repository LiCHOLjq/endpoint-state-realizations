"""Draw EU Air tolerance intervals from the first-hit and refined chain certificates.

Run this file in the figures directory or pass --root <repository> to locate
the exact singleton tests, first-hit witnesses, and both integer certificates.
No optimization is performed by this plotting script.
"""

import argparse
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


def read_bounds(root, certificate):
    artifact = root / "artifact"
    supplement = root / "supplement"
    proof = json.loads((supplement / "results.json").read_text("utf-8"))
    records = proof["tolerance_plateaux"]["ordered_witnesses"]
    pivots = [row["pivot"] for row in records]
    bounds = [Fraction(row["numerator"], row["denominator"]) for row in records]
    assert len(set(pivots)) == len(bounds) == 43
    assert bounds == sorted(bounds, reverse=True)
    assert pivots[-1] == 119
    limit = Fraction(12, 10000)

    exact = json.loads((artifact / "exact" / "rational.json").read_text("utf-8"))
    network = exact["graphs"]["EU-Air-Transportation-Multiplex"]
    assert network["states_constructible"] == 227
    old = artifact / "endpoint" / "air226" / "certificate.json"
    coarse = json.loads(old.read_text("utf-8"))
    assert coarse["hidden_states"] == 226 and coarse["rows"] + len(bounds) == 227
    old_upper = Fraction(coarse["max_tv_upper_numerator"], coarse["bound_denominator"])
    stored = proof["tolerance_plateaux"]["chain_upper_bound"]
    assert old_upper == Fraction(stored["numerator"], stored["denominator"])

    refined = json.loads(certificate.read_text("utf-8"))
    assert refined["rows"] == 184 and refined["hidden_states"] == 226
    assert refined["archive_sha256"] == coarse["archive_sha256"]
    by_id = refined["upper_numerators_by_source"]
    assert len(by_id) == 184 and set(by_id) == set(coarse["upper_numerators_by_source"])
    assert min(by_id.values()) >= 0 and max(by_id.values()) == refined["max_tv_upper_numerator"]
    upper = Fraction(max(by_id.values()), refined["bound_denominator"])
    assert 0 < bounds[-1] < upper < old_upper < limit < bounds[-2]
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
    # Both outer endpoints of the displayed tolerance range are included.
    full.plot([0, end], [227, 226], "o", ms=4.3, color=TEAL, clip_on=False, zorder=4)
    full.set_ylabel("Minimum states")
    full.set_title("Full tolerance range", loc="left", fontweight="semibold", pad=18)
    zoom.set_title("Transition detail", loc="left", fontweight="semibold", pad=18)
    zoom.set_xticks([d, u], labels=[f"{d:.9f}", f"{u:.9f}"])
    for x, label in [(d, r"$d$"), (u, r"$u^\prime$")]:
        zoom.axvline(x, color="#AE9275", linestyle=":", linewidth=0.7, zorder=0)
        zoom.text(x, 1.03, label, transform=zoom.get_xaxis_transform(), ha="center", va="bottom")
    zoom.text((d + u) / 2, 226.5, "226 or 227", ha="center", va="center",
              color=OCHRE, fontsize=8)
    # The 227 plateau excludes d. The 226 plateau includes the refined upper endpoint.
    zoom.plot(d, 227, "o", mec=TEAL, mfc="white", ms=5, mew=1.2)
    zoom.plot(u, 226, "o", mec=TEAL, mfc=TEAL, ms=5, mew=1.2)
    fig.supxlabel(r"Maximum per-source total variation tolerance $\varepsilon$ ($\times 10^{-3}$)",
                  fontsize=9, y=0.025)
    fig.savefig(
        output, facecolor="white",
        metadata={"Title": "Certified EU Air state counts with refined tolerance bounds",
                  "Subject": "Exact 227- and 226-state plateaux and unresolved interval",
                  "CreationDate": None, "Creator": None, "Producer": None},
    )
    plt.close(fig)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--certificate", type=Path,
                        help="Optional path for the refined candidate certificate")
    parser.add_argument("--output", type=Path, default=HERE / "tolerance_states_refined.pdf")
    args = parser.parse_args()
    cert = args.certificate or args.root / "supplement" / "air" / "certificate.json"
    with mpl.rc_context({
        "font.family": "DejaVu Sans", "font.size": 8.5,
        "axes.titlesize": 9, "axes.labelsize": 9, "axes.linewidth": 0.65,
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#6B7981",
        "xtick.color": INK, "ytick.color": INK, "text.color": INK, "axes.labelcolor": INK,
        "xtick.major.size": 2.5, "pdf.fonttype": 42,
    }):
        draw_plateaux(*read_bounds(args.root, cert), args.output)
