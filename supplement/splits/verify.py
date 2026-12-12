"""Check the split-label certificates from raw edge archives with Python integers.

From the repository root run: python -B supplement/splits/verify.py
An alternate artifact directory may be passed with --artifact.
In witnesses.json, q follows original_ids, and each source and must_hit uses
original vertex IDs. No fitting, numerical library or saved endpoint table is used.
"""
import argparse
import hashlib
import json
import zipfile
from collections import defaultdict
from fractions import Fraction
from itertools import combinations
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCALE = 10**13
D = 2 * SCALE
Q = 10_000


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def graph_pair(archive, record):
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == record["archive_sha256"]
    layers = defaultdict(set)
    with zipfile.ZipFile(archive) as z:
        path, = [p for p in z.namelist() if p.endswith(".edges") and "/._" not in p]
        for line in z.read(path).splitlines():
            if not line.strip() or line.lstrip().startswith(b"#"):
                continue
            layer, i, j = map(int, line.split()[:3])
            if i != j:
                layers[layer].add((min(i, j), max(i, j)))
    chosen = [layers[k] for k in sorted(layers, key=lambda t: (-len(layers[t]), t))[:2]]
    ids = sorted({x for edges in chosen for edge in edges for x in edge})
    assert ids == record["original_ids"] and len(chosen) == 2
    pos = {x: i for i, x in enumerate(ids)}
    graphs = []
    for edges in chosen:
        neighbors = [[] for _ in ids]
        for a, b in edges:
            neighbors[pos[a]].append(pos[b])
            neighbors[pos[b]].append(pos[a])
        graphs.append([row or [i] for i, row in enumerate(neighbors)])
    return graphs


def floor_table(neighbors):
    """Each downward-rounded iteration preserves a componentwise lower bound."""
    n = len(neighbors)
    table = [[0] * n for _ in neighbors]
    for _ in range(205):
        nxt = []
        for i, js in enumerate(neighbors):
            sums = list(map(sum, zip(*(table[j] for j in js))))
            sums[i] = 17 * sums[i] + 3 * SCALE * len(js)
            nxt.append([(v if k == i else 17 * v) // (20 * len(js))
                        for k, v in enumerate(sums)])
        table = nxt
    return table


def split_count(graphs, record):
    ids = record["original_ids"]
    a, b = map(floor_table, graphs)
    P = [[x + y for x, y in zip(r, s)] for r, s in zip(a, b)]
    slack = [D - sum(row) for row in P]
    assert min(slack) >= 0
    family, scores = [], []
    for w in record["witnesses"]:
        q = w["q"]
        assert len(q) == len(ids) and all(type(x) is int and 0 <= x <= Q for x in q)
        i = ids.index(w["source"])
        v = [sum(x * y for x, y in zip(row, q)) for row in P]
        # p/(20 D Q) <= H_i f - (3/20) f_i, U/(D Q) >= max_j H_j f.
        p = 20 * v[i] - 3 * D * q[i]
        U = max(x + Q * s for x, s in zip(v, slack))
        score = Fraction(p - 17 * U, 37 * D * Q)
        assert score > Fraction(1, 1000)
        scores.append(score)
        # A conservative superset of the labels with alpha f_c >= H_i f - eta f_i - eps.
        group = {c for c, x in zip(ids, q) if 1000 * 17 * D * x >= 1000 * p - 20 * D * Q}
        assert group and sorted(group) == w["must_hit"]
        family.append(group)

    # A set meeting every group bounds the hitting number above. It does not
    # certify that the corresponding split labels give a feasible chain.
    example = set(record["hitting_set"])
    assert family and example <= set(ids) and all(example & g for g in family)
    tau = len(example)
    # Every smaller hitting set could be padded to tau - 1 labels.
    excluded = sum(any(g.isdisjoint(test) for g in family)
                   for test in combinations(ids, tau - 1))
    assert excluded == comb(len(ids), tau - 1)
    print(f"  {len(family)} witnesses, minimum certified score {min(scores)}")
    print(f"  excluded all {excluded} subsets of size {tau - 1}, hitting number {tau}")
    return tau


def solve(rows):
    """Fraction-free elimination on [A | B]. Return d > 0 and d A^(-1) B."""
    size = len(rows)
    t = [r.copy() for r in rows]
    last = 1
    for k in range(size):
        pivot = next((i for i in range(k, size) if t[i][k]), None)
        if pivot is None:
            return None
        t[k], t[pivot] = t[pivot], t[k]
        p, tail = t[k][k], t[k][k + 1:]
        for r in t[k + 1:]:
            a = r[k]
            r[k + 1:] = [(p * x - a * y) // last for x, y in zip(r[k + 1:], tail)]
        last = p
    d = abs(last)
    result = [None] * size
    for i in reversed(range(size)):
        rhs = [d * b for b in t[i][size:]]
        for j in range(i + 1, size):
            a = t[i][j]
            if a:
                rhs = [x - a * y for x, y in zip(rhs, result[j])]
        result[i] = [x // t[i][i] for x in rhs]
    # Check every original equation, independently of elimination rounding.
    for row in rows:
        lhs = [0] * (len(row) - size)
        for a, x in zip(row[:size], result):
            if a:
                lhs = [u + a * v for u, v in zip(lhs, x)]
        assert lhs == [d * y for y in row[size:]]
    return d, result


def feasible(graphs, single):
    """Exact block sign test using one augmented system with integer coefficients.

    Given column inputs (z_S, f_C), solve z = H f for f_S via two layer
    expectations x and y. Then z - eta f in order (S, C) has coefficient
    blocks (X, B) and (Z, J). Nonsingularity is equivalent to invertible H_SS.
    """
    n = len(graphs[0])
    order = list(single) + sorted(set(range(n)) - set(single))
    assert len(order) == n and set(order) == set(range(n))
    pos = {i: j for j, i in enumerate(order)}
    size = 2 * n + len(single)
    rows = [[0] * (size + n) for _ in range(size)]
    # Unknowns (x, y, f_S). Each layer obeys (20 D_g - 17 A_g) x = 3 D_g f.
    for offset, graph in zip((0, n), graphs):
        for i, js in enumerate(graph):
            r = rows[offset + i]
            r[offset + i] = 20 * len(js)
            for j in js:
                r[offset + j] -= 17
            j = pos[i]
            if j < len(single):
                r[2 * n + j] = -3 * len(js)
            else:
                r[size + j] = 3 * len(js)
    for j, i in enumerate(single):
        r = rows[2 * n + j]
        r[i] = r[n + i] = 1
        r[size + j] = 2
    solved = solve(rows)
    if solved is None:
        return False
    d, data = solved
    # Coefficients scaled by 20 d. For i in S the output z_i is specified.
    for j, i in enumerate(order):
        for k in range(n):
            unit = d if j == k else 0
            if j < len(single):
                value = 20 * unit - 3 * data[2 * n + j][k]
            else:
                value = 10 * (data[i][k] + data[n + i][k]) - 3 * unit
            if value < 0:
                return False
    return True


def main():
    if not __debug__:
        raise SystemExit("Run with assertions enabled, without -O or -OO.")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--artifact", type=Path, default=HERE.parents[1] / "artifact")
    root = cli.parse_args().artifact
    data = read(HERE / "witnesses.json")
    assert data["continuation"] == "17/20" and data["tolerance"] == "1/1000"
    assert data["payoff_denominator"] == Q
    inputs = read(root / "data/inputs.json")
    exact = read(root / "exact/local.json")
    assert set(data["networks"]) == {"Lazega-Law-Firm", "Vickers-Chan-7th-Graders"}
    for name, record in data["networks"].items():
        print(name)
        graphs = graph_pair(root / "data/inputs" / name / "source.zip", record)
        n = len(graphs[0])
        tau = split_count(graphs, record)
        # The archived feasible and forbidden sets use indices into original_ids.
        assert inputs[name]["original_ids"] == record["original_ids"]
        allowed, packing = exact[name]["allowed"], exact[name]["packing"]
        assert feasible(graphs, allowed)
        assert all(set(a).isdisjoint(b) for a, b in combinations(packing, 2))
        assert all(group and not feasible(graphs, group) for group in packing)
        upper = 2 * n - len(allowed)
        assert upper == exact[name]["states_upper"]
        zero = n + max(tau, len(packing))
        assert n + tau <= zero <= upper
        print(f"  {len(allowed)} joint singletons, {len(packing)} disjoint forbidden sets")
        print(f"  states at tolerance 0.001: [{n + tau}, {upper}]")
        print(f"  states at zero error: [{zero}, {upper}]")


if __name__ == "__main__":
    main()
