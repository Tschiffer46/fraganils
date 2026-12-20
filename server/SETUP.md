# Serveruppsättning – web-hosting-prod (Thomas)

## 1. Deploy-användare och mappar

```bash
sudo adduser --disabled-password --gecos "" fraganils-deploy
sudo mkdir -p /srv/fraganils/prod /srv/fraganils/preview
sudo chown -R fraganils-deploy:fraganils-deploy /srv/fraganils
sudo apt-get install -y rsync           # rrsync följer med rsync
which rrsync || ls /usr/share/doc/rsync/scripts/   # på Ubuntu Noble: /usr/bin/rrsync
```

## 2. Två nycklar: en för förhandsvisning, en för produktion

Skapa dem lokalt (inte på servern) och utan lösenfras:

```bash
ssh-keygen -t ed25519 -N "" -C "fraganils-preview" -f fraganils-preview
ssh-keygen -t ed25519 -N "" -C "fraganils-prod"    -f fraganils-prod
```

Lägg de **publika** nycklarna i `/home/fraganils-deploy/.ssh/authorized_keys`, låsta till var sin mapp:

```
command="/usr/bin/rrsync /srv/fraganils/preview",restrict ssh-ed25519 AAAA... fraganils-preview
command="/usr/bin/rrsync /srv/fraganils/prod",restrict    ssh-ed25519 AAAA... fraganils-prod
```

(`chmod 700 ~/.ssh`, `chmod 600 ~/.ssh/authorized_keys`, ägare fraganils-deploy.)

## 3. GitHub secrets (repo → Settings → Secrets and variables → Actions)

| Namn | Var | Värde |
| --- | --- | --- |
| `DEPLOY_HOST` | Repository secret | `89.167.90.112` |
| `DEPLOY_USER` | Repository secret | `fraganils-deploy` |
| `DEPLOY_KNOWN_HOSTS` | Repository secret | utskriften av `ssh-keyscan -t ed25519 89.167.90.112` |
| `PREVIEW_SSH_KEY` | Repository secret | innehållet i den privata filen `fraganils-preview` |
| `FRAGA_EPOST` | Repository secret | e-postadressen som frågeformuläret skickar till (står inte i koden) |
| `PROD_SSH_KEY` | **Environment secret** i miljön `production` | innehållet i den privata filen `fraganils-prod` |

Miljön `production` (Settings → Environments): under *Deployment branches and tags* väljer du **Selected branches**, med bara `main`.
Radera de privata nyckelfilerna lokalt när de ligger i GitHub (eller spara dem i Proton Pass).

## 4. Container

```bash
sudo mkdir -p /opt/fraganils && cd /opt/fraganils
# kopiera in server/nginx.conf och server/docker-compose.yml, och sätt NPM-nätverkets namn
docker network ls
docker compose up -d
```

## 5. Nginx Proxy Manager

Skapa en Proxy Host med domänerna `fraganils.se`, `www.fraganils.se`, `qvistig.se`, `www.qvistig.se` → `http://fraganils:80`, och SSL via Let's Encrypt (DNS-challenge mot Cloudflare).
Skapa ytterligare en Proxy Host för `preview.fraganils.se` → `http://fraganils:80` med en **Access List** (användarnamn och lösenord) som du ger till Martin.

## 6. Cloudflare

- Lägg till zonerna `fraganils.se` och `qvistig.se` (Free).
- DNS: `A @ 89.167.90.112` (proxied), `CNAME www @` (proxied) i båda zonerna, plus `A preview 89.167.90.112` (proxied) i fraganils.se.
- SSL/TLS: **Full (strict)**. Always Use HTTPS: på.
- Byt namnservrar hos Loopia till de två som Cloudflare anger (Martin för fraganils.se; brorsonen eller Martin efter innehavarbyte för qvistig.se).
- Ingen av domänerna har e-post i dag (inga MX-poster), så inget mejl påverkas av flytten.

## 7. GitHub-inställningar

- Settings → Collaborators: bjud in Martin med rollen **Write**.
- Settings → Rules → Rulesets → New branch ruleset för `main`:
  - Restrict deletions, Block force pushes
  - Require a pull request before merging (0 godkännanden)
  - Require status checks to pass: `bygg-och-kontrollera`
- Installera Claude GitHub-appen för just det här repot (https://github.com/apps/claude).
