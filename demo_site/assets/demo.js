/* MCC public demo. Module: demo_site/assets/demo.js. Version 2.5.7. Date 2026-12-01.
   Purpose: renders precomputed presets (AI -> SCRIPT -> HUMAN) as one short flow (a record table whose last
   column follows the step, decisions inline) and a live dataset passport with one result download.
   Bilingual (EN / LT) with the whole dictionary in this file, WCAG 2.1 AA oriented.
   Footer: User Guide PDF (language-matched), public info@ mailbox, link to the existing trial page, EN/LT switch like the main site.
   Only same-origin GET of static JSON. Text is set through textContent only. No dynamic code,
   no storage, no tracking. */
(function () {
  "use strict";

  /* ---------- dictionary (one entry per line: tests compare the EN and LT key sets) ---------- */
  var I18N = {
    // BEGIN en
    en: {
      "title": "Metadata Command Center - public demo",
      "skip": "Skip to content",
      "loading": "Loading demonstration data.",
      "noscript": "This demonstration needs JavaScript. It sends no data anywhere.",
      "lang_group": "Language",
      "back_site": "Back to the website",
      "theme_aria": "Dark mode",
      "ds_group": "Datasets",
      "stages_group": "Pipeline stage",
      "rec_h": "Choose a record",
      "rec_list": "Record list",
      "apply": "Confirm all as in the example",
      "reset": "Start over",
      "lang_review": "Spelling and grammar review of the catalogue text is a planned service. In this demonstration the source text is never changed and no spelling is corrected automatically.",
      "stage1": "Received",
      "stage2": "AI proposes",
      "stage3": "SCRIPT checks",
      "stage4": "HUMAN decides",
      "stage1_text": "This is how the record arrived: untidy and incomplete. Press Next to see what happens.",
      "stage2_text": "AI reads the text and proposes missing values. It only proposes; it never decides.",
      "stage3_text": "SCRIPT applies fixed rules: it tidies dates and formats and marks what is doubtful.",
      "stage4_text": "A person decides everything that is marked. Then the result is sealed.",
      "nav.next": "Next: {0}",
      "nav.back": "Back",
      "nav.done": "All steps are shown. The result is below.",
      "origin.ai": "AI",
      "origin.script": "SCRIPT",
      "origin.human": "HUMAN",
      "light.green": "CHECKED",
      "light.green_human": "HUMAN-DECIDED",
      "light.amber": "NEEDS A PERSON",
      "light.red": "NO VALUE",
      "light.neutral": "OPTIONAL",
      "light.record_ok": "SETTLED",
      "reason.script_ok": "Rule passed.",
      "reason.script_ambiguous": "Rule passed but the result is a guess.",
      "reason.ai_conflict": "AI disagrees with a valid SCRIPT value.",
      "reason.ai_confident": "AI proposal passed the filter; a person confirms it.",
      "reason.ai_pending": "AI proposal below full confidence.",
      "reason.ai_low_confidence": "AI proposal below the usable threshold.",
      "reason.ai_failed_filter": "AI value failed the deterministic filter.",
      "reason.no_value": "No value and no proposal.",
      "reason.optional_empty": "Optional and empty.",
      "opt_reviewer": "HUMAN (typed)",
      "opt_aria": "{2}: {3}. Use for {1}, record {0}",
      "undo": "Undo",
      "undo_aria": "Undo the decision for {1} of {0}",
      "decided_by": "decided by {0}",
      "empty": "(empty)",
      "open": "(open)",
      "col.field": "Field",
      "col.source": "As received (unchanged)",
      "col.ai": "AI proposal",
      "col.script": "After SCRIPT",
      "col.final": "Final value",
      "optional": "(optional)",
      "confidence": "confidence {0}",
      "caption": "Record {0}",
      "rec_aria": "{0} {2}, {1}",
      "rec_ok": "no items need attention",
      "rec_attention": "needs attention",
      "pp.asset": "Asset",
      "pp.format": "Format",
      "pp.status": "Status",
      "pp.records": "Records",
      "pp.lights": "Statuses",
      "pp.completeness": "Required completeness",
      "pp.contrib": "Final values by",
      "pp.tier": "EDM tier (MCC engine)",
      "pp.id": "Passport ID",
      "pp.integrity": "Integrity check",
      "pp.format_value": "{0} {1} (demonstration)",
      "pp.lights_value": "checked {0}, human-decided {1}, needs a person {2}, no value {3}, optional {4}",
      "pp.contrib_value": "SCRIPT {0}, HUMAN {1} (AI proposals accepted by a person: {2})",
      "pp.tier_value": "metadata {0}, content {1}",
      "pp.certified": "sealed",
      "pp.pending_n": "pending review ({0} open)",
      "pp.computing": "computing",
      "pp.not_issued": "not issued",
      "pp.avail_when": "available when every item is decided",
      "pp.no_sha": "SHA-256 is not available in this browser.",
      "pp.sha_equal": "SHA-256 recomputed in your browser and equal to the build: {0}",
      "pp.sha_diff": "SHA-256 recomputed: {0} (differs from the build because the choices differ)",
      "pp.precomputed": "(precomputed)",
      "export_meta": "{0} bytes, sha256 {1}",
      "roadmap_tag": "ROADMAP",
      "export.roadmap": "{0} (roadmap)",
      "export.roadmap_note": "Planned export. Not generated in this demo.",
      "export.export_edm.json": "Europeana EDM (JSON)",
      "export.export_edm.xml": "Europeana EDM (XML)",
      "export.passport.json": "Dataset passport (JSON)",
      "export.dwc_archive.zip": "Darwin Core Archive (ZIP)",
      "export.occurrence.csv": "Darwin Core occurrence table (CSV)",
      "export.dwc_provenance.json": "Per-cell provenance report (JSON)",
      "export.final_records.csv": "Final records (CSV)",
      "load_error": "Demonstration data could not be loaded: {0}",
      "live.open": "{0} items remain open.",
      "live.certified_equal": "Passport sealed. SHA-256 recomputed and equal to the build.",
      "live.certified_diff": "Passport sealed. SHA-256 recomputed; it differs from the build because the choices differ.",
      "live.lang": "Language: English",
      "live.dataset": "Dataset loaded: {0}",
      "disclaimer": "Demonstration with synthetic data. The AI step and the HUMAN decisions are precomputed fixtures. The passport is a demonstration of the format, not a legal certificate.",
      "preset.manuscript.title": "Historical manuscript (HTR transcript)",
      "preset.manuscript.desc": "Six folios of a synthetic manuscript. AI proposes missing fields from the transcript, SCRIPT normalises dates, dimensions and descriptions, HUMAN decides the rest.",
      "preset.biodiversity.title": "Biodiversity (Excel fusion, herbarium)",
      "preset.biodiversity.desc": "Two synthetic sheets fused by occurrenceID. SCRIPT fills names from the second sheet, AI suggests the remaining four, HUMAN decides.",
      "preset.audit.title": "Enterprise audit document",
      "preset.audit.desc": "Six synthetic audit findings. SCRIPT masks personal codes, normalises amounts and dates, AI proposes missing values, HUMAN decides.",
      "participant.ai.name": "AI",
      "participant.script.name": "SCRIPT",
      "participant.human.name": "HUMAN",
      "field.title": "Title",
      "val.lit": "Lithuanian (lit)",
      "field.date": "Date",
      "field.creator": "Creator",
      "field.language": "Language",
      "field.place": "Place",
      "field.extent": "Extent",
      "field.description": "Description",
      "field.scientificName": "Scientific name",
      "field.eventDate": "Event date",
      "field.country": "Country",
      "field.locality": "Locality",
      "field.recordedBy": "Recorded by",
      "field.habitat": "Habitat",
      "field.finding_id": "Finding ID",
      "field.department": "Department",
      "field.amount": "Amount (EUR)",
      "field.risk": "Risk",
      "field.summary": "Summary",
      "note.public_text": "internal tags, formulas and box numbers removed",
      "note.axis_guess": "axis order is a guess, needs confirmation",
      "note.fusion": "filled from the second sheet",
      "note.date_bad": "date not parseable or not a real date",
      "note.amount_bad": "not a plain amount",
      "note.enum_bad": "unknown value",
      "note.masked": "{0} personal code(s) masked",
      "intro_h": "MCC turns a messy record into a checked one",
      "intro_p": "Pick an example and press Next. Three helpers work one after another on invented data: AI proposes, SCRIPT checks, a person decides. Everything runs in your browser; nothing is uploaded.",
      "steps_h": "Steps",
      "decide_left": "Waiting for a person: {0}",
      "decide_done": "Every value is settled.",
      "decide_note": "Choose an option for each marked value. Free typing is switched off in this demonstration.",
      "result_h": "Result",
      "result_open": "The passport cannot be sealed yet: a person must decide the remaining values.",
      "result_done": "The dataset passport is sealed.",
      "result_stats": "Records: {0}. Values checked automatically: {1}. Decided by a person: {2}.",
      "download": "Download the result",
      "download_file": "File: {0}",
      "more_h": "More: passport details and other formats",
      "passport_h": "Passport details",
      "exports_h": "Other formats",
      "foot_version": "Metadata Command Center (MCC) • v0.1 (TRL 6 Evaluation Core)",
      "foot_rights": "© 2026 Metadata Command Center (MCC). All rights reserved.",
      "foot_partner": "Testing partner and contacts are listed on the main site footer.",
      "foot_guides_h": "User guide",
      "foot_guides_p": "Guide: what MCC does, how to use the demo, and how to check the claims.",
      "foot_guide": "Download (PDF)",
      "foot_contact_h": "For projects and cooperation:",
      "foot_pilot": "Trial project and offer",
      "foot_settings": "Settings"
    },
    // END en
    // BEGIN lt
    lt: {
      "title": "Metaduomenų valdymo centras – viešoji demonstracija",
      "skip": "Eiti prie turinio",
      "loading": "Įkeliami demonstracijos duomenys.",
      "noscript": "Šiai demonstracijai reikia JavaScript. Niekas niekur nesiunčiama.",
      "lang_group": "Kalba",
      "back_site": "Atgal į svetainę",
      "theme_aria": "Tamsusis režimas",
      "ds_group": "Duomenų rinkiniai",
      "stages_group": "Proceso etapas",
      "rec_h": "Pasirinkite įrašą",
      "rec_list": "Įrašų sąrašas",
      "apply": "Patvirtinti visus kaip pavyzdyje",
      "reset": "Pradėti iš naujo",
      "lang_review": "Katalogo teksto rašybos ir gramatikos peržiūra yra planuojama paslauga. Šioje demonstracijoje šaltinio tekstas niekada nekeičiamas ir rašyba automatiškai netaisoma.",
      "stage1": "Gauta",
      "stage2": "DI pasiūlo",
      "stage3": "SKRIPTAS patikrina",
      "stage4": "ŽMOGUS nusprendžia",
      "stage1_text": "Įrašo pradinė būsena: netvarkingas ir neišsamus. Spauskite „Toliau“, kad pamatytumėte eigą.",
      "stage2_text": "DI perskaito tekstą ir pasiūlo trūkstamas reikšmes. Jis tik siūlo, niekada nesprendžia.",
      "stage3_text": "SKRIPTAS taiko nustatytas taisykles: sutvarko datas ir formatus ir pažymi abejotinas reikšmes.",
      "stage4_text": "ŽMOGUS nusprendžia viską. Tada rezultatas užantspauduojamas.",
      "nav.next": "Toliau: {0}",
      "nav.back": "Atgal",
      "nav.done": "Visi žingsniai parodyti. Rezultatas yra žemiau.",
      "origin.ai": "DI",
      "origin.script": "SKRIPTAS",
      "origin.human": "ŽMOGUS",
      "light.green": "PATIKRINTA",
      "light.green_human": "ŽMOGAUS SPRENDIMAS",
      "light.amber": "REIKIA ŽMOGAUS",
      "light.red": "NĖRA REIKŠMĖS",
      "light.neutral": "NEPRIVALOMA",
      "light.record_ok": "SUTVARKYTA",
      "reason.script_ok": "Taisyklė įvykdyta.",
      "reason.script_ambiguous": "Taisyklė įvykdyta, bet rezultatas yra spėjimas.",
      "reason.ai_conflict": "DI nesutinka su galiojančia SKRIPTO reikšme.",
      "reason.ai_confident": "DI pasiūlymas praėjo filtrą; patvirtina žmogus.",
      "reason.ai_pending": "DI pasiūlymo patikimumas žemesnis nei 100%.",
      "reason.ai_low_confidence": "DI pasiūlymo patikimumas žemesnis už naudotiną slenkstį.",
      "reason.ai_failed_filter": "DI reikšmė neišlaikė deterministinio filtro.",
      "reason.no_value": "Nėra reikšmės ir pasiūlymo.",
      "reason.optional_empty": "Neprivaloma ir tuščia.",
      "opt_reviewer": "ŽMOGUS (įvesta)",
      "opt_aria": "{2}: {3}. Naudoti laukui {1}, įrašas {0}",
      "undo": "Atšaukti",
      "undo_aria": "Atšaukti sprendimą laukui {1}, įrašas {0}",
      "decided_by": "nusprendė {0}",
      "empty": "(tuščia)",
      "open": "(neišspręsta)",
      "col.field": "Laukas",
      "col.source": "Gauta (nekeičiama)",
      "col.ai": "DI pasiūlymas",
      "col.script": "Po SKRIPTO",
      "col.final": "Galutinė reikšmė",
      "optional": "(neprivaloma)",
      "confidence": "patikimumas {0}",
      "caption": "Įrašas {0}",
      "rec_aria": "{0} {2}, {1}",
      "rec_ok": "dėmesio nereikalauja",
      "rec_attention": "reikia dėmesio",
      "pp.asset": "Turtas",
      "pp.format": "Formatas",
      "pp.status": "Būsena",
      "pp.records": "Įrašai",
      "pp.lights": "Būsenos",
      "pp.completeness": "Privalomų laukų užpildymas",
      "pp.contrib": "Galutines reikšmes nustatė",
      "pp.tier": "EDM lygis (MCC variklis)",
      "pp.id": "Paso ID",
      "pp.integrity": "Vientisumo patikra",
      "pp.format_value": "{0} {1} (demonstracija)",
      "pp.lights_value": "patikrinta {0}, žmogaus sprendimas {1}, reikia žmogaus {2}, nėra reikšmės {3}, neprivaloma {4}",
      "pp.contrib_value": "SKRIPTAS {0}, ŽMOGUS {1} (iš jų priimti DI pasiūlymai: {2})",
      "pp.tier_value": "metaduomenys {0}, turinys {1}",
      "pp.certified": "užantspauduota",
      "pp.pending_n": "laukia peržiūros (neišspręsta: {0})",
      "pp.computing": "skaičiuojama",
      "pp.not_issued": "neišduotas",
      "pp.avail_when": "pasiekiama, kai išspręsti visi atvejai",
      "pp.no_sha": "Šioje naršyklėje SHA-256 nepasiekiamas.",
      "pp.sha_equal": "SHA-256 perskaičiuotas jūsų naršyklėje ir sutampa su paketo reikšme: {0}",
      "pp.sha_diff": "SHA-256 perskaičiuotas: {0} (skiriasi nuo paketo, nes pasirinkimai skiriasi)",
      "pp.precomputed": "(iš anksto paruoštas)",
      "export_meta": "{0} baitų, sha256 {1}",
      "roadmap_tag": "PLĖTROS PLANAS",
      "export.roadmap": "{0} (plėtros planas)",
      "export.roadmap_note": "Planuojamas eksportas. Šioje demonstracijoje negeneruojamas.",
      "export.export_edm.json": "Europeana EDM (JSON)",
      "export.export_edm.xml": "Europeana EDM (XML)",
      "export.passport.json": "Rinkinio pasas (JSON)",
      "export.dwc_archive.zip": "Darwin Core archyvas (ZIP)",
      "export.occurrence.csv": "Darwin Core įrašų lentelė (CSV)",
      "export.dwc_provenance.json": "Kilmės ataskaita pagal langelius (JSON)",
      "export.final_records.csv": "Galutiniai įrašai (CSV)",
      "load_error": "Nepavyko įkelti demonstracijos duomenų: {0}",
      "live.open": "Neišspręstų atvejų liko: {0}.",
      "live.certified_equal": "Pasas užantspauduotas. SHA-256 perskaičiuotas ir sutampa su paketo reikšme.",
      "live.certified_diff": "Pasas užantspauduotas. SHA-256 perskaičiuotas; jis skiriasi nuo paketo, nes pasirinkimai skiriasi.",
      "live.lang": "Kalba: lietuvių",
      "live.dataset": "Įkeltas rinkinys: {0}",
      "disclaimer": "Demonstracija su sintetiniais duomenimis. DI žingsnis ir ŽMOGAUS sprendimai yra iš anksto paruošti pavyzdžiai. Pasas yra formato demonstracija, o ne teisinis sertifikatas.",
      "preset.manuscript.title": "Istorinis rankraštis (HTR transkripcija)",
      "preset.manuscript.desc": "Šeši sintetinio rankraščio lapai. DI siūlo trūkstamus laukus iš transkripcijos, SKRIPTAS normalizuoja datas, matmenis ir aprašymus, ŽMOGUS nusprendžia likusį.",
      "preset.biodiversity.title": "Biologinė įvairovė (Excel sujungimas, herbariumas)",
      "preset.biodiversity.desc": "Du sintetiniai lakštai sujungti pagal occurrenceID. SKRIPTAS užpildo pavadinimus iš antro lakšto, DI siūlo likusius keturis, ŽMOGUS nusprendžia.",
      "preset.audit.title": "Įmonės audito dokumentas",
      "preset.audit.desc": "Šeši sintetiniai audito radiniai. SKRIPTAS maskuoja asmens kodus, normalizuoja sumas ir datas, DI siūlo trūkstamas reikšmes, ŽMOGUS nusprendžia.",
      "participant.ai.name": "DI",
      "participant.script.name": "SKRIPTAS",
      "participant.human.name": "ŽMOGUS",
      "field.title": "Pavadinimas",
      "val.lit": "lietuvių (lit)",
      "field.date": "Data",
      "field.creator": "Kūrėjas",
      "field.language": "Kalba",
      "field.place": "Vieta",
      "field.extent": "Matmenys",
      "field.description": "Aprašymas",
      "field.scientificName": "Mokslinis pavadinimas",
      "field.eventDate": "Stebėjimo data",
      "field.country": "Šalis",
      "field.locality": "Vietovė",
      "field.recordedBy": "Rinkėjas",
      "field.habitat": "Buveinė",
      "field.finding_id": "Radinio ID",
      "field.department": "Padalinys",
      "field.amount": "Suma (EUR)",
      "field.risk": "Rizika",
      "field.summary": "Santrauka",
      "note.public_text": "vidinės žymos, formulės ir dėžių numeriai pašalinti",
      "note.axis_guess": "ašių tvarka yra spėjimas, reikia patvirtinti",
      "note.fusion": "užpildyta iš antro lakšto",
      "note.date_bad": "datos nepavyko perskaityti arba ji neegzistuoja",
      "note.amount_bad": "tai nėra paprasta suma",
      "note.enum_bad": "nežinoma reikšmė",
      "note.masked": "užmaskuota asmens kodų: {0}",
      "intro_h": "Netvarkingą įrašą paverčiame patikrintu",
      "intro_p": "Pasirinkite pavyzdį ir spauskite „Toliau“. Trys padėjėjai dirba paeiliui su išgalvotais duomenimis: DI pasiūlo, SKRIPTAS patikrina, ŽMOGUS nusprendžia. Viskas vyksta jūsų naršyklėje, nieko neįkeliama.",
      "steps_h": "Žingsniai",
      "decide_left": "Laukia žmogaus sprendimo: {0}",
      "decide_done": "Visos reikšmės sutvarkytos.",
      "decide_note": "Kiekvienai pažymėtai reikšmei pasirinkite variantą. Laisvas rašymas šioje demonstracijoje išjungtas.",
      "result_h": "Rezultatas",
      "result_open": "Pasas dar neužantspauduotas: likusias reikšmes turi nuspręsti žmogus.",
      "result_done": "Rinkinio pasas užantspauduotas.",
      "result_stats": "Įrašų: {0}. Automatiškai patikrintų reikšmių: {1}. Žmogaus nuspręstų: {2}.",
      "download": "Atsisiųsti rezultatą",
      "download_file": "Rinkmena: {0}",
      "more_h": "Daugiau: paso duomenys ir kiti formatai",
      "passport_h": "Paso duomenys",
      "exports_h": "Kiti formatai",
      "foot_version": "Metadata Command Center (MCC) • v0.1 (TRL 6 Evaluation Core)",
      "foot_rights": "© 2026 Metadata Command Center (MCC). Visos teisės saugomos.",
      "foot_partner": "Testavimo partneris ir kontaktai nurodyti pagrindinės svetainės poraštėje.",
      "foot_guides_h": "Naudotojo gidas",
      "foot_guides_p": "Vadovas: ką daro MCC, kaip naudotis demo ir kaip patikrinti teiginius.",
      "foot_guide": "Atsisiųsti (PDF)",
      "foot_contact_h": "Dėl projektų ir bendradarbiavimo:",
      "foot_pilot": "Bandomasis projektas ir pasiūlymas",
      "foot_settings": "Nustatymai"
    }
    // END lt
  };

  var NOTE_KEYS = {
    "internal tags, formulas and box numbers removed": "note.public_text",
    "axis order is a guess, needs confirmation": "note.axis_guess",
    "filled from the second sheet": "note.fusion",
    "date not parseable or not a real date": "note.date_bad",
    "not a plain amount": "note.amount_bad",
    "unknown value": "note.enum_bad"
  };
  var SYMBOL = { green: "\u2713", amber: "!", red: "\u2715", neutral: "\u2013" };
  var STAGE_IDS = [1, 2, 3, 4];

  var state = {
    lang: "en", index: null, preset: null, stage: 1, recordId: null, decisions: {},
    focusKey: null, lastLive: "", hashToken: 0
  };
  // Nodes of the result block that the asynchronous integrity check fills in (null until the passport is sealed).
  var resultNodes = null;

  /* ---------- translation helpers ---------- */
  function fill(text, args) {
    return String(text).replace(/\{(\d+)\}/g, function (m, i) {
      return args && args[Number(i)] !== undefined ? args[Number(i)] : m;
    });
  }
  function t(key) {
    var args = Array.prototype.slice.call(arguments, 1);
    var table = I18N[state.lang] || I18N.en;
    var raw = table[key] !== undefined ? table[key] : (I18N.en[key] !== undefined ? I18N.en[key] : key);
    return fill(raw, args);
  }
  /* Optional lookup: dictionary entry when present, otherwise the fallback (data values stay as they are). */
  function tx(key, fallback) {
    var table = I18N[state.lang] || I18N.en;
    if (table[key] !== undefined) { return table[key]; }
    return fallback;
  }
  function fieldLabel(f) { return tx("field." + f.field, f.label); }
  /* Value as shown to a person: the language code lit is shown as a name; the stored value is unchanged. */
  function shown(fieldId, value) {
    if (fieldId === "language" && value) { return tx("val." + value, value); }
    return value;
  }
  /* Label of the participant that proposed or decided a value (script, ai, human, reviewer). */
  function originLabel(origin) {
    return origin === "reviewer" ? t("opt_reviewer") : tx("origin." + origin, String(origin || "n/a").toUpperCase());
  }
  function noteText(note) {
    if (!note) { return ""; }
    if (NOTE_KEYS[note]) { return t(NOTE_KEYS[note]); }
    var m = /^(\d+) personal code\(s\) masked$/.exec(note);
    return m ? t("note.masked", m[1]) : note;
  }

  /* ---------- DOM helpers ---------- */
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined && text !== null) { node.textContent = text; }
    return node;
  }
  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }
  function byId(id) { return document.getElementById(id); }

  /* Status chip: colour + symbol + text, never colour alone. */
  function chip(light, by, keyOverride) {
    var key = keyOverride || (light === "green" && by === "human" ? "light.green_human" : "light." + light);
    var node = el("span", "chip " + light);
    var sym = el("span", "sym", SYMBOL[light] || "");
    sym.setAttribute("aria-hidden", "true");
    node.appendChild(sym);
    node.appendChild(document.createTextNode(" " + t(key)));
    return node;
  }

  /* Button that keeps keyboard focus across re-renders (focus key fk). */
  function button(label, fk, onClick, opts) {
    var b = el("button", opts && opts.cls === "primary" ? "btn-primary" : null, label);
    b.type = "button";
    b.setAttribute("data-fk", fk);
    if (opts && opts.label) { b.setAttribute("aria-label", opts.label); }
    if (opts && opts.pressed !== undefined) { b.setAttribute("aria-pressed", String(opts.pressed)); }
    b.addEventListener("click", function () { state.focusKey = fk; onClick(); });
    return b;
  }
  function restoreFocus() {
    if (!state.focusKey) { return; }
    var nodes = document.querySelectorAll("[data-fk]");
    var wanted = state.focusKey;
    // The Next button disappears after the last step: keep the keyboard on the step buttons instead of losing it.
    if (wanted === "nav:next" && !document.querySelector('[data-fk="nav:next"]')) { wanted = "stage:" + state.stage; }
    if (wanted === "apply" && !document.querySelector('[data-fk="apply"]')) { wanted = "reset"; }
    for (var i = 0; i < nodes.length; i += 1) {
      if (nodes[i].getAttribute("data-fk") === wanted) { nodes[i].focus(); break; }
    }
    state.focusKey = null;
  }
  function announce(message) {
    var live = byId("status");
    if (!live || message === state.lastLive) { return; }
    state.lastLive = message;
    live.textContent = message;
  }

  function getJson(url) {
    return fetch(url, { credentials: "same-origin", cache: "no-cache" }).then(function (r) {
      if (!r.ok) { throw new Error(url + " " + r.status); }
      return r.json();
    });
  }

  /* ---------- effective state of every field under the current decisions ---------- */
  function effective(field, recordId) {
    var key = recordId + "|" + field.field;
    if (field.light_before === "green" || field.light_before === "neutral") {
      return { light: field.light_before, value: field.proposed, by: field.proposed_by, open: false };
    }
    var d = state.decisions[key];
    if (d) { return { light: "green", value: d.value, by: "human", origin: d.origin, open: false }; }
    return { light: field.light_before, value: "", by: "", open: true };
  }

  function summarize() {
    var counts = { green: 0, amber: 0, red: 0, neutral: 0 };
    var greenHuman = 0;
    var contrib = { ai: 0, script: 0, human: 0 };
    var aiProposals = 0;
    var aiAccepted = 0;
    var matrix = [];
    var openItems = 0;
    var requiredTotal = 0;
    var requiredFilled = 0;
    state.preset.records.forEach(function (rec) {
      var values = {};
      rec.fields.forEach(function (f) {
        var e = effective(f, rec.record_id);
        counts[e.light] += 1;
        if (e.light === "green" && e.by === "human") { greenHuman += 1; }
        if (e.open) { openItems += 1; }
        if (f.ai) { aiProposals += 1; }
        if (e.by === "human" && e.origin === "ai") { aiAccepted += 1; }
        if (e.light !== "neutral" && contrib[e.by] !== undefined) { contrib[e.by] += 1; }
        if (f.required) {
          requiredTotal += 1;
          if (e.value && e.value.trim()) { requiredFilled += 1; }
        }
        values[f.field] = e.value;
      });
      matrix.push([rec.record_id, values]);
    });
    return { counts: counts, greenHuman: greenHuman, contrib: contrib, aiProposals: aiProposals, aiAccepted: aiAccepted,
             matrix: matrix, open: openItems,
             completeness: requiredTotal ? Math.round(1000 * requiredFilled / requiredTotal) / 10 : 0 };
  }

  /* ---------- canonical JSON and SHA-256 (same canonical form as the Python builder) ---------- */
  function canon(v) {
    if (Array.isArray(v)) { return "[" + v.map(canon).join(",") + "]"; }
    if (v && typeof v === "object") {
      return "{" + Object.keys(v).sort().map(function (k) { return JSON.stringify(k) + ":" + canon(v[k]); }).join(",") + "}";
    }
    return JSON.stringify(v);
  }
  function sha256Hex(text) {
    if (!window.crypto || !window.crypto.subtle) { return Promise.resolve(null); }
    var data = new TextEncoder().encode(text);
    return window.crypto.subtle.digest("SHA-256", data).then(function (buf) {
      return Array.prototype.map.call(new Uint8Array(buf), function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
    });
  }

  /* ---------- static text (data-i18n attributes in index.html) ---------- */
  function applyStatic() {
    document.documentElement.setAttribute("lang", state.lang);
    document.title = t("title");
    // Brand and home icon lead to the main site in the same language; EN/LT live in the footer.
    var home = state.lang === "lt" ? "/lt/" : "/";
    ["brand-link", "back-site"].forEach(function (id) {
      var link = byId(id);
      if (link) { link.setAttribute("href", home); }
    });
    var guide = byId("guide-pdf");
    if (guide) {
      guide.setAttribute("href", state.lang === "lt" ? "/MCC_Evaluator_Guide_LT.pdf" : "/MCC_Evaluator_Guide_EN.pdf");
    }
    var pilot = byId("pilot-link");
    if (pilot) {
      pilot.setAttribute("href", state.lang === "lt" ? "/lt/bandomasis-projektas/" : "/pilot/");
    }
    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i += 1) { nodes[i].textContent = t(nodes[i].getAttribute("data-i18n")); }
    var labels = document.querySelectorAll("[data-i18n-label]");
    for (var j = 0; j < labels.length; j += 1) { labels[j].setAttribute("aria-label", t(labels[j].getAttribute("data-i18n-label"))); }
    var langButtons = document.querySelectorAll("[data-lang]");
    for (var k = 0; k < langButtons.length; k += 1) {
      var on = langButtons[k].getAttribute("data-lang") === state.lang;
      langButtons[k].setAttribute("aria-pressed", String(on));
      if (on) { langButtons[k].setAttribute("aria-current", "page"); }
      else { langButtons[k].removeAttribute("aria-current"); }
    }
  }

  /* ---------- rendering ---------- */
  function renderDatasets() {
    var box = byId("datasets");
    clear(box);
    state.index.presets.forEach(function (p) {
      var pressed = !!state.preset && state.preset.preset_id === p.id;
      box.appendChild(button(tx("preset." + p.id + ".title", p.title), "ds:" + p.id, function () { loadPreset(p); }, { pressed: pressed }));
    });
    if (state.preset) {
      byId("dataset-desc").textContent = tx("preset." + state.preset.preset_id + ".desc", state.preset.description);
    }
  }

  function renderStages() {
    var box = byId("stages");
    clear(box);
    STAGE_IDS.forEach(function (id) {
      box.appendChild(button(t("stage" + id), "stage:" + id, function () { state.stage = id; renderAll(); },
        { pressed: state.stage === id }));
    });
    byId("stage-desc").textContent = t("stage" + state.stage + "_text");
    renderStageNav();
  }

  /* Back / Next through the four steps: one primary button per step, so the page is read in one order. */
  function renderStageNav() {
    var box = byId("stage-nav");
    clear(box);
    if (state.stage > 1) {
      box.appendChild(button(t("nav.back"), "nav:back", function () { state.stage -= 1; renderAll(); }));
    }
    if (state.stage < STAGE_IDS.length) {
      box.appendChild(button(t("nav.next", t("stage" + (state.stage + 1))), "nav:next", function () { state.stage += 1; renderAll(); },
        { cls: "primary" }));
    } else {
      box.appendChild(el("span", "note", t("nav.done")));
    }
  }

  function needsAttention(rec) {
    return rec.fields.some(function (f) {
      if (state.stage < 3) { return false; }
      var e = state.stage >= 4 ? effective(f, rec.record_id) : { light: f.light_before };
      return e.light === "amber" || e.light === "red";
    });
  }

  /* True when a person decided at least one field of the record (only after the HUMAN step). */
  function humanTouched(rec) {
    return state.stage >= 4 && rec.fields.some(function (f) { return effective(f, rec.record_id).by === "human"; });
  }

  /* Record tabs: the id, and a status chip only where there is something to say (needs a person, or settled by one). */
  function renderRecords() {
    var box = byId("reclist");
    clear(box);
    state.preset.records.forEach(function (rec) {
      var attention = needsAttention(rec);
      var settled = !attention && humanTouched(rec);
      var chipText = attention ? t("light.amber") : (settled ? t("light.record_ok") : "");
      var statusText = attention ? t("rec_attention") : t("rec_ok");
      // WCAG 2.5.3 (Label in Name): the accessible name starts with the visible text (id + chip word).
      var b = button(rec.record_id, "rec:" + rec.record_id, function () { state.recordId = rec.record_id; renderAll(); },
        { label: chipText ? t("rec_aria", rec.record_id, statusText, chipText) : rec.record_id });
      if (rec.record_id === state.recordId) { b.setAttribute("aria-current", "true"); }
      if (attention) { b.appendChild(document.createTextNode(" ")); b.appendChild(chip("amber")); }
      if (settled) { b.appendChild(document.createTextNode(" ")); b.appendChild(chip("green", "", "light.record_ok")); }
      box.appendChild(b);
    });
  }

  function fixtureValue(item) {
    var d = item.fixture_decision;
    if (!d) { return null; }
    return d.action === "accept" ? item.proposed : d.value;
  }
  /* Who the reviewer fixture agrees with: the proposal (ai or script) when accepted, otherwise the reviewer's own text. */
  function fixtureOrigin(item) {
    var d = item.fixture_decision;
    return d && d.action === "accept" ? item.proposed_by : "reviewer";
  }
  function fieldLabelById(fieldId) {
    var spec = state.preset.fields.filter(function (f) { return f.id === fieldId; })[0];
    return tx("field." + fieldId, spec ? spec.label : fieldId);
  }
  function queueItem(recordId, fieldId) {
    return state.preset.review_queue.filter(function (i) { return i.record_id === recordId && i.field === fieldId; })[0];
  }
  /* The choices a person has for one open item: the proposals plus what the recorded reviewer typed. */
  function optionsFor(item) {
    var options = item.options.map(function (o) { return { origin: o.origin, value: o.value }; });
    if (!options.length && item.proposed) { options.push({ origin: item.proposed_by, value: item.proposed }); }
    var fv = fixtureValue(item);
    var already = options.some(function (o) { return o.value === fv; });
    if (fv && !already) { options.push({ origin: "reviewer", value: fv }); }
    return options;
  }

  /* HUMAN cell of one field: the settled value with its chip, or the choices when the item is still open. */
  function finalCell(td, f, rec) {
    var e = effective(f, rec.record_id);
    var key = rec.record_id + "|" + f.field;
    var label = fieldLabel(f);
    if (!e.open) {
      td.appendChild(document.createTextNode(shown(f.field, e.value) || "-"));
      var line = el("div");
      line.appendChild(chip(e.light, e.by));
      td.appendChild(line);
      if (e.light !== "neutral") { td.appendChild(el("div", "note", t("decided_by", originLabel(e.by)))); }
      if (state.decisions[key]) {
        var undoRow = el("div", "btnrow");
        undoRow.appendChild(button(t("undo"), "undo:" + key, function () { delete state.decisions[key]; renderAll(); },
          { label: t("undo_aria", rec.record_id, label) }));
        td.appendChild(undoRow);
      }
      return;
    }
    var open = el("div");
    open.appendChild(chip(e.light, e.by));
    td.appendChild(open);
    td.appendChild(el("div", "note", t("reason." + f.reason)));
    var item = queueItem(rec.record_id, f.field);
    if (!item) { return; }
    var row = el("div", "btnrow choices");
    optionsFor(item).forEach(function (o, index) {
      var who = originLabel(o.origin);
      var text = shown(item.field, o.value);
      row.appendChild(button(who + ": " + text, "opt:" + key + ":" + index,
        function () { state.decisions[key] = { value: o.value, origin: o.origin }; renderAll(); },
        { label: t("opt_aria", rec.record_id, label, who, text) }));
    });
    td.appendChild(row);
  }

  /* One record as a short table: the received text and, from step 2, one column that changes with the step. */
  function renderDetail() {
    var box = byId("detail");
    clear(box);
    var rec = state.preset.records.filter(function (r) { return r.record_id === state.recordId; })[0];
    if (!rec) { return; }
    var table = el("table");
    table.appendChild(el("caption", null, t("caption", rec.record_id)));
    var head = el("tr");
    var cols = [t("col.field"), t("col.source")];
    if (state.stage >= 2) { cols.push([null, null, t("col.ai"), t("col.script"), t("col.final")][state.stage]); }
    cols.forEach(function (c) { var th = el("th", null, c); th.scope = "col"; head.appendChild(th); });
    var thead = el("thead"); thead.appendChild(head); table.appendChild(thead);
    var tbody = el("tbody");
    function cell(cls, text, label) {
      var td = el("td", cls, text);
      if (label) { td.setAttribute("data-label", label); }
      return td;
    }
    rec.fields.forEach(function (f) {
      var tr = el("tr");
      var th = el("th", null, fieldLabel(f) + (f.required ? "" : " " + t("optional"))); th.scope = "row"; tr.appendChild(th);
      tr.appendChild(cell("src", f.source || t("empty"), cols[1]));
      if (state.stage === 2) {
        tr.appendChild(cell(null, f.ai ? shown(f.field, f.ai.value) + " (" + t("confidence", f.ai.confidence.toFixed(2)) + ")" : "-", cols[2]));
      } else if (state.stage === 3) {
        var td = cell(null, f.script && f.script.ok ? f.script.value : (f.proposed || "-"), cols[2]);
        if (f.script && f.script.note) { td.appendChild(el("div", "note", noteText(f.script.note))); }
        var st = el("div"); st.appendChild(chip(f.light_before)); td.appendChild(st);
        td.appendChild(el("div", "note", t("reason." + f.reason)));
        tr.appendChild(td);
      } else if (state.stage >= 4) {
        var fin = cell(null, "", cols[2]);
        finalCell(fin, f, rec);
        tr.appendChild(fin);
      }
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    var wrap = el("div", "tablewrap");
    wrap.setAttribute("tabindex", "0");
    wrap.setAttribute("role", "region");
    wrap.setAttribute("aria-label", t("caption", rec.record_id));
    wrap.appendChild(table);
    box.appendChild(wrap);
  }

  /* Bar below the table in the HUMAN step (the last actions before the download): how many values wait, one button to settle them all, one to start over. */
  function renderDecide(sum) {
    var box = byId("decide-bar");
    clear(box);
    box.hidden = state.stage < 4;
    if (state.stage < 4) { return; }
    box.appendChild(el("p", "decide-count", sum.open ? t("decide_left", sum.open) : t("decide_done")));
    var row = el("div", "btnrow");
    if (sum.open) {
      row.appendChild(button(t("apply"), "apply", function () {
        state.preset.review_queue.forEach(function (item) {
          var v = fixtureValue(item);
          if (v) { state.decisions[item.record_id + "|" + item.field] = { value: v, origin: fixtureOrigin(item) }; }
        });
        renderAll();
        // The sealed result sits below the table: bring it into view so the visitor sees the outcome at once.
        var target = byId("h-result");
        if (target && typeof target.scrollIntoView === "function") { target.scrollIntoView({ block: "start" }); }
      }, { cls: "primary" }));
    }
    if (Object.keys(state.decisions).length) {
      row.appendChild(button(t("reset"), "reset", function () { state.decisions = {}; renderAll(); }));
    }
    box.appendChild(row);
    if (sum.open) { box.appendChild(el("p", "note", t("decide_note"))); }
  }

  /* Result block (only after the HUMAN step): the one-line outcome, the passport ID and one download button. */
  function renderResult(sum) {
    var box = byId("result");
    var body = byId("result-body");
    clear(body);
    box.hidden = state.stage < 4;
    resultNodes = null;
    if (state.stage < 4) { return; }
    var certified = sum.open === 0;
    var head = el("p", "result-head " + (certified ? "status-ok" : "status-warn"));
    var sym = el("span", "sym", certified ? SYMBOL.green : "!");
    sym.setAttribute("aria-hidden", "true");
    head.appendChild(sym);
    head.appendChild(document.createTextNode(" " + (certified ? t("result_done") : t("result_open"))));
    body.appendChild(head);
    if (!certified) { return; }
    body.appendChild(el("p", null, t("result_stats", state.preset.records.length, sum.counts.green - sum.greenHuman, sum.greenHuman)));
    var idLine = el("p", "seal mono", t("pp.id") + ": " + t("pp.computing"));
    body.appendChild(idLine);
    resultNodes = { id: idLine };
    var main = state.preset.exports.filter(function (e) { return e.status === "generated"; })[0];
    if (main) {
      var row = el("div", "btnrow");
      var a = el("a", "btn btn-primary", t("download"));
      a.href = main.file;
      a.setAttribute("download", "");
      row.appendChild(a);
      body.appendChild(row);
      body.appendChild(el("p", "note", t("download_file", exportLabel(main))));
    }
  }

  function dlItem(dl, term, value) {
    dl.appendChild(el("dt", null, term));
    dl.appendChild(el("dd", null, value));
  }

  function renderPassport(sum) {
    var box = byId("passport");
    clear(box);
    var p = state.preset.passport;
    var assetName = tx("preset." + state.preset.preset_id + ".title", p.asset);
    var dl = el("dl", "passport");
    dlItem(dl, t("pp.asset"), assetName);
    dlItem(dl, t("pp.format"), t("pp.format_value", p.format, p.format_version));
    if (state.stage < 4) { clear(box); return; }
    var certified = sum.open === 0;
    var statusNode = el("span", certified ? "status-ok" : "status-warn");
    var statusSym = el("span", "sym", certified ? SYMBOL.green : "!");
    statusSym.setAttribute("aria-hidden", "true");
    statusNode.appendChild(statusSym);
    statusNode.appendChild(document.createTextNode(" " + (certified ? t("pp.certified") : t("pp.pending_n", sum.open))));
    dl.appendChild(el("dt", null, t("pp.status")));
    var dd = el("dd"); dd.appendChild(statusNode); dl.appendChild(dd);
    dlItem(dl, t("pp.records"), String(state.preset.records.length));
    dlItem(dl, t("pp.lights"), t("pp.lights_value", sum.counts.green - sum.greenHuman, sum.greenHuman, sum.counts.amber, sum.counts.red, sum.counts.neutral));
    dlItem(dl, t("pp.completeness"), sum.completeness + " %");
    dlItem(dl, t("pp.contrib"), t("pp.contrib_value", sum.contrib.script, sum.contrib.human, sum.aiAccepted));
    if (p.quality) {
      dlItem(dl, t("pp.tier"), t("pp.tier_value", p.quality.average_metadata_tier, p.quality.average_content_tier));
    }
    var idNode = el("dd", null, certified ? t("pp.computing") : t("pp.not_issued"));
    dl.appendChild(el("dt", null, t("pp.id")));
    dl.appendChild(idNode);
    var verify = el("dd", null, "");
    dl.appendChild(el("dt", null, t("pp.integrity")));
    dl.appendChild(verify);
    box.appendChild(dl);
    if (!certified) {
      verify.textContent = t("pp.avail_when");
      announce(t("live.open", sum.open));
      return;
    }
    state.hashToken += 1;
    var token = state.hashToken;
    sha256Hex(canon(sum.matrix)).then(function (hex) {
      if (token !== state.hashToken) { return; }
      if (!hex) {
        idNode.textContent = p.passport_id + " " + t("pp.precomputed");
        if (resultNodes) { resultNodes.id.textContent = t("pp.id") + ": " + p.passport_id + " " + t("pp.precomputed"); }
        verify.textContent = t("pp.no_sha");
        announce(t("live.certified_equal"));
        return;
      }
      idNode.textContent = "MCC-DEMO-" + hex.slice(0, 12).toUpperCase();
      if (resultNodes) { resultNodes.id.textContent = t("pp.id") + ": " + idNode.textContent; }
      var same = hex === p.integrity.content_sha256;
      verify.textContent = same ? t("pp.sha_equal", hex) : t("pp.sha_diff", hex);
      announce(same ? t("live.certified_equal") : t("live.certified_diff"));
    });
  }

  function exportLabel(e) {
    if (e.status !== "generated") { return t("export.roadmap", e.format); }
    var base = e.file.split("/").pop();
    return tx("export." + base, e.label);
  }

  function renderExports() {
    var box = byId("exports");
    clear(box);
    state.preset.exports.forEach(function (e) {
      var li = el("li");
      if (e.status === "generated") {
        var a = el("a", null, exportLabel(e));
        a.href = e.file;
        a.setAttribute("download", "");
        li.appendChild(a);
        li.appendChild(el("span", "note", t("export_meta", e.bytes, e.sha256.slice(0, 16))));
      } else {
        li.appendChild(el("span", null, exportLabel(e)));
        li.appendChild(el("span", "chip neutral", t("roadmap_tag")));
        li.appendChild(el("span", "note", t("export.roadmap_note")));
      }
      box.appendChild(li);
    });
  }

  function renderAll() {
    var sum = summarize();
    byId("disclaimer").removeAttribute("data-i18n");
    byId("disclaimer").textContent = state.lang === "en" ? state.preset.disclaimer : t("disclaimer");
    renderDatasets();
    renderStages();
    renderRecords();
    renderDetail();
    renderDecide(sum);
    renderResult(sum);
    renderPassport(sum);
    renderExports();
    restoreFocus();
  }

  function loadPreset(entry) {
    return getJson("presets/" + entry.file).then(function (preset) {
      state.preset = preset;
      state.decisions = {};
      state.recordId = preset.records.length ? preset.records[0].record_id : null;
      renderAll();
      announce(t("live.dataset", tx("preset." + preset.preset_id + ".title", preset.title)));
    });
  }

  function setLang(lang, userAction) {
    state.lang = I18N[lang] ? lang : "en";
    applyStatic();
    try {
      var url = new URL(window.location.href);
      url.searchParams.set("lang", state.lang);
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (err) { /* history may be unavailable: the switch still works */ }
    if (state.preset) { renderAll(); }
    if (userAction) { state.lastLive = ""; announce(t("live.lang")); }
  }

  function initialLang() {
    var param = new URLSearchParams(window.location.search).get("lang");
    if (param && I18N[param]) { return param; }
    var nav = (navigator.language || "en").toLowerCase();
    return nav.indexOf("lt") === 0 ? "lt" : "en";
  }

  function init() {
    var langButtons = document.querySelectorAll("[data-lang]");
    for (var i = 0; i < langButtons.length; i += 1) {
      (function (btn) {
        btn.addEventListener("click", function () {
          state.focusKey = null;
          setLang(btn.getAttribute("data-lang"), true);
          btn.focus();
        });
      })(langButtons[i]);
    }
    setLang(initialLang(), false);
    getJson("presets/index.json").then(function (idx) {
      state.index = idx;
      return loadPreset(idx.presets[0]);
    }).catch(function (err) {
      byId("disclaimer").removeAttribute("data-i18n");
      byId("disclaimer").textContent = t("load_error", err.message);
    });
  }

  init();
})();
