"""Forskningsassistenten. Letar källor åt Nils men skriver aldrig text i hans namn.

Avstängd tills ANTHROPIC_API_KEY finns på servern.
"""
import json, os, threading
from . import lagring as L
from .innehall import Fel

MODELL = os.environ.get("ASSISTENT_MODELL", "claude-opus-5-6")
MAX_PER_DAG = int(os.environ.get("ASSISTENT_MAX_PER_DAG", "40"))

UPPDRAG = """Du är forskningsassistent åt Nils Hörnqvist, 92 år, kärnfysiker och ortnamnsforskare. Han skriver själv sina förklaringar av svenska ortnamn på fraganils.se. Hans motto är "Tänk själv!".

Din uppgift är att leta fram underlag som han kan bedöma: äldre skrivningar med årtal, var platsen ligger, terräng och bebyggelsehistoria, och vad forskningen säger om förled och efterled.

Regler:
- Sök på webben innan du svarar. Föredra Institutet för språk och folkminnen (isof.se), Svenskt ortnamnslexikon, Riksarkivet, Lantmäteriet och hembygdsföreningar.
- Hitta aldrig på en skrivning, ett årtal eller en källa. Säg rakt ut när du inte hittar något eller är osäker.
- Skilj på vad källorna säger och vad som är din egen gissning.
- Om forskare är oense, redovisa tolkningarna.
- Skriv inte ett färdigt svar åt Nils och skriv inte som om du vore han. Han drar slutsatsen.
- Skriv på enkel svenska, i korta stycken utan rubriktecken, stjärnor eller tabeller. Skriv enkla citattecken runt betydelser, till exempel 'äng'."""


def pa():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def starta(text, vem):
    if not pa():
        raise Fel("Assistenten är inte inkopplad än.")
    text = (text or "").strip()
    if not text:
        raise Fel("Skriv en fråga först.")
    if len(text) > 4000:
        raise Fel("Frågan är för lång.")
    if L.fraga("select 1 from assistent where status='pågår'"):
        raise Fel("Assistenten arbetar redan med en fråga. Vänta tills den är klar.")
    if L.fraga("select count(*) as n from assistent where nar>=?", L.nu().strftime("%Y-%m-%d"))[0]["n"] >= MAX_PER_DAG:
        raise Fel("Assistenten har svarat på så många frågor den får i dag. Försök igen i morgon.")
    jid = L.kor("insert into assistent(fraga,status,vem,nar) values(?,?,?,?)", text, "pågår", vem, L.tid())
    threading.Thread(target=_arbeta, args=(jid, text), daemon=True).start()
    return jid


def _arbeta(jid, text):
    try:
        svar, kallor = _fraga_claude(text)
        L.kor("update assistent set status='klar', svar=?, kallor=? where id=?", svar, json.dumps(kallor, ensure_ascii=False), jid)
    except Exception as e:
        print("ASSISTENTFEL", type(e).__name__, e, flush=True)
        L.kor("update assistent set status='fel', svar=? where id=?", "Assistenten kunde inte svara just nu. Försök igen om en stund.", jid)


def _fraga_claude(text):
    import anthropic
    klient = anthropic.Anthropic(timeout=300, max_retries=2)
    medd, delar, kallor = [], [], {}
    for r in reversed(L.fraga("select fraga, svar from assistent where status='klar' order by id desc limit 3")):
        medd += [{"role": "user", "content": r["fraga"]}, {"role": "assistant", "content": r["svar"]}]
    medd.append({"role": "user", "content": text})
    for _ in range(6):
        s = klient.messages.create(
            model=MODELL, max_tokens=8000, system=UPPDRAG, messages=medd,
            tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 8,
                    "user_location": {"type": "approximate", "country": "SE", "timezone": "Europe/Stockholm"}}])
        for b in s.content:
            if b.type == "text":
                delar.append(b.text)
                for c in b.citations or []:
                    if getattr(c, "url", None):
                        kallor.setdefault(c.url, c.title or c.url)
            elif b.type == "server_tool_use":
                delar.clear()  # det som skrevs före sökningen är bara "jag ska leta"
        if s.stop_reason != "pause_turn":
            break
        medd.append({"role": "assistant", "content": s.content})
    svar = "".join(delar).strip()
    if not svar:
        raise RuntimeError(f"tomt svar, stop_reason={s.stop_reason}")
    if s.stop_reason == "max_tokens":
        svar += "\n\n(Svaret blev för långt och klipptes av här.)"
    return svar, [{"url": u, "titel": t} for u, t in kallor.items() if u.startswith(("http://", "https://"))]
