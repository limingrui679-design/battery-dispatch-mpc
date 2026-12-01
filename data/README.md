# NYISO hourly prices

The New York Independent System Operator publishes daily zonal locational-based marginal prices for the day-ahead market and time-weighted integrated hourly real-time prices. Use the archived monthly ZIPs for 2023 and 2024. The source field is `LBMP ($/MWHr)`. `tools/source.py` converts the published decimal prices to integer cents and matches local delivery date, hour and zone. Retained zones are West (`WEST`), New York City (`N.Y.C.`) and Long Island (`LONGIL`). [NYISO market data](https://mis.nyiso.com/public/menu.htm) · [NYISO market participant guides](https://www.nyiso.com/manuals-tech-bulletins-user-guides)

| File | Contents |
|---|---|
| `sources.json` | Canonical NYISO URL, SHA-256, byte length and member count for each monthly ZIP |
| `coverage.json` | Counts, dates excluded across all zones and checksum of the uncompressed joined CSV |
| `hours.csv.gz` | Matched hourly price pairs, 2023–24, denominated in cents per MWh |

Every retained date has exactly one observation for each of the 24 wall-clock hours in each market for all three zones. Repeated and missing hours exclude the whole date. A decision at the start of hour 12 can incorporate the integrated price for hour 10. Hour 11 ended exactly at the decision and its integrated price typically appears about five minutes later. The archives incorporate published corrections. Replay therefore assumes their final stored values were the available observations at the stated delay. [Market Participant User’s Guide, `5.4.3](https://www.nyiso.com/documents/20142/3625950/mpug.pdf)

`make sources` retrieves the 48 original archives and checks them against their recorded hashes. NYISO is the source of the market records. The repository's MIT license covers the project software.
