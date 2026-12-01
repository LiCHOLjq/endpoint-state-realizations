"""Replay the stopped-walk and exact state-count studies in a fresh directory."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parent
HERE = ROOT / "endpoint"
DATA = ROOT / "data"
EXACT = ROOT / "exact"
AIR = "EU-Air-Transportation-Multiplex"
AIR_DIR = HERE / "air226"
INPUT_HASHES = {
    "inputs.json": "87bc69a6f48b9fa6372b65911bb81726d158523317bf08300a792104bafe1511",
    "instances.jsonl": "605c668416eed118a1473badc98400ed10eae8442775ab1988ae95ab1263140c",
}
FROZEN_MAIN = {
    "results_extended.json": "3c52054ac1cce8eabd289765415234652c6a77fa37bdd942626887ca1b25209c",
    "zero_gates.json": "5fc7fa8232c74377beb3044ff238927672109fd2ed84f4ea5b2d25b8281b0aa9",
}
FROZEN_EXACT = {
    "joint.json": "51b488d077fbc14d752d46295420c3f01f6aca7a3bc89ba339e2bcadb15ae9c7",
    "rational.json": "519f6442d1d6b4e971456555405bddadb245d5e289baeecad0948b48a31e7c11",
    "local.json": "c0868bcbd399200bb16d6b1bb7e87b71ac6a5fb035a6f5de14cba4d52f2c3ba6",
}
FROZEN_AIR = {
    "candidate.npz": "93b8a1b66c5d46fd7a5a22b00feacfddb89f434b7ea9eb9571259ccee19b510a",
    "certificate.json": "4181e0aa1c8e57dfac54063c1fc501ad8966aee65aa8c7928abe8c042fab0aba",
    "certify.py": "1ae63885a21b6f9598aa79ce29be245a44ebaac6bd564b98e6e655648b993a90",
}
# Threshold successes and scope sizes at alpha=.85, in full/one-pass/core order.
GATES = {
    "CS-Aarhus": [(16, 61), (12, 59), (10, 58)],
    "EU-Air-Transportation-Multiplex": [(42, 184), (26, 43), (4, 31)],
    "Lazega-Law-Firm": [(0, 71)] * 3,
    "Vickers-Chan-7th-Graders": [(0, 29)] * 3,
}
SCOPES = ("full", "common_once", "common_core")
EXACT_MINIMA = {"CS-Aarhus": 120, "EU-Air-Transportation-Multiplex": 227}
PACKED_BOUNDS = {"Lazega-Law-Firm": (74, 95), "Vickers-Chan-7th-Graders": (32, 38)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check_inventory():
    entries = (ROOT / "SHA256SUMS").read_text(encoding="utf8").splitlines()
    seen = set()
    for entry in entries:
        expected, relative = entry.split("  ", 1)
        path = (ROOT / relative).resolve()
        require(path.is_relative_to(ROOT) and path not in seen,
                f"invalid manifest entry: {relative}")
        require(digest(path) == expected, f"artifact checksum differs: {relative}")
        seen.add(path)
    print(f"Verified {len(seen)} artifact files against SHA256SUMS.")


def check_snapshot_edges(raw, entry, row, network):
    layers = {}
    for line in raw.splitlines():
        if line.strip() and not line.startswith(b"#"):
            layer, i, j = map(int, line.split()[:3])
            if i != j:
                layers.setdefault(layer, set()).add((min(i, j), max(i, j)))
    selected = sorted(layers, key=lambda number: (-len(layers[number]), number))[:2]
    labels = sorted({v for layer in selected for edge in layers[layer] for v in edge})
    require(selected == entry["layers"] and labels == entry["original_ids"]
            and len(labels) == row["n"], f"{network}: layer or vertex selection differs")
    for index, field in enumerate(("a", "b")):
        edges = {(min(labels[i], labels[j]), max(labels[i], labels[j])) for i, j in row[field]}
        require(edges == layers[selected[index]] and len(edges) == len(row[field]),
                f"{network}: retained edges differ from the archive in layer {selected[index]}")


def check_data(data):
    for name, expected in INPUT_HASHES.items():
        require(digest(data / name) == expected, f"{name} differs from the frozen input snapshot")
    meta = read(data / "inputs.json")
    require(set(meta) == set(GATES), "unexpected network list")
    rows = {}
    with (data / "instances.jsonl").open(encoding="utf8") as handle:
        for line in handle:
            item = json.loads(line)
            rows.setdefault(item["id"].split("/", 1)[0], item)
    for network, entry in meta.items():
        archive = data / "inputs" / network / "source.zip"
        require(digest(archive) == entry["archive_sha256"], f"ZIP hash differs for {network}")
        with ZipFile(archive) as zipped:
            raw = zipped.read(entry["edge_file"])
            raw_hash = hashlib.sha256(raw).hexdigest()
        require(raw_hash == entry["edge_sha256"], f"raw edge hash differs for {network}")
        check_snapshot_edges(raw, entry, rows[network], network)
    return meta


def check_air(main_dir, archive_meta, lower):
    air_dir = main_dir / "air226"
    for name, expected in FROZEN_AIR.items():
        require(digest(AIR_DIR / name) == expected, f"frozen EU Air artifact differs: {name}")
    cert = read(air_dir / "certificate.json")
    frozen = read(AIR_DIR / "certificate.json")
    require({k: v for k, v in cert.items() if k != "utc"} ==
            {k: v for k, v in frozen.items() if k != "utc"},
            "EU Air per-source certificate differs from the frozen integer result")
    require(cert["model_sha256"] == digest(air_dir / "candidate.npz") == FROZEN_AIR["candidate.npz"]
            and cert["verifier_sha256"] == FROZEN_AIR["certify.py"]
            and cert["archive_sha256"] == archive_meta["archive_sha256"]
            and cert["edge_sha256"] == archive_meta["edge_sha256"], "EU Air certificate hash differs")
    ids = set(archive_meta["original_ids"])
    forced = {item["pivot"] for item in lower["witnesses"]}
    upper = {int(k): v for k, v in cert["upper_numerators_by_source"].items()}
    require(set(upper) == ids and len(upper) == cert["rows"] == 184
            and ids - set(cert["singleton_labels"]) == forced
            and cert["hidden_states"] == len(ids) + len(forced) == 226,
            "EU Air upper and lower state counts or labels differ")
    den = cert["bound_denominator"]
    require(all(isinstance(v, int) and 0 <= 1000*v < den for v in upper.values())
            and max(upper.values()) == cert["max_tv_upper_numerator"] == 16_654_304_234
            and den == 20_000_000_000_000, "EU Air TV bound differs")
    print(f"EU Air at TV tolerance 0.001: optimum {cert['hidden_states']}; "
          f"all {len(upper)} sources certified, maximum upper bound {max(upper.values())}/{den}.")


def check_results(main_dir, exact_dir, scripts, meta, frozen):
    if frozen:
        for folder, hashes in ((main_dir, FROZEN_MAIN), (exact_dir, FROZEN_EXACT)):
            for name, expected in hashes.items():
                require(digest(folder / name) == expected, f"frozen output differs: {name}")
    main_file = main_dir / "results_extended.json"
    main = read(main_file)
    independent = read(main_dir / "zero_gates.json")
    joint = read(exact_dir / "joint.json")
    rational = read(exact_dir / "rational.json")
    local = read(exact_dir / "local.json")
    for field, value in (("inputs_sha256", INPUT_HASHES["inputs.json"]),
                         ("instances_sha256", INPUT_HASHES["instances.jsonl"]),
                         ("source_sha256", digest(HERE / "science.py"))):
        require(main[field] == value, f"main result's {field} differs")
    require(joint["input_hash"] == main["instances_sha256"]
            and joint["source_hash"] == digest(scripts / "joint.py"), "joint provenance differs")
    require(independent["results_sha256"] == digest(main_file)
            and independent["verifier_sha256"] == digest(HERE / "external_verify.py"),
            "independent verifier provenance differs")
    rows = {(r["network"], r["scope"], r["alpha"]): r for r in main["rows"]}
    grid = {(k, s, a) for k in GATES for s in SCOPES for a in (.5, .85, .95)}
    require(len(main["rows"]) == len(grid) and set(rows) == grid, "main parameter grid differs")
    scopes = {(r["network"], r["scope"]): r for r in independent["scopes"]}
    require(len(scopes) == len(independent["scopes"]) == 12, "independent scope grid differs")
    require(len(rational["synthetic"]) == 12 and set(rational["graphs"]) == set(meta),
            "exact control or network coverage differs")
    for k, gate in GATES.items():
        provenance = independent["sources"][k]
        require(provenance["archive_sha256"] == meta[k]["archive_sha256"]
                and provenance["raw_sha256"] == meta[k]["edge_sha256"], f"{k}: raw source differs")
        for scope, (count, n) in zip(SCOPES, gate):
            row = rows[k, scope, .85]
            ext = scopes[k, scope]
            require((row["selected"], row["n"]) == (count, n)
                    and row["states_lower"] == n + count, f"{k}/{scope}: primary counts differ")
            require((ext["exact_threshold_certified"], ext["vertices"]) == (count, n)
                    and ext["threshold_rejected"] == n-count, f"{k}/{scope}: integer counts differ")
            primary = {v["pivot"] for v in row["certificates"] if v["bound"] > .001}
            witnesses = {v["pivot"] for v in ext["witnesses"] if v["replayed_bound_lower"] > .001}
            require(primary == witnesses and len(primary) == count, f"{k}/{scope}: witnesses differ")
        n = gate[0][1]
        rec = rational["graphs"][k]
        require(set(rec["exact_singletons"]) == set(joint["rows"][k]["individually_feasible"])
                and len(rec["small_exact"]) == 2, f"{k}: exact checks differ")
        if k in EXACT_MINIMA:
            minimum = EXACT_MINIMA[k]
            require(rec["exact_if_all_feasible_joint"] and rec["states_constructible"] == minimum
                    and minimum == 2*n-len(rec["exact_singletons"]), f"{k}: exact minimum differs")
            state_range = f"{minimum} (exact)"
        else:
            cert = local[k]
            lo, hi = cert["state_lower"], cert["states_upper"]
            packed = [v for obs in cert["packing"] for v in obs]
            require(len(set(packed)) == len(packed) and lo == n+len(cert["packing"])
                    and hi == 2*n-len(set(cert["allowed"])) and lo <= hi
                    and cert["numeric_replay"]["states"] == hi, f"{k}: inconsistent state bounds")
            if frozen:
                require((lo, hi) == PACKED_BOUNDS[k], f"{k}: stored state bounds differ")
            state_range = f"[{lo}, {hi}] (certificate bounds; frozen {PACKED_BOUNDS[k]})"
        print(f"{k}: {gate[0][0]}/{n} full-scope splits; zero-error states {state_range}")
    check_air(main_dir, meta[AIR], scopes[AIR, "full"])
    toy = independent["minimal_lift"]
    require(toy["target"] == toy["five_state_observed"]
            and toy["four_state_tv_lower_bound"] == "867/20440"
            and toy["model_state_minimum_at_epsilon_001"] == 5, "four-label control differs")
    print("Verified snapshot/runtime provenance, 36 configurations, 110/736 independent threshold "
          "witnesses, 12 constructed models and 8 small exact instances.")


def replay(output, data, scripts):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(HERE), env.get("PYTHONPATH"))))
    paths = (HERE / "science.py", HERE / "external_verify.py", scripts / "joint.py",
             scripts / "rational.py", scripts / "local.py", AIR_DIR / "certify.py")
    for path in paths:
        require(path.is_file(), f"missing script: {path}")
    subprocess.run([sys.executable, "-B", "-c", "import numpy, scipy, flint"], check=True, env=env)
    if output is None:
        out = Path(tempfile.mkdtemp(prefix="stopped-walk-replay-"))
    else:
        out = output.resolve()
        out.mkdir(parents=True, exist_ok=False)
    print(f"Writing new replay to {out}", flush=True)
    for name in INPUT_HASHES:
        shutil.copyfile(data / name, out / name)
    air_dir = out / "air226"
    air_dir.mkdir()
    shutil.copyfile(AIR_DIR / "candidate.npz", air_dir / "candidate.npz")
    args = [
        ("inputs.json", "instances.jsonl", "results_extended.json"),
        (data / "inputs", "results_extended.json", "zero_gates.json"),
        ("inputs.json", "instances.jsonl", "joint.json"),
        (), (),
        ("verify", data / "inputs" / AIR / "source.zip", air_dir / "candidate.npz",
         air_dir / "certificate.json"),
    ]
    for path, arguments in zip(paths, args):
        print(f"Running {path.name}", flush=True)
        subprocess.run([sys.executable, "-B", path, *arguments], check=True, cwd=out, env=env)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "A full run requires NumPy, SciPy and python-flint (original exact run: 0.9.0). "
        "It recomputes all EU Air row bounds for the frozen 226-state candidate. "
        "Use --check alone to inspect the published records without third-party packages."))
    parser.add_argument("--data", type=Path, default=DATA, help="input snapshot directory")
    parser.add_argument("--exact-scripts", type=Path, default=EXACT,
                        help="directory with joint.py, rational.py and local.py")
    parser.add_argument("--output", type=Path, help="new results directory (default: unique temp "
                        "directory); with --check, read an existing replay directory")
    parser.add_argument("--check", action="store_true", help="verify existing records, read-only")
    args = parser.parse_args()
    data, scripts = args.data.resolve(), args.exact_scripts.resolve()
    if not args.check and args.output is not None and args.output.exists():
        parser.exit(1, f"Refusing to overwrite an existing output path: {args.output}\n")
    try:
        check_inventory()
        meta = check_data(data)
        if args.check:
            out = args.output.resolve() if args.output is not None else None
        else:
            out = replay(args.output, data, scripts)
        if out is not None:
            for name, expected in INPUT_HASHES.items():
                require(digest(out / name) == expected, f"replay input differs: {name}")
        check_results(out or HERE, out or scripts, scripts, meta, frozen=out is None)
    except (OSError, ValueError, KeyError, BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Verification/replay failed: {error}\n")


if __name__ == "__main__":
    main()
