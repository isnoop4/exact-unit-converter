# exact-unit-converter

**Code Olympics Winter Championship 2026 — Precision lane.**

An exact converter between crypto denominations (ETH, BTC, SOL, and custom
decimal tokens) that never uses floating point. Every amount is held as an
integer count of the chain's smallest unit (wei, satoshi, lamport, or a
custom token's base unit), so conversions are exact by construction.

## Run

```sh
python3 exact_units.py convert "1.5 ether" wei
# 1500000000000000000
```

## Test

```sh
python3 -m unittest discover -v
```

## Design decisions

- Exact integer arithmetic in the smallest unit; no floats anywhere.
- Input finer than the smallest unit is refused unless the user explicitly
  picks `--round floor|ceil|half-even`. Conversion between units of the same
  chain never rounds, because the exact decimal always exists.
- Scientific notation, hex, NaN/inf, unicode digits, and thousand separators
  are rejected, never guessed.
- Cross-chain conversion (e.g. ether to satoshi) fails with a clear message.
- Output never uses exponent notation; trailing zeros are trimmed.

## AI use

Built during the official Code Olympics window with an AI coding assistant
(Muse). The design decisions above were fixed by the entrant before coding;
the assistant wrote code and tests against them, and the entrant reviewed the
result. All code is Python 3 standard library only.
