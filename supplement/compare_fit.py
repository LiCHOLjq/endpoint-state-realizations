"""Re-fit the EU Air model, quantize it, and certify all starts in a temporary directory."""
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifact"
END = ART / "endpoint"
AIR = END / "air226"
EXACT = ART / "exact"
ZIP = ART / "data" / "inputs" / "EU-Air-Transportation-Multiplex" / "source.zip"


def run(script, *args):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1",
               PYTHONPATH=os.pathsep.join(map(str, (END, EXACT))))
    subprocess.run([sys.executable, "-B", AIR / script, *args], env=env, check=True,
                   stdout=subprocess.DEVNULL)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled.")
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        fresh = out / "refit.npz"
        report = out / "certificate.json"
        run("probe.py", ZIP, EXACT / "rational.json", END / "zero_gates.json", out / "trial.json")
        run("certify.py", "quantize", out / "trial.npz", fresh)
        run("certify.py", "verify", ZIP, fresh, report)
        with np.load(AIR / "candidate.npz", allow_pickle=False) as old, np.load(fresh, allow_pickle=False) as new:
            assert int(new["denominator"]) == int(old["denominator"]) == 10**7
            assert np.array_equal(new["labels"], old["labels"])
            delta = new["weights"] - old["weights"]
        saved = read(AIR / "certificate.json")
        check = read(report)
        a, b = (r["upper_numerators_by_source"] for r in (saved, check))
        assert a.keys() == b.keys() and len(b) == 184
        assert check["bound_denominator"] == saved["bound_denominator"] == 2 * 10**13
        assert check["hidden_states"] == 226 and all(1000 * v < check["bound_denominator"] for v in b.values())
        diffs = {i: b[i] - a[i] for i in a if a[i] != b[i]}
        # Differences are descriptive. The scientific criterion is the verified bound at every source.
        print(json.dumps(dict(
            rows=len(b), matching_numerators=len(a)-len(diffs),
            changed_weights=int((delta != 0).sum()), changed_rows=int((delta != 0).any(axis=1).sum()),
            largest_weight_change=int(abs(delta).max()), weight_denominator=10**7,
            max_abs_numerator_change=max(map(abs, diffs.values()), default=0),
            bound_denominator=check["bound_denominator"],
            maximum_numerators=[max(d.values()) for d in (a,b)],
            tied_maxima=[sum(x == max(d.values()) for x in d.values()) for d in (a,b)],
            refit_minus_archived_by_source=diffs), indent=2))


if __name__ == "__main__":
    main()
