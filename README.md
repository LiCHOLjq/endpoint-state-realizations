# Minimum state realizations for the endpoints of two-layer random walks

This repository contains the network inputs, numerical experiments and certificates for a diffusion that chooses a graph layer at initialization and stays in it until a geometric stopping time. The cost is the number of internal states needed to reproduce the terminal-vertex distribution from every source.

| Network | Visible vertices | Minimum states at zero error | Minimum states at tolerance 0.001 |
|---|---:|---:|---:|
| CS-Aarhus | 61 | 120 | 77–120 |
| EU Air Transportation | 184 | 227 | 226 |
| Lazega Law Firm | 71 | 74–95 | 72–95 |
| Vickers–Chan | 29 | 32–38 | 30–38 |

All entries use continuation probability 0.85 and maximum per-source total variation. Ranges give certified lower and upper bounds on the minimum. For EU Air the explicit 226-state chain has certified error at most 0.0008327152117.

## Check the stored results

Run this command from the repository root with Python 3.10 or later. It uses the standard library.

```sh
python -B artifact/reproduce.py --check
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
```

The first experiment recomputes the endpoint tables, split witnesses, rational feasibility checks and 184 EU Air row bounds. The supplementary command verifies the global Bellman lower bounds, the layer-activity analysis and the certified intervals of tolerances. See the [experiment guide](artifact/README.md), [supplementary methods](supplement/README.md) and [verification record](supplement/verification.json).

## Data and attribution

The four source archives retain the original network data, author attributions and license notices. CS-Aarhus, Lazega and Vickers–Chan carry the supplied Open Database License and Database Contents License. The EU Air archive supplies the GNU Free Documentation License for its document and separate conditions governing use of the data. Consult each original notice when reusing the inputs. [Data sources, upstream repositories and licenses](artifact/data/NOTICE.md)
