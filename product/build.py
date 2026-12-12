"""Rebuild the browser's NYISO panel from pinned local research inputs."""

import gzip
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
ROOT = BASE / ".inputs" / "battery-dispatch-mpc"
PIN = "8db4534ca0dc1189a2905c216c021bf6fec75366"
sys.path.insert(0, str(ROOT))

from storage_dispatch.market import prices, calibrate, select_days


def build():
    assert (
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() == PIN
    )
    hashes = {}
    for folder in ("data", "comparisons/market-2025q1"):
        src = ROOT / folder
        raw = gzip.decompress((src / "hours.csv.gz").read_bytes())
        sha = hashlib.sha256(raw).hexdigest()
        assert sha == json.loads((src / "coverage.json").read_text())["uncompressed_sha256"]
        hashes[folder] = sha
    records = prices()
    original = set(select_days(records))
    cal = calibrate(records)
    for z, v in prices(ROOT / "comparisons/market-2025q1/hours.csv.gz").items():
        assert not (records[z].keys() & v.keys())
        records[z].update(v)
    zones = ["N.Y.C.", "LONGIL", "WEST"]
    common = sorted(set.intersection(*(set(v) for v in records.values())))
    days = {}
    for d in common:
        day = date.fromordinal(d)
        if day.year < 2024:
            continue
        panel = "2025q1" if day.year == 2025 else "reference96" if d in original else "followup"
        row = [panel]
        for z in zones:
            market = records[z]
            convert = lambda v: (v * 100).round().astype(int).tolist()
            prev = convert(market[d - 1][-2:, :].ravel()) if d - 1 in market else None
            row.append([*convert(market[d].T.ravel()), prev])
        days[str(day)] = row
    assert len(days) == 453
    calibration = {z: [cal[z].rho, cal[z].clip_low, cal[z].clip_high] for z in zones}
    data = dict(pin=PIN, hashes=hashes, zones=zones, calibration=calibration, days=days)
    (BASE / "public" / "nyiso-data.js").write_text(
        "// Frozen NYISO prices in cents per MWh. See build.py.\nexport default "
        + json.dumps(data, separators=(",", ":"), allow_nan=False)
        + ";\n"
    )
    (BASE / "public" / "battery-license.txt").write_bytes((ROOT / "LICENSE").read_bytes())
    print(
        f"{len(days)} operating days, {len(days)*len(zones)*24} zone-hours, plus up to two lagged opening observations per zone-day"
    )


if __name__ == "__main__":
    build()
