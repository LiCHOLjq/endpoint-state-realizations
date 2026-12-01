"""Recompute the additional state-count certificates from the accompanying artifact."""

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path
from random import Random

import numpy as np


HERE = Path(__file__).resolve().parent
AIR = "EU-Air-Transportation-Multiplex"
AARHUS = "CS-Aarhus"
NETWORKS = [AARHUS, AIR, "Lazega-Law-Firm", "Vickers-Chan-7th-Graders"]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def number(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def integer_table(graphs):
    from external_verify import DEN, walk_floor

    rows = (walk_floor(graphs[0]) + walk_floor(graphs[1])).tolist()
    return rows, [DEN - sum(row) for row in rows]


def check_payoff(ids, rows, slack, witness, scale):
    from external_verify import DEN

    values = {int(k): v for k, v in witness["weights_by_original_id"].items()}
    if not (values.keys() <= set(ids) and all(0 <= q <= scale for q in values.values())):
        raise ValueError("Invalid payoff vector")
    i = ids.index(witness["source"])
    weights = [values.get(label, 0) for label in ids]
    lower = [sum(a * q for a, q in zip(row, weights)) for row in rows]
    upper = max(lo + scale * s for lo, s in zip(lower, slack))
    bound = Fraction(20 * lower[i] - 3 * DEN * weights[i] - 17 * upper, 37 * DEN * scale)
    assert bound > Fraction(1, 1000)
    return {"source": ids[i], "scaled_lower_expectation": lower[i],
            "scaled_max_upper_expectation": upper, "error_lower_bound": number(bound),
            "states_lower_at_0.001": len(ids) + 1}


def tolerance_plateaux(root, ids, rows, slack):
    from external_verify import DEN

    scans = read_json(root / "endpoint/results_extended.json")["rows"]
    scan, = [r for r in scans if r["network"] == AIR and r["scope"] == "full" and r["alpha"] == 0.85]
    pos = {label: i for i, label in enumerate(ids)}
    records = []
    for item in scan["certificates"]:
        witness = item["witness"]
        if witness is None:
            continue
        i, v = pos[witness["source"]], pos[item["pivot"]]
        dest = [pos[k] for k in witness["target_ids"]]
        assert i != v and v not in dest and len(set(dest)) == len(dest)
        a, b = rows[i][v], sum(rows[v][k] for k in dest)
        c, d = rows[v][v], sum(rows[i][k] for k in dest)
        lower = a*b - (c + slack[v]) * (d + slack[i])
        mass_upper = a + b + c + d + 2 * (slack[v] + slack[i])
        if lower > 0:
            bound = Fraction(lower, DEN * mass_upper)
            records.append({**number(bound), "pivot": ids[v], "source": ids[i],
                            "targets": witness["target_ids"]})
    records.sort(key=lambda r: Fraction(r["numerator"], r["denominator"]), reverse=True)
    assert len(records) == len({r["pivot"] for r in records}) == 43
    chain = read_json(root / "endpoint/air226/certificate.json")
    bound = Fraction(chain["max_tv_upper_numerator"], chain["bound_denominator"])
    rank_42, rank_43 = (Fraction(r["numerator"], r["denominator"]) for r in records[-2:])
    assert rank_43 < bound <= Fraction(1, 1000) < rank_42
    return {"ordered_witnesses": records, "chain_upper_bound": number(bound)}


def coverage(ids, graphs, good):
    activity = np.count_nonzero(np.stack([g.sum(axis=1) for g in graphs]), axis=0)
    good = set(good)
    assert set(np.unique(activity)) <= {1, 2}
    out = {}
    for count, label in [(1, "one_layer"), (2, "both_layers")]:
        group = {ids[i] for i in np.flatnonzero(activity == count)}
        out[label] = {"total": len(group), "feasible": len(group & good),
                      "infeasible": len(group - good)}
    return out


def discover_sets(h_float, good):
    """Find feasible candidates and disjoint forbidden sets; all are checked exactly below."""
    from joint import feasible

    rng = Random(14731)
    if feasible(h_float, good):
        return good, []
    largest, packing = [], []
    for _ in range(18):
        order = good.copy()
        rng.shuffle(order)
        selected = []
        for i in order:
            if feasible(h_float, selected + [i]):
                selected.append(i)
        if len(selected) > len(largest):
            largest = selected
        left, groups = order, []
        while left and not feasible(h_float, left):
            current = left.copy()
            for i in left:
                trial = [j for j in current if j != i]
                if not feasible(h_float, trial):
                    current = trial
            groups.append(current)
            taken = set(current)
            left = [j for j in left if j not in taken]
        if len(groups) > len(packing):
            packing = groups
    return largest, packing


def reduced_graph(ids, graphs, saved):
    from joint import target
    from rational import diffusion, passes

    h = (diffusion(graphs[0]) + diffusion(graphs[1])) / 2
    n = len(ids)
    good = [i for i in range(n) if passes(h, [i])]
    if saved is None:
        joint, packing = discover_sets(target(*graphs), good)
    else:
        joint = [ids.index(k) for k in saved["joint_feasible_ids"]]
        packing = [[ids.index(k) for k in row] for row in saved["disjoint_forbidden_ids"]]
    assert set(joint) <= set(good) and len(set(joint)) == len(joint) and passes(h, joint)
    used = set()
    for group in packing:
        assert group and len(set(group)) == len(group) and used.isdisjoint(group)
        assert set(group) <= set(good) and not passes(h, group)
        used.update(group)
    lower = n + (n - len(good)) + len(packing)
    upper = 2*n - len(joint)
    assert lower <= upper
    return {"vertices": n, "individually_feasible_ids": [ids[i] for i in good],
            "layer_activity": coverage(ids, graphs, [ids[i] for i in good]),
            "joint_feasible_ids": sorted(ids[i] for i in joint),
            "disjoint_forbidden_ids": sorted(sorted(ids[i] for i in group) for group in packing),
            "state_lower": lower, "state_upper": upper}


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization so all certificate assertions are active.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, default=HERE.parent / "artifact")
    parser.add_argument("--output", type=Path, help="write the recomputed JSON to a separate file")
    parser.add_argument("--discover", action="store_true", help="repeat reduced-graph witness discovery")
    args = parser.parse_args()
    root = args.artifact.resolve()
    sys.path[:0] = [str(root / "endpoint"), str(root / "exact")]
    from external_verify import graph_rows, read_raw

    expected = None if args.discover else read_json(HERE / "results.json")
    frozen = read_json(root / "exact/rational.json")["graphs"]
    inputs = read_json(root / "data/inputs.json")
    payoffs = read_json(HERE / "payoffs.json")
    results = {"continuation": number(Fraction(17, 20)), "archive_sha256": {},
               "full_layer_activity": {}, "common_graphs": {}, "global_bellman": {}}
    for name in NETWORKS:
        archive = root / "data/inputs" / name / "source.zip"
        results["archive_sha256"][name] = hashlib.sha256(archive.read_bytes()).hexdigest()
        layers, edges, _ = read_raw(archive)
        ids, graphs = graph_rows(edges, "full")
        original = inputs[name]["original_ids"]
        assert set(original) == set(ids)
        good = [original[i] for i in frozen[name]["exact_singletons"]]
        results["full_layer_activity"][name] = coverage(ids, graphs, good)
        if name in payoffs["networks"] or name == AIR:
            rows, slack = integer_table(graphs)
            if name == AIR:
                results["tolerance_plateaux"] = tolerance_plateaux(root, ids, rows, slack)
            else:
                results["global_bellman"][name] = check_payoff(
                    ids, rows, slack, payoffs["networks"][name], payoffs["denominator"])
        if name in (AARHUS, AIR):
            results["common_graphs"][name] = {}
            for scope in ("common_once", "common_core"):
                sub_ids, sub_graphs = graph_rows(edges, scope)
                saved = None if expected is None else expected["common_graphs"][name][scope]
                record = reduced_graph(sub_ids, sub_graphs, saved)
                results["common_graphs"][name][scope] = record
                print(name, scope, record["state_lower"], record["state_upper"], flush=True)
    if expected is not None and expected != results:
        raise ValueError("The recomputed results differ from results.json.")
    if args.output:
        args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print("All supplemental witnesses verified.")


if __name__ == "__main__":
    main()
