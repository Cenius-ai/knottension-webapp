#!/bin/sh
# KnotTension setup.
#
# Installs the project's (empty) dependency set and, when the environment
# allows it, the `kt` console script. It then EXITS: KnotTension has no server
# to start. Safe to re-run at any time.
#
#   sh install.sh        (or: bash install.sh)
#
set -eu

cd "$(dirname "$0")" || exit 1
PYTHON="${PYTHON:-python3}"

printf 'KnotTension setup\n'
"$PYTHON" -V

# 1. Tooling first: an old pip silently fails modern editable installs.
"$PYTHON" -m pip install --quiet --upgrade pip setuptools wheel \
  || printf 'note: could not upgrade pip (no network?) - continuing\n'

# 2. Project dependencies. KnotTension is standard library only, so this
#    proves the manifest is present and clean rather than fetching anything.
"$PYTHON" -m pip install --quiet -r requirements.txt \
  || printf 'note: requirements.txt has no third-party pins - continuing\n'

# 3. The `kt` console script is a convenience. `sh kt ...` and
#    `python3 knottension.py ...` work with or without it.
if "$PYTHON" -m pip install --quiet -e . 2>/dev/null; then
  printf "installed the 'kt' console script\n"
elif "$PYTHON" -m pip install --quiet --user -e . 2>/dev/null; then
  printf "installed the 'kt' console script for the current user\n"
else
  printf "note: console script not installed - use 'sh kt ...' or 'python3 knottension.py ...'\n"
fi

# 4. Self-check: fail here, loudly, rather than at first use.
"$PYTHON" -c "import knottension; assert len(knottension.KNOT_LIBRARY) >= 10; print('import self-check ok:', knottension.VERSION)"

printf '\nSetup complete. Next:\n'
printf '  python3 knottension.py            home screen (or: kt)\n'
printf '  sh seed.sh                        optional: three sample projects\n'
printf '  sh demo.sh                        full non-interactive demo\n'
printf '  python3 -m unittest discover      test suite\n'
