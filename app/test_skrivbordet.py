"""Öppnar skrivbordets sidor i Chrome och stoppar om något går sönder i JavaScript.

Kör: python3 -m app.test_skrivbordet (kräver playwright och Chrome, eller CHROME=sökvägen till webbläsaren)
"""
import os, sys, tempfile, threading
PORT = 8124
os.environ.update(DATA=tempfile.mkdtemp(), OSAKER_KAKA="1", TESTLAGE="1", BAS_URL=f"http://127.0.0.1:{PORT}")
os.environ.pop("ANTHROPIC_API_KEY", None)
from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402
from . import lagring as L, server as S  # noqa: E402

SIDOR = ["", "fragor", "fragor/1", "ortnamn", "ortnamn/ny", "ortnamn/kavlinge", "texter", "text/bakom_namnet", "limerickar", "limerickar/ny", "utvalt", "historik", "anteckningar", "martin"]


def main():
    L.kor("insert into fragor(typ,namn,plats,mer,fran,epost,nar) values('fraga','Kävlinge','Skåne','Vad betyder det?','Eva','',?)", L.tid())
    threading.Thread(target=make_server("127.0.0.1", PORT, S.app, threaded=True).serve_forever, daemon=True).start()
    fel = []
    with sync_playwright() as p:
        val = {"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {"channel": "chrome"}
        s = p.chromium.launch(**val).new_page()
        s.on("pageerror", lambda e: fel.append(f"{s.url}: {e}"))
        s.goto(S.ny_lank("Nils"))
        s.click("button")
        s.wait_for_selector(".halsning")
        for bredd in (1440, 390):
            s.set_viewport_size({"width": bredd, "height": 800})
            for sida in SIDOR:
                s.goto(f"{L.BAS_URL}/admin/#/{sida}")
                s.reload()
                try:
                    s.wait_for_selector("#vy h1", timeout=15000)
                except Exception:
                    fel.append(f"#/{sida}: sidan visades inte")
                    continue
                if "Det gick inte" in s.inner_text("#vy"):
                    fel.append(f"#/{sida}: {s.inner_text('#vy')[:200]}")
                if s.evaluate("document.documentElement.scrollWidth > innerWidth"):
                    fel.append(f"#/{sida}: sidan är bredare än skärmen vid {bredd} punkter")
    print("\n".join(fel) or f"Skrivbordet ser bra ut: {len(SIDOR)} sidor öppnade i två bredder.")
    return 1 if fel else 0


if __name__ == "__main__":
    sys.exit(main())
