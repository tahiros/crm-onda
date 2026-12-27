# CRM commercial aéroportuaire, maquette fonctionnelle

Maquette du lot 2 (CRM) d'une consultation « SI Support » d'un gestionnaire d'aéroports : gestion des concessionnaires,
conventions, déclarations de chiffre d'affaires, portail externe. Toutes les données sont fictives.
La maquette sert à montrer les parcours ; elle ne doit pas être jointe à un dossier d'appel d'offres.

## Lancer et tester

```bash
python3 serveur.py                    # mode démonstration : http://localhost:8080, choix d'un profil
python3 serveur.py --securise         # identifiant + mot de passe ; mots de passe provisoires dans data/
python3 serveur.py --reset            # repart du jeu de données d'origine (mode démonstration)
python3 -m unittest discover -s tests # 52 tests : sécurité, pilotage, parcours métier de bout en bout
node tests/ui/captures.mjs  http://localhost:8090 /tmp/captures        # parcourt tous les écrans, bureau et téléphone
node tests/ui/parcours_v2.mjs http://localhost:8090 http://localhost:8091 <mot de passe initial>
```

Variables : `PORT`, `CRM_DATA` (dossier de la base), `CRM_MODE=securise`, `CRM_MDP_INITIAL` (tests), `CRM_HOTES` (noms d'hôte
acceptés en plus de localhost), `CRM_ECOUTE` (adresse d'écoute, mode sécurisé seulement), `CRM_HTTPS=1` (cookie `Secure`).
Les tests d'interface demandent Node, Playwright et Chrome ; lancer d'abord un serveur sur une base vide (`CRM_DATA=/tmp/x`).

## Architecture

- **Python 3.9+, aucune dépendance.** Ne pas en ajouter sans raison forte : l'utilisateur lance la maquette d'un double-clic.
- `serveur.py` : HTTP, habilitations (`ROLES`, `OBJ`, `PROTEGES`), vue filtrée par profil (`vue`), actions métier (`@action`), interfaces simulées, export Excel.
- `securite.py` : mots de passe (scrypt), sessions (jeton haché), verrouillage, en-têtes HTTP. Tables `auth` et `sessions`, jamais renvoyées par `/api/etat`.
- `pilotage.py` : calculs du pilotage des concessions. **Fonctions pures**, testées sans serveur.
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
- Mettre à jour `static/exigences.json` par `outils/maj_couverture.py`, puis régénérer `BACKLOG.md` par `outils/backlog.py`. Rester honnête sur les statuts : « Fonctionnel » veut dire utilisable de bout en bout.

## Où reprendre

`BACKLOG.md` liste les exigences non couvertes, les partielles par domaine, les pratiques de référence à prévoir et la dette technique.
