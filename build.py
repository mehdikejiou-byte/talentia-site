#!/usr/bin/env python3
"""Génère le site TALENTIA à partir du tableau des formations.

Source des données, dans cet ordre :
  1. data/sheet/Formations.csv, Listes.csv, Articles.csv (envoyés par le menu du Google Sheet)
  2. sinon data/formations.xlsx

Usage : python3 build.py            → site complet dans dist/
        python3 build.py --apercu   → liens vers index.html (aperçu sans serveur)
        python3 build.py --demo     → interdit l'indexation par Google
"""
import csv, hashlib, json, math, re, shutil, unicodedata
from datetime import date
from collections import Counter
from pathlib import Path

import sys
import openpyxl
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).parent
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8")) if (ROOT / "config.json").exists() else {}
DIST = ROOT / "dist"
APERCU = "--apercu" in sys.argv  # liens vers index.html pour la prévisualisation
DEMO = "--demo" in sys.argv  # version de démonstration : pas d'indexation par Google
SITE = {
    "nom": "TALENTIA",
    "adresse": "7 avenue Jacques Cartier, 77600 Bussy-Saint-Georges",
    "email": "contact@talentia-formation.com",
    "siren": "941 863 169",
    "nda": "11770962877",
    "certificat": "certificat AFNOR Certification n° 2026/117251.1, valable jusqu'au 11 mars 2029",
    "mention_qualiopi": "La certification qualité a été délivrée au titre de la ou des catégories d'actions suivantes : actions de formation",
}


if CONFIG.get("organisme_certificateur"):
    SITE["mention_qualiopi"] += ". Organisme certificateur : " + CONFIG["organisme_certificateur"]


# ---------- outils ----------
def slug(texte):
    t = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def aaaa_mm(valeur):
    """Accepte « 2026-11 », « 2026-11-01 », « 01/11/2026 » ou « 11/2026 » → « 2026-11 »."""
    t = str(valeur or "").strip()
    m = re.match(r"(\d{4})-(\d{1,2})", t)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    m = re.match(r"(?:\d{1,2}/)?(\d{1,2})/(\d{4})", t)
    return f"{m.group(2)}-{int(m.group(1)):02d}" if m else ""


def mois(valeur):
    """« 2026-11 » → « novembre 2026 »"""
    m = re.match(r"(\d{4})-(\d{2})", aaaa_mm(valeur))
    return f"{MOIS[int(m.group(2)) - 1]} {m.group(1)}" if m else str(valeur or "")


def liste(valeur):
    return [x.strip() for x in str(valeur or "").split(";") if x.strip()]


# ---------- données ----------
def lire_tableaux():
    """Renvoie {nom d'onglet: [lignes]} depuis les CSV du Google Sheet, sinon depuis l'Excel."""
    dossier = ROOT / "data" / "sheet"
    if (dossier / "Formations.csv").exists():
        onglets = {}
        for f in dossier.glob("*.csv"):
            with open(f, encoding="utf-8", newline="") as h:
                onglets[f.stem] = [[c if c != "" else None for c in ligne] for ligne in csv.reader(h)]
        print("Données : Google Sheet (data/sheet/*.csv)")
        return onglets
    wb = openpyxl.load_workbook(ROOT / "data" / "formations.xlsx", read_only=True)
    print("Données : data/formations.xlsx")
    return {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets}


def dates_de_mise_a_jour(formations):
    """Date de dernière mise à jour automatique : quand le contenu d'une fiche change,
    sa date passe au mois en cours. Mémorisé dans data/dates.json (versionné)."""
    fichier = ROOT / "data" / "dates.json"
    memo = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    ce_mois = date.today().strftime("%Y-%m")
    for f in formations:
        norm = lambda v: [str(x) for x in v] if isinstance(v, list) else ("" if v is None else str(v).strip())
        empreinte = hashlib.sha1(json.dumps({k: norm(f[k]) for k in sorted(f) if k not in ("date_maj", "slug", "url")},
                                            ensure_ascii=False).encode()).hexdigest()
        connu = memo.get(f["code"])
        if connu and connu["empreinte"] == empreinte:
            f["date_maj"] = connu["date"]
        else:
            # Première fois : on garde la date du tableau si elle existe
            f["date_maj"] = (aaaa_mm(f.get("date_maj")) or ce_mois) if not connu else ce_mois
            memo[f["code"]] = {"empreinte": empreinte, "date": f["date_maj"]}
    fichier.write_text(json.dumps(memo, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def charger():
    tableaux = lire_tableaux()
    lignes = [l for l in tableaux["Formations"] if any(l)]
    entetes = [str(h).strip() for h in lignes[0]]
    formations = []
    for ligne in lignes[1:]:
        f = dict(zip(entetes, ligne))
        if not f.get("code") or str(f.get("publiee", "")).strip().lower() != "oui":
            continue
        for col in ("champs", "etablissements", "metiers", "thematiques", "duree_filtre", "champs_exclus"):
            f[col] = liste(f.get(col))
        f["code"] = str(f["code"]).strip()
        f["slug"] = slug(f["code"])
        f["url"] = f"/formations/{f['slug']}/"
        formations.append(f)
    dates_de_mise_a_jour(formations)
    lignes_listes = tableaux["Listes"]

    champs, etabs, metiers, themes = [], [], [], []
    # L'onglet Listes contient 4 tableaux côte à côte, séparés par une colonne vide :
    # champs (champ, presentation), établissements (sigle, nom_developpe, champ, presentation), métiers, thématiques.
    entetes = [str(h).strip() if h else "" for h in lignes_listes[0]]
    blocs, courant = [], []
    for i, h in enumerate(entetes + [""]):
        if h:
            courant.append(i)
        elif courant:
            blocs.append(courant); courant = []
    def tableau(bloc):
        noms = [entetes[i] for i in bloc]
        for r in lignes_listes[1:]:
            r = list(r) + [None] * (len(entetes) - len(r))
            v = {n: (str(r[i]).strip() if r[i] is not None else "") for n, i in zip(noms, bloc)}
            if v[noms[0]] and v[noms[0]] != "TOUS":
                yield v
    b_champs, b_etabs, b_metiers, b_themes = blocs[:4]
    for v in tableau(b_champs):
        champs.append({"nom": v["champ"], "presentation": v.get("presentation", ""), "slug": slug(v["champ"])})
    for v in tableau(b_etabs):
        etabs.append({"sigle": v["sigle"], "nom": v.get("nom_developpe") or v["sigle"], "champ": v["champ"],
                      "presentation": v.get("presentation", ""), "slug": slug(v["sigle"])})
    for v in tableau(b_metiers):
        metiers.append({"nom": v["metier"], "slug": slug(v["metier"])})
    for v in tableau(b_themes):
        themes.append({"nom": v["thematique"], "slug": slug(v["thematique"])})

    for c in champs:
        c["url"] = f"/{c['slug']}/"
        c["formations"] = [f for f in formations if dans_champ(f, c["nom"])]
        c["nb"] = len(c["formations"])
    return formations, champs, etabs, metiers, themes, tableaux.get("Articles")


def dans_champ(f, champ):
    return (champ in f["champs"] or "TOUS" in f["champs"]) and champ not in f["champs_exclus"]


def formations_etab(formations, e):
    return [f for f in formations if e["sigle"] in f["etablissements"]
            or ("TOUS" in f["etablissements"] and dans_champ(f, e["champ"]))]


def formations_metier(formations, m):
    return [f for f in formations if m["nom"] in f["metiers"] or "Tous métiers" in f["metiers"]]


# Raccourcis affichés en rond au survol des 3 entrées de l'accueil : (libellé court, nom exact dans l'Excel)
RACCOURCIS_ETABS = ["MECS", "IME", "MAS", "ESAT", "EHPAD", "CHRS", "CADA", "CSAPA"]
RACCOURCIS_METIERS = [("Surveillant de nuit", "Surveillant de nuit"), ("Maître de maison", "Maître et maîtresse de maison"),
                      ("Éducateur spécialisé", "Éducateur spécialisé"), ("Moniteur éducateur", "Moniteur éducateur"),
                      ("Aide-soignant", "Aide-soignant"), ("Psychologue", "Psychologue"),
                      ("Chef de service", "Chef de service"), ("Directeur", "Directeur")]
RACCOURCIS_THEMES = [("Bientraitance", "Bientraitance et prévention de la maltraitance"),
                     ("Violence et crise", "Violence, crise et sécurité"),
                     ("Écrits pro.", "Écrits professionnels et transmissions"),
                     ("Projet personnalisé", "Projet personnalisé et parcours"),
                     ("Droits des personnes", "Droit des personnes et cadre juridique"),
                     ("Posture pro.", "Posture professionnelle et qualité de vie au travail"),
                     ("Management", "Management, pilotage et ressources humaines"),
                     ("Numérique et IA", "Numérique et intelligence artificielle")]
RAYON = 168  # px, rayon du cercle sur lequel sont posées les bulles


def en_cercle(items):
    """Ajoute à chaque raccourci sa position (x, y) sur le cercle, en partant du haut."""
    n = len(items)
    for i, it in enumerate(items):
        angle = -math.pi / 2 + 2 * math.pi * i / n
        it["x"] = round(RAYON * math.cos(angle))
        it["y"] = round(RAYON * math.sin(angle))
        it["i"] = i
    return items


def raccourcis(formations, champs, etabs, metiers, themes):
    slug_champ = {c["nom"]: c["slug"] for c in champs}
    par_sigle = {e["sigle"]: e for e in etabs}
    par_nom = {m["nom"]: m for m in metiers}
    themes_ok = {t["nom"]: t for t in themes}
    r = {"etabs": [], "metiers": [], "themes": []}
    for sigle in RACCOURCIS_ETABS:
        e = par_sigle[sigle]
        r["etabs"].append({"label": sigle, "titre": e["nom"], "nb": len(formations_etab(formations, e)),
                           "url": f"/{slug_champ[e['champ']]}/{e['slug']}/"})
    for court, nom in RACCOURCIS_METIERS:
        m = par_nom[nom]
        r["metiers"].append({"label": court, "titre": nom, "nb": len(formations_metier(formations, m)),
                             "url": f"/metiers/{m['slug']}/"})
    for court, nom in RACCOURCIS_THEMES:
        t = themes_ok[nom]
        r["themes"].append({"label": court, "titre": nom, "nb": sum(1 for f in formations if nom in f["thematiques"]),
                            "url": f"/catalogue/", "requete": f"?theme={t['slug']}"})
    return {k: en_cercle(v) for k, v in r.items()}


def programme(texte):
    """« ## Séquence » puis « - point » → [{titre, points}]"""
    blocs = []
    for ligne in str(texte or "").split("\n"):
        ligne = ligne.strip()
        if ligne.startswith("##"):
            blocs.append({"titre": ligne.lstrip("# ").strip(), "points": []})
        elif ligne.startswith("-"):
            if not blocs:
                blocs.append({"titre": "", "points": []})
            blocs[-1]["points"].append(ligne.lstrip("- ").strip())
    return blocs


def proches(f, formations, n=3):
    """Formations proches : même thématique d'abord, puis mêmes métiers, en restant dans un champ commun."""
    def score(g):
        if g is f:
            return -1
        commun = set(g["champs_noms"]) & set(f["champs_noms"])
        if not commun:
            return -1
        return 3 * len(set(g["thematiques"]) & set(f["thematiques"])) + len(set(g["metiers"]) & set(f["metiers"])) \
            + (1 if g["niveau"] == f["niveau"] else 0)
    tri = sorted(formations, key=lambda g: -score(g))
    return [g for g in tri if score(g) > 0][:n]


def index_recherche(formations, champs, etabs, metiers, themes):
    """Données compactes pour la recherche et les filtres du catalogue (une entrée par formation)."""
    return {
        "formations": [{
            "c": f["code"], "t": f["intitule"], "a": f["accroche"] or "",
            "p": " ".join(b["titre"] + " " + " ".join(b["points"]) for b in f["programme_blocs"]),
            "ch": f["champs_noms"], "e": f["etablissements"], "m": f["metiers"], "th": f["thematiques"],
            "n": f["niveau"], "d": f["duree_filtre"],
        } for f in formations],
        "champs": [{"nom": c["nom"], "slug": c["slug"]} for c in champs],
        "etabs": [{"sigle": e["sigle"], "nom": e["nom"], "champ": e["champ"], "slug": e["slug"]} for e in etabs],
        "metiers": [{"nom": m["nom"], "slug": m["slug"]} for m in metiers if m["nom"] not in METIERS_GENERIQUES],
        "themes": [{"nom": t["nom"], "slug": t["slug"]} for t in themes],
    }


METIERS_GENERIQUES = {"Tous métiers", "Équipe éducative et sociale"}

def texte_vers_html(corps):
    """Mise en forme simple : « ## » titre, « - » liste, **gras**, paragraphes séparés par un retour à la ligne."""
    from markupsafe import Markup, escape
    def en_ligne(t):
        return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", str(escape(t)))
    html, en_liste = [], False
    for ligne in str(corps or "").strip().splitlines():
        ligne = ligne.strip()
        if ligne.startswith("- "):
            if not en_liste:
                html.append("<ul>"); en_liste = True
            html.append(f"<li>{en_ligne(ligne[2:])}</li>")
            continue
        if en_liste:
            html.append("</ul>"); en_liste = False
        if ligne.startswith("## "):
            html.append(f"<h2>{en_ligne(ligne[3:])}</h2>")
        elif ligne:
            html.append(f"<p>{en_ligne(ligne)}</p>")
    if en_liste:
        html.append("</ul>")
    return Markup("\n".join(html))


def charger_articles(par_code, lignes_articles):
    """Onglet « Articles » du tableau (colonnes : publie, slug, titre, date, resume, formations, statut, texte),
    sinon fichiers data/articles/*.md."""
    bruts = []
    if lignes_articles and len([l for l in lignes_articles if any(l)]) > 1:
        lignes = [l for l in lignes_articles if any(l)]
        entetes = [str(h).strip() for h in lignes[0]]
        for l in lignes[1:]:
            a = {k: (v if v is not None else "") for k, v in zip(entetes, l)}
            if str(a.get("publie", "")).strip().lower() == "oui" and a.get("titre"):
                a["slug"] = a.get("slug") or slug(a["titre"])
                bruts.append(a)
    else:
        for fichier in sorted((ROOT / "data" / "articles").glob("*.md")):
            tete, corps = fichier.read_text(encoding="utf-8").split("\n---\n", 1)
            a = dict(l.split(": ", 1) for l in tete.strip().splitlines())
            a["slug"], a["texte"] = fichier.stem, corps
            bruts.append(a)
    articles = []
    for a in bruts:
        a["slug"] = slug(a["slug"])
        a["date"] = aaaa_mm(a.get("date"))
        a["url"] = f"/ressources/{a['slug']}/"
        a["formations"] = [par_code[c.strip()] for c in str(a.get("formations") or "").split(",") if c.strip() in par_code]
        a["html"] = texte_vers_html(a.get("texte"))
        articles.append(a)
    return sorted(articles, key=lambda a: a["date"], reverse=True)


PAGES_A_VENIR = {}


# ---------- génération ----------
def ecrire(env, gabarit, chemin, **ctx):
    """Écrit une page. Les liens sont relatifs (le site marche aussi bien en ligne
    qu'en aperçu) ; en mode APERCU, ils pointent vers index.html explicitement."""
    profondeur = len([p for p in chemin.split("/") if p])
    racine = "../" * profondeur

    def lien(cible):
        rel = racine + cible.lstrip("/")
        if APERCU and (rel == "" or rel.endswith("/")):
            rel += "index.html"
        return rel or "./"

    sortie = DIST / chemin.lstrip("/") / "index.html"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    html = env.get_template(gabarit).render(site=SITE, chemin=chemin, lien=lien, racine=racine, demo=DEMO, **ctx)
    sortie.write_text(html, encoding="utf-8")


def main():
    formations, champs, etabs, metiers, themes, lignes_articles = charger()
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "static", DIST)

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]))
    env.filters["mois"] = mois
    if CONFIG.get("domaine"):
        (DIST / "CNAME").write_text(CONFIG["domaine"].strip() + "\n", encoding="utf-8")
    commun = dict(config=CONFIG, champs=champs, nb_formations=len(formations), nb_etabs=len(etabs), nb_metiers=len(metiers), nb_themes=len(themes))

    vedettes = [f for f in formations if str(f.get("mise_en_avant", "")).lower() == "oui"][:4]
    ecrire(env, "accueil.html", "/", vedettes=vedettes, raccourcis=raccourcis(formations, champs, etabs, metiers, themes), **commun)

    slug_champ = {c["nom"]: c["slug"] for c in champs}
    champ_par_nom = {c["nom"]: c for c in champs}
    for e in etabs:
        e["url"] = f"/{slug_champ[e['champ']]}/{e['slug']}/"
        e["formations"] = formations_etab(formations, e)
    for m in metiers:
        m["url"] = f"/metiers/{m['slug']}/"
        m["formations"] = formations_metier(formations, m)
    for c in champs:
        c["etabs"] = [e for e in etabs if e["champ"] == c["nom"]]
    etab_par_sigle = {e["sigle"]: e for e in etabs}
    metier_par_nom = {m["nom"]: m for m in metiers}

    # Fiches formation
    for f in formations:
        f["objectifs_liste"] = [l.strip() for l in str(f.get("objectifs") or "").split("\n") if l.strip()]
        f["programme_blocs"] = programme(f.get("programme"))
        f["champs_noms"] = [c["nom"] for c in champs if dans_champ(f, c["nom"])]
        f["etabs_liens"] = [etab_par_sigle[x] for x in f["etablissements"] if x in etab_par_sigle]
        f["metiers_liens"] = [metier_par_nom[x] for x in f["metiers"] if x in metier_par_nom and x not in METIERS_GENERIQUES]
        f["plus_de_2_jours"] = "3 jours" in f["duree_filtre"]
    for f in formations:
        f["proches"] = proches(f, formations)
        ecrire(env, "fiche.html", f["url"], f=f, **commun)

    # Pages champ, établissement, métier
    ecrire(env, "champs.html", "/champs-d-intervention/", **commun)
    for c in champs:
        ecrire(env, "liste.html", c["url"], page={"type": "champ", "titre": c["nom"], "surtitre": "Champ d'intervention",
               "texte": c["presentation"], "formations": c["formations"], "etabs": c["etabs"]}, **commun)
    for e in etabs:
        c = champ_par_nom[e["champ"]]
        ecrire(env, "liste.html", e["url"], page={"type": "etab", "titre": e["sigle"], "nom": e["nom"], "surtitre": e["champ"],
               "texte": e.get("presentation"),
               "champ": c, "formations": e["formations"], "voisins": [x for x in c["etabs"] if x is not e]}, **commun)
    ecrire(env, "metiers.html", "/metiers/", metiers=metiers, **commun)
    for m in metiers:
        ecrire(env, "liste.html", m["url"], page={"type": "metier", "titre": m["nom"], "surtitre": "Formations par métier",
               "formations": m["formations"]}, **commun)

    # Catalogue
    ecrire(env, "catalogue.html", "/catalogue/", formations=formations, etabs=etabs, metiers=metiers, themes=themes,
           index_recherche=index_recherche(formations, champs, etabs, metiers, themes), **commun)

    # Fiches PDF (une par formation + export complet daté)
    if "--sans-pdf" not in sys.argv:
        import pdf
        export = pdf.generer(formations, SITE, mois, DIST / "pdf")
        print(f"PDF : {len(formations)} fiches + export {export}")

    # Sur mesure, ressources, confirmation d'envoi
    ecrire(env, "sur_mesure.html", "/sur-mesure/", **commun)
    ecrire(env, "qui_sommes_nous.html", "/qui-sommes-nous/", **commun)
    ecrire(env, "devis.html", "/demander-un-devis/", formations=formations,
           codes_formations={f["code"]: f["intitule"] for f in formations}, **commun)
    # Pages d'engagement horodatées : la date est fixée dans config.json › dates_pages (à changer à chaque modification)
    dates_pages = CONFIG.get("dates_pages", {})
    ecrire(env, "engagements.html", "/engagements-qualite/", maj_engagements=dates_pages.get("engagements", "2026-12"), **commun)
    ecrire(env, "declaration_accessibilite.html", "/declaration-accessibilite/",
           date_controle=CONFIG.get("date_controle_accessibilite", "11 décembre 2026"), **commun)
    # Textes légaux fournis par TALENTIA (document « Textes du site », déc. 2026)
    ecrire(env, "confidentialite.html", "/confidentialite/", maj_legal=dates_pages.get("confidentialite", "2026-12"), **commun)
    ecrire(env, "mentions_legales.html", "/mentions-legales/", maj_legal=dates_pages.get("mentions_legales", "2026-12"), **commun)
    ecrire(env, "conditions_generales.html", "/conditions-generales/", maj_legal=dates_pages.get("conditions_generales", "2026-12"), **commun)
    ecrire(env, "reclamations.html", "/reclamations/", formations=formations, maj_legal=dates_pages.get("reclamations", "2026-12"), **commun)
    ecrire(env, "accessibilite_handicap.html", "/accessibilite-handicap/", maj_legal=dates_pages.get("accessibilite_handicap", "2026-12"), **commun)
    ecrire(env, "prevention_violences.html", "/prevention-violences/", maj_legal=dates_pages.get("prevention_violences", "2026-12"), **commun)
    ecrire(env, "merci.html", "/merci/", **commun)
    articles = charger_articles({f["code"]: f for f in formations}, lignes_articles)
    ecrire(env, "ressources.html", "/ressources/", articles=articles, **commun)
    for a in articles:
        ecrire(env, "article.html", a["url"], a=a, autres=[x for x in articles if x is not a], **commun)

    # Pages pas encore rédigées : page provisoire, pour qu'aucun lien ne soit cassé
    for chemin, titre in PAGES_A_VENIR.items():
        ecrire(env, "bientot.html", chemin, titre=titre, **commun)

    if DEMO:
        (DIST / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    print(f"{len(formations)} formations · {len(champs)} champs · {len(etabs)} établissements · {len(metiers)} métiers")
    print(f"Site écrit dans {DIST}")


if __name__ == "__main__":
    main()
