"""Kontrollerar den byggda webbplatsen i kallkod/dist/ innan den publiceras.

- Alla interna länkar och bilder (href/src) pekar på filer som finns.
- Inga bilder är större än MAX_BILD_KB (stora bilder gör sidan långsam).
- Varje HTML-sida har en <title>.

Körs av GitHub Actions på varje pull request. Lokalt: python3 -I scripts/kontrollera.py
Avslutar med felkod 1 om något är fel, så att pull requesten blir röd.
"""
import pathlib, sys
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "kallkod" / "dist"
MAX_BILD_KB = 600
BILDTYPER = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif"}


class Lankar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lankar, self.har_titel = [], False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.har_titel = True
        for namn, varde in attrs:
            if namn in ("href", "src") and varde:
                self.lankar.append(varde)


def ar_intern(url):
    delar = urlsplit(url)
    return not (delar.scheme or delar.netloc or url.startswith(("#", "mailto:", "tel:", "javascript:", "data:")))


def finns(sida, url):
    vag = unquote(urlsplit(url).path)
    if not vag:
        return True
    mal = (DIST / vag.lstrip("/")) if vag.startswith("/") else (sida.parent / vag)
    mal = mal.resolve()
    if mal.is_dir():
        mal = mal / "index.html"
    return mal.exists()


def main():
    if not DIST.exists():
        print("Hittar inte kallkod/dist/ – kör först: python3 -I kallkod/build.py")
        return 1
    fel = []
    sidor = sorted(DIST.rglob("*.html"))
    for sida in sidor:
        p = Lankar()
        p.feed(sida.read_text(encoding="utf-8"))
        namn = sida.relative_to(DIST)
        if not p.har_titel:
            fel.append(f"{namn}: saknar <title>")
        for url in p.lankar:
            if ar_intern(url) and not finns(sida, url):
                fel.append(f"{namn}: länken/bilden '{url}' pekar på något som inte finns")
    for bild in DIST.rglob("*"):
        if bild.suffix.lower() in BILDTYPER:
            kb = bild.stat().st_size // 1024
            if kb > MAX_BILD_KB:
                fel.append(f"{bild.relative_to(DIST)}: bilden är {kb} kB, max är {MAX_BILD_KB} kB – förminska den")
    if fel:
        print(f"Hittade {len(fel)} problem:\n")
        for f in fel[:200]:
            print(" - " + f)
        return 1
    print(f"Allt ser bra ut: {len(sidor)} sidor kontrollerade.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
