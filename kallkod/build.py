"""Qvistig v1 – static site generator.

Reads content/ (place names as JSON, long texts as .txt) and writes a static site to dist/.
Usage: python3 -I build.py [--base-url https://fraganils.se]
"""
import json, re, sys, shutil, html, unicodedata, datetime, pathlib
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = pathlib.Path(__file__).resolve().parent
CONTENT, TPL, STATIC, DIST = ROOT / "content", ROOT / "templates", ROOT / "static", ROOT / "dist"
BASE_URL = "https://fraganils.se"
if "--base-url" in sys.argv:
    BASE_URL = sys.argv[sys.argv.index("--base-url") + 1].rstrip("/")
TODAY = datetime.date.today().isoformat()

site = json.loads((CONTENT / "site.json").read_text(encoding="utf-8"))
# E-postadressen till formuläret ligger inte i repot (det är publikt). Den sätts vid bygget
# från GitHub-secret FRAGA_EPOST. Lokalt: FRAGA_EPOST=namn@exempel.se python3 -I build.py
import os
site["email"] = os.environ.get("FRAGA_EPOST", "").strip() or site.get("email", "") or "@"
names = json.loads((CONTENT / "ortnamn.json").read_text(encoding="utf-8"))
events = json.loads((CONTENT / "historia.json").read_text(encoding="utf-8"))

# ---------- helpers ----------
def slugify(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

def rel(depth):
    return "../" * depth if depth else "./"

ALLCAPS = re.compile(r"\b([A-ZÅÄÖÆØÉ][A-ZÅÄÖÆØÉ\-]{3,})\b")
by_upper = {n["name"].upper(): n["slug"] for n in names}
for n in names:
    for a in n.get("aliases", []):
        by_upper.setdefault(a.upper(), n["slug"])

def fornamn(s):
    """First name only, for privacy: 'Tom Jacobsen' -> 'Tom', 'Bertil H.' -> 'Bertil'."""
    if not s:
        return s
    s = s.strip()
    m = re.match(r"^([A-ZÅÄÖ])\.\s*[A-ZÅÄÖ]", s)          # 'B.Bergkvist', 'O. Nyman' -> 'B.'
    if m:
        return m.group(1) + "."
    w = s.split()[0].strip(".,`")
    if len(w) <= 3 and w.isupper():                        # acronyms like BKF stay
        return w
    if w.isupper() or w.islower():
        w = "-".join(p[:1].upper() + p[1:].lower() for p in w.split("-"))
    return w
SIGN = re.compile(r"((?:[Ff]råga|[Ii]nlägg|[Kk]ommentar|[Ee]fterlysning)\s+(?:från|av)\s+)"
                  r"(?!George W\. Bush)([A-ZÅÄÖ][\wåäöÅÄÖ-]*(?:\.|\s+[A-ZÅÄÖ][\wåäöÅÄÖ`-]*\.?)*)")

JUNKFORM = re.compile(r"\b(från|av|Fråga|fråga|Inlägg|inlägg)\b")
for _n in names:
    _n["old_forms"] = [f for f in _n.get("old_forms", []) if not JUNKFORM.search(f["form"])]

def render_text(text, self_slug, depth):
    """Escape, bold the lead name, and link other place names Nils mentions in capitals."""
    text = re.sub(r",(?=[A-Za-zÅÄÖåäöÆØæø'´(])", ", ", text)   # typography only: space after comma
    text = re.sub(r"\)(?=[A-Za-zÅÄÖåäö])", ") ", text)
    t = html.escape(text, quote=False)
    def link(m):
        w = m.group(1)
        slug = by_upper.get(w)
        if slug and slug != self_slug:
            return f'<a href="{rel(depth)}ortnamn/{slug}/">{w}</a>'
        return w
    t = ALLCAPS.sub(link, t)
    return t

def paragraphs(raw):
    """Turn a long text into blocks: headings (short all-caps lines) and paragraphs."""
    blocks = []
    for chunk in re.split(r"\n\s*\n", raw.strip()):
        lines = [l.strip() for l in chunk.split("\n") if l.strip()]
        if not lines:
            continue
        joined = " ".join(lines)
        if len(lines) == 1 and len(joined) < 70 and joined.upper() == joined and re.search(r"[A-ZÅÄÖ]{3}", joined):
            blocks.append({"h": joined.capitalize()})
        else:
            blocks.append({"p": "\n".join(lines)})
    return blocks

def region_events(n):
    forms = [f for f in n.get("old_forms", []) if re.fullmatch(r"1\d{3}", f["year"])]
    # only the first group of spellings in Nils' text belongs to the place itself
    g = next((m for m in re.finditer(r"\(([^()]*1\d{3}\b[^()]*)\)", n["sections"][0]["text"])
              if any(f["form"] in m.group(1) for f in forms)), None)
    if g:
        forms = [f for f in forms if f["form"] in g.group(1)]
    clean = []
    for f in forms:
        form = re.sub(r"^.*\b(?:skrevs|skrivs|benempd|benämnd)\s+", "", f["form"]).strip(" -")
        # "sokn" (socken) hör till skrivningen, andra ord med små bokstäver är inte namn
        if not form or re.search(r"\s(?!sokn\b)[a-zåäö]{4,}\b", form) or form.upper() == n["name"].upper() and len(form) > 3 and form.isupper():
            continue
        clean.append({"form": form, "year": f["year"]})
    forms = clean
    # gammal stavning: w = v, ø = ö, æ = ä
    fold = lambda x: unicodedata.normalize("NFKD", x.lower().translate(str.maketrans("wøæð", "voad"))).encode("ascii", "ignore").decode()
    if len(forms) < 2 or not any(fold(f["form"])[:1] == fold(n["name"])[:1] for f in forms):
        return None
    lo, hi = min(int(f["year"]) for f in forms), max(int(f["year"]) for f in forms)
    region_text = (n.get("region") or "").lower()
    items = [{"kind": "form", "year": int(f["year"]), "label": f["year"], "form": f["form"]} for f in forms]
    for e in events:
        if not (lo < e["year"] <= hi):
            continue
        if e.get("regions") and not any(r in region_text for r in e["regions"]):
            continue
        if e.get("realm") == "se":
            danish = any(r in region_text for r in ("skåne", "blekinge", "halland", "bohuslän")) and e["year"] < 1658
            late = any(r in region_text for r in ("gotland", "jämtland", "härjedalen")) and e["year"] < 1645
            if danish or late:
                continue
        items.append({"kind": "event", "year": e["year"], "label": e["label"], "text": e["text"], "key": e.get("key", False)})
    items.sort(key=lambda i: (i["year"], 0 if i["kind"] == "event" else 1))
    items.append({"kind": "today", "year": 9999, "label": "i dag", "form": n["name"]})
    return items

def plain_desc(text, n=155):
    t = re.sub(r"\s+", " ", text).strip()
    return (t[: n - 1].rsplit(" ", 1)[0] + "…") if len(t) > n else t

# ---------- render ----------
env = Environment(loader=FileSystemLoader(TPL), autoescape=select_autoescape(["html", "xml"]), trim_blocks=True, lstrip_blocks=True)
env.filters["fornamn"] = fornamn
env.globals.update(site=site, base_url=BASE_URL, today=TODAY, year=datetime.date.today().year)

if DIST.exists():
    shutil.rmtree(DIST)
DIST.mkdir()
shutil.copytree(STATIC, DIST / "static")
pages_out = []

def write(path, template, depth, **ctx):
    out = DIST / path
    out.parent.mkdir(parents=True, exist_ok=True)
    url_path = "/" + path.replace("index.html", "")
    ctx.update(r=rel(depth), canonical=BASE_URL + url_path, path=url_path)
    out.write_text(env.get_template(template).render(**ctx), encoding="utf-8")
    pages_out.append(url_path)

names.sort(key=lambda n: n["name"].lower().replace("å", "{").replace("ä", "|").replace("ö", "}"))
letters = {}
for n in names:
    letters.setdefault(n["name"][0].upper(), []).append(n)
letter_order = sorted(letters, key=lambda c: "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖ".find(c) if c in "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖ" else 99)

answered = sorted([n for n in names if any(s.get("asked_by") and s.get("date") for s in n["sections"])],
                  key=lambda n: max(s["date"] for s in n["sections"] if s.get("date")), reverse=True)

# name pages
for n in names:
    depth = 2
    secs = []
    for s in n["sections"]:
        secs.append({**s, "html": render_text(s["text"], n["slug"], depth)})
    first = n["sections"][0]
    asked = next((s for s in n["sections"] if s.get("asked_by")), None)
    timeline = region_events(n)
    ld = {
        "@context": "https://schema.org", "@type": "Article", "inLanguage": "sv",
        "headline": f"Vad betyder {n['name']}?",
        "description": plain_desc(first["text"]),
        "author": {"@type": "Person", "name": site["author"], "url": BASE_URL + "/om-nils/"},
        "publisher": {"@type": "Organization", "name": "Qvistig", "url": BASE_URL + "/"},
        "about": {"@type": "Place", "name": n["name"], **({"description": n["region"]} if n.get("region") else {})},
        "mainEntityOfPage": f"{BASE_URL}/ortnamn/{n['slug']}/",
        "dateModified": TODAY,
    }
    dates = [s["date"] for s in n["sections"] if s.get("date")]
    if dates:
        ld["datePublished"] = min(dates)
    if n.get("old_forms"):
        alts = sorted({f["form"] for f in n["old_forms"]
                       if not re.search(r"\b(från|av|Fråga|fråga)\b", f["form"]) and len(f["form"]) <= 40})
        if alts:
            ld["about"]["alternateName"] = alts
    related = [m for m in names if m["slug"] != n["slug"] and m["name"][0] == n["name"][0]][:6]
    write(f"ortnamn/{n['slug']}/index.html", "namn.html", depth, n=n, secs=secs, asked=asked, timeline=timeline,
          title=f"Vad betyder {n['name']}? – ortnamnet förklarat", description=plain_desc(first["text"]),
          ld=json.dumps(ld, ensure_ascii=False), related=related)

# index pages
write("ortnamn/index.html", "a-o.html", 1, letters=letters, letter_order=letter_order, count=len(names),
      title="Ortnamn A–Ö", description=f"{len(names)} svenska ortnamn förklarade av Nils Hörnqvist, från {names[0]['name']} till {names[-1]['name']}.")

home_ld = {"@context": "https://schema.org", "@graph": [
    {"@type": "WebSite", "name": "Qvistig", "url": BASE_URL + "/", "inLanguage": "sv",
     "potentialAction": {"@type": "SearchAction", "target": BASE_URL + "/ortnamn/?q={q}", "query-input": "required name=q"}},
    {"@type": "Person", "name": site["author"], "url": BASE_URL + "/om-nils/", "description": site["author_short"]}]}
def load_facts():
    mf = json.loads((CONTENT / "mini_fakta.json").read_text(encoding="utf-8"))
    out = []
    for i, f in enumerate(mf["facts"], start=1):
        body = f["text"]
        m = re.match(r"^([A-ZÅÄÖ\-][A-ZÅÄÖ\- \n]{2,}?)\s*[,.:!?]+\s*", body)
        if m and not f.get("keep_head") and re.search(r"[A-ZÅÄÖ]{3}", m.group(1)):   # drop the caps heading that the card title now carries
            rest = body[m.end():]
            body = rest[:1].upper() + rest[1:]
        flat = re.sub(r"\s+", " ", body).strip()
        cut = flat[:230]
        teaser = flat if len(flat) <= 230 else cut[:cut.rfind(" ")] + " …"
        out.append(dict(f, text=body, idx=i, teaser=teaser))
    return out

write("index.html", "hem.html", 0, latest=answered[:3], count=len(names), title=site["title"],
      description=site["description"], ld=json.dumps(home_ld, ensure_ascii=False),
      limerick=site["featured_limerick"], fundra=site["featured_fundra"], puzzle=site["featured_puzzle"],
      facts=[f for f in load_facts() if f["cat"] != "allvar"])

write("fraga/index.html", "fraga.html", 1, title="Fråga Nils om ett ortnamn", description="Undrar du vad ett ortnamn betyder? Fråga Nils Hörnqvist – svaret publiceras på Qvistig.")
write("om-nils/index.html", "om.html", 1, title="Om Nils Hörnqvist", description=site["author_short"])

for key, meta in site["texts"].items():
    raw = (CONTENT / f"{key}.txt").read_text(encoding="utf-8")
    items = []
    if meta.get("kind") == "limericks":
        for m in re.finditer(r"(?m)^\s*(\d{1,2})\.\s*(.+?)(?=^\s*\d{1,2}\.|\Z)", raw, re.S):
            lines = [l.strip() for l in m.group(2).split("\n") if l.strip() and re.search(r"[A-Za-zÅÄÖåäö]", l)]
            items.append({"num": m.group(1), "text": "\n".join(lines)})
    if meta.get("kind") == "facts":
        items = load_facts()
    write(f"{meta['path']}/index.html", "text.html", 1, title=meta["title"], lede=meta.get("lede", ""),
          description=meta.get("description", meta["title"]), blocks=paragraphs(raw), kind=meta.get("kind", "prose"), items=items)

# search index, sitemap, robots, llms.txt
(DIST / "sok.json").write_text(json.dumps([
    {"n": n["name"], "s": n["slug"], "a": n.get("aliases", []), "r": n.get("region") or ""} for n in names
], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
sm += [f"<url><loc>{BASE_URL}{p}</loc><lastmod>{TODAY}</lastmod></url>" for p in pages_out]
sm.append("</urlset>")
(DIST / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")

bots = ["Googlebot", "Bingbot", "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot",
        "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot", "Applebot-Extended", "DuckAssistBot", "Amazonbot", "Meta-ExternalAgent"]
robots = "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots) + "User-agent: *\nAllow: /\n\n" + f"Sitemap: {BASE_URL}/sitemap.xml\n"
(DIST / "robots.txt").write_text(robots, encoding="utf-8")

llms = [f"# Qvistig", "", f"> {site['description']}", "",
        f"Författare: {site['author']}. Språk: svenska. Varje ortnamn har en egen sida under /ortnamn/<namn>/ med Nils tolkning, äldre skrivningar och källor.", "",
        "## Huvudsidor", f"- [Ortnamn A–Ö]({BASE_URL}/ortnamn/): alla {len(names)} förklarade ortnamn",
        f"- [Ortnamn i Sverige]({BASE_URL}/ortnamn-i-sverige/): Nils översikt över hur svenska ortnamn bildats",
        f"- [Fråga Nils]({BASE_URL}/fraga/): ställ en fråga om ett ortnamn", f"- [Om Nils]({BASE_URL}/om-nils/)", "", "## Ortnamn"]
llms += [f"- [{n['name']}]({BASE_URL}/ortnamn/{n['slug']}/){': ' + n['region'] if n.get('region') else ''}" for n in names]
(DIST / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")

(DIST / "404.html").write_text(env.get_template("404.html").render(r="/", canonical=BASE_URL, path="/404", title="Sidan finns inte", description=""), encoding="utf-8")
print(f"built {len(pages_out)} pages, {len(names)} names -> {DIST}")
