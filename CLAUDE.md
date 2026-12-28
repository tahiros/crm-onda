# CRM commercial aéroportuaire, maquette fonctionnelle

Maquette du lot 2 (CRM) d'une consultation « SI Support » d'un gestionnaire d'aéroports : gestion des concessionnaires,
conventions, déclarations de chiffre d'affaires, portail externe. Toutes les données sont fictives.
La maquette sert à montrer les parcours ; elle ne doit pas être jointe à un dossier d'appel d'offres.

## Lancer et tester

```bash
python3 serveur.py                    # mode démonstration : http://localhost:8080, choix d'un profil
python3 serveur.py --securise         # identifiant + mot de passe ; mots de passe provisoires dans data/
python3 serveur.py --reset            # repart du jeu de données d'origine (mode démonstration)
python3 -m unittest discover -s tests # 265 tests : sécurité, contrôle d'accès de chaque action, pilotage, parcours métier
python3 tests/parcours_v1.py          # parcours métier d'origine, par l'API (CRM_URL=http://localhost:8090)
node tests/ui/captures.mjs  http://localhost:8090 /tmp/captures        # parcourt tous les écrans, bureau et téléphone
node tests/ui/blocs.mjs http://localhost:8090 "ecran=texte attendu,…"  # blocs chargés après coup : pas d'erreur, contenu présent
node tests/ui/parcours_v3.mjs http://localhost:8090   # puis parcours_v4.mjs, parcours_v5.mjs, parcours_v6.mjs (hors ligne compris) et parcours_carte.mjs, chacun sur une base neuve
node tests/ui/formulaires.mjs http://localhost:8090 u6 recenser && node tests/ui/formulaires.mjs http://localhost:8090 u6 0:400   # remplit et valide chaque formulaire de chaque écran (base jetable) ; tout refus hors de refus_attendus.txt est un échec
TITRES=1 node tests/ui/exploration.mjs http://localhost:8090 u6 "$(cat tests/ui/ecrans_exploration.txt)"   # déclenche chaque commande de chaque écran (base jetable, CRM_DEBUG=1) ; relire les lignes TITRE
node tests/ui/parcours_2fa.mjs http://localhost:8091 <mot de passe initial>   # connexion en deux temps, serveur en mode sécurisé
node tests/ui/accessibilite.mjs http://localhost:8090 u6 390 "$(cat tests/ui/ecrans_accessibilite.txt)"   # noms, contrastes, cibles tactiles
node tests/ui/parcours_v2.mjs http://localhost:8090 http://localhost:8091 <mot de passe initial>
```

Noms non définis et clés en double dans l'interface (hors dépendances du projet) : `npx eslint@8 --no-eslintrc --env browser,es2023,serviceworker --parser-options ecmaVersion:2023,sourceType:module --rule 'no-undef: error' --rule 'no-dupe-keys: error' static/js static/sw.js --ignore-pattern qrcode.js`.

Variables : `PORT`, `CRM_DATA` (dossier de la base), `CRM_MODE=securise`, `CRM_MDP_INITIAL` (tests), `CRM_HOTES` (noms d'hôte
acceptés en plus de localhost), `CRM_ECOUTE` (adresse d'écoute, mode sécurisé seulement), `CRM_HTTPS=1` (cookie `Secure`).
Les tests d'interface demandent Node, Playwright et Chrome ; lancer d'abord un serveur sur une base vide (`CRM_DATA=/tmp/x`).

## Architecture

- **Python 3.9+, aucune dépendance.** Ne pas en ajouter sans raison forte : l'utilisateur lance la maquette d'un double-clic.
- `serveur.py` : HTTP, habilitations (`ROLES`, `OBJ`, `PROTEGES`), vue filtrée par profil (`vue`), actions métier (`@action`), interfaces simulées, export Excel.
- `securite.py` : mots de passe (scrypt), sessions (jeton haché), verrouillage, en-têtes HTTP. Tables `auth` et `sessions`, jamais renvoyées par `/api/etat`.
- `pilotage.py` : calculs du pilotage des concessions. **Fonctions pures**, testées sans serveur.
- **Version 3** : `extensions.py` s'installe dans `serveur` et porte les points d'accroche (`@avant`, `@apres`, `CONFIG`, `ESSAIS`, `NOUVEAUX`, `LECTURES`, `PUBLICS`). Un module par lot : `actions_v3.py` (relation, paramétrage maîtrisé), `actions_v3b.py` (développement commercial), `actions_v3c.py` (exploitation), `actions_v3d.py` (marketing, performance), `actions_v3e.py` (portail, sécurité, transverse ; installé en dernier, ses filtres de vue et de droits coiffent les autres). `calculs.py` : fonctions pures de la version 3. `semis_v3.py` : jeu de données complémentaire.
- Un nouveau type d'enregistrement se déclare dans `NOUVEAUX` : il est alors fermé à `POST` et `PATCH /api/rec` et ne s'écrit que par ses actions. Toute règle réglable se déclare dans `CONFIG` avec son essai à blanc dans `ESSAIS` : elle ne change que par le circuit proposition, essai, validation par un tiers, déploiement.
- Côté interface, la version 3 ajoute des blocs aux écrans existants par `BLOCS[route]` (`v3.js`) et des écrans dans `v3*.js`. **Chaque commande (`A['xx-yy']`) porte un nom unique dans toute l'interface** : une seconde définition masque la première sans erreur (`tests/test_interface_statique.py` le vérifie). **Ne jamais passer une donnée nommée `a` à `btn()`** : elle masquerait l'action (le composant lève une erreur).
- `actions_v3f.py` et `static/js/v3fin.js` (clôture) : circuits de validation (`etapes_de`, `decider_etape`, posés par-dessus `statut_offre`, `statut_convention`, `decider_penalite`, `traiter_maj`), statuts ajoutés, bibliothèque de modèles (le type `modeles` est fermé à `PATCH`), synthèse par rôle, reprise des conventions et garanties, états standard (`etat_standard`, un calcul par état dans `CALCULS`), export PDF (`pdf`, sans bibliothèque), habitudes d'achat. `actions_v3f.installer()` passe juste avant celui du lot 5.
- Carte du réseau (écran A9) : `cartographie.py` (fonctions pures : périodes comparées à l'an passé, occupation en surface, fiche d'aéroport, fiche de concessionnaire), `actions_v3g.py` (quatre actions de lecture, dont l'export GeoJSON soumis à `controler_export`), `static/js/v3carte.js` (trois niveaux : `#/carte`, `#/carte/CMN`, `#/carte/CMN/C003`). L'écran C4 reste la carte des espaces.
- Hors ligne : `static/sw.js` garde la coque (réseau d'abord, copie locale en secours, jamais les données de l'API). `static/js/horsligne.js` chiffre la trousse et la file des saisies (AES-GCM, clé dérivée du code par PBKDF2, en mémoire seulement) et affiche la coque sans serveur. `synchroniser` traite chaque saisie dans son propre point de reprise SQLite et la reconnaît à sa clé.
- `donnees.py` : jeu de données fictif, recalé sur la date du jour. Le générateur est déterministe : ne pas ajouter de tirage aléatoire au milieu, cela décale toutes les données et casse les parcours de test.
- `static/js/` : interface sans framework. `noyau.js` (état `S`, actions `A`, composants), un module par rubrique, `pilotage.js` pour l'écran A5.
- Base : SQLite, table `rec(type, id, json)`. Toute écriture passe par `Ctx.ecrit`, qui journalise dans `audit`.

## Règles métier à respecter

- **L'ERP est maître** des contrats, des tarifs, du calcul définitif des redevances et de la facturation. Le CRM simule et suit.
- **COSMOS est la source des ventes.** Le CRM contrôle les remontées (`pilotage.qualite_ventes`) et gère le circuit de validation des déclarations.
- Le concessionnaire ne voit que ses propres données, et jamais la valeur COSMOS : toute nouvelle donnée doit être filtrée dans `vue`.
- Les plis d'une consultation restent scellés jusqu'à l'ouverture, y compris pour l'administrateur.
- Une modification sensible passe par une action métier, pas par `PATCH /api/rec` (voir `PROTEGES`).

## Conventions

- Code, libellés et commentaires en français. Interface : phrases courtes, pas de jargon, montants en MAD.
- Chaque fonction ajoutée arrive avec ses tests. Un écran ajouté doit passer `tests/ui/captures.mjs` sans erreur ni débordement à 390 px.
- Le style du code d'origine est dense (plusieurs instructions par ligne). Le garder dans les fichiers existants, écrire plus aéré dans les nouveaux modules.
- `x.exige(t, op)` et `x.peut(t, op)` prennent un **type d'enregistrement**, converti en domaine de droits par `OBJ` (`ventes` donne `performance`, `opps` donne `ventes`). Chaque action commence par `interne(x)` puis un `x.exige` : `tests/test_v3_securite.py` appelle toutes les actions depuis le portail et depuis un profil en lecture seule.
- Mettre à jour `static/exigences.json` par `outils/couverture_v3.py` (statut, écran et note de chaque exigence traitée en version 3), puis régénérer `BACKLOG.md` par `outils/backlog.py`. Rester honnête sur les statuts : « Fonctionnel » veut dire utilisable de bout en bout.

## Avant de livrer

Règle posée par l'utilisateur : ne rien livrer avant d'avoir vérifié que tout fonctionne et que la demande est couverte à 100 %. Reprendre la demande point par point, lancer les tests du serveur et les contrôles d'interface ci-dessus, regarder les écrans touchés (bureau et 390 px), puis seulement annoncer la livraison. Dire clairement ce qui n'a pas pu être vérifié.

## Où reprendre

`BACKLOG.md` liste les exigences non couvertes, les partielles par domaine, les pratiques de référence à prévoir et la dette technique.
