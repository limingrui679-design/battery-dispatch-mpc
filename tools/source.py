"""Retrieve NYISO's zonal day-ahead and time-weighted hourly real-time market files."""

import argparse
import concurrent.futures
import csv
import gzip
import hashlib
import http.client
import io
import json
import re
import time
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZONES = ("WEST", "N.Y.C.", "LONGIL")
MARKETS = {"da": "damlbmp", "rt": "rtlbmp"}


def read_archive(url, attempt):
    """Resume interrupted HTTP bodies and validate byte offsets before concatenating."""
    pieces = bytearray()
    size = None
    for part in range(36):
        headers = {
            "Accept-Encoding": "identity",
            "User-Agent": "BatteryDispatchMPC/1.0 (research data replay)",
        }
        if pieces:
            headers["Range"] = f"bytes={len(pieces)}-"
        address = (
            url
            if attempt == 0 and part == 0
            else url + f"?market_archive={attempt}-{part}"
        )
        request = urllib.request.Request(address, headers=headers)
        with urllib.request.urlopen(request, timeout=45) as response:
            if response.status == 206:
                span = re.fullmatch(
                    r"bytes (\d+)-(\d+)/(\d+)",
                    response.headers.get("Content-Range", ""),
                )
                if span is None or int(span[1]) != len(pieces):
                    raise OSError("unexpected partial market archive")
                expected = int(span[3])
                if size is not None and size != expected:
                    raise OSError("archive changed mid-download")
                size = expected
            elif response.status == 200:
                pieces.clear()
                size = int(response.headers.get("Content-Length", 0)) or None
            else:
                raise OSError(f"unexpected archive response {response.status}")
            try:
                body = response.read()
                complete = True
            except http.client.IncompleteRead as exc:
                body = exc.partial
                complete = False
            pieces.extend(body)
        if (size is not None and len(pieces) == size) or (size is None and complete):
            return bytes(pieces)
    raise OSError("market archive remained incomplete after range retries")


def fetch(item, cache, pins):
    month, key = item
    stem = MARKETS[key]
    name = f"{month}01{stem}_zone_csv.zip"
    url = f"https://mis.nyiso.com/public/csv/{stem}/{name}"
    path = cache / name
    desired = pins.get(name, {}).get("sha256")
    for i in range(8):
        if path.is_file():
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if zipfile.is_zipfile(io.BytesIO(data)) and (
                desired is None or digest == desired
            ):
                with zipfile.ZipFile(io.BytesIO(data)) as verify:
                    if verify.testzip() is None:
                        return name, {
                            "url": url,
                            "sha256": digest,
                            "bytes": len(data),
                            "monthly_files": len(verify.namelist()),
                        }
        try:
            body = read_archive(url, i)
            if desired is not None and hashlib.sha256(body).hexdigest() != desired:
                raise ValueError(f"publisher revision differs for {name}: {url}")
            if not zipfile.is_zipfile(io.BytesIO(body)):
                raise OSError("incomplete zip")
            with zipfile.ZipFile(io.BytesIO(body)) as archive:
                if archive.testzip() is not None:
                    raise OSError("archive CRC mismatch")
            tmp = path.with_suffix(".partial")
            tmp.write_bytes(body)
            tmp.replace(path)
            return name, {
                "url": url,
                "sha256": hashlib.sha256(body).hexdigest(),
                "bytes": len(body),
                "monthly_files": len(archive.namelist()),
            }
        except (OSError, http.client.IncompleteRead, zipfile.BadZipFile):
            if i == 7:
                raise
            time.sleep(min(4, 1 + i))
    raise ValueError(f"could not validate {name}")


def extract(cache, pins, out, zones=ZONES):
    market_hours = defaultdict(lambda: defaultdict(list))
    daily_row_counts = defaultdict(int)
    for name in sorted(pins):
        key = "da" if "damlbmp" in name else "rt"
        with zipfile.ZipFile(cache / name) as z:
            for member in z.namelist():
                match = re.match(r"(\d{8})", Path(member).name)
                if not match:
                    raise ValueError(member)
                day = date.fromisoformat(
                    f"{match[1][:4]}-{match[1][4:6]}-{match[1][6:]}"
                ).isoformat()
                with z.open(member) as binary:
                    reader = csv.DictReader(
                        io.TextIOWrapper(binary, encoding="utf-8-sig")
                    )
                    for row in reader:
                        zone = row["Name"].strip()
                        if zone not in zones:
                            continue
                        price = Decimal(row["LBMP ($/MWHr)"])
                        if not price.is_finite() or price * 100 != int(price * 100):
                            raise ValueError("unexpected NYISO price precision")
                        wall = datetime.strptime(  # noqa: DTZ007 — duplicate local market hours are counted before exclusion.
                            row["Time Stamp"].strip(), "%m/%d/%Y %H:%M"
                        )
                        if wall.date().isoformat() != day or wall.minute != 0:
                            raise ValueError((member, wall))
                        market_hours[day, zone][key].append(
                            (wall.hour, int(price * 100))
                        )
                        daily_row_counts[key] += 1
    dates = sorted({day for day, _ in market_hours})
    excluded = []
    written = 0
    buffer = io.StringIO()
    w = csv.writer(buffer, lineterminator="\n")
    w.writerow(
        ["day", "zone", "hour", "day_ahead_cents_per_mwh", "real_time_cents_per_mwh"]
    )
    for day in dates:
        counts = {
            f"{zone}/{key}": len(market_hours[day, zone][key])
            for zone in zones
            for key in MARKETS
        }
        off = any(
            sorted(h for h, _ in market_hours[day, z][k]) != list(range(24))
            for z in zones
            for k in MARKETS
        )
        if off:
            excluded.append({"day": day, "source_row_counts": counts})
            continue
        for zone in zones:
            a = dict(market_hours[day, zone]["da"])
            b = dict(market_hours[day, zone]["rt"])
            for h in range(24):
                w.writerow([day, zone, h, a[h], b[h]])
                written += 1
    raw = buffer.getvalue().encode()
    (out / "hours.csv.gz").write_bytes(gzip.compress(raw, mtime=0))
    (out / "coverage.json").write_text(
        json.dumps(
            {
                "zones": zones,
                "source_dates": len(dates),
                "complete_dates": len(dates) - len(excluded),
                "excluded_days": excluded,
                ("raw_source_rows_for_three_zones" if zones == ZONES else "raw_source_rows"): dict(daily_row_counts),
                "matched_zone_hours": written,
                "uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=ROOT / ".cache/raw")
    p.add_argument("--out", type=Path, default=ROOT / "data")
    p.add_argument(
        "--record-sources",
        action="store_true",
        help="create an initial source manifest",
    )
    a = p.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    source = ROOT / "data/sources.json"
    if a.record_sources and source.exists():
        p.error("source manifest already exists")
    pins = {} if a.record_sources else json.loads(source.read_text())
    work = [
        (f"{year}{m:02}", key)
        for year in (2023, 2024)
        for m in range(1, 13)
        for key in MARKETS
    ]
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        archived = dict(pool.map(lambda x: fetch(x, a.cache, pins), work))
    if len(archived) != 48 or (pins and pins != archived):
        raise ValueError("source manifest mismatch")
    print("Verified 48 original monthly market archives", flush=True)
    (a.out / "sources.json").write_text(
        json.dumps(archived, sort_keys=True, indent=2) + "\n"
    )
    extract(a.cache, archived, a.out)
    print((a.out / "coverage.json").read_text(), flush=True)


if __name__ == "__main__":
    main()
