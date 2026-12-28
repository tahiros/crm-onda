# Reste à faire

Document généré par `python3 outils/backlog.py`. Le classement des exigences est une auto-évaluation, à relire avant toute présentation.

## Couverture des 399 exigences du lot 2

| Fonctionnel | Simulé | Partiel | Non couvert |
|---|---|---|---|
| 338 | 59 | 2 | 0 |

## Exigences non couvertes

| Exigence | Intitulé | Écran concerné | Remarque |
|---|---|---|---|

## Exigences partielles, par domaine

| Domaine | Partielles | Détail |
|---|---|---|
| 17 Mobilité | 2 | 17.08.001 : Alertes du navigateur tant que l’application est ouverte ; rien quand elle est fermée ; 17.10.003 : Perte ou vol déclarés, sessions fermées, incident suivi ; pas de contrôle de conformité des terminaux |

## Pratiques de référence non couvertes

- **Relevé annuel certifié du chiffre d’affaires et rapprochement de fin d’année** (Redevances). Les audits publiés par de grands aéroports rapprochent les caisses, la comptabilité et les déclarations ; le relevé annuel certifié engage le concessionnaire. La maquette ne prévoit aujourd’hui que la certification mensuelle, au dépôt de la déclaration.
- **Plans intérieurs géoréférencés des terminaux, tenus à jour dans le SIG** (Cartographie et lecture par site). La maquette montre un contour schématique du pays et des plans fictifs. Les plans réels viendront du SIG du projet, avec le même identifiant d’espace, pour situer chaque concession dans son terminal.
- **Partage de données à double sens inscrit au contrat : ventes et indicateurs du concessionnaire, trafic par terminal fourni chaque mois par l’aéroport** (Relation avec les concessionnaires). Le code ACI EUROPE recommande une obligation réciproque dans la convention : le concessionnaire fournit ventes, dépense par passager, panier moyen, taux de pénétration et ventes au m² ; l’aéroport fournit le trafic par terminal, réalisé et prévu, au moins chaque mois. Le portail de la maquette ne donne pas encore le trafic au concessionnaire.

## Socle technique

- **Authentification d’entreprise :** brancher l’annuaire (SSO). Le second facteur existe (code à usage unique), mais son activation n’est pas imposée à la connexion : les profils qui l’exigent sont seulement relancés.
- **Secret du second facteur :** conservé en clair dans la base, comme l’exige le calcul du code. En production, le chiffrer avec une clé tenue hors de la base. Le blocage après cinq codes faux est tenu en mémoire : il repart de zéro au redémarrage du serveur.
- **Verrouillage :** cinq échecs suspendent le compte quinze minutes ; un tiers qui connaît un identifiant peut donc bloquer son titulaire. À compléter par une limite par adresse et une alerte à l’administrateur.
- **Chiffrement du transport :** le serveur parle HTTP. Hors de l’ordinateur local, le placer derrière un frontal HTTPS et définir `CRM_HTTPS=1`.
- **Base de données :** SQLite en mode document (une ligne JSON par enregistrement), lue en entier à chaque requête, et l’état complet est renvoyé au navigateur. Suffisant pour une maquette ; à remplacer par un schéma relationnel et des lectures paginées pour des volumes réels.
- **Droit d’export :** appliqué par le serveur sur l’export Excel. Les données visibles à l’écran restent copiables : le droit d’export ne remplace pas le droit de lecture.
- **Interfaces :** l’ERP, COSMOS, la messagerie, les SMS, la signature électronique et le coffre documentaire sont simulés. Les contrats d’interface restent à écrire avec les éditeurs retenus.
- **Assistants :** les notes sont composées par règles. Le branchement d’un modèle de langage reste à faire, dans le cadre déjà posé (sources autorisées, droits de l’utilisateur, journal).
- **Hors ligne :** la trousse (comptes, contacts, points de vente, agenda, demandes) est chiffrée sur le terminal par un code ; comptes rendus, notes de terrain et visites se préparent sans réseau et partent à la reconnexion. Restent hors de portée d’une application web : les alertes quand l’application est fermée (17.08.001, application mobile native) et le contrôle de conformité des terminaux (17.10.003, outil de gestion de flotte).
- **Export PDF :** produit par le serveur sans bibliothèque, en police standard : tableaux lisibles, sans mise en page de marque. À remplacer par un moteur de rapports si une charte graphique est exigée.
- **Habitudes d’achat :** les répartitions par jour, plage horaire, marque, produit, vol, compagnie, destination et nationalité sont simulées. Elles demandent le détail des tickets de COSMOS et, pour les axes passagers, les cartes d’embarquement lues en caisse.
- **Tests d’interface :** `tests/ui` demande Node, Playwright et Chrome ; ils ne tournent pas avec `unittest`.
