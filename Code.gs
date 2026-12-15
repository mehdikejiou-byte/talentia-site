/** @OnlyCurrentDoc */
/**
 * TALENTIA : menu du Google Sheet qui vérifie le tableau et met le site à jour.
 *
 * Installation (une seule fois, par MantiQ) :
 *   1. Dans le Google Sheet : Extensions › Apps Script, coller ce fichier, enregistrer.
 *   2. Recharger le tableau : un menu « TALENTIA » apparaît.
 *   3. TALENTIA › Configurer la connexion au site : saisir le dépôt GitHub (ex. mantiq/talentia-site)
 *      et le jeton GitHub. Ils sont stockés dans les propriétés du script, jamais dans le tableau.
 */

var OBLIGATOIRES = ['code', 'intitule', 'accroche', 'public_vise', 'prerequis', 'duree', 'duree_filtre', 'tarif',
  'conditions_tarifaires', 'modalites', 'delais_acces', 'financement', 'reconnaissance', 'objectifs', 'programme',
  'methodes', 'evaluation', 'accessibilite', 'type', 'niveau', 'champs', 'publiee'];
// Colonne de l'onglet Listes où se trouvent les valeurs autorisées (repérée par son titre)
var A_VERIFIER_DANS_LISTES = { champs: 'champ', champs_exclus: 'champ', etablissements: 'sigle', metiers: 'metier', thematiques: 'thematique' };
var DUREES = ['Demi-journée', '1 jour', '2 jours', '3 jours'];
var ROUGE = '#F8D7D3';

function onOpen() {
  SpreadsheetApp.getUi().createMenu('TALENTIA')
    .addItem('Mettre à jour le site', 'mettreAJourLeSite')
    .addItem('Vérifier le tableau', 'verifierEtAfficher')
    .addSeparator()
    .addItem('Configurer la connexion au site', 'configurer')
    .addToUi();
}

function verifierEtAfficher() {
  var erreurs = verifier();
  var ui = SpreadsheetApp.getUi();
  if (!erreurs.length) ui.alert('Tableau vérifié', 'Aucune erreur. Le site peut être mis à jour.', ui.ButtonSet.OK);
  else ui.alert('Points à corriger', resume(erreurs), ui.ButtonSet.OK);
}

function mettreAJourLeSite() {
  var ui = SpreadsheetApp.getUi();
  var erreurs = verifier();
  if (erreurs.length) {
    ui.alert('Mise à jour impossible', 'Corrigez d\'abord les cases en rouge :\n\n' + resume(erreurs), ui.ButtonSet.OK);
    return;
  }
  var props = PropertiesService.getScriptProperties();
  var depot = props.getProperty('GITHUB_REPO'), jeton = props.getProperty('GITHUB_TOKEN');
  if (!depot || !jeton) {
    ui.alert('Connexion non configurée', 'Menu TALENTIA › Configurer la connexion au site.', ui.ButtonSet.OK);
    return;
  }
  try {
    var envoyes = [];
    ['Formations', 'Listes', 'Articles'].forEach(function (nom) {
      var feuille = SpreadsheetApp.getActive().getSheetByName(nom);
      if (feuille && envoyerOnglet(depot, jeton, nom, enCsv(feuille.getDataRange().getDisplayValues()))) envoyes.push(nom);
    });
    appelGithub(depot, jeton, 'post', '/dispatches', { event_type: 'mise-a-jour' });
    ui.alert('Mise à jour lancée',
      (envoyes.length ? 'Modifications envoyées : ' + envoyes.join(', ') + '.\n' : 'Aucune modification détectée, le site est reconstruit quand même.\n') +
      'Le site sera à jour dans 2 à 3 minutes (fiches, PDF, catalogue et export daté).', ui.ButtonSet.OK);
  } catch (e) {
    ui.alert('La mise à jour n\'a pas pu être lancée', String(e.message || e).slice(0, 400) + '\n\nContactez MantiQ.', ui.ButtonSet.OK);
  }
}

/** Envoie un onglet dans le dépôt (data/sheet/<nom>.csv) s'il a changé. Chaque envoi est une version datée. */
function envoyerOnglet(depot, jeton, nom, csv) {
  var chemin = '/contents/data/sheet/' + nom + '.csv';
  var contenu = Utilities.base64Encode(csv, Utilities.Charset.UTF_8);
  var actuel = appelGithub(depot, jeton, 'get', chemin, null, true);
  if (actuel && actuel.content && actuel.content.replace(/\s/g, '') === contenu) return false;
  var corps = { message: 'Onglet ' + nom + ' modifié par ' + (Session.getActiveUser().getEmail() || 'TALENTIA'), content: contenu };
  if (actuel && actuel.sha) corps.sha = actuel.sha;
  appelGithub(depot, jeton, 'put', chemin, corps);
  return true;
}

function appelGithub(depot, jeton, methode, chemin, corps, absentAccepte) {
  var options = { method: methode, muteHttpExceptions: true,
    headers: { Authorization: 'Bearer ' + jeton, Accept: 'application/vnd.github+json' } };
  if (corps) { options.contentType = 'application/json'; options.payload = JSON.stringify(corps); }
  var r = UrlFetchApp.fetch('https://api.github.com/repos/' + depot + chemin, options);
  var code = r.getResponseCode();
  if (code === 404 && absentAccepte) return null;
  if (code >= 300) throw new Error('GitHub a répondu ' + code + ' : ' + r.getContentText().slice(0, 200));
  return r.getContentText() ? JSON.parse(r.getContentText()) : {};
}

function enCsv(lignes) {
  return lignes.map(function (l) {
    return l.map(function (v) {
      v = String(v);
      return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
    }).join(',');
  }).join('\n') + '\n';
}

function configurer() {
  var ui = SpreadsheetApp.getUi();
  var props = PropertiesService.getScriptProperties();
  var depot = ui.prompt('Dépôt GitHub du site', 'Format : compte/depot (ex. mantiq/talentia-site)', ui.ButtonSet.OK_CANCEL);
  if (depot.getSelectedButton() !== ui.Button.OK) return;
  var jeton = ui.prompt('Jeton GitHub', 'Jeton à accès limité à ce dépôt (droit « Contents : lecture et écriture »).', ui.ButtonSet.OK_CANCEL);
  if (jeton.getSelectedButton() !== ui.Button.OK) return;
  props.setProperty('GITHUB_REPO', depot.getResponseText().trim());
  props.setProperty('GITHUB_TOKEN', jeton.getResponseText().trim());
  ui.alert('Connexion enregistrée.');
}

/** Vérifie les onglets Formations et Articles ; colore en rouge les cases fautives. Renvoie la liste des erreurs. */
function verifier() {
  var classeur = SpreadsheetApp.getActive();
  var erreurs = [];

  // Valeurs autorisées (onglet Listes)
  var listes = classeur.getSheetByName('Listes').getDataRange().getDisplayValues();
  var autorise = {};
  Object.keys(A_VERIFIER_DANS_LISTES).forEach(function (col) {
    var i = listes[0].map(function (h) { return String(h).trim(); }).indexOf(A_VERIFIER_DANS_LISTES[col]), vals = { 'TOUS': true };
    if (i < 0) throw new Error('Onglet Listes : colonne « ' + A_VERIFIER_DANS_LISTES[col] + ' » introuvable');
    for (var r = 1; r < listes.length; r++) if (listes[r][i]) vals[listes[r][i].trim()] = true;
    autorise[col] = vals;
  });

  // Formations
  var feuille = classeur.getSheetByName('Formations');
  var plage = feuille.getDataRange();
  var donnees = plage.getDisplayValues();
  var entetes = donnees[0].map(function (h) { return String(h).trim(); });
  var fonds = plage.getBackgrounds();
  for (var r = 1; r < donnees.length; r++) for (var c = 0; c < entetes.length; c++) if (fonds[r][c] === ROUGE) fonds[r][c] = null;

  var col = function (nom) { return entetes.indexOf(nom); };
  var codes = {};
  for (var r = 1; r < donnees.length; r++) {
    var ligne = donnees[r];
    if (ligne.join('').trim() === '') continue;
    var code = ligne[col('code')].trim();
    var publiee = (ligne[col('publiee')] || '').trim().toLowerCase();
    var signaler = function (nomCol, message) {
      var c = col(nomCol);
      if (c >= 0) fonds[r][c] = ROUGE;
      erreurs.push('Ligne ' + (r + 1) + (code ? ' (' + code + ')' : '') + ' : ' + message);
    };
    if (!code) signaler('code', 'code manquant');
    else if (codes[code]) signaler('code', 'code déjà utilisé ligne ' + codes[code]);
    else codes[code] = r + 1;
    if (publiee !== 'oui' && publiee !== 'non') signaler('publiee', 'publiee doit valoir « oui » ou « non »');
    if (publiee !== 'oui') continue;
    OBLIGATOIRES.forEach(function (nom) {
      if (col(nom) >= 0 && !String(ligne[col(nom)]).trim()) signaler(nom, nom + ' est vide');
    });
    Object.keys(autorise).forEach(function (nom) {
      if (col(nom) < 0) return;
      String(ligne[col(nom)]).split(';').map(function (v) { return v.trim(); }).filter(String).forEach(function (v) {
        if (!autorise[nom][v]) signaler(nom, '« ' + v + ' » n\'existe pas dans l\'onglet Listes (' + nom + ')');
      });
    });
    String(ligne[col('duree_filtre')]).split(';').map(function (v) { return v.trim(); }).filter(String).forEach(function (v) {
      if (DUREES.indexOf(v) < 0) signaler('duree_filtre', 'durée « ' + v + ' » inconnue (Demi-journée, 1 jour, 2 jours ou 3 jours)');
    });
    if (['Équipes', 'Encadrement'].indexOf(ligne[col('niveau')].trim()) < 0) signaler('niveau', 'niveau doit valoir « Équipes » ou « Encadrement »');
    if (['Spécifique', 'Socle commun'].indexOf(ligne[col('type')].trim()) < 0) signaler('type', 'type doit valoir « Spécifique » ou « Socle commun »');
  }
  plage.setBackgrounds(fonds);

  // Articles
  var art = classeur.getSheetByName('Articles');
  if (art) {
    var a = art.getDataRange().getDisplayValues(), ea = a[0];
    for (var r = 1; r < a.length; r++) {
      if (a[r].join('').trim() === '' || a[r][ea.indexOf('publie')].trim().toLowerCase() !== 'oui') continue;
      ['titre', 'date', 'resume', 'texte'].forEach(function (nom) {
        if (!a[r][ea.indexOf(nom)].trim()) erreurs.push('Article ligne ' + (r + 1) + ' : ' + nom + ' est vide');
      });
      if (!/^(\d{4}-\d{1,2}|(\d{1,2}\/)?\d{1,2}\/\d{4})/.test(a[r][ea.indexOf('date')])) erreurs.push('Article ligne ' + (r + 1) + ' : date au format AAAA-MM');
    }
  }
  return erreurs;
}

function resume(erreurs) {
  var texte = erreurs.slice(0, 12).join('\n');
  if (erreurs.length > 12) texte += '\n… et ' + (erreurs.length - 12) + ' autres.';
  return texte;
}

