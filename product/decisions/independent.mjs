// Independent implementation using the original daily vectors, with no cached sums.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { measurements } from "../public/decision-data.js";
const csv = gunzipSync(
  readFileSync(new URL("../../comparisons/zone_selection/profit.csv.gz", import.meta.url)),
)
  .toString("utf8")
  .trim()
  .split(/\r?\n/);
assert.equal(csv.shift(), "day,zone,bid,WEST,N.Y.C.,LONGIL");
const ledger = new Map();
for (const line of csv) {
  const [d, z, ...p] = line.split(",");
  if (!ledger.has(d)) ledger.set(d, new Map());
  const zones = ledger.get(d);
  assert(!zones.has(z));
  const profit = p.map((x) => Math.round(Number(x) * 1e7));
  assert.equal(profit.length, 4);
  assert(profit.every(Number.isSafeInteger));
  zones.set(z, profit);
}
const zones = [...ledger.values().next().value.keys()].sort();
assert.equal(zones.length, 8);
let tested = 0;
for (const [key, panel] of Object.entries(measurements)) {
  const [year, level] = key.split("-");
  const dates = [...ledger.keys()].filter((d) => d.startsWith(year)).sort();
  const profits = dates.map((d) => zones.map((z) => ledger.get(d).get(z)));
  assert.equal(dates.length, 91);
  const pooled = level === "pooled";
  function pick(i, exclude) {
    const table = Array.from({ length: pooled ? 1 : 8 }, () => [0, 0, 0, 0]);
    for (let lag = 2; lag <= 29; lag++) {
      const t = i - lag;
      if (exclude.has(t)) continue;
      for (let z = 0; z < 8; z++)
        for (let p = 0; p < 4; p++) table[pooled ? 0 : z][p] += profits[t][z][p];
    }
    return zones.map((_, z) => {
      const sums = table[pooled ? 0 : z];
      let best = 0;
      for (let k = 1; k < 4; k++) if (sums[k] > sums[best]) best = k;
      return best;
    });
  }
  function gain(i, picks) {
    return picks.reduce((s, k, z) => s + profits[i][z][k] - profits[i][z][0], 0);
  }
  const days = dates.map((_, i) => i).slice(30);
  const daily = new Map(days.map((i) => [i, pick(i, new Set())]));
  const total = days.reduce((s, i) => s + gain(i, daily.get(i)), 0);
  function check(x, total, n) {
    assert(Number.isSafeInteger(total));
    assert(Math.abs(x - total / (8 * n * 1e7)) < 0.000000501);
  }
  check(panel.mean, total, 61);
  const seen = new Set();
  for (const [first, last, omitted, kept, revised, changes] of panel.cases) {
    const missing = new Set(days.filter((i) => dates[i] >= first && dates[i] <= last));
    assert([1, 7].includes(missing.size));
    assert(!seen.has(first + last));
    seen.add(first + last);
    let loss = 0,
      after = 0,
      count = 0;
    for (const i of days) {
      const fixed = daily.get(i);
      if (missing.has(i)) {
        loss += gain(i, fixed);
        continue;
      }
      const next = pick(i, missing);
      after += gain(i, next);
      count += next.filter((j, z) => fixed[z] !== j).length;
    }
    check(omitted, loss, missing.size);
    check(kept, total - loss, 61 - missing.size);
    check(revised, after, 61 - missing.size);
    assert.equal(count, changes);
    tested++;
  }
  assert.equal(seen.size, 116);
}
assert.equal(tested, 696);
console.log(tested, "calendar gaps independently replayed from integer profits");
