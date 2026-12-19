# exact-unit-converter

**Code Olympics Winter Championship 2026 — Precision lane.**

An exact converter between crypto denominations (ETH, BTC, SOL, and custom
decimal tokens) that never uses floating point. Every amount is held as an
integer count of the chain's smallest unit (wei, satoshi, lamport, or a
custom token's base unit), so conversions are exact by construction — the
classic `0.1 + 0.2` class of error cannot occur, and a 10^100-ether amount
converts digit-for-digit.

Python 3, standard library only. No install step.

## Live demo

**https://isnoop4.github.io/exact-unit-converter/** — an interactive page
that shows the Precision behaviour, not just conversion: exact conversions
(with the integer smallest-unit count) next to a hostile-input panel where
scientific notation, hex, NaN, full-width digits, separators, signs,
sub-smallest precision, and cross-chain requests are refused live with the
same messages the CLI prints. A short terminal-cast of real CLI runs is at
[`docs/demo.mp4`](docs/demo.mp4) (regenerable with
`python3 tools/make_demo_video.py`).

The page runs a JavaScript mirror of the converter
([`docs/converter.js`](docs/converter.js), BigInt arithmetic, no `Number`
math on amounts) because browsers do not run Python. **The Python module is
the reference.** `python3 tools/check_parity.py` runs 47 shared cases
([`tools/parity_cases.json`](tools/parity_cases.json): 19 accepted, 28
rejected) through both implementations and requires identical values and
identical error wording; it needs `node` on PATH, and the Python test suite
below does not depend on it.

## Run

```sh
python3 exact_units.py convert "1.5 ether" wei
# 1500000000000000000

python3 exact_units.py convert "21000 gwei" ether
# 0.000021

python3 exact_units.py convert "1 satoshi" btc
# 0.00000001

python3 exact_units.py convert "1.5 token" base --decimals 6
# 1500000

python3 exact_units.py units   # list every unit and its scale
```

Library use is the same code path as the CLI:

```python
from exact_units import convert, parse_amount

convert("1.5 ether", "wei")                 # "1500000000000000000"
convert("1.5 token", "base", decimals=6)    # "1500000"
parse_amount("21000 gwei").smallest         # 21000000000000 (wei, int)
```

## Test

One command, from a clean checkout:

```sh
python3 -m unittest discover -v
```

61 tests: anchor values for every chain, a named test per hostile-input
shape, rounding-mode behaviour, CLI exit codes, and round-trip properties
(smallest → unit → smallest is the identity for sampled values up to 10^100,
for every unit pair and several custom-decimal scales).

## Units

| Chain    | Units (scale vs smallest)                                        |
|----------|------------------------------------------------------------------|
| Ethereum | wei 10^0, kwei 10^3, mwei 10^6, gwei 10^9, szabo 10^12, finney 10^15, ether 10^18 (aliases: babbage, lovelace, shannon, eth) |
| Bitcoin  | satoshi 10^0, bit 10^2, mbtc 10^5, btc 10^8 (aliases: sat, sats, bitcoin) |
| Solana   | lamport 10^0, sol 10^9 (alias: lamports)                         |
| Custom   | `--decimals N`: base 10^0, token 10^N                            |

Scales follow the defining sources: ethereum.org's ether denominations
(wei = 10^-18 ether, gwei = 10^-9 ether), Bitcoin Core's
`COIN = 100_000_000` satoshis, and Solana's `LAMPORTS_PER_SOL = 1_000_000_000`.
Unit names are case-insensitive.

## Design decisions

- **Exact integer arithmetic in the smallest unit; no floats anywhere.**
  A test mechanically checks the core module constructs no float.
- **Conversion between units of the same chain never rounds**, because the
  exact decimal representation always exists (1 wei = 0.000000000000000001
  ether). Rounding only arises for *input* finer than the smallest unit
  (e.g. `0.5 wei`), which is refused unless the user explicitly picks
  `--round floor|ceil|half-even`.
- **Refused, never guessed:** scientific notation (`1e18`), hex (`0x10`),
  NaN/inf, unicode or full-width digits, thousand separators (`1,000`,
  `1_000`), decimal commas, signs (`+1`, `-1`, `-0`), `.5`, `5.`, multiple
  dots, unknown units, and cross-chain conversion (`1 ether` → satoshi
  fails with a clear message). Each shape has a named test.
- **Accepted and normalised** (unambiguous): leading zeros (`0001.50`),
  surrounding whitespace, a missing space (`1.5eth`), mixed-case units, and
  excess decimal places that are exactly zero (`1.5000000000 gwei`).
- **Output** never uses exponent notation and trims trailing zeros
  (`1.500 ether` → `1.5`, zero → `0`).
- **Absurd inputs are refused:** amounts over 1000 digits and `--decimals`
  outside 0–1000 raise a clean error instead of burning memory.
- **Errors are clean:** the CLI prints `error: ...` to stderr and exits 2;
  no tracebacks for bad input.

## Not handled (stated plainly)

- Negative amounts: refused by design; this converts magnitudes only.
- Fiat prices, exchange rates, and cross-chain conversion: out of scope —
  there is no exact answer, so the tool refuses instead of estimating.
- Unit names beyond the table above (e.g. `doge`, `usdc`): refused; use
  `--decimals N` for any token with a known decimal count.
- Lightning millisatoshis and Solana microlamports (sub-smallest fee
  units): not in the tables.
- Thousands separators in output: never produced.

## AI use

Built during the official Code Olympics window (19–22 Dec 2026) with an AI
coding assistant (Muse). The design decisions above were fixed by the
entrant before coding; the assistant wrote code and tests against them, and
the entrant reviewed the result. The commit history shows the build order:
README skeleton, core converter, CLI, hostile-input tests, round-trip
tests, README, then the live demo page, its parity check, and the
terminal-cast video.
