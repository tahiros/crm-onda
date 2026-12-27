# Journal des versions

## Version 3, 27 décembre 2026

**Couverture des 399 exigences du lot 2** : 331 fonctionnelles (190 en version 2), 58 simulées (38), 10 partielles (149), aucune non couverte (22). Chaque ligne se vérifie dans l'écran F5.

**Socle**
- Paramétrage maîtrisé : listes, champs supplémentaires, règles, barèmes, modèles. Tout changement est proposé, essayé à blanc avec son impact, validé par une autre personne, déployé, et s'annule.
- Automatismes sur création, changement de statut et échéance. Journal scellé par une chaîne d'empreintes, avec vérification.
- Les changements faits par un collègue arrivent sans recharger la page. Deux modifications du même champ ne s'écrasent plus : la seconde est refusée et la fiche rechargée.

**Relation et portefeuille** : rôles datés, hiérarchies et liens entre organisations, doublons de comptes et de contacts, qualité des données, messagerie partagée (simulée), commentaires, affectation par règles, transfert de portefeuille, comptes stratégiques, indice d'engagement, risques de désengagement.

**Développement commercial** : formulaire public de candidature, score et affectation des leads, étapes de vente paramétrables, mouvements du portefeuille d'affaires, modèles d'offre, barèmes, contrôles avant envoi, consultations (questions des candidats, critères, non-attribution), objectifs déclinés et périodisés, cycle mensuel de prévision.

**Exploitation** : parties d'une convention, modalités, avenants de périmètre, garanties, agréments par activité, signature (simulée), états des lieux comparés, visites de contrôle, contrôle des lots de ventes, instruction des écarts, questionnaires de satisfaction, QR code par terminal avec pièce jointe, diffusion programmée des états.

**Marketing et performance** : segments de comportement, statiques ou actualisables, listes de diffusion, préparation et approbation des campagnes, suivi par destinataire, relances de créances par scénario, parcours automatisés, préférences de communication, analyses par famille et par article, saisonnalité, comparaison annuelle à périmètre constant, implantations comparables, prévisions par point de vente, recommandations calculées, synthèse de revue, engagements suivis, effet d'une action face à des témoins, fiche de site par terminal.

**Portail, sécurité et transverse** : périmètre par point de vente et rôles du portail, conversations avec l'Office, résultats face à l'objectif partagé, double facteur, délégations et réaffectation des validations, revue des habilitations, droit d'export appliqué par le serveur, recherche et classement des documents, terminaux perdus, assistants encadrés, lots de reprise validés par un tiers.

**Sécurité**
- `tests/test_v3_securite.py` appelle les 184 actions depuis le portail et depuis un profil en lecture seule. Trois écritures ouvertes à ce profil ont été fermées (commentaire, relevé d'engagement, essai d'un lot de ventes).
- Un lien enregistré dans une fiche ne peut mener qu'à un écran du CRM. La délégation ne donne jamais accès à l'administration. Conversations plafonnées depuis le portail.

**Corrections**
- Les boutons « Fusionner » des doublons de comptes et de contacts ne transmettaient pas le bon identifiant : la fusion échouait depuis l'écran. Corrigé, avec un garde-fou dans le composant et un test d'écran.
- Les réponses des lectures ajoutées en version 3 étaient suivies d'une seconde réponse parasite.
- Cibles tactiles agrandies sur téléphone (liens de tableau, en-têtes triables, onglets).

- Dernier contrôle : trois commandes de la version 3 portaient le nom de commandes existantes et les masquaient (« Nouveau lead », « Modifier le lead », « Nouvelle opportunité » ouvraient un autre formulaire). Renommées ; un test statique interdit désormais toute commande définie deux fois et tout bouton sans commande.
- Six exigences de performance complétées après relecture du texte du CPS : fiche de site par région avec concessionnaire et niveau visuel (14.01.003), alertes sur redevances et écart au budget (14.03.003), périmètre constant hors points de vente modifiés par avenant (14.04.002), comparabilité par le trafic (14.06.001), prévisions décomposées en trafic et dépense par passager (14.07.002), synthèse de revue avec mensuel, cumul, familles en tête et en retrait, écarts et export (14.09.001).
- Comparaisons du portail et recommandations partagées soumises à la règle d'anonymat ; le chiffre du meilleur concurrent n'est plus affiché.
- La colonne d'actions des listes n'affiche plus un bouton de tri vide.

**Tests** : 212 tests automatisés (52 en version 2), quatre parcours d'écran dans un navigateur, contrôle de chaque écran en version bureau et téléphone sous cinq profils, exploration qui déclenche chaque commande de chaque écran (`tests/ui/exploration.mjs`), audit d'accessibilité automatisé sur 59 écrans.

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
