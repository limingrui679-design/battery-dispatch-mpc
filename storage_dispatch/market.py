"""Market chronology, held-out operating dates and training-only residual calibration."""

import csv
import gzip
import hashlib
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ZONES = ("WEST", "N.Y.C.", "LONGIL")


@dataclass(frozen=True)
class Calibration:
    rho: float
    clip_low: float
    clip_high: float
    low_price: float
    high_price: float
    rmse_low: float
    rmse_high: float


def prices(path=ROOT / "data/hours.csv.gz"):
    records = defaultdict(dict)
    with gzip.open(path, "rt") as f:
        for r in csv.DictReader(f):
            ordinal = date.fromisoformat(r["day"]).toordinal()
            zone = r["zone"]
            if ordinal not in records[zone]:
                records[zone][ordinal] = np.full((24, 2), np.nan)
            records[zone][ordinal][int(r["hour"])] = (
                int(r["day_ahead_cents_per_mwh"]) / 100,
                int(r["real_time_cents_per_mwh"]) / 100,
            )
    for by_day in records.values():
        if any(not np.isfinite(v).all() for v in by_day.values()):
            raise ValueError("incomplete full day")
    return records


def select_days(records):
    common = set.intersection(*(set(v) for v in records.values()))
    months = defaultdict(list)
    for ordinal in common:
        day = date.fromordinal(ordinal)
        if day.year == 2024:
            months[day.month].append(ordinal)
    selected = []
    for month in range(1, 13):
        if len(months[month]) < 8:
            raise ValueError("insufficient dates in a month")

        def rank(ordinal):
            return hashlib.sha256(
                f"battery-731|{date.fromordinal(ordinal).isoformat()}".encode()
            ).digest()

        selected.extend(sorted(months[month], key=rank)[:8])
    return sorted(selected)


def calibrate(records):
    result = {}
    for zone, by_day in records.items():
        train = sorted(k for k in by_day if date.fromordinal(k).year == 2023)
        xs = np.concatenate([by_day[k] for k in train], axis=0)
        offsets = np.concatenate([np.arange(24) + k * 24 for k in train])
        delta = xs[:, 1] - xs[:, 0]
        lo, hi = np.quantile(delta, [0.01, 0.99])
        clipped = np.clip(delta, lo, hi)
        ok = np.diff(offsets) == 1
        previous = clipped[:-1][ok]
        target = clipped[1:][ok]
        denom = np.sum(previous * previous)
        rho = float(np.clip(np.sum(previous * target) / denom, -0.95, 0.95)) if denom else 0.0
        low, high = np.quantile(xs[:, 1], [0.25, 0.75])
        rms = [
            float(np.sqrt(np.mean((by_day[k][:, 1] - by_day[k][:, 0]) ** 2)))
            for k in train
        ]
        bottom, top = np.quantile(rms, [1 / 3, 2 / 3])
        result[zone] = Calibration(
            rho,
            float(lo),
            float(hi),
            float(low),
            float(high),
            float(bottom),
            float(top),
        )
    return result


def history(by_day, ordinal, lag=2):
    """Residual published at hour t is from t-lag; missing preceding dates stay unknown."""
    if type(lag) is not int or not 1 <= lag <= 24:
        raise ValueError("publication lag must be 1 to 24 hours")
    today = by_day[ordinal]
    previous = by_day.get(ordinal - 1)
    prefix = (np.full(lag, np.nan) if previous is None
              else previous[-lag:, 1] - previous[-lag:, 0])
    return np.concatenate((prefix, today[:-lag, 1] - today[:-lag, 0]))
