"""Tömmer testversionen på provdata och hämtar in texterna från main. Körs en gång, vid flytten till fraganils.se.

Visa vad som händer:  docker exec fraganils-test python -m app.flytta
Gör det:              docker exec fraganils-test python -m app.flytta --gor

Med --behall-platser följer Nils markeringar (Samma/Annat/Vet ej) med. Anteckningar, pågående arbete och inloggningar ligger alltid kvar,
utom påbörjade svar på provfrågor. Med --borja-om tas allt pågående arbete och alla inloggningar också bort. Då behöver alla en ny länk.
Databasen kopieras först, till /data/fore-flytten-<tid>.db.
"""
import json, sqlite3, sys
from . import lagring as L

TOMS = {"fragor": "frågor", "utskick": "mejl i loggen", "assistent": "frågor till assistenten", "besok": "rader statistik", "historik": "ändringar"}
BORJA_OM = {"utkast": "påbörjade texter", "sessioner": "inloggade enheter", "lankar": "oanvända inloggningslänkar"}


def _ny_text(namn, gammal, ny, behall):
    if namn != "ortnamn.json" or not behall:
        return ny
    from .innehall import json_text
    platser = {n["slug"]: n["platser"] for n in json.loads(gammal) if n.get("platser")}
    alla = json.loads(ny)
    for n in alla:
        if n["slug"] in platser:
            n["platser"] = platser[n["slug"]]
    return json_text(alla)


def flytta(gor=False, behall=False, borja_om=False):
    if gor and not L.TEST:
        raise L.Fel("Testläget är avstängt, så det här är den riktiga sajten. Inget är ändrat.")
    ut, toms = [], {**TOMS, **BORJA_OM} if borja_om else TOMS
    with L.LAS:
        filer = {f.name: f.read_bytes().decode("utf-8") for f in (L.ROT / "kallkod" / "content").iterdir() if f.suffix in (".json", ".txt")}
        nya = {}
        for d in L.fraga("select namn, text from dokument order by namn"):
            if d["namn"] in filer and (t := _ny_text(d["namn"], d["text"], filer[d["namn"]], behall)) != d["text"]:
                nya[d["namn"]] = t
                ut.append(f"Byts mot texten från main: {d['namn']}")
        gamla = {n["slug"]: n["name"] for n in json.loads(L.las("ortnamn.json")[0])}
        kvar = {n["slug"] for n in json.loads(filer["ortnamn.json"])}
        ut += [f"Ortnamn som bara finns i testversionen försvinner: {n}" for s, n in gamla.items() if s not in kvar]
        ut += [f"Tas bort: {n} {toms[t]}" for t in toms if (n := L.fraga(f"select count(*) as n from {t}")[0]["n"])]
        if not gor:
            return ut + ["Inget är ändrat. Lägg till --gor för att göra det."]
        mapp = L.bygg(nya)  # går det inte att bygga avbryts allt här, innan något har ändrats
        kopia = L.DATA / f"fore-flytten-{L.nu():%Y-%m-%d-%H%M%S-%f}.db"
        fran, till = L.db(), sqlite3.connect(kopia)
        try:
            fran.backup(till)
            with fran:
                for namn, text in nya.items():
                    fran.execute("update dokument set text=?, version=version+1 where namn=?", (text, namn))
                for t in toms:
                    fran.execute(f"delete from {t}")
                # Frågorna numreras om från 1. Ett gammalt utkast till ett svar skulle annars dyka upp vid en ny fråga.
                fran.execute("delete from utkast where nyckel like 'fraga:%'")
        finally:
            till.close()
            fran.close()
        L.aktivera(mapp)
        return ut + [f"KLART. Kopia av det gamla: {kopia}"]


if __name__ == "__main__":
    okanda = set(sys.argv[1:]) - {"--gor", "--behall-platser", "--borja-om"}
    if okanda:
        sys.exit(__doc__)
    try:
        print("\n".join(flytta("--gor" in sys.argv, "--behall-platser" in sys.argv, "--borja-om" in sys.argv)))
    except L.Fel as e:
        sys.exit(str(e))
