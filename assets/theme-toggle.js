/* Light/dark toggle for the subpages. Default dark. The choice is remembered in localStorage key "sp-theme".
   Adds body.light for the light palette (assets/brand-map.css) and keeps <html data-theme> in step so the pages' own
   light/dark rules (towns map bins, chart labels) follow. Loaded in <head> so a saved light choice paints without a flash. */
(function () {
  var KEY = "sp-theme", root = document.documentElement, mode = "dark";
  try { if (localStorage.getItem(KEY) === "light") mode = "light"; } catch (e) {}
  function label() {
    document.querySelectorAll("[data-theme-toggle]").forEach(function (b) {
      b.textContent = mode === "light" ? "Dark mode" : "Light mode";
      b.setAttribute("aria-pressed", mode === "light" ? "true" : "false");
    });
  }
  function paint() {
    root.setAttribute("data-theme", mode);
    if (document.body) document.body.classList.toggle("light", mode === "light");
    label();
  }
  root.setAttribute("data-theme", mode);
  // site.js follows the system colour setting when nothing is saved; keep the page on this script's choice instead.
  new MutationObserver(function () { if (root.getAttribute("data-theme") !== mode) root.setAttribute("data-theme", mode); })
    .observe(root, { attributes: true, attributeFilter: ["data-theme"] });
  if (document.body) paint();
  else new MutationObserver(function (_, o) { if (document.body) { o.disconnect(); paint(); } }).observe(root, { childList: true });
  function ready() {
    paint();
    document.querySelectorAll("[data-theme-toggle]").forEach(function (b) {
      b.addEventListener("click", function () {
        mode = mode === "light" ? "dark" : "light";
        try { localStorage.setItem(KEY, mode); } catch (e) { /* storage blocked: the choice just will not persist */ }
        paint();
      });
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready); else ready();
})();
