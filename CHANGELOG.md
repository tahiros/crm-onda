# Journal des versions

## Carte du réseau, 28 décembre 2026

- *Carte du réseau* (écran A9, menu Pilotage) : un point par aéroport, coloré selon l'indicateur choisi (taux d'occupation, chiffre d'affaires du mois ou de l'année face à l'an passé, dépense par passager). Filtres par région et par activité, classement, points d'attention, tableau de tous les indicateurs.
- *Fiche d'un aéroport* (clic sur la carte) : occupation, chiffre d'affaires du mois, de l'année et sur douze mois, chacun comparé à la même période un an plus tôt ; courbe mensuelle ; répartition par zone et par activité ; concessionnaires avec leur activité (dernier échange, demandes ouvertes, déclarations en retard, dernier contrôle) ; concessions, une ligne par espace, espaces libres compris.
- *Fiche d'un concessionnaire dans un aéroport* : performance, part du chiffre d'affaires de l'aéroport, ses concessions, journal d'activité (échanges, demandes, déclarations, contrôles), présence dans les autres aéroports.
- *Couche pour le SIG* : export GeoJSON (un point par aéroport et ses indicateurs), soumis au droit d'export et tracé. Le contour du pays et les plans restent schématiques : le SIG du projet n'est pas raccordé (exigence 07.01.003 laissée à « Simulé »).
- Le taux d'occupation est donné en surface, avec le nombre d'espaces à côté. L'écran C4 précise désormais ses deux mesures et renvoie à la carte du réseau.
- *Référentiel des pratiques* (A5) : huit pratiques ajoutées sur la lecture cartographique des concessions et les données rendues au concessionnaire, dont deux à prévoir (plans intérieurs géoréférencés, trafic par terminal partagé avec le concessionnaire). Chacune dit si sa source a été lue (Esri pour Pittsburgh, Amadeus PROPworks, ACI EUROPE Tender Code) ou reste à confirmer (ACRP 54 et 279, Esri pour Miami, Veovo : pages non consultables).
- Tests : 26 tests du serveur (`tests/test_carte.py`) et un parcours d'écran (`tests/ui/parcours_carte.mjs`, 35 contrôles qui comparent l'écran aux calculs du serveur).

## Version 3, 27 décembre 2026

**Couverture des 399 exigences du lot 2** : 338 fonctionnelles (190 en version 2), 59 simulées (38), 2 partielles (149), aucune non couverte (22). Chaque ligne se vérifie dans l'écran F5. Les deux partielles demandent autre chose qu'une application web : alertes quand l'application est fermée (17.08.001) et contrôle de conformité des terminaux (17.10.003).

**Clôture de la version 3**
- *Relecture complète.* Seize exigences du cahier des charges tiennent sur plusieurs lignes ; seule la première avait été lue. Elles ont été relues en entier et complétées : états de reporting des leads, des opportunités, de la performance commerciale, des demandes et des campagnes, zones chaudes et froides, traçabilité de la consultation à l'exploitation, contenu des transmissions vers l'ERP.
- *États de reporting* (écran A7) : cinq états standard, avec période, regroupement et filtres au choix ; chaque ligne ouvre les fiches qui la composent ; export Excel et PDF ; diffusion programmée. Toute liste s'exporte aussi en PDF.
- *Synthèse par rôle* (écran A8) : direction, responsable d'aéroport, gestionnaire de portefeuille. Un utilisateur peut être rattaché à des aéroports.
- *Circuits de validation paramétrables* (F6, onglet Circuits et statuts) : étapes, profils et conditions pour les offres, les conventions, les pénalités contestées, les coordonnées proposées par le portail et le référencement d'un compte dans l'ERP, qui part désormais après validation. Une même personne ne valide pas deux étapes.
- *Statuts paramétrables* : statuts ajoutés aux demandes et aux leads, avec leur phase et un motif exigé ou non.
- *Bibliothèque de modèles* (F4) : création, brouillon, soumission, publication par une autre personne, historique des versions, droits d'usage par profil, retrait. Un modèle ne se modifie plus directement.
- *Demandes* : motif de référence, actions correctives suivies, réponse à partir d'un modèle.
- *Reprise de données* : conventions et garanties, avec leurs références et leurs dates d'origine.
- *Mode hors ligne* (F2) : trousse limitée, chiffrée sur le terminal par un code ; consultation sans réseau ; comptes rendus et notes de terrain préparés hors ligne et transmis à la reconnexion, avec journal des réussites, des erreurs et des rejets. Une saisie reçue deux fois n'est enregistrée qu'une fois.
- *Habitudes d'achat* : deux axes croisés parmi treize, évolution sur un an. Les axes liés aux passagers sont réservés à des profils paramétrés, tracés, et les cases trop peu fournies sont masquées.

**Corrections de la clôture**
- L'écran de reprise de données oubliait le type d'objet choisi : seul l'import des comptes fonctionnait depuis l'écran. Les exemples de fichier manquaient pour l'historique des échanges.
- Un modèle se modifiait sans validation ni historique ; aucun bouton ne permettait d'en créer.
- Sur téléphone, les onglets se chevauchaient depuis l'agrandissement des cibles tactiles. Les captures contrôlent maintenant les libellés tronqués ou chevauchés.
- Deux boutons étaient proposés à des profils que le serveur refusait ensuite : modalités d'une convention en vigueur, délégation de validations par un profil qui ne valide rien.
- Le dialogue du QR code des passagers pouvait lever une erreur à la fermeture. Le bouton « Ajuster » restait proposé quand les prévisions du mois sont gelées.
- `tests/ui/formulaires.mjs` remplit et valide désormais chaque formulaire de chaque écran, et échoue si un enregistrement n'aboutit pas.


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
