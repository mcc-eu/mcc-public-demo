/* MCC public demo. Module: demo_site/assets/theme.js. Version 1.0.0. Date 2026-11-25.
   Purpose: the demo follows the appearance chosen on the main site. The main site adds ?theme=dark or ?theme=light
   (and ?lang=en or ?lang=lt, read by demo.js) to its links to the demo. The page is LIGHT by default. Loaded in <head>
   so that there is no flash. No storage, no cookies, no network, no dynamic code. */
(function () {
  "use strict";
  try {
    var value = new URLSearchParams(window.location.search).get("theme");
    if (value === "dark" || value === "light") {
      document.documentElement.setAttribute("data-theme", value);
    }
  } catch (err) { /* old browser: the page stays light */ }
})();
