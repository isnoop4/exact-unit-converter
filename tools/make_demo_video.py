#!/usr/bin/env python3
"""Render docs/demo.mp4: a terminal-cast of real CLI runs.

Every line shown is captured from actually running the commands below in
this repository -- nothing is typed by hand. Rendering needs Pillow and
ffmpeg; neither is needed to use or test the converter itself.

Usage: python3 tools/make_demo_video.py
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMANDS = [
    ["python3", "exact_units.py", "convert", "1.5 ether", "wei"],
    ["python3", "exact_units.py", "convert", "0.1 ether", "wei"],
    ["python3", "exact_units.py", "convert", "1 wei", "ether"],
    ["python3", "exact_units.py", "convert", "1 satoshi", "btc"],
    ["python3", "exact_units.py", "convert", "1e18 wei", "ether"],
    ["python3", "exact_units.py", "convert", "0.5 wei", "ether"],
    ["python3", "exact_units.py", "convert", "1 ether", "satoshi"],
    ["python3", "-m", "unittest", "discover"],
    ["python3", "tools/check_parity.py"],
]
TITLE = "exact-unit-converter — Precision lane: exact, or refused"
WIDTH, HEIGHT, FPS = 1280, 720, 4
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def capture() -> list[tuple[str, str]]:
    """Return (style, line) pairs from real command output."""
    lines: list[tuple[str, str]] = [("title", TITLE), ("blank", "")]
    for cmd in COMMANDS:
        shown = " ".join(f'"{a}"' if " " in a else a for a in cmd)
        lines.append(("cmd", f"$ {shown}"))
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        out = (proc.stdout + proc.stderr).strip().splitlines()
        if cmd[2:3] == ["unittest"]:  # keep the summary, not 61 dots lines
            out = [ln for ln in out if ln.startswith(("Ran ", "OK", "FAILED"))]
        for ln in out:
            style = "err" if ln.startswith("error:") else "out"
            for wrapped in textwrap.wrap(ln, 96) or [""]:
                lines.append((style, wrapped))
        if proc.returncode:
            lines.append(("err", f"(exit {proc.returncode})"))
        lines.append(("blank", ""))
    return lines


def render(lines: list[tuple[str, str]], out_path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype(FONT_PATH, 21)
    title_font = ImageFont.truetype(FONT_PATH, 25)
    colors = {
        "title": (255, 213, 79), "cmd": (129, 212, 250),
        "out": (220, 220, 220), "err": (239, 154, 154), "blank": (0, 0, 0),
    }
    # One frame per revealed line, holding the final frame for 2 seconds.
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(1, len(lines) + 1):
            img = Image.new("RGB", (WIDTH, HEIGHT), (18, 18, 24))
            draw = ImageDraw.Draw(img)
            y = 36
            # Scroll like a terminal: keep the title, show the newest lines
            # that fit under it.
            body = lines[1:i]
            visible = body[-22:]
            draw.text((40, y), lines[0][1], font=title_font,
                      fill=colors["title"])
            y += 44
            for style, text in visible:
                draw.text((40, y), text, font=font, fill=colors[style])
                y += 27
            img.save(Path(tmp) / f"frame{i:04d}.png")
        subprocess.run(
            ["ffmpeg", "-y", "-framerate", str(FPS),
             "-i", str(Path(tmp) / "frame%04d.png"),
             "-vf", f"tpad=stop_mode=clone:stop_duration=2",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
             str(out_path)],
            check=True, capture_output=True,
        )


def main() -> int:
    out_path = ROOT / "docs" / "demo.mp4"
    render(capture(), out_path)
    print(f"wrote {out_path} ({out_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
