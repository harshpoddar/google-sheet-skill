"""Small helpers shared by scripts: colors, JSON loading, error printing."""

from __future__ import annotations

import json
import os
import sys
from typing import Any


def die(msg: str, code: int = 1) -> "None":
    sys.stderr.write(msg.rstrip() + "\n")
    sys.exit(code)


def load_json_arg(inline: str | None, file_path: str | None, label: str) -> Any:
    """Load JSON from either an inline string or a file path. Exactly one required."""
    if inline and file_path:
        die(f"ERROR: pass only one of --{label} or --{label}-file, not both.")
    if not inline and not file_path:
        die(f"ERROR: must pass --{label} or --{label}-file.")
    try:
        if inline:
            return json.loads(inline)
        with open(file_path, "r") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        die(f"ERROR: invalid JSON for --{label}: {e}")
    except OSError as e:
        die(f"ERROR: cannot read {file_path}: {e}")


def hex_to_color(hex_str: str) -> dict[str, float]:
    """Convert '#RRGGBB' (or 'RRGGBB') to a Sheets API Color dict."""
    h = hex_str.lstrip("#").strip()
    if len(h) == 3:  # short form
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        die(f"ERROR: invalid hex color: {hex_str!r}")
    try:
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
    except ValueError:
        die(f"ERROR: invalid hex color: {hex_str!r}")
    return {"red": r, "green": g, "blue": b}


def hex_to_color_style(hex_str: str) -> dict[str, Any]:
    """Return a ColorStyle (rgbColor wrapper) for newer Sheets API fields."""
    return {"rgbColor": hex_to_color(hex_str)}


def print_json(obj: Any) -> "None":
    json.dump(obj, sys.stdout, indent=2, sort_keys=False, default=str)
    sys.stdout.write("\n")
