#!/usr/bin/env bash
# Gör testversionen till den riktiga sajten. Körs en gång, på servern. Besökarna märker inget förrän
# Nginx Proxy Manager pekas om, så går något fel här är det bara testversionen som påverkas.
#   bash byt.sh        visar vad som händer
#   bash byt.sh --gor  gör det
set -euo pipefail
cd "$HOME/fraganils-test/app"
exec 8>"$HOME/.fraganils-test.las"; flock -w 900 8 || { echo "En uppdatering pågår. Försök igen om en stund."; exit 1; }
grep -q '^TESTLAGE=1$' .env || { echo "Testläget är redan avstängt. Inget är ändrat."; exit 1; }
for N in MARTIN_EPOST AVISERING_TILL SMTP_FRAN SMTP_VARD SMTP_ANVANDARE SMTP_LOSENORD ANTHROPIC_API_KEY GITHUB_KOPIA_NYCKEL; do
  grep -q "^$N=..*" .env || { echo "$N är inte ifylld i .env. Inget är ändrat."; exit 1; }
done
if [ "${1:-}" != --gor ]; then docker exec fraganils-test python -m app.flytta --borja-om; exit 0; fi

docker exec fraganils-test python -m app.flytta --gor --borja-om
KOPIA="$HOME/fraganils-env-fore-bytet"; cp .env "$KOPIA"; chmod 600 "$KOPIA"
sed -i 's|^TESTLAGE=.*|TESTLAGE=0|; s|^BAS_URL=.*|BAS_URL=https://fraganils.se|' .env
docker compose up -d --no-build 8>&-

kolla() { docker exec -i fraganils-test python - <<'P'
import http.client, sys
def hamta(vard, vag):
    c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20)
    c.request("GET", vag, headers={"Host": vard})
    r = c.getresponse()
    return r.status, r.getheader("Location"), r.read().decode("utf-8", "replace")
fel = []
for vag in ("/", "/ortnamn/", "/ortnamn/kavlinge/", "/limerickar/", "/fraga/", "/static/site.css", "/sok.json", "/robots.txt", "/sitemap.xml"):
    s, _, t = hamta("fraganils.se", vag)
    if s != 200 or "TESTVERSION" in t:
        fel.append(f"{vag} svarar {s}")
if 'data-mode="post"' not in hamta("fraganils.se", "/fraga/")[2]:
    fel.append("frågeformuläret är inte kopplat till servern")
if hamta("fraganils.se", "/admin/")[0] != 401:
    fel.append("skrivbordet är inte låst")
for vard in ("www.fraganils.se", "qvistig.se", "www.qvistig.se", "test.fraganils.se"):
    s, till, _ = hamta(vard, "/ortnamn/kavlinge/")
    if (s, till) != (301, "https://fraganils.se/ortnamn/kavlinge/"):
        fel.append(f"{vard} skickas inte vidare")
print("\n".join("FEL: " + f for f in fel))
sys.exit(bool(fel))
P
}
for _ in $(seq 30); do
  if docker exec fraganils-test python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/halsa')" 2>/dev/null; then
    if kolla; then
      echo; echo "KLART. Peka nu om fraganils.se och qvistig.se till fraganils-test, port 8000, i Nginx Proxy Manager."
      echo "Din inloggningslänk. Öppna den efter att du har pekat om:"
      docker exec fraganils-test python -m app.server lank Thomas
      exit 0
    fi
    break
  fi; sleep 2
done
echo "Något stämmer inte. Peka INTE om i Nginx Proxy Manager. Den gamla sajten är kvar och fungerar. Klistra in detta till Claude."
exit 1
