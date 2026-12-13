#!/bin/sh
# Run KnotTension without installing the console script:
#   sh kt knots
#   sh kt new blanket --rows 40
cd "$(dirname "$0")" || exit 1
exec python3 knottension.py "$@"
