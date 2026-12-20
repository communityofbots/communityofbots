/* AI Movers ticker banner: loads live quotes from /api/ai-tickers and renders
   a seamless scrolling strip. If the data is unavailable, the banner stays hidden. */
(function () {
  "use strict";
  var banner = document.querySelector("[data-ticker]");
  if (!banner || !window.fetch) return;
  var track = banner.querySelector("[data-ticker-track]");
  if (!track) return;

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
  var PIXELS_PER_SECOND = 45;

  function fmtPrice(n) {
    return "$" + Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function fmtPct(n) {
    var v = Number(n);
    var sign = v > 0 ? "+" : v < 0 ? "\u2212" : "";
    return sign + Math.abs(v).toFixed(2) + "%";
  }

  function arrow(n) {
    return n > 0 ? "\u25B2" : n < 0 ? "\u25BC" : "\u25CF";
  }

  function makeItem(t, duplicate) {
    var pct = Number(t.changePercent);
    var dir = pct > 0 ? "up" : pct < 0 ? "down" : "flat";
    var li = document.createElement("li");
    li.className = "ticker-item is-" + dir;
    if (duplicate) li.setAttribute("aria-hidden", "true");

    var sym = document.createElement("span");
    sym.className = "ticker-symbol";
    sym.textContent = t.symbol;

    var price = document.createElement("span");
    price.className = "ticker-price";
    price.textContent = fmtPrice(t.price);

    var chg = document.createElement("span");
    chg.className = "ticker-change";
    var ar = document.createElement("span");
    ar.className = "ticker-arrow";
    ar.setAttribute("aria-hidden", "true");
    ar.textContent = arrow(pct);
    chg.appendChild(ar);
    chg.appendChild(document.createTextNode(" " + fmtPct(pct)));

    var sr = document.createElement("span");
    sr.className = "sr-only";
    sr.textContent = (t.name ? t.name + ", " : "") + (dir === "up" ? "up " : dir === "down" ? "down " : "unchanged ") +
      Math.abs(pct).toFixed(2) + " percent today";

    li.appendChild(sym);
    li.appendChild(price);
    li.appendChild(chg);
    if (!duplicate) li.appendChild(sr);
    if (t.name) li.title = t.name;
    return li;
  }

  function makeList(tickers, duplicate) {
    var ul = document.createElement("ul");
    ul.className = "ticker-list" + (duplicate ? " ticker-list-dup" : "");
    if (duplicate) ul.setAttribute("aria-hidden", "true");
    tickers.forEach(function (t) { ul.appendChild(makeItem(t, duplicate)); });
    return ul;
  }

  function valid(t) {
    return t && typeof t.symbol === "string" && isFinite(Number(t.price)) && isFinite(Number(t.changePercent));
  }

  function render(data) {
    var tickers = (data && Array.isArray(data.tickers) ? data.tickers : []).filter(valid);
    if (!tickers.length) return;
    tickers.sort(function (a, b) { return Math.abs(b.changePercent) - Math.abs(a.changePercent); });

    track.textContent = "";
    var first = makeList(tickers, false);
    track.appendChild(first);
    banner.hidden = false;
    banner.classList.add("is-ready");

    if (data.updatedAt) {
      var d = new Date(data.updatedAt);
      if (!isNaN(d.getTime())) banner.title = "Updated " + d.toLocaleString();
    }

    if (reduceMotion && reduceMotion.matches) return;

    // Duplicate the list (repeating it if needed to cover wide screens) for a seamless loop.
    var viewport = banner.querySelector(".ticker-viewport");
    var guard = 0;
    while (first.scrollWidth < viewport.clientWidth && tickers.length > 1 && guard < 4) {
      tickers.concat(tickers).forEach(function (t) { first.appendChild(makeItem(t, true)); });
      guard++;
    }
    track.appendChild(makeListFrom(first));
    var seconds = Math.max(20, first.scrollWidth / PIXELS_PER_SECOND);
    track.style.setProperty("--ticker-duration", seconds.toFixed(1) + "s");
    track.classList.add("is-animated");
  }

  function makeListFrom(source) {
    var ul = source.cloneNode(true);
    ul.classList.add("ticker-list-dup");
    ul.setAttribute("aria-hidden", "true");
    Array.prototype.forEach.call(ul.children, function (li) {
      li.setAttribute("aria-hidden", "true");
      var sr = li.querySelector(".sr-only");
      if (sr) sr.remove();
    });
    return ul;
  }

  fetch("/api/ai-tickers", { headers: { Accept: "application/json" }, credentials: "same-origin" })
    .then(function (res) { return res.ok ? res.json() : null; })
    .then(function (data) { if (data) render(data); })
    .catch(function () { /* keep the banner hidden */ });
})();
