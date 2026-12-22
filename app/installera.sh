#!/usr/bin/env bash
# Installerar eller uppdaterar testversionen på web-hosting-prod. Går att köra flera gånger.
# Rör bara containern fraganils-test och mappen ~/fraganils-test.
set -euo pipefail
MAPP="$HOME/fraganils-test"; GREN="${GREN:-testversion-admin}"; REPO="${REPO:-https://github.com/Tschiffer46/fraganils}"
docker network inspect hosting_web >/dev/null 2>&1 || { echo "Hittar inte Docker-nätverket hosting_web. Inget är ändrat."; exit 1; }
LEDIGT=$(df --output=avail -BM "$HOME" | tail -1 | tr -dc 0-9)
[ "$LEDIGT" -gt 2000 ] || { echo "Bara ${LEDIGT} MB ledigt på disken. Inget är ändrat."; exit 1; }
if [ -d "$MAPP/.git" ]; then git -C "$MAPP" fetch -q --depth 1 origin "$GREN" && git -C "$MAPP" reset -q --hard FETCH_HEAD
else git clone -q --depth 1 --branch "$GREN" "$REPO" "$MAPP"; fi
# Mallar, stilar och bilder tas alltid från main, så att Martins senaste ändringar är med.
git -C "$MAPP" fetch -q --depth 1 origin main && git -C "$MAPP" checkout -q FETCH_HEAD -- kallkod scripts
cd "$MAPP/app"
[ -f .env ] || { cp env.exempel .env; chmod 600 .env; }
# Nya inställningar läggs till vid en uppdatering. Värden som redan finns ändras aldrig.
[ -z "$(tail -c1 .env)" ] || echo >> .env
while IFS= read -r RAD; do
  [[ "$RAD" =~ ^([A-Z_]+)= ]] && ! grep -q "^${BASH_REMATCH[1]}=" .env && echo "$RAD" >> .env || true
done < env.exempel
docker compose up -d --build --quiet-pull
for _ in $(seq 30); do
  if docker exec fraganils-test python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/halsa')" 2>/dev/null; then
    echo; echo "KLART. Testversionen är igång."
    echo "Din inloggningslänk (fungerar en gång, inom tre dagar, när test.fraganils.se är kopplad):"
    docker exec fraganils-test python -m app.server lank Thomas
    exit 0
  fi; sleep 2
done
echo "Testversionen startade inte. Klistra in detta till Claude:"; docker logs --tail 30 fraganils-test; exit 1
