# EU Air at maximum-row TV 0.001

At continuation probability 17/20, **226 is the minimum number of states** on the full 184-label EU Air graph for this tolerance. The [original-input singleton audit](../zero_gates.json) identifies 42 labels that must split. The [concrete 226-state model](candidate.npz) attains a rigorously certified maximum-row TV bound of **16,654,304,234 / 20,000,000,000,000 = 0.0008327152117**. Twelve sources tie for the largest row upper bound, including source ID 1. The corresponding exact-replay minimum is 227. The approximate model adds original node ID 119 to the 141 labels kept singleton in the exact construction.

## Representation and verification

`candidate.npz` contains an integer 226-by-226 transition matrix named `weights`, a scalar denominator of 10,000,000 and an array named `labels` giving the original visible ID of every hidden state. Every row of weights sums to the denominator. The first 184 states form the designated starting states, with one for each distinct visible ID. The remaining 42 are absorbing copies. Source labels may have different order in the graph archive and in the model. The verifier matches both using the original IDs.

The [verifier](certify.py) reads the original edge archive, reconstructs the two stochastic layers and independently evaluates the candidate on a geometric horizon of 205 steps. For each transition, downward rounding on a fixed-point grid gives a componentwise lower bound on the endpoint probabilities. Truncation also decreases every entry. If two exact probability rows have lower tables $L$ and $K$, their total variation is at most $1-\sum_j\min(L_j,K_j)$. Thus the integer row-overlap calculation bounds both numerical and truncation error without a floating-point comparison. The [certificate](certificate.json) lists a separate rational upper bound for all 184 sources and includes SHA-256 hashes for the input, model and verifier.

## Candidate search

Adding ID 119 to the exact singleton set produces negative entries in the exact block formula. Clipping and normalizing its transition rows yielded a maximum TV of 0.002097961. A per-row linear program instead fits each endpoint row using a mixture of continuation rows at singleton labels and point masses at split labels. The residual contribution of repeated self-transitions is eliminated algebraically before fitting. Starting from the target endpoint rows, the first joint reconstruction had a floating-point estimated maximum TV of 0.0008294595. The transition rows were converted to integer weights by largest remainder. The stored certificate applies to these concrete weights. This search establishes sufficiency only. The 42 existing singleton obstructions supply the lower bound.

## Independent verification

From the artifact root on Linux, with NumPy and SciPy installed, run

```sh
d=endpoint
raw=data/inputs/EU-Air-Transportation-Multiplex/source.zip
PYTHONPATH="$d" python "$d/air226/certify.py" verify "$raw" "$d/air226/candidate.npz" checked.json
```

To repeat the numerical search and quantization separately, run

```sh
s=exact
PYTHONPATH="$d:$s" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python "$d/air226/probe.py" "$raw" "$s/rational.json" "$d/zero_gates.json" trial.json
PYTHONPATH="$d" python "$d/air226/certify.py" quantize trial.npz reconstructed.npz
PYTHONPATH="$d" python "$d/air226/certify.py" verify "$raw" reconstructed.npz independent.json
```

The numerical search may return different minimizing rows across solver versions. The independent integer verification command checks any submitted candidate directly. The recorded run used one server CPU core.
