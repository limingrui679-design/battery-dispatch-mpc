(async () => {
  "use strict";

  const panel = document.getElementById("new-evidence");
  const get = (id) => panel.querySelector("#" + id);
  const asText = (id, value) => {
    get(id).textContent = value;
  };
  function options(id, values) {
    get(id).replaceChildren(
      ...values.map((value) => {
        const item = document.createElement("option");
        const pair = Array.isArray(value) ? value : [value, value];
        [item.value, item.textContent] = pair;
        return item;
      }),
    );
  }
  function table(id, labels, rows) {
    const node = document.createElement("table");
    const heading = node.createTHead().insertRow();
    for (const label of labels) {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = label;
      heading.append(cell);
    }
    const body = node.createTBody();
    for (const row of rows) {
      const line = body.insertRow();
      for (const value of row) line.insertCell().textContent = value;
    }
    get(id).replaceChildren(node);
  }
  function plot(title, entries) {
    const area = get("ev-plot");
    const heading = document.createElement("h3");
    heading.textContent = title;
    const max = Math.max(...entries.map((r) => Math.abs(r[1])), 1e-12);
    area.replaceChildren(heading);
    for (const [label, n] of entries) {
      const line = document.createElement("div");
      line.className = "ev-bar";
      const text = document.createElement("span");
      text.textContent = label;
      const track = document.createElement("span");
      track.className = "ev-track";
      const fill = document.createElement("i");
      fill.style.width = (Math.abs(n) / max) * 100 + "%";
      fill.style.background = n < 0 ? "#a14d32" : "var(--ev-ink)";
      const value = document.createElement("b");
      value.textContent = Number(n.toFixed(2)).toLocaleString("en-US");
      track.append(fill);
      line.append(text, track, value);
      area.append(line);
    }
  }
  const avg = (values) => values.reduce((a, b) => a + b, 0) / values.length;
  const fixed = (value, digits = 2) => Number(value).toFixed(digits);

  const data = await (await fetch("next-quarter.json")).json();
  options("qfee", [0, 0.25, 1, 2]);
  get("qfee").value = "1";
  options("qzone", ["All zones", ...new Set(data.map((r) => r.zone))]);
  options("qmonth", [
    ["all", "Jan–Mar 2025"],
    ["01", "January"],
    ["02", "February"],
    ["03", "March"],
  ]);
  const plans = [
    ["selected", "Frozen 2024 choice"],
    ["day_ahead", "Keep day-ahead plan"],
    ["feedback", "Hourly feedback"],
    ["amendment_aware", "Fee-aware control"],
  ];
  const net = (row, plan) => row[plan === "selected" ? row.frozen : plan];
  function render() {
    const zone = get("qzone").value,
      month = get("qmonth").value,
      fee = Number(get("qfee").value);
    const rows = data.filter(
      (r) =>
        r.fee === fee &&
        (zone === "All zones" || r.zone === zone) &&
        (month === "all" || r.date.slice(5, 7) === month),
    );
    const results = plans.map(([key, name]) => [
      name,
      avg(rows.map((r) => net(r, key))),
      avg(rows.map((r) => net(r, key) - r.day_ahead)),
    ]);
    const delta = results[0][2];
    asText(
      "ev-result",
      "Across " +
        rows.length +
        " zone-days, the frozen choice earned $" +
        fixed(results[0][1]) +
        " per zone-day. Its difference from the day-ahead plan was " +
        (delta < 0 ? "−$" : "+$") +
        fixed(Math.abs(delta)) +
        ".",
    );
    plot(
      "Mean simulated net revenue ($ per zone-day)",
      results.map((r) => [r[0], r[1]]),
    );
    table(
      "ev-comparison",
      ["Controller", "Net $ / zone-day", "Difference vs day-ahead ($)"],
      results.map((r) => [r[0], fixed(r[1]), fixed(r[2])]),
    );
    const adverse = rows.reduce((worst, r) =>
      net(r, "selected") - r.day_ahead <
      net(worst, "selected") - worst.day_ahead
        ? r
        : worst,
    );
    const worstGap = net(adverse, "selected") - adverse.day_ahead;
    panel.querySelector("summary").textContent = worstGap < 0
      ? "Inspect the largest shortfall against the day-ahead plan"
      : "Inspect a day with the smallest advantage over the day-ahead plan";
    if (rows.every(r => r.frozen === "day_ahead")) {
      panel.querySelector("summary").textContent = "Inspect a day when the frozen choice kept the schedule";
    }
    const choice = plans.find((p) => p[0] === adverse.frozen)[1];
    asText(
      "ev-note",
      adverse.date +
        " · " +
        adverse.zone +
        " · frozen choice: " +
        choice +
        ". Equal shortfalls are resolved by date, then zone.",
    );
    table(
      "ev-record",
      ["Controller", "Net revenue ($)"],
      plans.map(([key, name]) => [name, fixed(net(adverse, key))]),
    );
  }
  for (const id of ["qfee", "qzone", "qmonth"]) get(id).onchange = render;
  render();
})().catch((error) => {
  document.getElementById("ev-result").textContent =
    "The evidence file could not be loaded. Use the linked records below.";
  console.error(error);
});
