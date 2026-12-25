"""Black-box tests using the documented entry point."""

import json
import pathlib
import subprocess
import sys
import unittest
from decimal import Decimal

CLI = pathlib.Path(__file__).resolve().parents[1] / "ev_cost.py"
BASE = ["--capacity-kwh", "40", "--start-percent", "20", "--target-percent", "80"]
ONE = ["--price-per-kwh", "0.18", "--grid-power-kw", "7.2", "--loss-percent", "10"]
TWO = [
    "--a-price-per-kwh", "0.25", "--a-grid-power-kw", "20",
    "--a-loss-percent", "10", "--a-extra-minutes", "5",
    "--b-price-per-kwh", "0.18", "--b-grid-power-kw", "7.2",
    "--b-loss-percent", "10", "--b-extra-minutes", "15",
]


def run(*args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=5)


class TestCLI(unittest.TestCase):
    def check_success(self, *args):
        cp = run(*args)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertEqual(cp.stderr, "")
        return cp.stdout

    def test_help(self):
        self.assertIn("compare", self.check_success("--help"))
        self.assertIn("--grid-power-kw", self.check_success("estimate", "--help"))
        self.assertIn("--a-price-per-kwh", self.check_success("compare", "--help"))
        self.assertEqual(self.check_success("--version").strip(), "1.0.0")

    def test_documented_single(self):
        out = self.check_success("estimate", *BASE, *ONE)
        self.assertIn("24.000 kWh", out)
        self.assertIn("26.667 kWh", out)
        self.assertIn("3.70 h", out)
        self.assertIn("USD 4.80", out)
        data = json.loads(self.check_success("estimate", *BASE, *ONE, "--json"))
        self.assertEqual(data["station"]["billed_kwh"], "26.666667")
        self.assertEqual(data["station"]["direct_cost"], "4.800000")
        self.assertFalse(data["driver_mode"])
        self.assertIsNone(data["driver_hourly_value"])

    def test_documented_compare(self):
        out = self.check_success("compare", *BASE, *TWO, "--driver-hourly-value", "20")
        self.assertIn("USD 35.00", out)
        self.assertIn("USD 83.87", out)
        self.assertIn("Station A is cheaper", out)

    def test_comparison_reverses_with_time_value(self):
        data = json.loads(self.check_success("compare", *BASE, *TWO, "--json"))
        self.assertEqual(data["lower_modeled_cost"], "B")
        data = json.loads(self.check_success("compare", *BASE, *TWO, "--driver-hourly-value", "20", "--json"))
        self.assertEqual(data["lower_modeled_cost"], "A")
        self.assertEqual(data["station_a"]["total_cost"], "35.000000")
        self.assertEqual(data["station_b"]["total_cost"], "83.874074")

    def test_fees_and_currency_label(self):
        data = json.loads(self.check_success("estimate", *BASE, *ONE,
                                             "--session-fee", "1.2", "--currency", "gbp", "--json"))
        self.assertEqual(data["currency"], "GBP")
        self.assertEqual(data["station"]["total_cost"], "6.000000")

    def test_default_loss_fee_extra_and_free_charging(self):
        data = json.loads(self.check_success("estimate", *BASE, "--price-per-kwh", "0",
                                             "--grid-power-kw", "8", "--json"))
        r = data["station"]
        self.assertEqual(r["billed_kwh"], "24.000000")
        self.assertEqual(r["total_hours"], "3.000000")
        self.assertEqual(r["total_cost"], "0.000000")

    def test_tie(self):
        data = json.loads(self.check_success("compare", *BASE,
            "--a-price-per-kwh", "0.2", "--a-grid-power-kw", "10",
            "--b-price-per-kwh", "0.2", "--b-grid-power-kw", "1", "--json"))
        self.assertEqual(data["lower_modeled_cost"], "tie")
        self.assertEqual(data["cost_difference"], "0.000000")

    def test_valid_extremes(self):
        data = json.loads(self.check_success("estimate", "--capacity-kwh", "10000",
            "--start-percent", "0", "--target-percent", "100", "--price-per-kwh", "1000000",
            "--grid-power-kw", "0.000001", "--loss-percent", "99.9", "--extra-minutes",
            "10080", "--driver-hourly-value", "1000000", "--session-fee", "1000000", "--json"))
        self.assertEqual(data["station"]["billed_kwh"], "10000000.000000")
        self.assertTrue(Decimal(data["station"]["total_cost"]).is_finite())

    def test_invalid_inputs(self):
        cases = [
            ["--capacity-kwh", "0"], ["--capacity-kwh", "-1"],
            ["--capacity-kwh", "10001"], ["--start-percent", "101"],
            ["--target-percent", "20"], ["--target-percent", "19.9"],
            ["--target-percent", "100.01"], ["--price-per-kwh", "-0.1"],
            ["--price-per-kwh", "NaN"], ["--price-per-kwh", "inf"],
            ["--price-per-kwh", "1e999999999"], ["--grid-power-kw", "0"],
            ["--grid-power-kw", "0.0000001"], ["--grid-power-kw", "10001"],
            ["--loss-percent", "100"], ["--loss-percent", "-1"],
            ["--extra-minutes", "10081"], ["--driver-hourly-value", "-1"],
            ["--currency", "DOLLARS"], ["--capacity-kwh", "9" * 1000],
        ]
        for extra in cases:
            with self.subTest(extra=extra):
                cp = run("estimate", *BASE, *ONE, *extra)
                self.assertEqual(cp.returncode, 2)
                self.assertIn("error:", cp.stderr)
                self.assertNotIn("Traceback", cp.stderr)
                self.assertEqual(cp.stdout, "")

    def test_missing_required(self):
        cp = run("estimate")
        self.assertEqual(cp.returncode, 2)
        self.assertIn("required", cp.stderr)


if __name__ == "__main__":
    unittest.main()
