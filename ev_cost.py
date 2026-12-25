#!/usr/bin/env python3
"""Estimate EV charging costs and compare two stations, entirely offline."""

import argparse
import json
import re
from decimal import Decimal, localcontext, ROUND_HALF_UP

VERSION = "1.0.0"
D = Decimal
ZERO = D("0")
HUNDRED = D("100")
NUMBER = re.compile(r"(?:[0-9]+(?:\.[0-9]{0,6})?|\.[0-9]{1,6})", re.ASCII)


def decimal_arg(minimum, maximum, *, strictly_positive=False):
    """Bound finite, plain decimal input before doing any arithmetic."""
    minimum, maximum = D(minimum), D(maximum)

    def parse(raw):
        if len(raw) > 32 or not NUMBER.fullmatch(raw):
            raise argparse.ArgumentTypeError(
                "use a nonnegative decimal with at most six fractional digits"
            )
        value = D(raw)
        if value < minimum or value > maximum or (strictly_positive and value == 0):
            lower = "greater than 0" if strictly_positive else f"at least {minimum}"
            raise argparse.ArgumentTypeError(f"must be {lower} and at most {maximum}")
        return value

    return parse


def currency_arg(raw):
    if not re.fullmatch(r"[A-Za-z]{3}", raw, re.ASCII):
        raise argparse.ArgumentTypeError("use a three-letter currency label (e.g. USD)")
    return raw.upper()


def battery_args(p):
    p.add_argument("--capacity-kwh", required=True,
                   type=decimal_arg("0", "10000", strictly_positive=True),
                   help="usable battery capacity in kWh (>0)")
    p.add_argument("--start-percent", required=True, type=decimal_arg("0", "100"),
                   help="starting state of charge (0–100)")
    p.add_argument("--target-percent", required=True, type=decimal_arg("0", "100"),
                   help="target state of charge (must exceed start)")
    p.add_argument("--currency", type=currency_arg, default="USD",
                   help="currency label only; no exchange rate conversion (default: USD)")
    p.add_argument("--driver-hourly-value", type=decimal_arg("0", "1000000"),
                   help="optional value of unavailable driving time per hour, in selected currency")
    p.add_argument("--json", action="store_true", help="machine-readable output")


def station_args(p, prefix=""):
    option = "--" + (prefix + "-" if prefix else "")
    label = f"Station {prefix.upper()}: " if prefix else ""
    p.add_argument(option + "price-per-kwh", required=True, type=decimal_arg("0", "1000000"),
                   help=label + "price per billed grid-side kWh")
    p.add_argument(option + "grid-power-kw", required=True,
                   type=decimal_arg("0", "10000", strictly_positive=True),
                   help=label + "estimated average grid-side charging power (not rated peak)")
    p.add_argument(option + "loss-percent", type=decimal_arg("0", "99.9"), default=ZERO,
                   help=label + "percent of grid energy lost (default: 0)")
    p.add_argument(option + "session-fee", type=decimal_arg("0", "1000000"), default=ZERO,
                   help=label + "fixed charging fee (default: 0)")
    p.add_argument(option + "extra-minutes", type=decimal_arg("0", "10080"), default=ZERO,
                   help=label + "additional waiting/travel/setup minutes (default: 0)")


def make_parser():
    parser = argparse.ArgumentParser(
        description="Offline EV battery energy, charging time and cost estimates.",
        epilog="Prices and charging power are supplied by you; no live rates or network calls."
    )
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    estimate = sub.add_parser("estimate", help="estimate one charging session")
    battery_args(estimate)
    station_args(estimate)
    compare = sub.add_parser("compare", help="compare two stations for the same battery session")
    battery_args(compare)
    station_args(compare, "a")
    station_args(compare, "b")
    return parser


def station_from_args(args, prefix=""):
    prefix = prefix + "_" if prefix else ""
    return {
        key: getattr(args, prefix + key)
        for key in ("price_per_kwh", "grid_power_kw", "loss_percent",
                    "session_fee", "extra_minutes")
    }


def estimate(battery_kwh, station, hourly_value):
    with localcontext() as ctx:
        ctx.prec = 50
        efficiency = (HUNDRED - station["loss_percent"]) / HUNDRED
        billed_kwh = battery_kwh / efficiency
        charging_hours = billed_kwh / station["grid_power_kw"]
        total_hours = charging_hours + station["extra_minutes"] / D("60")
        energy_cost = billed_kwh * station["price_per_kwh"]
        direct_cost = energy_cost + station["session_fee"]
        time_cost = ZERO if hourly_value is None else total_hours * hourly_value
        return {
            "battery_kwh": battery_kwh,
            "billed_kwh": billed_kwh,
            "lost_kwh": billed_kwh - battery_kwh,
            "loss_percent": station["loss_percent"],
            "grid_power_kw": station["grid_power_kw"],
            "price_per_kwh": station["price_per_kwh"],
            "charging_hours": charging_hours,
            "extra_minutes": station["extra_minutes"],
            "total_hours": total_hours,
            "energy_cost": energy_cost,
            "session_fee": station["session_fee"],
            "direct_cost": direct_cost,
            "time_cost": time_cost,
            "total_cost": direct_cost + time_cost,
        }


def display(value, places=2):
    # Output quantization must also be safe for valid extreme inputs.
    with localcontext() as ctx:
        ctx.prec = 50
        return format(value.quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP), "f")


def json_result(result):
    # Decimal strings avoid accidental binary floating-point loss downstream.
    return {key: display(value, 6) for key, value in result.items()}


def print_result(label, result, currency, driver):
    print(label)
    print(f"  Added battery energy: {display(result['battery_kwh'], 3)} kWh")
    print(f"  Billed grid energy:   {display(result['billed_kwh'], 3)} kWh")
    print(f"  Estimated loss:       {display(result['lost_kwh'], 3)} kWh")
    print(f"  Charging time:        {display(result['charging_hours'])} h")
    print(f"  Extra time:           {display(result['extra_minutes'])} min")
    print(f"  Total time:           {display(result['total_hours'])} h")
    print(f"  Energy cost:          {currency} {display(result['energy_cost'])}")
    print(f"  Fixed fee:            {currency} {display(result['session_fee'])}")
    print(f"  Direct cost:          {currency} {display(result['direct_cost'])}")
    if driver:
        print(f"  Time value:           {currency} {display(result['time_cost'])}")
    print(f"  Total modeled cost:   {currency} {display(result['total_cost'])}")


def main(argv=None):
    parser = make_parser()
    args = parser.parse_args(argv)
    if args.target_percent <= args.start_percent:
        parser.error("target-percent must exceed start-percent")
    with localcontext() as ctx:
        ctx.prec = 50
        battery_kwh = args.capacity_kwh * (args.target_percent - args.start_percent) / HUNDRED
    driver = args.driver_hourly_value is not None
    data = {
        "currency": args.currency,
        "driver_mode": driver,
        "driver_hourly_value": (None if not driver else display(args.driver_hourly_value, 6)),
    }

    if args.command == "estimate":
        result = estimate(battery_kwh, station_from_args(args), args.driver_hourly_value)
        if args.json:
            data["station"] = json_result(result)
            print(json.dumps(data, indent=2))
        else:
            print_result("Charging estimate", result, args.currency, driver)
        return 0

    a = estimate(battery_kwh, station_from_args(args, "a"), args.driver_hourly_value)
    b = estimate(battery_kwh, station_from_args(args, "b"), args.driver_hourly_value)
    with localcontext() as ctx:
        ctx.prec = 50
        delta = abs(a["total_cost"] - b["total_cost"])
    rounded_delta = display(delta, 6)
    # Rank at the precision documented for machine-readable output, preventing
    # numerical noise in mathematically equivalent divisions.
    winner = ("tie" if D(rounded_delta) == ZERO
              else "A" if a["total_cost"] < b["total_cost"] else "B")
    if args.json:
        data.update(station_a=json_result(a), station_b=json_result(b),
                    lower_modeled_cost=winner, cost_difference=rounded_delta)
        print(json.dumps(data, indent=2))
    else:
        print_result("Station A", a, args.currency, driver)
        print_result("Station B", b, args.currency, driver)
        if winner == "tie":
            print("Comparison: tied at six decimal places.")
        elif display(delta) == "0.00":
            print(f"Comparison: Station {winner} is nominally cheaper, by less than 0.005 {args.currency}.")
        else:
            print(f"Comparison: Station {winner} is cheaper by {args.currency} {display(delta)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
