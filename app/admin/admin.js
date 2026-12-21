"use strict";
// Skrivbordet. All text skrivs med textContent, aldrig som HTML.
const vy = document.getElementById("vy"), meny = document.getElementById("meny");
let info = null;

// ---------- hjälpare ----------
function el(typ, egen, ...barn) {
  const e = document.createElement(typ);
  for (const [k, v] of Object.entries(egen || {})) {
    if (k === "klick") e.addEventListener("click", v);
    else if (k in e && k !== "list") e[k] = v;
    else e.setAttribute(k, v);
  }
  e.append(...barn.flat().filter(b => b !== null && b !== undefined && b !== false));
  return e;
}
async function api(vag, metod, data) {
  let s;
  try {
    s = await fetch("/admin/api/" + vag, {
      method: metod || "GET", headers: { "X-Fraganils": "1", ...(metod ? { "Content-Type": "application/json" } : {}) },
      body: metod ? JSON.stringify(data || {}) : undefined
    });
  } catch { throw new Error("Det gick inte att nå servern. Kontrollera internet och försök igen. Det du skrivit finns kvar."); }
  const j = await s.json().catch(() => ({}));
  if (!s.ok) throw new Error(j.fel || "Något gick fel. Försök igen.");
  return j;
}
const minne = { // utkast sparas i webbläsaren medan man skriver
  las(k) { try { return JSON.parse(localStorage.getItem("utkast:" + k)); } catch { return null; } },
  spara(k, v) { try { localStorage.setItem("utkast:" + k, JSON.stringify(v)); } catch { } },
  bort(k) { try { localStorage.removeItem("utkast:" + k); } catch { } }
};
const felruta = t => el("div", { className: "fel", role: "alert" }, el("p", {}, t));
const lank = (text, till, klass) => el("a", { href: till, className: klass || "knapp" }, text);
const datum = s => { const d = new Date(s.replace(" ", "T")); return isNaN(d) ? s : d.toLocaleDateString("sv-SE", { day: "numeric", month: "long", year: "numeric" }); };
const kort = (t, n) => t.length > n ? t.slice(0, n).replace(/\s+\S*$/, "") + " …" : t;
function rita(...barn) { vy.replaceChildren(...barn.flat().filter(Boolean)); }
function falt(namn, rubrik, hjalp, typ, extra) {
  const id = "f-" + namn;
  return [el("label", { htmlFor: id }, rubrik + " ", hjalp && el("small", {}, hjalp)), el(typ || "input", { id, name: namn, ...(extra || {}) })];
}

// Ett formulär med "Titta hur det blir" → "Publicera". Används överallt.
function redigerare({ nyckel, delar, varden, version, skicka, klart, bort }) {
  const f = el("form", { autocomplete: "off" }), fel = el("div"), titt = el("div");
  const las = () => Object.fromEntries([...f.elements].filter(e => e.name).map(e => [e.name, e.value]));
  f.append(...delar.flat().filter(Boolean));
  const satt = v => { for (const [k, x] of Object.entries(v || {})) if (f.elements[k] && x !== null && x !== undefined) f.elements[k].value = x; };
  satt(varden);
  const start = JSON.stringify(las()), utkast = minne.las(nyckel);
  if (utkast && JSON.stringify(utkast) !== start) {
    satt(utkast);
    const ruta = el("p", { className: "dov" }, "Det du skrev senast finns kvar här. ",
      el("button", { type: "button", className: "ljus", klick: () => { minne.bort(nyckel); satt(JSON.parse(start)); ruta.remove(); } }, "Börja om i stället"));
    f.prepend(ruta);
  }
  f.addEventListener("input", () => { minne.spara(nyckel, las()); titt.replaceChildren(); rad.hidden = false; });
  const knapp = el("button", { type: "submit" }, "Titta hur det blir");
  const rad = el("div", { className: "rad" }, knapp, bort);
  f.append(rad);
  async function gor(prov, b) {
    fel.replaceChildren(); b.disabled = true; const forr = b.textContent; b.textContent = "Vänta lite …";
    try {
      const r = await skicka({ ...las(), version, prov });
      if (prov) {
        const pub = el("button", { type: "button", klick: () => gor(false, pub) }, "Publicera");
        titt.replaceChildren(el("h2", {}, "Så här blir det"), el("p", {}, "Inget är publicerat än. Ser det bra ut?"),
          el("div", { className: "rad" }, pub, el("button", { type: "button", className: "ljus", klick: () => { titt.replaceChildren(); rad.hidden = false; f.scrollIntoView(); } }, "Ändra mer")),
          el("iframe", { src: r.url.replace(/#|$/, "?" + Date.now() + "$&"), title: "Så här blir sidan" }));
        rad.hidden = true; titt.scrollIntoView({ block: "start" });
      } else { minne.bort(nyckel); klart(r); }
    } catch (e) { fel.replaceChildren(felruta(e.message)); fel.scrollIntoView({ block: "center" }); }
    b.disabled = false; b.textContent = forr;
  }
  f.addEventListener("submit", e => { e.preventDefault(); gor(true, knapp); });
  return el("div", {}, f, fel, titt);
}
function klarvy(text, r, tillbaka) {
  const ruta = el("div", { className: "klart", role: "status" }, el("h1", {}, "Klart!"), el("p", {}, text));
  const angra = el("button", { className: "ljus", klick: async () => {
    angra.disabled = true;
    try { await api("angra/" + r.id, "POST"); rita(el("div", { className: "klart", role: "status" }, el("h1", {}, "Ångrat"), el("p", {}, "Sidan är som den var innan.")), lank("Tillbaka", tillbaka)); visaMeny(); }
    catch (e) { ruta.after(felruta(e.message)); }
  } }, "Ångra");
  rita(ruta, el("div", { className: "rad" }, el("a", { href: r.url, target: "_blank", className: "knapp" }, "Visa sidan"), lank("Tillbaka", tillbaka, "knapp ljus"), angra));
  visaMeny(); window.scrollTo(0, 0);
}
function tabort(vad, gor) { // två steg, så att inget försvinner av misstag
  const b = el("button", { type: "button", className: "fara", klick: () => {
    b.replaceWith(el("span", { className: "rad", style: "margin:0" },
      el("button", { type: "button", className: "fara", klick: e => { e.target.disabled = true; gor().catch(x => { vy.append(felruta(x.message)); e.target.disabled = false; }); } }, "Ja, ta bort " + vad),
      el("button", { type: "button", className: "ljus", klick: visa }, "Nej, behåll")));
  } }, "Ta bort");
  return b;
}

// ---------- menyn ----------
async function visaMeny() {
  info = await api("start");
  document.getElementById("test").hidden = !info.test;
  const har = location.hash.slice(2).split("/")[0];
  const p = [["", "Start"], ["fragor", "Frågor"], ["ortnamn", "Ortnamn"], ["texter", "Texter"], info.assistent && ["assistent", "Assistenten"], ["historik", "Ångra"], info.vem !== "Nils" && ["skotsel", "Skötsel"]].filter(Boolean);
  const aktiv = { lista: "texter", text: "texter", utvalt: "texter" }[har] || har;
  meny.replaceChildren(...p.map(([k, t]) => el("a", { href: "#/" + k, ...(k === aktiv ? { "aria-current": "page" } : {}) }, t, k === "fragor" && info.nya ? el("b", { "aria-label": info.nya + " nya" }, String(info.nya)) : null)));
}

// ---------- vyer ----------
const SORT = {
  limerickar: { en: "limerick", ny: "Ny limerick", alla: "Limerickar", rader: 7 },
  fundror: { en: "fundra", ny: "Ny fundra", alla: "Fundror", rader: 6 },
  minifakta: { en: "mini-faktum", ny: "Nytt mini-faktum", alla: "Mini-fakta", rader: 10 }
};
const AMNEN = { ord: "Ord och uttryck", historia: "Historia", rymd: "Rymden", musik: "Musik", bok: "Böcker", sport: "Sport", film: "Film", kalender: "Kalendern", kropp: "Kroppen", allvar: "Allvarligt ämne (utan bild)" };
const kortlank = (till, rubrik, under) => el("a", { href: till, className: "kort" }, el("strong", {}, rubrik), under && el("span", {}, under));

const vyer = {
  async ""() {
    const n = info.nya;
    rita(el("h1", {}, "Hej " + info.vem + "!"),
      el("div", { className: "fraga" }, el("p", {}, n ? (n === 1 ? "Det finns en ny fråga att läsa." : `Det finns ${n} nya frågor att läsa.`) : "Det finns inga nya frågor just nu."), lank(n ? "Läs och svara" : "Se alla frågor", "#/fragor")),
      el("h2", {}, "Skriv något nytt"),
      el("div", { className: "stora" }, kortlank("#/ortnamn/ny", "Ortnamn"), kortlank("#/lista/limerickar/ny", "Limerick"), kortlank("#/lista/fundror/ny", "Fundra"), kortlank("#/lista/minifakta/ny", "Mini-faktum")));
  },

  async fragor(id) {
    const d = await api("fragor");
    if (id) return enFraga(d.fragor.find(x => x.id == id), d.version);
    const grupp = (rubrik, s) => { const r = d.fragor.filter(x => x.status === s); return r.length ? [rubrik && el("h2", {}, rubrik), ...r.map(x => el("a", { href: "#/fragor/" + x.id, className: "kort" }, el("strong", {}, (x.typ === "kommentar" ? "Kommentar om " : "") + x.namn + (x.plats ? ", " + x.plats : "")), el("span", {}, `${x.fran || "Någon"}, ${datum(x.nar)}`), x.mer ? "\n" + kort(x.mer, 140) : ""))] : []; };
    const nya = grupp("", "ny");
    rita(el("h1", {}, "Frågor"), nya.length ? nya : el("p", {}, "Det finns inga nya frågor just nu."), grupp("Besvarade", "besvarad"), grupp("Undanlagda", "undanlagd"));
  },

  async ortnamn(slug) {
    if (slug === "ny") return nyttOrtnamn();
    if (slug) return ettOrtnamn(slug);
    const d = await api("ortnamn"), ut = el("div");
    const vik = s => s.toLowerCase();
    const sok = el("input", { id: "sok", type: "search", placeholder: "Skriv början av namnet" });
    const lista = () => { const q = vik(sok.value.trim()), r = d.namn.filter(n => vik(n.namn).startsWith(q)); ut.replaceChildren(...(r.length ? r.slice(0, 60).map(n => kortlank("#/ortnamn/" + n.slug, n.namn, n.plats)) : [el("p", {}, "Inget ortnamn börjar så.")]), r.length > 60 ? el("p", { className: "dov" }, `… och ${r.length - 60} till. Skriv i rutan för att hitta rätt.`) : ""); };
    sok.addEventListener("input", lista); lista();
    rita(el("h1", {}, "Ortnamn"), el("div", { className: "rad" }, lank("Skriv om ett nytt ortnamn", "#/ortnamn/ny")), el("label", { htmlFor: "sok" }, `Ändra ett av de ${d.namn.length} som finns`), sok, el("p"), ut);
  },

  async texter() {
    rita(el("h1", {}, "Texter"), el("div", { className: "stora" }, Object.entries(SORT).map(([k, s]) => kortlank("#/lista/" + k, s.alla)),
      Object.entries(info.texter).map(([k, t]) => kortlank("#/text/" + k, t)), kortlank("#/utvalt", "Utvalt på startsidan")));
  },

  async lista(sort, i) {
    const s = SORT[sort], d = await api("lista/" + sort), till = "#/lista/" + sort;
    const delar = sort === "minifakta" ? [falt("title", "Rubrik"), falt("cat", "Ämne", "avgör vilken bild som visas", "select"), falt("text", "Text", "", "textarea", { rows: s.rader })] : [falt("text", "Text", sort === "limerickar" ? "en rad för varje versrad, numret kommer av sig självt" : "numret kommer av sig självt", "textarea", { rows: s.rader })];
    if (sort === "minifakta") delar[1][1].append(...info.kategorier.map(k => el("option", { value: k }, AMNEN[k] || k)));
    if (i === "ny") return rita(el("h1", {}, s.ny), redigerare({ nyckel: sort + ":ny", delar, version: d.version, skicka: x => api("lista/" + sort, "POST", x), klart: r => klarvy("Nu syns texten på sidan.", r, till) }));
    if (i !== undefined) {
      const p = d.poster[+i]; if (!p) throw new Error("Texten finns inte längre.");
      return rita(el("h1", {}, p.title || `${s.en[0].toUpperCase() + s.en.slice(1)} ${p.nr}`), redigerare({
        nyckel: `${sort}:${i}:${d.version}`, delar, varden: p, version: d.version, skicka: x => api(`lista/${sort}/${i}`, "PUT", x), klart: r => klarvy("Ändringen syns nu på sidan.", r, till),
        bort: tabort(s.en === "mini-faktum" ? "mini-faktumet" : s.en === "fundra" ? "fundran" : "limericken", async () => klarvy("Texten är borttagen.", await api(`lista/${sort}/${i}`, "DELETE", { version: d.version }), till))
      }));
    }
    rita(el("h1", {}, s.alla), el("div", { className: "rad" }, lank(s.ny, till + "/ny")), el("p", {}, "Tryck på en text för att ändra den."),
      d.poster.map((p, n) => el("a", { href: `${till}/${n}`, className: "kort" }, el("strong", {}, p.title || p.nr), kort(p.text, 170))));
  },

  async text(k) {
    const d = await api("text/" + k);
    rita(el("h1", {}, info.texter[k]), redigerare({ nyckel: `text:${k}:${d.version}`, delar: [falt("text", "Hela texten", "tom rad ger nytt stycke", "textarea", { rows: 22 })], varden: d, version: d.version, skicka: x => api("text/" + k, "PUT", x), klart: r => klarvy("Ändringen syns nu på sidan.", r, "#/texter") }));
  },

  async utvalt() {
    const d = await api("utvalt");
    rita(el("h1", {}, "Utvalt på startsidan"), redigerare({ nyckel: "utvalt:" + d.version, delar: [falt("limerick", "Limerick", "", "textarea", { rows: 6 }), falt("fundra", "Fundra", "", "textarea", { rows: 4 }), falt("hjarnretare", "Hjärnretare", "", "textarea", { rows: 3 })], varden: d, version: d.version, skicka: x => api("utvalt", "PUT", x), klart: r => klarvy("Startsidan är ändrad.", r, "#/texter") }));
  },

  async historik() {
    const d = await api("historik");
    rita(el("h1", {}, "Senaste ändringarna"), el("p", {}, "Blev något fel? Ångra, så blir sidan som den var innan."),
      d.historik.length ? d.historik.map(x => el("div", { className: "kort" }, el("strong", {}, x.vad), el("span", {}, `${x.vem}, ${datum(x.nar)} kl. ${x.nar.slice(11, 16)}${x.angrad ? ". Ångrad." : ""}`),
        x.kan_angras ? el("div", { className: "rad", style: "margin-bottom:0" }, el("button", { className: "ljus", klick: async e => { e.target.disabled = true; try { await api("angra/" + x.id, "POST"); visa(); } catch (f) { e.target.after(felruta(f.message)); } } }, "Ångra")) : null)) : el("p", {}, "Inget är ändrat än."));
  },

  async assistent(id) {
    const d = await api("assistent"), pagar = d.samtal.some(x => x.status === "pågår");
    if (!d.pa) return rita(el("h1", {}, "Assistenten"), el("p", {}, "Assistenten är inte inkopplad än."));
    const ruta = el("textarea", { id: "f-as", rows: 4 }), fel = el("div");
    let forslag = minne.las("assistent"); if (forslag) ruta.value = forslag;
    ruta.addEventListener("input", () => minne.spara("assistent", ruta.value));
    const b = el("button", { disabled: pagar, klick: async () => { b.disabled = true; try { await api("assistent", "POST", { text: ruta.value }); minne.bort("assistent"); visa(); } catch (e) { fel.replaceChildren(felruta(e.message)); b.disabled = false; } } }, pagar ? "Assistenten letar …" : "Leta källor");
    rita(el("h1", {}, "Assistenten"), el("p", {}, "Letar källor och äldre skrivningar på nätet. Den kan ha fel, så kontrollera källorna. Tänk själv!"), el("label", { htmlFor: "f-as" }, "Vad vill du veta?"), ruta, el("div", { className: "rad" }, b), fel,
      d.samtal.map(x => el("div", {}, el("h2", {}, kort(x.fraga, 120)), x.status === "pågår" ? el("p", { role: "status" }, "Letar. Det kan ta ett par minuter. Du kan göra annat under tiden.") : el("p", { className: "svar" }, x.svar),
        x.kallor.length ? el("details", { open: true }, el("summary", {}, "Källor"), el("ul", {}, x.kallor.map(k => el("li", {}, el("a", { href: k.url, target: "_blank", rel: "noopener noreferrer" }, k.titel))))) : null)));
    if (pagar) setTimeout(() => { if (location.hash.startsWith("#/assistent") && document.activeElement !== ruta) visa(); else if (location.hash.startsWith("#/assistent")) ruta.addEventListener("blur", visa, { once: true }); }, 5000);
  },

  async skotsel() {
    const d = await api("utskick"), ut = el("div");
    const ny = vem => el("button", { className: "ljus", klick: async () => { const r = await api("lank", "POST", { vem }); ut.replaceChildren(el("div", { className: "klart" }, el("p", {}, `Inloggning för ${vem}. Gäller i tre dagar och kan användas en gång. Öppna den på den dator som ska vara inloggad.`), el("input", { readOnly: true, value: r.lank, "aria-label": "Inloggningslänk", klick: e => e.target.select() }))); } }, vem);
    rita(el("h1", {}, "Skötsel"), el("h2", {}, "Ny inloggningslänk till"), el("div", { className: "rad" }, ["Nils", "Martin", "Thomas"].map(ny)), ut,
      el("h2", {}, "Säkerhetskopia"), el("p", {}, "Alla texter i samma format som på GitHub. Besökarnas frågor är inte med."), el("a", { href: "/admin/api/innehall.zip", className: "knapp ljus" }, "Hämta texterna"),
      el("h2", {}, "Mejl"), d.utskick.length ? d.utskick.map(x => el("details", {}, el("summary", {}, `${x.amne} (till ${x.till}, ${x.resultat})`), el("p", { className: "svar" }, x.text))) : el("p", {}, "Inga mejl än."));
  }
};

const ORTFALT = () => [falt("text", "Ditt svar", "", "textarea", { rows: 10 }), falt("plats", "Var ligger platsen?", "till exempel Skåne", "input", { maxLength: 120 }),
  el("details", {}, el("summary", {}, "Lägg till äldre skrivningar och källor"), falt("former", "Äldre skrivningar", "en per rad, till exempel Kyflinge 1300", "textarea", { rows: 4 }), falt("kallor", "Källor", "en per rad", "textarea", { rows: 3 }))];

function enFraga(x, version) {
  if (!x) throw new Error("Frågan finns inte längre.");
  const kom = x.typ === "kommentar";
  const huvud = [el("h1", {}, (kom ? "Kommentar om " : "") + x.namn), el("div", { className: "fraga" }, el("p", {}, el("strong", {}, x.fran || "Någon"), ` skrev den ${datum(x.nar)}:`), el("p", {}, x.mer || (kom ? "" : `Vad betyder ${x.namn}?`)), x.plats && el("p", {}, "Plats: " + x.plats), x.epost && el("p", { className: "dov" }, x.status === "besvarad" ? "E-post: " + x.epost : "Får ett mejl när svaret finns: " + x.epost))];
  const lagg = s => async e => { e.target.disabled = true; try { await api(`fragor/${x.id}/status`, "POST", { status: s }); await visaMeny(); location.hash = "#/fragor"; } catch (f) { vy.append(felruta(f.message)); } };
  if (x.status === "besvarad") return rita(huvud, el("div", { className: "rad" }, el("a", { href: `/ortnamn/${x.slug}/`, target: "_blank", className: "knapp" }, "Visa svaret"), lank("Ändra svaret", "#/ortnamn/" + x.slug, "knapp ljus")));
  if (x.status === "undanlagd") return rita(huvud, el("div", { className: "rad" }, el("button", { klick: lagg("ny") }, "Ta fram igen")));
  const val = x.finns.length ? [falt("slug", "Var ska svaret stå?", `${x.namn} finns redan på sidan`, "select")] : [];
  if (val.length) val[0][1].append(...x.finns.map(n => el("option", { value: n.slug }, `Under det som redan står om ${n.namn}${n.plats ? " (" + n.plats + ")" : ""}`)), el("option", { value: "" }, "På en ny sida, det är en annan plats"));
  const bort = el("button", { type: "button", className: "ljus", klick: lagg("undanlagd") }, "Lägg undan utan att svara");
  const fraga = info.assistent && el("button", { type: "button", className: "ljus", klick: () => { minne.spara("assistent", `Vad är känt om ortnamnet ${x.namn}${x.plats ? " (" + x.plats + ")" : ""}?${x.mer ? "\n\nDen som frågar skriver: " + x.mer : ""}`); location.hash = "#/assistent"; } }, "Be assistenten leta källor");
  rita(huvud, fraga && el("div", { className: "rad" }, fraga), redigerare({
    nyckel: "fraga:" + x.id, delar: [...ORTFALT().slice(0, 1), ...val, falt("namn", "Ortnamnet", "så som det ska stå på sidan", "input", { maxLength: 60 }), ...ORTFALT().slice(1)],
    varden: { namn: x.namn, plats: x.plats }, version, bort, skicka: d => api(`fragor/${x.id}/svar`, "POST", d),
    klart: r => klarvy(x.epost ? `Svaret syns nu på sidan, och ${x.fran || "den som frågade"} ${info.test ? "skulle ha fått ett mejl. I testversionen skickas inget" : "får ett mejl"}.` : "Svaret syns nu på sidan.", r, "#/fragor")
  }));
}
async function nyttOrtnamn() {
  const d = await api("ortnamn"), f = ORTFALT(); f[0][0].firstChild.data = "Vad betyder namnet? ";
  rita(el("h1", {}, "Nytt ortnamn"), redigerare({ nyckel: "ortnamn:ny", delar: [falt("namn", "Ortnamnet", "", "input", { maxLength: 60 }), ...f], version: d.version, skicka: x => api("ortnamn", "POST", x), klart: r => klarvy("Ortnamnet syns nu på sidan.", r, "#/ortnamn") }));
}
async function ettOrtnamn(slug) {
  const d = await api("ortnamn/" + slug), n = d.texter.length;
  rita(el("h1", {}, d.namn), redigerare({
    nyckel: `ortnamn:${slug}:${d.version}`, version: d.version,
    delar: [...d.texter.map((t, i) => falt("text" + i, n > 1 ? `Text ${i + 1}` : "Text", "", "textarea", { rows: Math.min(16, 4 + Math.ceil(t.length / 60)) })), falt("plats", "Var ligger platsen?", "", "input", { maxLength: 120 }), falt("former", "Äldre skrivningar", "en per rad, till exempel Kyflinge 1300", "textarea", { rows: 4 })],
    varden: { ...Object.fromEntries(d.texter.map((t, i) => ["text" + i, t])), plats: d.plats, former: d.former },
    skicka: x => api("ortnamn/" + slug, "PUT", { ...x, texter: d.texter.map((_, i) => x["text" + i]) }), klart: r => klarvy("Ändringen syns nu på sidan.", r, "#/ortnamn")
  }));
}

let tur = 0;
async function visa() {
  const jag = ++tur, [namn, ...arg] = location.hash.replace(/^#\/?/, "").split("/");
  try { await visaMeny(); if (jag === tur) await (vyer[namn] || vyer[""])(...arg.filter(Boolean)); }
  catch (e) { rita(el("h1", {}, "Det gick inte"), felruta(e.message), lank("Till start", "#/")); }
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); visa().then(() => vy.focus({ preventScroll: true })); });
visa();
