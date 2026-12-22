"use strict";
// Skrivbordet. All text skrivs med textContent, aldrig som HTML.
const vy = document.getElementById("vy");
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
const hem = () => el("p", { className: "hem mitt" }, lank("Till start", "#/", "knapp ljus"));
function rita(...barn) { vy.replaceChildren(...[location.hash.replace(/^#\/?/, "") && hem(), ...barn.flat()].filter(Boolean)); }
// Kursiv (*så här*) och asterisk (\\*kuvl-) i assistentens svar. Allt annat visas som vanlig text.
function markerad(t) {
  return t.split(/(\\\*|\*\*[^*\n]+\*\*|\*[^*\n]+\*)/).map(d => d === "\\*" ? "*" : /^\*\*.+\*\*$/.test(d) ? el("strong", {}, d.slice(2, -2)) : /^\*.+\*$/.test(d) ? el("em", {}, d.slice(1, -1)) : d);
}
function falt(namn, rubrik, hjalp, typ, extra) {
  const id = "f-" + namn;
  return [el("label", { htmlFor: id }, rubrik + " ", hjalp && el("small", {}, hjalp)), el(typ || "input", { id, name: namn, ...(extra || {}) })];
}

// Ett formulär med "Titta hur det blir" → "Publicera". Används överallt.
function redigerare({ nyckel, delar, varden, version, skicka, klart, bort, vidAndring }) {
  const f = el("form", { autocomplete: "off" }), fel = el("div"), titt = el("div");
  const las = () => Object.fromEntries(new FormData(f));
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
  f.addEventListener("input", () => { minne.spara(nyckel, las()); vidAndring && vidAndring(f); titt.replaceChildren(); rad.hidden = false; });
  if (vidAndring) vidAndring(f);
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
    try { await api("angra/" + r.id, "POST"); rita(el("div", { className: "klart", role: "status" }, el("h1", {}, "Ångrat"), el("p", {}, "Sidan är som den var innan.")), el("div", { className: "rad" }, lank("Tillbaka", tillbaka))); }
    catch (e) { ruta.after(felruta(e.message)); }
  } }, "Ångra");
  rita(ruta, el("div", { className: "rad" }, lank("Visa sidan", "#/sidan/" + encodeURIComponent(r.url)), lank("Tillbaka", tillbaka, "knapp ljus"), angra));
  window.scrollTo(0, 0);
}
function tabort(vad, gor, rubrik = "Ta bort", ja = "Ja, ta bort " + vad, nej = "Nej, behåll") { // två steg, så att inget försvinner av misstag
  const b = el("button", { type: "button", className: "fara", klick: () => {
    b.replaceWith(el("span", { className: "rad", style: "margin:0" },
      el("button", { type: "button", className: "fara", klick: e => { e.target.disabled = true; gor().catch(x => { vy.append(felruta(x.message)); e.target.disabled = false; }); } }, ja),
      el("button", { type: "button", className: "ljus", klick: visa }, nej)));
  } }, rubrik);
  return b;
}

async function hamtaInfo() {
  info = await api("start");
  document.getElementById("test").hidden = !info.test;
}

// ---------- vyer ----------
const SORT = {
  limerickar: { en: "limerick", ny: "Ny limerick", alla: "Limerickar", rader: 7 },
  fundror: { en: "fundra", ny: "Ny fundra", alla: "Fundror", rader: 6 },
  minifakta: { en: "mini-faktum", ny: "Nytt mini-faktum", alla: "Mini-fakta", rader: 10 }
};
const AMNEN = { ord: "Ord och uttryck", historia: "Historia", rymd: "Rymden", musik: "Musik", bok: "Böcker", sport: "Sport", film: "Film", kalender: "Kalendern", kropp: "Kroppen", allvar: "Allvarligt ämne (utan bild)" };
const ganger = n => n === 1 ? "1 gång" : n.toLocaleString("sv-SE") + " gånger";
// Visar de 15 första och en knapp för resten.
function topp15(rader) {
  if (rader.length <= 15) return rader;
  const ut = el("div", {}, rader.slice(0, 15));
  ut.append(el("div", { className: "rad" }, el("button", { type: "button", className: "ljus", klick: () => ut.replaceChildren(...rader) }, `Visa alla ${rader.length}`)));
  return [ut];
}
// "Samma ursprung" lägger svaret på sidan som finns, "Annat ursprung" gör en ny sida. Inget raderas.
function ursprung(finns) {
  const val = (varde, rubrik, text) => el("label", { className: "val" }, el("input", { type: "radio", name: "slug", value: varde, required: true }), el("span", {}, el("strong", {}, rubrik), text));
  return el("fieldset", {}, el("legend", {}, `${finns[0].namn} finns redan på sidan. Har den här platsen samma ursprung?`),
    finns.map(n => val(n.slug, "Samma ursprung", `Texten läggs till under det som redan står om ${n.namn}${n.plats ? " (" + n.plats + ")" : ""}.`)),
    val("", "Annat ursprung", "Platsen får en egen sida. Det som redan står ändras inte."));
}
const kortlank = (till, rubrik, under) => el("a", { href: till, className: "kort" }, el("strong", {}, rubrik), under && el("span", {}, under));

const vyer = {
  async ""() {
    const n = info.nya, s = info.statistik, k = (text, till, extra) => el("a", { href: till, className: "knapp" + (extra ? "" : " ljus") }, text, extra);
    rita(el("h1", {}, "Hej " + info.vem + "!"),
      el("p", { className: "statistik" }, s.manad ? `Sidan har lästs ${ganger(s.manad)} de senaste 30 dagarna, ${ganger(s.igar)} i går.` + (s.mest ? ` Mest läst ortnamn: ${s.mest}.` : "") : "Här ser du hur mycket sidan läses, så snart någon har varit inne."),
      el("div", { className: "stora" },
        k(n ? "Svara på frågor" : "Frågor", "#/fragor", n ? el("b", { "aria-label": n + " nya" }, n === 1 ? "1 ny" : n + " nya") : null),
        k("Ortnamn", "#/ortnamn"), k("Limerickar", "#/lista/limerickar"), k("Fundror", "#/lista/fundror"), k("Mini-fakta", "#/lista/minifakta"), k("Anteckningar", "#/anteckningar"),
        info.assistent && k("Assistenten", "#/assistent"), k("Ångra en ändring", "#/historik"), k("Andra texter", "#/texter"), info.vem !== "Nils" && k("Skötsel", "#/skotsel")));
  },

  async sidan(url) { // en sida på webbplatsen, visad här så att man alltid hittar tillbaka
    rita(el("iframe", { src: decodeURIComponent(url).replace(/^\/*/, "/"), title: "Sidan som besökarna ser den", style: "height:80vh" }));
  },

  async anteckningar() {
    const d = await api("anteckningar"), ruta = el("textarea", { id: "f-ant", rows: 14, value: d.text }), lage = el("p", { className: "mitt", role: "status" }, "Sparas av sig självt.");
    let ur;
    const spara = async () => { try { await api("anteckningar", "PUT", { text: ruta.value }); lage.textContent = "Sparat."; } catch (e) { lage.textContent = e.message; } };
    ruta.addEventListener("input", () => { lage.textContent = "Sparar …"; clearTimeout(ur); ur = setTimeout(spara, 800); });
    ruta.addEventListener("blur", () => { clearTimeout(ur); spara(); });
    rita(el("h1", {}, "Anteckningar"), el("label", { htmlFor: "f-ant" }, "Skriv vad du vill", el("small", {}, "Bara du ser det här. Det kommer aldrig ut på sidan.")), ruta, lage);
  },

  async fragor(id) {
    const d = await api("fragor");
    if (id) return enFraga(d.fragor.find(x => x.id == id), d.version);
    const grupp = (rubrik, s) => { const r = d.fragor.filter(x => x.status === s); return r.length ? [rubrik && el("h2", {}, rubrik), ...topp15(r.map(x => el("a", { href: "#/fragor/" + x.id, className: "kort" }, el("strong", {}, (x.typ === "kommentar" ? "Kommentar om " : "") + x.namn + (x.plats ? ", " + x.plats : "")), el("span", {}, `${x.fran || "Någon"}, ${datum(x.nar)}`), x.mer ? "\n" + kort(x.mer, 140) : "")))] : []; };
    const nya = grupp("", "ny");
    rita(el("h1", {}, "Frågor"), nya.length ? nya : el("p", { className: "mitt" }, "Det finns inga nya frågor just nu."), grupp("Besvarade", "besvarad"), grupp("Undanlagda", "undanlagd"));
  },

  async ortnamn(slug) {
    if (slug === "ny") return nyttOrtnamn();
    if (slug) return ettOrtnamn(slug);
    const d = await api("ortnamn"), ut = el("div");
    const vik = s => s.toLowerCase();
    const sok = el("input", { id: "sok", type: "search", placeholder: "Skriv början av namnet" });
    const lista = () => { const q = vik(sok.value.trim()), r = d.namn.filter(n => vik(n.namn).startsWith(q)); ut.replaceChildren(...(r.length ? topp15(r.map(n => kortlank("#/ortnamn/" + n.slug, n.namn, n.plats))) : [el("p", {}, "Inget ortnamn börjar så.")])); };
    sok.addEventListener("input", lista); lista();
    rita(el("h1", {}, "Ortnamn"), el("div", { className: "rad" }, lank("Skriv om ett nytt ortnamn", "#/ortnamn/ny")), el("label", { htmlFor: "sok" }, `Ändra ett av de ${d.namn.length} som finns`), sok, el("p"), ut);
  },

  async texter() {
    rita(el("h1", {}, "Andra texter"), el("div", { className: "stora" }, Object.entries(info.texter).map(([k, t]) => lank(t, "#/text/" + k, "knapp ljus")), lank("Utvalt på startsidan", "#/utvalt", "knapp ljus")));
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
      // senaste först: nya limerickar och mini-fakta läggs sist på sidan, nya fundror först
      topp15((r => sort === "fundror" ? r : r.reverse())(d.poster.map((p, n) => el("a", { href: `${till}/${n}`, className: "kort" }, el("strong", {}, p.title || p.nr), kort(p.text, 170))))));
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
    if (!info.assistent) return rita(el("h1", {}, "Assistenten"), el("p", {}, "Assistenten är inte inkopplad än."));
    const d = await api("assistent"), alla = Map.groupBy ? Map.groupBy(d.samtal, x => x.samtal) : d.samtal.reduce((m, x) => m.set(x.samtal, [...(m.get(x.samtal) || []), x]), new Map());
    const nytt = !id, nu = nytt ? [] : alla.get(+id) || [], pagar = nu.some(x => x.status === "pågår"), nyckel = "assistent" + (id || "");
    const ruta = el("textarea", { id: "f-as", rows: 5, value: minne.las(nyckel) || "" }), fel = el("div");
    ruta.addEventListener("input", () => minne.spara(nyckel, ruta.value));
    const b = el("button", { klick: async () => { b.disabled = true; try { const r = await api("assistent", "POST", { text: ruta.value, samtal: nytt ? null : +id }); minne.bort(nyckel); if (nytt) location.hash = "#/assistent/" + r.samtal; else visa(); } catch (e) { fel.replaceChildren(felruta(e.message)); b.disabled = false; } } }, "Skicka");
    const visaSvar = x => [el("div", { className: "du" }, x.fraga), x.status === "pågår" ? el("p", { role: "status", className: "mitt" }, "Letar. Det kan ta ett par minuter. Svaret kommer här av sig självt.") : el("div", {}, el("p", { className: "svar" }, markerad(x.svar)),
      x.kallor.length ? el("details", {}, el("summary", {}, `Visa källorna (${x.kallor.length})`), el("ul", {}, x.kallor.map(k => el("li", {}, el("a", { href: k.url, rel: "noreferrer" }, k.titel))))) : null)];
    const tidigare = [...alla.values()].reverse().filter(s => s[0].samtal !== +id);
    rita(el("h1", {}, "Assistenten"), el("p", { className: "mitt" }, "Bara du ser det här. Assistenten kan ha fel, så kontrollera källorna."), nu.map(visaSvar).flat(),
      !pagar && [el("label", { htmlFor: "f-as" }, nytt ? "Vad vill du veta?" : "Ditt svar"), ruta, el("div", { className: "rad" }, b, !nytt && lank("Nytt samtal", "#/assistent", "knapp ljus"))].filter(Boolean), fel,
      nytt && tidigare.length ? [el("h2", {}, "Tidigare samtal"), ...topp15(tidigare.map(s => kortlank("#/assistent/" + s[0].samtal, kort(s[0].fraga, 90), datum(s[0].nar))))] : null);
    if (pagar) { const har = location.hash; setTimeout(() => { if (location.hash === har) visa(); }, 4000); }
  },

  async skotsel() {
    const d = await api("utskick"), ut = el("div");
    const ny = vem => el("button", { className: "ljus", klick: async () => { const r = await api("lank", "POST", { vem }); ut.replaceChildren(el("div", { className: "klart" }, el("p", {}, `Inloggning för ${vem}. Gäller i tre dagar och kan användas en gång. Öppna den på den dator som ska vara inloggad.`), el("input", { readOnly: true, value: r.lank, "aria-label": "Inloggningslänk", klick: e => e.target.select() }))); } }, vem);
    rita(el("h1", {}, "Skötsel"), el("h2", {}, "Ny inloggningslänk till"), el("div", { className: "rad" }, ["Nils", "Martin", "Thomas"].map(ny)), ut,
      el("h2", {}, "Inloggade enheter"), el("p", {}, "Inloggningen förnyas när enheten används och går ut efter ett år utan besök. Logga ut en enhet som har tappats bort, sålts eller lämnats bort."),
      d.enheter.map(e => el("div", { className: "kort" }, el("strong", {}, `${e.vem}: ${e.enhet || "Okänd enhet"}${e.har ? " (den du använder nu)" : ""}`), el("span", {}, e.senast ? "Användes senast " + datum(e.senast) : "Inte använd sedan uppdateringen"),
        el("div", { className: "rad", style: "margin-bottom:0" }, tabort("enheten", async () => { await api("enheter/" + e.id, "DELETE"); if (e.har) location.href = "/admin/"; else visa(); }, "Logga ut", "Ja, logga ut", "Nej")))),
      el("h2", {}, "Säkerhetskopia"), el("p", {}, d.kopia ? "Texterna kopieras till GitHub varje natt, och hela databasen på servern." : "Databasen kopieras på servern varje natt. Kopian till GitHub är inte inkopplad än."),
      el("div", { className: "rad" }, el("button", { className: "ljus", klick: async e => { e.target.disabled = true; try { await api("kopia", "POST"); } catch { } visa(); } }, "Kopiera nu"), el("a", { href: "/admin/api/innehall.zip", className: "knapp ljus" }, "Hämta texterna")),
      d.kopior.length ? el("ul", {}, d.kopior.map(k => el("li", {}, `${k.nar.slice(0, 16)}: ${k.resultat}`))) : null,
      el("h2", {}, "Mejl"), d.utskick.length ? d.utskick.map(x => el("details", {}, el("summary", {}, `${x.amne} (till ${x.till}, ${x.resultat})`), el("p", { className: "svar" }, x.text))) : el("p", {}, "Inga mejl än."));
  }
};

const ORTFALT = () => [falt("text", "Ditt svar", "", "textarea", { rows: 10 }), falt("plats", "Var ligger platsen?", "till exempel Skåne", "input", { maxLength: 120 }),
  el("details", {}, el("summary", {}, "Lägg till äldre skrivningar och källor"), falt("former", "Äldre skrivningar", "en per rad, till exempel Kyflinge 1300", "textarea", { rows: 4 }), falt("kallor", "Källor", "en per rad", "textarea", { rows: 3 }))];

function enFraga(x, version) {
  if (!x) throw new Error("Frågan finns inte längre.");
  const kom = x.typ === "kommentar";
  const huvud = [el("h1", {}, (kom ? "Kommentar om " : "") + x.namn), el("div", { className: "fraga" }, el("p", {}, el("strong", {}, x.fran || "Någon"), ` skrev den ${datum(x.nar)}:`), el("p", {}, x.mer || (kom ? "" : `Vad betyder ${x.namn}?`)), x.plats && el("p", {}, "Plats: " + x.plats), x.epost && el("p", { className: "dov" }, x.status === "besvarad" ? "E-post: " + x.epost : "Får ett mejl när svaret finns: " + x.epost))];
  const lagg = s => async e => { e.target.disabled = true; try { await api(`fragor/${x.id}/status`, "POST", { status: s }); location.hash = "#/fragor"; } catch (f) { vy.append(felruta(f.message)); } };
  if (x.status === "besvarad") return rita(huvud, el("div", { className: "rad" }, lank("Visa svaret", "#/sidan/" + encodeURIComponent(`/ortnamn/${x.slug}/`)), lank("Ändra svaret", "#/ortnamn/" + x.slug, "knapp ljus")));
  if (x.status === "undanlagd") return rita(huvud, el("div", { className: "rad" }, el("button", { klick: lagg("ny") }, "Ta fram igen")));
  const val = x.finns.length ? [ursprung(x.finns)] : [];
  const bort = el("button", { type: "button", className: "ljus", klick: lagg("undanlagd") }, "Lägg undan utan att svara");
  const fraga = info.assistent && el("button", { type: "button", className: "ljus", klick: () => { minne.spara("assistent", `Vad är känt om ortnamnet ${x.namn}${x.plats ? " (" + x.plats + ")" : ""}?${x.mer ? "\n\nDen som frågar skriver: " + x.mer : ""}`); location.hash = "#/assistent"; } }, "Be assistenten leta källor");
  rita(huvud, fraga && el("div", { className: "rad" }, fraga), redigerare({
    nyckel: "fraga:" + x.id, delar: [...ORTFALT().slice(0, 1), ...val, falt("namn", "Ortnamnet", "så som det ska stå på sidan", "input", { maxLength: 60 }), ...ORTFALT().slice(1)],
    varden: { namn: x.namn, plats: x.plats }, version, bort, skicka: d => api(`fragor/${x.id}/svar`, "POST", d),
    klart: r => klarvy(x.epost ? `Svaret syns nu på sidan, och ${x.fran || "den som frågade"} ${info.test ? "skulle ha fått ett mejl. I testversionen skickas inget" : "får ett mejl"}.` : "Svaret syns nu på sidan.", r, "#/fragor")
  }));
}
async function nyttOrtnamn() {
  const d = await api("ortnamn"), f = ORTFALT(), val = el("div"); f[0][0].firstChild.data = "Vad betyder namnet? ";
  let forra = "";
  const kolla = form => { // finns namnet redan? Fråga då om ursprunget.
    const q = form.elements.namn.value.trim().toLowerCase(); if (q === forra) return; forra = q;
    const finns = d.namn.filter(n => n.namn.toLowerCase() === q);
    val.replaceChildren(...(finns.length ? [ursprung(finns)] : []));
  };
  rita(el("h1", {}, "Nytt ortnamn"), redigerare({ nyckel: "ortnamn:ny", vidAndring: kolla, delar: [falt("namn", "Ortnamnet", "", "input", { maxLength: 60 }), val, ...f], version: d.version, skicka: x => api("ortnamn", "POST", x), klart: r => klarvy("Texten syns nu på sidan.", r, "#/ortnamn") }));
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
  try { await hamtaInfo(); if (jag === tur) await (vyer[namn] || vyer[""])(...arg.filter(Boolean)); }
  catch (e) { rita(el("h1", {}, "Det gick inte"), felruta(e.message), lank("Till start", "#/")); }
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); visa().then(() => vy.focus({ preventScroll: true })); });
visa();
