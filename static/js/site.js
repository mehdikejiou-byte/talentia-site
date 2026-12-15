// TALENTIA — menu, sous-menu Formations, barre de recherche
(function () {
  function bascule(bouton, cible, classe) {
    if (!bouton || !cible) return;
    bouton.addEventListener("click", function (e) {
      e.stopPropagation();
      var ouvert = bouton.getAttribute("aria-expanded") === "true";
      bouton.setAttribute("aria-expanded", String(!ouvert));
      cible.classList.toggle(classe, !ouvert);
      if (!ouvert && cible.querySelector("input")) cible.querySelector("input").focus();
    });
  }
  var deroulant = document.querySelector(".deroulant button");
  var sousMenu = document.getElementById("sous-formations");
  bascule(deroulant, sousMenu, "ouvert");
  bascule(document.getElementById("bouton-menu"), document.getElementById("nav"), "ouvert");
  bascule(document.getElementById("bouton-recherche"), document.getElementById("barre-recherche"), "ouverte");

  function fermerSousMenu() {
    if (deroulant && deroulant.getAttribute("aria-expanded") === "true") {
      deroulant.setAttribute("aria-expanded", "false");
      sousMenu.classList.remove("ouvert");
      return true;
    }
    return false;
  }
  document.addEventListener("click", function (e) {
    if (sousMenu && !sousMenu.contains(e.target)) fermerSousMenu();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && fermerSousMenu()) deroulant.focus();
  });

  // Accueil : le centre du rond affiche le nom complet de la bulle survolée
  document.querySelectorAll(".disque").forEach(function (d) {
    var titre = d.querySelector(".centre-titre"), texte = d.querySelector(".centre-texte");
    function montrer(a) { titre.textContent = a.dataset.titre; texte.textContent = a.dataset.nb; }
    function revenir() { titre.textContent = d.dataset.defautTitre; texte.textContent = d.dataset.defautTexte; }
    d.querySelectorAll("li a").forEach(function (a) {
      a.addEventListener("mouseenter", function () { montrer(a); });
      a.addEventListener("focus", function () { montrer(a); });
      a.addEventListener("mouseleave", revenir);
      a.addEventListener("blur", revenir);
    });
  });

  // Accueil, sur téléphone et tablette : toucher un des 3 boutons ouvre une feuille de choix
  var petitEcran = window.matchMedia("(max-width: 1000px), (hover: none)");
  document.querySelectorAll(".entree[data-feuille]").forEach(function (lienEntree) {
    var feuille = document.getElementById(lienEntree.dataset.feuille);
    if (!feuille || typeof feuille.showModal !== "function") return;
    lienEntree.addEventListener("click", function (e) {
      if (!petitEcran.matches) return;
      e.preventDefault();
      feuille.showModal();
    });
    feuille.querySelector(".feuille-fermer").addEventListener("click", function () { feuille.close(); lienEntree.focus(); });
    feuille.addEventListener("click", function (e) { if (e.target === feuille) feuille.close(); });
  });

  // Accueil : la touche Échap referme le rond ouvert au survol ou au clavier (WCAG 1.4.13)
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    document.querySelectorAll(".entree-groupe").forEach(function (g) {
      if (g.matches(":hover") || g.contains(document.activeElement)) g.classList.add("referme");
    });
  });
  document.querySelectorAll(".entree-groupe").forEach(function (g) {
    g.addEventListener("mouseleave", function () { g.classList.remove("referme"); });
    g.addEventListener("focusout", function (e) { if (!g.contains(e.relatedTarget)) g.classList.remove("referme"); });
  });
})();

/* Formulaires : envoi à Formspark en JSON, puis page de remerciement.
   200 = reçu ; 403 = refusé comme spam ; 402 = quota épuisé. */
(function () {
  document.querySelectorAll("form[data-envoi='formspark']").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var bouton = form.querySelector("[type=submit]"), erreur = form.querySelector(".envoi-erreur");
      var texte = bouton.textContent;
      bouton.disabled = true; bouton.textContent = "Envoi en cours…";
      if (erreur) erreur.hidden = true;
      var donnees = {};
      new FormData(form).forEach(function (v, k) { donnees[k] = v; });
      fetch(form.action, { method: "POST", headers: { "Content-Type": "application/json", "Accept": "application/json" }, body: JSON.stringify(donnees) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); location.href = form.dataset.merci; })
        .catch(function () {
          bouton.disabled = false; bouton.textContent = texte;
          if (erreur) { erreur.hidden = false; erreur.focus(); }
        });
    });
  });
})();
