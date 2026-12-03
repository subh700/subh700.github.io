/* Subham Kumar · TSF Hub — shared behaviour for every page.
   Theme toggle, mobile nav, Ctrl/⌘+K search, reading progress, back-to-top,
   reveal-on-scroll, copy buttons, live citation counts (OpenAlex). */
(function () {
  "use strict";
  var doc = document.documentElement;
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }
  };

  /* theme ------------------------------------------------------------------ */
  function setTheme(t) {
    doc.setAttribute("data-theme", t);
    store.set("sx-theme", t);
    document.querySelectorAll(".sx-theme").forEach(function (b) {
      b.setAttribute("aria-label", t === "dark" ? "Switch to light theme" : "Switch to dark theme");
    });
    document.dispatchEvent(new CustomEvent("sx:theme", { detail: t }));
  }
  window.SX = window.SX || {};
  window.SX.theme = function () { return doc.getAttribute("data-theme") || "light"; };

  function ready(fn) { if (document.readyState !== "loading") fn(); else document.addEventListener("DOMContentLoaded", fn); }

  ready(function () {
    var header = document.querySelector(".sx-header");

    document.querySelectorAll(".sx-theme").forEach(function (b) {
      b.addEventListener("click", function () { setTheme(window.SX.theme() === "dark" ? "light" : "dark"); });
    });

    /* mobile nav */
    var burger = document.querySelector(".sx-burger");
    if (burger && header) {
      burger.addEventListener("click", function () {
        var open = header.classList.toggle("open");
        burger.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }
    document.querySelectorAll(".sx-drop__btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var d = btn.closest(".sx-drop");
        var open = d.classList.toggle("open");
        btn.setAttribute("aria-expanded", open ? "true" : "false");
      });
    });
    document.addEventListener("click", function (e) {
      document.querySelectorAll(".sx-drop.open").forEach(function (d) { if (!d.contains(e.target)) d.classList.remove("open"); });
    });

    /* active link */
    var here = (location.pathname.split("/").pop() || "index.html").toLowerCase();
    document.querySelectorAll(".sx-nav a[href]").forEach(function (a) {
      var target = (a.getAttribute("href") || "").split("#")[0].toLowerCase();
      if (target && target === here) a.setAttribute("aria-current", "page");
    });

    /* reading progress + back to top */
    var bar = document.querySelector(".sx-progress");
    var top = document.querySelector(".sx-totop");
    function onScroll() {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      var p = max > 0 ? h.scrollTop / max : 0;
      if (bar) bar.style.width = (p * 100).toFixed(2) + "%";
      if (top) top.classList.toggle("show", h.scrollTop > 900);
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    if (top) top.addEventListener("click", function () { window.scrollTo({ top: 0, behavior: "smooth" }); });

    /* reveal on scroll */
    var revealables = document.querySelectorAll("[data-reveal]");
    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
      }, { rootMargin: "0px 0px -8% 0px" });
      revealables.forEach(function (el) { io.observe(el); });
    } else {
      revealables.forEach(function (el) { el.classList.add("in"); });
    }

    /* copy buttons: <button class="sx-copy" data-copy="#id"> */
    document.querySelectorAll("[data-copy]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var el = document.querySelector(btn.getAttribute("data-copy"));
        if (!el) return;
        var text = el.innerText;
        var done = function () { var t = btn.textContent; btn.textContent = "Copied ✓"; setTimeout(function () { btn.textContent = t; }, 1600); };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text); done(); });
        } else { fallbackCopy(text); done(); }
      });
    });
    function fallbackCopy(text) {
      var ta = document.createElement("textarea");
      ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); } catch (e) { /* ignore */ }
      document.body.removeChild(ta);
    }

    /* typed roles: <span class="sx-typed" data-words='["a","b"]'> */
    document.querySelectorAll(".sx-typed[data-words]").forEach(function (el) {
      var words; try { words = JSON.parse(el.getAttribute("data-words")); } catch (e) { return; }
      if (!words.length) return;
      if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) { el.textContent = words[0]; return; }
      var wi = 0, ci = 0, del = false;
      (function tick() {
        var w = words[wi];
        el.textContent = w.slice(0, ci);
        if (!del && ci === w.length) { del = true; return setTimeout(tick, 1800); }
        if (del && ci === 0) { del = false; wi = (wi + 1) % words.length; return setTimeout(tick, 300); }
        ci += del ? -1 : 1;
        setTimeout(tick, del ? 28 : 55);
      })();
    });

    /* live citations: <span data-openalex-doi="10.x/y">49</span> */
    var citeEls = document.querySelectorAll("[data-openalex-doi]");
    citeEls.forEach(function (el) {
      var doi = el.getAttribute("data-openalex-doi");
      fetch("https://api.openalex.org/works/doi:" + encodeURIComponent(doi))
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (w) {
          if (!w || typeof w.cited_by_count !== "number") return;
          el.textContent = w.cited_by_count;
          el.closest("[data-live]") && el.closest("[data-live]").classList.add("is-live");
        })
        .catch(function () { /* keep the static value */ });
    });

    initSearch();
  });

  /* command palette ---------------------------------------------------------- */
  function initSearch() {
    var data = (window.SITE && window.SITE.pages) || [];
    if (!data.length) return;
    var wrap = document.createElement("div");
    wrap.className = "sx-cmd";
    wrap.setAttribute("role", "dialog");
    wrap.setAttribute("aria-modal", "true");
    wrap.setAttribute("aria-label", "Search the site");
    wrap.innerHTML =
      '<div class="sx-cmd__box"><input class="sx-cmd__input" type="search" placeholder="Search models, concepts, papers…" aria-label="Search" autocomplete="off">' +
      '<ul class="sx-cmd__list" role="listbox"></ul>' +
      '<div class="sx-cmd__foot"><span>↑↓ move</span><span>↵ open</span><span>esc close</span><span style="margin-left:auto">' + data.length + " pages</span></div></div>";
    document.body.appendChild(wrap);
    var input = wrap.querySelector("input"), list = wrap.querySelector("ul"), active = 0, results = [];

    function score(item, q) {
      var hay = (item.t + " " + (item.k || "") + " " + (item.d || "") + " " + item.c).toLowerCase();
      var s = 0;
      q.split(/\s+/).forEach(function (w) {
        if (!w) return;
        var i = hay.indexOf(w);
        if (i < 0) { s = -1e9; return; }
        s += (item.t.toLowerCase().indexOf(w) === 0 ? 30 : 0) + (item.t.toLowerCase().indexOf(w) >= 0 ? 15 : 0) + Math.max(0, 10 - i / 20);
      });
      return s;
    }
    function render() {
      var q = input.value.trim().toLowerCase();
      results = q ? data.map(function (d) { return [score(d, q), d]; }).filter(function (x) { return x[0] > -1e8; })
        .sort(function (a, b) { return b[0] - a[0]; }).slice(0, 12).map(function (x) { return x[1]; })
        : data.filter(function (d) { return d.f; }).slice(0, 10);
      active = Math.min(active, Math.max(results.length - 1, 0));
      list.innerHTML = results.length ? results.map(function (d, i) {
        return '<li role="option" class="' + (i === active ? "active" : "") + '"><a href="' + d.u + '"><b>' + esc(d.t) + "</b><span>" + esc(d.d || "") + "</span><small>" + esc(d.c) + "</small></a></li>";
      }).join("") : '<li style="padding:16px;color:var(--muted)">No matches. Try “lstm”, “seasonality” or “PM2.5”.</li>';
    }
    function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
    function open() { wrap.classList.add("open"); input.value = ""; active = 0; render(); setTimeout(function () { input.focus(); }, 10); }
    function close() { wrap.classList.remove("open"); }
    window.SX.search = open;
    document.querySelectorAll("[data-search]").forEach(function (b) { b.addEventListener("click", open); });
    input.addEventListener("input", function () { active = 0; render(); });
    wrap.addEventListener("click", function (e) { if (e.target === wrap) close(); });
    document.addEventListener("keydown", function (e) {
      var typing = /input|textarea|select/i.test((e.target && e.target.tagName) || "") || (e.target && e.target.isContentEditable);
      if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) { e.preventDefault(); wrap.classList.contains("open") ? close() : open(); return; }
      if (e.key === "/" && !typing && !wrap.classList.contains("open")) { e.preventDefault(); open(); return; }
      if (!wrap.classList.contains("open")) return;
      if (e.key === "Escape") close();
      else if (e.key === "ArrowDown") { e.preventDefault(); active = Math.min(active + 1, results.length - 1); render(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); active = Math.max(active - 1, 0); render(); }
      else if (e.key === "Enter" && results[active]) { location.href = results[active].u; }
    });
  }
})();
