"""Exact crypto unit conversion with integer arithmetic only.

Every amount is represented internally as an integer count of the chain's
smallest unit (wei, satoshi, lamport, or a custom token's base unit).
No float is ever constructed, so no conversion can drift.

Unit scales (value of one unit, as a power of ten of the smallest unit):
  - Ethereum: 1 ether = 10**18 wei, 1 gwei = 10**9 wei
    (ethereum.org, "Technical intro to ether": wei is 10**-18 ether,
    gwei is 10**-9 ether).
  - Bitcoin: 1 BTC = 10**8 satoshi (Bitcoin Core defines COIN = 100_000_000
    satoshis).
  - Solana: 1 SOL = 10**9 lamports (LAMPORTS_PER_SOL = 1_000_000_000).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = [
    "Amount",
    "ConversionError",
    "ROUNDING_MODES",
    "UNITS",
    "convert",
    "format_amount",
    "parse_amount",
    "parse_value",
]

ROUNDING_MODES = ("floor", "ceil", "half-even")

# Refuse absurd inputs instead of burning memory on them. 1000 digits is far
# beyond any real balance (the largest chain supplies need < 30 digits).
MAX_DIGITS = 1000
MAX_DECIMALS = 1000


class ConversionError(ValueError):
    """Raised for any input that cannot be converted exactly as asked."""


@dataclass(frozen=True)
class Unit:
    chain: str
    name: str  # canonical name
    exponent: int  # one unit = 10**exponent smallest units


# chain -> {alias: (canonical name, exponent)}
_TABLES: dict[str, dict[str, tuple[str, int]]] = {
    "ethereum": {
        "wei": ("wei", 0),
        "kwei": ("kwei", 3),
        "babbage": ("kwei", 3),
        "mwei": ("mwei", 6),
        "lovelace": ("mwei", 6),
        "gwei": ("gwei", 9),
        "shannon": ("gwei", 9),
        "szabo": ("szabo", 12),
        "finney": ("finney", 15),
        "ether": ("ether", 18),
        "eth": ("ether", 18),
    },
    "bitcoin": {
        "satoshi": ("satoshi", 0),
        "sat": ("satoshi", 0),
        "sats": ("satoshi", 0),
        "bit": ("bit", 2),
        "mbtc": ("mbtc", 5),
        "btc": ("btc", 8),
        "bitcoin": ("btc", 8),
    },
    "solana": {
        "lamport": ("lamport", 0),
        "lamports": ("lamport", 0),
        "sol": ("sol", 9),
    },
}

UNITS: dict[str, Unit] = {}
for _chain, _aliases in _TABLES.items():
    for _alias, (_canonical, _exponent) in _aliases.items():
        UNITS[_alias] = Unit(_chain, _canonical, _exponent)


def _resolve_unit(name: object, decimals: int | None) -> Unit:
    if not isinstance(name, str) or not name.strip():
        raise ConversionError(f"unit must be a non-empty string, got {name!r}")
    key = name.strip().lower()
    if decimals is not None:
        if key == "base":
            return Unit("custom", "base", 0)
        if key == "token":
            return Unit("custom", "token", decimals)
        raise ConversionError(
            f"unknown custom-token unit {name!r}: with --decimals the units "
            "are 'base' (smallest) and 'token'"
        )
    unit = UNITS.get(key)
    if unit is None:
        known = ", ".join(sorted({u.name for u in UNITS.values()}))
        raise ConversionError(f"unknown unit {name!r}; known units: {known}")
    return unit


def _check_decimals(decimals: int | None) -> None:
    if decimals is None:
        return
    if isinstance(decimals, bool) or not isinstance(decimals, int):
        raise ConversionError(f"decimals must be an integer, got {decimals!r}")
    if not 0 <= decimals <= MAX_DECIMALS:
        raise ConversionError(
            f"decimals must be between 0 and {MAX_DECIMALS}, got {decimals}"
        )


def _check_rounding(rounding: str | None) -> None:
    if rounding is not None and rounding not in ROUNDING_MODES:
        raise ConversionError(
            f"rounding must be one of {', '.join(ROUNDING_MODES)}, "
            f"got {rounding!r}"
        )


# A plain unsigned decimal: digits, optionally one dot and more digits.
# ASCII digits only -- [0-9], not \d, so unicode digits never match.
_VALUE_RE = re.compile(r"^([0-9]+)(?:\.([0-9]+))?$")


def parse_value(text: object, unit: Unit, rounding: str | None = None) -> int:
    """Parse a decimal string in `unit` into smallest-unit integer count.

    Raises ConversionError for anything that is not a plain unsigned decimal,
    and for precision finer than the smallest unit unless `rounding` is set.
    """
    _check_rounding(rounding)
    if not isinstance(text, str):
        raise ConversionError(f"amount must be a string, got {type(text).__name__}")
    stripped = text.strip()
    if not stripped:
        raise ConversionError("amount is empty")
    if not stripped.isascii():
        raise ConversionError(
            f"amount {text!r} contains non-ASCII characters; "
            "only plain digits 0-9 and one '.' are accepted"
        )
    if stripped[0] in "+-":
        raise ConversionError(
            f"amount {text!r} has a sign; amounts are unsigned "
            "(negative and explicitly-signed values are refused)"
        )
    match = _VALUE_RE.match(stripped)
    if match is None:
        raise ConversionError(
            f"amount {text!r} is not a plain decimal number; scientific "
            "notation, hex, separators, and forms like '.5' or '5.' are refused"
        )
    whole, fraction = match.group(1), match.group(2) or ""
    if len(whole) + len(fraction) > MAX_DIGITS:
        raise ConversionError(
            f"amount has more than {MAX_DIGITS} digits; refusing absurd input"
        )

    # value in smallest units = digits * 10**exponent / 10**len(fraction)
    digits = int(whole + fraction)
    shift = unit.exponent - len(fraction)
    if shift >= 0:
        return digits * 10**shift

    divisor = 10 ** (-shift)
    quotient, remainder = divmod(digits, divisor)
    if remainder == 0:
        return quotient
    if rounding is None:
        raise ConversionError(
            f"{text!r} {unit.name} is finer than one smallest unit of "
            f"{unit.chain}; refusing to round silently -- "
            "pass --round floor|ceil|half-even to choose"
        )
    if rounding == "floor":
        return quotient
    if rounding == "ceil":
        return quotient + 1
    # half-even: round to nearest, ties to the even neighbour.
    twice = remainder * 2
    if twice > divisor or (twice == divisor and quotient % 2 == 1):
        return quotient + 1
    return quotient


def format_amount(smallest: int, unit: Unit) -> str:
    """Format a smallest-unit integer count as a decimal string in `unit`.

    Never uses exponent notation; trailing fractional zeros are trimmed.
    """
    if isinstance(smallest, bool) or not isinstance(smallest, int):
        raise ConversionError(f"smallest-unit count must be an int, got {smallest!r}")
    if smallest < 0:
        raise ConversionError("smallest-unit count cannot be negative")
    if unit.exponent == 0:
        return str(smallest)
    digits = str(smallest).rjust(unit.exponent + 1, "0")
    whole, fraction = digits[: -unit.exponent], digits[-unit.exponent :]
    fraction = fraction.rstrip("0")
    return whole if not fraction else f"{whole}.{fraction}"


@dataclass(frozen=True)
class Amount:
    """An exact amount: integer count of a chain's smallest unit."""

    chain: str
    smallest: int

    def to(self, unit_name: str, decimals: int | None = None) -> str:
        _check_decimals(decimals)
        unit = _resolve_unit(unit_name, decimals)
        if unit.chain != self.chain:
            raise ConversionError(
                f"cross-chain conversion refused: this amount is on "
                f"{self.chain}, unit {unit_name!r} is on {unit.chain}"
            )
        return format_amount(self.smallest, unit)


# "1.5 ether", "1.5ether", "21000 gwei" -- the unit may touch the number.
_AMOUNT_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z]+)$")


def parse_amount(
    text: object,
    decimals: int | None = None,
    rounding: str | None = None,
) -> Amount:
    """Parse '<number> <unit>' (space optional) into an exact Amount."""
    _check_decimals(decimals)
    _check_rounding(rounding)
    if not isinstance(text, str):
        raise ConversionError(f"amount must be a string, got {type(text).__name__}")
    stripped = text.strip()
    if not stripped:
        raise ConversionError("amount is empty")
    if not stripped.isascii():
        raise ConversionError(
            f"amount {text!r} contains non-ASCII characters; "
            "only plain digits 0-9, one '.', and an ASCII unit name are accepted"
        )
    match = _AMOUNT_RE.match(stripped)
    if match is None:
        # Distinguish the common failure shapes for a useful message.
        if stripped[0] in "+-":
            raise ConversionError(
                f"amount {text!r} has a sign; amounts are unsigned "
                "(negative and explicitly-signed values are refused)"
            )
        raise ConversionError(
            f"amount {text!r} is not '<number> <unit>'; scientific notation, "
            "hex, NaN/inf, separators, and forms like '.5 ether' are refused"
        )
    unit = _resolve_unit(match.group(2), decimals)
    smallest = parse_value(match.group(1), unit, rounding)
    return Amount(unit.chain, smallest)


def convert(
    text: object,
    to_unit: str,
    decimals: int | None = None,
    rounding: str | None = None,
) -> str:
    """Convert '<number> <unit>' to `to_unit`, returning a decimal string.

    With `decimals` set, the units are 'base' and 'token' for a custom token
    whose whole unit is 10**decimals base units.
    """
    amount = parse_amount(text, decimals=decimals, rounding=rounding)
    return amount.to(to_unit, decimals=decimals)


def _unit_listing() -> str:
    lines = []
    for chain, aliases in _TABLES.items():
        seen: dict[str, int] = {}
        for canonical, exponent in aliases.values():
            seen[canonical] = exponent
        parts = ", ".join(
            f"{name} (10^{exp})" for name, exp in sorted(seen.items(), key=lambda kv: kv[1])
        )
        lines.append(f"{chain}: {parts}")
    lines.append("custom (--decimals N): base (10^0), token (10^N)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code; never raises."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        prog="exact_units.py",
        description="Exact crypto unit converter. Integer arithmetic only; "
        "no floats, no silent rounding.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    conv = sub.add_parser("convert", help="convert '<number> <unit>' to another unit")
    conv.add_argument("amount", help="e.g. '1.5 ether', '21000 gwei', '1.5eth'")
    conv.add_argument("to_unit", help="target unit, e.g. wei, btc, lamport, base")
    conv.add_argument(
        "--decimals",
        type=int,
        default=None,
        metavar="N",
        help="custom token mode: units are 'base' and 'token' (1 token = 10^N base)",
    )
    conv.add_argument(
        "--round",
        dest="rounding",
        choices=ROUNDING_MODES,
        default=None,
        help="how to handle input finer than the smallest unit "
        "(default: refuse)",
    )

    sub.add_parser("units", help="list known units and their scales")

    args = parser.parse_args(argv)
    try:
        if args.command == "units":
            print(_unit_listing())
            return 0
        print(
            convert(
                args.amount,
                args.to_unit,
                decimals=args.decimals,
                rounding=args.rounding,
            )
        )
        return 0
    except ConversionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
