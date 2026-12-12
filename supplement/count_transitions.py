"""Read-only structural comparison. Run: python -B supplement/count_transitions.py"""
from pathlib import Path
from collections import Counter
import sys
import numpy as np

if not __debug__:
    raise SystemExit("Use Python without -O or -OO.")
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / "artifact" / "endpoint"))
from external_verify import graph_rows, read_raw

for archive in sorted((repo / "artifact" / "data" / "inputs").glob("*/source.zip")):
    layers, edges, _ = read_raw(archive)
    ids, original = graph_rows(edges, "full")
    n = len(ids)
    layer_supports = []
    isolates = []
    for A in original:
        absent = ~A.any(axis=1)
        isolates.append(int(absent.sum()))
        B = A.copy()
        B[absent, absent] = 1
        layer_supports.append(B)
    # Each positive probability is 1/degree, so support equality is exact.
    equal = (layer_supports[0] == layer_supports[1]).all(axis=1)
    nonzeros = [int(np.count_nonzero(B)) for B in layer_supports]
    assert not equal.any()
    print(archive.parent.name, "layers", layers, "n", n,
          "one-step-equivalent pairs", int(equal.sum()), "isolates", isolates,
          "lift nnz by layer", nonzeros)
    if archive.parent.name.startswith("EU-Air"):
        raw_q = 2*n
        raw_nnz = sum(nonzeros)
        active_q = raw_q - sum(isolates)
        active_nnz = raw_nnz - sum(isolates)
        print("EU Air active-layer row counts", [n-i for i in isolates],
              "active nnz by layer", [c-i for c, i in zip(nonzeros, isolates)])

f = repo / "artifact" / "endpoint" / "air226" / "candidate.npz"
with np.load(f, allow_pickle=False) as model:
    W = model["weights"]
    label = model["labels"]
    units = int(model["denominator"])
n = len(set(label))
q = len(label)
k = 2*n - q
assert len(set(label[:n])) == n and set(label[k:n]) == set(label[n:])
assert W.shape == (q,q) and W.min() >= 0 and (W.sum(axis=1) == units).all()
assert np.array_equal(W[n:,n:], np.eye(q-n, dtype=W.dtype)*units)
nonzero = W > 0
assert np.all(np.diag(nonzero))
sections = (slice(0,k), slice(k,n), slice(n,q))
assert (raw_q, raw_nnz, q, int(nonzero.sum())) == (368, 1957, 226, 24378)
print("EU Air model groups (singleton, split source, absorbing copy):", (k,n-k,q-n))
print("Nonzero counts by source/destination group:")
for rows in sections:
    print([int(nonzero[rows, cols].sum()) for cols in sections])
print("Model row widths, width: number of rows", sorted(Counter(nonzero.sum(1).tolist()).items()))

# CSR T only: 8-byte values, 4-byte column indices, one 4-byte pointer per
# row plus a sentinel. Treat the raw layer pair as one block-diagonal CSR.
for name, size, count in [
    ("full lift", raw_q, raw_nnz),
    ("isolated rows removed", active_q, active_nnz),
    ("quantized model", q, int(nonzero.sum())),
]:
    print(name, "rows", size, "nnz", count, "CSR bytes", 12*count + 4*(size+1))
