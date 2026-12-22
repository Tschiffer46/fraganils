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
function tabort(vad, gor, rubrik = "Ta bort", ja = "Ja, ta bort " + vad, nej = "Nej, behåll", klass = "fara") { // två steg, så att inget försvinner av misstag
  const b = el("button", { type: "button", className: klass, klick: () => {
    b.replaceWith(el("span", { className: "rad", style: "margin:0" },
      el("button", { type: "button", className: klass, klick: e => { e.target.disabled = true; gor().catch(x => { vy.append(felruta(x.message)); e.target.disabled = false; }); } }, ja),
      el("button", { type: "button", className: "ljus", klick: e => e.target.parentNode.replaceWith(b) }, nej)));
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
// Finns platslistan väljer Nils också vilken plats det gäller, så markeras den på sidan som finns.
function ursprung(finns, var_) {
  const val = (varde, rubrik, text) => el("label", { className: "val" }, el("input", { type: "radio", name: "slug", value: varde, required: true }), el("span", {}, el("strong", {}, rubrik), text));
  const falten = el("fieldset", {}, el("legend", {}, `${finns[0].namn} finns redan på sidan. Har den här platsen samma ursprung?`),
    finns.map(n => val(n.slug, "Samma ursprung", `Texten läggs till under det som redan står om ${n.namn}${n.plats ? " (" + n.plats + ")" : ""}.`)),
    val("", "Annat ursprung", "Platsen får en egen sida. Det som redan står ändras inte."));
  if (!info.platser) return falten;
  const plats = el("div");
  api(`ortnamn/${finns[0].slug}/platser?plats=${encodeURIComponent(var_ || "")}`).then(d => {
    if (!d.rader.length) return;
    const lista = el("select", { id: "f-plats_id", name: "plats_id" }, el("option", { value: "" }, "Vet inte"), d.rader.map(p => el("option", { value: p.id }, platsnamn(p) + (p.huvud ? " (den du redan förklarar)" : ""))));
    lista.addEventListener("change", () => { // är platsen redan markerad är ursprunget redan bestämt
      const p = d.rader.find(x => x.id === lista.value), v = p && (p.huvud || p.val === "samma" ? finns[0].slug : p.val === "annat" ? "" : null);
      if (typeof v === "string") for (const r of falten.querySelectorAll("[name=slug]")) r.checked = r.value === v;
    });
    plats.replaceChildren(el("label", { htmlFor: "f-plats_id" }, "Vilken plats gäller det?", el("small", {}, var_ ? `Den som frågar skrev: ${var_}` : "Platserna kommer från Lantmäteriet")), lista, el("input", { type: "hidden", name: "finns", value: finns[0].slug }));
  }).catch(() => { }); // listan är en hjälp, svaret går att skriva utan den
  return el("div", {}, plats, falten);
}
const platsnamn = p => [p.namn, p.socken && p.socken + " socken", p.lan].filter(Boolean).join(", ");
// Den tecknade assistenten. Syns bara när assistenten är inkopplad.
const figur = () => { const d = el("div", { className: "figur", "aria-hidden": "true" }); d.innerHTML = '<svg viewBox="0 0 120 130"><path d="M14 128c0-34 18-46 46-46s46 12 46 46z" fill="#fff" stroke="#1B1914" stroke-width="4"/><path d="M48 82l12 20 12-20z" fill="#26402F" stroke="#1B1914" stroke-width="3"/><path d="M60 102v26" stroke="#1B1914" stroke-width="3"/><circle cx="60" cy="48" r="32" fill="#F0CFA8" stroke="#1B1914" stroke-width="4"/><path d="M27 46C24 14 44 6 62 8c22 1 34 14 31 38-6-4-9-12-10-18-14 8-38 8-50 4-1 6-3 11-6 14z" fill="#5B3A22" stroke="#1B1914" stroke-width="3"/><g fill="#fff" stroke="#1B1914" stroke-width="3"><circle cx="47" cy="51" r="11"/><circle cx="73" cy="51" r="11"/><path d="M58 51h4"/></g><circle cx="48" cy="52" r="3.5"/><circle cx="72" cy="52" r="3.5"/><path d="M50 69q10 7 20 0" fill="none" stroke="#1B1914" stroke-width="3" stroke-linecap="round"/><path d="M82 106h13v14H82z" fill="#E9C46A" stroke="#1B1914" stroke-width="3"/></svg>'; return d; };
const kortlank = (till, rubrik, under) => el("a", { href: till, className: "kort" }, el("strong", {}, rubrik), under && el("span", {}, under));

const vyer = {
  async ""() {
    const n = info.fragor, m = info.kommentarer, s = info.statistik, k = (text, till, extra) => el("a", { href: till, className: "knapp" + (extra ? "" : " ljus") }, text, extra);
    const vantar = [n && (n === 1 ? "en ny fråga" : `${n} nya frågor`), m && (m === 1 ? "en kommentar" : `${m} kommentarer`)].filter(Boolean).join(" och ");
    rita(el("div", { className: "statistik" },
        el("p", {}, s.sidor ? ["Senaste 7 dagarna: ", el("b", {}, s.besok.toLocaleString("sv-SE")), " besök, ", el("b", {}, s.sidor.toLocaleString("sv-SE")), s.sidor === 1 ? " läst sida. " : " lästa sidor. "] : "Här ser du hur mycket sidan läses, så snart någon har varit inne. ", el("b", {}, s.svar), " av 10 frågor besvarade den här månaden."),
        s.mest && el("p", {}, "Det du skrev om ", el("b", {}, s.mest.namn), ` har lästs ${ganger(s.mest.antal)} den här veckan.`)),
      el("div", { className: "halsning" }, info.assistent && figur(), el("div", {}, el("h1", {}, `Hej ${info.vem}! Vad vill du göra i dag?`), el("p", {}, vantar ? `Du har fått ${vantar}.` : "Det finns inga nya frågor just nu."))),
      el("div", { className: "stora" },
        k("Gå till inkorgen", "#/fragor", n + m ? el("b", { "aria-label": n + m + " nya" }, n + m) : null),
        k("Lägg till ett nytt ortnamn", "#/ortnamn/ny"), k("Skriv en limerick", "#/lista/limerickar/ny"), k("Skriv en fundra", "#/lista/fundror/ny"), k("Lägg till ett mini-faktum", "#/lista/minifakta/ny"),
        info.assistent && k("Fråga din forskningsassistent", "#/assistent"), k("Anteckningsblocket", "#/anteckningar"), info.vem !== "Martin" && k("Skicka en fråga till Martin", "#/martin")),
      el("h2", {}, "Ändra något som redan finns"),
      el("div", { className: "stora" }, k("Ortnamn A–Ö", "#/ortnamn"), k("Limerickar", "#/lista/limerickar"), k("Fundror", "#/lista/fundror"), k("Mini-fakta", "#/lista/minifakta"), k("Andra texter", "#/texter"), k("Ångra en ändring", "#/historik"), info.vem !== "Nils" && k("Skötsel", "#/skotsel")));
  },

  async martin() {
    const ruta = el("textarea", { id: "f-ma", rows: 8, value: minne.las("martin") || "" }), fel = el("div");
    ruta.addEventListener("input", () => minne.spara("martin", ruta.value));
    const b = el("button", { klick: async () => { b.disabled = true; try { await api("martin", "POST", { text: ruta.value }); minne.bort("martin"); rita(el("div", { className: "klart", role: "status" }, el("h1", {}, "Skickat!"), el("p", {}, info.test ? "I testversionen går inget mejl iväg, men Martin kan läsa det under Skötsel." : "Martin får det som ett mejl."))); } catch (e) { fel.replaceChildren(felruta(e.message)); b.disabled = false; } } }, "Skicka");
    rita(el("h1", {}, "Skicka en fråga till Martin"), el("label", { htmlFor: "f-ma" }, "Vad vill du fråga eller berätta?"), ruta, el("div", { className: "rad" }, b), fel);
  },

  async sidan(url) { // en sida på webbplatsen, visad här så att man alltid hittar tillbaka
    rita(el("iframe", { src: decodeURIComponent(url).replace(/^\/*/, "/"), title: "Sidan som besökarna ser den", style: "height:80vh" }));
  },

  async anteckningar() {
    const d = await api("anteckningar"), ruta = el("textarea", { id: "f-ant", className: "gul", rows: 14, value: d.text }), lage = el("p", { className: "mitt", role: "status" }, "Sparas av sig självt.");
    let ur;
    const spara = async () => { try { await api("anteckningar", "PUT", { text: ruta.value }); lage.textContent = "Sparat."; } catch (e) { lage.textContent = e.message; } };
    ruta.addEventListener("input", () => { lage.textContent = "Sparar …"; clearTimeout(ur); ur = setTimeout(spara, 800); });
    ruta.addEventListener("blur", () => { clearTimeout(ur); spara(); });
    rita(el("h1", {}, "Anteckningsblocket"), el("label", { htmlFor: "f-ant" }, "Skriv vad du vill", el("small", {}, "Bara du ser det här. Det kommer aldrig ut på sidan.")), ruta, lage);
  },

  async fragor(id) {
    const d = await api("fragor");
    if (id) return enFraga(d.fragor.find(x => x.id == id), d.version);
    const rubrik = x => el("strong", {}, x.namn + (x.plats ? ", " + x.plats : "")), fran = x => el("span", {}, `${x.fran || "Någon"}, ${datum(x.nar)}`);
    const status = (x, s) => async e => { e.target.disabled = true; try { await api(`fragor/${x.id}/status`, "POST", { status: s }); visa(); } catch (f) { e.target.after(felruta(f.message)); } };
    const oppen = x => { // Nils ser direkt om han redan har förklarat namnet
      const f = x.typ === "fraga" && x.finns[0];
      return el("div", { className: "kort" }, rubrik(x), fran(x), x.mer ? el("p", { className: "citat" }, "”" + kort(x.mer, 400) + "”") : null,
        f && el("p", { className: "redan" }, `Du har redan förklarat ${f.namn}${f.ar ? " (" + f.ar + ")" : ""}. `, el("a", { href: "#/sidan/" + encodeURIComponent(`/ortnamn/${f.slug}/`) }, "Läs det")),
        el("div", { className: "rad" }, f && skickaLanken(x, f), lank(f ? "Skriv ett svar till" : x.typ === "kommentar" ? "Läs och svara" : "Svara", "#/fragor/" + x.id, "knapp" + (f ? " ljus" : "")), el("button", { className: "ljus", klick: status(x, "undanlagd") }, "Spara till senare")));
    };
    const klar = x => el("a", { href: "#/fragor/" + x.id, className: "kort" }, rubrik(x), fran(x));
    const grupp = (titel, villkor, kort_) => { const r = d.fragor.filter(villkor); return r.length ? [el("h2", {}, `${titel} (${r.length})`), ...topp15(r.map(kort_))] : []; };
    const nya = [...grupp("Nya frågor", x => x.status === "ny" && x.typ === "fraga", oppen), ...grupp("Kommentarer att granska", x => x.status === "ny" && x.typ === "kommentar", oppen)];
    rita(el("h1", {}, "Din inkorg"), nya.length ? nya : el("p", { className: "mitt" }, "Det finns inga nya frågor just nu."), grupp("Sparade till senare", x => x.status === "undanlagd", klar), grupp("Besvarade", x => x.status === "besvarad", klar));
  },

  async ortnamn(slug, del) {
    if (slug === "ny") return nyttOrtnamn();
    if (slug && del === "platser") return platserna(slug);
    if (slug) return ettOrtnamn(slug);
    const d = await api("ortnamn"), ut = el("div");
    const vik = s => s.toLowerCase();
    const sok = el("input", { id: "sok", type: "search", placeholder: "Skriv en del av namnet" });
    const lista = () => { const q = vik(sok.value.trim()), r = d.namn.filter(n => vik(n.namn).includes(q)); if (q) r.sort((a, b) => vik(b.namn).startsWith(q) - vik(a.namn).startsWith(q)); ut.replaceChildren(...(r.length ? topp15(r.map(n => kortlank("#/ortnamn/" + n.slug, n.namn, [n.plats, n.ny ? "ny fråga" : n.senast && "du ändrade nyligen"].filter(Boolean).join(" · ")))) : [el("p", {}, "Inget ortnamn heter så.")])); };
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
    rita(figur(), el("h1", {}, "Din forskningsassistent"), el("p", { className: "mitt" }, "Bara du ser mig. Jag kan ha fel, så kontrollera källorna."), nu.map(visaSvar).flat(),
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
      el("h2", {}, "Platser från Lantmäteriet"), el("p", {}, d.platser ? `${d.platser.toLocaleString("sv-SE")} platser är inlästa.` : "Inte inlästa än. Listan över platser med samma namn syns först när Thomas har läst in filen."),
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
  const val = x.finns.length ? [ursprung(x.finns, x.plats)] : [];
  const bort = el("button", { type: "button", className: "ljus", klick: lagg("undanlagd") }, "Spara till senare");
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
  rita(el("h1", {}, d.namn), info.platser && el("div", { className: "rad" }, lank("Alla platser som heter " + d.namn, `#/ortnamn/${slug}/platser`, "knapp ljus")), redigerare({
    nyckel: `ortnamn:${slug}:${d.version}`, version: d.version,
    delar: [...d.texter.map((t, i) => falt("text" + i, n > 1 ? `Text ${i + 1}` : "Text", "", "textarea", { rows: Math.min(16, 4 + Math.ceil(t.length / 60)) })), falt("plats", "Var ligger platsen?", "", "input", { maxLength: 120 }), falt("former", "Äldre skrivningar", "en per rad, till exempel Kyflinge 1300", "textarea", { rows: 4 })],
    varden: { ...Object.fromEntries(d.texter.map((t, i) => ["text" + i, t])), plats: d.plats, former: d.former },
    skicka: x => api("ortnamn/" + slug, "PUT", { ...x, texter: d.texter.map((_, i) => x["text" + i]) }), klart: r => klarvy("Ändringen syns nu på sidan.", r, "#/ortnamn")
  }));
}

function skickaLanken(x, f) {
  return tabort("", async () => { await api(`fragor/${x.id}/lank`, "POST", { slug: f.slug }); rita(el("div", { className: "klart", role: "status" }, el("h1", {}, "Klart!"), el("p", {}, !x.epost ? "Frågan är markerad som besvarad." : info.test ? `${x.fran || "Den som frågade"} skulle ha fått ett mejl med länken. I testversionen skickas inget.` : `${x.fran || "Den som frågade"} får ett mejl med länken.`)), el("div", { className: "rad" }, lank("Till inkorgen", "#/fragor"))); window.scrollTo(0, 0); },
    x.epost ? "Skicka länken" : "Redan besvarad", x.epost ? `Ja, skicka länken till ${x.fran || "den som frågade"}` : "Ja, markera som besvarad", "Nej", "");
}

// Alla platser med samma namn: Nils markerar var hans förklaring gäller.
let karta = null;
async function platserna(slug) {
  const d = await api(`ortnamn/${slug}/platser`), sida = "#/ortnamn/" + slug;
  karta = karta || await (await fetch("/admin/filer/sverige.json")).json();
  if (!d.rader.length) return rita(el("h1", {}, "Platser som heter " + d.namn), el("p", { className: "mitt" }, `Lantmäteriets register har ingen plats som heter ${d.namn}.`), el("div", { className: "rad" }, lank("Tillbaka", sida)));
  const NS = "http://www.w3.org/2000/svg", s = (typ, egen) => { const e = document.createElementNS(NS, typ); for (const k in egen) e.setAttribute(k, egen[k]); return e; };
  const svg = s("svg", { viewBox: karta.ruta, class: "karta", role: "img", "aria-label": `Karta över Sverige med ${d.rader.length} platser` });
  svg.append(s("path", { d: karta.vag, class: "land" }));
  const huvud = el("input", { type: "hidden", name: "huvud", value: d.huvud }), gissat = el("p", { className: "redan" });
  const visaPa = r => { for (const x of rader) { x.ruta.classList.toggle("vald", x === r); x.prick.classList.toggle("vald", x === r); } svg.append(r.prick); };
  const rader = d.rader.map((p, i) => {
    const prick = s("circle", { cx: p.e / 1000, cy: 7700 - p.n / 1000, r: 11 });
    const val = (v, t) => el("label", {}, el("input", { type: "radio", name: "p:" + p.id, value: v, checked: v === p.val }), el("span", {}, t));
    const knappar = el("div", { className: "trev", role: "radiogroup", "aria-label": "Ursprung för " + platsnamn(p) }, val("samma", "Samma ursprung"), val("annat", "Annat"), val("", "Vet ej"));
    const byt = el("button", { type: "button", className: "ljus liten", klick: () => { huvud.value = p.id; huvud.dispatchEvent(new Event("input", { bubbles: true })); } }, "Det är den här jag förklarar");
    const ruta = el("div", { className: "kort plats", hidden: i >= 15 }, el("strong", {}, p.namn), el("span", {}, [p.typ, p.socken && p.socken + " socken", p.lan].filter(Boolean).join(", ")), p.namns && el("span", {}, `. ${p.namns} nämns i din text.`),
      el("p", { className: "markt" }, "Det här är platsen du förklarar"), knappar, el("div", { className: "rad" }, el("button", { type: "button", className: "ljus liten", klick: () => { visaPa(r); svg.scrollIntoView({ block: "center" }); } }, "Visa på kartan"), byt));
    const r = { p, prick, ruta, knappar, byt };
    prick.addEventListener("click", () => { visaAlla(ruta.hidden); visaPa(r); ruta.scrollIntoView({ block: "center" }); });
    svg.append(prick);
    return r;
  });
  const fler = el("button", { type: "button", className: "ljus", klick: () => visaAlla(true) }, `Visa alla ${rader.length}`);
  const visaAlla = ja => { if (!ja) return; rader.forEach(r => r.ruta.hidden = false); fler.hidden = true; };
  fler.hidden = rader.length <= 15;
  const ovriga = rader.length > 2 && tabort("", async () => { visaAlla(true); let sist; for (const r of rader) { const k = r.knappar.querySelectorAll("input"); if (r.p.id !== huvud.value && k[2].checked) { k[0].checked = true; sist = k[0]; } } sist && sist.dispatchEvent(new Event("input", { bubbles: true })); ovrigaRad.replaceChildren(el("p", {}, "Alla som stod på ”Vet ej” är nu markerade. Inget är publicerat än.")); }, "Markera alla som samma ursprung", "Ja, alla som står på ”Vet ej”", "Nej", "ljus");
  const ovrigaRad = el("div", { className: "rad" }, ovriga || null);
  let valt = null;
  const farga = f => {
    for (const r of rader) {
      const h = r.p.id === huvud.value, v = h ? "huvud" : f.elements["p:" + r.p.id].value || "vetej";
      r.ruta.dataset.val = r.prick.dataset.val = v; r.knappar.hidden = h; r.byt.hidden = h;
      if (h && valt !== r) { valt = r; f.querySelector(".platser").prepend(r.ruta); r.ruta.hidden = false; }
    }
    gissat.textContent = !huvud.value ? "Vilken av platserna är det du förklarar? Tryck på knappen vid den." : d.gissat && huvud.value === d.huvud ? "Platsen överst är en gissning utifrån din text. Är det fel, tryck på ”Det är den här jag förklarar” vid rätt plats." : "";
    gissat.hidden = !gissat.textContent;
  };
  rita(el("h1", {}, "Alla platser som heter " + d.namn), el("p", { className: "mitt" }, "Gäller din förklaring även de andra? Bara du ser knapparna."),
    redigerare({
      nyckel: `platser:${slug}:${d.version}`, version: d.version, vidAndring: farga,
      delar: [huvud, svg, el("p", { className: "tecken" }, [["huvud", "Den du förklarar"], ["samma", "Samma ursprung"], ["annat", "Annat"], ["vetej", "Vet ej"]].map(([v, x]) => el("span", {}, el("i", { "data-val": v }), x))), el("p", { className: "mitt dov" }, "Platser: © Lantmäteriet"), gissat, ovrigaRad, el("div", { className: "platser" }, rader.map(r => r.ruta)), el("div", { className: "rad" }, fler)],
      skicka: x => api(`ortnamn/${slug}/platser`, "PUT", x), klart: r => klarvy("Dina val är sparade.", r, sida)
    }));
}

let tur = 0;
async function visa() {
  const jag = ++tur, [namn, ...arg] = location.hash.replace(/^#\/?/, "").split("/");
  try { await hamtaInfo(); if (jag === tur) await (vyer[namn] || vyer[""])(...arg.filter(Boolean)); }
  catch (e) { rita(el("h1", {}, "Det gick inte"), felruta(e.message), lank("Till start", "#/")); }
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); visa().then(() => vy.focus({ preventScroll: true })); });
// En knapp till sidan man redan är på ger ingen "hashchange", så den ritas om här.
document.addEventListener("click", e => { const a = e.target.closest("a"); if (a && a.hash && a.hash === location.hash && a.pathname === location.pathname) { e.preventDefault(); window.scrollTo(0, 0); visa(); } });
visa();
