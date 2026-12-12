// Simulated one-hour instructions, 1 MWh battery. Ported from storage_dispatch.
// The opening pair lives with the operating date, so a missing prior day stays unknown.
import market from "./nyiso-data.js";

export const days = Object.freeze(Object.keys(market.days));
export const zones = Object.freeze([...market.zones]);
export const fees = Object.freeze([0, 0.25, 1, 2]);
export const wears = Object.freeze([0, 5, 15, 30]);
export const source = Object.freeze({
  commit: market.pin,
  sha256: market.hashes,
  zoneHours: days.length * 24 * zones.length,
  repository: "https://github.com/limingrui679-design/battery-dispatch-mpc/tree/" + market.pin,
  dayAhead: "https://mis.nyiso.com/public/P-2Alist.htm",
  realTime: "https://mis.nyiso.com/public/P-4Alist.htm",
  calibrationYear: 2023,
  lag: 2,
  capacity: 1,
  step: 0.025,
  initial: 0.5,
  terminal: 0.5,
  efficiency: 0.95,
  gridPower: 0.25,
  note: "Historical NYISO prices. Hypothetical hourly amendment fees, wear and single-price real-time settlement. No tariff or trading claim.",
});
const target = 20,
  size = 41,
  tie = 1e-10;
const strip = Array.from({ length: size }, (_, s) => {
  // 9 charging and 10 discharging steps are the largest moves within 0.25 MW.
  const lo = Math.max(0, s - 10),
    hi = Math.min(40, s + 9),
    flow = new Float64Array(size),
    volume = new Float64Array(size);
  for (let j = lo; j <= hi; j++) {
    const delta = j / 40 - s / 40;
    flow[j] = delta > 0 ? -delta / 0.95 : -delta * 0.95;
    volume[j] = Math.abs(delta);
  }
  return { lo, hi, flow, volume };
});
const vector = () => new Float64Array(size).fill(-Infinity);
function solve(prices, start, wear, plan = null, fee = 0) {
  // Value at hour 24 is defined only at the target. Every other path is infeasible.
  let after = vector(),
    now = vector(),
    atStart;
  after[target] = 0;
  const policy = new Array(24),
    values = new Float64Array(size);
  for (let h = 23; h >= start; --h) {
    const p = prices[h],
      rule = new Int8Array(size).fill(-1);
    if (h === start) atStart = after;
    policy[h] = rule;
    for (let s = 0; s < size; ++s) {
      const { lo, hi, flow, volume } = strip[s];
      const expected = fee ? s + plan[h] : -1;
      let best = -Infinity;
      for (let j = lo; j <= hi; ++j) {
        const v = p * flow[j] - wear * volume[j] + after[j] - (j === expected ? 0 : fee);
        values[j] = v;
        if (v > best) best = v;
      }
      now[s] = best;
      if (best === -Infinity) continue;
      for (let j = lo; j <= hi; ++j) {
        if (values[j] >= best - tie) {
          rule[s] = j;
          break;
        }
      }
    }
    [after, now] = [now, after];
  }
  return { policy, continuation: atStart };
}

function openingResidual(archive, hour) {
  if (hour >= 2) return archive[24 + hour - 2] / 100 - archive[hour - 2] / 100;
  const prior = archive[48];
  return prior ? prior[2 * hour + 1] / 100 - prior[2 * hour] / 100 : null;
}
function signal(da, h, residual, [rho, low, high]) {
  const f = da.slice();
  if (residual !== null) {
    const clipped = Math.max(low, Math.min(high, residual));
    for (let k = h; k < 24; ++k) f[k] += clipped * rho ** (k - h + 2);
  }
  return f;
}
function number(v, label) {
  if (!Number.isFinite(v) || v < 0 || v > 10000)
    throw new RangeError(label + " must be between 0 and 10000.");
}
const newRun = () => ({
  rows: [],
  net: 0,
  gross: 0,
  wearCost: 0,
  feeCost: 0,
  amendments: 0,
  throughput: 0,
  loss: 0,
  imports: 0,
  exports: 0,
  soc: 0.5,
  settled: 0,
  pending: 0,
  settledCosts: 0,
  runningCosts: 0,
});
function values(s, j, plan, wear, fee) {
  const flow = strip[s].flow[j],
    throughput = strip[s].volume[j];
  const amended = j - s !== plan,
    wearCost = wear * throughput,
    feeCost = amended ? fee : 0;
  return {
    start: s / 40,
    soc: j / 40,
    move: j - s,
    flow,
    loss: Math.abs(flow + (j - s) / 40) < 1e-14 ? 0 : -flow - (j - s) / 40,
    throughput,
    wearCost,
    feeCost,
    amended,
  };
}
function add(run, h, da, rt, forecast, move, plan, wear, fee) {
  const s = Math.round(run.soc * 40);
  const v = values(s, s + move, plan, wear, fee);
  const gross = rt === null ? null : v.flow * rt;
  const net = rt === null ? null : gross - v.wearCost - v.feeCost;
  if (rt !== null) {
    run.gross += gross;
    run.net += net;
    run.settled++;
    run.settledCosts += v.wearCost + v.feeCost;
  } else run.pending++;
  run.wearCost += v.wearCost;
  run.feeCost += v.feeCost;
  run.amendments += Number(v.amended);
  run.runningCosts += v.wearCost + v.feeCost;
  run.throughput += v.throughput;
  run.loss += v.loss;
  run.imports += Math.max(0, -v.flow);
  run.exports += Math.max(0, v.flow);
  run.soc = v.soc;
  run.rows.push({
    hour: h,
    da,
    rt,
    forecast,
    planned: plan,
    ...v,
    gross,
    net,
    cumulative: rt === null ? null : run.net,
  });
}
function menu(s, h, da, forecast, residual, ordinary, aware, plan, wear, fee) {
  const actions = [],
    options = [];
  const { lo, hi } = strip[s];
  for (let j = lo; j <= hi; ++j) {
    if (!Number.isFinite(aware.continuation[j])) continue;
    const v = values(s, j, plan[h], wear, fee);
    const estimate = forecast[h] * v.flow - v.wearCost - v.feeCost;
    options.push(j - s);
    actions.push({ ...v, estimate, remaining: estimate + aware.continuation[j] });
  }
  const keep = options.includes(plan[h]) ? plan[h] : null;
  const revise = ordinary.policy[h][s] - s,
    recommended = aware.policy[h][s] - s;
  return {
    hour: h,
    soc: s / 40,
    da: da[h],
    forecast: forecast[h],
    prices: forecast.slice(h),
    residual,
    signalHour: residual === null ? null : (h + 22) % 24,
    signalPreviousDay: h < 2 && residual !== null,
    planned: plan[h],
    keep,
    revise,
    aware: recommended,
    options,
    actions,
  };
}

export function replay({
  date = "2025-01-01",
  zone = zones[0],
  fee = 1,
  wear = 5,
  choices = [],
} = {}) {
  if (typeof date !== "string" || !Object.hasOwn(market.days, date) || !zones.includes(zone))
    throw new RangeError("Unknown date or zone.");
  if (!Array.isArray(choices) || choices.length > 24)
    throw new RangeError("Supply up to 24 hourly decisions.");
  number(fee, "Fee");
  number(wear, "Wear");
  const hour = choices.length,
    complete = hour === 24;
  const [panel, ...archives] = market.days[date],
    archive = archives[zones.indexOf(zone)];
  const da = archive.slice(0, 24).map((x) => x / 100);
  // At start of h, only h-2 and earlier have published. Settle the tail after the last decision.
  const rt = Array.from({ length: 24 }, (_, i) =>
    complete || i <= hour - 2 ? archive[i + 24] / 100 : null,
  );
  const fixed = newRun(),
    ordinary = newRun(),
    aware = newRun(),
    manual = newRun();
  const nomination = solve(da, 0, wear).policy;
  const plan = [];
  for (let h = 0, s = target; h < 24; h++) {
    const next = nomination[h][s];
    plan.push(next - s);
    s = next;
  }
  let current = null;
  for (let h = 0; h <= hour && h < 24; h++) {
    // No decision ever uses the pending real-time price or subsequent observations.
    const residual = openingResidual(archive, h);
    const forecast = signal(da, h, residual, market.calibration[zone]);
    const rolling = solve(forecast, h, wear);
    const priced = fee === 0 ? rolling : solve(forecast, h, wear, plan, fee);
    const state = Math.round(manual.soc * 40);
    const m = menu(state, h, da, forecast, residual, rolling, priced, plan, wear, fee);
    if (h === hour) {
      current = m;
      break;
    }
    const choice = choices[h];
    const move = Number.isInteger(choice)
      ? choice
      : ["keep", "revise", "aware"].includes(choice)
        ? m[choice]
        : null;
    if (!m.options.includes(move))
      throw new RangeError("Infeasible move at hour " + h + ". Choose an available action.");
    const os = Math.round(ordinary.soc * 40),
      as = Math.round(aware.soc * 40);
    add(fixed, h, da[h], rt[h], da[h], plan[h], plan[h], wear, fee);
    add(ordinary, h, da[h], rt[h], forecast[h], rolling.policy[h][os] - os, plan[h], wear, fee);
    add(aware, h, da[h], rt[h], forecast[h], priced.policy[h][as] - as, plan[h], wear, fee);
    add(manual, h, da[h], rt[h], forecast[h], move, plan[h], wear, fee);
  }
  return {
    date,
    zone,
    panel,
    fee,
    wear,
    hour,
    complete,
    da,
    rt,
    plan,
    current,
    manual,
    fixed,
    ordinary,
    aware,
  };
}

export function sensitivity(opts = {}) {
  const n = opts.choices?.length ?? 0;
  if (!Number.isInteger(n) || n < 0 || n > 24) throw new RangeError("Invalid length.");
  return fees.map((fee) => {
    const r = replay({ ...opts, fee, choices: Array(n).fill("aware") });
    return {
      fee,
      fixed: r.fixed.net,
      ordinary: r.ordinary.net,
      aware: r.aware.net,
      amendments: r.aware.amendments,
      settled: r.aware.settled,
    };
  });
}
