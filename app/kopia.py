"""Nattliga säkerhetskopior.

1. Hela databasen kopieras på servern (sparas i 14 dagar). Där finns även besökarnas frågor.
2. Texterna, och bara de, läggs på en egen gren på GitHub. Frågor, e-postadresser, anteckningar och
   samtal med assistenten följer aldrig med. Grenen publiceras inte och rör inte main.
"""
import base64, datetime, json, os, sqlite3, threading, time, urllib.error, urllib.request
from . import lagring as L
from .innehall import Fel

REPO = os.environ.get("KOPIA_REPO", "Tschiffer46/fraganils")
GREN = "innehall-test" if L.TEST else "innehall"
API = os.environ.get("KOPIA_API", "https://api.github.com")
LASMIG = ("Säkerhetskopia av texterna på Fråga Nils. Den skrivs av servern varje natt när något har ändrats.\n"
          "Ändra inget här: ändringar på den här grenen kommer inte ut på sidan.\n")
LAS = threading.Lock()


def pa():
    return bool(os.environ.get("GITHUB_KOPIA_NYCKEL"))


def _gh(metod, vag, data=None):
    r = urllib.request.Request(f"{API}/repos/{REPO}/{vag}", method=metod, data=json.dumps(data).encode() if data else None,
                               headers={"Authorization": f"Bearer {os.environ['GITHUB_KOPIA_NYCKEL']}", "Accept": "application/vnd.github+json",
                                        "Content-Type": "application/json", "User-Agent": "fraganils"})
    with urllib.request.urlopen(r, timeout=60) as s:
        return json.load(s)


def till_github():
    filer = {"LASMIG.md": LASMIG, **{f"kallkod/content/{d['namn']}": d["text"] for d in L.fraga("select namn,text from dokument order by namn")}}
    trad = []
    for vag, text in filer.items():
        b = _gh("POST", "git/blobs", {"content": base64.b64encode(text.encode()).decode(), "encoding": "base64"})
        trad.append({"path": vag, "mode": "100644", "type": "blob", "sha": b["sha"]})
    trad = _gh("POST", "git/trees", {"tree": trad})["sha"]
    try:
        forra = _gh("GET", f"git/ref/heads/{GREN}")["object"]["sha"]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        forra = None
    if forra and _gh("GET", f"git/commits/{forra}")["tree"]["sha"] == trad:
        return "inget nytt att kopiera"
    c = _gh("POST", "git/commits", {"message": f"Texterna {L.nu():%Y-%m-%d %H:%M}", "tree": trad, "parents": [forra] if forra else []})["sha"]
    if forra:
        _gh("PATCH", f"git/refs/heads/{GREN}", {"sha": c})
    else:
        _gh("POST", "git/refs", {"ref": f"refs/heads/{GREN}", "sha": c})
    return f"kopierat till GitHub, grenen {GREN}"


def databasen():
    mapp = L.DATA / "kopior"
    mapp.mkdir(exist_ok=True)
    mal = mapp / f"fraganils-{L.nu():%Y-%m-%d}.db"
    fran, till = L.db(), sqlite3.connect(mal)
    try:
        fran.backup(till)
    finally:
        till.close()
        fran.close()
    for gammal in sorted(mapp.glob("fraganils-*.db"))[:-14]:
        gammal.unlink()


def kor():
    with LAS:
        try:
            databasen()
            r = "kopia på servern" + (", " + till_github() if pa() else "")
            L.kor("insert into kopior(nar,resultat) values(?,?)", L.tid(), "Klart: " + r)
        except Exception as e:
            kod = f" ({e.code})" if isinstance(e, urllib.error.HTTPError) else ""
            print("KOPIAFEL", type(e).__name__, e, flush=True)
            L.kor("insert into kopior(nar,resultat) values(?,?)", L.tid(), "Misslyckades" + kod)
            raise Fel("Kopieringen misslyckades" + kod + ". Säg till Thomas.")


def fel():
    """En mening till Martin och Thomas om nattens kopia inte har gått som den ska, annars None."""
    r = L.fraga("select nar, resultat from kopior order by id desc limit 1")
    if r and r[0]["resultat"].startswith("Misslyckades"):
        return f"Kopian {r[0]['nar'][:16]} {r[0]['resultat'][0].lower() + r[0]['resultat'][1:]}."
    if r and r[0]["nar"] < L.tid(L.nu() - datetime.timedelta(hours=30)):
        return f"Texterna har inte kopierats sedan {r[0]['nar'][:16]}."
    return None


def _varje_natt():
    while True:
        nu = L.nu()
        nasta = nu.replace(hour=3, minute=20, second=0, microsecond=0)
        if nasta <= nu:
            nasta += datetime.timedelta(days=1)
        time.sleep(max(60, (nasta - nu).total_seconds()))
        try:
            kor()
        except Exception as e:
            print("KOPIAFEL", e, flush=True)


def starta():
    threading.Thread(target=_varje_natt, daemon=True).start()
