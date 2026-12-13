// Generated from product/validation/extension/results.json by views.py.
export default {
  "title": "What did the worst winter dispatch days cost?",
  "answer": "At $30/MWh wear, hourly dispatch averaged +$4.72 per zone-day in winter 2025/26. Its worst nine dates averaged −$28.52 versus −$14.17 a year earlier, with a $111.42 loss on January 25.",
  "metric": "Hourly policy, worst 9 days (USD per zone-day)",
  "unit": "",
  "digits": 2,
  "method": "Pair 90 calendar dates in two December–February winters. Keep the 2023 predictor, two-hour delay and $1 change fee fixed. Solve both policies at each wear rate and average three zones per date. A spike day exceeds the 2023 95th percentile of daily maximum real-time prices.",
  "boundary": "These simulations settle a price-taking 1 MWh device at historical real-time prices. Spike labels are retrospective. Two winters provide limited independent weather episodes.",
  "source": "NYISO zonal day-ahead and real-time hourly LBMP",
  "sourceUrl": "https://www.nyiso.com/energy-market-operational-data",
  "key": "battery",
  "tag": "Two winters",
  "teaser": "At $30/MWh wear, hourly dispatch earned $4.72 per zone-day but lost $28.52 on its worst tenth.",
  "action": "Review winter risk",
  "filter": "Measure",
  "code": "https://github.com/limingrui679-design/battery-dispatch-mpc/tree/main/product/validation/extension",
  "views": [
    {
      "name": "Worst tenth",
      "note": "Each winter has 90 dates. Rank the average result across three zones, then average the nine lowest dates separately for each policy.",
      "rows": [
        [
          "2024/25 · $5/MWh",
          -15.87608,
          "Mean $23.81 · worst date $-25.97"
        ],
        [
          "2024/25 · $15/MWh",
          -17.81346,
          "Mean $10.75 · worst date $-29.99"
        ],
        [
          "2024/25 · $30/MWh",
          -14.16592,
          "Mean $3.11 · worst date $-17.45"
        ],
        [
          "2025/26 · $5/MWh",
          -12.19188,
          "Mean $26.87 · worst date $-22.90"
        ],
        [
          "2025/26 · $15/MWh",
          -12.17934,
          "Mean $13.83 · worst date $-18.33"
        ],
        [
          "2025/26 · $30/MWh",
          -28.51843,
          "Mean $4.72 · worst date $-111.42"
        ]
      ],
      "metric": "Hourly policy, worst 9 days (USD per zone-day)",
      "unit": "",
      "digits": 2
    },
    {
      "name": "All dates",
      "note": "A negative value means staying idle would have done better. Each policy is scored on realized prices after the action.",
      "rows": [
        [
          "2024/25 · $5/MWh",
          23.80563,
          "90 dates · 22 hourly losses · worst 2024-12-23"
        ],
        [
          "2024/25 · $15/MWh",
          10.74869,
          "90 dates · 31 hourly losses · worst 2025-01-31"
        ],
        [
          "2024/25 · $30/MWh",
          3.10901,
          "90 dates · 29 hourly losses · worst 2025-02-14"
        ],
        [
          "2025/26 · $5/MWh",
          26.86929,
          "90 dates · 17 hourly losses · worst 2025-12-03"
        ],
        [
          "2025/26 · $15/MWh",
          13.83088,
          "90 dates · 36 hourly losses · worst 2025-12-11"
        ],
        [
          "2025/26 · $30/MWh",
          4.71854,
          "90 dates · 23 hourly losses · worst 2026-01-25"
        ]
      ],
      "metric": "All dates (USD per zone-day)",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Day-ahead tail",
      "note": "A negative value means staying idle would have done better. Each policy is scored on realized prices after the action.",
      "rows": [
        [
          "2024/25 · $5/MWh",
          -14.3913,
          "90 dates · 22 hourly losses · worst 2024-12-23"
        ],
        [
          "2024/25 · $15/MWh",
          -19.39796,
          "90 dates · 31 hourly losses · worst 2025-01-31"
        ],
        [
          "2024/25 · $30/MWh",
          -13.64752,
          "90 dates · 29 hourly losses · worst 2025-02-14"
        ],
        [
          "2025/26 · $5/MWh",
          -12.99755,
          "90 dates · 17 hourly losses · worst 2025-12-03"
        ],
        [
          "2025/26 · $15/MWh",
          -19.50758,
          "90 dates · 36 hourly losses · worst 2025-12-11"
        ],
        [
          "2025/26 · $30/MWh",
          -25.53704,
          "90 dates · 23 hourly losses · worst 2026-01-25"
        ]
      ],
      "metric": "Day-ahead tail (USD per zone-day)",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Worst date",
      "note": "A negative value means staying idle would have done better. Each policy is scored on realized prices after the action.",
      "rows": [
        [
          "2024/25 · $5/MWh",
          -25.96525,
          "90 dates · 22 hourly losses · worst 2024-12-23"
        ],
        [
          "2024/25 · $15/MWh",
          -29.98797,
          "90 dates · 31 hourly losses · worst 2025-01-31"
        ],
        [
          "2024/25 · $30/MWh",
          -17.45259,
          "90 dates · 29 hourly losses · worst 2025-02-14"
        ],
        [
          "2025/26 · $5/MWh",
          -22.90359,
          "90 dates · 17 hourly losses · worst 2025-12-03"
        ],
        [
          "2025/26 · $15/MWh",
          -18.32551,
          "90 dates · 36 hourly losses · worst 2025-12-11"
        ],
        [
          "2025/26 · $30/MWh",
          -111.41712,
          "90 dates · 23 hourly losses · worst 2026-01-25"
        ]
      ],
      "metric": "Worst date (USD per zone-day)",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Price spikes",
      "note": "Spike threshold fixed on training prices. Hourly advantage subtracts the day-ahead plan on identical dates.",
      "rows": [
        [
          "2024/25 · $5/MWh",
          64.60676,
          "10 dates · 0 hourly losses · worst 2025-01-20"
        ],
        [
          "2024/25 · $15/MWh",
          44.68532,
          "10 dates · 0 hourly losses · worst 2025-02-16"
        ],
        [
          "2024/25 · $30/MWh",
          24.24867,
          "10 dates · 2 hourly losses · worst 2024-12-27"
        ],
        [
          "2025/26 · $5/MWh",
          93.43839,
          "13 dates · 1 hourly losses · worst 2026-02-23"
        ],
        [
          "2025/26 · $15/MWh",
          64.56754,
          "13 dates · 3 hourly losses · worst 2026-01-25"
        ],
        [
          "2025/26 · $30/MWh",
          28.43913,
          "13 dates · 3 hourly losses · worst 2026-01-25"
        ]
      ],
      "metric": "Price spikes (USD per zone-day)",
      "unit": "",
      "digits": 2
    },
    {
      "name": "Spike advantage",
      "note": "Spike threshold fixed on training prices. Hourly advantage subtracts the day-ahead plan on identical dates.",
      "rows": [
        [
          "2024/25 · $5/MWh",
          -2.2371,
          "10 dates · 0 hourly losses · worst 2025-01-20"
        ],
        [
          "2024/25 · $15/MWh",
          3.42688,
          "10 dates · 0 hourly losses · worst 2025-02-16"
        ],
        [
          "2024/25 · $30/MWh",
          0.30821,
          "10 dates · 2 hourly losses · worst 2024-12-27"
        ],
        [
          "2025/26 · $5/MWh",
          1.09663,
          "13 dates · 1 hourly losses · worst 2026-02-23"
        ],
        [
          "2025/26 · $15/MWh",
          4.97396,
          "13 dates · 3 hourly losses · worst 2026-01-25"
        ],
        [
          "2025/26 · $30/MWh",
          -2.64125,
          "13 dates · 3 hourly losses · worst 2026-01-25"
        ]
      ],
      "metric": "Spike advantage (USD per zone-day)",
      "unit": "",
      "digits": 2
    }
  ]
};
