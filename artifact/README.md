# Stopped walks on multiplex graphs

This offline artifact computes the minimum number of hidden states needed to reproduce all-source endpoint distributions when a walk chooses one of two observed layers at its start and retains that choice. At continuation probability 0.85, the zero-error minimum is 120 on CS-Aarhus and 227 on EU Air. At maximum per-source total variation 0.001, EU Air has minimum 226.

## Check the published records

From this directory, run the following with Python 3.10 or later. This check uses the standard library.

```sh
python reproduce.py --check
```

The command checks the SHA-256 inventory, reconstructs the selected layers and all four retained edge pairs from original ZIPs, and checks the links between source files, results and independent witnesses. It verifies the two exact minima, two remaining certified intervals, the 184 per-source integer bounds for the 226-state model, and the 42 distinct EU Air labels supplying its lower bound.

## Recompute from an isolated environment

The pinned wheel hashes correspond to CPython 3.12 on x86-64 Linux with glibc 2.27 or later. Use a Python installation with `venv` and `pip`. The following commands install the three packages from the Python Package Index, run the complete experiment and recheck the new records. `mktemp` creates a fresh location outside the artifact.

```sh
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
"$work/venv/bin/python" -m pip --disable-pip-version-check install --only-binary=:all: --index-url https://pypi.org/simple --require-hashes -r dependencies/requirements.txt
"$work/venv/bin/python" reproduce.py --output "$work/results"
"$work/venv/bin/python" reproduce.py --check --output "$work/results"
```

The runner sets numerical-library thread counts to one and refuses to overwrite an existing output directory. On a different platform, install compatible NumPy, SciPy and python-flint packages for that interpreter before invoking `reproduce.py`. The original versions and wheel hashes are in [the requirements file](dependencies/requirements.txt).

The [offline replay receipt](verification/offline_replay.json) records the isolated environment, elapsed times, generated file hashes, and comparison of every EU Air row with the frozen certificate. This run also repeated the optional candidate search and integer quantization.

## What the six stages compute

| Stage | Calculation | New output |
|---|---|---|
| `endpoint/science.py` | All-source endpoint tables, visible-chain controls and pivot witnesses on four graphs, three restrictions and three damping values. | `results_extended.json` |
| `endpoint/external_verify.py` | Original-ID audit from source ZIPs, using integer lower approximations and a separate witness optimization at continuation 0.85. | `zero_gates.json` |
| `exact/joint.py` | Singleton-set tests and constructive replay of candidate chains. | `joint.json` |
| `exact/rational.py` | Exact rational feasibility, eight small exhaustive optima, and twelve synthetic controls. | `rational.json` |
| `exact/local.py` | Rationally verified feasible sets and disjoint forbidden sets for Lazega and Vickers–Chan. | `local.json` |
| `endpoint/air226/certify.py` | Integer verification of the frozen EU Air model against the original layers for every source. | `air226/certificate.json` |

The Lazega and Vickers–Chan zero-error bounds from the frozen witnesses are 74–95 and 32–38, respectively. Floating-point tie choices in candidate search can change feasible sets across platforms. The rational verifier tests each proposed set. The EU Air integer upper bound for the frozen candidate is 16,654,304,234 / 20,000,000,000,000. Its 184 numerators can each be compared directly across runs. Fresh run timestamps and recorded elapsed times vary.

## Files and provenance

- The four original archives, their raw-edge hashes, the retained vertex IDs and the source acknowledgments are under [data](data/NOTICE.md). The original license documents and source READMEs are also extracted under `data/licenses/`.
- The primary study protocol, thresholds, code and frozen outputs are under `endpoint/`. The early `results.json` records the full and iteratively restricted graph runs. The reported 36-configuration run is `results_extended.json`. [Original-input validation](endpoint/external_status.md)
- The exact-state experiment has its own protocol, code, rational certificates and construction notes. [Exact feasibility and state counts](exact/RESULTS.md)
- The EU Air model file encodes integer transition weights and original visible labels. The bundle also includes the optional search program and its floating-point output. [Candidate construction and verification](endpoint/air226/README.md)
