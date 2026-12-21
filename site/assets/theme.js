// Theme toggle shared by every page: auto (follow OS) -> light -> dark.
// Loaded in <head> so the stored choice applies before first paint.
(function () {
  var KEY = "macro-theme";
  function read() { try { return localStorage.getItem(KEY) || "auto"; } catch (e) { return "auto"; } }
  function write(v) { try { localStorage.setItem(KEY, v); } catch (e) { /* private mode */ } }
  function apply(v) {
    if (v === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", v);
  }
  apply(read());

  var LABELS = { auto: "Theme: auto", light: "Theme: light", dark: "Theme: dark" };
  var NEXT = { auto: "light", light: "dark", dark: "auto" };

  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.getElementById("theme-toggle");
    if (!btn) return;
    var sync = function () { var v = read(); btn.textContent = LABELS[v]; btn.setAttribute("aria-label", LABELS[v] + " (click to change)"); };
    sync();
    btn.addEventListener("click", function () {
      var v = NEXT[read()];
      write(v); apply(v); sync();
      document.dispatchEvent(new CustomEvent("themechange"));
    });
  });
  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function () {
      document.dispatchEvent(new CustomEvent("themechange"));
    });
  }
})();
