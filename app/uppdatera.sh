#!/usr/bin/env bash
# Uppdaterar testversionen när något nytt har slagits ihop i testversion-admin (skrivbordet) eller main (mallar och bilder). Startas av cron varannan minut (se installera.sh).
# Servern hämtar själv, så ingen utifrån behöver en nyckel hit. Senaste körningen: ~/fraganils-test.log
set -euo pipefail
export GREN="${GREN:-testversion-admin}" REPO="${REPO:-https://github.com/Tschiffer46/fraganils}"
UTLAGT="$HOME/.fraganils-test.utlagt"; FORSOK="$HOME/.fraganils-test.forsok"
exec 9>"$HOME/.fraganils-test.cron"; flock -n 9 || exit 0
REFAR=$(git ls-remote "$REPO" "refs/heads/$GREN" refs/heads/main 2>/dev/null) || exit 0
SHA=$(awk -v r="refs/heads/$GREN" '$2 == r {print $1}' <<< "$REFAR")
NY="$SHA $(awk '$2 == "refs/heads/main" {print $1}' <<< "$REFAR")"
[[ "$NY" =~ ^[0-9a-f]{40}\ [0-9a-f]{40}$ ]] || exit 0
[ "$NY" != "$(cat "$UTLAGT" 2>/dev/null)" ] || exit 0
# Högst tre försök per version, så att ett fel inte bygger om i all oändlighet.
GANGER=$(grep -c "^$NY$" "$FORSOK" 2>/dev/null || true)
[ "${GANGER:-0}" -lt 3 ] || exit 0
[ "${GANGER:-0}" -gt 0 ] || : > "$FORSOK"
echo "$NY" >> "$FORSOK"
LOGG="$HOME/fraganils-test.log"; : > "$LOGG"; chmod 600 "$LOGG"
{
  echo "$(date '+%F %T') Uppdaterar till $NY"
  SKRIPT=$(curl -fsSL "https://raw.githubusercontent.com/${REPO#https://github.com/}/$SHA/app/installera.sh")
  UTAN_LANK=1 bash -c "$SKRIPT"
} >> "$LOGG" 2>&1 9>&-
