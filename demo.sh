#!/bin/sh
# KnotTension end-to-end demo.
#
# Runs every tool against a throw-away store, so it never touches your own
# projects. Fully non-interactive: safe for scripts, CI and recordings.
#
#   sh demo.sh
#
set -u

cd "$(dirname "$0")" || exit 1

PYTHON="${PYTHON:-python3}"
WORKDIR="$(mktemp -d "${TMPDIR:-/tmp}/knottension-demo.XXXXXX")" || exit 1
trap 'rm -rf "$WORKDIR"' EXIT INT TERM
KNOTTENSION_DATA="$WORKDIR/knottension_data.json"
export KNOTTENSION_DATA
NO_COLOR=1
export NO_COLOR

kt() { "$PYTHON" knottension.py "$@"; }
section() { printf '\n== %s ==\n\n' "$1"; }

section "1. Home screen with no projects yet"
kt

section "2. Create a project with a 40-row target"
kt new wall-hanging --rows 40

section "3. Count 12 rows in one command"
kt row wall-hanging --add 12

section "4. Interactive counting: + add, - remove, u undo, q quit"
printf '++uq' | kt row wall-hanging

section "5. A target below the rows already counted is refused"
kt row wall-hanging --target 2
printf 'exit code: %s (2 = bad input, nothing written)\n' "$?"

section "6. Plan the cord: square knot, 1.5 m finished, 8 cords"
kt cord wall-hanging -k square-knot -l 1.5m -c 8

section "7. The project screen shows rows and the saved cord plan"
kt open wall-hanging

section "8. A second project, then the home screen again"
kt new plant-hanger --rows 24
kt row plant-hanger --add 24
kt cord plant-hanger -k barrel-knot -l 80cm -c 6
kt

section "9. The built-in knot reference"
kt knots

section "10. One knot in detail"
kt knots square-knot

section "11. Bad input is rejected with exit code 2"
kt cord plant-hanger -k squar -l 1.5m -c 8
printf 'exit code: %s\n' "$?"
kt cord plant-hanger -k square-knot -l 0 -c 8
printf 'exit code: %s\n' "$?"

section "12. Help: every command with a runnable example"
kt help

section "13. The store on disk (atomic writes, schema_version)"
"$PYTHON" - "$KNOTTENSION_DATA" <<'PY'
import json, sys
payload = json.load(open(sys.argv[1]))
print("schema_version:", payload["schema_version"], " units:", payload["units"])
for project in payload["projects"]:
    plan = project["cord_plan"] or {}
    print(f'  {project["id"]:<14} rows {project["rows_done"]:>3}  target {project["target_rows"]}  cord {plan.get("total_cm", "-")} cm')
PY

printf '\nDemo complete. Your own knottension_data.json was not touched.\n'
exit 0
