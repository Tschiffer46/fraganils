"""Kör: python3 -m unittest app.test_app"""
import base64, hashlib, json, os, pathlib, urllib.error,  subprocess, sys, tempfile, unittest
os.environ.update(DATA=tempfile.mkdtemp(), OSAKER_KAKA="1", TESTLAGE="1")
os.environ.pop("ANTHROPIC_API_KEY", None)
from . import innehall as I, lagring as L, server as S  # noqa: E402

ROT = pathlib.Path(__file__).resolve().parent.parent
H = {"X-Fraganils": "1"}


def klient(vem="Thomas"):
    c = S.app.test_client()
    vag = S.ny_lank(vem).replace(L.BAS_URL, "")
    assert c.get(vag).status_code == 200 and c.post(vag).status_code == 303
    return c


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
        self.j("POST", "lista/fundror", {"text": "Andra", "version": d["version"]}, 400)
        self.j("POST", f"angra/{r['id']}", {})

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
        self.assertIn("BERGA igen.", self.sida("/ortnamn/berga-2/"))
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
        s = self.j("GET", "start")["statistik"]
        self.assertEqual((s["idag"], s["manad"], s["mest"]), (3, 3, "Kävlinge"))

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

    def test_assistenten_av_utan_nyckel(self):
        self.assertFalse(self.j("GET", "start")["assistent"])
        self.j("POST", "assistent", {"text": "Hej"}, 400)


if __name__ == "__main__":
    unittest.main()
