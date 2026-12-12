/* Quran-analyse — the little the pages do in the browser: keep the reader's
   theme and Arabic typeface, filter a table, remember the word-for-word
   switch, follow the reader in a long document, and search. Every page works without it. */
(function () {
  "use strict";
  var ROOT = document.body.getAttribute("data-root") || "";

  /* The normalization of resolve_citations.normalize(), which made
     verses.text_normalized; checked against that column for all 6,236 verses. */
  var DIAC = /[\u{064B}-\u{0670}\u{065F}\u{06D6}-\u{06ED}\u{0640}\u{06DF}]/gu;
  function arNorm(s) {
    s = s.replace(/\u{0648}\u{0670}/gu, "\u{0627}").replace(/\u{0670}/gu, "");
    s = s.replace(DIAC, "");
    s = s.replace(/[\u{0622}\u{0623}\u{0625}\u{0671}\u{0627}]/gu, "\u{0627}");
    s = s.replace(/\u{0649}/gu, "\u{064A}").replace(/\u{0626}/gu, "\u{064A}")
         .replace(/\u{0624}/gu, "\u{0648}").replace(/\u{0621}/gu, "");
    s = s.replace(/\u{0629}/gu, "\u{0647}");
    s = s.replace(/[^\u{0621}-\u{064A} ]/gu, " ");
    s = s.replace(/\u{0627}+/gu, "\u{0627}");
    return s.replace(/\s+/g, " ").trim();
  }
  /* Latin without its diacritics: Naḥw finds nahw, ʿayn finds ayn. */
  function fold(s) {
    return s.normalize("NFD").replace(/[\u{0300}-\u{036F}\u{02BE}\u{02BF}\u{2018}\u{2019}']/gu, "").toLowerCase();
  }
  function hasAr(s) { return /[\u{0600}-\u{06FF}]/u.test(s); }
  /* A root as the database spells it. The corpus writes the hamza of a root
     as alif (امن), the pages write it as ء (ء م ن), and a reader may type it
     on a seat (أمن، سئم، لؤلؤ): every hamza becomes an alif here, so all of them
     find the same root. arNorm alone would drop ء and keep the seats as
     و and ي, which is right for a word and wrong for a root. */
  var HAMZA = /[\u{0621}\u{0624}\u{0626}]/gu;
  function rootKey(s) { return arNorm(s.replace(HAMZA, "\u{0627}")).replace(/ /g, ""); }
  function hasHamza(s) { return s.search(HAMZA) >= 0; }   /* search() ignores lastIndex */
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }

  /* The theme: light, dark, or whatever the system asks for. The head of the
     page already put a stored choice on <html> before the first paint; this
     draws the switch in the header, keeps the choice, and lets the other open
     tabs of the site follow it. */
  var themes = document.getElementById("theme-switch");
  if (themes) {
    var THEMES = [
      ["light", "Licht thema", '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'],
      ["dark", "Donker thema", '<path d="M20.5 14.1A8.5 8.5 0 1 1 9.9 3.5a6.8 6.8 0 0 0 10.6 10.6z"/>'],
      ["auto", "Volg het systeem", '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/>']
    ];
    var applyTheme = function (t) {
      if (t !== "light" && t !== "dark") t = "auto";
      if (t === "auto") document.documentElement.removeAttribute("data-theme");
      else document.documentElement.setAttribute("data-theme", t);
      Array.prototype.forEach.call(themes.children, function (b) {
        b.setAttribute("aria-pressed", b.value === t ? "true" : "false");
      });
      return t;
    };
    THEMES.forEach(function (th) {
      var b = document.createElement("button");
      b.type = "button";
      b.value = th[0];
      b.title = th[1];
      b.setAttribute("aria-label", th[1]);
      b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + th[2] + "</svg>";
      b.addEventListener("click", function () { store("qa-theme", applyTheme(th[0])); });
      themes.appendChild(b);
    });
    applyTheme(store("qa-theme"));
    themes.hidden = false;
    window.addEventListener("storage", function (e) {
      if (e.key === "qa-theme") applyTheme(e.newValue);
    });
  }

  /* The Arabic typeface. The menu in the header lists the faces the site
     offers; the head of the page already put a stored choice on <html>. The
     first option is the default and leaves the attribute off. */
  var fonts = document.getElementById("font-switch");
  if (fonts) {
    var FONT_DEFAULT = fonts.options[0].value;
    var applyFont = function (f) {
      var known = Array.prototype.some.call(fonts.options, function (o) { return o.value === f; });
      if (!known) f = FONT_DEFAULT;
      if (f === FONT_DEFAULT) document.documentElement.removeAttribute("data-arfont");
      else document.documentElement.setAttribute("data-arfont", f);
      fonts.value = f;
      return f;
    };
    fonts.addEventListener("change", function () { store("qa-arfont", applyFont(fonts.value)); });
    applyFont(store("qa-arfont"));
    fonts.parentNode.hidden = false;
    window.addEventListener("storage", function (e) {
      if (e.key === "qa-arfont") applyFont(e.newValue);
    });
  }

  /* table filters */
  document.querySelectorAll("input.filter[data-filter]").forEach(function (inp) {
    var table = document.querySelector(inp.getAttribute("data-filter"));
    if (!table) return;
    /* Each row is read twice, as words and as roots: a query with a hamza in
       it is matched against the second reading, so that ءمن and أمن find
       the row that shows ء م ن, and امن finds it there too. */
    var rows = Array.prototype.map.call(table.tBodies[0].rows, function (tr) {
      var t = tr.textContent;
      return [tr, fold(t) + " " + arNorm(t).replace(/ /g, "") + " " + rootKey(t)];
    });
    inp.addEventListener("input", function () {
      var q = inp.value.trim();
      var needle = !hasAr(q) ? fold(q) : hasHamza(q) ? rootKey(q) : arNorm(q).replace(/ /g, "");
      rows.forEach(function (r) { r[0].hidden = !!q && r[1].indexOf(needle) < 0; });
    });
  });

  /* word for word on the sura pages */
  var tog = document.getElementById("wbw-toggle");
  if (tog) {
    var set = function (on) { document.body.classList.toggle("no-wbw", !on); tog.checked = on; };
    set(store("qa-wbw") !== "0");
    tog.addEventListener("change", function () { store("qa-wbw", tog.checked ? "1" : "0"); set(tog.checked); });
  }

  /* the table of contents of a long document */
  var toc = document.querySelector(".toc details");
  if (toc) {
    if (window.matchMedia("(max-width: 900px)").matches) toc.open = false;
    var links = Array.prototype.slice.call(document.querySelectorAll(".toc a"));
    var heads = links.map(function (a) {
      return document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)));
    });
    var current = null, ticking = false;
    var follow = function () {
      ticking = false;
      var i = -1;
      for (var k = 0; k < heads.length; k++) {
        if (heads[k] && heads[k].getBoundingClientRect().top < 110) i = k; else if (heads[k]) break;
      }
      var a = i >= 0 ? links[i] : null;
      if (a === current) return;
      if (current) current.classList.remove("on");
      if (a) {
        a.classList.add("on");
        var box = toc.parentNode;
        if (box.scrollHeight > box.clientHeight) {
          var top = a.offsetTop - box.clientHeight / 2;
          box.scrollTop = Math.max(0, top);
        }
      }
      current = a;
    };
    window.addEventListener("scroll", function () {
      if (!ticking) { ticking = true; window.requestAnimationFrame(follow); }
    }, { passive: true });
    follow();
  }

  /* Lane's entries on a root page: a link to one opens it, also when it is
     followed a second time, and a button opens or closes them all */
  function openEntry(id) {
    var el = id ? document.getElementById(id) : null;
    if (el && el.tagName === "DETAILS") el.open = true;
  }
  openEntry(decodeURIComponent(window.location.hash.slice(1)));
  window.addEventListener("hashchange", function () {
    openEntry(decodeURIComponent(window.location.hash.slice(1)));
  });
  document.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest('a[href^="#lane-"]') : null;
    if (a) openEntry(decodeURIComponent(a.hash.slice(1)));
  });
  document.querySelectorAll("button.lane-all").forEach(function (b) {
    var all = b.closest("section").querySelectorAll("details.lane-e"), open = false;
    b.hidden = false;
    b.addEventListener("click", function () {
      open = !open;
      all.forEach(function (d) { d.open = open; });
      b.textContent = open ? "Alles sluiten" : "Alles openen";
    });
  });

  /* search */
  var q = document.getElementById("q");
  var out = document.getElementById("results");
  if (!q || !out) return;
  var IDX = null, loading = null;
  function load() {
    if (!loading) {
      loading = fetch(ROOT + "zoeken/index.json").then(function (r) { return r.json(); }).then(function (d) {
        d.surahs.forEach(function (s) { s.push(fold(s[1]).replace(/[-\s]/g, "")); });
        d.verses.forEach(function (v) { v.push(v[3].toLowerCase()); });
        d.docs.forEach(function (h) { h.f = fold(h.t); });
        IDX = d;
        return d;
      });
    }
    return loading;
  }
  function section(title, items, total) {
    if (!items.length) return "";
    var more = total > items.length ? ' <span class="hit-meta">' + items.length + " van " + total + "</span>" : "";
    return "<section><h2>" + esc(title) + more + "</h2><ol>" + items.join("") + "</ol></section>";
  }
  function li(href, label, meta, cls) {
    return '<li><a class="' + (cls || "") + '" href="' + ROOT + href + '">' + label + "</a>" +
      (meta ? '<span class="hit-meta">' + meta + "</span>" : "") + "</li>";
  }
  function arSpan(s) { return '<span class="ar" lang="ar" dir="rtl">' + esc(s) + "</span>"; }
  function snippet(text, at, len) {
    var a = Math.max(0, at - 50), b = Math.min(text.length, at + len + 50);
    return (a > 0 ? "… " : "") + esc(text.slice(a, at)) + "<mark>" + esc(text.slice(at, at + len)) +
      "</mark>" + esc(text.slice(at + len, b)) + (b < text.length ? " …" : "");
  }
  function run() {
    var raw = q.value.trim();
    if (!raw) { out.innerHTML = ""; return; }
    load().then(function (d) {
      if (q.value.trim() !== raw) return;
      var html = "", m, i;
      m = raw.match(/^(\d{1,3})\s*[:.\s]\s*(\d{1,3})$/);
      if (m) {
        var su = d.surahs[+m[1] - 1];
        if (su && +m[2] >= 1 && +m[2] <= su[3])
          html += section("Vers", [li("soera/" + su[0] + "/" + (+m[2]) + "/", su[0] + ":" + (+m[2]), esc(su[1]))]);
      }
      m = raw.match(/^(\d{1,3})$/);
      if (m && d.surahs[+m[1] - 1]) {
        var s1 = d.surahs[+m[1] - 1];
        html += section("Soera", [li("soera/" + s1[0] + "/", s1[0] + ". " + esc(s1[1]), arSpan(s1[2]))]);
      }
      if (hasAr(raw)) {
        var qa = arNorm(raw), qn = rootKey(raw);
        var roots = d.roots.filter(function (r) { return r[0] === qn; })
          .concat(qn.length > 1 ? d.roots.filter(function (r) { return r[0] !== qn && r[0].indexOf(qn) === 0; }) : []);
        html += section("Wortels", roots.slice(0, 12).map(function (r) {
          return li("wortel/" + r[1] + "/", arSpan((r[3] || r[0]).split("").join(" ")), r[2] + "× · " + r[1]);
        }), roots.length);
        var lem = d.lemmas.filter(function (l) { return l[1] === qa; })
          .concat(d.lemmas.filter(function (l) { return l[1] !== qa && l[1].indexOf(qa) === 0; }));
        html += section("Lemma's", lem.slice(0, 20).map(function (l) {
          return l[2] ? li("wortel/" + l[2] + "/", arSpan(l[0]), l[3] + "× · " + esc(l[4]))
                      : "<li>" + arSpan(l[0]) + '<span class="hit-meta">' + l[3] + "× · " + esc(l[4]) + "</span></li>";
        }), lem.length);
        var vs = [];
        for (i = 0; i < d.verses.length; i++) {
          var at = d.verses[i][2].indexOf(qa);
          if (at >= 0) vs.push([d.verses[i], at]);
        }
        html += section("Verzen", vs.slice(0, 60).map(function (x) {
          var v = x[0];
          return li("soera/" + v[0] + "/" + v[1] + "/", v[0] + ":" + v[1],
            '<span class="ar" lang="ar" dir="rtl">' + snippet(v[2], x[1], qa.length) + "</span>");
        }), vs.length);
      } else {
        var ql = fold(raw);
        if (/^[a-z]{1,2}(-[a-z]{1,2}){1,3}$/.test(ql)) {
          html += section("Wortel", d.roots.filter(function (r) { return r[1] === ql; }).map(function (r) {
            return li("wortel/" + r[1] + "/", arSpan((r[3] || r[0]).split("").join(" ")), r[2] + "×");
          }));
        }
        var qs = ql.replace(/[-\s]/g, "");
        if (qs.length > 1) {
          html += section("Soera's", d.surahs.filter(function (s) { return s[4].indexOf(qs) >= 0; }).map(function (s) {
            return li("soera/" + s[0] + "/", s[0] + ". " + esc(s[1]), arSpan(s[2]));
          }));
        }
        if (ql.length > 2) {
          var docs = d.docs.filter(function (h) { return h.f.indexOf(ql) >= 0; });
          html += section("In de boeken en documenten", docs.slice(0, 30).map(function (h) {
            return li(h.u, esc(h.t), esc(h.d));
          }), docs.length);
          var re = new RegExp("\\b" + ql.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b");
          var lg = d.lemmas.filter(function (l) { return re.test(l[4].toLowerCase()); });
          html += section("Lemma's met dit gloss", lg.slice(0, 20).map(function (l) {
            return l[2] ? li("wortel/" + l[2] + "/", arSpan(l[0]), l[3] + "× · " + esc(l[4]))
                        : "<li>" + arSpan(l[0]) + '<span class="hit-meta">' + esc(l[4]) + "</span></li>";
          }), lg.length);
          var vg = [];
          for (i = 0; i < d.verses.length; i++) {
            var mm = re.exec(d.verses[i][4]);
            if (mm) vg.push([d.verses[i], mm.index]);
          }
          html += section("Verzen met dit woord in de glossen", vg.slice(0, 60).map(function (x) {
            return li("soera/" + x[0][0] + "/" + x[0][1] + "/", x[0][0] + ":" + x[0][1], snippet(x[0][3], x[1], ql.length));
          }), vg.length);
        }
      }
      out.innerHTML = html || '<p class="muted">Niets gevonden.</p>';
    });
  }
  var timer = null;
  q.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(run, 160); });
  q.addEventListener("keydown", function (e) {
    if (e.key !== "Enter") return;
    var first = out.querySelector("a");
    if (first) { e.preventDefault(); window.location.href = first.href; }
  });
  var start = new URLSearchParams(window.location.search).get("q");
  if (start) { q.value = start; run(); }
})();
