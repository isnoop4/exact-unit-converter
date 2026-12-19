"""Test suite for exact_units. Run: python3 -m unittest discover -v"""

import subprocess
import sys
import unittest
from pathlib import Path

from exact_units import ConversionError, convert, parse_amount

HERE = Path(__file__).resolve().parent


class KnownValues(unittest.TestCase):
    """Anchor conversions checked against the defining scales."""

    def test_one_ether_in_wei(self):
        self.assertEqual(convert("1 ether", "wei"), "1000000000000000000")

    def test_one_gwei_in_wei(self):
        self.assertEqual(convert("1 gwei", "wei"), "1000000000")

    def test_gas_price_example(self):
        self.assertEqual(convert("21000 gwei", "ether"), "0.000021")

    def test_one_btc_in_satoshi(self):
        self.assertEqual(convert("1 btc", "satoshi"), "100000000")

    def test_one_satoshi_in_btc(self):
        self.assertEqual(convert("1 satoshi", "btc"), "0.00000001")

    def test_one_sol_in_lamports(self):
        self.assertEqual(convert("1 sol", "lamport"), "1000000000")

    def test_one_lamport_in_sol(self):
        self.assertEqual(convert("1 lamport", "sol"), "0.000000001")

    def test_eth_alias_and_case_insensitive(self):
        self.assertEqual(convert("1.5 ETH", "Wei"), "1500000000000000000")

    def test_custom_decimals_six(self):
        self.assertEqual(convert("1.5 token", "base", decimals=6), "1500000")
        self.assertEqual(convert("1500000 base", "token", decimals=6), "1.5")

    def test_custom_decimals_zero(self):
        self.assertEqual(convert("7 token", "base", decimals=0), "7")

    def test_output_trims_trailing_zeros(self):
        self.assertEqual(convert("1.500 ether", "ether"), "1.5")
        self.assertEqual(convert("2.000 gwei", "gwei"), "2")

    def test_output_never_exponent_notation(self):
        result = convert("1 wei", "ether")
        self.assertEqual(result, "0.000000000000000001")
        self.assertNotIn("e", result)


class HostileInputs(unittest.TestCase):
    """Every malformed shape is refused with ConversionError, never guessed."""

    def assertRefused(self, text, to_unit="wei", **kwargs):
        with self.assertRaises(ConversionError, msg=f"{text!r} should be refused"):
            convert(text, to_unit, **kwargs)

    def test_empty_string(self):
        self.assertRefused("")

    def test_whitespace_only(self):
        self.assertRefused("   \t\n ")

    def test_leading_plus(self):
        self.assertRefused("+1 ether")

    def test_negative(self):
        self.assertRefused("-1 ether")

    def test_negative_zero(self):
        self.assertRefused("-0 ether")

    def test_leading_dot(self):
        self.assertRefused(".5 ether")

    def test_trailing_dot(self):
        self.assertRefused("5. ether")

    def test_multiple_dots(self):
        self.assertRefused("1.2.3 ether")

    def test_scientific_notation(self):
        self.assertRefused("1e18 wei")
        self.assertRefused("1E-9 ether")

    def test_hex(self):
        self.assertRefused("0x10 wei")

    def test_nan_and_inf(self):
        self.assertRefused("nan ether")
        self.assertRefused("inf ether")
        self.assertRefused("Infinity ether")

    def test_unicode_digits(self):
        self.assertRefused("١ ether")  # Arabic-Indic one
        self.assertRefused("１ ether")  # full-width one
        self.assertRefused("1.５ ether")

    def test_underscore_separator(self):
        self.assertRefused("1_000 gwei")

    def test_comma_separator(self):
        self.assertRefused("1,000 gwei")
        self.assertRefused("1,5 ether")  # decimal comma is not guessed

    def test_unknown_unit(self):
        self.assertRefused("1 doge", "wei")
        self.assertRefused("1 ether", "doge")

    def test_missing_unit(self):
        self.assertRefused("1.5", "wei")

    def test_unit_before_number(self):
        self.assertRefused("ether 1.5")

    def test_garbage(self):
        self.assertRefused("hello world")
        self.assertRefused("1 ether please")

    def test_cross_chain_ether_to_satoshi(self):
        self.assertRefused("1 ether", "satoshi")

    def test_cross_chain_sol_to_wei(self):
        self.assertRefused("1 sol", "wei")

    def test_cross_chain_btc_to_lamport(self):
        self.assertRefused("1 btc", "lamport")

    def test_excess_decimals_refused_by_default(self):
        # Half a wei does not exist.
        self.assertRefused("0.5 wei", "wei")
        self.assertRefused("0.0000000001 gwei", "wei")  # 0.1 wei
        self.assertRefused("0.000000001 btc", "satoshi")  # 0.1 satoshi

    def test_excess_trailing_zeros_are_exact(self):
        # More decimal places than the unit, but the value is exact.
        self.assertEqual(convert("1.5000000000 gwei", "wei"), "1500000000")

    def test_absurd_digit_count_refused(self):
        self.assertRefused("9" * 1001 + " wei", "wei")

    def test_non_string_input_refused(self):
        for bad in (None, 1.5, 10, b"1 ether", ["1 ether"]):
            with self.assertRaises(ConversionError):
                convert(bad, "wei")

    def test_bad_decimals_refused(self):
        self.assertRefused("1 token", "base", decimals=-1)
        self.assertRefused("1 token", "base", decimals=1001)
        self.assertRefused("1 token", "base", decimals="6")
        self.assertRefused("1 token", "base", decimals=True)

    def test_bad_rounding_mode_refused(self):
        self.assertRefused("0.5 wei", "wei", rounding="bankers")
        self.assertRefused("0.5 wei", "wei", rounding="up")


class AcceptedShapes(unittest.TestCase):
    """Unambiguous shapes that are accepted and normalised."""

    def test_zero(self):
        self.assertEqual(convert("0 ether", "wei"), "0")
        self.assertEqual(convert("0.000 sol", "lamport"), "0")

    def test_leading_zeros_normalised(self):
        self.assertEqual(convert("0001.50 ether", "ether"), "1.5")

    def test_missing_space_between_number_and_unit(self):
        self.assertEqual(convert("1.5eth", "wei"), "1500000000000000000")

    def test_surrounding_whitespace(self):
        self.assertEqual(convert("  1.5 ether  ", "wei"), "1500000000000000000")

    def test_huge_number_exact(self):
        # 10^100 ether, converted exactly -- floats would destroy this.
        text = "1" + "0" * 100 + " ether"
        self.assertEqual(convert(text, "wei"), "1" + "0" * 118)

    def test_huge_number_round_trip(self):
        text = "123456789" * 12 + " wei"  # 108 digits
        as_ether = convert(text, "ether")
        self.assertEqual(convert(as_ether + " ether", "wei"), text.split()[0])


class RoundingModes(unittest.TestCase):
    """--round applies only to input finer than the smallest unit."""

    def test_floor_truncates(self):
        self.assertEqual(convert("1.9 wei", "wei", rounding="floor"), "1")
        self.assertEqual(convert("0.1 wei", "wei", rounding="floor"), "0")

    def test_ceil_rounds_up(self):
        self.assertEqual(convert("1.1 wei", "wei", rounding="ceil"), "2")
        self.assertEqual(convert("1.0 wei", "wei", rounding="ceil"), "1")

    def test_half_even_ties_to_even(self):
        self.assertEqual(convert("2.5 wei", "wei", rounding="half-even"), "2")
        self.assertEqual(convert("3.5 wei", "wei", rounding="half-even"), "4")
        self.assertEqual(convert("0.5 wei", "wei", rounding="half-even"), "0")

    def test_half_even_non_ties(self):
        self.assertEqual(convert("2.4 wei", "wei", rounding="half-even"), "2")
        self.assertEqual(convert("2.6 wei", "wei", rounding="half-even"), "3")

    def test_rounding_never_applies_to_exact_input(self):
        for mode in ("floor", "ceil", "half-even"):
            self.assertEqual(convert("1.5 ether", "wei", rounding=mode),
                             "1500000000000000000")


class CliBehaviour(unittest.TestCase):
    """The CLI is the same core: clean output, clean errors, no tracebacks."""

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(HERE / "exact_units.py"), *args],
            capture_output=True, text=True, timeout=30,
        )

    def test_cli_convert(self):
        proc = self.run_cli("convert", "1.5 ether", "wei")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip(), "1500000000000000000")

    def test_cli_custom_decimals(self):
        proc = self.run_cli("convert", "1.5 token", "base", "--decimals", "6")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip(), "1500000")

    def test_cli_error_is_clean(self):
        proc = self.run_cli("convert", "1 ether", "satoshi")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("cross-chain", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_cli_hostile_input_is_clean(self):
        proc = self.run_cli("convert", "1e18 wei", "ether")
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)

    def test_cli_units_listing(self):
        proc = self.run_cli("units")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("wei", proc.stdout)
        self.assertIn("lamport", proc.stdout)


class LibraryApi(unittest.TestCase):
    def test_parse_amount_gives_smallest_integer(self):
        amount = parse_amount("1.5 ether")
        self.assertEqual(amount.chain, "ethereum")
        self.assertEqual(amount.smallest, 1500000000000000000)
        self.assertIsInstance(amount.smallest, int)

    def test_amount_to_other_unit(self):
        self.assertEqual(parse_amount("21000 gwei").to("ether"), "0.000021")


if __name__ == "__main__":
    unittest.main()


class RoundTripProperty(unittest.TestCase):
    """A -> smallest -> A (and A -> B -> A) must return the exact value."""

    CHAINS = {
        "ethereum": ["wei", "kwei", "mwei", "gwei", "szabo", "finney", "ether"],
        "bitcoin": ["satoshi", "bit", "mbtc", "btc"],
        "solana": ["lamport", "sol"],
    }
    SMALLEST = {"ethereum": "wei", "bitcoin": "satoshi", "solana": "lamport"}

    def sample_smallest_counts(self):
        import random

        rng = random.Random(20261219)  # fixed seed: reproducible failures
        values = [0, 1, 2, 9, 10, 999, 1000, 21000, 10**18, 10**18 + 1,
                  2**64 - 1, 2**64, 10**100]
        values += [rng.randrange(0, 10**30) for _ in range(200)]
        values += [rng.randrange(0, 10**6) for _ in range(200)]
        return values

    def test_smallest_to_unit_and_back_is_identity(self):
        for chain, units in self.CHAINS.items():
            smallest_unit = self.SMALLEST[chain]
            for count in self.sample_smallest_counts():
                for unit in units:
                    rendered = convert(f"{count} {smallest_unit}", unit)
                    back = convert(f"{rendered} {unit}", smallest_unit)
                    self.assertEqual(
                        back, str(count),
                        f"{count} {smallest_unit} -> {rendered} {unit} -> {back}",
                    )

    def test_unit_to_unit_and_back_is_identity(self):
        for chain, units in self.CHAINS.items():
            smallest_unit = self.SMALLEST[chain]
            for count in self.sample_smallest_counts()[::37]:
                for unit_a in units:
                    for unit_b in units:
                        in_a = convert(f"{count} {smallest_unit}", unit_a)
                        in_b = convert(f"{in_a} {unit_a}", unit_b)
                        back = convert(f"{in_b} {unit_b}", unit_a)
                        self.assertEqual(back, in_a)

    def test_custom_decimals_round_trip(self):
        for decimals in (0, 2, 6, 8, 9, 18, 24):
            for count in self.sample_smallest_counts()[::53]:
                rendered = convert(f"{count} base", "token", decimals=decimals)
                back = convert(f"{rendered} token", "base", decimals=decimals)
                self.assertEqual(back, str(count))

    def test_no_float_anywhere_in_source(self):
        # The exactness claim, checked mechanically: the core module must
        # not construct floats or import decimal/fractions shortcuts.
        source = (HERE / "exact_units.py").read_text()
        for forbidden in ("float(", "import decimal", "from decimal",
                          "import fractions", "from fractions"):
            self.assertNotIn(forbidden, source)
