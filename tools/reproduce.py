"""Regenerate every operating schedule and compare independent serializations."""

import csv
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from storage_dispatch.market import ROOT
from tools.report import report


def near(left, right, path=""):
    if isinstance(left, dict):
        assert set(left) == set(right), path
        for k in left:
            near(left[k], right[k], path + "/" + k)
    elif isinstance(left, list):
        assert len(left) == len(right), path
        for a, b in zip(left, right, strict=True):
            near(a, b, path)
    elif isinstance(left, (int, float)):
        assert np.isclose(left, right, rtol=0, atol=1e-7), (path, left, right)
    else:
        assert left == right, (path, left, right)


def main():
    ref = ROOT / "results"
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)
        subprocess.run(
            [sys.executable, "-m", "tools.experiment", "--out", str(out)],
            check=True,
            cwd=ROOT,
        )
        report(out)
        for filename in ("design.json", "summary.json"):
            near(
                json.loads((ref / filename).read_text()),
                json.loads((out / filename).read_text()),
                filename,
            )
        with (
            gzip.open(ref / "actions.jsonl.gz", "rt") as f,
            gzip.open(out / "actions.jsonl.gz", "rt") as g,
        ):
            for x, y in zip(f, g, strict=True):
                a, b = json.loads(x), json.loads(y)
                assert a.pop("state_ticks") == b.pop("state_ticks")
                assert (
                    np.allclose(a.pop("forecast"), b.pop("forecast"), rtol=0, atol=1e-7)
                    and a == b
                )
        with (ref / "daily.csv").open() as f, (out / "daily.csv").open() as g:
            for x, y in zip(csv.DictReader(f), csv.DictReader(g), strict=True):
                for k in x:
                    if k in ("date", "zone", "policy", "error_band"):
                        assert x[k] == y[k]
                    else:
                        near(float(x[k]), float(y[k]), k)
        subprocess.run(
            [sys.executable, "-m", "tools.audit", "--out", str(out)],
            check=True,
            cwd=ROOT,
        )
    print(
        "All archived hourly actions, settlements, calibration and paired comparisons reproduced."
    )


if __name__ == "__main__":
    main()
