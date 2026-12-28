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
async function api(vag, metod, data, stangs) {
  let s;
  try {
    s = await fetch("/admin/api/" + vag, {
      method: metod || "GET", headers: { "X-Fraganils": "1", ...(metod ? { "Content-Type": "application/json" } : {}) },
      body: metod ? JSON.stringify(data || {}) : undefined, keepalive: !!stangs
    });
  } catch { throw new Error("Det gick inte att nå servern. Kontrollera internet och försök igen. Det du skrivit finns kvar."); }
  const j = await s.json().catch(() => ({}));
  if (!s.ok) throw new Error(j.fel || "Något gick fel. Försök igen.");
  return j;
}
const minne = { // korta rutor (assistenten, frågan till Martin) sparas bara i webbläsaren
  las(k) { try { return JSON.parse(localStorage.getItem("utkast:" + k)); } catch { return null; } },
  spara(k, v) { try { localStorage.setItem("utkast:" + k, JSON.stringify(v)); } catch { } },
  bort(k) { try { localStorage.removeItem("utkast:" + k); } catch { } }
};
// Pågående arbete. Sparas i webbläsaren vid varje tangenttryck och på servern strax efter, så att det
// finns kvar även om fönstret stängs, nätet försvinner eller Nils fortsätter på en annan dator.
const utkast = {
  vantar: new Map(), ur: 0, ko: Promise.resolve(),
  plats: k => `pagar:${info.vem}:${k}`,
  lokalt(k) { try { return JSON.parse(localStorage.getItem(this.plats(k))); } catch { return null; } },
  skriv(k, u) { try { localStorage.setItem(this.plats(k), JSON.stringify(u)); } catch { } },
  las(k) { return info.utkast.find(u => u.nyckel === k) || null; },
  // Väljer det nyaste av webbläsarens och serverns. Det som servern har haft men inte har längre är publicerat eller borttaget.
  jamfor() {
    const har = new Map(info.utkast.map(u => [u.nyckel, u])), fore = this.plats("");
    let nycklar = [];
    try { nycklar = Object.keys(localStorage).filter(k => k.startsWith(fore)).map(k => k.slice(fore.length)); } catch { }
    for (const k of nycklar) {
      const u = this.lokalt(k), s = har.get(k);
      if (u && !u.sparad && u.ms > (s ? s.ms : 0)) { har.set(k, u); this.vantar.set(k, u); }
      else if (!s) try { localStorage.removeItem(this.plats(k)); } catch { }
    }
    info.utkast = [...har.values()].sort((a, b) => b.ms - a.ms);
    if (this.vantar.size) this.spola().catch(() => { });
  },
  spara(u, klart) {
    u.ms = Date.now(); u.sparad = false;
    this.skriv(u.nyckel, u); this.vantar.set(u.nyckel, u);
    clearTimeout(this.ur); this.ur = setTimeout(() => this.spola().then(() => klart(true), () => klart(false)), 1200);
  },
  spola(stangs) { // skickar allt som väntar, i tur och ordning
    clearTimeout(this.ur);
    const skicka = async () => {
      for (const [k, u] of [...this.vantar]) {
        const { sparad, nar, ...d } = u;
        await api("utkast", "PUT", d, stangs && JSON.stringify(d).length < 60000);
        if (this.vantar.get(k) === u) { this.vantar.delete(k); u.sparad = true; this.skriv(k, u); }
      }
    };
    return stangs ? skicka() : (this.ko = this.ko.catch(() => { }).then(skicka));
  },
  bort(k) {
    this.vantar.delete(k); info.utkast = info.utkast.filter(u => u.nyckel !== k);
    try { localStorage.removeItem(this.plats(k)); } catch { }
    return this.ko = this.ko.catch(() => { }).then(() => api("utkast", "DELETE", { nyckel: k }));
  }
};
const stang = () => { if (info && utkast.vantar.size) utkast.spola(true).catch(() => { }); };
window.addEventListener("pagehide", stang);
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") stang(); });
// Det ifyllda, jämförbart: tomma fält räknas inte.
const lika = o => JSON.stringify(Object.entries(o).filter(([k, v]) => v && k !== "finns").sort(([a], [b]) => a < b ? -1 : 1));
const marke = p => { let h = 5381; for (const c of (p.title || "") + "\n" + p.text) h = (h * 33 ^ c.codePointAt(0)) >>> 0; return "~" + h.toString(36); };
const felruta = t => el("div", { className: "fel", role: "alert" }, el("p", {}, t));
const lank = (text, till, klass) => el("a", { href: till, className: klass || "knapp" }, text);
const datum = s => { const d = new Date(s.replace(" ", "T")); return isNaN(d) ? s : d.toLocaleDateString("sv-SE", { day: "numeric", month: "long", year: "numeric" }); };
const kort = (t, n) => t.length > n ? t.slice(0, n).replace(/\s+\S*$/, "") + " …" : t;
const hem = () => el("p", { className: "hem mitt" }, lank("← Till start", "#/", "knapp flytt"));
function rita(...barn) { vy.replaceChildren(...[location.hash.replace(/^#\/?/, "") && hem(), ...barn.flat()].filter(Boolean)); }
// Kursiv (*så här*) och asterisk (\\*kuvl-) i assistentens svar. Allt annat visas som vanlig text.
function markerad(t) {
  return t.split(/(\\\*|\*\*[^*\n]+\*\*|\*[^*\n]+\*)/).map(d => d === "\\*" ? "*" : /^\*\*.+\*\*$/.test(d) ? el("strong", {}, helaLed(d.slice(2, -2))) : /^\*.+\*$/.test(d) ? el("em", {}, helaLed(d.slice(1, -1))) : helaLed(d)).flat();
}
// "-thorp" får inte delas efter bindestrecket vid radbyte. Tecknet är ett vanligt bindestreck, så att det går att kopiera.
const helaLed = t => t.split(/((?:^|[\s(”’'"])-\p{L}+)/u).map(d => { const m = /^([^-]?)(-\p{L}+)$/u.exec(d); return m ? [m[1], el("span", { className: "helt" }, m[2])] : d; }).flat();

// Assistentens underlag: varje steg i en egen ruta med sitt nummer. Vanliga svar visas som löpande text.
const STEG = ["Gamla stavningar", "Terrängen", "Vad källorna säger", "Hypoteser"], TANKAR = "Assistentens egna tankar";
const STEGRAD = new RegExp(`^\\s*(?:\\d[.)]\\s*)?(#+\\s*|\\*\\*\\s*)?(?:\\d[.)]\\s*)?(${[...STEG, TANKAR].join("|")})\\s*[.:]?\\s*(?:\\*\\*)?\\s*[.:]?\\s*(.*)$`, "i");
function svaret(x) {
  const rutor = [], fore = [], text = t => el("p", { className: "svar" }, markerad(t.join("\n").trim()));
  for (const r of x.svar.split("\n")) {
    const m = STEGRAD.exec(r);
    if (m && (m[1] || !m[3])) rutor.push({ namn: m[2], rader: m[3] ? [m[3]] : [] }); else (rutor.length ? rutor[rutor.length - 1].rader : fore).push(r);
  }
  const kallor = x.kallor.length ? el("details", {}, el("summary", {}, `Visa källorna (${x.kallor.length})`), el("ul", {}, x.kallor.map(k => el("li", {}, el("a", { href: k.url, rel: "noreferrer", target: "_blank" }, k.titel))))) : null;
  if (rutor.length < 2) return el("div", {}, text(x.svar.split("\n")), kallor);
  const sista = rutor[rutor.length - 1].rader; // "Vad tror du, Nils?" hör till hela underlaget, inte till sista rutan
  while (sista.length && !sista[sista.length - 1].trim()) sista.pop();
  const slut = /^\W*Vad tror du/i.test(sista[sista.length - 1] || "") ? [sista.pop()] : null;
  return el("div", {}, fore.join("").trim() ? text(fore) : null, rutor.map(r => {
    const nr = STEG.findIndex(s => s.toLowerCase() === r.namn.toLowerCase()) + 1;
    return el("section", { className: "stegruta", "data-mal": nr ? "steg " + nr : "assistentens tankar" }, el("h2", {}, nr ? el("b", {}, nr) : null, nr ? STEG[nr - 1] : TANKAR), text(r.rader));
  }), slut && text(slut), kallor);
}
// Visar vad assistenten gör, en rad i taget, och säger till när den är klar. Bara raden byts, så att sidan inte hoppar.
function arbetar(samtal, klar) {
  const steg = el("p", { role: "status", className: "steg" }, "Läser din fråga"), ruta = el("div", { className: "mitt" }, figur(true), steg, el("p", { className: "dov" }, "Det kan ta några minuter. Du kan göra annat under tiden, svaret finns kvar här."));
  let visade = 0, rader = [], varv = 0;
  const ur = setInterval(async () => {
    if (!steg.isConnected) return clearInterval(ur);
    if (visade < rader.length) { visade = Math.max(visade + 1, rader.length - 2); steg.replaceWith(steg); steg.textContent = rader[visade - 1]; }
    if (varv++ % 2) return;
    const n = await api("assistent?samtal=" + samtal).catch(() => null), x = n && n.samtal[n.samtal.length - 1];
    if (!x || !steg.isConnected) return;
    if (n.samtal.some(y => y.status === "pågår")) rader = n.samtal.find(y => y.status === "pågår").steg; else { clearInterval(ur); klar(n.samtal); }
  }, 1800);
  return ruta;
}
function falt(namn, rubrik, hjalp, typ, extra) {
  const id = "f-" + namn;
  return [el("label", { htmlFor: id }, rubrik + " ", hjalp && el("small", {}, hjalp)), el(typ || "input", { id, name: namn, ...(extra || {}) })];
}

// En sida på webbplatsen i en ram. Rullar fram till raden `leta` och ramar in den, annars syns inte
// en ny limerick längst ner på en lång sida och det ser ut som om inget har hänt.
// Sidan hämtas här och läggs in som text (srcdoc). Servern framför appen svarar att sidor inte får visas i en ram
// (X-Frame-Options: DENY), och med en vanlig adress i ramen blev den därför grå.
const enkel = s => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
function ram(url, leta, egen) {
  const r = el("iframe", egen), q = enkel(leta || "").slice(0, 60);
  const hamta = async till => {
    let text;
    try {
      const s = await fetch(till);
      if (!/text\/html/.test(s.headers.get("Content-Type"))) return window.open(till, "_blank", "noopener"); // en bild till exempel
      const bas = el("base", { href: s.url.split("#")[0] }).outerHTML;
      text = (await s.text()).replace(/<head[^>]*>/i, h => h + bas);
    } catch { text = "<p style='font:24px sans-serif;padding:24px'>Sidan gick inte att hämta. Kontrollera internet och försök igen.</p>"; }
    r.dataset.hopp = till.split("#")[1] || "";
    r.srcdoc = text;
  };
  hamta(url);
  r.addEventListener("load", () => {
    if (!r.srcdoc) return; // den tomma ramen, innan sidan har hämtats
    try {
      const d = r.contentDocument;
      d.addEventListener("click", e => { // länkar öppnas i samma ram, på samma sätt
        const a = e.target.closest && e.target.closest("a[href]"); if (!a || e.defaultPrevented) return;
        const u = new URL(a.href);
        e.preventDefault();
        if (u.origin !== location.origin) { if (/^https?:$/.test(u.protocol)) window.open(u.href, "_blank", "noopener"); }
        else if (u.hash && u.pathname === new URL(d.baseURI).pathname) d.getElementById(decodeURIComponent(u.hash.slice(1)))?.scrollIntoView();
        else hamta(u.href);
      });
      d.addEventListener("submit", e => e.preventDefault(), true); // formulären är bara till för att tittas på här
      if (r.dataset.hopp) d.getElementById(decodeURIComponent(r.dataset.hopp))?.scrollIntoView();
      const gang = q && d.createTreeWalker(d.querySelector("main") || d.body, 4);
      for (let n; gang && (n = gang.nextNode());) if (enkel(n.data).includes(q)) {
        const e = n.parentElement.closest("p,li,article,blockquote,div") || n.parentElement;
        e.style.outline = "5px solid #E9C46A"; e.style.outlineOffset = "8px";
        r.contentWindow.scrollTo({ top: Math.max(0, e.getBoundingClientRect().top + r.contentWindow.scrollY - 90), behavior: "instant" });
        break;
      }
    } catch { } // sidan visas ändå, från början
  });
  return r;
}
// Första raden som är ny eller ändrad.
function nyRad(nu, fore) {
  for (const [k, v] of Object.entries(nu)) if (/^(text\d*|title|limerick|fundra|hjarnretare)$/.test(k)) {
    const gamla = new Set(String(fore[k] || "").split("\n")), rad = v.split("\n").find(x => x.trim() && !gamla.has(x));
    if (rad) return rad.replace(/[*\\]/g, "").trim();
  }
  return "";
}
let senast = {}; // det som nyss publicerades, så att "Visa sidan" hittar dit

// Ett formulär med "Titta hur det blir" → "Publicera". Används överallt. `gammal` är nyckeln som utkastet hade förut.
// Sidan där Nils svarar och skriver lägger till: `publicera` (knappens text, i stället för "Titta hur det blir"), `fragor` (det som
// behöver väljas innan han ser hur det blir), `knappar` och `under` (visas under knapparna) och `tomt` (går att spara även tom).
function redigerare({ nyckel, gammal, rubrik, vag, delar, varden, version, skicka, klart, bort, vidAndring, publicera, fragor, knappar, under, tomt }) {
  const f = el("form", { autocomplete: "off", noValidate: true }), fel = el("div"), titt = el("div"), lage = el("p", { className: "mitt dov", role: "status" });
  const las = () => Object.fromEntries(new FormData(f));
  let resten = {}; // ur utkastet: fält som inte har hunnit komma fram än, till exempel listan över platser
  const satt = v => { for (const [k, x] of Object.entries(v || {})) { const e = f.elements[k]; if (!e || x === null || x === undefined) continue; delete resten[k]; if (e instanceof RadioNodeList) for (const r of e) r.checked = r.value === x; /* e.value = "" fungerar inte i alla webbläsare */ else if (e.tagName !== "SELECT" || [...e.options].some(o => o.value === x)) e.value = x; } };
  const val = fragor && el("div", { className: "forst", hidden: true }, el("h2", {}, "En sak innan du ser hur det blir"), fragor,
    el("div", { className: "rad" }, el("button", { type: "submit" }, "Titta hur det blir"), el("button", { type: "button", className: "ljus", klick: () => { val.hidden = true; rad.hidden = false; f.elements.text.focus(); } }, "Tillbaka till texten")));
  f.append(...delar.flat().filter(Boolean), ...(under || []).flat(), val || "");
  if (varden && varden.plats_id && !f.elements.plats_id) resten.plats_id = varden.plats_id; // listan över platser kommer strax
  satt(varden);
  const start = { ...resten, ...las() };
  const titel = d => typeof rubrik === "function" ? rubrik(d) : rubrik;
  let har = utkast.las(nyckel);
  if (!har) for (const k of [nyckel, gammal].filter(Boolean)) { const d = minne.las(k); if (d) { har = { data: JSON.stringify(d), start: lika(start) }; minne.bort(k); utkast.spara({ nyckel, vag: vag || location.hash, rubrik: titel(d), ...har }, () => { }); break; } }
  if (har && lika(JSON.parse(har.data)) !== lika(start)) {
    resten = { ...resten, ...JSON.parse(har.data) }; satt({ ...resten });
    const ruta = el("div", { className: "redan" }, el("p", {}, !tomt && har.start && har.start !== lika(start) ? "Det du skrev senast finns kvar här. Texten på sidan har ändrats sedan du började, så titta noga innan du publicerar." : "Det du skrev senast finns kvar här."),
      el("button", { type: "button", className: "ljus liten", klick: () => { utkast.bort(nyckel).catch(() => { }); visa(); } }, "Börja om från början"));
    f.prepend(ruta);
  }
  const klocka = () => new Date().toLocaleTimeString("sv-SE", { hour: "2-digit", minute: "2-digit" });
  const lagra = anda => {
    const d = { ...resten, ...las() };
    if (lika(d) === lika(start) && !anda && !(tomt && har)) { utkast.bort(nyckel).catch(() => { }); lage.textContent = ""; return false; }
    lage.textContent = "Sparar …";
    har = { nyckel, vag: vag || location.hash, rubrik: titel(d), data: JSON.stringify(d), start: (har && har.start) || lika(start) };
    utkast.spara(har,
      ok => { lage.textContent = ok ? `Sparat kl. ${klocka()}. Inget är publicerat än.` : "Servern svarar inte just nu. Det du skrivit är sparat i den här datorn."; });
    return true;
  };
  f.addEventListener("input", () => { vidAndring && vidAndring(f); lagra(); fel.replaceChildren(); f.querySelectorAll(".valfel").forEach(x => x.remove()); titt.replaceChildren(); rad.hidden = !!val && !val.hidden; });
  f.addEventListener("nyafalt", () => satt({ ...resten }));
  if (vidAndring) { vidAndring(f); satt({ ...resten }); vidAndring(f); }
  const knapp = el("button", { type: "submit" }, publicera || "Titta hur det blir");
  const senare = el("button", { type: "button", className: "ljus", klick: async () => {
    fel.replaceChildren();
    if (!lagra(tomt)) return visaFel("Du har inte skrivit något nytt än.");
    senare.disabled = true;
    let ok = true; try { await utkast.spola(); } catch { ok = false; }
    const hit = location.hash;
    rita(el("div", { className: "klart", role: "status" }, el("h1", {}, "Sparat!"), el("p", {}, ok ? "Det ligger under ”Pågående arbete” på startsidan. Inget är publicerat." : "Servern svarar inte just nu, men det du skrivit är sparat i den här datorn. Det ligger under ”Pågående arbete” på startsidan.")),
      el("div", { className: "rad" }, lank("Fortsätt skriva", vag || hit, "knapp ljus")));
    window.scrollTo(0, 0);
  } }, "Spara och fortsätt senare");
  const rad = el("div", { className: "rad" + (publicera ? " tre" : "") }, knapp, knappar, senare, bort);
  if (under) f.querySelector(".under").before(rad, lage); else f.append(rad, lage);
  const visaFel = (text, knapp_) => { fel.replaceChildren(el("div", { className: "fel", role: "alert" }, el("p", {}, text), knapp_)); fel.scrollIntoView({ block: "center" }); };
  async function gor(prov, b) {
    fel.replaceChildren(); f.querySelectorAll(".valfel").forEach(x => x.remove());
    // Webbläsarens egen ruta om ett missat val är liten och försvinner. Säg det tydligt i stället.
    const tomt = [...f.elements].find(x => x.willValidate && !x.checkValidity());
    if (tomt) {
      const grupp = tomt.closest("fieldset") || tomt, ruta = felruta("Du behöver välja ett av alternativen här först. Sedan kan du titta hur det blir.");
      ruta.classList.add("valfel"); grupp.prepend(ruta); grupp.scrollIntoView({ block: "center" }); tomt.focus({ preventScroll: true });
      return;
    }
    b.disabled = true; const forr = b.textContent; b.textContent = "Vänta lite …";
    try {
      const r = await skicka({ ...las(), version, prov }), leta = nyRad(las(), start);
      if (prov) {
        const pub = el("button", { type: "button", klick: () => gor(false, pub) }, publicera || "Publicera");
        titt.replaceChildren(el("h2", {}, "Så här blir det"), el("p", { className: "mitt" }, "Inget är publicerat än. Ser det bra ut?"),
          el("div", { className: "rad" }, pub, el("button", { type: "button", className: "ljus", klick: () => { titt.replaceChildren(); rad.hidden = false; const t = publicera && f.elements.text; (t || f).scrollIntoView({ block: t ? "center" : "start" }); if (t) t.focus({ preventScroll: true }); } }, "Ändra mer")),
          ram(r.url.replace(/#|$/, "?" + Date.now() + "$&"), leta, { title: "Så här blir sidan" }));
        rad.hidden = true; if (val) val.hidden = true;
        titt.scrollIntoView({ block: "start" });
      } else { senast = { url: r.url, leta }; await utkast.bort(nyckel).catch(() => { }); klart(r); }
    } catch (e) {
      if (/^Någon annan/.test(e.message)) visaFel("Någon annan har publicerat något medan du skrev. Det du skrivit är sparat. Tryck på Fortsätt och titta en gång till.", el("button", { type: "button", klick: () => { lagra(); visa(); } }, "Fortsätt"));
      else visaFel(e.message);
    }
    b.disabled = false; b.textContent = forr;
  }
  f.addEventListener("submit", e => {
    e.preventDefault();
    if (publicera && !f.elements.text.value.trim()) return visaFel("Rutan är tom. Skriv din text först.");
    if (val && val.hidden) { fel.replaceChildren(); titt.replaceChildren(); val.hidden = false; rad.hidden = true; return val.scrollIntoView({ block: "start" }); }
    gor(true, e.submitter || knapp);
  });
  return el("div", {}, f, fel, titt);
}
function klarvy(text, r, tillbaka) {
  const ruta = el("div", { className: "klart", role: "status" }, el("h1", {}, "Klart!"), el("p", {}, text));
  const angra = el("button", { className: "ljus", klick: async () => {
    angra.disabled = true;
    try { await api("angra/" + r.id, "POST"); rita(el("div", { className: "klart", role: "status" }, el("h1", {}, "Ångrat"), el("p", {}, "Sidan är som den var innan.")), el("div", { className: "rad" }, lank("← Tillbaka", tillbaka, "knapp flytt"))); }
    catch (e) { ruta.after(felruta(e.message)); }
  } }, "Ångra");
  rita(ruta, el("div", { className: "rad" }, lank("Visa sidan", "#/sidan/" + encodeURIComponent(r.url)), lank("← Tillbaka", tillbaka, "knapp flytt"), angra));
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
  utkast.jamfor();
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
    plats.dispatchEvent(new Event("nyafalt", { bubbles: true }));
    if (lista.value && !falten.querySelector("[name=slug]:checked")) lista.dispatchEvent(new Event("change"));
  }).catch(() => { }); // listan är en hjälp, svaret går att skriva utan den
  return el("div", {}, plats, falten);
}
const platsnamn = p => [p.namn, p.socken !== p.namn && p.socken, p.lan].filter(Boolean).join(", ");
// Den tecknade assistenten. Syns bara när assistenten är inkopplad.
const FIGUR = '<path d="M14 128c0-34 18-46 46-46s46 12 46 46z" fill="#fff" stroke="#1B1914" stroke-width="4"/><path d="M48 82l12 20 12-20z" fill="#26402F" stroke="#1B1914" stroke-width="3"/><path d="M60 102v26" stroke="#1B1914" stroke-width="3"/><circle cx="60" cy="48" r="32" fill="#F0CFA8" stroke="#1B1914" stroke-width="4"/><path d="M27 46C24 14 44 6 62 8c22 1 34 14 31 38-6-4-9-12-10-18-14 8-38 8-50 4-1 6-3 11-6 14z" fill="#5B3A22" stroke="#1B1914" stroke-width="3"/><g fill="#fff" stroke="#1B1914" stroke-width="3"><circle cx="47" cy="51" r="11"/><circle cx="73" cy="51" r="11"/><path d="M58 51h4"/></g><g class="blick"><circle cx="48" cy="52" r="3.5"/><circle cx="72" cy="52" r="3.5"/></g><path d="M50 69q10 7 20 0" fill="none" stroke="#1B1914" stroke-width="3" stroke-linecap="round"/><path d="M82 106h13v14H82z" fill="#E9C46A" stroke="#1B1914" stroke-width="3"/>';
// När den letar bläddrar den i en kortlåda. Rörelsen stängs av i admin.css för den som har minskade rörelser.
const LADA = '<g class="kortlada"><g fill="#FFFDF6" stroke="#1B1914" stroke-width="3">' + [16, 32, 48, 64, 80].map((x, i) => `<g class="blad" style="animation-delay:${i * .5}s"><path d="M${x} 108h24v34h-24z"/><path d="M${x + 5} 116h14M${x + 5} 123h9" stroke-width="2"/></g>`).join("") + '</g><path d="M6 126h108v36H6z" fill="#B98555" stroke="#1B1914" stroke-width="4"/><path d="M42 136h36v13H42z" fill="#F3ECDD" stroke="#1B1914" stroke-width="3"/><circle cx="60" cy="155" r="3" fill="#1B1914"/></g>';
const figur = letar => { const d = el("div", { className: "figur" + (letar ? " letar" : ""), "aria-hidden": "true" }); d.innerHTML = `<svg viewBox="0 0 120 ${letar ? 165 : 130}">${FIGUR}${letar ? LADA : ""}</svg>`; return d; };
const kortlank = (till, rubrik, under) => el("a", { href: till, className: "kort" }, el("strong", {}, rubrik), under && el("span", {}, under));

function pagaende(u) {
  let d = {}; try { d = JSON.parse(u.data); } catch { }
  const text = Object.entries(d).filter(([k, v]) => /^(text\d*|limerick|title)$/.test(k) && v).map(([, v]) => v)[0], nar = new Date(u.ms);
  return el("div", { className: "kort" }, el("strong", {}, u.rubrik || "Text"), el("span", {}, `Sparat ${nar.toLocaleDateString("sv-SE", { day: "numeric", month: "long" })} kl. ${nar.toLocaleTimeString("sv-SE", { hour: "2-digit", minute: "2-digit" })}`), text ? el("p", { className: "citat" }, kort(text, 140)) : null,
    el("div", { className: "rad" }, lank("Fortsätt", u.vag), tabort("det jag skrivit", async () => { await utkast.bort(u.nyckel); visa(); })));
}

const vyer = {
  async ""() {
    const n = info.fragor, m = info.kommentarer, s = info.statistik, k = (text, till, extra) => el("a", { href: till, className: "knapp" + (extra ? "" : " ljus") }, text, extra);
    const vantar = [n && (n === 1 ? "en ny fråga" : `${n} nya frågor`), m && (m === 1 ? "en kommentar" : `${m} kommentarer`)].filter(Boolean).join(" och ");
    rita(el("div", { className: "statistik" },
        el("p", {}, s.sidor ? ["Senaste 7 dagarna: ", el("b", {}, s.besok.toLocaleString("sv-SE")), " besök, ", el("b", {}, s.sidor.toLocaleString("sv-SE")), s.sidor === 1 ? " läst sida. " : " lästa sidor. "] : "Här ser du hur mycket sidan läses, så snart någon har varit inne. ", el("b", {}, s.svar), " av 10 frågor besvarade den här månaden."),
        s.mest && el("p", {}, "Det du skrev om ", el("b", {}, s.mest.namn), ` har lästs ${ganger(s.mest.antal)} den här veckan.`)),
      el("div", { className: "halsning" }, info.assistent && figur(), el("div", {}, el("h1", {}, `Hej ${info.vem}! Vad vill du göra i dag?`), el("p", {}, vantar ? `Du har fått ${vantar}.` : "Det finns inga nya frågor just nu."))),
      info.kopiafel && el("div", { className: "fel" }, el("p", {}, info.kopiafel + " Titta under Skötsel, Säkerhetskopia.")),
      info.utkast.length ? [el("h2", {}, "Pågående arbete"), ...info.utkast.map(pagaende)] : null,
      el("div", { className: "stora" },
        k("Gå till inkorgen", "#/fragor", n + m ? el("b", { "aria-label": n + m + " nya" }, n + m) : null),
        k("Forska och skriv om ett ortnamn", "#/ortnamn/ny"), k("Skriv en limerick", "#/lista/limerickar/ny"), k("Skriv en fundra", "#/lista/fundror/ny"), k("Lägg till ett mini-faktum", "#/lista/minifakta/ny"),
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
    const till = decodeURIComponent(url).replace(/^\/*/, "/");
    rita(ram(till, till === senast.url ? senast.leta : "", { title: "Sidan som besökarna ser den", style: "height:80vh" }));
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
    if (id) return enFraga(d.fragor.find(x => x.id == id));
    const rubrik = x => el("strong", {}, x.namn + (x.plats ? ", " + x.plats : "")), fran = x => el("span", {}, `${x.fran || "Någon"}, ${datum(x.nar)}`);
    const status = (x, s) => async e => { e.target.disabled = true; try { await api(`fragor/${x.id}/status`, "POST", { status: s }); visa(); } catch (f) { e.target.after(felruta(f.message)); } };
    const oppen = x => { // Nils ser direkt om han redan har förklarat namnet
      const f = x.typ === "fraga" && x.finns[0];
      return el("div", { className: "kort" }, rubrik(x), fran(x), x.mer ? el("p", { className: "citat" }, "”" + kort(x.mer, 400) + "”") : null,
        f && el("p", { className: "redan" }, `Du har redan förklarat ${f.namn}${f.ar ? " (" + f.ar + ")" : ""}. `, el("a", { href: "#/sidan/" + encodeURIComponent(`/ortnamn/${f.slug}/`) }, "Läs det")),
        el("div", { className: "rad" }, f && skickaLanken(x, f), lank(f ? "Skriv ett svar till" : x.typ === "kommentar" ? "Läs och svara" : "Svara", "#/fragor/" + x.id, "knapp" + (f ? " ljus" : "")), el("button", { className: "ljus", klick: status(x, "undanlagd") }, "Lägg åt sidan")));
    };
    const klar = x => el("a", { href: "#/fragor/" + x.id, className: "kort" }, rubrik(x), fran(x));
    const grupp = (titel, villkor, kort_) => { const r = d.fragor.filter(villkor); return r.length ? [el("h2", {}, `${titel} (${r.length})`), ...topp15(r.map(kort_))] : []; };
    const nya = [...grupp("Nya frågor", x => x.status === "ny" && x.typ === "fraga", oppen), ...grupp("Kommentarer att granska", x => x.status === "ny" && x.typ === "kommentar", oppen)];
    rita(el("h1", {}, "Din inkorg"), nya.length ? nya : el("p", { className: "mitt" }, "Det finns inga nya frågor just nu."), grupp("Lagda åt sidan", x => x.status === "undanlagd", klar), grupp("Besvarade", x => x.status === "besvarad", klar));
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
    rita(el("h1", {}, "Ortnamn"), el("div", { className: "rad" }, lank("Forska och skriv om ett ortnamn", "#/ortnamn/ny")), el("label", { htmlFor: "sok" }, `Ändra ett av de ${d.namn.length} som finns`), sok, el("p"), ut);
  },

  skriv: (namn, plats) => skrivsida(null, { namn: decodeURIComponent(namn || ""), plats_id: decodeURIComponent(plats || "") }),

  async texter() {
    rita(el("h1", {}, "Andra texter"), el("div", { className: "stora" }, Object.entries(info.texter).map(([k, t]) => lank(t, "#/text/" + k, "knapp ljus")), lank("Utvalt på startsidan", "#/utvalt", "knapp ljus")));
  },

  async lista(sort, i) {
    const s = SORT[sort], d = await api("lista/" + sort), till = "#/lista/" + sort, hel = i;
    const delar = sort === "minifakta" ? [falt("title", "Rubrik"), falt("cat", "Ämne", "avgör vilken bild som visas", "select"), falt("text", "Text", "", "textarea", { rows: s.rader })] : [falt("text", "Text", sort === "limerickar" ? "en rad för varje versrad, numret kommer av sig självt" : "numret kommer av sig självt", "textarea", { rows: s.rader })];
    if (sort === "minifakta") delar[1][1].append(...info.kategorier.map(k => el("option", { value: k }, AMNEN[k] || k)));
    if (i === "ny") return rita(el("h1", {}, s.ny), redigerare({ nyckel: sort + ":ny", rubrik: s.ny, delar, version: d.version, skicka: x => api("lista/" + sort, "POST", x), klart: r => klarvy("Nu syns texten på sidan.", r, till) }));
    if (i !== undefined) {
      // Märket kommer från texten. Numren flyttas när någon lägger till eller tar bort, och då skulle utkastet hamna på fel text.
      if (i[0] === "~") i = d.poster.findIndex(p => marke(p) === hel);
      const p = d.poster[+i], kvar = utkast.las(sort + ":" + hel);
      if (!p && kvar) { const v = JSON.parse(kvar.data); return rita(el("h1", {}, kvar.rubrik), el("p", {}, "Texten på sidan har ändrats eller tagits bort sedan du började. Det du skrev finns kvar här, så att du kan kopiera det."), el("textarea", { rows: 10, readOnly: true, "aria-label": "Det du skrev", value: [v.title, v.text].filter(Boolean).join("\n\n") }), el("div", { className: "rad" }, tabort("det jag skrivit", async () => { await utkast.bort(kvar.nyckel); location.hash = till; }))); }
      if (!p) throw new Error("Texten finns inte längre.");
      const m = marke(p);
      return rita(el("h1", {}, p.title || `${s.en[0].toUpperCase() + s.en.slice(1)} ${p.nr}`), redigerare({
        nyckel: `${sort}:${m}`, gammal: `${sort}:${i}:${d.version}`, vag: `${till}/${m}`, rubrik: `${s.en[0].toUpperCase() + s.en.slice(1)}: ${p.title || p.nr}`, delar, varden: p, version: d.version, skicka: x => api(`lista/${sort}/${i}`, "PUT", x), klart: r => klarvy("Ändringen syns nu på sidan.", r, till),
        bort: tabort(s.en === "mini-faktum" ? "mini-faktumet" : s.en === "fundra" ? "fundran" : "limericken", async () => { const r = await api(`lista/${sort}/${i}`, "DELETE", { version: d.version }); if (utkast.las(`${sort}:${m}`)) await utkast.bort(`${sort}:${m}`).catch(() => { }); klarvy("Texten är borttagen.", r, till); })
      }));
    }
    rita(el("h1", {}, s.alla), el("div", { className: "rad" }, lank(s.ny, till + "/ny")), el("p", {}, "Tryck på en text för att ändra den."),
      // senaste först: nya limerickar och mini-fakta läggs sist på sidan, nya fundror först
      topp15((r => sort === "fundror" ? r : r.reverse())(d.poster.map((p, n) => el("a", { href: `${till}/${marke(p)}`, className: "kort" }, el("strong", {}, p.title || p.nr), kort(p.text, 170))))));
  },

  async text(k) {
    const d = await api("text/" + k);
    rita(el("h1", {}, info.texter[k]), redigerare({ nyckel: "text:" + k, gammal: `text:${k}:${d.version}`, rubrik: info.texter[k], delar: [falt("text", "Hela texten", "tom rad ger nytt stycke", "textarea", { rows: 22 })], varden: d, version: d.version, skicka: x => api("text/" + k, "PUT", x), klart: r => klarvy("Ändringen syns nu på sidan.", r, "#/texter") }));
  },

  async utvalt() {
    const d = await api("utvalt");
    rita(el("h1", {}, "Utvalt på startsidan"), redigerare({ nyckel: "utvalt", gammal: "utvalt:" + d.version, rubrik: "Utvalt på startsidan", delar: [falt("limerick", "Limerick", "", "textarea", { rows: 6 }), falt("fundra", "Fundra", "", "textarea", { rows: 4 }), falt("hjarnretare", "Hjärnretare", "", "textarea", { rows: 3 })], varden: d, version: d.version, skicka: x => api("utvalt", "PUT", x), klart: r => klarvy("Startsidan är ändrad.", r, "#/texter") }));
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
    const b = el("button", { klick: async () => { b.disabled = true; try { const r = await api("assistent", "POST", { text: ruta.value, samtal: nytt ? null : +id }); minne.bort(nyckel); if (nytt) location.hash = "#/assistent/" + r.samtal; else visa(); } catch (e) { fel.replaceChildren(felruta(e.message)); b.disabled = false; } } }, "Skicka till Assistenten");
    const vantan = pagar && arbetar(+id, () => visa()), visaSvar = x => [el("div", { className: "du" }, x.fraga), x.status === "pågår" ? vantan : svaret(x)];
    const tidigare = [...alla.values()].reverse().filter(s => s[0].samtal !== +id);
    rita(!pagar && figur(), el("h1", {}, "Din forskningsassistent"), el("p", { className: "mitt" }, "Här frågar du Assistenten fritt. Inget publiceras och inget skickas till någon annan. Assistenten kan ha fel, så kontrollera källorna."), nu.map(visaSvar).flat(),
      !pagar && [el("label", { htmlFor: "f-as" }, nytt ? "Vad vill du veta?" : "Skriv till Assistenten"), ruta, el("div", { className: "rad" }, b, !nytt && lank("Fråga om något annat", "#/assistent", "knapp ljus"))].filter(Boolean), fel,
      nytt && tidigare.length ? [el("h2", {}, "Tidigare samtal"), ...topp15(tidigare.map(s => kortlank("#/assistent/" + s[0].samtal, kort(s[0].fraga, 90), datum(s[0].nar))))] : null);
    if (pagar) vantan.scrollIntoView({ block: "center" });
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

const EXTRAFALT = () => el("details", { className: "under" }, el("summary", {}, "Ortnamnet, platsen, äldre skrivningar och källor"),
  falt("namn", "Ortnamnet", "så som det ska stå på sidan", "input", { maxLength: 60 }), falt("plats", "Var ligger platsen?", "till exempel Skåne", "input", { maxLength: 120 }),
  falt("former", "Äldre skrivningar", "en per rad, till exempel Kyflinge 1300", "textarea", { rows: 4 }), falt("kallor", "Källor", "en per rad", "textarea", { rows: 3 }));
const adress = s => encodeURIComponent(s).replace(/[!'()*]/g, c => "%" + c.charCodeAt(0).toString(16));

function enFraga(x) {
  if (!x) throw new Error("Frågan finns inte längre.");
  const oppen = x.status === "ny" || utkast.las("fraga:" + x.id);
  if (x.status !== "besvarad" && oppen) return skrivsida(x, { fraga: x.id });
  const huvud = [el("h1", {}, (x.typ === "kommentar" ? "Kommentar om " : "") + x.namn), el("div", { className: "fraga" }, el("p", {}, el("strong", {}, x.fran || "Någon"), ` skrev den ${datum(x.nar)}:`), el("p", {}, x.mer || `Vad betyder ${x.namn}?`), x.plats && el("p", {}, "Plats: " + x.plats), x.epost && el("p", { className: "dov" }, "E-post: " + x.epost))];
  if (x.status === "besvarad") return rita(huvud, el("div", { className: "rad" }, lank("Visa svaret", "#/sidan/" + encodeURIComponent(`/ortnamn/${x.slug}/`)), lank("Ändra svaret", "#/ortnamn/" + x.slug, "knapp ljus")));
  rita(huvud, el("div", { className: "rad" }, el("button", { klick: async e => { e.target.disabled = true; try { await api(`fragor/${x.id}/status`, "POST", { status: "ny" }); visa(); } catch (f) { vy.append(felruta(f.message)); e.target.disabled = false; } } }, "Ta fram igen")));
}

// På eget initiativ: ett ortnamn och en knapp, sedan samma sida som när Nils svarar.
function nyttOrtnamn() {
  let forr = {}; try { forr = JSON.parse(utkast.las("ortnamn:ny").data); } catch { } // påbörjat på den gamla sidan
  const f = el("form", { autocomplete: "off" }, falt("ort", "Vilket ortnamn vill du skriva om?", "", "input", { maxLength: 60, value: forr.namn || "" }), el("div", { className: "rad" }, el("button", { type: "submit" }, "Forska och skriv")));
  f.addEventListener("submit", e => { e.preventDefault(); const n = f.elements.ort.value.trim(); if (n) location.hash = "#/skriv/" + adress(n); else { f.querySelector(".fel")?.remove(); f.append(felruta("Skriv ett ortnamn först.")); f.elements.ort.focus(); } });
  rita(el("h1", {}, "Skriv om ett ortnamn"), utkast.las("ortnamn:ny") && el("p", { className: "redan" }, "Det du har börjat skriva följer med till nästa sida."), f);
  f.elements.ort.focus();
}

// Finns namnet på flera platser väljer Nils vilken det gäller, innan assistenten börjar.
function valjPlats(u, topp, valt) {
  const namn = p => el("button", { type: "button", className: "kort", klick: e => { ut.querySelectorAll("button").forEach(b => b.disabled = true); valt(p.id); } }, el("strong", {}, platsnamn(p)), el("span", {}, p.typ));
  const ut = el("div"), sok = el("input", { id: "f-vp", type: "search", placeholder: "Skriv socken eller län" });
  const lista = () => { const q = sok.value.trim().toLowerCase(); ut.replaceChildren(...topp15(u.platser.filter(p => platsnamn(p).toLowerCase().includes(q)).map(namn))); };
  sok.addEventListener("input", lista); lista();
  rita(topp, el("h2", {}, `Vilken plats med namnet ${u.namn} gäller det?`), el("p", { className: "mitt" }, "Välj plats, så börjar assistenten ta fram underlaget."),
    el("div", { className: "rad" }, el("button", { type: "button", className: "ljus", klick: e => { e.target.disabled = true; valt("-"); } }, "Jag vet inte")),
    u.platser.length > 15 && [el("label", { htmlFor: "f-vp" }, `Sök bland ${u.platser.length} platser`), sok, el("p")], ut, el("p", { className: "mitt dov" }, "Platser: © Lantmäteriet"));
  window.scrollTo(0, 0);
}

// Sidan där Nils svarar på en fråga (x) eller skriver om ett ortnamn på eget initiativ (x är null).
// Överst frågan, sedan assistentens underlag, sedan rutan som bara är för Nils egen text.
async function skrivsida(x, begaran) {
  const har = location.hash, u = await api("underlag", "POST", begaran);
  if (location.hash !== har) return; // Nils hann gå vidare
  const kom = x && x.typ === "kommentar", vem = x && (x.fran || "den som frågade");
  const mer = x && el("p", { className: "kapad" }, `${x.fran || "Någon"}: ”${x.mer || `Vad betyder ${x.namn}?`}”`);
  const topp = el("div", { className: "topp" }, el("h1", {}, (kom ? "Kommentar om " : "") + u.namn + (u.plats ? ", " + u.plats : "")), mer);
  const helFraga = () => { if (mer && mer.scrollHeight > mer.clientHeight + 2) { const b = el("button", { type: "button", className: "ljus liten", klick: () => { const hel = topp.classList.toggle("hel"); mer.classList.toggle("kapad", !hel); b.textContent = hel ? "Visa mindre" : "Visa hela frågan"; pilar(); } }, "Visa hela frågan"); topp.append(b); } };
  // Det Nils har hunnit skriva sparas och hämtas igen, så att det finns kvar när sidan ritas om.
  const byt = id => x ? utkast.spola().catch(() => { }).then(hamtaInfo).then(() => skrivsida(x, { ...begaran, starta: true, plats_id: id, igen: true })).catch(e => vy.append(felruta(e.message))) : (location.hash = `#/skriv/${adress(u.namn)}/${adress(id)}`);
  if (u.valj) { valjPlats(u, topp, byt); return helFraga(); }

  const din = x ? "svar" : "text", nyckel = u.nyckel, vag = x ? "#/fragor/" + x.id : har;
  const gammalt = !x && utkast.las("ortnamn:ny"); // det som påbörjades på den gamla sidan flyttas hit
  if (gammalt && !utkast.las(nyckel)) {
    const d = JSON.parse(gammalt.data);
    if (!d.namn || d.namn.trim().toLowerCase() === u.namn.toLowerCase()) {
      const { slug, plats_id, finns, ...kvar } = d, ny = { nyckel, vag, rubrik: "Text om " + u.namn, data: JSON.stringify({ ...kvar, namn: d.namn || u.namn }), start: "" };
      utkast.spara(ny, () => { }); info.utkast.push(ny); utkast.bort("ortnamn:ny").catch(() => { });
    }
  }

  // Samtalet: de fyra stegen först, sedan det de har diskuterat. Ritas om för sig, så att rutan aldrig töms.
  const yta = el("div", { tabIndex: -1, className: "samtal" }), nytt = el("div", { role: "status" });
  const underlag = r => /^(fraga|skriv):/.test(r.nyckel || ""); // de fyra stegen, till skillnad från Nils egna frågor
  const utan = "Du kan skriva och publicera ändå.";
  let samtal = u.samtal;
  const forsok = () => el("button", { type: "button", className: "ljus", klick: async e => {
    e.target.disabled = true;
    try { const r = await api("underlag", "POST", { ...begaran, starta: true, igen: true }); samtal = r.samtal; if (r.fel) throw new Error(r.fel); await hamta(); }
    catch (f) { yta.append(felruta(f.message)); e.target.disabled = false; }
  } }, "Låt assistenten försöka igen");
  // Vid en kommentar börjar assistenten först när Nils trycker på knappen.
  const bestall = u.vantar && el("div", { className: "rad" }, el("button", { type: "button", className: "ljus", klick: async e => {
    const b = e.target; b.disabled = true; bestall.querySelector(".fel")?.remove();
    try {
      const r = await api("underlag", "POST", { ...begaran, starta: true });
      if (r.valj) return valjPlats(r, topp, byt);
      if (r.fel) throw new Error(r.fel);
      samtal = r.samtal; await hamta();
    } catch (f) { bestall.append(felruta(`${f.message} ${utan}`)); }
    b.disabled = false;
  } }, "Be Assistenten ta fram underlag"));
  const ritaSamtal = rader => {
    // Texten Nils håller på med ska stå stilla på skärmen när något kommer in ovanför den.
    const ruta = form.isConnected && form.querySelector("#f-text"), y = ruta && ruta.getBoundingClientRect().top, still = ruta && (form.contains(document.activeElement) || y < innerHeight * .3);
    const vantan = rader.some(r => r.status === "pågår") && arbetar(samtal, nya => { ritaSamtal(nya); if (form.contains(document.activeElement)) saga(); });
    yta.replaceChildren(...[!rader.some(underlag) && bestall, ...rader.map(r => [underlag(r) ? null : el("div", { className: "du" }, r.fraga),
      r.status === "pågår" ? vantan : r.status === "fel" ? el("div", { className: "fel" }, el("p", {}, `${r.svar} ${utan}`), underlag(r) ? forsok() : null) : svaret(r)])].flat().filter(Boolean));
    if (still) window.scrollBy({ top: ruta.getBoundingClientRect().top - y, behavior: "instant" });
    pilar();
  };
  const saga = () => {
    const ruta = form.querySelector("#f-text"), y = ruta.getBoundingClientRect().top;
    nytt.replaceChildren(el("p", { className: "redan" }, "Assistenten har svarat. Svaret står ovanför din ruta. ", el("button", { type: "button", className: "ljus liten", klick: () => { nytt.replaceChildren(); (yta.lastElementChild || yta).scrollIntoView({ block: "start" }); } }, "Visa svaret")));
    window.scrollBy({ top: ruta.getBoundingClientRect().top - y, behavior: "instant" });
  };
  const hamta = async () => ritaSamtal((await api("assistent?samtal=" + samtal)).samtal);

  // "Ställ en fråga till Assistenten": en egen liten ruta, så att det aldrig blandas ihop med Nils text.
  const fk = "diskutera:" + nyckel, undran = el("textarea", { id: "f-fr", rows: 4, value: minne.las(fk) || "" }), ffel = el("div");
  const skickaFraga = el("button", { type: "button", klick: async () => {
    ffel.replaceChildren(); skickaFraga.disabled = true;
    try {
      if (!samtal && !u.vantar) throw new Error("Assistenten går inte att nå just nu. " + utan);
      samtal = (await api("assistent", "POST", { text: undran.value, samtal, fraga: x && x.id, nilstext: form.querySelector("#f-text").value })).samtal;
      undran.value = ""; minne.bort(fk); diskutera.hidden = true; nytt.replaceChildren(); yta.focus({ preventScroll: true });
      await hamta(); const du = yta.querySelectorAll(".du"); if (du.length) du[du.length - 1].scrollIntoView({ block: "start" });
    } catch (e) { ffel.replaceChildren(felruta(e.message)); }
    skickaFraga.disabled = false;
  } }, "Skicka till Assistenten");
  const diskutera = el("div", { className: "diskutera", hidden: true }, el("h2", {}, `Diskutera ${x ? "ditt svar" : "din text"} med Assistenten`), el("label", { htmlFor: "f-fr" }, "Vad vill du fråga?", el("small", {}, "Assistenten får också läsa det du har skrivit hittills.")), undran,
    el("div", { className: "rad" }, skickaFraga, el("button", { type: "button", className: "ljus", klick: () => { diskutera.hidden = true; form.querySelector("#f-text").focus(); } }, "Stäng")), ffel);
  diskutera.addEventListener("input", e => { e.stopPropagation(); minne.spara(fk, undran.value); });

  const form = redigerare({
    nyckel, vag, rubrik: `${kom ? "Svar på kommentar om" : x ? "Svar om" : "Text om"} ${u.namn}`, version: u.version, tomt: true,
    delar: [nytt, falt("text", x ? `Ditt svar till ${vem}` : `Din text om ${u.namn}`, "", "textarea", { rows: 10, "data-mal": x ? "ditt svar" : "din text" })],
    varden: { namn: u.namn, plats: u.plats, plats_id: u.plats_id }, fragor: u.finns.length ? ursprung(u.finns, x ? x.plats : "") : null,
    publicera: x ? (x.epost ? `Publicera och skicka svaret till ${vem}` : "Publicera svaret på sidan") : "Publicera på sidan",
    knappar: info.assistent && el("button", { type: "button", className: "ljus", klick: () => { diskutera.hidden = false; undran.focus({ preventScroll: true }); diskutera.scrollIntoView({ block: "center" }); } }, "Ställ en fråga till Assistenten"),
    under: [EXTRAFALT()],
    skicka: d => x ? api(`fragor/${x.id}/svar`, "POST", d) : api("ortnamn", "POST", d),
    klart: r => { minne.bort(fk); klarvy(x && x.epost ? `Svaret syns nu på sidan, och ${vem} ${info.test ? "skulle ha fått ett mejl. I testversionen skickas inget" : "får ett mejl"}.` : `${x ? "Svaret" : "Texten"} syns nu på sidan.`, r, x ? "#/fragor" : "#/ortnamn"); }
  });
  form.querySelector(".under").before(diskutera);
  const bytPlats = info.assistent && !u.vantar && u.platser.length ? el("div", { className: "rad" }, el("button", { type: "button", className: "ljus liten", klick: () => { valjPlats(u, topp, byt); } }, "Fel plats? Välj en annan")) : null;
  rita(topp, bytPlats, u.finns.map(n => el("details", { open: true, className: "forut" }, el("summary", {}, `Det här har du redan skrivit om ${n.namn}${n.plats ? " (" + n.plats + ")" : ""}`), n.texter.map(t => el("p", { className: "svar" }, t)))), yta, form);
  helFraga();
  if (bestall) yta.append(bestall);
  if (samtal) await hamta().catch(e => yta.replaceChildren(felruta(`${e.message} ${utan}`)));
  if (u.fel) yta.append(info.assistent ? el("div", { className: "fel" }, el("p", {}, `${u.fel} ${utan}`), forsok()) : el("p", { className: "mitt dov" }, `${u.fel} ${utan}`));
  pilar();
}

async function ettOrtnamn(slug) {
  const d = await api("ortnamn/" + slug), n = d.texter.length;
  rita(el("h1", {}, d.namn), info.platser && el("div", { className: "rad" }, lank("Alla platser som heter " + d.namn, `#/ortnamn/${slug}/platser`, "knapp ljus")), redigerare({
    nyckel: "ortnamn:" + slug, gammal: `ortnamn:${slug}:${d.version}`, rubrik: "Ändra " + d.namn, version: d.version,
    delar: [...d.texter.map((t, i) => falt("text" + i, n > 1 ? `Text ${i + 1}` : "Text", "", "textarea", { rows: Math.min(16, 4 + Math.ceil(t.length / 60)) })), falt("plats", "Var ligger platsen?", "", "input", { maxLength: 120 }), falt("former", "Äldre skrivningar", "en per rad, till exempel Kyflinge 1300", "textarea", { rows: 4 })],
    varden: { ...Object.fromEntries(d.texter.map((t, i) => ["text" + i, t])), plats: d.plats, former: d.former },
    skicka: x => api("ortnamn/" + slug, "PUT", { ...x, texter: d.texter.map((_, i) => x["text" + i]) }), klart: r => klarvy("Ändringen syns nu på sidan.", r, "#/ortnamn")
  }));
}

function skickaLanken(x, f) {
  return tabort("", async () => { await api(`fragor/${x.id}/lank`, "POST", { slug: f.slug }); rita(el("div", { className: "klart", role: "status" }, el("h1", {}, "Klart!"), el("p", {}, !x.epost ? "Frågan är markerad som besvarad." : info.test ? `${x.fran || "Den som frågade"} skulle ha fått ett mejl med länken. I testversionen skickas inget.` : `${x.fran || "Den som frågade"} får ett mejl med länken.`)), el("div", { className: "rad" }, lank("← Till inkorgen", "#/fragor", "knapp flytt"))); window.scrollTo(0, 0); },
    x.epost ? "Skicka länken" : "Redan besvarad", x.epost ? `Ja, skicka länken till ${x.fran || "den som frågade"}` : "Ja, markera som besvarad", "Nej", "");
}

// Alla platser med samma namn: Nils markerar var hans förklaring gäller.
let karta = null;
async function platserna(slug) {
  const d = await api(`ortnamn/${slug}/platser`), sida = "#/ortnamn/" + slug;
  karta = karta || await (await fetch("/admin/filer/sverige.json")).json();
  if (!d.rader.length) return rita(el("h1", {}, "Platser som heter " + d.namn), el("p", { className: "mitt" }, `Lantmäteriets register har ingen plats som heter ${d.namn}.`), el("div", { className: "rad" }, lank("← Tillbaka", sida, "knapp flytt")));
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
    const ruta = el("div", { className: "kort plats", hidden: i >= 15 }, el("strong", {}, p.namn), el("span", {}, [p.typ, p.socken !== p.namn && p.socken, p.lan].filter(Boolean).join(", ")), p.namns && el("span", {}, `. ${p.namns} nämns i din text.`),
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
      nyckel: "platser:" + slug, gammal: `platser:${slug}:${d.version}`, rubrik: "Platser som heter " + d.namn, version: d.version, vidAndring: farga,
      delar: [huvud, svg, el("p", { className: "tecken" }, [["huvud", "Den du förklarar"], ["samma", "Samma ursprung"], ["annat", "Annat"], ["vetej", "Vet ej"]].map(([v, x]) => el("span", {}, el("i", { "data-val": v }), x))), el("p", { className: "mitt dov" }, "Platser: © Lantmäteriet"), gissat, ovrigaRad, el("div", { className: "platser" }, rader.map(r => r.ruta)), el("div", { className: "rad" }, fler)],
      skicka: x => api(`ortnamn/${slug}/platser`, "PUT", x), klart: r => klarvy("Dina val är sparade.", r, sida)
    }));
}

// ---------- uppåt och ner ----------
// Knapparna visar att sidan fortsätter. De står i högra marginalen, eller i en rad längst ner när marginalen är för smal. Ett tryck flyttar knappt en skärm, eller till nästa steg om det ligger närmare.
const pil = Object.fromEntries(["pilar", "upp", "ner"].map(i => [i, document.getElementById(i)]));
const imarginal = matchMedia("(min-width:1260px)"); // samma gräns som i admin.css
const pilmatt = () => { const t = vy.querySelector(".topp"), topp = t && getComputedStyle(t).position === "sticky" ? t.offsetHeight : 0, rad = imarginal.matches ? 0 : pil.pilar.offsetHeight || 104; return { topp, rad, yta: innerHeight - topp - rad }; };
function nastaMal(m) {
  const e = [...vy.querySelectorAll("[data-mal]")].find(x => x.offsetParent && x.getBoundingClientRect().top > m.topp + 90);
  return e && e.getBoundingClientRect().top - m.topp < m.yta * .95 ? e : null;
}
function pilar() {
  const rot = document.documentElement, m = pilmatt(), overst = scrollY < 8, nederst = scrollY + innerHeight >= rot.scrollHeight - 8;
  // Den som inte behövs göms men behåller sin plats, så att den andra står stilla.
  pil.upp.classList.toggle("borta", overst);
  pil.ner.classList.toggle("borta", nederst);
  pil.pilar.hidden = overst && nederst;
  rot.style.scrollPadding = `${m.topp + 20}px 0 ${m.rad + 20}px`;
}
const rulla = top => window.scrollBy({ top, behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "instant" : "smooth" });
pil.upp.addEventListener("click", () => rulla(-pilmatt().yta * .85));
pil.ner.addEventListener("click", () => {
  const m = pilmatt(), mal = nastaMal(m);
  // rubriken ovanför rutan ska synas, inte bara rutan
  rulla(mal ? ((mal.id && vy.querySelector(`label[for="${mal.id}"]`)) || mal).getBoundingClientRect().top - m.topp - 20 : m.yta * .85);
});
window.addEventListener("scroll", pilar, { passive: true });
window.addEventListener("resize", pilar);
new ResizeObserver(pilar).observe(document.body);

let tur = 0;
async function visa() {
  const jag = ++tur, [namn, ...arg] = location.hash.replace(/^#\/?/, "").split("/");
  try { if (info) await utkast.spola().catch(() => { }); await hamtaInfo(); if (jag === tur) await (vyer[namn] || vyer[""])(...arg.filter(Boolean)); }
  catch (e) { rita(el("h1", {}, "Det gick inte"), felruta(e.message), lank("← Till start", "#/", "knapp flytt")); }
}
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); visa().then(() => vy.focus({ preventScroll: true })); });
// En knapp till sidan man redan är på ger ingen "hashchange", så den ritas om här.
document.addEventListener("click", e => { const a = e.target.closest("a"); if (a && a.hash && a.hash === location.hash && a.pathname === location.pathname) { e.preventDefault(); window.scrollTo(0, 0); visa(); } });
visa();
