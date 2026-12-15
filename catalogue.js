// TALENTIA — catalogue : filtres combinables, recherche tolérante, état dans l'adresse
(function () {
  var D = JSON.parse(document.getElementById("donnees-catalogue").textContent);
  var F = D.formations;
  var cartes = Array.prototype.slice.call(document.querySelectorAll("#cartes .carte-f"));
  var PAS = 24;
  var visibles = PAS;

  // ---------- outils ----------
  function norm(t) {
    return String(t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[’']/g, " ");
  }
  function mots(t) { return norm(t).split(/[^a-z0-9]+/).filter(Boolean); }
  var VIDES = { "de": 1, "des": 1, "du": 1, "la": 1, "le": 1, "les": 1, "et": 1, "en": 1, "a": 1, "au": 1, "aux": 1, "l": 1, "d": 1, "pour": 1, "un": 1, "une": 1, "sur": 1 };
  function distance(a, b) { // Damerau-Levenshtein : une inversion de lettres compte pour une faute
    var m = a.length, n = b.length, d = [], i, j;
    for (i = 0; i <= m; i++) d[i] = [i];
    for (j = 0; j <= n; j++) d[0][j] = j;
    for (i = 1; i <= m; i++) for (j = 1; j <= n; j++) {
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
    }
    return d[m][n];
  }
  function motCorrespond(mot, terme) {
    if (mot.indexOf(terme) === 0) return true;
    if (terme.length >= 5) {
      var debut = mot.slice(0, terme.length);
      return distance(debut, terme) <= (terme.length >= 8 ? 2 : 1);
    }
    return false;
  }

  var parSlug = { champ: {}, etab: {}, metier: {}, theme: {} };
  D.champs.forEach(function (c) { parSlug.champ[c.slug] = c.nom; });
  D.etabs.forEach(function (e) { parSlug.etab[e.slug] = e; });
  D.metiers.forEach(function (m) { parSlug.metier[m.slug] = m.nom; });
  D.themes.forEach(function (t) { parSlug.theme[t.slug] = t.nom; });

  // Sigles ↔ forme développée (MECS ↔ maison d'enfants à caractère social)
  var sigles = {};
  D.etabs.forEach(function (e) { if (e.sigle !== e.nom) sigles[norm(e.sigle)] = e.nom; });

  // Texte indexé par formation, avec un poids par champ
  var etabNom = {};
  D.etabs.forEach(function (e) { etabNom[e.sigle] = e.sigle + " " + e.nom; });
  var index = F.map(function (f) {
    return {
      titre: mots(f.c + " " + f.t),
      accroche: mots(f.a),
      reste: mots(f.p + " " + f.m.join(" ") + " " + f.th.join(" ") + " " + f.e.map(function (s) { return etabNom[s] || s; }).join(" "))
    };
  });

  function termesRecherche(q) {
    // « maison d'enfants à caractère social » est ramené au sigle « mecs », pour trouver les mêmes formations
    var n = " " + mots(q).join(" ") + " ";
    Object.keys(sigles).forEach(function (s) {
      var dev = " " + mots(sigles[s]).join(" ") + " ";
      if (dev.length > 8 && n.indexOf(dev) >= 0) n = n.replace(dev, " " + s + " ");
    });
    return { stricts: mots(n).filter(function (m) { return !VIDES[m] && m.length > 1; }) };
  }
  function score(i, termes, souple) {
    var s = 0, trouves = 0;
    termes.stricts.forEach(function (t) {
      var p = 0;
      if (index[i].titre.some(function (m) { return motCorrespond(m, t); })) p = 3;
      else if (index[i].accroche.some(function (m) { return motCorrespond(m, t); })) p = 2;
      else if (index[i].reste.some(function (m) { return motCorrespond(m, t); })) p = 1;
      if (p) trouves++;
      s += p;
    });
    if (!souple && trouves < termes.stricts.length) return 0;
    return s;
  }

  // ---------- état ----------
  var etat = lireAdresse();
  function lireAdresse() {
    var p = new URLSearchParams(location.search);
    function plusieurs(cle) { return (p.get(cle) || "").split(",").filter(Boolean); }
    return { q: p.get("q") || "", champ: p.get("champ") || "", etab: plusieurs("etab"), metier: plusieurs("metier"),
             theme: plusieurs("theme"), public: p.get("public") || "", duree: plusieurs("duree") };
  }
  function ecrireAdresse() {
    var p = new URLSearchParams();
    if (etat.q) p.set("q", etat.q);
    if (etat.champ) p.set("champ", etat.champ);
    ["etab", "metier", "theme", "duree"].forEach(function (k) { if (etat[k].length) p.set(k, etat[k].join(",")); });
    if (etat.public) p.set("public", etat.public);
    var qs = p.toString();
    try { history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "")); } catch (e) {}
  }

  var DUREES = [["demi-journee", "Demi-journée"], ["1-jour", "1 jour"], ["2-jours", "2 jours"], ["3-jours", "3 jours"]];
  var PUBLICS = [["equipes", "Équipes"], ["encadrement", "Encadrement"]];

  function correspond(f, sauf) {
    if (sauf !== "champ" && etat.champ && f.ch.indexOf(parSlug.champ[etat.champ]) < 0) return false;
    if (sauf !== "etab" && etat.etab.length && !etat.etab.some(function (s) {
      var e = parSlug.etab[s]; return e && (f.e.indexOf(e.sigle) >= 0 || (f.e.indexOf("TOUS") >= 0 && f.ch.indexOf(e.champ) >= 0));
    })) return false;
    if (sauf !== "metier" && etat.metier.length && !etat.metier.some(function (s) {
      return f.m.indexOf(parSlug.metier[s]) >= 0 || f.m.indexOf("Tous métiers") >= 0;
    })) return false;
    if (sauf !== "theme" && etat.theme.length && !etat.theme.some(function (s) { return f.th.indexOf(parSlug.theme[s]) >= 0; })) return false;
    if (sauf !== "public" && etat.public && f.n !== (etat.public === "equipes" ? "Équipes" : "Encadrement")) return false;
    if (sauf !== "duree" && etat.duree.length && !etat.duree.some(function (s) {
      var lib = DUREES.filter(function (d) { return d[0] === s; })[0]; return lib && f.d.indexOf(lib[1]) >= 0;
    })) return false;
    return true;
  }

  // ---------- filtres ----------
  var contenu = document.getElementById("filtres-contenu");
  function el(tag, attrs, texte) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (texte != null) n.textContent = texte;
    return n;
  }
  function groupe(titre, cle, options, unique, limite) {
    var fs = el("fieldset"); fs.appendChild(el("legend", {}, titre));
    var avecAutre = limite && options.length > limite;
    options.forEach(function (o, k) {
      var coche = unique ? etat[cle] === o.v : etat[cle].indexOf(o.v) >= 0;
      var lab = el("label", { "class": "opt" + (avecAutre && k >= limite && !coche ? " en-plus" : "") + (o.nb === 0 && !coche ? " nul" : "") });
      var inp = el("input", { type: unique ? "radio" : "checkbox", name: cle, value: o.v });
      inp.checked = coche;
      inp.addEventListener("change", function () {
        if (unique) { etat[cle] = etat[cle] === o.v ? "" : o.v; if (cle === "champ") etat.etab = []; }
        else if (inp.checked) etat[cle].push(o.v);
        else etat[cle] = etat[cle].filter(function (x) { return x !== o.v; });
        visibles = PAS; appliquer();
      });
      if (unique) inp.addEventListener("click", function () { if (etat[cle] === o.v && inp.checked && inp.dataset.etait === "1") { etat[cle] = ""; if (cle === "champ") etat.etab = []; visibles = PAS; appliquer(); } inp.dataset.etait = inp.checked ? "1" : ""; });
      if (unique) inp.dataset.etait = coche ? "1" : "";
      lab.appendChild(inp);
      lab.appendChild(el("span", { "class": "opt-nom" }, o.l));
      lab.appendChild(el("span", { "class": "n" }, String(o.nb)));
      fs.appendChild(lab);
    });
    if (avecAutre) {
      var b = el("button", { type: "button", "class": "voir-plus" }, "Voir les " + (options.length - limite) + " autres");
      b.addEventListener("click", function () { fs.classList.add("deplie"); b.remove(); });
      fs.appendChild(b);
    }
    return fs;
  }
  function compter(sauf, test) {
    var n = 0; F.forEach(function (f, i) { if (filtreTexte[i] && correspond(f, sauf) && test(f)) n++; }); return n;
  }
  function dessinerFiltres() {
    contenu.textContent = "";
    contenu.appendChild(groupe("Champ d'intervention", "champ", D.champs.map(function (c) {
      return { v: c.slug, l: c.nom, nb: compter("champ", function (f) { return f.ch.indexOf(c.nom) >= 0; }) };
    }), true, 6));
    if (etat.champ) {
      var nomChamp = parSlug.champ[etat.champ];
      contenu.appendChild(groupe("Type d'établissement", "etab", D.etabs.filter(function (e) { return e.champ === nomChamp; }).map(function (e) {
        return { v: e.slug, l: e.sigle, nb: compter("etab", function (f) { return f.e.indexOf(e.sigle) >= 0 || f.e.indexOf("TOUS") >= 0; }) };
      }), false, 8));
    } else {
      var fs = el("fieldset"); fs.appendChild(el("legend", {}, "Type d'établissement"));
      fs.appendChild(el("p", { "class": "aide" }, "Choisissez d'abord un champ d'intervention."));
      contenu.appendChild(fs);
    }
    contenu.appendChild(groupe("Public", "public", PUBLICS.map(function (p) {
      return { v: p[0], l: p[1] === "Encadrement" ? "Encadrement et direction" : p[1], nb: compter("public", function (f) { return f.n === p[1]; }) };
    }), true));
    contenu.appendChild(groupe("Métier", "metier", D.metiers.map(function (m) {
      return { v: m.slug, l: m.nom, nb: compter("metier", function (f) { return f.m.indexOf(m.nom) >= 0 || f.m.indexOf("Tous métiers") >= 0; }) };
    }).sort(function (a, b) { return b.nb - a.nb; }), false, 6));
    contenu.appendChild(groupe("Thématique", "theme", D.themes.map(function (t) {
      return { v: t.slug, l: t.nom, nb: compter("theme", function (f) { return f.th.indexOf(t.nom) >= 0; }) };
    }).sort(function (a, b) { return b.nb - a.nb; }), false, 6));
    contenu.appendChild(groupe("Durée", "duree", DUREES.map(function (d) {
      return { v: d[0], l: d[1], nb: compter("duree", function (f) { return f.d.indexOf(d[1]) >= 0; }) };
    }).filter(function (o) { return o.nb > 0 || etat.duree.indexOf(o.v) >= 0; }), false));
  }

  // ---------- résultats ----------
  var filtreTexte = F.map(function () { return true; });
  var champQ = document.getElementById("q");
  champQ.value = etat.q;

  function appliquer() {
    var termes = etat.q.trim() ? termesRecherche(etat.q) : null;
    var scores = F.map(function (f, i) { return termes && termes.stricts.length ? score(i, termes, false) : 1; });
    filtreTexte = scores.map(function (s) { return s > 0; });
    var ordre = F.map(function (f, i) { return i; }).filter(function (i) { return filtreTexte[i] && correspond(F[i]); });
    if (termes && termes.stricts.length) ordre.sort(function (a, b) { return scores[b] - scores[a]; });

    var aucun = document.getElementById("aucun");
    if (!ordre.length) { // jamais de page vide : les plus proches
      var souples = F.map(function (f, i) { return termes ? score(i, termes, true) : 0; });
      ordre = F.map(function (f, i) { return i; }).filter(function (i) { return souples[i] > 0 && correspond(F[i]); })
        .sort(function (a, b) { return souples[b] - souples[a]; }).slice(0, 6);
      if (!ordre.length) ordre = F.map(function (f, i) { return i; }).filter(function (i) { return correspond(F[i]); }).slice(0, 6);
      aucun.hidden = false;
    } else aucun.hidden = true;

    var conteneur = document.getElementById("cartes");
    cartes.forEach(function (c) { c.hidden = true; });
    ordre.forEach(function (i, rang) { var c = cartes[i]; conteneur.appendChild(c); c.hidden = rang >= visibles; });
    var plus = document.getElementById("plus");
    plus.hidden = ordre.length <= visibles;
    plus.textContent = "Afficher plus de formations (" + (ordre.length - Math.min(visibles, ordre.length)) + " restantes)";

    var compte = document.getElementById("compte");
    compte.textContent = "";
    var nb = aucun.hidden ? ordre.length : 0;
    compte.appendChild(el("strong", {}, String(nb)));
    compte.appendChild(document.createTextNode(nb > 1 ? " formations" : " formation"));

    dessinerFiltres();
    dessinerActifs();
    ecrireAdresse();
  }

  function dessinerActifs() {
    var zone = document.getElementById("actifs"); zone.textContent = "";
    var liste = [];
    if (etat.q) liste.push(["q", null, "« " + etat.q + " »"]);
    if (etat.champ) liste.push(["champ", null, parSlug.champ[etat.champ]]);
    etat.etab.forEach(function (s) { liste.push(["etab", s, (parSlug.etab[s] || {}).sigle]); });
    if (etat.public) liste.push(["public", null, etat.public === "equipes" ? "Équipes" : "Encadrement"]);
    etat.metier.forEach(function (s) { liste.push(["metier", s, parSlug.metier[s]]); });
    etat.theme.forEach(function (s) { liste.push(["theme", s, parSlug.theme[s]]); });
    etat.duree.forEach(function (s) { liste.push(["duree", s, (DUREES.filter(function (d) { return d[0] === s; })[0] || [])[1]]); });
    liste.forEach(function (a) {
      var b = el("button", { type: "button", "class": "actif", "aria-label": "Retirer le filtre " + a[2] });
      b.appendChild(el("span", {}, a[2])); b.appendChild(el("span", { "aria-hidden": "true" }, "×"));
      b.addEventListener("click", function () {
        if (a[1] === null) { etat[a[0]] = ""; if (a[0] === "champ") etat.etab = []; if (a[0] === "q") champQ.value = ""; }
        else etat[a[0]] = etat[a[0]].filter(function (x) { return x !== a[1]; });
        visibles = PAS; appliquer();
      });
      zone.appendChild(b);
    });
    if (liste.length > 1) {
      var tout = el("button", { type: "button", "class": "effacer" }, "Tout effacer");
      tout.addEventListener("click", function () { etat = { q: "", champ: "", etab: [], metier: [], theme: [], public: "", duree: [] }; champQ.value = ""; visibles = PAS; appliquer(); });
      zone.appendChild(tout);
    }
    var nbActifs = liste.filter(function (a) { return a[0] !== "q"; }).length;
    document.getElementById("nb-filtres-actifs").textContent = nbActifs ? "(" + nbActifs + ")" : "";
  }

  // ---------- événements ----------
  document.getElementById("form-recherche").addEventListener("submit", function (e) {
    e.preventDefault(); etat.q = champQ.value.trim(); visibles = PAS; appliquer();
  });
  var minuteur;
  champQ.addEventListener("input", function () {
    clearTimeout(minuteur);
    minuteur = setTimeout(function () { etat.q = champQ.value.trim(); visibles = PAS; appliquer(); }, 250);
  });
  document.getElementById("plus").addEventListener("click", function () { visibles += PAS; appliquer(); });

  var panneau = document.getElementById("filtres"), ouvrir = document.getElementById("ouvrir-filtres");
  function basculerFiltres(ouvert) {
    panneau.classList.toggle("ouvert", ouvert); ouvrir.setAttribute("aria-expanded", String(ouvert));
    document.body.classList.toggle("sans-defilement", ouvert);
  }
  ouvrir.addEventListener("click", function () { basculerFiltres(true); });
  document.getElementById("fermer-filtres").addEventListener("click", function () { basculerFiltres(false); ouvrir.focus(); });
  document.getElementById("voir-resultats").addEventListener("click", function () { basculerFiltres(false); document.getElementById("compte").scrollIntoView(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && panneau.classList.contains("ouvert")) basculerFiltres(false); });

  appliquer();
})();
