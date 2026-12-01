"""Certify an integer-weight hidden chain directly against the archived graph."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

from external_verify import DEN, HORIZON, graph_rows, read_raw, walk_floor


MASS = 10**10
PROBABILITY_UNITS = 10**7


def quantize(source, dest):
    data = np.load(source)
    p = data["transition"]
    if p.min() < -1e-12 or np.max(np.abs(p.sum(axis=1)-1)) > 1e-12:
        raise ValueError("candidate is not stochastic")
    scaled = PROBABILITY_UNITS * np.maximum(p, 0)
    weights = np.floor(scaled).astype(np.int64)
    for i, row in enumerate(weights):
        units = int(PROBABILITY_UNITS - row.sum())
        if not 0 <= units <= len(row):
            raise ValueError("invalid number of remainder units")
        remainder_order = np.argsort(-(scaled[i] - row), kind="stable")
        row[remainder_order[:units]] += 1
    np.savez_compressed(dest, weights=weights, labels=data["labels"],
                        denominator=PROBABILITY_UNITS)


def verify(archive, stored, output):
    model = np.load(stored)
    weights = model["weights"]
    label = model["labels"].tolist()
    units = int(model["denominator"])
    q = len(label)
    if (weights.shape != (q, q) or weights.dtype != np.int64 or units != PROBABILITY_UNITS
            or weights.min() < 0 or np.max(np.abs(weights.sum(axis=1)-units))):
        raise ValueError("invalid integer transition table")
    layers, edges, edge_hash = read_raw(archive)
    labels, graphs = graph_rows(edges, "full")
    n = len(labels)
    if q != 226 or n != 184 or sorted(label[:n]) != labels or not set(label) <= set(labels):
        raise ValueError("invalid visible labels or source states")
    name = {v:i for i,v in enumerate(labels)}
    emit = np.eye(n, dtype=np.int64)[[name[v] for v in label]]
    if 20 * MASS * units >= np.iinfo(np.int64).max:
        raise ValueError("64-bit safety limit")
    constant = 3 * MASS * units * emit
    graph = csr_matrix(weights)
    x = np.zeros((q,n), dtype=np.int64)
    for _ in range(HORIZON):
        x = (constant + 17*(graph @ x)) // (20*units)
    if np.any(x < 0) or np.any(x.sum(axis=1) > MASS):
        raise ValueError("invalid componentwise lower endpoint bound")
    # Compare on the same integer denominator. Both tables bound their exact
    # endpoint laws below. TV(p,q)=1-sum_k min(p_k,q_k).
    target = walk_floor(graphs[0]) + walk_floor(graphs[1])
    if DEN % MASS:
        raise ValueError("incompatible denominators")
    starts = [label[:n].index(v) for v in labels]
    overlap = np.minimum(x[starts] * (DEN//MASS), target).sum(axis=1)
    upper = DEN - overlap
    if np.any(upper < 0) or np.any(1000 * upper >= DEN):
        raise ValueError("maximum row TV gate failed")
    worst = int(np.argmax(upper))
    out = dict(utc=datetime.now(timezone.utc).isoformat(), rows=n, hidden_states=q,
               singleton_labels=sorted(v for v in labels if label.count(v)==1),
               layer_ids=layers, geometric_rule="17/20 continue; 3/20 stop",
               probability_denominator=units, steps=HORIZON, hidden_mass_scale=MASS,
               geometric_tail=(17/20)**HORIZON,
               max_hidden_row_missing_mass_numerator=int((MASS-x.sum(axis=1)).max()),
               bound_denominator=DEN,max_tv_upper_numerator=int(upper[worst]),
               max_tv_upper=float(upper[worst]/DEN),worst_upper_bound_source=labels[worst],
               upper_numerators_by_source=dict(zip(map(str,labels),map(int,upper))),
               archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
               edge_sha256=edge_hash,model_sha256=hashlib.sha256(stored.read_bytes()).hexdigest(),
               verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    output.write_text(json.dumps(out,indent=1),encoding="utf8")
    print(f"Certified {q} states, upper bound {upper[worst]}/{DEN} = {upper[worst]/DEN:.12f}.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="mode",required=True)
    quant=sub.add_parser("quantize")
    quant.add_argument("source",type=Path)
    quant.add_argument("dest",type=Path)
    audit=sub.add_parser("verify")
    for name in ("archive","model","output"):audit.add_argument(name,type=Path)
    args=parser.parse_args()
    if args.mode == "quantize":
        quantize(args.source,args.dest)
    else:
        verify(args.archive,args.model,args.output)
