# Minimum state realizations for the endpoints of two-layer random walks

This repository contains the network inputs, numerical experiments and certificates for a diffusion that chooses a graph layer at initialization and stays in it until a geometric stopping time. The cost is the number of internal states needed to reproduce the terminal-vertex distribution from every source.

| Network | Visible vertices | Minimum states at zero error | Minimum states at tolerance 0.001 |
|---|---:|---:|---:|
| CS-Aarhus | 61 | 120 | 77–120 |
| EU Air Transportation | 184 | 227 | 226 |
| Lazega Law Firm | 71 | 75–95 | 75–95 |
| Vickers–Chan | 29 | 32–38 | 31–38 |

All entries use continuation probability 0.85 and maximum per-source total variation. Ranges give certified lower and upper bounds on the minimum. Two EU Air chains with 226 states have certified errors at most 0.0008327152117 and 0.0008294612. The first supplies the per-source plot. The second tightens the tolerance interval. The [split-set witnesses](supplement/splits/witnesses.json) strengthen the Lazega and Vickers–Chan lower bounds.

## Check the stored results

Run these commands from the repository root with Python 3.10 or later. Both use the standard library. The first checks the original component results. The second combines the exact feasibility checks with constraints on where labels must split, giving the tighter intervals in the table.

```sh
python -B artifact/reproduce.py --check
python -B supplement/splits/verify.py
```

On Linux, `sha256sum --check SHA256SUMS` from the repository root also compares the public package files, including the supplementary certificates and verification record, with the release manifest.

## Recompute the certificates

The following commands use the pinned, hash-checked wheels for CPython 3.12 on x86-64 Linux with glibc 2.27 or later. The input data are included in the repository.

```sh
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install --only-binary=:all: --index-url https://pypi.org/simple --require-hashes -r artifact/dependencies/requirements.txt
"$work/venv/bin/python" -B artifact/reproduce.py --output "$work/results"
"$work/venv/bin/python" -B artifact/reproduce.py --check --output "$work/results"
"$work/venv/bin/python" -B supplement/reproduce.py
"$work/venv/bin/python" -B supplement/splits/verify.py
"$work/venv/bin/python" -B supplement/air/verify.py
"$work/venv/bin/python" -B supplement/count_transitions.py
"$work/venv/bin/python" -B supplement/compare_fit.py
```

The first experiment recomputes the endpoint tables, split witnesses, rational feasibility checks and 184 EU Air row bounds. The supplementary command verifies the global Bellman lower bounds, the layer-activity analysis and the certified intervals of tolerances. See the [experiment guide](artifact/README.md), [supplementary methods](supplement/README.md) and [verification record](supplement/verification.json).

The [fine-grid verifier](supplement/air/README.md) checks the second integer model and its 184 row bounds. The transition counter checks the one-step label distributions and reports the number of positive entries. The last command performs an optional fresh fit, quantization and verification. Replaying a stored chain should reproduce each numerator. A fresh fit may have different integer weights and must pass the error criterion for every source. See the [refit comparison](supplement/refit_check.json).

## Rebuild the figures

These scripts read the archived JSON records and write the four experimental plots and an additional coarse-grid comparison to `figures/`. The plots were generated with Python 3.11, Matplotlib 3.10.9, NumPy 2.4.0 and Matplotlib's DejaVu Sans font. From the repository root on Linux, create a separate plotting environment and run

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install matplotlib==3.10.9 numpy==2.4.0
.venv/bin/python -B figures/make_figures.py
.venv/bin/python -B figures/plot_baseline_errors.py
.venv/bin/python -B figures/plot_tolerance_states.py
```

| Figure | Source data |
|---|---|
| [Fraction of vertices certified to require a split](figures/pivots_by_scope.pdf) | [Integer threshold counts on the full and restricted graphs](artifact/endpoint/zero_gates.json) |
| [Worst-source errors of the four visible-state baselines](figures/baseline_errors.pdf) | [Full-network baseline fits at continuation probability 0.85](artifact/endpoint/results_extended.json) |
| [Error upper bounds for all 184 EU Air sources](figures/air_row_bounds.pdf) | [Integer certificate for the 226-state chain](artifact/endpoint/air226/certificate.json) |
| [EU Air state counts from the coarse grid](figures/tolerance_states.pdf) | [Rational pivot bounds and chain upper bound](supplement/results.json) |
| [Certified EU Air state counts over tolerance](figures/tolerance_states_refined.pdf) | [First-hit bounds](supplement/results.json) and [fine-grid chain](supplement/air/certificate.json) |

## Data and attribution

The four source archives retain the original network data, author attributions and license notices. CS-Aarhus, Lazega and Vickers–Chan carry the supplied Open Database License and Database Contents License. The EU Air archive supplies the GNU Free Documentation License for its document and separate conditions governing use of the data. Consult each original notice when reusing the inputs. [Data sources, upstream repositories and licenses](artifact/data/NOTICE.md)
