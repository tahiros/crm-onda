# Reste à faire

Document généré par `python3 outils/backlog.py`. Le classement des exigences est une auto-évaluation, à relire avant toute présentation.

## Couverture des 399 exigences du lot 2

| Fonctionnel | Simulé | Partiel | Non couvert |
|---|---|---|---|
| 331 | 58 | 10 | 0 |

## Exigences non couvertes

| Exigence | Intitulé | Écran concerné | Remarque |
|---|---|---|---|

## Exigences partielles, par domaine

| Domaine | Partielles | Détail |
|---|---|---|
| 14 Performance des concessionnaires | 1 | 14.03.001 : Horaires et nationalités simulés, sans vols |
| 16 Fonctions transverses | 5 | 16.01.001 : Circuits fixes, seuils réglables ; 16.04.003 : Version unique en service ; 16.05.002 : Accueil selon le profil ; 16.10.002 : Affectation, indicateurs, seuils, automatismes ; statuts non paramétrables ; 16.12.002 : Comptes, contacts, leads et historique des échanges ; conventions et garanties à saisir |
| 17 Mobilité | 4 | 17.03.003 : Visites de contrôle seulement ; 17.08.001 : Alertes du navigateur tant que l’application est ouverte ; rien quand elle est fermée ; 17.09.001 : Visites de contrôle, page déjà ouverte ; 17.10.003 : Perte ou vol déclarés, sessions fermées, incident suivi ; pas de contrôle de conformité des terminaux |

## Pratiques de référence non couvertes

- **Relevé annuel certifié du chiffre d’affaires et rapprochement de fin d’année** (Redevances). Les audits publiés par de grands aéroports rapprochent les caisses, la comptabilité et les déclarations ; le relevé annuel certifié engage le concessionnaire. La maquette ne prévoit aujourd’hui que la certification mensuelle, au dépôt de la déclaration.

## Socle technique

- **Authentification d’entreprise :** brancher l’annuaire (SSO). Le second facteur existe (code à usage unique), mais son activation n’est pas imposée à la connexion : les profils qui l’exigent sont seulement relancés.
- **Secret du second facteur :** conservé en clair dans la base, comme l’exige le calcul du code. En production, le chiffrer avec une clé tenue hors de la base. Le blocage après cinq codes faux est tenu en mémoire : il repart de zéro au redémarrage du serveur.
- **Verrouillage :** cinq échecs suspendent le compte quinze minutes ; un tiers qui connaît un identifiant peut donc bloquer son titulaire. À compléter par une limite par adresse et une alerte à l’administrateur.
- **Chiffrement du transport :** le serveur parle HTTP. Hors de l’ordinateur local, le placer derrière un frontal HTTPS et définir `CRM_HTTPS=1`.
- **Base de données :** SQLite en mode document (une ligne JSON par enregistrement), lue en entier à chaque requête, et l’état complet est renvoyé au navigateur. Suffisant pour une maquette ; à remplacer par un schéma relationnel et des lectures paginées pour des volumes réels.
- **Droit d’export :** appliqué par le serveur sur l’export Excel. Les données visibles à l’écran restent copiables : le droit d’export ne remplace pas le droit de lecture.
- **Interfaces :** l’ERP, COSMOS, la messagerie, les SMS, la signature électronique et le coffre documentaire sont simulés. Les contrats d’interface restent à écrire avec les éditeurs retenus.
- **Assistants :** les notes sont composées par règles. Le branchement d’un modèle de langage reste à faire, dans le cadre déjà posé (sources autorisées, droits de l’utilisateur, journal).
- **Hors ligne :** limité aux visites de contrôle. Pas de notification quand l’application est fermée.
- **Tests d’interface :** `tests/ui` demande Node, Playwright et Chrome ; ils ne tournent pas avec `unittest`.
