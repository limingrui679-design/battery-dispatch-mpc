"use strict";
const get = (id) => document.getElementById(id);
function options(id, pairs, selected) {
  get(id).replaceChildren(
    ...pairs.map(
      ([value, label]) => new Option(label, value, false, value === selected),
    ),
  );
}
function table(id, rows, headings) {
  const node = get(id);
  node.replaceChildren();
  if (headings) {
    const tr = node.createTHead().insertRow();
    for (const h of headings) {
      const th = document.createElement("th");
      th.textContent = h;
      tr.append(th);
    }
  }
  const body = headings ? node.createTBody() : node;
  for (const values of rows) {
    const tr = body.insertRow();
    for (const value of values) {
      tr.insertCell().textContent = value;
    }
  }
}
function surface() {
  const canvas = get("plot"),
    w = canvas.clientWidth,
    h = canvas.clientHeight,
    ratio = devicePixelRatio || 1;
  canvas.width = Math.round(w * ratio);
  canvas.height = Math.round(h * ratio);
  const c = canvas.getContext("2d");
  c.scale(ratio, ratio);
  c.font = "12px system-ui";
  return { c, w, h };
}
async function loadStudy(setup) {
  try {
    const res = await fetch("days.json");
    if (!res.ok) throw Error(res.status);
    const draw = setup(await res.json());
    draw();
    for (const select of document.querySelectorAll("select"))
      select.addEventListener("change", draw);
    new ResizeObserver(draw).observe(get("plot"));
  } catch (error) {
    get("comparison").textContent =
      "Could not load the data. The study design links to the published results.";
  }
}
const policies = [
  ["day_ahead", "Day-ahead", "#62599b", [6, 4]],
  ["feedback", "Hourly feedback", "#ad582c", [2, 4]],
  ["amendment_aware", "Fee-aware", "#16664e", []],
];
loadStudy((data) => {
  const dates = Array.from(
    new Set(Object.keys(data).map((k) => k.split("/")[0])),
  ).sort();
  options(
    "date",
    dates.map((d) => [d, d]),
    "2024-01-03",
  );
  options(
    "zone",
    [
      ["LONGIL", "Long Island"],
      ["N.Y.C.", "New York City"],
      ["WEST", "West"],
    ],
    "LONGIL",
  );
  options(
    "fee",
    [
      ["0.0", "$0"],
      ["0.25", "$0.25"],
      ["1.0", "$1"],
      ["2.0", "$2"],
    ],
    "1.0",
  );
  return () => {
    const key = ["date", "zone", "fee"].map((id) => get(id).value).join("/"),
      row = data[key];
    const { c, w, h } = surface(),
      left = 38,
      right = w - 12,
      top = 14,
      bottom = h - 25;
    const x = (hour) => left + (hour * (right - left)) / 24,
      y = (units) => bottom - (units * (bottom - top)) / 40;
    for (let v = 0; v <= 40; v += 10) {
      c.fillStyle = "#52615a";
      c.fillText(v * 2.5 + "", 0, y(v) + 4);
      c.strokeStyle = "#d6d9cb";
      c.beginPath();
      c.moveTo(left, y(v));
      c.lineTo(right, y(v));
      c.stroke();
    }
    c.textAlign = "center";
    for (let hr = 0; hr <= 24; hr += 4) c.fillText(hr, x(hr), h - 4);
    // Draw the continuous line first so dotted/dashed policies remain visible at coincidence.
    for (const [id, , color, dash] of [...policies].reverse()) {
      c.strokeStyle = color;
      c.lineWidth = id === "amendment_aware" ? 4 : 2;
      c.setLineDash(dash);
      c.beginPath();
      row[id][0].forEach((n, i) =>
        i ? c.lineTo(x(i), y(n)) : c.moveTo(x(i), y(n)),
      );
      c.stroke();
      if (id === "amendment_aware")
        row[id][0].forEach((n, i) => {
          c.fillStyle = color;
          c.beginPath();
          c.arc(x(i), y(n), 2.1, 0, 2 * Math.PI);
          c.fill();
        });
    }
    const feeAware = row.amendment_aware,
      delta = feeAware[1] - row.day_ahead[1];
    get("valueA").textContent = "$" + feeAware[1].toFixed(2);
    get("valueB").textContent = feeAware[2];
    get("selection").textContent =
      get("zone").selectedOptions[0].text + " · " + get("date").value;
    get("comparison").textContent =
      "Fee-aware return minus keeping the day-ahead plan: " +
      (delta < 0 ? "−" : "+") +
      "$" +
      Math.abs(delta).toFixed(2) +
      ". Fees are illustrative operating costs.";
    table(
      "summary",
      policies.map(([id, name]) => [name, row[id][1].toFixed(2), row[id][2]]),
    );
    table(
      "full",
      Array.from({ length: 25 }, (_, i) => [
        i,
        ...policies.map(([id]) => row[id][0][i] * 2.5 + "%"),
      ]),
      ["Hour", ...policies.map((p) => p[1])],
    );
  };
});
