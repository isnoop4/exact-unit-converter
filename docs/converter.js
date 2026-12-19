// Exact unit conversion for the live demo, mirroring exact_units.py.
//
// The Python module is the reference implementation. This file exists so the
// demo page can run in a browser; tools/check_parity.py verifies that both
// implementations accept, reject, and word errors identically on a shared
// case list (tools/parity_cases.json).
//
// Amounts are BigInt counts of the smallest unit. No Number arithmetic is
// ever applied to an amount, so nothing can drift through floating point.

"use strict";

const ROUNDING_MODES = ["floor", "ceil", "half-even"];
const MAX_DIGITS = 1000;
const MAX_DECIMALS = 1000;

// chain -> { alias: [canonical name, exponent] }
const TABLES = {
  ethereum: {
    wei: ["wei", 0], kwei: ["kwei", 3], babbage: ["kwei", 3],
    mwei: ["mwei", 6], lovelace: ["mwei", 6], gwei: ["gwei", 9],
    shannon: ["gwei", 9], szabo: ["szabo", 12], finney: ["finney", 15],
    ether: ["ether", 18], eth: ["ether", 18],
  },
  bitcoin: {
    satoshi: ["satoshi", 0], sat: ["satoshi", 0], sats: ["satoshi", 0],
    bit: ["bit", 2], mbtc: ["mbtc", 5], btc: ["btc", 8],
    bitcoin: ["btc", 8],
  },
  solana: {
    lamport: ["lamport", 0], lamports: ["lamport", 0], sol: ["sol", 9],
  },
};

const UNITS = {};
for (const [chain, aliases] of Object.entries(TABLES)) {
  for (const [alias, [name, exponent]] of Object.entries(aliases)) {
    UNITS[alias] = { chain, name, exponent };
  }
}

class ConversionError extends Error {}

// Python repr() of a string, for identical error wording.
function repr(text) {
  return "'" + String(text).replace(/\\/g, "\\\\").replace(/'/g, "\\'") + "'";
}

function checkDecimals(decimals) {
  if (decimals === null || decimals === undefined) return;
  if (!Number.isInteger(decimals)) {
    throw new ConversionError(`decimals must be an integer, got ${decimals}`);
  }
  if (decimals < 0 || decimals > MAX_DECIMALS) {
    throw new ConversionError(
      `decimals must be between 0 and ${MAX_DECIMALS}, got ${decimals}`);
  }
}

function checkRounding(rounding) {
  if (rounding !== null && rounding !== undefined &&
      !ROUNDING_MODES.includes(rounding)) {
    throw new ConversionError(
      `rounding must be one of ${ROUNDING_MODES.join(", ")}, got ${repr(rounding)}`);
  }
}

function resolveUnit(name, decimals) {
  if (typeof name !== "string" || !name.trim()) {
    throw new ConversionError(`unit must be a non-empty string, got ${repr(name)}`);
  }
  const key = name.trim().toLowerCase();
  if (decimals !== null && decimals !== undefined) {
    if (key === "base") return { chain: "custom", name: "base", exponent: 0 };
    if (key === "token") return { chain: "custom", name: "token", exponent: decimals };
    throw new ConversionError(
      `unknown custom-token unit ${repr(name)}: with --decimals the units ` +
      "are 'base' (smallest) and 'token'");
  }
  const unit = UNITS[key];
  if (!unit) {
    const known = [...new Set(Object.values(UNITS).map((u) => u.name))]
      .sort().join(", ");
    throw new ConversionError(`unknown unit ${repr(name)}; known units: ${known}`);
  }
  return unit;
}

const VALUE_RE = /^([0-9]+)(?:\.([0-9]+))?$/;
const AMOUNT_RE = /^([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z]+)$/;

function parseValue(text, unit, rounding) {
  checkRounding(rounding);
  const stripped = text.trim();
  if (!stripped) throw new ConversionError("amount is empty");
  if (/[^\x00-\x7F]/.test(stripped)) {
    throw new ConversionError(
      `amount ${repr(text)} contains non-ASCII characters; ` +
      "only plain digits 0-9 and one '.' are accepted");
  }
  if (stripped[0] === "+" || stripped[0] === "-") {
    throw new ConversionError(
      `amount ${repr(text)} has a sign; amounts are unsigned ` +
      "(negative and explicitly-signed values are refused)");
  }
  const match = VALUE_RE.exec(stripped);
  if (!match) {
    throw new ConversionError(
      `amount ${repr(text)} is not a plain decimal number; scientific ` +
      "notation, hex, separators, and forms like '.5' or '5.' are refused");
  }
  const whole = match[1];
  const fraction = match[2] || "";
  if (whole.length + fraction.length > MAX_DIGITS) {
    throw new ConversionError(
      `amount has more than ${MAX_DIGITS} digits; refusing absurd input`);
  }
  const digits = BigInt(whole + fraction);
  const shift = unit.exponent - fraction.length;
  if (shift >= 0) return digits * 10n ** BigInt(shift);

  const divisor = 10n ** BigInt(-shift);
  const quotient = digits / divisor;
  const remainder = digits % divisor;
  if (remainder === 0n) return quotient;
  if (rounding === null || rounding === undefined) {
    throw new ConversionError(
      `${repr(text)} ${unit.name} is finer than one smallest unit of ` +
      `${unit.chain}; refusing to round silently -- ` +
      "pass --round floor|ceil|half-even to choose");
  }
  if (rounding === "floor") return quotient;
  if (rounding === "ceil") return quotient + 1n;
  const twice = remainder * 2n;
  if (twice > divisor || (twice === divisor && quotient % 2n === 1n)) {
    return quotient + 1n;
  }
  return quotient;
}

function formatAmount(smallest, unit) {
  if (smallest < 0n) {
    throw new ConversionError("smallest-unit count cannot be negative");
  }
  if (unit.exponent === 0) return smallest.toString();
  const digits = smallest.toString().padStart(unit.exponent + 1, "0");
  const whole = digits.slice(0, -unit.exponent);
  const fraction = digits.slice(-unit.exponent).replace(/0+$/, "");
  return fraction ? `${whole}.${fraction}` : whole;
}

function parseAmount(text, decimals, rounding) {
  checkDecimals(decimals);
  checkRounding(rounding);
  if (typeof text !== "string") {
    throw new ConversionError(`amount must be a string, got ${typeof text}`);
  }
  const stripped = text.trim();
  if (!stripped) throw new ConversionError("amount is empty");
  if (/[^\x00-\x7F]/.test(stripped)) {
    throw new ConversionError(
      `amount ${repr(text)} contains non-ASCII characters; ` +
      "only plain digits 0-9, one '.', and an ASCII unit name are accepted");
  }
  const match = AMOUNT_RE.exec(stripped);
  if (!match) {
    if (stripped[0] === "+" || stripped[0] === "-") {
      throw new ConversionError(
        `amount ${repr(text)} has a sign; amounts are unsigned ` +
        "(negative and explicitly-signed values are refused)");
    }
    throw new ConversionError(
      `amount ${repr(text)} is not '<number> <unit>'; scientific notation, ` +
      "hex, NaN/inf, separators, and forms like '.5 ether' are refused");
  }
  const unit = resolveUnit(match[2], decimals);
  const smallest = parseValue(match[1], unit, rounding);
  return { chain: unit.chain, smallest };
}

// convertExact("1.5 ether", "wei") -> { ok: true, value: "1500...", smallest: "1500...", chain: "ethereum" }
// convertExact("1e18 wei", "ether") -> { ok: false, error: "amount '1e18 wei' is not ..." }
function convertExact(text, toUnit, options) {
  const opts = options || {};
  const decimals = opts.decimals === undefined ? null : opts.decimals;
  const rounding = opts.rounding === undefined ? null : opts.rounding;
  try {
    const amount = parseAmount(text, decimals, rounding);
    checkDecimals(decimals);
    const unit = resolveUnit(toUnit, decimals);
    if (unit.chain !== amount.chain) {
      throw new ConversionError(
        `cross-chain conversion refused: this amount is on ` +
        `${amount.chain}, unit ${repr(toUnit)} is on ${unit.chain}`);
    }
    return {
      ok: true,
      value: formatAmount(amount.smallest, unit),
      smallest: amount.smallest.toString(),
      chain: amount.chain,
    };
  } catch (err) {
    if (err instanceof ConversionError) return { ok: false, error: err.message };
    throw err;
  }
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { convertExact, ConversionError };
}
