#!/usr/bin/env python3
"""KnotTension - macrame row counter, cord calculator and knot reference.

One file, standard library only, Python 3.9+.

    python3 knottension.py                 # home screen
    python3 knottension.py new blanket --rows 40
    python3 knottension.py row blanket --add 1
    python3 knottension.py cord blanket -k square-knot -l 1.5m -c 8
    python3 knottension.py knots square-knot

Projects live in knottension_data.json next to this script and are written
atomically (temp file + os.replace) so an interrupted run cannot truncate them.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import textwrap
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from difflib import get_close_matches
from pathlib import Path
from typing import Any, Sequence

VERSION = "1.0.0"
SCHEMA_VERSION = 1
DATA_FILENAME = "knottension_data.json"
MAX_LINE = 80
MOUNT_ALLOWANCE_CM = 30.0
NAME_LIMIT = 30

EXIT_OK = 0
EXIT_INPUT = 2
EXIT_STORE = 3

# ---------------------------------------------------------------------------
# Committed design tokens (calm-precise, terminal dark, one accent).
# Every screen consumes these; no other colour is introduced.
# ---------------------------------------------------------------------------
THEME = {
    "name": "calm-precise",
    "accent_oklch": "oklch(0.58 0.12 50)",
    "accent_hex": "#b26232",
    "surface": "terminal dark",
    "type": "system monospace",
    "density": "compact",
    "rule_char": "\u2500",  # box-drawing separator, the only chrome we use
}

_ACCENT_ANSI = "\033[38;2;178;98;50m"  # #b26232 as truecolor
_BOLD_ANSI = "\033[1m"
_DIM_ANSI = "\033[2m"
_RESET_ANSI = "\033[0m"

_color_enabled = False


class InputError(Exception):
    """Bad user input -> exit code 2."""


class StoreError(Exception):
    """Store unreadable or written by a newer schema -> exit code 3."""


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------
def set_color(enabled: bool) -> None:
    global _color_enabled
    _color_enabled = enabled


def color_available(stream: Any) -> bool:
    """Colour only on a TTY, and never when NO_COLOR is set."""
    if os.environ.get("NO_COLOR"):
        return False
    return bool(getattr(stream, "isatty", lambda: False)())


def accent(text: str) -> str:
    """Primary status only - never the sole carrier of meaning."""
    return f"{_ACCENT_ANSI}{text}{_RESET_ANSI}" if _color_enabled else text


def bold(text: str) -> str:
    return f"{_BOLD_ANSI}{text}{_RESET_ANSI}" if _color_enabled else text


def dim(text: str) -> str:
    return f"{_DIM_ANSI}{text}{_RESET_ANSI}" if _color_enabled else text


def rule(width: int = 72) -> str:
    return THEME["rule_char"] * width


def clip(text: str, width: int) -> str:
    if width <= 0:
        return ""
    return text if len(text) <= width else text[: width - 1] + "\u2026"


def pad(text: str, width: int, align: str = "left") -> str:
    text = clip(text, width)
    return text.ljust(width) if align == "left" else text.rjust(width)


def wrap(text: str, width: int = MAX_LINE - 2) -> list[str]:
    return textwrap.wrap(text, width=width) or [""]


def table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    widths: Sequence[int],
    aligns: Sequence[str] | None = None,
) -> list[str]:
    """One aligned table with a box-drawing rule under the header."""
    aligns = list(aligns or ["left"] * len(widths))
    header_line = "  ".join(
        pad(head, width, a) for head, width, a in zip(headers, widths, aligns)
    )
    out = [header_line, rule(len(header_line))]
    for row in rows:
        out.append(
            "  ".join(
                pad(cell, width, a) for cell, width, a in zip(row, widths, aligns)
            )
        )
    return out


def field_lines(pairs: Sequence[tuple[str, str]], label_width: int = 16) -> list[str]:
    lines: list[str] = []
    for label, value in pairs:
        chunks = wrap(value, MAX_LINE - label_width - 2)
        lines.append(f" {label:<{label_width}}{chunks[0]}")
        for extra in chunks[1:]:
            lines.append(f" {'':<{label_width}}{extra}")
    return lines


# ---------------------------------------------------------------------------
# Built-in knot library (read-only, never written to the store)
# ---------------------------------------------------------------------------
KNOT_LIBRARY: list[dict[str, Any]] = [
    {
        "id": "square-knot",
        "name": "Square Knot",
        "category": "flat",
        "take_up_factor": 4.0,
        "tension_kg_min": 1.5,
        "tension_kg_max": 2.5,
        "tension_note": "Pull each pair away from the core, never up, so the knot stays square and flat.",
        "how_to_tension": "Hang a 1 kg weight on the core cord, tie, then check the knot sits square before adding 0.5 kg.",
    },
    {
        "id": "alternating-square",
        "name": "Alternating Square",
        "category": "flat",
        "take_up_factor": 4.4,
        "tension_kg_min": 1.5,
        "tension_kg_max": 2.5,
        "tension_note": "Every other row shares cords - matching tension row to row keeps the panel from skewing.",
        "how_to_tension": "Tie one row, measure both outer edges against a straight edge, then match that tension on the next row.",
    },
    {
        "id": "double-half-hitch",
        "name": "Double Half Hitch",
        "category": "hitches",
        "take_up_factor": 3.6,
        "tension_kg_min": 2.0,
        "tension_kg_max": 3.0,
        "tension_note": "Lock each hitch firmly against the previous one with a straight downward pull.",
        "how_to_tension": "Hold the filler cord taut at about 2.5 kg and slide the hitch closed instead of yanking it down.",
    },
    {
        "id": "clove-hitch",
        "name": "Clove Hitch",
        "category": "hitches",
        "take_up_factor": 3.2,
        "tension_kg_min": 1.5,
        "tension_kg_max": 2.2,
        "tension_note": "Both loops must cross the same way or the hitch walks along the filler cord.",
        "how_to_tension": "Snug the first loop at 1.5 kg, then the second at the same load so the crossing sits level.",
    },
    {
        "id": "spiral-stitch",
        "name": "Spiral Stitch",
        "category": "spiral",
        "take_up_factor": 4.2,
        "tension_kg_min": 1.2,
        "tension_kg_max": 2.0,
        "tension_note": "Keep the same cord on top for every knot or the spiral reverses halfway down.",
        "how_to_tension": "Tie three knots, roll the twist between your palms, and ease off 0.3 kg if the spiral flattens.",
    },
    {
        "id": "larks-head",
        "name": "Lark's Head",
        "category": "mounting",
        "take_up_factor": 2.5,
        "tension_kg_min": 0.5,
        "tension_kg_max": 1.0,
        "tension_note": "Mounting tension only - snug enough to hold, never tight enough to deform the dowel.",
        "how_to_tension": "Pull both tails evenly at 0.5 kg; if the dowel starts to bow, spread the mounts wider.",
    },
    {
        "id": "overhand-knot",
        "name": "Overhand Knot",
        "category": "stopper",
        "take_up_factor": 1.4,
        "tension_kg_min": 0.8,
        "tension_kg_max": 1.5,
        "tension_note": "A stopper only - tighten to about 1 kg so it still comes undone at the end of a project.",
        "how_to_tension": "Pull to 1 kg, then test with a fingernail; if you cannot slip it loose, you over-tightened.",
    },
    {
        "id": "figure-eight-knot",
        "name": "Figure-Eight Knot",
        "category": "stopper",
        "take_up_factor": 1.6,
        "tension_kg_min": 1.0,
        "tension_kg_max": 1.8,
        "tension_note": "Leaves a rounder, softer stopper than an overhand knot at the same tension.",
        "how_to_tension": "Dress the knot so the two loops sit side by side, then pull to 1.2 kg and check it stays dressed.",
    },
    {
        "id": "gathering-knot",
        "name": "Gathering Knot",
        "category": "gathering",
        "take_up_factor": 5.0,
        "tension_kg_min": 2.5,
        "tension_kg_max": 3.5,
        "tension_note": "Wrap firmly - wraps that are too loose gap open once the fringe pulls on them.",
        "how_to_tension": "Wrap at 3 kg, keep each loop touching the last, and tuck the tail under the whole bundle.",
    },
    {
        "id": "berry-knot",
        "name": "Berry Knot",
        "category": "texture",
        "take_up_factor": 4.6,
        "tension_kg_min": 2.0,
        "tension_kg_max": 3.0,
        "tension_note": "Push the core up before the final pull so the berry stays plump instead of collapsing.",
        "how_to_tension": "Pinch the berry at its base and pull both tails at 2 kg; stop the moment the shape rounds.",
    },
    {
        "id": "barrel-knot",
        "name": "Barrel Knot",
        "category": "texture",
        "take_up_factor": 4.5,
        "tension_kg_min": 2.2,
        "tension_kg_max": 3.2,
        "tension_note": "Even, stacking tension - one loose wrap in a barrel shows immediately.",
        "how_to_tension": "Tie the stack, then slide the whole barrel up the core at 2.5 kg to close the gaps evenly.",
    },
    {
        "id": "chain-sinnet",
        "name": "Chain Sinnet",
        "category": "sinnet",
        "take_up_factor": 5.2,
        "tension_kg_min": 1.8,
        "tension_kg_max": 2.8,
        "tension_note": "Tighter than a flat knot - loose loops slip open under a plant hanger's load.",
        "how_to_tension": "Hang the work from its mount and pull each loop to 2 kg; load the finished chain with 2 kg to test it.",
    },
    {
        "id": "crown-sinnet",
        "name": "Crown Sinnet",
        "category": "sinnet",
        "take_up_factor": 4.8,
        "tension_kg_min": 2.0,
        "tension_kg_max": 3.0,
        "tension_note": "A round sinnet needs the same tension on all four cords; roll it between your palms to check.",
        "how_to_tension": "Tie four rounds, roll the sinnet; if one side bulges, add 0.3 kg to the slack cord and retie.",
    },
]


def knot_by_id(knot_id: str) -> dict[str, Any] | None:
    return next((knot for knot in KNOT_LIBRARY if knot["id"] == knot_id), None)


def knot_tension_range(knot: dict[str, Any]) -> str:
    """Always one decimal: 2.0-3.0 kg, never 2-3 kg."""
    return f"{float(knot['tension_kg_min']):.1f}-{float(knot['tension_kg_max']):.1f} kg"


# ---------------------------------------------------------------------------
# Metric parsing and validation (F5)
# ---------------------------------------------------------------------------
_LENGTH_RE = re.compile(r"^\s*([+-]?\d+(?:[.,]\d+)?)\s*(cm|m)?\s*$", re.IGNORECASE)
_WHOLE_RE = re.compile(r"^\d+$")
_DECIMAL_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")


def parse_length_cm(raw: str) -> float:
    """Accept 150, 150cm and 1.5m; return the length normalised to cm."""
    text = str(raw).strip().replace(" ", "").replace(",", ".")
    lowered = text.lower()
    unit = "cm"
    if lowered.endswith("cm"):
        number_text, unit = text[:-2], "cm"
    elif lowered.endswith("m"):
        number_text, unit = text[:-1], "m"
    else:
        number_text = text
    match = _LENGTH_RE.match(number_text)
    if not match:
        raise InputError(
            f"Length must be a number like 150, 150cm or 1.5m - got {str(raw)!r}"
        )
    value = float(match.group(1))
    if value <= 0:
        raise InputError("Cord length must be greater than 0")
    length_cm = value * 100 if unit == "m" else value
    if length_cm > 10000:
        raise InputError("Cord length must be 100 m or less")
    return length_cm


def parse_whole_number(raw: str, label: str) -> int:
    """Whole numbers of 1 or more - rejects 0, 3.5 and words."""
    text = str(raw).strip()
    if not _WHOLE_RE.match(text) or int(text) < 1:
        raise InputError(f"{label} must be a whole number of 1 or more - got {str(raw)!r}")
    return int(text)


def parse_decimal(
    raw: str, label: str, minimum: float, maximum: float
) -> float:
    text = str(raw).strip().replace(",", ".")
    if not _DECIMAL_RE.match(text):
        raise InputError(
            f"{label} must be a number between {minimum:g} and {maximum:g} - got {str(raw)!r}"
        )
    value = float(text)
    if value < minimum or value > maximum:
        raise InputError(f"{label} must be a number between {minimum:g} and {maximum:g}")
    return value


def parse_target_rows(raw: str) -> int:
    return parse_whole_number(raw, "Target rows")


def parse_cord_count(raw: str) -> int:
    return parse_whole_number(raw, "Cord count")


def format_cm(value: float) -> str:
    """150.0 -> '150', 630.4 -> '630.4'."""
    number = round(value, 1)
    return f"{number:g}"


def format_m(total_cm: float) -> str:
    return f"{total_cm / 100:.1f} m"


def format_factor(value: float) -> str:
    """4 -> '4.0', 3.6 -> '3.6' - a take-up factor always shows one decimal."""
    return f"{float(value):.1f}"


# ---------------------------------------------------------------------------
# Local JSON store (F4): schema_version, atomic save, corruption recovery
# ---------------------------------------------------------------------------
@dataclass
class Store:
    """The single knottension_data.json file and its projects."""

    path: Path
    projects: list[dict[str, Any]] = field(default_factory=list)
    warning: str | None = None


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def default_data_path() -> Path:
    override = os.environ.get("KNOTTENSION_DATA")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent / DATA_FILENAME


def normalize_project(raw: dict[str, Any]) -> dict[str, Any]:
    """Fill in every field so a hand-edited file cannot crash a screen."""
    name = str(raw.get("name") or raw.get("id") or "untitled").strip() or "untitled"
    project_id = str(raw.get("id") or slugify(name))
    created = str(raw.get("created_at") or now_iso())
    rows_done = raw.get("rows_done")
    rows_done = rows_done if isinstance(rows_done, int) and rows_done >= 0 else 0
    target = raw.get("target_rows")
    target = target if isinstance(target, int) and target >= 1 else None
    cord_plan = raw.get("cord_plan")
    cord_plan = cord_plan if isinstance(cord_plan, dict) else None
    return {
        "id": project_id,
        "name": name,
        "created_at": created,
        "updated_at": str(raw.get("updated_at") or created),
        "rows_done": rows_done,
        "target_rows": target,
        "cord_plan": cord_plan,
        "notes": str(raw.get("notes") or ""),
    }


def _quarantine(path: Path, reason: str) -> Store:
    """Move a damaged file aside and carry on with an empty project list."""
    backup = Path(str(path) + ".bak")
    try:
        os.replace(path, backup)
    except OSError as exc:
        raise StoreError(f"Could not move the damaged {path.name} aside: {exc.strerror}") from exc
    warning = (
        f"{path.name} could not be read ({reason}). "
        f"Moved it to {backup.name} and started with an empty project list."
    )
    return Store(path=path, projects=[], warning=warning)


def _read_schema_version(data: dict[str, Any]) -> int | None:
    version = data.get("schema_version")
    if isinstance(version, bool):
        return None
    if isinstance(version, int):
        return version
    if isinstance(version, str) and version.strip().isdigit():
        return int(version.strip())
    return None


def load_store(path: Path) -> Store:
    if not path.exists():
        return Store(path=path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise StoreError(f"Could not read {path.name}: {exc.strerror}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return _quarantine(path, "it is not valid JSON")
    if not isinstance(data, dict):
        return _quarantine(path, "the top level is not a JSON object")
    version = _read_schema_version(data)
    if version is not None and version > SCHEMA_VERSION:
        raise StoreError(
            f"{path.name} was written by a newer KnotTension (schema {version}); "
            f"this build reads schema {SCHEMA_VERSION}. Upgrade KnotTension."
        )
    projects = data.get("projects", [])
    if not isinstance(projects, list) or any(not isinstance(p, dict) for p in projects):
        return _quarantine(path, "the projects list is malformed")
    return Store(path=path, projects=[normalize_project(p) for p in projects])


def save_store(store: Store) -> None:
    """Write via a temp file in the same directory, then os.replace."""
    payload = {
        "schema_version": SCHEMA_VERSION,
        "units": "metric",
        "saved_at": now_iso(),
        "projects": store.projects,
    }
    directory = store.path.parent
    tmp_path: str | None = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(directory),
            prefix=".knottension-",
            suffix=".tmp",
            delete=False,
        )
        tmp_path = handle.name
        with handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, store.path)
        tmp_path = None
    except OSError as exc:
        raise StoreError(f"Could not save {store.path.name}: {exc.strerror}") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Project helpers
# ---------------------------------------------------------------------------
def slugify(name: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug or "project"


def clean_project_name(raw: str) -> str:
    name = " ".join(str(raw).split())
    if not name:
        raise InputError("Project name must not be empty")
    if any(ord(char) < 32 for char in name):
        raise InputError("Project name must not contain control characters")
    if len(name) > NAME_LIMIT:
        raise InputError(f"Project name must be {NAME_LIMIT} characters or fewer")
    return name


def new_project(name: str, target_rows: int | None = None) -> dict[str, Any]:
    stamp = now_iso()
    return {
        "id": slugify(name),
        "name": name,
        "created_at": stamp,
        "updated_at": stamp,
        "rows_done": 0,
        "target_rows": target_rows,
        "cord_plan": None,
        "notes": "",
    }


def find_project(store: Store, needle: str) -> dict[str, Any] | None:
    wanted = str(needle).strip().lower()
    wanted_slug = slugify(wanted)
    for project in store.projects:
        if project["id"].lower() == wanted or project["name"].lower() == wanted:
            return project
        if project["id"].lower() == wanted_slug:
            return project
    return None


def require_project(store: Store, needle: str) -> dict[str, Any]:
    project = find_project(store, needle)
    if project is not None:
        return project
    names = [p["name"] for p in store.projects]
    if names:
        close = get_close_matches(str(needle).strip(), names, n=3, cutoff=0.4)
        if close:
            listed = ", ".join(close)
            raise InputError(f"No project named '{needle}'. Closest: {listed}")
    raise InputError(
        f"No project named '{needle}'. Create it with: {ex('new', needle, '--rows', '40')}"
    )


def add_rows(project: dict[str, Any], count: int) -> int:
    project["rows_done"] = project["rows_done"] + count
    project["updated_at"] = now_iso()
    return project["rows_done"]


def undo_rows(project: dict[str, Any], count: int = 1) -> int:
    """Remove up to count rows, never below zero; returns how many were removed."""
    removed = min(count, project["rows_done"])
    project["rows_done"] -= removed
    project["updated_at"] = now_iso()
    return removed


def progress_line(project: dict[str, Any]) -> str:
    done = project["rows_done"]
    target = project["target_rows"]
    if not target:
        return f"{done} rows (no target set)"
    percent = min(100, int(done * 100 / target + 0.5))
    line = f"{done}/{target} ({percent}%)"
    if done > target:
        line += f" over target by {done - target}"
    return line


def progress_bar(done: int, target: int | None, width: int = 30) -> str:
    if not target:
        return ""
    filled = min(width, int(done * width / target + 0.5))
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def is_complete(project: dict[str, Any]) -> bool:
    target = project["target_rows"]
    return bool(target) and project["rows_done"] >= target


def cord_total_label(project: dict[str, Any]) -> str:
    plan = project["cord_plan"] or {}
    total = plan.get("total_cm")
    if not isinstance(total, (int, float)):
        return "-"
    return format_m(float(total))


# ---------------------------------------------------------------------------
# Cord length maths (F2, D4)
# ---------------------------------------------------------------------------
def calculate_cord_plan(
    knot: dict[str, Any],
    length_cm: float,
    cord_count: int,
    diameter_mm: float,
    factor_override: float | None = None,
) -> dict[str, Any]:
    """per_cord_cm = round(factor * finished_length_cm + 30 cm mounting allowance)."""
    factor = float(factor_override if factor_override is not None else knot["take_up_factor"])
    per_cord_cm = int(round(factor * length_cm + MOUNT_ALLOWANCE_CM))
    total_cm = per_cord_cm * cord_count
    return {
        "knot_id": knot["id"],
        "knot_name": knot["name"],
        "take_up_factor": factor,
        "finished_length_cm": length_cm,
        "cord_count": cord_count,
        "cord_diameter_mm": diameter_mm,
        "per_cord_cm": per_cord_cm,
        "total_cm": total_cm,
        "computed_at": now_iso(),
    }


def wastage_note(per_cord_cm: int, cord_count: int, diameter_mm: float) -> str:
    spare_count = cord_count + 1
    spare_total = format_m(per_cord_cm * spare_count)
    return (
        f"Cut one spare cord ({spare_count} in total, {spare_total} of "
        f"{diameter_mm:g} mm cord) so a short tail or a frayed end never stops the project."
    )


# ---------------------------------------------------------------------------
# Screen renderers
# ---------------------------------------------------------------------------
def banner() -> list[str]:
    heading = f"KnotTension {VERSION}  row counter \u00b7 cord calculator \u00b7 knot reference"
    return [bold(heading), rule(min(len(heading), 72))]


def render_home(store: Store) -> list[str]:
    lines = banner()
    lines.append("")
    if not store.projects:
        lines.append("No projects yet. KnotTension counts rows, plans cord and explains knots.")
        lines.append(f"  1. {ex('new', 'blanket', '--rows', '40')}")
        lines.append(f"  2. {ex('row', 'blanket', '--add', '1')}")
        lines.append(f"  3. {ex('cord', 'blanket', '-k', 'square-knot', '-l', '1.5m', '-c', '8')}")
        return lines
    rows = [
        [
            str(index),
            project["name"],
            progress_line(project) if project["target_rows"] else f"{project['rows_done']} rows",
            str(project["target_rows"]) if project["target_rows"] else "-",
            cord_total_label(project),
        ]
        for index, project in enumerate(store.projects, start=1)
    ]
    lines.extend(
        table(
            ["IDX", "PROJECT", "PROGRESS", "TARGET", "CORD"],
            rows,
            [3, 30, 14, 6, 9],
            ["right", "left", "left", "right", "right"],
        )
    )
    lines.append("")
    first = store.projects[0]
    if not first["target_rows"]:
        lines.append(f"Next: {ex('row', first['name'], '--target', '40')}")
    elif not first["cord_plan"]:
        lines.append(f"Next: {ex('open', first['name'])}")
    else:
        lines.append(f"Next: {ex('row', first['name'], '--add', '1')}")
    return lines


def render_projects(store: Store) -> list[str]:
    if not store.projects:
        return [
            "No projects yet.",
            f"Start one with: {ex('new', 'blanket', '--rows', '40')}",
        ]
    rows = [
        [
            str(index),
            project["name"],
            str(project["rows_done"]),
            str(project["target_rows"]) if project["target_rows"] else "-",
            cord_total_label(project),
        ]
        for index, project in enumerate(store.projects, start=1)
    ]
    lines = table(
        ["IDX", "PROJECT", "ROWS", "TARGET", "CORD"],
        rows,
        [3, 30, 5, 6, 9],
        ["right", "left", "right", "right", "right"],
    )
    lines.append("")
    lines.append(f"Next: {ex('open', store.projects[0]['name'])}")
    return lines


def render_row_block(project: dict[str, Any]) -> list[str]:
    """The compact block redrawn after every keypress in interactive mode."""
    lines = [f" {bold(project['name'])}  {accent(progress_line(project))}"]
    if project["target_rows"]:
        lines.append(" " + progress_bar(project["rows_done"], project["target_rows"]))
        if is_complete(project):
            lines.append(
                " " + accent(f"Pattern complete - {project['rows_done']}/{project['target_rows']}")
            )
    else:
        lines.append(" " + dim("No target set - add one with --target N"))
    return lines


def render_cord_block(project: dict[str, Any]) -> list[str]:
    plan = project["cord_plan"]
    if not plan:
        example = ex("cord", project["name"], "-k", "square-knot", "-l", "1.5m", "-c", "8")
        lines = [" Cord plan       No cord plan yet"]
        lines.extend(command_hint(" Work it out:    ", example))
        return lines
    factor = float(plan.get("take_up_factor", 0))
    length_cm = float(plan.get("finished_length_cm", 0))
    per_cord = plan.get("per_cord_cm", 0)
    total = float(plan.get("total_cm", 0))
    counts = plan.get("cord_count", 0)
    diameter = plan.get("cord_diameter_mm", 0)
    formula = f"{format_factor(factor)} x {format_cm(length_cm)} cm + {MOUNT_ALLOWANCE_CM:g} cm mounting allowance"
    return field_lines(
        [
            ("Cord knot", str(plan.get("knot_name") or plan.get("knot_id"))),
            ("Take-up factor", format_factor(factor)),
            ("Finished length", f"{format_cm(length_cm)} cm"),
            ("Cords", f"{counts} at {diameter:g} mm"),
            ("Per cord", f"{per_cord} cm  ({formula})"),
            ("Total cord", f"{format_cm(total)} cm  ({format_m(total)})"),
        ]
    )


def render_project(project: dict[str, Any]) -> list[str]:
    target = project["target_rows"]
    rows_value = progress_line(project)
    if is_complete(project):
        rows_value += f"  - Pattern complete - {project['rows_done']}/{target}"
    pairs: list[tuple[str, str]] = [("Rows", rows_value)]
    if target:
        pairs.append(("Bar", progress_bar(project["rows_done"], target)))
    else:
        pairs.append(("Target", "none yet - set one with the row --target command below"))
    pairs.append(("Started", project["created_at"].replace("T", " ")))
    pairs.append(("Updated", project["updated_at"].replace("T", " ")))
    lines = [bold(project["name"]), rule(72)]
    lines.extend(field_lines(pairs))
    lines.append(rule(72))
    lines.extend(render_cord_block(project))
    lines.append(rule(72))
    lines.extend(command_hint(" Next: ", ex("row", project["name"], "--add", "1")))
    lines.extend(
        command_hint(
            "       ",
            ex("cord", project["name"], "-k", "square-knot", "-l", "1.5m", "-c", "8"),
        )
    )
    return lines


def render_cord_receipt(
    project: dict[str, Any], plan: dict[str, Any], length_input: str
) -> list[str]:
    lines = [bold(f"Cord plan saved to '{project['name']}'"), rule(72)]
    lines.extend(
        field_lines(
            [
                ("Knot", f"{plan['knot_name']} ({plan['knot_id']})"),
                ("Take-up factor", format_factor(plan['take_up_factor'])),
                ("Length in", f"{length_input} -> {format_cm(plan['finished_length_cm'])} cm"),
                ("Finished length", f"{format_cm(plan['finished_length_cm'])} cm"),
                ("Cords", str(plan["cord_count"])),
                ("Diameter", f"{plan['cord_diameter_mm']:g} mm"),
            ]
        )
    )
    lines.append(rule(72))
    lines.extend(
        field_lines(
            [
                ("Per cord", f"{plan['per_cord_cm']} cm"),
                ("Total", f"{plan['total_cm']} cm  ({format_m(float(plan['total_cm']))})"),
                (
                    "Formula",
                    f"{format_factor(plan['take_up_factor'])} x {format_cm(plan['finished_length_cm'])} cm"
                    f" + {MOUNT_ALLOWANCE_CM:g} cm mounting allowance",
                ),
                (
                    "Wastage",
                    wastage_note(
                        plan["per_cord_cm"], plan["cord_count"], plan["cord_diameter_mm"]
                    ),
                ),
            ]
        )
    )
    lines.append(rule(72))
    lines.append(f" Next: {ex('open', project['name'])}")
    return lines


def render_knot_table(knots: Sequence[dict[str, Any]]) -> list[str]:
    rows = [
        [
            knot["id"],
            knot["name"],
            knot["category"],
            format_factor(knot["take_up_factor"]),
            knot_tension_range(knot),
        ]
        for knot in knots
    ]
    return table(
        ["ID", "NAME", "CATEGORY", "TAKE-UP", "TENSION"],
        rows,
        [20, 19, 13, 7, 12],
        ["left", "left", "left", "right", "right"],
    )


def render_knot_detail(knot: dict[str, Any]) -> list[str]:
    lines = [bold(f"{knot['name']} ({knot['id']})"), rule(72)]
    lines.extend(
        field_lines(
            [
                ("Category", knot["category"]),
                ("Take-up factor", f"{format_factor(knot['take_up_factor'])}  (finished length x factor + 30 cm)"),
                ("Tension range", knot_tension_range(knot)),
                ("Tension note", knot["tension_note"]),
                ("How to tension", knot["how_to_tension"]),
            ]
        )
    )
    lines.append(rule(72))
    lines.append(" Plan cord with:")
    lines.append("   " + ex("cord", "<project>", "-k", knot["id"], "-l", "1.5m", "-c", "8"))
    return lines


# ---------------------------------------------------------------------------
# Program name + copy-pasteable examples
# ---------------------------------------------------------------------------
_prog_cache: str | None = None


def short_name() -> str:
    """The bare command name, used in argparse's usage block."""
    base = os.path.basename(sys.argv[0]) if sys.argv else ""
    if not base or base.startswith("python") or base in {"-c", "unittest", "pytest"}:
        return "kt"
    return base


def program_name() -> str:
    """How the user invoked us: `kt` when installed, else `python3 knottension.py`."""
    global _prog_cache
    if _prog_cache is not None:
        return _prog_cache
    base = short_name()
    _prog_cache = f"python3 {base}" if base.endswith(".py") else base
    return _prog_cache


def set_program_name(name: str) -> None:
    global _prog_cache
    _prog_cache = name


def quote_argument(part: str) -> str:
    """Quote a value that contains a space so examples stay copy-pasteable."""
    text = str(part)
    return f'"{text}"' if any(char.isspace() for char in text) else text


def ex(*parts: str) -> str:
    """A runnable example command."""
    return " ".join([program_name(), *[quote_argument(part) for part in parts]])


def command_hint(prefix: str, command: str) -> list[str]:
    """A command line that never exceeds 80 columns, wrapped at spaces."""
    chunks = textwrap.wrap(command, width=max(20, MAX_LINE - len(prefix))) or [command]
    lines = [prefix + chunks[0]]
    hanging = " " * len(prefix)
    lines.extend(hanging + chunk for chunk in chunks[1:])
    return lines


# ---------------------------------------------------------------------------
# Help screen (F: Help)
# ---------------------------------------------------------------------------
HELP_GROUPS: list[tuple[str, list[tuple[str, str, list[str]]]]] = [
    (
        "Home",
        [
            ("", "Saved projects with row progress and the last cord total", []),
        ],
    ),
    (
        "Projects",
        [
            ("new <name> [--rows N]", "Create a project with an optional target row count", ["new", "blanket", "--rows", "40"]),
            ("projects", "List every saved project", ["projects"]),
            ("open <name>", "One project's status board", ["open", "blanket"]),
            ("rename <old> <new>", "Rename a project and keep its rows", ["rename", "blanket", "throw"]),
            ("delete <name> [--yes]", "Delete a project after a y/N confirmation", ["delete", "throw"]),
        ],
    ),
    (
        "Rows",
        [
            ("row <name> --add N", "Count rows (3 rows in one command)", ["row", "throw", "--add", "3"]),
            ("row <name> --undo [N]", "Undo the last row change, one row by default", ["row", "throw", "--undo"]),
            ("row <name> --target N", "Set the target row count", ["row", "throw", "--target", "40"]),
            ("row <name>", "Interactive: + add  - remove  u undo  q quit", ["row", "throw"]),
        ],
    ),
    (
        "Cord",
        [
            ("cord <name> -k <knot> -l <len> -c <n>", "Calculate and save a cord plan", ["cord", "throw", "-k", "square-knot", "-l", "1.5m", "-c", "8"]),
            ("cord <name>", "Show the saved cord plan", ["cord", "throw"]),
        ],
    ),
    (
        "Knots",
        [
            ("knots [search]", "List the built-in knot library", ["knots"]),
            ("knots <id or name>", "One knot with its tension note", ["knots", "square-knot"]),
        ],
    ),
    (
        "Help",
        [
            ("help [group]", "This list, or one group: projects, rows, cord, knots", ["help", "cord"]),
        ],
    ),
]

EXIT_CODE_TABLE: list[tuple[str, str]] = [
    ("0", "success"),
    ("2", "bad input - nothing was written"),
    ("3", "store unreadable, or written by a newer schema"),
]


def render_help(topic: str | None = None) -> list[str]:
    groups = HELP_GROUPS
    if topic:
        wanted = topic.strip().lower()
        groups = [group for group in HELP_GROUPS if group[0].lower() == wanted]
        if not groups:
            names = ", ".join(group[0].lower() for group in HELP_GROUPS)
            raise InputError(f"No help for '{topic}'. Groups: {names}")
    lines = banner()
    lines.append("")
    lines.append(dim("Every command, one runnable example each. Data: " + DATA_FILENAME))
    for title, items in groups:
        lines.append("")
        lines.append(bold(title))
        for usage, description, example in items:
            lines.append(f"  {usage}".rstrip())
            lines.append(f"      {description}")
            if example:
                lines.append(f"      {ex(*example)}")
    if not topic:
        lines.append("")
        lines.append(bold("Exit codes"))
        for code, meaning in EXIT_CODE_TABLE:
            lines.append(f"  {code}  {meaning}")
    return lines


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def open_store() -> Store:
    """Load the store and surface any recovery warning on the command's output."""
    store = load_store(default_data_path())
    if store.warning:
        print(f"Warning: {store.warning}")
    return store


def resolve_knot_exact(query: str) -> dict[str, Any] | None:
    """Exact id or exact name lookup - no fuzzy guessing on a factor that matters."""
    raw = str(query).strip().lower()
    key = re.sub(r"[\s_]+", "-", raw)
    knot = knot_by_id(key)
    if knot is not None:
        return knot
    spelled = key.replace("-", " ")
    for candidate in KNOT_LIBRARY:
        if candidate["name"].lower() == spelled or candidate["name"].lower() == raw:
            return candidate
    return None


def resolve_knot(query: str) -> dict[str, Any]:
    knot = resolve_knot_exact(query)
    if knot is not None:
        return knot
    suggestion = get_close_matches(
        re.sub(r"[\s_]+", "-", str(query).strip().lower()),
        [candidate["id"] for candidate in KNOT_LIBRARY],
        n=1,
        cutoff=0.5,
    )
    if suggestion:
        raise InputError(f"Unknown knot '{query}'. Did you mean: {suggestion[0]}?")
    raise InputError(f"Unknown knot '{query}'. Run '{ex('knots')}' to list all {len(KNOT_LIBRARY)} knots")


def knot_matches(knot: dict[str, Any], query: str) -> bool:
    needle = re.sub(r"[\s_]+", "-", query.strip().lower())
    if not needle:
        return True
    return needle in knot["id"].lower() or needle in re.sub(r"[\s_]+", "-", knot["name"].lower())


def cmd_home(_args: argparse.Namespace) -> int:
    print("\n".join(render_home(open_store())))
    return EXIT_OK


def cmd_projects(_args: argparse.Namespace) -> int:
    print("\n".join(render_projects(open_store())))
    return EXIT_OK


def cmd_new(args: argparse.Namespace) -> int:
    store = open_store()
    name = clean_project_name(args.name)
    project_id = slugify(name)
    for project in store.projects:
        if project["id"] == project_id:
            raise InputError(f"A project named '{project['name']}' already exists")
    target = parse_target_rows(args.rows) if args.rows is not None else None
    store.projects.append(new_project(name, target))
    save_store(store)
    if target:
        print(f"Created project '{name}' with a target of {target} rows")
    else:
        print(f"Created project '{name}' (no target yet)")
    print(f"Next: {ex('row', name, '--add', '1')}")
    return EXIT_OK


def cmd_open(args: argparse.Namespace) -> int:
    store = open_store()
    project = require_project(store, args.project)
    print("\n".join(render_project(project)))
    return EXIT_OK


def cmd_rename(args: argparse.Namespace) -> int:
    store = open_store()
    project = require_project(store, args.project)
    new_name = clean_project_name(args.new_name)
    new_id = slugify(new_name)
    for other in store.projects:
        if other is not project and other["id"] == new_id:
            raise InputError(f"A project named '{other['name']}' already exists")
    old_name = project["name"]
    project["id"] = new_id
    project["name"] = new_name
    project["updated_at"] = now_iso()
    save_store(store)
    print(f"Renamed '{old_name}' to '{new_name}'")
    print(f"Next: {ex('open', new_name)}")
    return EXIT_OK


def ask_confirmation(prompt: str) -> bool:
    """Read a y/N answer; an empty or piped-out stdin counts as 'no'."""
    try:
        answer = input(prompt)
    except EOFError:
        answer = ""
    if not getattr(sys.stdin, "isatty", lambda: False)():
        print()  # the terminal would have echoed the Enter key
    return answer.strip().lower() in {"y", "yes"}


def cmd_delete(args: argparse.Namespace) -> int:
    store = open_store()
    project = require_project(store, args.project)
    if not args.yes and not ask_confirmation(f"Delete project '{project['name']}' and its cord plan? [y/N] "):
        print(f"Kept project '{project['name']}'.")
        return EXIT_OK
    store.projects = [candidate for candidate in store.projects if candidate is not project]
    save_store(store)
    print(f"Deleted project '{project['name']}'")
    print(f"{len(store.projects)} project{'s' if len(store.projects) != 1 else ''} left")
    return EXIT_OK


def cmd_row(args: argparse.Namespace) -> int:
    store = open_store()
    project = require_project(store, args.project)
    acted = False
    if args.target is not None:
        target = parse_target_rows(args.target)
        if target < project["rows_done"]:
            current = project["target_rows"] if project["target_rows"] else "unset"
            print(
                f"Target {target} is below the {project['rows_done']} rows already counted - "
                f"target stays {current}",
                file=sys.stderr,
            )
            return EXIT_INPUT
        project["target_rows"] = target
        project["updated_at"] = now_iso()
        acted = True
        print(f"Target for '{project['name']}' set to {target}")
    if args.add is not None:
        count = parse_whole_number(args.add, "Rows to add")
        add_rows(project, count)
        acted = True
        print(f"Added {count} row{'s' if count != 1 else ''}")
    if args.undo is not None:
        count = parse_whole_number(args.undo, "Rows to undo")
        removed = undo_rows(project, count)
        acted = True
        if removed:
            print(f"Undid {removed} row{'s' if removed != 1 else ''}")
        else:
            print("Nothing to undo - the count is already 0")
    if acted:
        save_store(store)
    if acted or args.show:
        print("\n".join(render_row_block(project)))
        if not acted:
            print(f"Next: {ex('row', project['name'], '--add', '1')}")
        return EXIT_OK
    run_interactive(store, project)
    return EXIT_OK


def cmd_cord(args: argparse.Namespace) -> int:
    store = open_store()
    project = require_project(store, args.project)
    wants_calculation = any(value is not None for value in (args.knot, args.length, args.cords))
    if not wants_calculation:
        lines = [bold(f"Cord plan - {project['name']}"), rule(72)]
        lines.extend(render_cord_block(project))
        print("\n".join(lines))
        return EXIT_OK
    if args.knot is None:
        raise InputError("Which knot? Add -k <knot-id>, e.g. " + ex("cord", project["name"], "-k", "square-knot", "-l", "1.5m", "-c", "8"))
    if args.length is None:
        raise InputError("How long is the finished piece? Add a length like -l 1.5m")
    if args.cords is None:
        raise InputError("How many cords? Add a count like -c 8")
    knot = resolve_knot(args.knot)
    length_cm = parse_length_cm(args.length)
    cord_count = parse_cord_count(args.cords)
    diameter = parse_decimal(args.diameter, "Cord diameter (mm)", 0.5, 20) if args.diameter is not None else 4.0
    factor = parse_decimal(args.factor, "Take-up factor", 0.5, 10) if args.factor is not None else None
    plan = calculate_cord_plan(knot, length_cm, cord_count, diameter, factor)
    project["cord_plan"] = plan
    project["updated_at"] = now_iso()
    save_store(store)
    print("\n".join(render_cord_receipt(project, plan, str(args.length).strip())))
    return EXIT_OK


def cmd_knots(args: argparse.Namespace) -> int:
    query = " ".join(args.terms).strip()
    category = (args.category or "").strip().lower()
    if query and not category:
        exact = resolve_knot_exact(query)
        if exact is not None:
            print("\n".join(render_knot_detail(exact)))
            return EXIT_OK
    found = [knot for knot in KNOT_LIBRARY if not query or knot_matches(knot, query)]
    if category:
        found = [knot for knot in found if knot["category"] == category]
    if not found:
        label = query or category
        print(f"No knots match '{label}'.")
        suggestion = get_close_matches(
            re.sub(r"[\s_]+", "-", label.lower()),
            [knot["id"] for knot in KNOT_LIBRARY],
            n=1,
            cutoff=0.5,
        )
        if suggestion:
            print(f"Did you mean: {suggestion[0]}?")
        print(f"Run '{ex('knots')}' to list all {len(KNOT_LIBRARY)} knots.")
        return EXIT_INPUT
    heading = f"{len(found)} knot{'s' if len(found) != 1 else ''}"
    if query:
        heading += f" matching '{query}'"
    if category:
        heading += f" in category '{category}'"
    lines = [bold(heading), ""]
    lines.extend(render_knot_table(found))
    lines.append("")
    lines.append(f"Next: {ex('knots', found[0]['id'])}")
    print("\n".join(lines))
    return EXIT_OK


def cmd_help(args: argparse.Namespace) -> int:
    print("\n".join(render_help(args.topic)))
    return EXIT_OK


# ---------------------------------------------------------------------------
# Interactive row counting (F1, T5)
# ---------------------------------------------------------------------------
class KeySource:
    """One keypress at a time: raw mode on a TTY, plain characters on a pipe."""

    def __init__(self, stream: Any) -> None:
        self.stream = stream
        self._saved_termios: Any = None

    def __enter__(self) -> "KeySource":
        try:
            if self.stream.isatty():
                import termios
                import tty

                descriptor = self.stream.fileno()
                self._saved_termios = termios.tcgetattr(descriptor)
                tty.setcbreak(descriptor)
        except (ImportError, OSError, ValueError):
            self._saved_termios = None
        return self

    def __exit__(self, *_exc_info: Any) -> bool:
        if self._saved_termios is not None:
            import termios

            termios.tcsetattr(self.stream.fileno(), termios.TCSADRAIN, self._saved_termios)
        return False

    def read_key(self) -> str | None:
        try:
            char = self.stream.read(1)
        except (OSError, ValueError):
            return None
        if not char:
            return None
        return char.lower()


def redraw(lines: Sequence[str], previous_line_count: int) -> None:
    """Move the cursor back over the last block and repaint it in place."""
    out = sys.stdout
    if previous_line_count:
        out.write(f"\033[{previous_line_count}A")
    for line in lines:
        out.write("\033[2K" + line + "\n")
    out.flush()


def run_interactive(store: Store, project: dict[str, Any]) -> None:
    interactive_terminal = bool(getattr(sys.stdin, "isatty", lambda: False)())
    block = render_row_block(project)
    print(f"Counting rows for {project['name']}.")
    print("Keys: + add   - remove   u undo   q quit")
    print("\n".join(block))
    drawn = len(block)
    try:
        with KeySource(sys.stdin) as keys:
            while True:
                key = keys.read_key()
                if key is None or key in {"q", "\x1b", "\x03"}:
                    break
                if key == "+":
                    add_rows(project, 1)
                elif key in {"-", "u"}:
                    undo_rows(project, 1)
                else:
                    continue
                block = render_row_block(project)
                if interactive_terminal:
                    redraw(block, drawn)
                else:
                    print("\n".join(block))
                drawn = len(block)
    except KeyboardInterrupt:
        pass
    save_store(store)
    print(f"Saved: {project['name']} {progress_line(project)}")


# ---------------------------------------------------------------------------
# Command surface (D1) and entry point
# ---------------------------------------------------------------------------
EPILOG = """\
examples:
  python3 knottension.py
      home screen: projects, row progress and the last cord total
  python3 knottension.py new blanket --rows 40
      create a project with a target row count
  python3 knottension.py row blanket --add 3
      count three rows in one command
  python3 knottension.py row blanket
      interactive counting: + add, - remove, u undo, q quit
  python3 knottension.py cord blanket -k square-knot -l 1.5m -c 8
      save a cord plan: 630 cm per cord, 50.4 m total
  python3 knottension.py knots square-knot
      one knot's take-up factor, tension range and tension note

All measurements are metric: cm and m for cord, mm for diameter, kg for tension.
Projects live in knottension_data.json next to this script.
"""


def narrow_formatter(prog: str) -> argparse.HelpFormatter:
    """Wrap help at 76 so even the subcommand list stays inside 80 columns."""
    return argparse.RawDescriptionHelpFormatter(prog, width=76, max_help_position=24)


def print_error(message: str) -> None:
    for line in textwrap.wrap(f"Error: {message}", width=MAX_LINE, subsequent_indent="  "):
        print(line, file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=short_name(),
        description="KnotTension - macrame row counter, cord calculator and knot reference.",
        epilog=EPILOG,
        formatter_class=narrow_formatter,
    )
    parser.add_argument("--version", action="version", version=f"KnotTension {VERSION}")
    parser.add_argument("--no-color", action="store_true", help="disable colour output")
    commands = parser.add_subparsers(title="commands", dest="command")

    commands.add_parser("projects", help="list saved projects")

    new_parser = commands.add_parser("new", help="create a project")
    new_parser.add_argument("name", help="project name, up to 30 characters")
    new_parser.add_argument("--rows", dest="rows", help="target row count")

    open_parser = commands.add_parser("open", help="show one project")
    open_parser.add_argument("project", help="project name or id")

    rename_parser = commands.add_parser("rename", help="rename a project")
    rename_parser.add_argument("project", help="project name or id")
    rename_parser.add_argument("new_name", help="new project name")

    delete_parser = commands.add_parser("delete", help="delete a project after confirmation")
    delete_parser.add_argument("project", help="project name or id")
    delete_parser.add_argument("--yes", action="store_true", help="skip the y/N confirmation")

    row_parser = commands.add_parser("row", help="count, undo or target rows")
    row_parser.add_argument("project", help="project name or id")
    row_actions = row_parser.add_mutually_exclusive_group()
    row_actions.add_argument("--add", metavar="N", help="add N rows (1 row if omitted value)")
    row_actions.add_argument("--undo", metavar="N", nargs="?", const="1", help="undo the last row change")
    row_parser.add_argument("--target", metavar="N", help="set the target row count")
    row_parser.add_argument("--show", action="store_true", help="show progress without changing it")
    row_parser.add_argument("-i", "--interactive", action="store_true", help="interactive + - u q mode")

    cord_parser = commands.add_parser("cord", help="plan cord length for a project")
    cord_parser.add_argument("project", help="project name or id")
    cord_parser.add_argument("-k", "--knot", help="knot id from the reference, e.g. square-knot")
    cord_parser.add_argument("-l", "--length", help="finished length: 150, 150cm or 1.5m")
    cord_parser.add_argument("-c", "--cords", help="number of cords to cut")
    cord_parser.add_argument("-d", "--diameter", help="cord diameter in mm (default 4)")
    cord_parser.add_argument("-f", "--factor", help="override the knot's take-up factor")

    knots_parser = commands.add_parser("knots", help="browse the built-in knot reference")
    knots_parser.add_argument("terms", nargs="*", help="knot id, name or search text")
    knots_parser.add_argument("-C", "--category", help="filter by category, e.g. hitches")

    help_parser = commands.add_parser("help", help="every command with an example")
    help_parser.add_argument("topic", nargs="?", help="projects, rows, cord or knots")
    return parser


HANDLERS = {
    "projects": cmd_projects,
    "new": cmd_new,
    "open": cmd_open,
    "rename": cmd_rename,
    "delete": cmd_delete,
    "row": cmd_row,
    "cord": cmd_cord,
    "knots": cmd_knots,
    "help": cmd_help,
}


def dispatch(args: argparse.Namespace) -> int:
    if args.command is None:
        return cmd_home(args)
    handler = HANDLERS.get(args.command)
    if handler is None:  # pragma: no cover - argparse owns the choices
        raise InputError(f"Unknown command '{args.command}'")
    return handler(args)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(arguments)
    set_color(color_available(sys.stdout) and not getattr(args, "no_color", False))
    try:
        return dispatch(args)
    except InputError as exc:
        print_error(str(exc))
        return EXIT_INPUT
    except StoreError as exc:
        print_error(str(exc))
        return EXIT_STORE
    except BrokenPipeError:
        # `kt projects | head` - close stdout quietly instead of complaining
        # "Exception ignored in" while the interpreter shuts down.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except OSError:
            pass
        return EXIT_OK
    except KeyboardInterrupt:
        return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
