#!/usr/bin/env python3
"""Parity check: Python reference vs the demo page's JavaScript mirror.

exact_units.py is the reference implementation. docs/converter.js mirrors it
so the live demo can run in a browser. This script runs every case in
tools/parity_cases.json through both and requires identical outcomes:
accepted with the same value, or rejected with the same error message.

Needs node on PATH for the JavaScript side; the Python test suite
(python3 -m unittest discover -v) does not depend on this script.

Usage: python3 tools/check_parity.py
Exit code 0 when all cases agree, 1 on any mismatch.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from exact_units import ConversionError, convert  # noqa: E402

NODE_RUNNER = """
const { convertExact } = require(process.argv[1]);
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
const results = cases.map((c) => {
  const out = convertExact(c.input, c.to,
    { decimals: c.decimals ?? null, rounding: c.rounding ?? null });
  return out.ok ? { ok: true, value: out.value }
                : { ok: false, error: out.error };
});
process.stdout.write(JSON.stringify(results));
"""


def python_results(cases: list[dict]) -> list[dict]:
    results = []
    for case in cases:
        try:
            value = convert(
                case["input"],
                case["to"],
                decimals=case.get("decimals"),
                rounding=case.get("rounding"),
            )
            results.append({"ok": True, "value": value})
        except ConversionError as exc:
            results.append({"ok": False, "error": str(exc)})
    return results


def javascript_results(cases: list[dict]) -> list[dict]:
    proc = subprocess.run(
        ["node", "-e", NODE_RUNNER, str(ROOT / "docs" / "converter.js")],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"node failed:\n{proc.stderr}")
    return json.loads(proc.stdout)


def main() -> int:
    cases = json.loads((ROOT / "tools" / "parity_cases.json").read_text())["cases"]
    expected = python_results(cases)
    actual = javascript_results(cases)
    mismatches = 0
    for case, py, js in zip(cases, expected, actual):
        if py != js:
            mismatches += 1
            print(f"MISMATCH {case!r}\n  python: {py}\n  js:     {js}")
    accepted = sum(1 for r in expected if r["ok"])
    print(
        f"{len(cases)} cases: {accepted} accepted, "
        f"{len(cases) - accepted} rejected, {mismatches} mismatches"
    )
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
