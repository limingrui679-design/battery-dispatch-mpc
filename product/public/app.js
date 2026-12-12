import {
  start,
  $,
  all,
  e,
  f,
  pct,
  delta,
  sum,
  clamp,
  valid,
  num,
  b,
  sel,
  inp,
  seg,
  stats,
  table,
  bar,
  svg,
  chart,
  intro,
  get,
  toast,
  download,
} from "./studio.js";

import { replay, sensitivity, days, zones, fees, wears, source } from "./battery.js";
const money = (x) => (x == null ? "Pending" : (x < 0 ? "−$" : "$") + f(Math.abs(x), 2)),
  hh = (x) => String(x).padStart(2, "0") + ":00",
  move = (x) =>
    x == null
      ? "Unavailable"
      : x === 0
        ? "Hold"
        : (x > 0 ? "Charge " : "Discharge ") + f(Math.abs(x) * 25) + " kWh",
  labels = { manual: "Your schedule", fixed: "Day ahead", ordinary: "Replan", aware: "Fee aware" };
function settings(s) {
  return `<div class="tools">${sel("NYISO day", "date", s.date, days)}${sel(
    "Zone",
    "zone",
    s.zone,
    [
      ["LONGIL", "Long Island"],
      ["N.Y.C.", "New York City"],
      ["WEST", "West"],
    ],
  )}${seg(
    "Amendment fee",
    "fee",
    s.fee,
    fees.map((x) => [x, "$" + x]),
  )}${seg(
    "Wear per MWh",
    "wear",
    s.wear,
    wears.map((x) => [x, "$" + x]),
  )}</div>`;
}
function price(r) {
  let forecast = r.current ? [...Array(r.hour).fill(null), ...r.current.prices] : [],
    known = r.rt.filter(Number.isFinite).length;
  return `<div class="panel stack"><div class="apart"><h2>Price path</h2><code>USD / MWh · ${known} settled</code></div>
 ${chart(
   [
     [r.da, "#635dc4", true],
     [r.rt, "#155444"],
     [forecast, "#c35417"],
   ],
   [
     [0, "00:00"],
     [6, "06:00"],
     [12, "12:00"],
     [18, "18:00"],
     [23, "23:00"],
   ],
   "Day-ahead, observed real-time and forecast prices across the operating day",
   249,
   false,
 )}
 <div class="row small legend"><span>Day ahead</span><span>Published real time</span>${r.complete ? "" : "<span>Updated forecast</span>"}</div>
 <small>Every hour you see day-ahead prices and real-time observations through two hours earlier. The last choice settles the remaining prices.</small></div>`;
}
function gauge(r) {
  return `<section class="gauge"><div class="apart"><span class="eyebrow">${r.complete ? "Settled · 24 hours" : hh(r.hour) + " · opening charge"}</span><code>1 MWh</code></div><div class="charge">${f(r.manual.soc * 1000)} <span>kWh</span></div><div class="cells" role="img" aria-label="${pct(r.manual.soc)} charged">${Array.from({ length: 40 }, (_, i) => '<i class="' + (i < Math.round(r.manual.soc * 40) ? "lit" : "") + '"></i>').join("")}</div><div class="apart"><span>Target at midnight</span><strong>500 kWh</strong></div></section>`;
}
const strategies = (r) =>
  table(
    ["Strategy", "Market gross", "Wear", "Amendments", "Fees", "Settled net"],
    Object.entries(labels).map(([k, n]) => [
      n,
      money(r[k].gross),
      money(r[k].wearCost),
      r[k].amendments,
      money(r[k].feeCost),
      money(r[k].net),
    ]),
  );
function decision(s, r) {
  let c = r.current;
  if (!c)
    return `<div class="panel stack"><span class="eyebrow">Full settlement</span><h2>${money(r.manual.net)} simulated net</h2><p>Your day ended at ${f(r.manual.soc * 1000)} kWh with ${f(r.manual.amendments)} amendments. The change from keeping the original schedule was ${money(r.manual.net - r.fixed.net)}.</p>${b("Inspect fees", "_tab", "stress", "primary") + b("Replay day", "restart")}</div>`;
  let selected = s.choice ?? c.aware,
    a = c.actions.find((x) => x.move === selected);
  return `<section class="panel stack"><div class="apart"><h2>${hh(c.hour)} decision</h2><code>${money(c.forecast)} / MWh</code></div>
 <div class="modes">${[
   ["keep", "Day ahead"],
   ["revise", "Replan"],
   ["aware", "Fee aware"],
 ]
   .map(([k, t]) =>
     b(
       t + "<small>" + move(c[k]) + "</small>",
       "suggest",
       c[k],
       "",
       c[k] == null ? "disabled" : 'aria-pressed="' + (selected === c[k]) + '"',
     ),
   )
   .join("")}</div>
 ${sel(
   "Choose the battery movement",
   "choice",
   selected,
   c.options.map((x) => [x, move(x)]),
 )}
 <div class="apart"><span>Closing charge</span><b>${f(a.soc * 1000)} kWh</b></div><div class="apart"><span>Wear and amendment</span><b>${money(a.wearCost + a.feeCost)}</b></div><div class="apart"><span>Forecast net this hour</span><b>${money(a.estimate)}</b></div>
 <div class="row">${b("Commit hour", "commit", selected, "primary") + b("Finish fee aware", "finish", "aware")}</div>
 <small>Moves are in 25 kWh steps. Matching recommendations light up together. All choices keep the end-of-day target feasible.</small></section>`;
}
function day(s, r) {
  const m = r.manual;
  return {
    html:
      intro(
        "Grid storage · 453 historical days",
        "When is a change worth the fee?",
        "Dispatch a 1 MWh battery against New York power prices. Try the fee-aware plan or choose your own moves. Changing a market setting starts a new day.",
      ) +
      settings(s) +
      `<div class="deck"><div class="stack">${price(r)}${stats([
        ["Settled net", money(m.net), m.settled + " hours"],
        ["Pending", m.pending + " h"],
        ["Changes", m.amendments],
        ["Energy lost", f(m.loss * 1000, 1) + " kWh"],
      ])}<div class="row">${b("Undo hour", "undo", "", "", r.hour ? "" : "disabled") + b("Start over", "restart") + b("Open ledger", "_tab", "ledger")}</div></div><aside class="stack">${gauge(r) + decision(s, r)}</aside></div>
 <section class="panel stack"><h2>Schedule comparison</h2>${strategies(r)}<small>Gross revenue and net cover published prices. Wear and amendment columns count every executed instruction, including pending hours.</small></section>
 <div class="row examples"><b>Settle a case</b>${b("Dec 24 · volatile prices", "example", "2024-12-24") + b("Dec 5 · costly revisions", "example", "2024-12-05")}</div>`,
    label: s.date + " / " + s.zone,
    metrics: {
      Zone: s.zone,
      Day: s.date,
      Hours: r.hour,
      Fee: s.fee,
      Net: money(m.net),
      "Fixed net": money(r.fixed.net),
    },
    report: r,
  };
}
function ledger(s, r) {
  let p = r[s.rule];
  return {
    html:
      intro(
        "Settlement · " + s.date + " · " + s.zone,
        "Where did the money go?",
        "Net settlement deducts internal battery wear and the cost of changing the original instruction. Positive grid flow is a sale.",
      ) +
      `<div class="panel stack">${seg("Inspect a schedule", "rule", s.rule, Object.entries(labels))}${stats(
        [
          ["Settled net", money(p.net)],
          ["Running costs", money(p.runningCosts)],
          ["Imports", f(p.imports, 3) + " MWh"],
          ["Exports", f(p.exports, 3) + " MWh"],
        ],
      )}
 ${
   p.rows.length
     ? chart(
         [[[0.5, ...p.rows.map((x) => x.soc)], "#155444"]],
         [
           [0, "Start"],
           [p.rows.length, "Now"],
         ],
         "State of charge in MWh",
         155,
       )
     : "<p>Commit an hour to start the ledger, or replay the complete day using the fee-aware controller.</p>"
 }
 ${
   !p.rows.length
     ? ""
     : table(
         [
           "Hour",
           "Action",
           "Grid kWh",
           "Loss kWh",
           "Day ahead",
           "Real time",
           "Gross",
           "Wear",
           "Fee",
           "Net",
         ],
         p.rows.map((x) => [
           hh(x.hour),
           move(x.move),
           delta(x.flow * 1000, 1),
           f(x.loss * 1000, 1),
           money(x.da),
           money(x.rt),
           money(x.gross),
           money(x.wearCost),
           money(x.feeCost),
           money(x.net),
         ]),
       )
 }
 <div class="row">${b("Back to dispatch", "_tab", "desk") + (!r.complete ? b("Settle remaining hours", "finish", "aware", "primary") : "")}</div></div>`,
    label: labels[s.rule],
    metrics: {
      Strategy: labels[s.rule],
      Day: s.date,
      Settled: p.settled,
      Net: money(p.net),
      Amendments: p.amendments,
    },
    report: p,
  };
}
function stress(s, r) {
  const refs = sensitivity(s),
    alt = r.aware.net - r.fixed.net,
    best = refs.reduce((a, x) => (x.aware - x.ordinary < a.aware - a.ordinary ? x : a));
  return {
    html:
      intro(
        "Policy sensitivity · simulated settlement",
        "How do amendment costs change the result?",
        "Each fee reruns the three reference controllers over the same settled hours. The ordinary controller responds to price changes and pays the fee afterwards. The fee-aware controller includes it in the decision.",
      ) +
      settings(s) +
      `<div class="stack"><section class="panel stack">
 <div class="apart"><h2>${r.manual.settled} settled hours</h2>${!r.complete ? b("Run all 24 hours", "finish", "aware", "primary") : b("Restart day", "restart")}</div>
 ${r.complete ? `<p>At ${money(s.fee)} per edit, fee-aware dispatch earned <b>${money(Math.abs(alt))} ${alt < 0 ? "less" : "more"}</b> than the fixed schedule. Its smallest advantage over ordinary replanning was ${money(best.aware - best.ordinary)} at ${money(best.fee)} per edit.</p>` : "<p>Finish the replay to compare full-day earnings and decisions.</p>"}
 ${table(
   ["Fee / edit", "Fixed", "Replan", "Fee aware", "Fee-aware edits", "vs. fixed"],
   refs.map((x) => [
     money(x.fee),
     money(x.fixed),
     money(x.ordinary),
     money(x.aware),
     x.amendments,
     money(x.aware - x.fixed),
   ]),
 )}
 <div class="row">${b("Replay Dec 24", "example", "2024-12-24") + b("Replay Dec 5", "example", "2024-12-05")}</div></section>
 <div class="panel"><h2>Physical constraints</h2><p>Each conversion is 95% efficient. Grid power is capped at 0.25 MW. A day starts and ends with 500 kWh. These scenarios use a hypothetical single-price settlement and illustrative operating costs.</p></div></div>`,
    label: s.date + " / wear " + s.wear,
    metrics: {
      Date: s.date,
      Wear: s.wear,
      Hours: r.fixed.settled,
      Fixed: money(r.fixed.net),
      "Fee aware": money(r.aware.net),
    },
    report: { sensitivity: refs, clock: r.hour },
  };
}
const base = { date: "2024-12-24", zone: "LONGIL", wear: 5, fee: 1, choices: [], choice: null };
// Validate the complete public scenario before restoring a link.
function canRestore(s, int, object) {
  if (
    !days.includes(s.date) ||
    !zones.includes(s.zone) ||
    !wears.includes(s.wear) ||
    !fees.includes(s.fee) ||
    !Object.hasOwn(labels, s.rule) ||
    !Array.isArray(s.choices) ||
    s.choices.length > 24 ||
    !s.choices.every((x) => x === "aware" || int(x, -40, 40)) ||
    !(s.choice === null || int(s.choice, -40, 40))
  )
    return false;
  const result = replay(s);
  return s.choice === null || result.current?.options?.includes(s.choice) === true;
}
start({
  canRestore,
  brand: "Battery Dispatch",
  icon: svg(
    34,
    34,
    '<rect x="2" y="7" width="27" height="20" rx="4" stroke="#184c42" fill="none" stroke-width="3"/><path d="M32 13v8M9 12v10M15 12v10M21 12v10" stroke="#39775d" stroke-width="3"/>',
    "Storage",
  ),
  defaults: { tab: "desk", rule: "manual", ...base },
  tabs: [
    ["desk", "Dispatch"],
    ["ledger", "Ledger"],
    ["stress", "Fees & risk"],
  ],
  method:
    "Historical single-price simulation. Real-time price lag of two hours, 95% charging and discharging efficiency. All amounts in USD.",
  sources:
    '<p>NYISO <a href="' +
    source.dayAhead +
    '">day-ahead</a> and <a href="' +
    source.realTime +
    '">real-time</a> prices. 32,616 operating zone-hours over 453 complete 24-hour days. The 2023 calibration clips the latest available forecast residual and projects it forward with an autoregressive model. Daylight-saving dates with unequal hours are excluded.</p><div class="row"><a href="battery-license.txt">License</a><a href="battery-source.json">Source and assumptions</a></div>',
  render(s) {
    const r = replay(s);
    return s.tab === "desk" ? day(s, r) : s.tab === "ledger" ? ledger(s, r) : stress(s, r);
  },
  act(s, k, v) {
    if (k === "choice" || k === "suggest") {
      s.choice = +v;
      return;
    }
    s.choice = null;
    if (k === "commit") s.choices.push(+v);
    else if (k === "finish") s.choices.push(...Array(24 - s.choices.length).fill("aware"));
    else if (k === "undo") s.choices.pop();
    else if (k === "restart") s.choices = [];
    else if (k === "example") {
      Object.assign(s, base, { date: v, choices: Array(24).fill("aware") });
      return "top";
    } else {
      s[k] = ["wear", "fee"].includes(k) ? +v : v;
      if (k !== "rule") s.choices = [];
    }
  },
});
