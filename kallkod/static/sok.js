// Qvistig – instant search over place names (works without JS too: form falls back to A–Ö)
(function () {
  var forms = document.querySelectorAll("[data-search]");
  if (!forms.length) return;
  var root = (document.querySelector('link[rel="stylesheet"][href*="static/site.css"]') || {}).getAttribute
    ? document.querySelector('link[rel="stylesheet"][href*="static/site.css"]').getAttribute("href").replace("static/site.css", "")
    : "/";
  var data = null;
  function fold(s) {
    return s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ø/g, "o").replace(/æ/g, "a");
  }
  function load(cb) {
    if (data) return cb();
    fetch(root + "sok.json").then(function (r) { return r.json(); }).then(function (j) {
      data = j.map(function (e) { e.k = [e.n].concat(e.a || []).map(fold); return e; });
      cb();
    }).catch(function () {});
  }
  function find(q) {
    q = fold(q.trim());
    if (!q) return [];
    var starts = [], contains = [];
    data.forEach(function (e) {
      if (e.k.some(function (k) { return k.indexOf(q) === 0; })) starts.push(e);
      else if (e.k.some(function (k) { return k.indexOf(q) > 0; })) contains.push(e);
    });
    return starts.concat(contains).slice(0, 8);
  }
  forms.forEach(function (form) {
    var input = form.querySelector("[data-search-input]");
    var list = form.querySelector("[data-search-hits]");
    function show() {
      load(function () {
        var hits = find(input.value);
        list.innerHTML = "";
        if (!input.value.trim()) { list.hidden = true; return; }
        if (!hits.length) {
          var li = document.createElement("li");
          var a = document.createElement("a");
          a.href = root + "fraga/?namn=" + encodeURIComponent(input.value.trim());
          a.textContent = "Inget svar än – fråga Nils om " + input.value.trim();
          li.appendChild(a); list.appendChild(li);
        }
        hits.forEach(function (e) {
          var li = document.createElement("li");
          var a = document.createElement("a");
          a.href = root + "ortnamn/" + e.s + "/";
          a.textContent = e.n;
          if (e.r) { var s = document.createElement("span"); s.textContent = e.r; a.appendChild(s); }
          li.appendChild(a); list.appendChild(li);
        });
        list.hidden = false;
      });
    }
    input.addEventListener("input", show);
    input.addEventListener("focus", function () { load(function () {}); });
    form.addEventListener("submit", function (ev) {
      if (!data) return;
      var hits = find(input.value);
      if (hits.length) { ev.preventDefault(); location.href = root + "ortnamn/" + hits[0].s + "/"; }
    });
    var p = new URLSearchParams(location.search).get("q");
    if (p && form.closest("main")) { input.value = p; show(); }
  });
})();
