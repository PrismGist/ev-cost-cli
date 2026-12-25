# PrismGist EV Cost CLI

A small, offline electric-vehicle charging cost calculator. Estimate a charging session or compare two stations, including the optional value of time spent away from driving. No dependencies beyond Python, no accounts, API keys, telemetry, or vehicle-specific assumptions. Enter your own local rates; nothing is fetched from the internet.

## Quick start

Requires Python 3.8 or newer (Python 3.12 verified). Download or clone this project and run the commands below from its directory. On Windows, use `py -3` instead of `python3` if needed.

```text
python3 ev_cost.py --help
python3 ev_cost.py estimate --help
python3 ev_cost.py compare --help
```

Estimate charging a 40 kWh usable battery from 20% to 80%, at an average grid-side power of 7.2 kW, USD 0.18 per kWh, with an illustrative 10% energy loss:

```sh
python3 ev_cost.py estimate --capacity-kwh 40 --start-percent 20 --target-percent 80 --price-per-kwh 0.18 --grid-power-kw 7.2 --loss-percent 10
```

Expected: 24.000 kWh into the battery, 26.667 kWh billed, 3.70 hours charging, and USD 4.80 direct cost. Prices and loss above are illustrative, not live or recommended rates.

Compare the same session at two stations. Include a driver's estimated USD 20 per hour of unavailable time:

```sh
python3 ev_cost.py compare --capacity-kwh 40 --start-percent 20 --target-percent 80 --a-price-per-kwh 0.25 --a-grid-power-kw 20 --a-loss-percent 10 --a-extra-minutes 5 --b-price-per-kwh 0.18 --b-grid-power-kw 7.2 --b-loss-percent 10 --b-extra-minutes 15 --driver-hourly-value 20
```

Expected: A costs USD 6.67 directly and USD 35.00 in total modeled cost; B costs USD 4.80 directly and USD 83.87 total modeled cost. A wins in this illustrative time-sensitive scenario. Without the hourly value, B wins on direct cost.

Additional options:
- `--currency GBP` (any three ASCII letters; a label only, **not** exchange-rate conversion).
- `--session-fee` or `--a-session-fee` and `--b-session-fee` for an optional fixed fee.
- `--extra-minutes` (or station-specific variants) includes waiting, travel and setup time, but does not model detour energy.
- `--driver-hourly-value` optionally assigns a monetary value to each hour of charging and extra time; omit to compare only direct monetary expenditure. Enter the value of time you actually forgo, not necessarily gross hourly revenue.
- `--json` prints structured output with decimal strings rounded to six places; no binary floating-point serialization. Human-readable money and hours use two decimal places. A difference less than 0.0000005 currency units is treated as a tie.

## How the estimate works

```text
Battery energy (kWh) = usable capacity × (target SOC − starting SOC) / 100
Grid energy (kWh) = battery energy / (1 − loss % / 100)
Charging time (h) = grid energy / average grid-side charging power (kW)
Direct cost = grid energy × unit price + fixed session fee
Total time (h) = charging time + extra minutes / 60
Total modeled cost = direct cost + total time × optional hourly time value
```

Loss is defined as a percentage of incoming electricity, not an extra percentage added to battery energy. Enter estimated **average grid-side** power, not peak charger rating or battery-side power. Input prices must be for grid-side energy billed by the station. Defaults are zero loss, zero fixed fee and zero extra minutes when unspecified; enter local estimates for more useful results.

Inputs accept finite nonnegative plain decimals with up to six fractional digits. Battery capacity and charging power must each be greater than zero and no more than 10,000 in their indicated units. Start and target SOC are limited to 0–100%, with target above start. Loss must be 0–99.9%. Unit price, fee and hourly value are limited to 1,000,000; extra time to 10,080 minutes. Limits guard against numeric errors, not guarantee realistic values.

The model assumes a constant average power and a linear estimate of usable capacity. Real charging curves, temperature, charger sharing, tapering at high SOC, battery condition, taxes, tiered tariffs, per-minute charges, idle fees, and detour energy can change the result. Enter taxes in your effective rate/fee if applicable. Time value is an opportunity-cost estimate, not a guaranteed expense or earning. Do not use these estimates as a battery-management or trip-safety decision.

For a browser interface, see the [PrismGist EV Charging Cost Calculator](https://prismgist.com/tool/ev-charging-cost-calculator/).

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Tests execute the CLI as a subprocess using the same entry point as users.

## Contributing

Feedback and reproducible calculation or documentation issues are welcome. Please share example inputs, expected output and Python version, not personal data or credentials. Keep the tool offline, dependency-free, clear about charging assumptions, and avoid hard-coding unverified prices or vehicle specifications.

## License

This standalone CLI is released under the [MIT License](LICENSE).
