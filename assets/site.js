/* Fotoportfolio — kleine, afhankelijkheidsvrije scripts.
   - vult het jaartal in de voettekst
   - zet een lijn onder de kop zodra je scrolt
   - lichtbak met pijltjestoetsen, swipe en focusbeheer
   - taallabels komen uit het JSON-blok in de pagina (#ui-taal)
*/
(function () {
  "use strict";

  var ui = {};
  var bron = document.getElementById("ui-taal");
  if (bron) {
    try {
      ui = JSON.parse(bron.textContent);
    } catch (e) {
      ui = {};
    }
  }

  function label(sleutel, terugval) {
    return ui[sleutel] || terugval;
  }

  /* --- jaartal ------------------------------------------------------------ */
  var jaar = String(new Date().getFullYear());
  document.querySelectorAll("[data-jaar]").forEach(function (el) {
    el.textContent = jaar;
  });

  /* --- kop krijgt een rand bij scrollen ----------------------------------- */
  var kop = document.querySelector("[data-kop]");
  if (kop) {
    var zetRand = function () {
      kop.classList.toggle("is-gestroomd", window.scrollY > 8);
    };
    zetRand();
    window.addEventListener("scroll", zetRand, { passive: true });
  }

  /* --- beelden: geen opslaan-menu ---------------------------------------- */
  document.addEventListener("contextmenu", function (e) {
    var doel = e.target;
    if (doel && doel.tagName === "IMG" && doel.closest(".raster, .lichtbak, .held-beeld, .reeks-beeld")) {
      e.preventDefault();
    }
  });

  /* --- lichtbak ----------------------------------------------------------- */
  var links = Array.prototype.slice.call(
    document.querySelectorAll(".raster a[data-vol]")
  );
  if (!links.length) return;

  var pijlVorige =
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>';
  var pijlVolgende =
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>';
  var kruis =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  var bak = document.createElement("div");
  bak.className = "lichtbak";
  bak.setAttribute("role", "dialog");
  bak.setAttribute("aria-modal", "true");
  bak.setAttribute("aria-label", label("sluiten", "Foto"));
  bak.innerHTML =
    '<button class="lichtbak-knop lichtbak-sluiten" type="button" aria-label="' +
    label("sluiten", "Sluiten") +
    '">' +
    kruis +
    "</button>" +
    '<button class="lichtbak-knop lichtbak-vorige" type="button" aria-label="' +
    label("vorige", "Vorige foto") +
    '">' +
    pijlVorige +
    "</button>" +
    '<button class="lichtbak-knop lichtbak-volgende" type="button" aria-label="' +
    label("volgende", "Volgende foto") +
    '">' +
    pijlVolgende +
    "</button>" +
    '<figure><img alt=""><figcaption><span class="lichtbak-bijschrift"></span>' +
    '<a class="lichtbak-gebruik" href="#">' +
    label("gebruik", "Gebruik aanvragen") +
    "</a>" +
    '<span class="lichtbak-teller"></span></figcaption></figure>';
  document.body.appendChild(bak);

  var beeld = bak.querySelector("img");
  var bijschrift = bak.querySelector(".lichtbak-bijschrift");
  var gebruik = bak.querySelector(".lichtbak-gebruik");
  var teller = bak.querySelector(".lichtbak-teller");
  var knopSluiten = bak.querySelector(".lichtbak-sluiten");
  var knopVorige = bak.querySelector(".lichtbak-vorige");
  var knopVolgende = bak.querySelector(".lichtbak-volgende");

  var huidig = -1;
  var vorigeFocus = null;

  function toon(i) {
    huidig = (i + links.length) % links.length;
    var link = links[huidig];
    var alt = link.getAttribute("data-alt") || "";

    beeld.src = link.getAttribute("data-vol");
    beeld.alt = alt;
    beeld.width = link.getAttribute("data-w") || 1600;
    beeld.height = link.getAttribute("data-h") || 1067;
    bijschrift.textContent = alt;

    var email = ui.email || "";
    var reeks = link.getAttribute("data-reeks") || "";
    if (email) {
      var onderwerp = ui.onderwerp || "Gebruik van een foto";
      var bericht = (ui.bericht || "")
        .replace("{alt}", alt)
        .replace("{reeks}", reeks);
      gebruik.href =
        "mailto:" +
        email +
        "?subject=" +
        encodeURIComponent(onderwerp) +
        "&body=" +
        encodeURIComponent(bericht);
      gebruik.hidden = false;
    } else {
      gebruik.hidden = true;
    }

    teller.textContent =
      String(huidig + 1).padStart(2, "0") +
      " / " +
      String(links.length).padStart(2, "0");

    // buren alvast inladen
    [huidig - 1, huidig + 1].forEach(function (n) {
      var buur = links[(n + links.length) % links.length];
      if (!buur) return;
      var img = new Image();
      img.src = buur.getAttribute("data-vol");
    });
  }

  function open(i) {
    vorigeFocus = document.activeElement;
    bak.classList.add("is-open");
    document.body.classList.add("geen-scroll");
    toon(i);
    knopSluiten.focus();
  }

  function sluit() {
    bak.classList.remove("is-open");
    document.body.classList.remove("geen-scroll");
    beeld.removeAttribute("src");
    if (vorigeFocus && typeof vorigeFocus.focus === "function") {
      vorigeFocus.focus();
    }
    vorigeFocus = null;
  }

  links.forEach(function (link, i) {
    link.addEventListener("click", function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      open(i);
    });
  });

  knopSluiten.addEventListener("click", sluit);
  knopVorige.addEventListener("click", function () {
    toon(huidig - 1);
  });
  knopVolgende.addEventListener("click", function () {
    toon(huidig + 1);
  });

  bak.addEventListener("click", function (e) {
    if (e.target === bak) sluit();
  });

  document.addEventListener("keydown", function (e) {
    if (!bak.classList.contains("is-open")) return;

    if (e.key === "Escape") {
      e.preventDefault();
      sluit();
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      toon(huidig - 1);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      toon(huidig + 1);
    } else if (e.key === "Tab") {
      var knoppen = [knopSluiten, knopVorige, knopVolgende];
      var eerste = knoppen[0];
      var laatste = knoppen[knoppen.length - 1];
      if (e.shiftKey && document.activeElement === eerste) {
        e.preventDefault();
        laatste.focus();
      } else if (!e.shiftKey && document.activeElement === laatste) {
        e.preventDefault();
        eerste.focus();
      }
    }
  });

  /* --- swipe op aanraakschermen ------------------------------------------ */
  var startX = null;
  bak.addEventListener(
    "pointerdown",
    function (e) {
      if (e.pointerType === "mouse") return;
      startX = e.clientX;
    },
    { passive: true }
  );
  bak.addEventListener("pointerup", function (e) {
    if (startX === null) return;
    var verschil = e.clientX - startX;
    startX = null;
    if (Math.abs(verschil) < 50) return;
    toon(huidig + (verschil < 0 ? 1 : -1));
  });
})();
