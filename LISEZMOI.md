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

10. **Paramétrage maîtrisé** (écran F6) : avec Meryem Saadi, modifiez une règle. Le changement est proposé, essayé à blanc avec son impact, validé par Rachid Alaoui, puis déployé. Il s'annule en un geste.
11. **Campagne** (écran E1) : avec Youssef Mansouri, créez une campagne, posez son plan de préparation, demandez l'aperçu personnalisé. Rachid Alaoui approuve le message, puis la lance. Enregistrez une réponse : une tâche de suivi est créée.
12. **Relances de créances** (E1, onglet Relances) : avec Rachid Alaoui, lancez un scénario. Saisissez un engagement de paiement : la facture n'est plus relancée.
13. **Revue de performance** (A2, onglet Revues et recommandations) : avec Salma Idrissi, retenez une recommandation calculée, générez la synthèse, suivez un engagement, mesurez l'effet d'une action.
14. **Portail** : avec Imane Lahlou, écrivez à l'Office par la messagerie, consultez « Mes résultats » face à l'objectif. Avec Hind Raji (écran F1), limitez son accès à un point de vente, en lecture seule.
15. **Mon compte** (écran F7) : activez le double facteur avec une application d'authentification, réglez vos notifications, déléguez vos validations. L'administrateur y mène la revue des habilitations.

Changez de profil avec le bouton qui porte votre nom, en haut à droite. Les changements faits par un collègue apparaissent d'eux-mêmes en moins d'une minute.

## Limites

- En mode démonstration, aucun mot de passe : on choisit un profil, et le serveur n'accepte que les connexions de cet ordinateur. Le mode sécurisé ajoute les mots de passe, mais le serveur parle HTTP : pour l'ouvrir au réseau, placez-le derrière un frontal HTTPS. Dans tous les cas, n'y mettez pas de données réelles.
- Double facteur (code à six chiffres d'une application d'authentification) disponible dans « Mon compte » ; il est demandé à la connexion en mode sécurisé. Pas de raccordement à un annuaire d'entreprise.
- Les notifications par e-mail et SMS, la signature électronique, la boîte de messagerie partagée et le coffre documentaire sont simulés.
- Le détail des ventes par article et le profil par jour de la semaine sont simulés : COSMOS ne remonte ici que des ventes mensuelles par famille.
- L'ERP, COSMOS et les e-mails sont simulés. Aucun message ne part.
- Les plans d'aérogare sont schématiques.
- Les synthèses et brouillons sont assemblés par règles, sans intelligence artificielle.

## Fichiers

- `serveur.py` : serveur, droits, règles métier, interfaces simulées, export Excel
- `securite.py` : mots de passe, sessions, verrouillage, en-têtes de sécurité
- `pilotage.py` : calculs du pilotage des concessions (minimum garanti, échéancier, qualité des ventes, plan d'audit, prévisions)
- `extensions.py`, `actions_v3*.py`, `calculs.py`, `semis_v3.py` : version 3 (relation, développement, exploitation, marketing et performance, portail et sécurité)
- `tests/` : tests automatisés, à lancer par `python3 -m unittest discover -s tests`
- `BACKLOG.md` : ce qui reste à faire ; `CLAUDE.md` : repères pour reprendre le projet avec Claude Code
- `donnees.py` : jeu de données fictif, calé sur la date du jour
- `static/` : interface
- `data/` : base SQLite et pièces jointes, créées au premier démarrage

Pour repartir de zéro : écran F4, onglet Maquette, ou `python3 serveur.py --reset`.

Composants tiers : polices B612 et Inter (licence OFL), qrcode-generator (licence MIT), contour géographique Natural Earth (domaine public).
