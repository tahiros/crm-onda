# Reste à faire

Document généré par `python3 outils/backlog.py`. Le classement des exigences est une auto-évaluation, à relire avant toute présentation.

## Couverture des 399 exigences du lot 2

| Fonctionnel | Simulé | Partiel | Non couvert |
|---|---|---|---|
| 190 | 38 | 149 | 22 |

## Exigences non couvertes

| Exigence | Intitulé | Écran concerné | Remarque |
|---|---|---|---|
| CRM-03.02.002 | Invitations et synchronisation d'agenda | B3 | Agenda d’entreprise non connecté |
| CRM-04.05.003 | Bilan des actions | B1 |  |
| CRM-04.06.003 | Historique des risques | B1 | Signaux recalculés, non historisés |
| CRM-08.02.002 | Périodisation des cibles | A3 |  |
| CRM-08.06.001 | Consolidation hiérarchique | A3 |  |
| CRM-09.02.003 | Cohérence interapplicative | C3 |  |
| CRM-09.08.002 | Articulation des devis CRM et ERP | C3 |  |
| CRM-12.08.002 | Questionnaires configurables | B4 |  |
| CRM-13.01.002 | Segmentation comportementale | E1 |  |
| CRM-13.03.002 | Organisation des étapes | E1 |  |
| CRM-13.06.002 | Parcours configurables | E1 |  |
| CRM-13.06.003 | Supervision des automatisations | E1 |  |
| CRM-14.04.003 | Préparation des actions saisonnières | A2 |  |
| CRM-14.10.003 | Évaluation des effets | A2 |  |
| CRM-16.03.003 | Interopérabilité documentaire | B1 |  |
| CRM-16.10.001 | Configuration des champs et formulaires | F4 |  |
| CRM-16.10.003 | Gestion maîtrisée des évolutions | F4 |  |
| CRM-16.11.003 | Agents d'assistance configurables | B1 |  |
| CRM-16.11.004 | Encadrement des fonctions d'assistance | B1 |  |
| CRM-17.08.002 | Personnalisation des notifications | F2 |  |
| CRM-17.08.003 | Confidentialité des messages | F2 |  |
| CRM-17.09.003 | Gestion des conflits | F2 |  |

## Exigences partielles, par domaine

| Domaine | Partielles | Détail |
|---|---|---|
| 01 Comptes, contacts et référentiel | 10 | 01.01.002 : Rôles affichés, sans dates de validité ; 01.02.002 : Un contact appartient à un seul compte ; 01.02.003 : Campagnes, événements et préférences seulement ; 01.03.001 : Lien société mère et filiales seulement ; 01.03.002 : Navigation sans consolidation des indicateurs ; 01.03.003 : Fusion et journal, sans gestion des transferts ; 01.04.001 : Listes de valeurs fixes ; 01.04.002 : Une seule catégorie par compte ; 01.06.001 : Comptes seulement, critères fixes ; 01.06.002 : Champs obligatoires, ICE et e-mail |
| 02 Vue client 360° | 7 | 02.01.002 : Onglets selon les droits, non configurables ; 02.04.003 : Provenance et période, sans statut provisoire ; 02.05.002 : Filtre par type et par mot ; 02.06.001 : Rattachement manuel ; 02.06.002 : Portail et saisie, sans messagerie ; 02.06.003 : Déclarations et rejets seulement ; 02.07.003 : Pas de durée de conservation |
| 03 Interactions et activités | 6 | 03.01.003 : Portail relié, messagerie non connectée ; 03.03.003 : Une seule version par compte rendu ; 03.05.001 : Rappels dans l’application seulement ; 03.05.003 : Pas de motif de report ; 03.06.001 : Documents et activités, sans commentaires ; 03.06.002 : Un responsable par tâche, sans dépendance |
| 04 Portefeuille et cycle de vie | 10 | 04.01.001 : Affectation manuelle ; 04.01.002 : Filtre par responsable et accueil ; 04.01.003 : Compte par compte ; 04.02.003 : Règles sur échéances, pas sur changement de statut ; 04.03.001 : Désignation manuelle ; 04.03.002 : Rôle et influence, sans schéma ; 04.04.003 : Avancement, sans versions du plan ; 04.05.001 : Valeur donnée, non calculée ; 04.06.002 : Critères fixes ; 04.07.003 : Avancement seulement |
| 05 Prospection et leads | 7 | 05.01.001 : Saisie et import, sans formulaire web ; 05.02.002 : Sans pièces jointes ; 05.03.001 : Affectation manuelle ; 05.03.002 : Transfert manuel, tracé au journal ; 05.04.001 : Règles de score fixes ; 05.04.002 : Facteurs visibles, non réglables ; 05.07.001 : Sans délais ni périodes |
| 06 Opportunités et pipeline | 8 | 06.02.001 : Probabilités réglables, étapes fixes ; 06.03.003 : Versions globales de la prévision ; 06.04.001 : Montants en dirhams seulement ; 06.04.003 : Montants et étapes, dates au journal d’audit ; 06.05.001 : Équipe affichée, non modifiable ; 06.05.003 : Sans fil de commentaires ; 06.07.001 : Un seul modèle ; 06.08.001 : Sans comparaison de périodes |
| 07 Espaces et attribution | 9 | 07.03.002 : Par la fiche compte ; 07.03.003 : Au dépôt du pli seulement ; 07.04.002 : Étapes principales, sans questions des candidats ; 07.05.002 : Trois critères par défaut ; 07.06.001 : Sans décision de non-attribution ; 07.06.003 : Sans mise à jour des opportunités ; 07.07.001 : Un seul modèle ; 07.07.002 : Règles fixes ; 07.07.003 : Lien avec la convention seulement |
| 08 Objectifs et prévisions | 10 | 08.01.001 : Deux indicateurs, quantitatifs ; 08.02.001 : Aéroport, activité et concessionnaire ; 08.02.003 : Répartition par aéroport ; 08.03.002 : Sur 12 mois, sans détail par période ; 08.04.002 : Commentaire, sans ajustement du montant ; 08.05.001 : Trimestre, activité et responsable ; 08.05.003 : Par activité et par responsable ; 08.06.002 : Gel daté, sans calendrier de revue ; 08.06.003 : Variation globale entre versions ; 08.07.001 : Sans diffusion périodique |
| 09 Offres et devis | 6 | 09.01.001 : Un seul modèle ; 09.01.002 : Pas d’expiration automatique ; 09.03.001 : Un barème unique ; 09.05.002 : Montant et remise seulement ; 09.06.002 : Lignes, seuils et validité, sans pièces ; 09.08.003 : Contrôle dans le CRM seulement |
| 10 Conventions, garanties et agréments | 12 | 10.02.002 : Conditions financières et échéance ; 10.03.002 : Facturation mensuelle seulement ; 10.03.003 : Sans gestion clause par clause ; 10.04.001 : Un seul contractant ; 10.06.002 : Statuts, sans circuit de demande ; 10.07.002 : Pièces jointes, sans demande de renouvellement ; 10.07.003 : Visible à l’échéancier, sans tâche automatique ; 10.08.003 : Sans signature électronique ; 10.10.002 : Sans comparaison automatique ; 10.10.003 : Sans notification ; 10.11.002 : Planification par l’agenda ; 10.11.003 : Délai fixe de 15 jours |
| 11 Déclarations de CA et redevances | 3 | 11.03.001 : Périodes attendues et cohérence des montants ; pas de contrôle de format ni de référentiel ; 11.03.002 : Données manquantes, décrochage par rapport au trafic, panier atypique ; pas d’annulations ni de retours ; 11.05.002 : Demande de correction, sans pièces dédiées |
| 12 Demandes et réclamations | 7 | 12.01.001 : Portail, QR et saisie, sans relève des e-mails ; 12.02.002 : Catégories fixes ; 12.03.001 : Règles fixes ; 12.05.001 : Délais par priorité seulement ; 12.08.003 : Note moyenne et commentaires ; 12.09.001 : Sans diffusion périodique ni évolution dans le temps ; 12.10.001 : Sans pièce jointe |
| 13 Marketing et événements | 11 | 13.01.003 : Segments dynamiques seulement ; 13.02.001 : Sans sélection individuelle ; 13.03.003 : Statut, sans historique des décisions ; 13.04.002 : Sans validation du message ; 13.04.003 : Envois rattachés, réponses non suivies ; 13.05.001 : Compte par compte ; 13.05.002 : Relance après échéance seulement ; 13.05.003 : Sans suivi des réponses ; 13.07.001 : Canaux seulement ; 13.09.003 : Par contact seulement ; 13.10.001 : Sans comparaison ni diffusion |
| 14 Performance des concessionnaires | 13 | 14.01.003 : Aéroport, zone et espace, sans niveau terminal ; 14.02.001 : Par famille, pas par article ; 14.02.003 : Par famille, avec filtres ; 14.03.001 : Horaires et nationalités simulés, sans vols ; 14.03.003 : Seuil réglable, sans comparaison au budget ; 14.04.001 : Par mois seulement ; 14.04.002 : Points de vente ouverts sur les deux périodes ; 14.06.001 : Critères de comparabilité fixes ; 14.07.002 : Par aéroport et pour le réseau, à 3 mois, méthode et erreur affichées ; pas par produit ni par point de vente ; 14.07.004 : Tableaux, sans carte ni évolution ; 14.08.001 : Saisie manuelle ; 14.09.001 : Indicateurs clés, sans classement ; 14.10.002 : Sans notification |
| 15 Portail concessionnaire | 5 | 15.01.001 : Accès à tous les points de vente du compte ; 15.01.002 : Périmètres séparés, sans mot de passe ; 15.01.003 : Connexions et actions, sans les consultations ; 15.06.002 : Notifications et messages, sans messagerie libre ; 15.08.003 : Sans comparaison aux objectifs |
| 16 Fonctions transverses | 18 | 16.01.001 : Circuits fixes, seuils réglables ; 16.01.002 : Liste à valider, sans réaffectation ; 16.01.003 : Huit règles réglables, sans création ; 16.02.001 : Seuils réglables, sans création de règle ; 16.02.002 : Dans l’application seulement ; 16.03.001 : Recherche par nom de fichier ; 16.03.002 : Versions et partage, sans droits par document ; 16.04.003 : Version unique en service ; 16.05.002 : Accueil selon le profil ; 16.05.003 : Export Excel, sans diffusion programmée ; 16.06.002 : Vues personnelles, non partagées ; 16.07.001 : Par objet, sans droit d’export distinct ; 16.07.002 : Révocation des sessions et remise de mot de passe tracées ; sans délégation ni revue périodique ; 16.09.001 : Import CSV et export Excel ; 16.10.002 : Seuils, délais, poids et grilles ; 16.12.001 : CSV, correspondances et simulation à blanc ; 16.12.002 : Comptes, contacts et leads ; 16.12.003 : Rejets affichés, sans validation formelle |
| 17 Mobilité | 7 | 17.01.002 : Recherche, sans favoris ; 17.03.003 : Visites de contrôle seulement ; 17.05.003 : Notifications dans l’application ; 17.08.001 : Dans l’application seulement ; 17.09.001 : Visites de contrôle, page déjà ouverte ; 17.10.001 : Mode sécurisé : mot de passe, verrouillage, expiration de session ; sans double facteur ni annuaire d’entreprise ; 17.10.003 : Sessions par appareil et fermeture à distance ; pas de contrôle de conformité des terminaux |

## Pratiques de référence non couvertes

- **Relevé annuel certifié du chiffre d’affaires et rapprochement de fin d’année** (Redevances). Les audits publiés par de grands aéroports rapprochent les caisses, la comptabilité et les déclarations ; le relevé annuel certifié engage le concessionnaire. La maquette ne prévoit aujourd’hui que la certification mensuelle, au dépôt de la déclaration.

## Socle technique

- **Authentification d’entreprise :** brancher l’annuaire (SSO) et un second facteur ; le mode sécurisé actuel repose sur un mot de passe local.
- **Verrouillage :** cinq échecs suspendent le compte quinze minutes ; un tiers qui connaît un identifiant peut donc bloquer son titulaire. À compléter par une limite par adresse et une alerte à l’administrateur.
- **Chiffrement du transport :** le serveur parle HTTP. Hors de l’ordinateur local, le placer derrière un frontal HTTPS et définir `CRM_HTTPS=1`.
- **Base de données :** SQLite en mode document (une ligne JSON par enregistrement), lue en entier à chaque requête. Suffisant pour une maquette ; à remplacer par un schéma relationnel pour des volumes réels.
- **Interfaces :** l’ERP, COSMOS et la messagerie sont simulés. Les contrats d’interface F01 à F08 restent à écrire avec les éditeurs retenus.
- **Tests d’interface :** `tests/ui` demande Node, Playwright et Chrome ; ils ne tournent pas avec `unittest`.
- **Rejets de ventes :** la donnée rejetée est écartée des analyses ; il n’y a pas encore d’import réel de fichier COSMOS, donc pas de contrôle de format ni de référentiel.
