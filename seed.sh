#!/bin/sh
# Optional: load three realistic sample projects into your own store.
# Idempotent - running it twice creates nothing twice.
#
#   sh seed.sh
#
set -eu

cd "$(dirname "$0")" || exit 1
PYTHON="${PYTHON:-python3}"

kt() { "$PYTHON" knottension.py "$@"; }
existing=$(kt projects)
seed() {
  name="$1"; target="$2"; rows="$3"; knot="$4"; length="$5"; cords="$6"
  case "$existing" in
    *"$name"*) ;;
    *)
      kt new "$name" --rows "$target" >/dev/null
      if [ "$rows" -gt 0 ]; then kt row "$name" --add "$rows" >/dev/null; fi
      kt cord "$name" -k "$knot" -l "$length" -c "$cords" >/dev/null
      printf '  + %s (%s/%s rows, %s)\n' "$name" "$rows" "$target" "$knot"
      return 0
      ;;
  esac
  printf '  = %s (already there)\n' "$name"
}

printf 'Seeding sample projects\n'
seed "linen wall hanging" 40 18 square-knot 1.5m 8
seed "plant hanger" 24 24 barrel-knot 80cm 6
seed "market bag" 60 0 double-half-hitch 45cm 16
printf '\nHome screen:\n\n'
kt
