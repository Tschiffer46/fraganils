"""Databasen (SQLite) och bygget av sajten.

Innehållet ligger i databasen i samma format som filerna i kallkod/content/. När något sparas
byggs hela sajten i en ny mapp med kallkod/build.py. Först när bygget och kontrollen är klara
sparas ändringen och sajten byts, så besökare ser aldrig en halvfärdig sida.
"""
import datetime, os, pathlib, re, shutil, sqlite3, subprocess, sys, threading, uuid, zoneinfo
from .innehall import Fel

ROT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.environ.get("DATA", ROT / "app" / "data"))
TEST = os.environ.get("TESTLAGE", "1") != "0"
BAS_URL = os.environ.get("BAS_URL", "https://test.fraganils.se").rstrip("/")
LAS = threading.RLock()
BANNER = ('<div style="background:#8A3A1F;color:#fff;text-align:center;padding:8px 16px;font-weight:700">TESTVERSION. '
          'Inget här syns på fraganils.se. <a style="color:#fff" href="/admin/" target="_top">Till skrivbordet</a></div>')

GALLER_OCKSA = """  {% if n.platser and n.platser.samma %}
  <section class="forms">
    <h2>Förklaringen gäller också</h2>
    <p>{% for g in n.platser.samma|groupby("lan") %}{% if g.list|length == 1 %}{{ g.list[0].namn }}{% if g.list[0].socken and g.list[0].socken != g.list[0].namn %} i {{ g.list[0].socken }}{% endif %}, {{ g.grouper }}{% else %}{{ g.list|length }} platser i {{ g.grouper }}{% endif %}{% if not loop.last %} · {% endif %}{% endfor %}</p>
    <p class="src">Platserna kommer från ortnamnsregistret, © Lantmäteriet.</p>
  </section>

  {% endif %}
"""

SCHEMA = """
create table if not exists dokument(namn text primary key, text text not null, version integer not null);
create table if not exists historik(id integer primary key, namn text, fore text, vem text, nar text, vad text, fraga integer, angrad integer default 0);
create table if not exists fragor(id integer primary key, typ text, namn text, plats text, mer text, fran text, epost text, nar text, status text default 'ny', slug text);
create table if not exists sessioner(hash text primary key, vem text, utgar text, enhet text, senast text);
create table if not exists lankar(hash text primary key, vem text, utgar text);
create table if not exists utskick(id integer primary key, till text, amne text, text text, nar text, resultat text);
create table if not exists assistent(id integer primary key, samtal integer, fraga text, svar text, kallor text, status text, vem text, nar text, steg text, nyckel text, plats text, plats_id text, nilstext text);
create table if not exists anteckningar(vem text primary key, text text);
create table if not exists besok(dag text, vag text, antal integer, primary key(dag, vag));
create table if not exists utkast(vem text, nyckel text, vag text, rubrik text, data text, start text, nar text, ms integer, primary key(vem, nyckel));
create table if not exists kopior(id integer primary key, nar text, resultat text);
"""


def nu():
    return datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Stockholm"))


def tid(d=None):
    return (d or nu()).strftime("%Y-%m-%d %H:%M:%S")


def db():
    c = sqlite3.connect(DATA / "fraganils.db", timeout=15)
    c.row_factory = sqlite3.Row
    return c


def fraga(sql, *a):
    c = db()
    try:
        return [dict(r) for r in c.execute(sql, a)]
    finally:
        c.close()


def kor(sql, *a):
    c = db()
    try:
        with c:
            return c.execute(sql, a).lastrowid
    finally:
        c.close()


def starta():
    """Skapar databasen första gången, med en kopia av innehållet i kallkod/content/."""
    DATA.mkdir(parents=True, exist_ok=True)
    c = db()
    c.execute("pragma journal_mode=wal")
    c.executescript(SCHEMA)
    # Databaser från den första testversionen saknar några kolumner.
    for tabell, k in (("sessioner", "enhet"), ("sessioner", "senast"), ("assistent", "steg"), ("assistent", "nyckel"), ("assistent", "plats"), ("assistent", "plats_id"), ("assistent", "nilstext")):
        if k not in {r["name"] for r in c.execute(f"pragma table_info({tabell})")}:
            c.execute(f"alter table {tabell} add column {k} text")
    with c:
        for f in sorted((ROT / "kallkod" / "content").iterdir()):
            if f.suffix in (".json", ".txt"):
                c.execute("insert or ignore into dokument values(?,?,1)", (f.name, f.read_bytes().decode("utf-8")))
        c.execute("update assistent set status='fel', svar='Servern startades om. Fråga igen.' where status='pågår'")
    c.close()
    with LAS:
        aktivera(bygg({}))


def las(namn):
    r = fraga("select text, version from dokument where namn=?", namn)
    if not r:
        raise Fel("Texten finns inte.")
    return r[0]["text"], r[0]["version"]


# ---------- bygget ----------
def _anpassa_mallar(kalla):
    """Kopplar formuläret till servern. Görs i kopian, så att Martins mallar i GitHub inte ändras."""
    p = kalla / "templates" / "fraga.html"
    t = p.read_text(encoding="utf-8")
    ny = t.replace('data-mode="mailto"', 'data-mode="post"', 1)
    if ny == t and 'data-mode="post"' not in t:
        raise Fel("Formuläret på Fråga Nils har byggts om så att servern inte känner igen det. Säg till Thomas.")
    ny = re.sub(r'\s*<p class="hint">Du kan också mejla direkt:.*?</p>', "", ny, flags=re.S)
    # Fälla för skräppostrobotar: människor ser inte fältet, robotar fyller i det.
    ny = re.sub(r'(<form class="ask"[^>]*>)', r'\1\n    <div style="position:absolute;left:-9999px" aria-hidden="true"><label>Lämna tomt<input name="webbplats" tabindex="-1" autocomplete="off"></label></div>', ny, count=1)
    p.write_text(ny, encoding="utf-8")
    # "Förklaringen gäller också" visas på ortnamnets sida när Nils har markerat fler platser.
    p = kalla / "templates" / "namn.html"
    t = p.read_text(encoding="utf-8")
    if "n.platser" not in t:
        fore = next((x for x in ("  {% if timeline %}", '  <div class="cta">') if x in t), None)
        if not fore:
            raise Fel("Sidan för ortnamn har byggts om så att servern inte känner igen den. Säg till Thomas.")
        p.write_text(t.replace(fore, GALLER_OCKSA + fore, 1), encoding="utf-8")


def bygg(andrade):
    """Bygger sajten med ändringarna i `andrade` {filnamn: text}. Returnerar mappen."""
    arbete = DATA / "bygge" / uuid.uuid4().hex
    try:
        (arbete / "kallkod").mkdir(parents=True)
        kalla = arbete / "kallkod"
        shutil.copy(ROT / "kallkod" / "build.py", kalla)
        for m in ("templates", "static"):
            shutil.copytree(ROT / "kallkod" / m, kalla / m)
        shutil.copytree(ROT / "scripts", arbete / "scripts")
        (kalla / "content").mkdir()
        for d in fraga("select namn, text from dokument"):
            (kalla / "content" / d["namn"]).write_bytes(andrade.get(d["namn"], d["text"]).encode("utf-8"))
        _anpassa_mallar(kalla)
        for k in ([str(kalla / "build.py"), "--base-url", BAS_URL], [str(arbete / "scripts" / "kontrollera.py")]):
            r = subprocess.run([sys.executable, "-I", *k], capture_output=True, text=True, timeout=90,
                               env={"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"})
            if r.returncode:
                print("BYGGFEL", r.stdout[-2000:], r.stderr[-2000:], flush=True)
                raise Fel("Sidan gick inte att bygga med den här ändringen, så inget har sparats. Säg till Martin eller Thomas.")
        ut = DATA / "sajt" / arbete.name
        ut.parent.mkdir(exist_ok=True)
        (kalla / "dist").rename(ut)
        if TEST:
            (ut / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
            for f in ut.rglob("*.html"):
                f.write_text(f.read_text(encoding="utf-8").replace("<body>", "<body>\n" + BANNER, 1), encoding="utf-8")
        return ut
    finally:
        shutil.rmtree(arbete, ignore_errors=True)


def _peka(namn, mapp):
    tmp = DATA / f"{namn}.ny"
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(mapp.relative_to(DATA))
    tmp.rename(DATA / namn)  # byts i ett enda steg
    behall = {(DATA / n).resolve() for n in ("aktuell", "prov") if (DATA / n).exists()}
    gamla = sorted((m for m in (DATA / "sajt").iterdir() if m.resolve() not in behall), key=lambda m: m.stat().st_mtime)
    for m in gamla[:-2]:  # spara ett par gamla, någon kan just läsa dem
        shutil.rmtree(m, ignore_errors=True)


def aktivera(mapp):
    _peka("aktuell", mapp)


def spara(namn, ny, version, vem, vad, prov=False, fraga_id=None, slug=None):
    """Bygger om och sparar. prov=True bygger bara en förhandstitt och sparar ingenting."""
    with LAS:
        gammal, nuvarande = las(namn)
        if version is not None and int(version) != nuvarande:
            raise Fel("Någon annan har ändrat samtidigt. Kopiera din text, ladda om sidan och försök igen.")
        if ny == gammal and fraga_id is None:
            raise Fel("Inget är ändrat.")
        mapp = bygg({namn: ny})
        if prov:
            _peka("prov", mapp)
            return None
        c = db()
        try:
            with c:
                c.execute("update dokument set text=?, version=version+1 where namn=?", (ny, namn))
                hid = c.execute("insert into historik(namn,fore,vem,nar,vad,fraga) values(?,?,?,?,?,?)",
                                (namn, gammal, vem, tid(), vad, fraga_id)).lastrowid
                if fraga_id is not None:
                    c.execute("update fragor set status='besvarad', slug=? where id=?", (slug, fraga_id))
        finally:
            c.close()
        aktivera(mapp)
        return hid


def angra(hid, vem):
    """Tar tillbaka den senaste ändringen av ett dokument."""
    with LAS:
        h = fraga("select * from historik where id=?", hid)
        if not h:
            raise Fel("Ändringen finns inte.")
        h = h[0]
        senast = fraga("select max(id) as id from historik where namn=? and angrad=0", h["namn"])[0]["id"]
        if senast != h["id"]:
            raise Fel("Det har gjorts en nyare ändring efter den här. Ta tillbaka den nyaste först.")
        mapp = bygg({h["namn"]: h["fore"]})
        c = db()
        try:
            with c:
                c.execute("update dokument set text=?, version=version+1 where namn=?", (h["fore"], h["namn"]))
                c.execute("update historik set angrad=1 where id=?", (hid,))
                if h["fraga"]:
                    c.execute("update fragor set status='ny', slug=null where id=?", (h["fraga"],))
        finally:
            c.close()
        aktivera(mapp)
