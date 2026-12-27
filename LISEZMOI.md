# CRM commercial, maquette fonctionnelle

Maquette construite à partir des exigences fonctionnelles du lot 2 (CRM). Sociétés, personnes, montants et trafic sont inventés.

## Démarrer

Il faut Python 3.9 ou plus récent. Rien d'autre à installer.

- **Windows** : double-cliquez sur `Demarrer_Windows.bat`. Si Python manque, installez-le depuis python.org en cochant « Add Python to PATH ».
- **Mac** : ouvrez le Terminal, tapez `cd ` (avec un espace), glissez le dossier dans la fenêtre, validez, puis tapez `python3 serveur.py`.
- **Linux** : `python3 serveur.py`

Le navigateur s'ouvre sur http://localhost:8080. Si ce port est pris, le terminal affiche l'adresse retenue. Pour arrêter : Ctrl + C.

## Deux modes

- **Démonstration** (par défaut) : on entre en choisissant un profil, sans mot de passe. Le serveur n'accepte que cet ordinateur.
- **Sécurisé** : `python3 serveur.py --securise`. Connexion par e-mail et mot de passe. Au premier démarrage, un mot de passe provisoire par utilisateur est écrit dans `data/mots_de_passe_initiaux.txt` ; chacun doit le changer à sa première connexion. Cinq essais infructueux suspendent l'accès quinze minutes. Les sessions expirent après trente minutes sans activité et se ferment à distance (bouton à votre nom, puis « Mon accès » ; l'administrateur le fait pour tous dans F4, Habilitations).

## Parcours de démonstration

1. **Déclaration de CA** : entrez avec Imane Lahlou (portail), déclarez novembre avec un montant trop bas. Passez à Hind Raji, écran D2 : l'écart avec COSMOS est ouvert. Demandez une correction ou validez, puis suivez la facture dans F3 (profil administrateur).
2. **Attribution d'un espace** : avec Rachid Alaoui, écran C5, essayez d'ouvrir les plis de la consultation de Marrakech avant l'heure. Attribuez ensuite celle de Casablanca et préparez la convention.
3. **Rejet de l'ERP** : avec Meryem Saadi, écran F3, rejouez le flux F01 rejeté. Ajoutez un ICE de 15 chiffres au compte Bissara Kitchen, puis rejouez.
4. **Carte** : écran C4, un aéroport, puis un espace.
5. **Simulation du CA** : écran A2, onglet Simulation du CA.
6. **Visite sans réseau** : écran F2.
7. **Couverture** : l'écran F5 liste les exigences une par une.
8. **Pilotage des concessions** (écran A5) : échéancier des conventions et lancement d'une consultation, conventions au minimum garanti, dépense par passager par aéroport, plan d'audit, prévisions à trois mois, référentiel des bonnes pratiques.
9. **Qualité des ventes** (A5, onglet Qualité des ventes) : avec Hind Raji, traitez une anomalie. Rejetez une remontée : la vente est mise à l'écart. Corrigez-la ensuite : elle revient, avec la trace de l'ancienne valeur.

Changez de profil avec le bouton qui porte votre nom, en haut à droite.

## Limites

- En mode démonstration, aucun mot de passe : on choisit un profil, et le serveur n'accepte que les connexions de cet ordinateur. Le mode sécurisé ajoute les mots de passe, mais le serveur parle HTTP : pour l'ouvrir au réseau, placez-le derrière un frontal HTTPS. Dans tous les cas, n'y mettez pas de données réelles.
- Pas de double authentification ni de raccordement à un annuaire d'entreprise.
- L'ERP, COSMOS et les e-mails sont simulés. Aucun message ne part.
- Les plans d'aérogare sont schématiques.
- Les synthèses et brouillons sont assemblés par règles, sans intelligence artificielle.

## Fichiers

- `serveur.py` : serveur, droits, règles métier, interfaces simulées, export Excel
- `securite.py` : mots de passe, sessions, verrouillage, en-têtes de sécurité
- `pilotage.py` : calculs du pilotage des concessions (minimum garanti, échéancier, qualité des ventes, plan d'audit, prévisions)
- `tests/` : tests automatisés, à lancer par `python3 -m unittest discover -s tests`
- `BACKLOG.md` : ce qui reste à faire ; `CLAUDE.md` : repères pour reprendre le projet avec Claude Code
- `donnees.py` : jeu de données fictif, calé sur la date du jour
- `static/` : interface
- `data/` : base SQLite et pièces jointes, créées au premier démarrage

Pour repartir de zéro : écran F4, onglet Maquette, ou `python3 serveur.py --reset`.

Composants tiers : polices B612 et Inter (licence OFL), qrcode-generator (licence MIT), contour géographique Natural Earth (domaine public).
