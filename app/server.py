"""Webbservern: sajten, frågeformuläret och Nils skrivbord (/admin/)."""
import datetime, functools, hashlib, html, io, json, os, re, secrets, smtplib, sys, threading, zipfile
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from flask import Flask, Response, abort, g, jsonify, redirect, request, send_from_directory
from werkzeug.utils import safe_join
from . import assistent, innehall as I, kopia, lagring as L, platser as P
from .innehall import Fel
from .skylt import skylt

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 1_000_000
KAKA, ETT_AR = "fraganils", 400 * 86400
SAKER_KAKA = os.environ.get("OSAKER_KAKA") != "1"
PERSONER = {"Nils", "Martin", "Thomas"}
FILER = {"limerickar": "limerickar.txt", "fundror": "fundror.txt", "minifakta": "mini_fakta.json"}
TEXTER = {"problemtavlingar": "Hjärnretare", "bakom_namnet": "Bakom namnet", "ortnamn_i_sverige": "Ortnamn i Sverige"}
SORT = {"limerickar": "limerick", "fundror": "fundra", "minifakta": "mini-faktum"}


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()


# ---------- inloggning ----------
def ny_lank(vem):
    if vem not in PERSONER:
        raise Fel("Okänd person.")
    t = secrets.token_urlsafe(24)
    L.kor("insert into lankar values(?,?,?)", h(t), vem, L.tid(L.nu() + datetime.timedelta(days=3)))
    return f"{L.BAS_URL}/logga-in/{t}"


def inloggad():
    t = request.cookies.get(KAKA)
    r = L.fraga("select rowid as id, vem, senast from sessioner where hash=? and utgar>?", h(t), L.tid()) if t else []
    if not r:
        return None
    g.session = r[0]["id"]
    if (r[0]["senast"] or "")[:10] != L.tid()[:10]:  # en gång om dagen räcker
        L.kor("update sessioner set senast=?, utgar=?, enhet=? where hash=?", L.tid(), om_ett_ar(), enhet(), h(t))
        g.fornya = t
    return r[0]["vem"]


def om_ett_ar():
    return L.tid(L.nu() + datetime.timedelta(seconds=ETT_AR))


def enhet():
    """Till exempel "Mac, Chrome". Bara för att kunna känna igen enheten i listan."""
    ua = request.headers.get("User-Agent", "")
    hitta = lambda par: next((namn for ord_, namn in par if ord_ in ua), None)
    return ", ".join(x for x in (
        hitta((("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("Macintosh", "Mac"), ("CrOS", "Chromebook"), ("Linux", "Linux"))),
        hitta((("Edg", "Edge"), ("Firefox", "Firefox"), ("FxiOS", "Firefox"), ("CriOS", "Chrome"), ("Chrome", "Chrome"), ("Safari", "Safari")))) if x) or "Okänd enhet"


def satt_kaka(svar, s):
    svar.set_cookie(KAKA, s, max_age=ETT_AR, httponly=True, secure=SAKER_KAKA, samesite="Lax")
    return svar


# Adresserna som ska leda till fraganils.se. Dagens sajt gör samma sak i server/nginx.conf.
VIDARE = {"www.fraganils.se", "qvistig.se", "www.qvistig.se", "test.fraganils.se"}


@app.before_request
def vakt():
    if not L.TEST and request.host.split(":")[0].lower() in VIDARE:
        return redirect(L.BAS_URL + (request.full_path if request.query_string else request.path), 301)
    g.vem = inloggad()
    if request.path.startswith("/logga-in/") or request.path == "/halsa":
        return
    privat = request.path == "/admin" or request.path.startswith("/admin/")
    if not g.vem and (L.TEST or privat):  # hela testversionen är låst
        if request.path.startswith("/admin/api/") or request.path.startswith("/api/"):
            return jsonify(fel="Du är inte inloggad längre. Be Martin om en ny inloggningslänk."), 401
        return sida("Inte inloggad", "<p>Den här sidan är låst. Öppna inloggningslänken du har fått, eller be Martin om en ny.</p>"), 401
    # Ändringar får bara komma från vår egen sida.
    if privat and request.method not in ("GET", "HEAD") and request.headers.get("X-Fraganils") != "1":
        abort(403)


@app.after_request
def huvuden(r):
    if g.get("fornya") and not g.get("utloggad"):
        satt_kaka(r, g.fornya)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "SAMEORIGIN"
    r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if L.TEST:
        r.headers["X-Robots-Tag"] = "noindex, nofollow"
    if L.TEST or request.path.startswith(("/admin", "/logga-in", "/api")):
        r.headers["Cache-Control"] = "no-store"
    if request.path.startswith("/logga-in"):
        r.headers["Referrer-Policy"] = "no-referrer"
    return r


def sida(rubrik, kropp):
    return f"""<!doctype html><html lang="sv"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(rubrik)} | Qvistig</title><style>body{{font:22px/1.6 'Atkinson Hyperlegible',system-ui,sans-serif;background:#FBF8F1;color:#22201B;max-width:640px;margin:10vh auto;padding:0 24px}}
h1{{font:400 44px/1.1 Fraunces,Georgia,serif}}button,a.b{{display:inline-block;font:700 22px/1.3 inherit;font-family:inherit;background:#2E4A3B;color:#FBF8F1;border:0;border-radius:30px;padding:16px 32px;text-decoration:none;cursor:pointer}}</style>
<h1>{html.escape(rubrik)}</h1>{kropp}</html>"""


@app.route("/logga-in/<t>", methods=["GET", "POST"])
def logga_in(t):
    # Knappen behövs: sms- och mejlprogram öppnar länkar i förväg och skulle annars förbruka den.
    r = L.fraga("select vem from lankar where hash=? and utgar>?", h(t), L.tid())
    if not r:
        return sida("Länken gäller inte längre", "<p>Den är redan använd eller för gammal. Be Martin om en ny.</p>"), 410
    vem = r[0]["vem"]
    if request.method == "GET":
        return sida(f"Hej {vem}!", '<p>Tryck på knappen, så är du inloggad på den här datorn i ett år.</p><form method="post"><button>Logga in</button></form>')
    c = L.db()
    with c:
        anvand = c.execute("delete from lankar where hash=?", (h(t),)).rowcount
        s = secrets.token_urlsafe(32)
        if anvand:
            c.execute("insert into sessioner(hash,vem,utgar,enhet,senast) values(?,?,?,?,?)", (h(s), vem, om_ett_ar(), enhet(), L.tid()))
    c.close()
    if not anvand:
        return redirect(request.path, 303)
    g.pop("fornya", None)  # en gammal inloggning på samma dator får inte skriva över den nya
    return satt_kaka(redirect("/admin/", 303), s)


# ---------- mejl ----------
def mejla(till, amne, text, svar_till=""):
    """I testläge går inget till verkliga mottagare, bara till TEST_MEJL om den är satt."""
    rid = L.kor("insert into utskick(till,amne,text,nar,resultat) values(?,?,?,?,?)", till, amne, text, L.tid(), "väntar")
    mottagare = os.environ.get("TEST_MEJL", "") if L.TEST else till
    if not mottagare or not os.environ.get("SMTP_VARD"):
        L.kor("update utskick set resultat='inte skickat (testläge)' where id=?", rid)
        return

    def skicka():
        try:
            m = EmailMessage()
            m["From"], m["To"] = os.environ.get("SMTP_FRAN") or os.environ["SMTP_ANVANDARE"], mottagare
            # Utan datum och id räknas mejlet lätt som skräppost.
            m["Date"] = format_datetime(L.nu())
            m["Message-ID"] = make_msgid(domain=os.environ["SMTP_ANVANDARE"].rpartition("@")[2] or None)
            if svar_till and not L.TEST:
                m["Reply-To"] = svar_till
            m["Subject"] = re.sub(r"\s+", " ", ("[TEST] " if L.TEST else "") + amne)
            m.set_content((f"(Test. Skulle ha gått till {till}.)\n\n" if L.TEST else "") + text)
            with smtplib.SMTP(os.environ["SMTP_VARD"], int(os.environ.get("SMTP_PORT", "587")), timeout=20) as s:
                s.starttls()
                s.login(os.environ["SMTP_ANVANDARE"], os.environ["SMTP_LOSENORD"])
                s.send_message(m)
            L.kor("update utskick set resultat=? where id=?", f"skickat till {mottagare}", rid)
        except Exception as e:
            print("MEJLFEL", type(e).__name__, e, flush=True)
            L.kor("update utskick set resultat='misslyckades' where id=?", rid)
    threading.Thread(target=skicka, daemon=True).start()


# ---------- frågeformuläret ----------
SENASTE = {}


@app.post("/api/fraga")
def ta_emot():
    f = request.form
    tack = sida("Tack!", '<p>Nils har fått det du skrev.</p><p><a class="b" href="/">Till startsidan</a></p>')
    if f.get("webbplats"):  # skräppostrobot: låtsas att allt gick bra
        return tack
    ip, nu = request.headers.get("CF-Connecting-IP") or request.remote_addr, L.nu().timestamp()
    if len(SENASTE) > 5000:
        SENASTE.clear()
    forra = [t for t in SENASTE.get(ip, []) if nu - t < 3600]
    if len(forra) >= 8:
        return sida("Vänta lite", "<p>Det har kommit många frågor härifrån. Försök igen om en timme.</p>"), 429
    try:
        v = lambda k, n, tom=True: I.rad(f.get(k), {"namn": "Namnet", "var": "Platsen", "fornamn": "Ditt namn", "epost": "E-postadressen"}[k], n, tom)
        namn, plats, fran, epost = v("namn", 60, False), v("var", 120), v("fornamn", 80), v("epost", 120)
        mer = I.rimlig(f.get("mer"), "Texten", 5000)
        if epost and not re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", epost):
            raise Fel("E-postadressen ser inte rätt ut.")
    except Fel as e:
        return sida("Något saknas", f"<p>{html.escape(str(e))}</p><p>Gå tillbaka och ändra, det du skrev finns kvar.</p>"), 400
    typ = "kommentar" if f.get("typ") == "kommentar" else "fraga"
    SENASTE[ip] = forra + [nu]
    fid = L.kor("insert into fragor(typ,namn,plats,mer,fran,epost,nar) values(?,?,?,?,?,?,?)", typ, namn, plats, mer, fran, epost, L.tid())
    mejla(os.environ.get("AVISERING_TILL") or "Nils", f"{'Kommentar' if typ == 'kommentar' else 'Ny fråga'} om {namn}",
          f"{fran or 'Någon'} har skrivit om {namn}{' (' + plats + ')' if plats else ''}.\n\nSVARA INTE PÅ DET HÄR MEJLET. Då kommer svaret inte fram till den som skrev.\n\n"
          f"Öppna länken och svara där:\n{L.BAS_URL}/admin/#/fragor/{fid}\n\n{'Så här står det:' + chr(10) + mer if mer else ''}".rstrip(),
          # Svarar Nils på mejlet ändå hamnar det hos Martin, som kan hjälpa till. Annars skulle det försvinna.
          svar_till=os.environ.get("MARTIN_EPOST", ""))
    return tack


# ---------- skrivbordet ----------
def api(vag, metoder=("GET",)):
    def yttre(fn):
        @functools.wraps(fn)
        def inre(**kw):
            try:
                return jsonify(fn(**kw))
            except Fel as e:
                return jsonify(fel=str(e)), 400
        return app.route("/admin/api/" + vag, methods=list(metoder))(inre)
    return yttre


def indata():
    d = request.get_json(silent=True)
    if not isinstance(d, dict) or any(not isinstance(v, (str, int, bool, list, type(None))) for v in d.values()):
        raise Fel("Något gick fel. Ladda om sidan.")
    return d


def spara(fil, ny, d, vad, sida_url, **kw):
    prov = bool(d.get("prov"))
    hid = L.spara(fil, ny, d.get("version"), g.vem, vad, prov=prov, **kw)
    return {"id": hid, "url": ("/admin/prov" if prov else "") + sida_url}


@app.get("/admin")
def utan_snedstreck():
    return redirect("/admin/")


@app.get("/admin/")
def skrivbord():
    with open(os.path.join(app.root_path, "admin", "index.html"), encoding="utf-8") as f:
        return f.read().replace("<!--skylt-->", skylt("Qvistig"), 1)


@app.get("/admin/filer/<path:p>")
def adminfil(p):
    return send_from_directory(os.path.join(app.root_path, "admin"), p)


@api("start")
def start():
    dag = lambda bak: (L.nu() - datetime.timedelta(days=bak)).strftime("%Y-%m-%d")
    summa = lambda villkor: L.fraga(f"select coalesce(sum(antal),0) as n from besok where dag>=? and {villkor}", dag(6))[0]["n"]
    mest = L.fraga("select vag, sum(antal) as n from besok where dag>=? and vag like '/ortnamn/_%' group by vag order by n desc, vag limit 1", dag(6))
    namn = {n["slug"]: n["name"] for n in json.loads(L.las("ortnamn.json")[0])} if mest else {}
    mest = [{"namn": namn[m["vag"].split("/")[2]], "antal": m["n"]} for m in mest if m["vag"].split("/")[2] in namn]
    nya = {r["typ"]: r["n"] for r in L.fraga("select typ, count(*) as n from fragor where status='ny' group by typ")}
    return {"statistik": {"sidor": summa("vag!='#besok'"), "besok": summa("vag='#besok'"), "mest": mest[0] if mest else None,
                          "svar": L.fraga("select count(*) as n from historik where fraga is not null and angrad=0 and nar>=?", L.nu().strftime("%Y-%m-01"))[0]["n"]},
            "vem": g.vem, "fragor": nya.get("fraga", 0), "kommentarer": nya.get("kommentar", 0),
            "utkast": L.fraga("select nyckel, vag, rubrik, data, start, nar, ms from utkast where vem=? order by nar desc", g.vem),
            "kopiafel": None if g.vem == "Nils" else kopia.fel(),
            "platser": P.antal(), "assistent": assistent.pa(), "test": L.TEST, "kategorier": I.KATEGORIER, "texter": TEXTER}


@api("utkast", ["PUT", "DELETE"])
def utkast():
    """Det som är påbörjat men inte publicerat. Var och en ser bara sitt eget."""
    d = indata()
    nyckel = I.rad(d.get("nyckel"), "Utkastet", 200, tom=False)
    if request.method == "DELETE":
        L.kor("delete from utkast where vem=? and nyckel=?", g.vem, nyckel)
        return {}
    data, start_, vag, rubrik = (str(d.get(k) or "") for k in ("data", "start", "vag", "rubrik"))
    if len(data) > 300000 or len(start_) > 300000 or not re.fullmatch(r"#/[\w/~%.-]{1,600}", vag):
        raise Fel("Det gick inte att spara. Kopiera din text och säg till Martin.")
    try:
        if not isinstance(json.loads(data), dict):
            raise ValueError
    except ValueError:
        raise Fel("Det gick inte att spara. Ladda om sidan.")
    # Ett långsamt svar från ett äldre fönster får inte skriva över något nyare.
    L.kor("""insert into utkast values(?,?,?,?,?,?,?,?) on conflict(vem,nyckel) do update set vag=excluded.vag, rubrik=excluded.rubrik,
             data=excluded.data, start=excluded.start, nar=excluded.nar, ms=excluded.ms where excluded.ms>=utkast.ms""",
          g.vem, nyckel, vag, rubrik[:120], data, start_, L.tid(), int(d.get("ms") or 0))
    return {"nar": L.tid()}


def som_finns(namn, ord_):
    """Sidorna som redan förklarar ett ortnamn."""
    s = I.slugify(ord_)
    return [{"slug": n["slug"], "namn": n["name"], "plats": n["region"] or "", "ar": max([x["date"] or "" for x in n["sections"]] or [""])[:4]} for n in namn
            if I.slugify(n["name"]) == s or s in [I.slugify(a) for a in n["aliases"]]]


@api("fragor")
def fragor():
    namn = json.loads(L.las("ortnamn.json")[0])
    rader = L.fraga("select * from fragor order by id desc limit 300")
    for r in rader:
        r["finns"] = som_finns(namn, r["namn"])
    return {"fragor": rader, "version": L.las("ortnamn.json")[1]}


def svar_i(namn, d, idag, **arg):
    """Lägger svaret på sidan som finns eller på en ny sida, och markerar platsen på den sida som fanns."""
    slug = I.mer_om_ortnamn(namn, d["slug"], d, idag, **arg) if d.get("slug") else I.nytt_ortnamn(namn, d, idag, **arg)
    if d.get("plats_id") and d.get("finns"):
        gammal = I.hitta(namn, d.get("slug") or d["finns"])
        lista = P.lista(gammal)
        if d.get("slug") and d["plats_id"] == lista["huvud"]:
            return slug  # frågan gällde just den plats Nils redan förklarar
        if d["plats_id"] == lista["huvud"] and not lista["gissat"]:
            raise Fel("Den platsen är den som sidan redan förklarar. Välj ”Samma ursprung” eller en annan plats.")
        huvud = "" if d["plats_id"] == lista["huvud"] else lista["huvud"]
        P.satt(gammal, huvud, {d["plats_id"]: "samma" if d.get("slug") else "annat"})
        if not d.get("slug"):
            P.satt(I.hitta(namn, slug), d["plats_id"], {})
    return slug


@api("fragor/<int:i>/lank", ["POST"])
def skicka_lanken(i):
    """Svaret finns redan: frågeställaren får länken och Nils befintliga text."""
    r = L.fraga("select * from fragor where id=? and status!='besvarad'", i)
    if not r:
        raise Fel("Frågan är redan besvarad.")
    r, n = r[0], I.hitta(json.loads(L.las("ortnamn.json")[0]), indata().get("slug"))
    L.kor("update fragor set status='besvarad', slug=? where id=?", n["slug"], i)
    L.kor("delete from utkast where vem=? and nyckel=?", g.vem, f"fraga:{i}")
    if r["epost"]:
        mejla(r["epost"], f"Nils har redan svarat om {n['name']}",
              f"Hej{' ' + r['fran'] if r['fran'] else ''}!\n\nDu skrev till Fråga Nils om {r['namn']}. Nils Hörnqvist har redan förklarat namnet. Läs svaret här:\n{L.BAS_URL}/ortnamn/{n['slug']}/\n\nVänliga hälsningar\nFråga Nils")
    return {}


@api("martin", ["POST"])
def till_martin():
    text = I.krav(indata().get("text"), "Meddelandet", 10000)
    if not L.TEST and not os.environ.get("MARTIN_EPOST"):
        raise Fel("Martins e-postadress är inte inlagd än. Säg till Thomas.")
    mejla(os.environ.get("MARTIN_EPOST") or "Martin", f"Fråga från {g.vem} på skrivbordet", f"{g.vem} skriver:\n\n{text}")
    return {}


@api("fragor/<int:i>/svar", ["POST"])
def svara(i):
    d, r = indata(), L.fraga("select * from fragor where id=?", i)
    if not r:
        raise Fel("Frågan finns inte längre.")
    text, d["version"] = L.las("ortnamn.json")  # svaret läggs till det som finns nu, så en annan publicering stör inte
    r, namn, idag = r[0], json.loads(text), L.nu().strftime("%Y-%m-%d")
    if r["status"] == "besvarad":
        raise Fel("Frågan är redan besvarad. Ändra svaret under Ortnamn.")
    fraga_ = r["typ"] == "fraga"
    arg = dict(sort="fraga" if fraga_ else "inlagg", fragare=(r["fran"] or None) if fraga_ else None)
    slug = svar_i(namn, d, idag, **arg)
    ut = spara("ortnamn.json", I.json_text(namn), d, f"Svarade om {I.hitta(namn, slug)['name']}", f"/ortnamn/{slug}/", fraga_id=i, slug=slug)
    if not d.get("prov") and r["epost"]:
        mejla(r["epost"], f"Nils har svarat om {r['namn']}",
              f"Hej{' ' + r['fran'] if r['fran'] else ''}!\n\nDu skrev till Fråga Nils om {r['namn']}. Här är svaret från Nils Hörnqvist:\n\n{d['text'].strip()}\n\nDet finns också på sidan:\n{L.BAS_URL}/ortnamn/{slug}/\n\nVänliga hälsningar\nFråga Nils")
    return ut


@api("fragor/<int:i>/status", ["POST"])
def status(i):
    s = indata().get("status")
    if s not in ("ny", "undanlagd"):
        raise Fel("Okänt val.")
    L.kor("update fragor set status=? where id=? and status!='besvarad'", s, i)
    return {}


@api("ortnamn", ["GET", "POST"])
def ortnamn():
    text, version = L.las("ortnamn.json")
    namn = json.loads(text)
    if request.method == "GET":
        # Ordning: namn med nya frågor, namn man själv ändrade senast, resten A–Ö.
        nya = {I.slugify(r["namn"]) for r in L.fraga("select namn from fragor where status='ny'")}
        senast = []
        for h_ in L.fraga("select vad from historik where vem=? and namn='ortnamn.json' and angrad=0 order by id desc limit 60", g.vem):
            m = re.match(r"(?:Svarade om|Skrev mer om|Nytt ortnamn:|Ändrade|Platserna för) (.+)", h_["vad"])
            if m and m[1] not in senast:
                senast.append(m[1])
        plats = {n: i for i, n in enumerate(senast[:10])}
        rad = lambda n: {"slug": n["slug"], "namn": n["name"], "plats": n["region"] or "", "ny": I.slugify(n["name"]) in nya, "senast": n["name"] in plats}
        return {"version": version, "namn": sorted(map(rad, namn), key=lambda n: (
            not n["ny"], plats.get(n["namn"], 99), n["namn"].lower().replace("å", "{").replace("ä", "|").replace("ö", "}")))}
    d, idag = {**indata(), "version": version}, L.nu().strftime("%Y-%m-%d")
    finns_redan(d, [s["text"] for n in namn for s in n["sections"]])
    slug = svar_i(namn, d, idag, sort="lista")
    return spara("ortnamn.json", I.json_text(namn), d, f"{'Skrev mer om' if d.get('slug') else 'Nytt ortnamn:'} {I.hitta(namn, slug)['name']}", f"/ortnamn/{slug}/")


@api("ortnamn/<slug>", ["GET", "PUT"])
def ett_ortnamn(slug):
    text, version = L.las("ortnamn.json")
    namn = json.loads(text)
    n = I.hitta(namn, slug)
    if request.method == "GET":
        return {"version": version, "namn": n["name"], "plats": n["region"] or "", "former": I.former_text(n["old_forms"]),
                "texter": [s["text"] for s in n["sections"]]}
    d = indata()
    I.andra_ortnamn(namn, slug, d)
    return spara("ortnamn.json", I.json_text(namn), d, f"Ändrade {n['name']}", f"/ortnamn/{slug}/")


@api("ortnamn/<slug>/platser", ["GET", "PUT"])
def platser(slug):
    text, version = L.las("ortnamn.json")
    namn = json.loads(text)
    n = I.hitta(namn, slug)
    if request.method == "GET":
        return {"version": version, "namn": n["name"], **P.lista(n, I.rad(request.args.get("plats"), "Platsen", tom=True))}
    d = indata()
    P.satt(n, d.get("huvud") or "", {k[2:]: v for k, v in d.items() if k.startswith("p:")})
    return spara("ortnamn.json", I.json_text(namn), d, f"Platserna för {n['name']}", f"/ortnamn/{slug}/")


def finns_redan(d, texter):
    """Trycker någon Publicera igen efter att nätet hackat får samma text inte hamna på sidan två gånger."""
    vik = lambda t: " ".join(str(t or "").split())
    if vik(d.get("text")) and vik(d["text"]) in map(vik, texter):
        raise Fel("Den här texten finns redan på sidan.")


SIDA = {"limerickar": "/limerickar/", "fundror": "/fundror/", "minifakta": "/mini-fakta/"}


@api("lista/<sort>", ["GET", "POST"])
def lista(sort):
    if sort not in FILER:
        raise Fel("Okänd sida.")
    text, version = L.las(FILER[sort])
    if sort == "minifakta":
        data = json.loads(text)
        if request.method == "GET":
            return {"version": version, "poster": data["facts"]}
        d = {**indata(), "version": version}
        finns_redan(d, [f["text"] for f in data["facts"]])
        data["facts"].append(I.faktum(d))
        return spara(FILER[sort], I.json_text(data), d, f"Nytt mini-faktum: {d['title']}", f"{SIDA[sort]}#fakta-{len(data['facts'])}")
    if request.method == "GET":
        return {"version": version, "poster": [{"nr": s["nr"], "text": s["text"]} for s in I.stycken(sort, text)]}
    d = {**indata(), "version": version}
    finns_redan(d, [s["text"] for s in I.stycken(sort, text)])
    return spara(FILER[sort], I.nytt_stycke(sort, text, d.get("text")), d, f"Ny {SORT[sort]}", SIDA[sort])


@api("lista/<sort>/<int:i>", ["PUT", "DELETE"])
def en_post(sort, i):
    if sort not in FILER:
        raise Fel("Okänd sida.")
    text, d, bort = L.las(FILER[sort])[0], indata(), request.method == "DELETE"
    vad = f"{'Tog bort' if bort else 'Ändrade'} {SORT[sort]}"
    if sort == "minifakta":
        data = json.loads(text)
        if i >= len(data["facts"]):
            raise Fel("Texten finns inte längre. Ladda om sidan.")
        vad += f": {data['facts'][i]['title']}"
        if bort:
            data["facts"].pop(i)
        else:
            data["facts"][i].update(I.faktum(d))
        return spara(FILER[sort], I.json_text(data), d, vad, SIDA[sort] + ("" if bort else f"#fakta-{i + 1}"))
    s = I.stycken(sort, text)
    if i < len(s):
        vad += f" {s[i]['nr']}"
    ny = I.ta_bort_stycke(sort, text, i) if bort else I.andra_stycke(sort, text, i, d.get("text"))
    return spara(FILER[sort], ny, d, vad, SIDA[sort])


@api("text/<nyckel>", ["GET", "PUT"])
def hel_text(nyckel):
    if nyckel not in TEXTER:
        raise Fel("Okänd sida.")
    text, version = L.las(nyckel + ".txt")
    if request.method == "GET":
        return {"version": version, "text": text}
    d = indata()
    vag = json.loads(L.las("site.json")[0])["texts"][nyckel]["path"]
    return spara(nyckel + ".txt", I.krav(d.get("text"), "Texten", 200000) + "\n", d, f"Ändrade {TEXTER[nyckel]}", f"/{vag}/")


UTVALT = {"limerick": "featured_limerick", "fundra": "featured_fundra", "hjarnretare": "featured_puzzle"}


@api("utvalt", ["GET", "PUT"])
def utvalt():
    text, version = L.las("site.json")
    s = json.loads(text)
    if request.method == "GET":
        return {"version": version, **{k: s[v] for k, v in UTVALT.items()}}
    d = indata()
    for k, v in UTVALT.items():
        s[v] = I.krav(d.get(k), "Texten", 2000)
    return spara("site.json", I.json_text(s), d, "Ändrade det utvalda på startsidan", "/")


@api("historik")
def historik():
    r = L.fraga("select id,namn,vem,nar,vad,angrad from historik order by id desc limit 100")
    sedda = set()
    for x in r:
        x["kan_angras"] = not x["angrad"] and x["namn"] not in sedda
        if not x["angrad"]:
            sedda.add(x["namn"])
    return {"historik": r}


@api("angra/<int:i>", ["POST"])
def angra(i):
    L.angra(i, g.vem)
    return {}


@api("underlag", ["POST"])
def underlag():
    """Allt som sidan där Nils svarar och skriver behöver. Startar assistenten första gången sidan öppnas."""
    d, r = indata(), {}
    if d.get("fraga"):
        r = L.fraga("select * from fragor where id=?", d["fraga"])
        if not r:
            raise Fel("Frågan finns inte längre.")
        r = r[0]
    ort = I.rad(r.get("namn") or d.get("namn"), "Ortnamnet", 60, tom=False)
    slug = I.slugify(ort)
    if not slug:
        raise Fel("Ortnamnet måste innehålla bokstäver.")
    vald, plats = str(d.get("plats_id") or "")[:200], r.get("plats") or ""  # "-" betyder att Nils inte vet vilken plats det är
    nyckel = f"fraga:{r['id']}" if r else f"skriv:{slug}:{vald.strip('-')}"
    namn, version = L.las("ortnamn.json")
    namn = json.loads(namn)
    finns = [{**f, "texter": [s["text"] for s in I.hitta(namn, f["slug"])["sections"]]} for f in som_finns(namn, ort)]
    rader, maste = P.att_valja(ort, plats, r.get("mer") or "")
    ut = {"nyckel": nyckel, "namn": ort, "finns": finns, "version": version, "platser": rader if len(rader) > 1 else [], "samtal": None, "fel": None, "vantar": False}
    har = L.fraga("select samtal, plats, plats_id from assistent where nyckel=? and vem=?", nyckel, g.vem)
    if r.get("typ") == "kommentar" and not har and not d.get("starta") and assistent.pa():
        # Vid en kommentar börjar assistenten först när Nils ber om det (Martin i #38).
        return {**ut, "plats": plats, "plats_id": "", "valj": False, "vantar": True, "samtal": assistent.utan_underlag(nyckel, g.vem)}
    if har and not vald and (r or not maste):
        vald, plats = har[0]["plats_id"] or "", har[0]["plats"] or ""
    else:
        p = next((p for p in rader if p["id"] == vald), None)
        if p:
            plats = ", ".join(x for x in (p["socken"] if p["socken"] != p["namn"] else "", p["lan"]) if x)
        elif not r and len(rader) == 1:
            vald, plats = rader[0]["id"], ", ".join(x for x in (rader[0]["socken"] if rader[0]["socken"] != ort else "", rader[0]["lan"]) if x)
    ut.update(plats=plats, plats_id=vald.strip("-"), valj=maste and not vald and assistent.pa())
    if ut["valj"]:
        return ut
    text = f"Ta fram underlaget i fyra steg för ortnamnet {ort}{' (' + plats + ')' if plats else ''}."
    if r.get("mer"):
        text += f"\n\nDen som {'frågar' if r['typ'] == 'fraga' else 'kommenterar'} skriver: ”{r['mer']}”"
    try:
        ut["samtal"] = assistent.underlag(nyckel, text, g.vem, plats, vald, bool(d.get("igen")))
    except Fel as e:  # Nils ska kunna skriva och publicera även utan assistenten
        ut["samtal"], ut["fel"] = har[0]["samtal"] if har else None, str(e)
    return ut


@api("assistent", ["GET", "POST"])
def assistenten():
    if request.method == "POST":
        d, om = indata(), {}
        if d.get("fraga") and not d.get("samtal"):  # en kommentar där Nils frågar innan han har bett om underlaget
            r = L.fraga("select * from fragor where id=?", d["fraga"])
            if not r:
                raise Fel("Frågan finns inte längre.")
            r = r[0]
            om = {"nyckel": f"fraga:{r['id']}", "bakgrund": f"Det gäller ortnamnet {r['namn']}{' (' + r['plats'] + ')' if r['plats'] else ''}."
                  + (f" Den som {'frågar' if r['typ'] == 'fraga' else 'kommenterar'} skriver: ”{r['mer']}”" if r["mer"] else "")}
        return {"samtal": assistent.starta(d.get("text"), g.vem, d.get("samtal"), d.get("nilstext"), **om)}
    # Var och en ser bara sina egna samtal.
    if request.args.get("samtal"):
        r = L.fraga("select * from assistent where vem=? and samtal=? order by id", g.vem, request.args["samtal"])
    else:
        r = L.fraga("select * from (select * from assistent where vem=? order by id desc limit 200) order by id", g.vem)
    for x in r:
        x["kallor"], x["steg"] = json.loads(x["kallor"] or "[]"), json.loads(x["steg"] or "[]")
    return {"pa": assistent.pa(), "samtal": r}


@api("anteckningar", ["GET", "PUT"])
def anteckningar():
    if request.method == "PUT":
        L.kor("insert into anteckningar values(?,?) on conflict(vem) do update set text=excluded.text", g.vem, str(indata().get("text") or "")[:200000])
        return {}
    r = L.fraga("select text from anteckningar where vem=?", g.vem)
    return {"text": r[0]["text"] if r else ""}


def bara_skotare():
    if g.vem == "Nils":
        raise Fel("Det här sköter Martin och Thomas.")


@api("utskick")
def utskick():
    bara_skotare()
    return {"utskick": L.fraga("select * from utskick order by id desc limit 50"),
            "enheter": [{**e, "har": e["id"] == g.session} for e in
                        L.fraga("select rowid as id, vem, enhet, senast from sessioner where utgar>? order by vem, senast desc", L.tid())],
            "platser": P.antal(), "kopia": kopia.pa(), "kopior": L.fraga("select * from kopior order by id desc limit 5")}


@api("enheter/<int:i>", ["DELETE"])
def logga_ut(i):
    bara_skotare()
    L.kor("delete from sessioner where rowid=?", i)
    g.utloggad = i == g.session
    return {}


@api("kopia", ["POST"])
def kopiera_nu():
    bara_skotare()
    kopia.kor()
    return {}


@api("lank", ["POST"])
def lank():
    bara_skotare()
    return {"lank": ny_lank(indata().get("vem"))}


@app.get("/admin/api/innehall.zip")
def export():
    """Allt innehåll i samma format som kallkod/content/. Besökarnas frågor följer inte med."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for d in L.fraga("select namn,text from dokument"):
            z.writestr("content/" + d["namn"], d["text"])
    return Response(b.getvalue(), mimetype="application/zip",
                    headers={"Content-Disposition": f"attachment; filename=fraganils-innehall-{L.nu():%Y-%m-%d}.zip"})


# ---------- sajten ----------
def visa(mapp, p):
    rot = os.path.realpath(L.DATA / mapp)
    mal = safe_join(rot, p) if p else rot
    if mal and os.path.isdir(mal):
        if p and not p.endswith("/"):
            return redirect(request.path + "/", 301)
        p = (p or "") + "index.html"
    if not mal or not os.path.isfile(os.path.join(rot, p)):
        with open(os.path.join(rot, "404.html"), encoding="utf-8") as f:
            return f.read(), 404
    return send_from_directory(rot, p)


@app.get("/admin/prov/")
@app.get("/admin/prov/<path:p>")
def prov(p=""):
    if not (L.DATA / "prov").exists():
        abort(404)
    return visa("prov", p)


@app.get("/halsa")
def halsa():
    return "ok"


ROBOT = re.compile(r"bot|crawl|spider|slurp|preview|monitor|curl|wget|python|^$", re.I)


def rakna():
    """Räknar lästa sidor per dag. Inga kakor, inga IP-adresser, inget om vem som läser."""
    if ROBOT.search(request.headers.get("User-Agent", "")) or (g.vem and not L.TEST):
        return
    # Ett besök är när någon kommer in utifrån, inte när man klickar vidare på sidan.
    inifran = (request.headers.get("Referer") or "").startswith((L.BAS_URL + "/", request.host_url))
    try:
        for vag in [request.path] + ([] if inifran else ["#besok"]):
            L.kor("insert into besok values(?,?,1) on conflict(dag,vag) do update set antal=antal+1", L.nu().strftime("%Y-%m-%d"), vag)
    except Exception as e:  # statistiken får aldrig stoppa sidan
        print("STATISTIKFEL", e, flush=True)


def med_skylt(p, r):
    """Vägen till skrivbordet, bara för den som är inloggad. Får aldrig sparas i en cache som besökare delar."""
    if r.status_code == 404:
        text = r.get_data(as_text=True)
    else:  # läser filen själv, så att webbläsarens sparade sida utan skylt inte används
        with open(safe_join(os.path.realpath(L.DATA / "aktuell"), p if p.endswith(".html") else p + "index.html"), encoding="utf-8") as f:
            text = f.read()
    fore = "<body>\n" + L.BANNER if L.TEST else "<body>"
    ny = Response(text.replace(fore, fore + "\n" + skylt("skrivbordet"), 1), status=404 if r.status_code == 404 else 200, mimetype="text/html")
    ny.headers["Cache-Control"] = "private, no-store"
    return ny


@app.get("/")
@app.get("/<path:p>")
def sajten(p=""):
    r = app.make_response(visa("aktuell", p))
    if r.status_code == 200 and r.mimetype == "text/html" and "Sec-Fetch-Dest" in request.headers and request.headers["Sec-Fetch-Dest"] != "document":
        return r  # visas inuti skrivbordet, räknas inte
    if g.vem and r.mimetype == "text/html" and r.status_code in (200, 304, 404):
        r = med_skylt(p, r)
    if r.status_code == 200 and r.mimetype == "text/html":
        rakna()
    return r


if __name__ == "__main__":  # python -m app.server lank Thomas
    if len(sys.argv) == 3 and sys.argv[1] == "lank":
        try:
            print(ny_lank(sys.argv[2]))
        except Fel as e:
            sys.exit(str(e))
    else:
        sys.exit("Användning: python -m app.server lank Nils|Martin|Thomas")
else:
    L.starta()
    kopia.starta()
