"""Platserna ur Lantmäteriets ortnamnsregister (Ortnamn Nedladdning, vektor).

Registret läses in en gång från en GeoPackage-fil till en egen databas, /data/platser.db. Den kan alltid
skapas på nytt och ingår därför inte i säkerhetskopiorna. Det Nils markerar sparas däremot i
ortnamn.json tillsammans med hans text, så att "Ångra" och kopian till GitHub gäller även det.

Läsa in:  docker exec -i fraganils-test python -m app.platser < filen
"""
import json, math, os, pathlib, re, shutil, sqlite3, struct, sys, tempfile, unicodedata, zipfile
from .innehall import Fel

LAN = {"01": "Stockholms län", "03": "Uppsala län", "04": "Södermanlands län", "05": "Östergötlands län", "06": "Jönköpings län",
       "07": "Kronobergs län", "08": "Kalmar län", "09": "Gotlands län", "10": "Blekinge län", "12": "Skåne län", "13": "Hallands län",
       "14": "Västra Götalands län", "17": "Värmlands län", "18": "Örebro län", "19": "Västmanlands län", "20": "Dalarnas län",
       "21": "Gävleborgs län", "22": "Västernorrlands län", "23": "Jämtlands län", "24": "Västerbottens län", "25": "Norrbottens län"}
# Nils skriver landskap, registret har län. Landskap och län följs inte helt åt, så det här används bara för ordningen i listan.
LANDSKAP = {"Skåne": "12", "Blekinge": "10", "Halland": "13", "Småland": "06 07 08", "Öland": "08", "Gotland": "09", "Västergötland": "14",
            "Bohuslän": "14", "Dalsland": "14", "Östergötland": "05", "Värmland": "17", "Närke": "18", "Södermanland": "04 01", "Sörmland": "04 01",
            "Uppland": "03 01", "Västmanland": "19 18", "Dalarna": "20", "Gästrikland": "21", "Hälsingland": "21", "Medelpad": "22",
            "Ångermanland": "22", "Jämtland": "23", "Härjedalen": "23", "Västerbotten": "24", "Norrbotten": "25", "Lappland": "24 25"}
TYP = {"BEBTÄTTX": "tätort", "BEBTX": "by, gård eller annan bebyggelse", "TRAKTTX": "trakt", "VATTTX": "sjö eller annat vatten", "VATTDRTX": "vattendrag",
       "VATTDELTX": "del av sjö eller hav", "TERRTX": "namn i terrängen", "SANKTX": "sankmark", "ANLTX": "anläggning", "KYRKATX": "kyrka",
       "KULTURTX": "kulturplats", "NATTX": "naturskyddat område", "GLACIÄRTX": "glaciär", "SOCKENTX": "socken", "KOMMUNTX": "kommun"}
VATTEN = {"sjö eller annat vatten", "vattendrag", "del av sjö eller hav"}
RANG = {"tätort": 0, "by, gård eller annan bebyggelse": 1, "trakt": 2}
VATTENLED = ("ån", "sjön", "viken", "bäcken", "fjärden", "älven", "tjärnen")  # Kävlinge -> Kävlingeån
FALT = ("namn", "typ", "socken", "lan", "e", "n")


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s or "")).strip().casefold()


def _fil():
    from . import lagring as L
    return L.DATA / "platser.db"


def antal():
    try:
        c = sqlite3.connect(f"file:{_fil()}?mode=ro", uri=True)
        try:
            return c.execute("select antal from om").fetchone()[0]
        finally:
            c.close()
    except (sqlite3.Error, TypeError):
        return 0


# ---------- inläsning ----------
def _punkt(b):
    """Första punkten i en geometri i GeoPackage-format: (öst, nord)."""
    if not b or b[:2] != b"GP":
        return None
    i = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}.get((b[3] >> 1) & 7, 0)
    for _ in range(3):  # MultiPoint innehåller punkter
        o = "<" if b[i] else ">"
        t = struct.unpack_from(o + "I", b, i + 1)[0] % 1000
        if t == 1:
            return struct.unpack_from(o + "dd", b, i + 5)
        if t != 4 or not struct.unpack_from(o + "I", b, i + 5)[0]:
            return None
        i += 9
    return None


def _rader(gpkg):
    c = sqlite3.connect(f"file:{gpkg}?mode=ro", uri=True)
    try:
        tabeller = c.execute("select c.table_name, g.column_name, g.srs_id from gpkg_contents c join gpkg_geometry_columns g using(table_name)").fetchall()
        hittade = 0
        for tabell, geom, srs in tabeller:
            q = lambda s: '"' + s.replace('"', '""') + '"'
            kol = {r[1].lower().replace("_", ""): r[1] for r in c.execute(f"pragma table_info({q(tabell)})")}
            valj = lambda *n: next((kol[x] for x in n if x in kol), None)
            namn, typ = valj("ortnamn", "namn", "text", "textstrang"), valj("detaljtyp", "objekttyp", "namntyp")
            if not namn or not typ:
                continue
            if srs != 3006:
                raise Fel(f"Filen har fel koordinatsystem ({srs}). Den ska vara i SWEREF 99 TM.")
            socken = valj("sockenstadnamn", "sockenstadsnamn", "sockennamn", "socken")
            lan = valj("lanskod", "lankod", "kommunkod")
            hittade += 1
            for r in c.execute(f"select {q(namn)},{q(typ)},{q(socken) if socken else 'null'},{q(lan) if lan else 'null'},{q(geom)} from {q(tabell)}"):
                p = _punkt(r[4])
                if r[0] and p:
                    kod = str(r[3] if r[3] is not None else "").strip()
                    kod = kod.zfill(4 if lan.replace("_", "").lower() == "kommunkod" else 2)[:2] if lan else ""
                    yield str(r[0]).strip(), TYP.get(str(r[1]).upper(), "annat namn"), str(r[2] or "").strip(), LAN.get(kod, ""), round(p[0]), round(p[1])
        if not hittade:
            alla = {t[0]: [r[1] for r in c.execute(f'pragma table_info("{t[0]}")')] for t in tabeller}
            raise Fel("Hittar inga ortnamn i filen. Skicka det här till Claude: " + json.dumps(alla, ensure_ascii=False)[:1500])
    finally:
        c.close()


def las_in(fil):
    """Läser GeoPackage-filen (eller zip-filen med den). Den gamla listan gäller tills den nya är klar."""
    mal = _fil()
    with tempfile.TemporaryDirectory(dir=mal.parent) as t:
        if zipfile.is_zipfile(fil):
            with zipfile.ZipFile(fil) as z:
                g = [i for i in z.infolist() if i.filename.lower().endswith(".gpkg")]
                if not g:
                    raise Fel("Zip-filen innehåller ingen fil som slutar på .gpkg.")
                fil = pathlib.Path(t) / "in.gpkg"
                with z.open(g[0]) as a, open(fil, "wb") as b:
                    shutil.copyfileobj(a, b, 1 << 20)
        with open(fil, "rb") as f:
            if f.read(15) != b"SQLite format 3":
                raise Fel("Det här är inte en GeoPackage-fil. Den ska sluta på .gpkg eller .zip.")
        ny = pathlib.Path(t) / "platser.db"
        c = sqlite3.connect(ny)
        c.execute("pragma journal_mode=off")
        c.execute("create table plats(norm text, namn text, typ text, socken text, lan text, e integer, n integer)")
        c.executemany("insert into plats values(?,?,?,?,?,?,?)", ((norm(r[0]), *r) for r in _rader(fil)))
        n = c.execute("select count(*) from plats").fetchone()[0]
        if not n:
            raise Fel("Filen innehåller inga ortnamn.")
        c.execute("create index i on plats(norm)")
        c.execute("create table om as select ? as antal", (n,))
        c.commit()
        c.close()
        os.replace(ny, mal)
    return n


# ---------- uppslag ----------
def nyckel(p):
    return f"{p['namn']}|{p['e']}|{p['n']}"


def avstand(a, b):
    return math.hypot(a["e"] - b["e"], a["n"] - b["n"])


def _nara(p, q):
    """Hur långt isär (meter) samma namn får stå och ändå räknas som samma plats."""
    return 25000 if p["typ"] in VATTEN else 5000 if p["typ"] == q["typ"] == "tätort" else 2000


def _sok(namnen):
    """Alla platser med något av namnen, och vatten som är bildade på dem. Dubbletter i registret slås ihop."""
    if not antal():
        return []
    exakt = {norm(n) for n in namnen if n}
    vatten = {n + led for n in exakt for led in VATTENLED} - exakt
    alla = sorted(exakt | vatten)
    c = sqlite3.connect(f"file:{_fil()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    try:
        r = [dict(x) for x in c.execute(f"select * from plats where norm in ({','.join('?' * len(alla))})", alla)]
    finally:
        c.close()
    ut, sedda = [], {}
    for p in sorted(r, key=lambda p: (RANG.get(p["typ"], 9), p["namn"], p["n"], p["e"])):
        vat = p["typ"] in VATTEN
        n = p.pop("norm")
        if n in vatten and not vat:
            continue
        if vat and n.endswith(("ån", "älven", "bäcken")):
            p["typ"] = "vattendrag"
        # Samma namn står ofta flera gånger i registret, för olika kartor och längs hela vattendrag.
        grupp = sedda.setdefault((norm(p["namn"]), vat), [])
        if any(avstand(p, q) < _nara(p, q) for q in grupp):
            continue
        grupp.append(p)
        ut.append(p)
    return ut


def _lan_i(text):
    """Länen som nämns i en text, i ordning: [(landskap eller län, {län})]."""
    traffar = [(m.start(), l, {LAN[k] for k in koder.split()}) for l, koder in LANDSKAP.items() for m in [re.search(rf"\b{l}s?\b", text)] if m]
    traffar += [(m.start(), l, {l}) for l in LAN.values() for m in [re.search(rf"\b{l}\b", text)] if m]
    return [t[1:] for t in sorted(traffar, key=lambda t: t[0])]


def _socken_i(p, text):
    return bool(p["socken"]) and bool(re.search(rf"\b{re.escape(p['socken'])}s?\s+(?:socken|sn|s:n)\b", text, re.I))


def _gissa(rader, ledtrad):
    """Platsen Nils förklarar, om det finns ett enda rimligt val. Han ser gissningen och kan ändra den."""
    forst = _lan_i(ledtrad)
    ort = [p for p in rader if p["typ"] in ("tätort", "by, gård eller annan bebyggelse")]
    vatten = [p for p in rader if p["typ"] in VATTEN]
    if re.search(r"\b(sjö|sjön|sjönamn|älv|vattendrag|å)\b(?! och)", ledtrad[:60]) or not ort:
        ort = vatten or ([] if ort else rader)
    nara = [p for p in ort if _socken_i(p, ledtrad)] or ([p for p in ort if p["lan"] in forst[0][1]] if forst else ort)
    ledd = bool(forst) or len(nara) < len(ort)  # texten säger var i landet platsen ligger
    for urval in ([p for p in nara if p["typ"] == "tätort"], [p for p in nara if ledd and norm(p["socken"]) == norm(p["namn"])], nara):
        if len(urval) == 1:
            return urval[0]
        if urval:
            nara = urval
    return None


def lista(ortnamn, extra=""):
    """Platserna för ett ortnamn i den ordning Martin och Nils har bestämt (docs/admin-design.md 4.6)."""
    sparat = ortnamn.get("platser") or {}
    val = {nyckel(p): u for u in ("samma", "annat") for p in sparat.get(u, [])}
    rader = {nyckel(p): p for p in [sparat.get("huvud"), *sparat.get("samma", []), *sparat.get("annat", [])] if p}
    sparade = list(rader.values())
    for p in _sok([ortnamn["name"], *ortnamn.get("aliases", [])]):
        # Flyttas ett namn lite i en nyare fil ska platsen Nils har markerat inte dyka upp två gånger.
        if not any(q["namn"] == p["namn"] and (q["typ"] in VATTEN) == (p["typ"] in VATTEN) and avstand(p, q) < _nara(p, q) for q in sparade):
            rader.setdefault(nyckel(p), p)
    rader = [{k: p.get(k, "") for k in FALT} for p in rader.values()]
    texter = " ".join(s["text"] for s in ortnamn["sections"])
    ledtrad = f"{ortnamn.get('region') or ''} {ortnamn['sections'][0]['text'][:200]}"
    huvud, gissat = sparat.get("huvud"), False
    if not huvud and rader:
        huvud = _gissa([p for p in rader if nyckel(p) not in val and norm(p["namn"]) == norm(ortnamn["name"])], ledtrad)
        gissat = bool(huvud)
    namnda = _lan_i(f"{ortnamn.get('region') or ''} {texter}")
    for p in rader:
        k = nyckel(p)
        p.update(id=k, val=val.get(k, ""), huvud=bool(huvud) and k == nyckel(huvud))
        p["namns"] = p["socken"] + " socken" if _socken_i(p, texter) else next((l for l, lan in namnda if p["lan"] in lan), "")
    fraga = _lan_i(extra) if extra else []
    passar = lambda p: bool(extra) and (norm(p["socken"]) in re.split(r"[^\w]+", norm(extra)) or any(p["lan"] in l for _, l in fraga))
    rader.sort(key=lambda p: (not passar(p), not p["huvud"], not p["namns"], not p["val"], RANG.get(p["typ"], 9), avstand(p, huvud) if huvud else 0, p["lan"], p["socken"]))
    return {"rader": rader, "huvud": nyckel(huvud) if huvud else "", "gissat": gissat}


def att_valja(namn, plats="", mer=""):
    """Platserna som heter exakt så, och om Nils behöver välja: (rader, måste välja).

    Har den som frågar skrivit var platsen ligger, och det pekar ut en enda, behövs inget val."""
    text = f"{plats} {mer}".strip()
    rader = [p for p in lista({"name": namn, "region": plats, "sections": [{"text": mer}]}, plats)["rader"] if norm(p["namn"]) == norm(namn)]
    ledtrad = bool(plats or _lan_i(mer) or any(_socken_i(p, mer) for p in rader))
    return rader, len(rader) > 1 and not (ledtrad and _gissa(rader, text))


def satt(ortnamn, huvud, val):
    """Sparar Nils markeringar. `val` är {id: "samma" | "annat" | ""}. Platser som inte är med lämnas som de är."""
    alla = {p["id"]: p for p in lista(ortnamn)["rader"]}
    bild = lambda k: {f: alla[k][f] for f in FALT}
    nytt = {k: p["val"] for k, p in alla.items()}
    for k, u in val.items():
        if k not in alla or u not in ("samma", "annat", ""):
            raise Fel("En av platserna finns inte längre. Ladda om sidan.")
        nytt[k] = u
    if huvud and huvud not in alla:
        raise Fel("Platsen finns inte längre. Ladda om sidan.")
    nytt.pop(huvud, None)  # platsen Nils förklarar behöver ingen markering
    ut = {"huvud": bild(huvud) if huvud else None, **{u: [bild(k) for k, v in nytt.items() if v == u] for u in ("samma", "annat")}}
    if any(ut.values()):
        ortnamn["platser"] = ut
    else:
        ortnamn.pop("platser", None)


if __name__ == "__main__":
    from . import lagring as L
    L.DATA.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(dir=L.DATA) as f:
            shutil.copyfileobj(sys.stdin.buffer, f, 1 << 20)
            f.flush()
            if not f.tell():
                raise Fel("Ingen fil kom fram. Kontrollera filnamnet i kommandot.")
            print("Filen är framme. Läser in, det tar en minut ...", flush=True)
            print(f"KLART. {las_in(f.name):,} platser är inlästa.".replace(",", " "))
    except Fel as e:
        sys.exit(str(e))
