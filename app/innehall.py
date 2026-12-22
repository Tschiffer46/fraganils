"""Läser och ändrar innehållet i samma filformat som kallkod/content/.

Allt här är rena funktioner: text in, ny text ut. Nils text ändras aldrig, bara det stycke
som någon uttryckligen har redigerat byts ut.
"""
import json, re, unicodedata


class Fel(Exception):
    """Ett fel som ska visas för den som skriver, på begriplig svenska."""


KATEGORIER = ["ord", "historia", "rymd", "musik", "bok", "sport", "film", "kalender", "kropp", "allvar"]
# Numrerade stycken i textfilerna: "12. ..." respektive "F12. ..."
MONSTER = {
    "limerickar": re.compile(r"(?m)^[ \t]*(\d{1,2})\.[ \t]*"),
    "fundror": re.compile(r"(?m)^[ \t]*(F\d{1,3})[ \t]*\.[ \t]*"),
}


def json_text(data):
    return json.dumps(data, ensure_ascii=False, indent=1)


def slugify(s):  # samma regel som i build.py
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def krav(text, vad, maxlangd=20000):
    text = (text or "").replace("\r\n", "\n").strip()
    if not text:
        raise Fel(f"{vad} är tom. Skriv något först.")
    return rimlig(text, vad, maxlangd)


def rimlig(text, vad, maxlangd=20000):
    text = (text or "").replace("\r\n", "\n").strip()
    if len(text) > maxlangd:
        raise Fel(f"{vad} är för lång (högst {maxlangd} tecken).")
    if re.search(r"</?\s*script", text, re.I):
        raise Fel(f"{vad} innehåller programkod och kan inte sparas.")
    return text


def rad(text, vad, maxlangd=120, tom=False):
    """En kort uppgift på en rad: namn, plats och liknande."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text and not tom:
        raise Fel(f"{vad} saknas.")
    if len(text) > maxlangd or re.search(r"[<>]", text):
        raise Fel(f"{vad} är för lång eller innehåller tecken som inte går att använda.")
    return text


# ---------- limerickar och fundror ----------
def stycken(sort, text):
    traffar = list(MONSTER[sort].finditer(text))
    ut = []
    for i, m in enumerate(traffar):
        slut = traffar[i + 1].start() if i + 1 < len(traffar) else len(text)
        kropp = text[m.end():slut]
        if sort == "limerickar":  # visa som på sidan: utan tomrader och rader med bara smilisar
            kropp = "\n".join(l.strip() for l in kropp.split("\n") if re.search(r"[A-Za-zÅÄÖåäö]", l))
        ut.append({"nr": m.group(1), "text": kropp.strip(), "_fran": m.end(), "_start": m.start(), "_till": slut})
    return ut


def _kontrollera(sort, ny, antal, plats, vantat):
    s = stycken(sort, ny)
    if len(s) != antal or (plats is not None and s[plats]["text"] != vantat):
        exempel = "12." if sort == "limerickar" else "F12."
        raise Fel(f"En rad i texten börjar med ett nummer och en punkt, till exempel ”{exempel}”. "
                  "Då tror sidan att en ny text börjar där. Skriv om den raden.")
    return ny


def _normal(sort, text):
    if sort == "limerickar":
        text = "\n".join(l.strip() for l in text.split("\n") if re.search(r"[A-Za-zÅÄÖåäö]", l))
        if not text:
            raise Fel("Limericken är tom. Skriv något först.")
    return text


def nytt_stycke(sort, text, kropp):
    kropp = _normal(sort, krav(kropp, "Texten", 4000))
    s = stycken(sort, text)
    if sort == "limerickar":  # nya limerickar läggs sist, med nästa nummer
        nr = max([int(x["nr"]) for x in s] or [0]) + 1
        if nr > 99:
            raise Fel("Sidan klarar högst 99 limerickar. Säg till Martin.")
        return _kontrollera(sort, f"{text.rstrip()}\n\n{nr}. {kropp}\n", len(s) + 1, len(s), kropp)
    # nya fundror läggs överst, som Nils själv har gjort: F01, F02, F03 ...
    if not s:
        return _kontrollera(sort, f"{text.rstrip()}\n\nF01. {kropp}\n", 1, 0, kropp)
    siffror = s[0]["nr"][1:]
    nr = "F" + str(int(siffror) + 1).zfill(len(siffror))
    ny = f"{text[:s[0]['_start']]}{nr}. {kropp}\n\n{text[s[0]['_start']:]}"
    return _kontrollera(sort, ny, len(s) + 1, 0, kropp)


def andra_stycke(sort, text, i, kropp):
    kropp = _normal(sort, krav(kropp, "Texten", 4000))
    s = stycken(sort, text)
    if not 0 <= i < len(s):
        raise Fel("Texten finns inte längre. Ladda om sidan.")
    if s[i]["text"] == kropp:
        return text
    ny = text[:s[i]["_fran"]] + kropp + "\n\n" + text[s[i]["_till"]:]
    return _kontrollera(sort, ny, len(s), i, kropp)


def ta_bort_stycke(sort, text, i):
    s = stycken(sort, text)
    if not 0 <= i < len(s):
        raise Fel("Texten finns inte längre. Ladda om sidan.")
    return _kontrollera(sort, text[:s[i]["_start"]] + text[s[i]["_till"]:], len(s) - 1, None, None)


# ---------- mini-fakta ----------
def faktum(d):
    kat = d.get("cat")
    if kat not in KATEGORIER:
        raise Fel("Välj ett ämne.")
    return {"title": rad(d.get("title"), "Rubriken"), "cat": kat, "text": krav(d.get("text"), "Texten", 8000)}


# ---------- ortnamn ----------
FORM = re.compile(r"^(.*\S)\s+((?:ca\.?\s+)?\d{3,4})$")


def former(text):
    ut = []
    for r in (text or "").split("\n"):
        r = r.strip().strip(",;")
        if not r:
            continue
        m = FORM.match(r)
        if not m:
            raise Fel(f"Äldre skrivningar: skriv stavningen och sedan årtalet, till exempel ”Kyflinge 1300”. Det här gick inte att tolka: ”{r[:60]}”")
        ut.append({"form": rad(m.group(1), "Stavningen"), "year": m.group(2)})
    return ut


def former_text(lista):
    return "\n".join(f"{f['form']} {f['year']}" for f in lista)


def _delar(d, datum, sort="fraga", fragare=None):
    return {"source_page": "Frågor och svar", "kind": sort, "asked_by": fragare, "date": datum,
            "text": krav(d.get("text"), "Svaret"),
            "sources": [rimlig(k, "Källan", 500) for k in (d.get("kallor") or "").split("\n") if k.strip()]}


def hitta(namn, slug):
    for n in namn:
        if n["slug"] == slug:
            return n
    raise Fel("Ortnamnet finns inte längre. Ladda om sidan.")


def nytt_ortnamn(namn, d, datum, sort="fraga", fragare=None):
    """Lägger till en ny sida. Returnerar adressdelen (slug)."""
    n = rad(d.get("namn"), "Ortnamnet", 60)
    slug = bas = slugify(n)
    if not bas:
        raise Fel("Ortnamnet måste innehålla bokstäver.")
    upptagna, i = {x["slug"] for x in namn}, 2
    if slug in upptagna and slugify(d.get("plats") or ""):  # samma namn på flera platser: /ortnamn/berga-uppland/
        slug = bas = f"{bas}-{slugify(d['plats'])}"[:60].strip("-")
    while slug in upptagna:
        slug, i = f"{bas}-{i}", i + 1
    # Finns namnet redan läggs den nya sidan före. Då går länkarna i Nils andra texter fortfarande till den gamla sidan.
    plats = next((j for j, x in enumerate(namn) if x["name"].upper() == n.upper()), len(namn))
    namn.insert(plats, {"name": n[0].upper() + n[1:], "slug": slug, "aliases": [],
                 "region": rad(d.get("plats"), "Platsen", tom=True) or None,
                 "old_forms": former(d.get("former")), "sections": [_delar(d, datum, sort, fragare)]})
    return slug


def mer_om_ortnamn(namn, slug, d, datum, sort="fraga", fragare=None):
    n = hitta(namn, slug)
    n["sections"].append(_delar(d, datum, sort, fragare))
    kanda = {(f["form"], f["year"]) for f in n["old_forms"]}
    n["old_forms"] += [f for f in former(d.get("former")) if (f["form"], f["year"]) not in kanda]
    return slug


def andra_ortnamn(namn, slug, d):
    n = hitta(namn, slug)
    texter = d.get("texter") or []
    if len(texter) != len(n["sections"]):
        raise Fel("Sidan har ändrats av någon annan. Ladda om och försök igen.")
    for s, t in zip(n["sections"], texter):
        if (t or "").replace("\r\n", "\n").strip() != s["text"].strip():
            s["text"] = krav(t, "Texten")
    n["region"] = rad(d.get("plats"), "Platsen", tom=True) or None
    if (d.get("former") or "").strip() != former_text(n["old_forms"]).strip():
        n["old_forms"] = former(d.get("former"))
