import "./check-comparison.mjs";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { days, fees, zones, replay, sensitivity } from "./public/battery.js";
import market from "./public/nyiso-data.js";
const root = new URL("../", import.meta.url);
const csv = (p) => {
  let data = readFileSync(new URL(p, root));
  if (p.endsWith(".gz")) data = gunzipSync(data);
  const [head, ...lines] = data.toString().trim().split(/\r?\n/);
  const fields = head.split(",");
  return lines.map((row) => Object.fromEntries(row.split(",").map((v, i) => [fields[i], v])));
};
const near = (n, v, eps = 1e-8) => assert.ok(Math.abs(n - v) < eps, `${n} differs from ${v}`);
const files = [
  "comparisons/amendment-zone-days.csv.gz",
  "comparisons/market-2025q1/trajectories.csv.gz",
];
const policies = { day_ahead: "fixed", feedback: "ordinary", amendment_aware: "aware" };
const full = Array(24).fill("aware");
const agg = new Map(),
  seen = new Set();
const examples = [];
let last,
  key,
  paths = 0,
  hours = 0;
for (const path of files) {
  for (const x of csv(path)) {
    const { panel, date, zone, policy } = x,
      fee = Number(x.fee);
    const id = [date, zone, fee].join("|");
    assert.ok(!seen.has(id + "|" + policy));
    seen.add(id + "|" + policy);
    if (id !== key) {
      key = id;
      last = replay({ date, zone, fee, choices: full });
      assert.deepEqual(last.manual, last.aware);
      if (fee === 1)
        examples.push({
          date,
          zone,
          fixed: last.fixed.net,
          ordinary: last.ordinary.net,
          aware: last.aware.net,
          amendments: last.aware.amendments,
        });
    }
    const r = last[policies[policy]];
    assert.equal(last.panel, panel);
    assert.deepEqual(
      [20, ...r.rows.map((v) => Math.round(v.soc * 40))],
      x.states.split(":").map(Number),
      id + " " + policy,
    );
    for (const v of r.rows) {
      assert.ok(Math.abs(v.flow) <= 0.25 + 1e-12 && v.loss >= -1e-12 && v.soc >= 0 && v.soc <= 1);
      near(v.start - v.flow - v.loss, v.soc, 1e-12);
      near(v.gross, v.rt * v.flow, 1e-12);
      near(v.net, v.gross - v.wearCost - v.feeCost, 1e-12);
      hours++;
    }
    near(r.net, +x.net_usd);
    near(r.gross, +x.gross_usd);
    near(r.throughput, +x.throughput_mwh);
    near(r.imports - r.exports, r.loss);
    near(r.soc, 0.5);
    near(r.amendments, +x.amended_hours);
    near(r.feeCost, r.amendments * fee);
    near(r.wearCost, 5 * r.throughput);
    near(r.net, r.gross - r.wearCost - r.feeCost);
    const name = [panel, fee, policy].join("|"),
      g = agg.get(name) || { net: 0, n: 0, count: 0 };
    g.net += r.net;
    g.n++;
    g.count += r.amendments;
    agg.set(name, g);
    paths++;
  }
}
assert.equal(paths, days.length * zones.length * fees.length * 3);
const summaries = csv("comparisons/amendment-summary.csv");
for (const x of summaries) {
  const g = agg.get([x.panel, +x.fee, x.policy].join("|"));
  near(g.net / g.n, +x.mean_net_usd, 5.1e-7);
  near(g.count / g.n, +x.mean_amended_hours, 5.1e-7);
}
for (const [p, v] of Object.entries({
  feedback: 21.52,
  amendment_aware: 25.68,
  day_ahead: 25.58,
})) {
  const g = agg.get("2025q1|1|" + p);
  near(g.net / g.n, v, 0.005);
}
console.log("Parity:", {
  zoneDays: days.length * zones.length,
  paths,
  hours,
  summaries: summaries.length,
});
let manualChecks = 0;
for (const [i, date] of [
  "2024-01-01",
  "2024-03-11",
  "2024-11-04",
  "2025-01-01",
  "2025-03-10",
  "2025-03-31",
].entries()) {
  const zone = zones[i % 3],
    archive = market.days[date][zones.indexOf(zone) + 1];
  const choices = [],
    opts = { date, zone, wear: [0, 5, 15, 30][i % 4], fee: 0.77, choices };
  for (let h = 0; h < 24; ++h) {
    const r = replay(opts),
      m = r.current;
    assert.equal(r.rt.filter((x) => x !== null).length, Math.max(0, h - 1));
    assert.equal(r.manual.settled, Math.max(0, h - 1));
    assert.equal(m.hour, h);
    for (const k of ["manual", "fixed", "ordinary", "aware"]) {
      assert.equal(r[k].rows.length, h);
      if (h)
        for (const p of ["rt", "gross", "net", "cumulative"])
          assert.equal(r[k].rows[h - 1][p], null);
    }
    if (h < 2 && ["2024-03-11", "2024-11-04", "2025-03-10"].includes(date))
      assert.equal(m.residual, null);
    const orig = archive.slice();
    for (let t = Math.max(0, h - 1); t < 24; t++) archive[24 + t] += 123456;
    assert.deepEqual(
      replay(opts),
      r,
      "Unpublished RT prices leaked into replay at " + date + " / " + h,
    );
    for (let j = 0; j < orig.length; j++) archive[j] = orig[j];
    for (const a of m.actions) {
      assert.ok(a.soc >= 0 && a.soc <= 1 && Math.abs(a.flow) <= 0.25 + 1e-12);
      near(a.start - a.flow - a.loss, a.soc, 1e-12);
    }
    if (m.keep === null)
      assert.throws(() => replay({ ...opts, choices: [...choices, "keep"] }), RangeError);
    choices.push(m.options[(h * 13 + 7 * i) % m.options.length]);
    manualChecks++;
  }
  const r = replay(opts);
  assert.equal(r.current, null);
  near(r.manual.soc, 0.5);
  near(r.manual.imports - r.manual.exports, r.manual.loss);
  near(r.manual.gross - r.manual.wearCost - r.manual.feeCost, r.manual.net);
  assert.equal(sensitivity(opts).length, 4);
}
for (const bad of [
  { fee: -1 },
  { fee: Infinity },
  { wear: "5" },
  { date: "2024-03-10" },
  { zone: "NYC" },
  { choices: [10] },
  { choices: [-11] },
  { choices: [0.5] },
  { choices: ["none"] },
  { choices: Array(25).fill("aware") },
]) {
  assert.throws(() => replay(bad), RangeError);
}
console.log("Manual dispatch and future-price perturbation checks:", manualChecks);
for (const metric of [
  (x) => x.aware - x.fixed,
  (x) => x.fixed - x.aware,
  (x) => x.aware - x.ordinary,
  (x) => x.amendments,
]) {
  const sorted = [...examples].sort((a, b) => metric(b) - metric(a));
  console.log("Example", sorted[0]);
}
