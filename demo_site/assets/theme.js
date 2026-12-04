/* MCC public demo. Module: demo_site/assets/theme.js. Version 1.1.0. Date 2026-11-27.
   Purpose: light / dark appearance for the demo, identical behaviour to the main site (mcc-site.js).
   Light by default; ?theme=dark|light from the main site wins on first paint; the footer toggle stores the
   choice in localStorage (key mcc-theme, shared with the main site). No cookies, no network, no dynamic code.
   Loaded in <head> so that there is no flash. Without JavaScript the toggle stays hidden and the page stays light. */
(function () {
  "use strict";

  var KEY = "mcc-theme";
  var root = document.documentElement;

  function stored() {
    try {
      var value = window.localStorage.getItem(KEY);
      return value === "dark" || value === "light" ? value : null;
    } catch (err) {
      return null;
    }
  }

  function effective() {
    return root.getAttribute("data-theme") === "dark" ? "dark" : "light";
  }

  function apply(theme) {
    if (theme === "dark" || theme === "light") {
      root.setAttribute("data-theme", theme);
    } else {
      root.removeAttribute("data-theme");
    }
  }

  /* First paint: URL param from the main site, otherwise the shared stored choice. */
  try {
    var param = new URLSearchParams(window.location.search).get("theme");
    if (param === "dark" || param === "light") {
      apply(param);
    } else {
      var saved = stored();
      if (saved) { apply(saved); }
    }
  } catch (err) { /* old browser: stay light */ }

  function sync(button) {
    button.setAttribute("aria-pressed", effective() === "dark" ? "true" : "false");
  }

  function writeUrl(theme) {
    try {
      var url = new URL(window.location.href);
      url.searchParams.set("theme", theme);
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (err) { /* history unavailable: theme still applies */ }
  }

  function init() {
    var button = document.getElementById("theme-toggle");
    if (!button) { return; }
    button.hidden = false;
    sync(button);
    button.addEventListener("click", function () {
      var next = effective() === "dark" ? "light" : "dark";
      apply(next);
      try { window.localStorage.setItem(KEY, next); } catch (err) { /* storage blocked */ }
      writeUrl(next);
      sync(button);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
