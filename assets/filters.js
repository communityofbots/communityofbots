// Community of Bots — client-side blog filters (vanilla JS)
(function () {
  var feed = document.querySelector("[data-feed]");
  if (!feed) return;
  var items = Array.prototype.slice.call(feed.querySelectorAll("[data-type]"));
  var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-filter]"));
  var count = document.querySelector("[data-count]");
  var empty = document.querySelector("[data-empty]");
  var state = { type: "all", category: "all" };

  function apply() {
    var shown = 0;
    items.forEach(function (el) {
      var okType = state.type === "all" || el.getAttribute("data-type") === state.type;
      var okCat = state.category === "all" || el.getAttribute("data-category") === state.category;
      var show = okType && okCat;
      el.hidden = !show;
      if (show) shown++;
    });
    buttons.forEach(function (b) {
      var group = b.getAttribute("data-filter");
      b.setAttribute("aria-pressed", String(state[group] === b.getAttribute("data-value")));
    });
    if (count) count.textContent = shown + (shown === 1 ? " article" : " articles");
    if (empty) empty.hidden = shown !== 0;
  }

  buttons.forEach(function (b) {
    b.addEventListener("click", function () {
      state[b.getAttribute("data-filter")] = b.getAttribute("data-value");
      apply();
    });
  });

  // Optional deep links: /blog/?type=ai or /blog/?category=ai-security
  var params = new URLSearchParams(window.location.search);
  ["type", "category"].forEach(function (k) {
    var v = params.get(k);
    if (v && buttons.some(function (b) { return b.getAttribute("data-filter") === k && b.getAttribute("data-value") === v; })) {
      state[k] = v;
    }
  });
  apply();
})();
