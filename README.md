# Site TALENTIA

Site statique généré à partir d'un tableau (Google Sheet), hébergé gratuitement sur GitHub Pages.
Le client modifie ses formations et ses articles dans le tableau, puis clique sur **TALENTIA › Mettre à jour le site**.

## Comment ça marche

```
Google Sheet ──(menu « Mettre à jour le site »)──> GitHub : data/sheet/*.csv (une version datée par envoi)
                                                    │
                                                    └─> GitHub Actions : python build.py ──> GitHub Pages
```

- `build.py` : fabrique toutes les pages (fiches, catalogue, champs, établissements, métiers, articles).
- `pdf.py` : fabrique un PDF par fiche et l'export complet daté (`/pdf/talentia-fiches-AAAA-MM-JJ.pdf`).
- `data/sheet/*.csv` : copie du tableau envoyée par le menu. **L'historique Git de ces fichiers est l'historique des versions des fiches** (exigence Qualiopi).
- `data/dates.json` : date de dernière mise à jour de chaque fiche, calculée automatiquement.
- `data/formations.xlsx` et `data/articles/*.md` : données de départ, utilisées tant que le tableau n'a jamais été envoyé.
- `apps-script/Code.gs` : le menu TALENTIA du Google Sheet (vérification + envoi).
- `config.json` : domaine, adresse du site, clé du formulaire.

## Mise en place (une seule fois)

### 1. GitHub
1. Créer un dépôt **public** (ex. `talentia-site`). Sur l'offre gratuite, GitHub Pages ne fonctionne qu'avec un dépôt public. Le contenu est de toute façon public, puisque c'est le site.
2. Envoyer tous les fichiers de ce dossier dans le dépôt (glisser-déposer dans GitHub, ou `git push`).
3. **Settings › Pages › Build and deployment › Source : GitHub Actions.**
4. **Actions** : vérifier que le workflow « Mettre à jour le site » s'est lancé et a réussi. Le site est en ligne à l'adresse indiquée dans Settings › Pages.

### 2. Jeton pour le tableau
1. GitHub › Settings (du compte) › Developer settings › Personal access tokens › **Fine-grained tokens** › Generate new token.
2. Repository access : **Only select repositories** › le dépôt du site.
3. Permissions › Repository permissions › **Contents : Read and write**. Rien d'autre.
4. Durée : la plus longue proposée. **Noter la date d'expiration** et le renouveler avant (sinon le menu affichera une erreur 401).

### 3. Google Sheet (sur le compte Google du client)
1. Google Drive › Nouveau › Importer le fichier `TALENTIA_tableau_site.xlsx`, puis l'ouvrir avec Google Sheets (Fichier › Enregistrer au format Google Sheets).
2. Vérifier que les colonnes `date_maj` (Formations) et `date` (Articles) sont au format **Texte brut** (Format › Nombre › Texte brut).
3. Extensions › Apps Script › coller le contenu de `apps-script/Code.gs` › Enregistrer.
4. Recharger le tableau : le menu **TALENTIA** apparaît. Au premier usage, Google demande d'autoriser le script.
5. TALENTIA › Configurer la connexion au site : saisir `compte/talentia-site` puis le jeton.
6. TALENTIA › Mettre à jour le site : le premier envoi crée `data/sheet/` dans le dépôt.
7. Partager le tableau avec le client en **éditeur** si tu l'as créé sur ton compte.

### 4. Formulaires (Formspark)
Les formulaires (devis, sur mesure, réclamation) sont envoyés à Formspark (Trampoline Software SRL, Belgique ; données et envoi des e-mails chez AWS en Irlande), qui transmet chaque message à contact@talentia-formation.com.
1. Compte Formspark au nom de TALENTIA, un formulaire « Site TALENTIA », notifications vers contact@talentia-formation.com.
2. Spam protection › Challenge : **None** (pas de reCAPTCHA, hCaptcha ni Turnstile : ce sont des services hors UE). Le champ piège `_honeypot` suffit.
3. Copier l'identifiant du formulaire (la fin de l'adresse `https://submit-form.com/…`) dans `config.json` › `formspark_id`.
4. Sans `formspark_id`, les formulaires utilisent Netlify Forms (utile uniquement pour la démo sur Netlify).

### 5. Nom de domaine
1. `config.json` › `domaine` : `talentia-formation.com` (le fichier CNAME est créé automatiquement).
2. Chez le registraire du domaine, faire pointer le domaine vers GitHub Pages (enregistrements A vers les adresses IP de GitHub Pages, et `www` en CNAME vers `compte.github.io`), comme pour les sites mbarbier-paysagiste.com et eh-paysagiste.com.
3. Settings › Pages › Custom domain, puis cocher **Enforce HTTPS** une fois le certificat prêt.

## Travailler en local

```
pip install -r requirements.txt
python3 build.py --apercu     # site dans dist/, ouvrir dist/index.html
python3 build.py --sans-pdf   # plus rapide, sans regénérer les PDF
```

## Retrouver une ancienne version d'une fiche (audit)

Dans GitHub, ouvrir `data/sheet/Formations.csv` › **History** : chaque envoi du tableau y figure avec sa date et l'adresse de la personne qui l'a fait. Les PDF d'export datés sont aussi régénérés à chaque mise à jour.
