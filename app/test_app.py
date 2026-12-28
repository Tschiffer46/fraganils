"""Kör: python3 -m unittest app.test_app"""
import base64, datetime, hashlib, json, os, pathlib, sqlite3, struct, subprocess, sys, tempfile, time, unittest, unittest.mock, urllib.error, zipfile
os.environ.update(DATA=tempfile.mkdtemp(), OSAKER_KAKA="1", TESTLAGE="1")
os.environ.pop("ANTHROPIC_API_KEY", None)
from . import innehall as I, kopia, lagring as L, platser as P, server as S  # noqa: E402

ROT = pathlib.Path(__file__).resolve().parent.parent
H = {"X-Fraganils": "1"}


def klient(vem="Thomas"):
    c = S.app.test_client()
    vag = S.ny_lank(vem).replace(L.BAS_URL, "")
    assert c.get(vag).status_code == 200 and c.post(vag).status_code == 303
    return c


def gpkg(fil, rader, srs=3006, falt=("ortnamn", "detaljtyp", "sockenstadnamn", "lanskod")):
    """En låtsasfil i samma format som Lantmäteriets. Raderna är (namn, typ, socken, län, öst, nord)."""
    c = sqlite3.connect(fil)
    c.execute("create table gpkg_contents(table_name text, data_type text)")
    c.execute("create table gpkg_geometry_columns(table_name text, column_name text, srs_id int)")
    c.execute("insert into gpkg_contents values('ortnamn','features')")
    c.execute("insert into gpkg_geometry_columns values('ortnamn','geom',?)", (srs,))
    c.execute(f"create table ortnamn(fid integer primary key, geom blob, {','.join(falt)})")
    for i, (*text, e, n) in enumerate(rader):
        punkt = struct.pack("<BIdd", 1, 1, e, n)
        if i % 3 == 1:  # MultiPoint med ram, för att prova båda varianterna
            punkt = struct.pack("<4d", e, e, n, n) + struct.pack("<BII", 1, 4, 1) + punkt
        c.execute("insert into ortnamn values(null,?,?,?,?,?)", (b"GP\0" + bytes([1 | (2 if i % 3 == 1 else 0)]) + struct.pack("<i", srs) + punkt, *text))
    c.commit()
    c.close()


REGISTER = [("Kävlinge", "BEBTX", "Kävlinge", "12", 383500, 6184500), ("Kävlinge", "BEBTÄTTX", "Kävlinge", "12", 383000, 6184000),
            ("Kävlinge", "BEBTX", "Fläckebo", "19", 570000, 6640000), ("Kävlinge", "BEBTX", "Hörby", "12", 420000, 6190000),
            ("Kävlingeån", "VATTDRTX", "Kävlinge", "12", 385000, 6183000), ("Kävlingeån", "VATTDRTX", "Löddeköpinge", "12", 379000, 6182000),
            ("Kävlinge kyrka", "KYRKATX", "Kävlinge", "12", 383200, 6184100), ("Lund", "BEBTÄTTX", "Lund", "12", 386000, 6175000)]
REGISTER += [("Berga", "BEBTX", f"Socken{i}", "08", 520000 + i * 5000, 6300000 + i * 3000) for i in range(20)] + [("Berga", "BEBTÄTTX", "Högsby", "08", 560000, 6340000)]


def las_register():
    with tempfile.TemporaryDirectory() as t:
        gpkg(t + "/a.gpkg", REGISTER)
        return P.las_in(t + "/a.gpkg")


class Test(unittest.TestCase):
    def setUp(self):
        S.SENASTE.clear()
        self.c = klient()

    def j(self, metod, vag, data=None, kod=200):
        r = self.c.open("/admin/api/" + vag, method=metod, json=data, headers=H)
        self.assertEqual(r.status_code, kod, r.get_data(as_text=True))
        return r.get_json()

    def sida(self, vag):
        r = self.c.get(vag)
        self.assertEqual(r.status_code, 200, vag)
        return r.get_data(as_text=True)

    def test_00_samma_sajt_som_i_dag(self):
        """Utan ändringar ska alla sidor vara identiska med dagens bygge, utom formulär och testbanner."""
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["cp", "-r", str(ROT / "kallkod"), t], check=True)
            subprocess.run([sys.executable, "-I", f"{t}/kallkod/build.py", "--base-url", L.BAS_URL], check=True, capture_output=True)
            facit = pathlib.Path(t) / "kallkod" / "dist"
            filer = lambda d: {str(p.relative_to(d)) for p in d.rglob("*") if p.is_file()}
            ny = (L.DATA / "aktuell").resolve()
            self.assertEqual(filer(facit), filer(ny))
            for f in filer(facit) - {"fraga/index.html", "robots.txt"}:
                b = (ny / f).read_bytes()
                if f.endswith(".html"):
                    self.assertIn(b"TESTVERSION", b)
                    b = b.replace(b"\n" + L.BANNER.encode(), b"")
                self.assertEqual((facit / f).read_bytes(), b, f)

    def test_skyltarna(self):
        for v, kod in (("/", 200), ("/ortnamn/kavlinge/", 200), ("/finns-inte", 404)):
            r = self.c.get(v)
            self.assertEqual((r.status_code, r.get_data(as_text=True).count("Till skrivbordet")), (kod, 1), v)
            self.assertIn("no-store", r.headers["Cache-Control"])
        # Inte i förhandsvisningen, och inte i skrivbordets egna rutor.
        self.assertNotIn("Till skrivbordet", self.c.get("/", headers={"Sec-Fetch-Dest": "iframe"}).get_data(as_text=True))
        self.assertIn("Till Qvistig", self.sida("/admin/"))
        L.TEST = False
        try:
            r = S.app.test_client().get("/")  # besökare ser ingen skylt
            self.assertNotIn("Till skrivbordet", r.get_data(as_text=True))
            # En inloggad som har besökarens sida sparad i webbläsaren får ändå skylten.
            r = self.c.get("/", headers={"If-None-Match": r.headers["ETag"]})
            self.assertEqual((r.status_code, "skylt-skrivbordet" in r.get_data(as_text=True)), (200, True))
        finally:
            L.TEST = True

    def test_last_utan_inloggning(self):
        c = S.app.test_client()
        for v in ("/", "/fraga/", "/admin/", "/admin/api/fragor", "/admin/prov/", "/admin/api/innehall.zip"):
            self.assertEqual(c.get(v).status_code, 401, v)
        self.assertEqual(c.post("/api/fraga", data={"namn": "X"}).status_code, 401)
        self.assertEqual(c.get("/halsa").status_code, 200)
        c.set_cookie("fraganils", "hittepå")
        self.assertEqual(c.get("/admin/api/start").status_code, 401)

    def test_skarpt_lage_ar_oppet_for_besokare(self):
        L.TEST = False
        try:
            c = S.app.test_client()
            self.assertEqual(c.get("/").status_code, 200)
            for v in ("/admin/", "/admin", "/admin/api/fragor", "/admin/prov/", "/admin/filer/admin.js"):
                self.assertEqual(c.get(v).status_code, 401, v)
        finally:
            L.TEST = True

    def test_lank_galler_en_gang(self):
        vag = S.ny_lank("Nils").replace(L.BAS_URL, "")
        a, b = S.app.test_client(), S.app.test_client()
        a.get(vag)
        self.assertEqual(a.post(vag).status_code, 303)
        self.assertEqual(b.get(vag).status_code, 410)
        self.assertEqual(b.post(vag).status_code, 410)

    def test_inloggningen_fornyas(self):
        L.kor("update sessioner set senast='2026-01-01 10:00:00', utgar=?", L.tid(L.nu() + S.datetime.timedelta(days=2)))
        r = self.c.get("/admin/api/start", headers={"User-Agent": "Mozilla/5.0 (Macintosh) Chrome/140 Safari/537"})
        self.assertIn("Max-Age=34560000", r.headers["Set-Cookie"])
        e = [x for x in self.j("GET", "utskick")["enheter"] if x["har"]]
        self.assertEqual((e[0]["vem"], e[0]["enhet"]), ("Thomas", "Mac, Chrome"))
        self.assertGreater(L.fraga("select utgar from sessioner where rowid=?", e[0]["id"])[0]["utgar"], L.tid(L.nu() + S.datetime.timedelta(days=390)))
        self.assertNotIn("Set-Cookie", self.c.get("/admin/api/start").headers)
        L.kor("update sessioner set utgar='2026-01-01 10:00:00', senast='2025-01-01 10:00:00'")
        self.assertEqual(self.c.get("/admin/api/start").status_code, 401)  # utgången förnyas inte

    def test_logga_ut_enhet(self):
        nils = klient("Nils")
        i = [e["id"] for e in self.j("GET", "utskick")["enheter"] if e["vem"] == "Nils"]
        self.assertEqual(nils.delete(f"/admin/api/enheter/{i[0]}", headers=H, json={}).status_code, 400)
        for x in i:
            self.j("DELETE", f"enheter/{x}", {})
        self.assertEqual(nils.get("/admin/api/start").status_code, 401)
        self.assertEqual(self.c.get("/admin/api/start").status_code, 200)

    def test_andringar_kraver_egen_sida(self):
        self.assertEqual(self.c.post("/admin/api/angra/1").status_code, 403)

    def test_nils_kan_inte_skapa_inloggningar(self):
        self.c = klient("Nils")
        self.j("POST", "lank", {"vem": "Thomas"}, 400)
        self.j("GET", "utskick", kod=400)

    def test_fraga_till_svar(self):
        r = self.c.post("/api/fraga", data={"typ": "fraga", "namn": "Hjärup", "var": "Skåne", "mer": "<b>Hej</b>", "fornamn": "Eva Ek", "epost": "eva@exempel.se"})
        self.assertEqual(r.status_code, 200)
        d = self.j("GET", "fragor")
        f = d["fragor"][0]
        self.assertEqual((f["namn"], f["fran"], f["status"], f["finns"]), ("Hjärup", "Eva Ek", "ny", []))
        text = "HJÄRUP (Hiærthorp 1300),av  mansnamnet 'Hiarth' ,så skriver jag."
        svar = {"text": text, "namn": "Hjärup", "plats": "Skåne", "former": "Hiærthorp 1300", "kallor": "SOL", "version": d["version"]}
        p = self.j("POST", f"fragor/{f['id']}/svar", {**svar, "prov": True})
        self.assertIn("Hjärup", self.sida(p["url"]))
        self.assertEqual(self.c.get("/ortnamn/hjarup/").status_code, 404)  # inte publicerat än
        self.assertEqual(self.j("GET", "fragor")["fragor"][0]["status"], "ny")
        r = self.j("POST", f"fragor/{f['id']}/svar", svar)
        s = self.sida("/ortnamn/hjarup/")
        self.assertIn("Eva Ek frågade", s)
        self.assertNotIn("eva@exempel.se", s)
        n = I.hitta(json.loads(L.las("ortnamn.json")[0]), "hjarup")
        self.assertEqual(n["sections"][0]["text"], text)  # ordagrant
        m = L.fraga("select * from utskick where till='eva@exempel.se'")
        self.assertEqual(len(m), 1)
        self.assertIn("inte skickat", m[0]["resultat"])
        self.assertIn(text, m[0]["text"])  # hela svaret följer med i mejlet
        self.j("POST", f"fragor/{f['id']}/svar", svar, 400)
        self.j("POST", f"angra/{r['id']}", {})
        self.assertEqual(self.c.get("/ortnamn/hjarup/").status_code, 404)
        self.assertEqual(self.j("GET", "fragor")["fragor"][0]["status"], "ny")

    def test_svar_pa_namn_som_finns(self):
        self.c.post("/api/fraga", data={"namn": "kävlinge", "fornamn": "Bo", "typ": "kommentar"})
        d = self.j("GET", "fragor")
        f = d["fragor"][0]
        self.assertEqual(f["finns"][0]["slug"], "kavlinge")
        self.j("POST", f"fragor/{f['id']}/svar", {"text": "Tillägg från provet.", "slug": "kavlinge", "version": d["version"]})
        self.assertIn("Tillägg från provet.", self.sida("/ortnamn/kavlinge/"))

    def test_skrappost(self):
        n = lambda: L.fraga("select count(*) as n from fragor")[0]["n"]
        fore = n()
        self.c.post("/api/fraga", data={"namn": "Köp nu", "webbplats": "http://x"})
        self.assertEqual(self.c.post("/api/fraga", data={"namn": "<script>"}).status_code, 400)
        self.assertEqual(self.c.post("/api/fraga", data={"namn": "A", "epost": "a@b.se\nBcc: c@d.se"}).status_code, 400)
        self.assertEqual(n(), fore)
        koder = [self.c.post("/api/fraga", data={"namn": "Ort"}).status_code for _ in range(9)]
        self.assertEqual(koder, [200] * 8 + [429])

    def test_limerick_och_fundra(self):
        for sort, sida in (("limerickar", "/limerickar/"), ("fundror", "/fundror/")):
            orig, _ = L.las(S.FILER[sort])
            d = self.j("GET", "lista/" + sort)
            r = self.j("POST", "lista/" + sort, {"text": "En rad om YSTAD\noch en till", "version": d["version"]})
            self.assertIn("En rad om YSTAD", self.sida(sida))
            e = self.j("GET", "lista/" + sort)
            self.assertEqual(len(e["poster"]), len(d["poster"]) + 1)
            i = 0 if sort == "fundror" else len(d["poster"])
            self.assertEqual(e["poster"][i]["text"], "En rad om YSTAD\noch en till")
            self.assertEqual(e["poster"][i]["nr"], "F05" if sort == "fundror" else "37")
            r2 = self.j("PUT", f"lista/{sort}/{i}", {"text": "Ändrad rad", "version": e["version"]})
            self.j("POST", f"angra/{r['id']}", {}, 400)  # nyaste först
            self.j("POST", f"angra/{r2['id']}", {})
            self.j("POST", f"angra/{r['id']}", {})
            self.assertEqual(L.las(S.FILER[sort])[0], orig)

    def test_andra_en_ror_inte_de_andra(self):
        for sort in ("limerickar", "fundror"):
            text = L.las(S.FILER[sort])[0]
            fore = I.stycken(sort, text)
            for i in (0, 7, len(fore) - 1):
                efter = I.stycken(sort, I.andra_stycke(sort, text, i, "Ny text"))
                for a, b in zip(fore, efter):
                    self.assertEqual(b["text"], "Ny text" if a is fore[i] else a["text"])
                    self.assertEqual(a["nr"], b["nr"])
                kvar = [s["text"] for s in I.stycken(sort, I.ta_bort_stycke(sort, text, i))]
                self.assertEqual(kvar, [s["text"] for j, s in enumerate(fore) if j != i])

    def test_nummer_i_texten_stoppas(self):
        d = self.j("GET", "lista/limerickar")
        r = self.j("POST", "lista/limerickar", {"text": "Rad ett\n12. rad två", "version": d["version"]}, 400)
        self.assertIn("nummer", r["fel"])

    def test_samtidig_andring_stoppas(self):
        d = self.j("GET", "lista/fundror")
        r = self.j("POST", "lista/fundror", {"text": "Första", "version": d["version"]})
        self.j("PUT", "lista/fundror/0", {"text": "Andra", "version": d["version"]}, 400)
        # En ny text skriver inte över något, så den går igenom ändå. Men samma text hamnar inte där två gånger.
        self.assertIn("finns redan", self.j("POST", "lista/fundror", {"text": "Första ", "version": d["version"]}, 400)["fel"])
        r2 = self.j("POST", "lista/fundror", {"text": "Tredje", "version": d["version"]})
        self.j("POST", f"angra/{r2['id']}", {})
        self.j("POST", f"angra/{r['id']}", {})

    def test_pagaende_arbete(self):
        u = {"nyckel": "ortnamn:ny", "vag": "#/ortnamn/ny", "rubrik": "Nytt ortnamn: Å", "data": '{"namn":"Å"}', "start": "[]", "ms": 1766860000000}
        self.j("PUT", "utkast", u)
        self.j("PUT", "utkast", {**u, "data": '{"namn":"Ål"}', "ms": u["ms"] + 5})
        self.j("PUT", "utkast", {**u, "data": '{"namn":"gammalt fönster"}', "ms": u["ms"] + 1})
        self.assertEqual([x["data"] for x in self.j("GET", "start")["utkast"]], ['{"namn":"Ål"}'])
        for fel in ({"vag": "https://ond.se"}, {"vag": "javascript:alert(1)"}, {"data": "[1]"}, {"data": "{"}, {"nyckel": ""}):
            self.j("PUT", "utkast", {**u, **fel}, 400)
        self.assertEqual(klient("Martin").get("/admin/api/start", headers=H).get_json()["utkast"], [])
        self.j("DELETE", "utkast", {"nyckel": "ortnamn:ny"})
        self.assertEqual(self.j("GET", "start")["utkast"], [])

    def test_varning_nar_nattkopian_inte_gar(self):
        L.kor("delete from kopior")
        self.assertIsNone(kopia.fel())
        L.kor("insert into kopior(nar,resultat) values(?,?)", L.tid(L.nu() - datetime.timedelta(hours=40)), "Klart: databasen sparad")
        self.assertIn("inte kopierats sedan", kopia.fel())
        L.kor("insert into kopior(nar,resultat) values(?,?)", L.tid(), "Klart: databasen sparad")
        self.assertIsNone(kopia.fel())
        L.kor("insert into kopior(nar,resultat) values(?,?)", L.tid(), "Misslyckades (401)")
        self.assertIn("misslyckades (401)", kopia.fel())
        self.assertIsNone(klient("Nils").get("/admin/api/start", headers=H).get_json()["kopiafel"])
        L.kor("delete from kopior")

    def test_minifakta_ortnamn_text_utvalt(self):
        d = self.j("GET", "lista/minifakta")
        self.j("POST", "lista/minifakta", {"title": "Prov", "cat": "ord", "text": "Provtext & mer", "version": d["version"]})
        self.assertIn("Provtext &amp; mer", self.sida("/mini-fakta/"))
        self.j("POST", "lista/minifakta", {"title": "Prov", "cat": "../x", "text": "a"}, 400)
        d = self.j("GET", "ortnamn/kavlinge")
        self.j("PUT", "ortnamn/kavlinge", {**d, "texter": d["texter"][:-1] + ["Helt ny text."]})
        self.assertIn("Helt ny text.", self.sida("/ortnamn/kavlinge/"))
        self.j("PUT", "ortnamn/kavlinge", {**self.j("GET", "ortnamn/kavlinge"), "former": "utan årtal"}, 400)
        self.j("POST", "ortnamn", {"namn": "Berga", "plats": "Småland", "text": "BERGA av 'berg'."})
        self.j("POST", "ortnamn", {"namn": "Berga", "plats": "Uppland", "text": "BERGA igen."})
        self.assertIn("BERGA igen.", self.sida("/ortnamn/berga-uppland/"))
        d = self.j("GET", "text/bakom_namnet")
        self.j("PUT", "text/bakom_namnet", {"text": d["text"] + "\n\nNY RAD I PROVET HÄR", "version": d["version"]})
        self.assertIn("provet", self.sida("/bakom-namnet/").lower())
        d = self.j("GET", "utvalt")
        self.j("PUT", "utvalt", {**d, "fundra": "Utvald provfundra"})
        self.assertIn("Utvald provfundra", self.sida("/"))

    def test_alla_ortnamn_gar_att_spara_oandrade(self):
        text = L.las("ortnamn.json")[0]
        namn = json.loads(text)
        fore = json.dumps(namn)
        for n in list(namn):
            I.andra_ortnamn(namn, n["slug"], {"texter": [s["text"] for s in n["sections"]], "plats": n["region"], "former": I.former_text(n["old_forms"])})
        self.assertEqual(json.loads(fore), namn)

    def test_statistik_utan_kakor(self):
        W = {"User-Agent": "Mozilla/5.0"}
        L.kor("delete from besok")
        for v, ua in (("/ortnamn/kavlinge/", W), ("/ortnamn/kavlinge/", W), ("/", W), ("/", {"User-Agent": "Googlebot"}), ("/finns-inte", W), ("/static/site.css", W), ("/", {**W, "Sec-Fetch-Dest": "iframe"})):
            self.c.get(v, headers=v and ua)
        self.c.get("/ortnamn/", headers={**W, "Referer": L.BAS_URL + "/"})  # klick inne på sidan är inget nytt besök
        s = self.j("GET", "start")["statistik"]
        self.assertEqual((s["sidor"], s["besok"], s["mest"]), (4, 3, {"namn": "Kävlinge", "antal": 2}))

    def test_anteckningar_och_samtal_ar_privata(self):
        self.j("PUT", "anteckningar", {"text": "Hemligt"})
        L.kor("insert into assistent(samtal,fraga,status,vem,nar) values(1,'x','klar','Thomas','2026-01-01')")
        self.assertEqual(self.j("GET", "anteckningar")["text"], "Hemligt")
        self.assertEqual(len(self.j("GET", "assistent")["samtal"]), 1)
        self.c = klient("Martin")
        self.assertEqual(self.j("GET", "anteckningar")["text"], "")
        self.assertEqual(self.j("GET", "assistent")["samtal"], [])

    def test_kopia_till_github(self):
        lager, refs, anrop = {}, {}, []

        def gh(metod, vag, data=None):
            anrop.append((metod, vag))
            if metod == "GET" and vag.startswith("git/ref/"):
                if "x" not in refs:
                    raise urllib.error.HTTPError(vag, 404, "", {}, None)
                return {"object": {"sha": refs["x"]}}
            if metod == "GET":
                return {"tree": {"sha": lager[vag.split("/")[-1]]["tree"]}}
            if vag.startswith("git/refs"):
                self.assertTrue((data.get("ref") or vag).endswith("heads/innehall-test"))
                refs["x"] = data["sha"]
                return {}
            sha = hashlib.sha1(json.dumps(data, sort_keys=True).encode()).hexdigest()
            lager[sha] = data
            return {"sha": sha}
        self.c.post("/api/fraga", data={"namn": "Ort", "epost": "hemlig@exempel.se"})
        orig, S.kopia._gh = S.kopia._gh, gh
        os.environ["GITHUB_KOPIA_NYCKEL"] = "prov"
        try:
            self.assertIn("innehall-test", S.kopia.till_github())
            self.assertEqual(S.kopia.till_github(), "inget nytt att kopiera")
            allt = b"".join(base64.b64decode(b["content"]) for b in lager.values() if "content" in b)
            self.assertIn("KÄVLINGE".encode(), allt)
            self.assertNotIn(b"hemlig@exempel.se", allt)
            self.j("POST", "kopia", {})
            self.assertIn("inget nytt", self.j("GET", "utskick")["kopior"][0]["resultat"])
        finally:
            S.kopia._gh = orig
            del os.environ["GITHUB_KOPIA_NYCKEL"]
        self.assertEqual(len(list((L.DATA / "kopior").glob("*.db"))), 1)

    def test_samma_eller_annat_ursprung(self):
        fore = len(json.loads(L.las("ortnamn.json")[0]))
        self.j("POST", "ortnamn", {"namn": "Kista", "slug": "kista", "text": "Samma ursprung, mer text."})
        self.assertEqual(len(json.loads(L.las("ortnamn.json")[0])), fore)
        self.assertIn("Samma ursprung, mer text.", self.sida("/ortnamn/kista/"))
        self.j("POST", "ortnamn", {"namn": "Kista", "slug": "", "text": "En annan Kista."})
        self.assertIn("En annan Kista.", self.sida("/ortnamn/kista-2/"))
        self.assertIn("Samma ursprung, mer text.", self.sida("/ortnamn/kista/"))

    def test_register_las_in(self):
        self.assertEqual(las_register(), len(REGISTER))
        with tempfile.TemporaryDirectory() as t:
            gpkg(t + "/b.gpkg", REGISTER[:3], falt=("NAMN", "OBJEKTTYP", "sockennamn", "kommunkod"))
            with zipfile.ZipFile(t + "/b.zip", "w") as z:
                z.write(t + "/b.gpkg", "ortnamn_sverige.gpkg")
            self.assertEqual(P.las_in(t + "/b.zip"), 3)
            las_register()
            gpkg(t + "/c.gpkg", REGISTER, srs=3021)
            pathlib.Path(t + "/d.gpkg").write_text("<html>Logga in</html>")
            gpkg(t + "/e.gpkg", REGISTER, falt=("a", "b", "c", "d"))
            for f in "cde":
                with self.assertRaises(I.Fel):
                    P.las_in(f"{t}/{f}.gpkg")
            self.assertEqual(P.antal(), len(REGISTER))  # den gamla listan gäller fortfarande
        self.assertEqual([p.name for p in L.DATA.iterdir() if p.name.startswith("tmp")], [])

    def test_platser_samma_annat_vet_ej(self):
        las_register()
        L.spara("ortnamn.json", (ROT / "kallkod/content/ortnamn.json").read_text(encoding="utf-8"), None, "Thomas", "prov")
        text = L.las("ortnamn.json")[0]
        n = I.hitta(json.loads(text), "kavlinge")
        d = self.j("GET", "ortnamn/kavlinge/platser")
        r = d["rader"]
        # Tätorten i Skåne är huvudpost, Västmanland nämns i texten, dubbletterna är borta och kyrkan är inte med.
        self.assertEqual([(p["namn"], p["socken"]) for p in r], [("Kävlinge", "Kävlinge"), ("Kävlinge", "Hörby"), ("Kävlinge", "Fläckebo"), ("Kävlingeån", "Löddeköpinge")])
        self.assertTrue(r[0]["huvud"] and d["gissat"])
        vast = next(p for p in r if p["socken"] == "Fläckebo")
        self.assertEqual(vast["namns"], "Västmanland")
        val = {"huvud": d["huvud"], "p:" + vast["id"]: "samma", "p:" + r[-1]["id"]: "annat"}
        p = self.j("PUT", "ortnamn/kavlinge/platser", {**val, "version": d["version"], "prov": True})
        self.assertIn("Förklaringen gäller också", self.sida(p["url"]))
        self.assertNotIn("Förklaringen gäller också", self.sida("/ortnamn/kavlinge/"))
        h = self.j("PUT", "ortnamn/kavlinge/platser", {**val, "version": d["version"]})
        s = self.sida("/ortnamn/kavlinge/")
        self.assertIn("Kävlinge i Fläckebo, Västmanlands län", s)
        self.assertNotIn("Vet ej", s)
        self.assertEqual(I.hitta(json.loads(L.las("ortnamn.json")[0]), "kavlinge")["sections"], n["sections"])  # texten är orörd
        e = self.j("GET", "ortnamn/kavlinge/platser")
        self.assertFalse(e["gissat"])
        self.assertEqual({p["val"] for p in e["rader"]}, {"", "samma", "annat"})
        # Markeringarna finns kvar även om registret försvinner.
        P._fil().unlink()
        self.assertEqual(len(self.j("GET", "ortnamn/kavlinge/platser")["rader"]), 3)
        self.j("PUT", "ortnamn/kavlinge/platser", {"huvud": "x|1|2"}, 400)
        self.j("PUT", "ortnamn/kavlinge/platser", {"huvud": d["huvud"], "p:x|1|2": "samma"}, 400)
        self.j("POST", f"angra/{h['id']}", {})
        self.assertEqual(L.las("ortnamn.json")[0], text)

    def test_flyttad_plats_i_nyare_fil(self):
        n = {"name": "Kävlinge", "sections": [{"text": "KÄVLINGE, Skåne"}], "platser": {"huvud": None, "annat": [], "samma": [
            {"namn": "Kävlinge", "typ": "by, gård eller annan bebyggelse", "socken": "Fläckebo", "lan": "Västmanlands län", "e": 570300, "n": 6640100}]}}
        las_register()
        self.assertEqual([p["val"] for p in P.lista(n)["rader"] if p["socken"] == "Fläckebo"], ["samma"])

    def test_ny_fraga_om_en_viss_plats(self):
        las_register()
        self.c.post("/api/fraga", data={"namn": "Kävlinge", "var": "Västmanland", "fornamn": "Bo"})
        f = self.j("GET", "fragor")["fragor"][0]
        d = self.j("GET", "ortnamn/kavlinge/platser?plats=V%C3%A4stmanland")
        self.assertEqual(d["rader"][0]["socken"], "Fläckebo")  # den frågan gäller står först
        svar = {"text": "En annan förklaring här.", "namn": "Kävlinge", "plats": "Västmanland", "slug": "", "finns": "kavlinge", "plats_id": d["rader"][0]["id"]}
        fore = self.sida("/ortnamn/kavlinge/")
        self.j("POST", f"fragor/{f['id']}/svar", {**svar, "plats_id": d["huvud"], "slug": "kavlinge", "prov": True})
        h = self.j("POST", f"fragor/{f['id']}/svar", svar)
        self.assertIn("En annan förklaring här.", self.sida("/ortnamn/kavlinge-vastmanland/"))
        self.assertEqual(fore.split("<nav class=\"related")[0], self.sida("/ortnamn/kavlinge/").split("<nav class=\"related")[0])
        namn = json.loads(L.las("ortnamn.json")[0])
        self.assertEqual(I.hitta(namn, "kavlinge")["platser"]["annat"][0]["socken"], "Fläckebo")
        self.assertEqual(I.hitta(namn, "kavlinge-vastmanland")["platser"]["huvud"]["socken"], "Fläckebo")
        self.j("POST", f"angra/{h['id']}", {})
        h = self.j("POST", f"fragor/{f['id']}/svar", {**svar, "slug": "kavlinge"})
        s = self.sida("/ortnamn/kavlinge/")
        self.assertIn("En annan förklaring här.", s)
        self.assertIn("Fläckebo, Västmanlands län", s)
        self.j("POST", f"angra/{h['id']}", {})

    def test_ny_sida_stjal_inte_lankarna(self):
        """Skriver Nils KÄVLINGE i en annan text ska länken gå till den gamla sidan även när ett nytt Kävlinge finns."""
        h1 = self.j("POST", "ortnamn", {"namn": "Provort", "text": "Se KÄVLINGE."})
        h2 = self.j("POST", "ortnamn", {"namn": "Kävlinge", "slug": "", "plats": "Halland", "text": "Annan."})
        self.assertIn("ortnamn/kavlinge/\">KÄVLINGE", self.sida("/ortnamn/provort/"))
        for h in (h2, h1):
            self.j("POST", f"angra/{h['id']}", {})

    def test_skicka_lanken_och_fraga_martin(self):
        self.c.post("/api/fraga", data={"namn": "Kävlinge", "fornamn": "Pia", "epost": "pia@exempel.se"})
        f = self.j("GET", "fragor")["fragor"][0]
        self.assertEqual(f["finns"][0]["ar"], "2020")
        text = L.las("ortnamn.json")
        self.j("POST", f"fragor/{f['id']}/lank", {"slug": "kavlinge"})
        self.assertEqual(L.las("ortnamn.json"), text)
        self.assertIn("/ortnamn/kavlinge/", L.fraga("select text from utskick where till='pia@exempel.se'")[0]["text"])
        self.j("POST", f"fragor/{f['id']}/lank", {"slug": "kavlinge"}, 400)
        self.j("POST", "martin", {"text": "Hur gör jag?"})
        self.assertEqual(L.fraga("select till, resultat from utskick order by id desc limit 1")[0], {"till": "Martin", "resultat": "inte skickat (testläge)"})
        self.j("POST", "martin", {"text": " "}, 400)

    def test_ordning_i_ortnamnslistan(self):
        L.kor("update fragor set status='undanlagd' where status='ny'")
        self.c = klient("Nils")
        d = self.j("GET", "ortnamn/tyreso") if any(n["slug"] == "tyreso" for n in self.j("GET", "ortnamn")["namn"]) else None
        slug = "tyreso" if d else "kista"
        d = d or self.j("GET", "ortnamn/kista")
        h = self.j("PUT", f"ortnamn/{slug}", {**d, "plats": "Provplats"})
        self.c.post("/api/fraga", data={"namn": "Kävlinge"})
        n = self.j("GET", "ortnamn")["namn"]
        self.assertEqual((n[0]["slug"], n[0]["ny"], n[1]["slug"], n[1]["senast"]), ("kavlinge", True, slug, True))
        self.j("POST", f"angra/{h['id']}", {})

    def test_flytten(self):
        """Provdata försvinner, texterna från main hämtas in, inloggning och anteckningar ligger kvar."""
        from app import flytta as F
        original = (ROT / "kallkod/content/ortnamn.json").read_text(encoding="utf-8")
        las_register()
        self.c.post("/api/fraga", data={"namn": "Provfråga"})
        self.j("POST", "ortnamn", {"namn": "Bara i test", "text": "Prov."})
        d = self.j("GET", "ortnamn/kavlinge/platser")
        v = next(p for p in d["rader"] if p["socken"] == "Fläckebo")
        self.j("PUT", "ortnamn/kavlinge/platser", {"huvud": d["huvud"], "p:" + v["id"]: "samma"})
        fore = L.las("ortnamn.json")
        r = F.flytta()
        self.assertIn("Ortnamn som bara finns i testversionen försvinner: Bara i test", r)
        self.assertEqual(L.las("ortnamn.json"), fore)
        F.flytta(gor=True, behall=True)
        n = json.loads(L.las("ortnamn.json")[0])
        self.assertEqual(I.hitta(n, "kavlinge").pop("platser")["samma"][0]["socken"], "Fläckebo")
        self.assertEqual(n, json.loads(original))
        F.flytta(gor=True)
        self.assertEqual(L.las("ortnamn.json")[0], original)
        self.assertEqual([L.fraga(f"select count(*) as n from {t}")[0]["n"] for t in F.TOMS], [0] * len(F.TOMS))
        self.assertEqual(self.j("GET", "start")["vem"], "Thomas")
        self.assertEqual(self.c.get("/ortnamn/bara-i-test/").status_code, 404)
        self.assertEqual(len(list(L.DATA.glob("fore-flytten-*.db"))), 2)
        self.j("PUT", "anteckningar", {"text": "Kvar"})
        L.kor("insert into utkast(vem,nyckel,data) values('Nils','skriv:x','{}')")
        F.flytta(borja_om=True)
        self.assertEqual(len(L.fraga("select 1 from utkast where nyckel='skriv:x'")), 1)
        F.flytta(gor=True, borja_om=True)
        L.TEST = False
        try:
            self.assertRaises(L.Fel, F.flytta, gor=True)
        finally:
            L.TEST = True
        self.assertEqual([L.fraga(f"select count(*) as n from {t}")[0]["n"] for t in F.BORJA_OM], [0, 0, 0])
        self.assertEqual(len(L.fraga("select 1 from anteckningar where text='Kvar'")), 1)

    def test_gamla_domaner_skickas_vidare(self):
        L.TEST, bas, L.BAS_URL = False, L.BAS_URL, "https://fraganils.se"
        try:
            for h in ("www.fraganils.se", "qvistig.se", "www.qvistig.se", "test.fraganils.se"):
                r = self.c.get("/ortnamn/kavlinge/?a=1", headers={"Host": h})
                self.assertEqual((r.status_code, r.headers["Location"]), (301, "https://fraganils.se/ortnamn/kavlinge/?a=1"))
                self.assertEqual(self.c.get("/", headers={"Host": h}).headers["Location"], "https://fraganils.se/")
            self.assertEqual(self.c.get("/", headers={"Host": "fraganils.se"}).status_code, 200)
        finally:
            L.TEST, L.BAS_URL = True, bas

    def test_kod_i_text_stoppas(self):
        self.j("POST", "ortnamn", {"namn": "Skurk", "text": "x</script><script>alert(1)</script>"}, 400)

    def test_misslyckat_bygge_andrar_inget(self):
        fore, sajt = L.las("site.json"), (L.DATA / "aktuell").resolve()
        with self.assertRaises(I.Fel):
            L.spara("site.json", "{trasig", None, "Thomas", "prov")
        self.assertEqual(L.las("site.json"), fore)
        self.assertEqual((L.DATA / "aktuell").resolve(), sajt)

    def test_kan_inte_lasa_utanfor_sajten(self):
        for v in ("/../fraganils.db", "/%2e%2e/fraganils.db", "/..%2ffraganils.db", "/admin/prov/..%2f..%2ffraganils.db", "/admin/filer/..%2fserver.py", "//etc/passwd"):
            self.assertNotEqual(self.c.get(v).status_code, 200, v)

    def lat_svara(self, svar="Klart."):
        """En låtsad assistent. Returnerar det den har fått läsa."""
        fatt = []

        def lats(samtal, text, steg=None):
            fatt.append(text)
            if isinstance(svar, Exception):
                raise svar
            return svar, []
        forr, S.assistent._fraga_claude = S.assistent._fraga_claude, lats
        os.environ["ANTHROPIC_API_KEY"] = "prov"
        L.kor("delete from assistent")

        def ater():
            S.assistent._fraga_claude = forr
            os.environ.pop("ANTHROPIC_API_KEY", None)
        self.addCleanup(ater)
        return fatt

    def klar(self, samtal):
        for _ in range(200):
            r = self.j("GET", f"assistent?samtal={samtal}")["samtal"]
            if all(x["status"] != "pågår" for x in r):
                return r
            time.sleep(.02)
        self.fail("assistenten blev aldrig klar")

    def ny_fraga(self, **f):
        self.c.post("/api/fraga", data={"fornamn": "Petra", **f})
        return self.j("GET", "fragor")["fragor"][0]["id"]

    def test_underlaget_tas_fram_en_gang(self):
        fatt = self.lat_svara()
        i = self.ny_fraga(namn="Provhult", var="Skåne", mer="Hette det något annat förr?")
        u = self.j("POST", "underlag", {"fraga": i})
        self.assertFalse(u["valj"])
        self.klar(u["samtal"])
        self.assertEqual(self.j("POST", "underlag", {"fraga": i})["samtal"], u["samtal"])
        self.assertEqual(len(fatt), 1)
        self.assertIn("Provhult (Skåne)", fatt[0])
        self.assertIn("Hette det något annat förr?", fatt[0])
        # Samma samtal fortsätter, och assistenten får med Nils text.
        self.j("POST", "assistent", {"text": "Stämmer det?", "samtal": u["samtal"], "nilstext": "Mitt utkast."})
        r = self.klar(u["samtal"])
        self.assertEqual([x["fraga"] for x in r][1:], ["Stämmer det?"])
        self.assertIn("Mitt utkast.", fatt[1])
        # Någon annan ser inte samtalet, och får ett eget.
        self.c = klient("Martin")
        self.assertEqual(self.j("GET", f"assistent?samtal={u['samtal']}")["samtal"], [])
        self.assertNotEqual(self.j("POST", "underlag", {"fraga": i})["samtal"], u["samtal"])

    def test_kommentar_vantar_pa_knappen(self):
        las_register()
        fatt = self.lat_svara()
        i = self.ny_fraga(namn="Provtorp", var="Skåne", mer="Jag tror något annat.", typ="kommentar")
        u = self.j("POST", "underlag", {"fraga": i})
        self.assertEqual((u["vantar"], u["valj"], u["samtal"], fatt), (True, False, None, []))
        # Nils kan fråga något direkt. Assistenten får veta vad det gäller, och samtalet hittas igen.
        s = self.j("POST", "assistent", {"text": "Kan det stämma?", "fraga": i, "nilstext": "Mitt svar."})["samtal"]
        self.klar(s)
        for bit in ("Provtorp (Skåne)", "Jag tror något annat.", "Kan det stämma?", "Mitt svar."):
            self.assertIn(bit, fatt[0])
        u = self.j("POST", "underlag", {"fraga": i})
        self.assertEqual((u["vantar"], u["samtal"]), (True, s))
        # Knappen startar underlaget i samma samtal, en gång.
        for _ in range(2):
            u = self.j("POST", "underlag", {"fraga": i, "starta": True})
            self.assertEqual((u["vantar"], u["samtal"]), (False, s))
            self.klar(s)
        self.assertEqual(len(fatt), 2)
        self.assertFalse(self.j("POST", "underlag", {"fraga": i})["vantar"])
        # Finns namnet på flera platser väljer Nils när han trycker på knappen, inte förr.
        i = self.ny_fraga(namn="Berga", typ="kommentar")
        self.assertFalse(self.j("POST", "underlag", {"fraga": i})["valj"])
        self.assertTrue(self.j("POST", "underlag", {"fraga": i, "starta": True})["valj"])
        self.assertEqual(len(fatt), 2)

    def test_avisering_sager_svara_via_lanken(self):
        i = self.ny_fraga(namn="Avisby", mer="Vad betyder det?")
        m = L.fraga("select * from utskick order by id desc limit 1")[0]["text"]
        self.assertIn("SVARA INTE PÅ DET HÄR MEJLET", m)
        self.assertIn(f"{L.BAS_URL}/admin/#/fragor/{i}\n", m)
        self.assertLess(m.index("SVARA INTE"), m.index("Vad betyder det?"))
        # Skarpt: ett svar på aviseringen går till Martin.
        skickat = []

        class Post:
            def __init__(self, *a, **k): pass
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def starttls(self): pass
            def login(self, *a): pass
            def send_message(self, m): skickat.append(m)
        miljo = {"SMTP_VARD": "x", "SMTP_ANVANDARE": "svar@exempel.se", "SMTP_LOSENORD": "x", "MARTIN_EPOST": "martin@exempel.se", "AVISERING_TILL": "nils@exempel.se"}
        with unittest.mock.patch.dict(os.environ, miljo), unittest.mock.patch.object(S.smtplib, "SMTP", Post), unittest.mock.patch.object(L, "TEST", False):
            self.ny_fraga(namn="Avisby", mer="Igen")
            for _ in range(200):
                if skickat:
                    break
                time.sleep(.02)
        self.assertRegex(skickat[0]["Message-ID"], r"^<.+@exempel\.se>$")
        self.assertIsNotNone(skickat[0]["Date"].datetime.tzinfo)
        self.assertEqual((skickat[0]["To"], skickat[0]["Reply-To"]), ("nils@exempel.se", "martin@exempel.se"))

    def test_plats_valjs_innan_assistenten_borjar(self):
        las_register()
        fatt = self.lat_svara()
        for beg in ({"namn": "Berga"}, {"fraga": self.ny_fraga(namn="Berga")}):
            u = self.j("POST", "underlag", beg)
            self.assertEqual((u["valj"], u["samtal"], len(u["platser"])), (True, None, 21), beg)
        self.assertEqual(fatt, [])
        p = u["platser"][3]
        u = self.j("POST", "underlag", {**beg, "plats_id": p["id"]})
        self.klar(u["samtal"])
        self.assertIn(p["socken"], fatt[0])
        igen = self.j("POST", "underlag", beg)  # valet är sparat
        self.assertEqual((igen["valj"], igen["samtal"], igen["plats_id"]), (False, u["samtal"], p["id"]))
        self.assertEqual(len(fatt), 1)
        u = self.j("POST", "underlag", {"namn": "Berga", "plats_id": "-"})
        self.klar(u["samtal"])
        self.assertEqual((u["valj"], u["plats_id"]), (False, ""))
        self.assertTrue(self.j("POST", "underlag", {"namn": "Berga"})["valj"])
        # En enda träff, eller en tydlig ledtråd, behöver inget val.
        self.assertFalse(self.j("POST", "underlag", {"namn": "Lund"})["valj"])
        self.assertFalse(self.j("POST", "underlag", {"fraga": self.ny_fraga(namn="Kävlinge", var="Skåne")})["valj"])

    def test_gar_att_skriva_utan_assistent(self):
        u = self.j("POST", "underlag", {"namn": "Kävlinge", "plats_id": "-"})  # ingen nyckel på servern
        self.assertIsNone(u["samtal"])
        self.assertIn("inte inkopplad", u["fel"])
        self.assertTrue(u["finns"][0]["texter"][0])
        self.j("POST", "underlag", {"namn": " "}, 400)
        self.j("POST", "underlag", {"fraga": 99999}, 400)
        fatt = self.lat_svara(RuntimeError("nere"))
        s = self.j("POST", "underlag", {"namn": "Provby"})["samtal"]
        self.assertEqual(self.klar(s)[0]["status"], "fel")
        self.j("POST", "underlag", {"namn": "Provby"})
        self.assertEqual(len(fatt), 1)  # försöker inte igen av sig självt
        self.assertEqual(self.j("POST", "underlag", {"namn": "Provby", "igen": True})["samtal"], s)
        self.assertEqual(len(self.klar(s)), 1)
        self.assertEqual(len(fatt), 2)

    def test_assistenten_av_utan_nyckel(self):
        self.assertFalse(self.j("GET", "start")["assistent"])
        self.j("POST", "assistent", {"text": "Hej"}, 400)


if __name__ == "__main__":
    unittest.main()
