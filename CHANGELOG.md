# Journal des versions

## Version 2, 27 décembre 2026

**Socle technique**
- Mode sécurisé : connexion par identifiant et mot de passe (scrypt), politique de mot de passe, changement imposé à la première connexion, verrouillage après cinq échecs.
- Sessions : jeton conservé haché, expiration après inactivité, liste par appareil, fermeture à distance par l'utilisateur ou l'administrateur (perte ou vol d'un terminal).
- Durcissement HTTP : politique de sécurité du contenu, contrôle de l'origine des écritures, limite de débit sur la connexion et sur le formulaire public de réclamation.
- Tests automatisés : 52 tests (`unittest`), plus deux parcours d'interface dans un navigateur. Dépôt git, `CLAUDE.md`, `BACKLOG.md`.

**Fonctions**
- Écran A5, Pilotage des concessions : échéancier des conventions avec lancement de la consultation, suivi du minimum garanti, indicateurs de référence (dépense par passager, pénétration, panier, CA au m²), plan d'audit fondé sur le risque, prévisions de ventes à trois mois, référentiel des bonnes pratiques.
- Qualité des ventes COSMOS : sept contrôles à la réception, file des anomalies, justification, correction tracée, rejet avec mise à l'écart de la donnée et réintégration après correction.

**Couverture des 399 exigences du lot 2** : 190 fonctionnelles (189 en version 1), 38 simulées, 149 partielles (145), 22 non couvertes (27).

**Corrections**
- Le script du formulaire public de réclamation est sorti de la page, pour respecter la politique de sécurité du contenu.
- L'écran Mobile terrain ne déborde plus sur un téléphone.

## Version 1, 26 décembre 2026
Maquette d'origine : 17 domaines, 7 profils, 8 flux simulés, portail concessionnaire.
