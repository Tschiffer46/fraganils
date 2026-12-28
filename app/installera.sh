#!/usr/bin/env bash
# Installerar eller uppdaterar testversionen på web-hosting-prod. Går att köra flera gånger.
# Rör bara containern fraganils-test, mappen ~/fraganils-test och en rad i crontab som håller testversionen uppdaterad.
set -euo pipefail
MAPP="$HOME/fraganils-test"; GREN="${GREN:-testversion-admin}"; REPO="${REPO:-https://github.com/Tschiffer46/fraganils}"
exec 8>"$HOME/.fraganils-test.las"; flock -w 900 8 || { echo "En annan uppdatering pågår. Försök igen om en stund."; exit 1; }
docker network inspect hosting_web >/dev/null 2>&1 || { echo "Hittar inte Docker-nätverket hosting_web. Inget är ändrat."; exit 1; }
LEDIGT=$(df --output=avail -BM "$HOME" | tail -1 | tr -dc 0-9)
[ "$LEDIGT" -gt 2000 ] || { echo "Bara ${LEDIGT} MB ledigt på disken. Inget är ändrat."; exit 1; }
if [ -d "$MAPP/.git" ]; then git -C "$MAPP" fetch -q --depth 1 origin "$GREN" && git -C "$MAPP" reset -q --hard FETCH_HEAD
else git clone -q --depth 1 --branch "$GREN" "$REPO" "$MAPP"; fi
UTLAGD=$(git -C "$MAPP" rev-parse HEAD)
# Mallar, stilar och bilder tas alltid från main, så att Martins senaste ändringar är med.
git -C "$MAPP" fetch -q --depth 1 origin main && git -C "$MAPP" checkout -q FETCH_HEAD -- kallkod scripts
UTLAGD="$UTLAGD $(git -C "$MAPP" rev-parse FETCH_HEAD)"
cd "$MAPP/app"
[ -f .env ] || { cp env.exempel .env; chmod 600 .env; }
# Nya inställningar läggs till vid en uppdatering. Värden som redan finns ändras aldrig.
[ -z "$(tail -c1 .env)" ] || echo >> .env
while IFS= read -r RAD; do
  [[ "$RAD" =~ ^([A-Z_]+)= ]] && ! grep -q "^${BASH_REMATCH[1]}=" .env && echo "$RAD" >> .env || true
done < env.exempel
# Den nya versionen provas för sig själv, med tom databas, innan den gamla stängs av.
docker tag fraganils-test fraganils-test:forra 2>/dev/null || true
tillbaka() { docker tag fraganils-test:forra fraganils-test 2>/dev/null || true; }
docker compose build -q 8>&- || { tillbaka; echo "Den nya versionen gick inte att bygga. Den gamla är kvar."; exit 1; }
docker run --rm --network none -e DATA=/tmp/prov fraganils-test python -c "import app.server" 8>&- || { tillbaka; echo "Den nya versionen fungerar inte. Den gamla är kvar."; exit 1; }
docker compose up -d --no-build 8>&-
for _ in $(seq 30); do
  if docker exec fraganils-test python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/halsa')" 2>/dev/null; then
    echo "$UTLAGD" > "$HOME/.fraganils-test.utlagt"
    docker image prune -f --filter label=projekt=fraganils-test >/dev/null || true
    # Från och med nu hämtar servern själv det som slås ihop.
    RAD="*/2 * * * * $MAPP/app/uppdatera.sh"
    crontab -l 2>/dev/null | grep -qxF "$RAD" || { crontab -l 2>/dev/null || true; echo "$RAD"; } | crontab - || echo "Den automatiska uppdateringen gick inte att slå på."
    echo; echo "KLART. Testversionen är igång."
    [ -z "${UTAN_LANK:-}" ] || exit 0
    echo "Din inloggningslänk (fungerar en gång, inom tre dagar, när test.fraganils.se är kopplad):"
    docker exec fraganils-test python -m app.server lank Thomas
    exit 0
  fi; sleep 2
done
echo "Testversionen startade inte. Klistra in detta till Claude:"; docker logs --tail 30 fraganils-test
if docker image inspect fraganils-test:forra >/dev/null 2>&1; then tillbaka; docker compose up -d --no-build --force-recreate 8>&-; echo "Den förra versionen är startad igen."; fi
exit 1
