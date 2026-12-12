"""Validate the fine-grid EU Air chain and verify all source bounds.

From the repository root: python -B supplement/air/verify.py
"""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
NETWORK = "EU-Air-Transportation-Multiplex"
M = 10**10  # transition denominator
L = 10**13  # auxiliary endpoint grid
FIT_HASH = "a7f13634c59778f807a547b17ff8ff6b71b91b3d42f048024634a3f22204839d"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(a):
    """Hash a numeric matrix in row-major, signed little-endian int64 form."""
    return sha256(np.asarray(a, dtype="<i8").tobytes(order="C")).hexdigest()


def quantize(fit):
    """Largest remainders of the binary64 scaled entries, stable by column."""
    assert fit.dtype == np.float64 and fit.shape == (226, 226)
    assert np.isfinite(fit).all() and fit.min() >= -1e-12
    assert np.max(np.abs(fit.sum(axis=1) - 1)) <= 1e-12
    scaled = np.maximum(fit, 0.0) * np.float64(M)
    w = np.floor(scaled).astype(np.int64)
    for i, row in enumerate(w):
        deficit = M - int(row.sum())
        assert 0 <= deficit <= len(row)
        order = np.argsort(-(scaled[i] - row), kind="stable")
        row[order[:deficit]] += 1
    assert w.min() >= 0 and (w.sum(axis=1) == M).all()
    return w


def residual_norm(w, x, labels, ids):
    """All products here use Python integers, including the matrix product."""
    e = np.eye(len(ids), dtype=np.int64)[[ids.index(j) for j in labels]]
    wo, xo, eo = w.astype(object), x.astype(object), e.astype(object)
    residual = 20 * M * xo - 3 * M * L * eo - 17 * (wo @ xo)
    return int(max(np.abs(residual).sum(axis=1)))


def rebuild(root, new_model=None):
    sys.path.insert(0, str(root / "endpoint"))
    from external_verify import DEN, HORIZON, graph_rows, read_raw, walk_floor

    folder = root / "endpoint" / "air226"
    frozen = folder / "result.npz"
    assert sha256(frozen.read_bytes()).hexdigest() == FIT_HASH
    archive = root / "data" / "inputs" / NETWORK / "source.zip"
    layers, edges, _ = read_raw(archive)
    ids, graphs = graph_rows(edges, "full")
    n = len(ids)
    assert n == 184 and layers == [2, 3] and DEN == 2 * L and HORIZON == 205
    with np.load(frozen, allow_pickle=False) as model:
        w = quantize(model["transition"])
        labels = model["labels"].tolist()
    assert len(labels) == 226 and sorted(labels[:n]) == ids
    gate, = [g for g in read_json(root / "endpoint" / "zero_gates.json")["scopes"]
             if g["network"] == NETWORK and g["scope"] == "full"]
    split = {r["pivot"] for r in gate["witnesses"]}
    assert set(labels[n:]) == split and len(split) == 42 and 119 not in split
    assert np.array_equal(w[n:, n:], np.eye(42, dtype=np.int64) * M)
    starts = [labels[:n].index(j) for j in ids]

    if new_model is None:
        with np.load(HERE / "candidate.npz", allow_pickle=False) as data:
            assert int(data["denominator"]) == M and int(data["endpoint_scale"]) == L
            assert data["weights"].dtype == np.int64 and np.array_equal(data["weights"], w)
            assert data["labels"].tolist() == labels
            assert data["destination_ids"].tolist() == ids
            x = data["endpoint_witness"]
    else:
        # Optional only. A fresh solve proposes a table, never the error bound.
        # Different numerical backends can propose slightly different witnesses.
        e = np.eye(n)[[ids.index(j) for j in labels]]
        guess = np.linalg.solve(np.eye(len(labels)) - 0.85 * w / M, 0.15 * e)
        x = np.rint(L * guess).astype(np.int64)
    assert x.dtype == np.int64 and x.shape == (len(labels), n)
    assert x.min() >= 0 and x.max() <= L
    rho = residual_norm(w, x, labels, ids)
    lower = walk_floor(graphs[0]) + walk_floor(graphs[1])
    slack = DEN - lower.sum(axis=1)
    assert (lower >= 0).all() and (slack >= 0).all()
    # Absolute differences are safely within int64 since each entry is at most
    # DEN and at most n entries plus one slack are added. Use Python ints below.
    assert (n + 1) * DEN < np.iinfo(np.int64).max
    b = (np.abs(2 * x[starts] - lower).sum(axis=1) + slack).tolist()
    d = 6 * M * L
    assert d % (2 * DEN) == 0
    bounds = {str(j): t * (d // (2 * DEN)) + rho for j, t in zip(ids, b)}
    worst = max(bounds.values())
    ties = [j for j in ids if bounds[str(j)] == worst]
    old = read_json(folder / "certificate.json")
    assert Fraction(worst, d) < Fraction(old["max_tv_upper_numerator"],
                                         old["bound_denominator"]) < Fraction(1, 1000)
    record = {
        "archive_sha256": sha256(archive.read_bytes()).hexdigest(),
        "fit_sha256": FIT_HASH,
        "weights_sha256": digest(w),
        "labels_sha256": digest(labels),
        "endpoint_witness_sha256": digest(x),
        "layer_ids": layers,
        "rows": n,
        "hidden_states": len(labels),
        "probability_denominator": M,
        "endpoint_scale": L,
        "target_denominator": DEN,
        "target_steps": HORIZON,
        "residual_max_row_sum": rho,
        "max_target_comparison": max(b),
        "bound_denominator": d,
        "max_tv_upper_numerator": worst,
        "worst_upper_bound_sources": ties,
        "upper_numerators_by_source": bounds,
    }
    return record, w, labels, x, ids


def main():
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, default=HERE.parents[1] / "artifact")
    parser.add_argument("--output", type=Path, help="also save the recomputed record")
    parser.add_argument("--new-model", type=Path,
                        help="generate and certify a new NPZ witness for the same chain")
    args = parser.parse_args()
    if args.new_model and (args.new_model.suffix != ".npz" or args.new_model.exists()):
        parser.error("--new-model must name a new file ending in .npz")
    if args.output and (args.output.suffix != ".json" or args.output.exists()):
        parser.error("--output must name a new file ending in .json")
    record, w, labels, x, ids = rebuild(args.artifact.resolve(), args.new_model)
    if args.new_model is None:
        if record != read_json(HERE / "certificate.json"):
            raise ValueError("A digest or certificate field differs from the stored record.")
    else:
        np.savez_compressed(args.new_model, weights=w, denominator=M, labels=labels,
                            endpoint_witness=x, endpoint_scale=L, destination_ids=ids)
    if args.output:
        args.output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    bound = Fraction(record["max_tv_upper_numerator"], record["bound_denominator"])
    print("Verified", record["rows"], "sources on", len(labels), "states.")
    print("Maximum TV upper bound:", bound)
    print("Tied source IDs:", record["worst_upper_bound_sources"])


if __name__ == "__main__":
    main()
