"""Met à jour le statut de couverture des exigences (static/exigences.json) après la version 3.

Statuts : Fonctionnel (utilisable de bout en bout dans la maquette), Simulé (la fonction marche, le système externe
est simulé), Partiel, Non couvert. C'est une auto-évaluation : chaque ligne indique l'écran où le vérifier.
"""
import collections, json, os
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'exigences.json')
OK, SIM, PART = 'Fonctionnel', 'Simulé', 'Partiel'
V3 = {  # exigence : (statut, écran, note)
    # --- lot 1 : relation, portefeuille, socle de paramétrage
    '01.01.002': (OK, 'B1', 'Onglet Organisation : rôles avec dates de validité'), '01.02.002': (OK, 'B2', 'Rattachements multiples avec fonction, rôle et période'),
    '01.02.003': (OK, 'B2', 'Historique du contact : activités, messages, campagnes, préférences'), '01.03.001': (OK, 'B1', 'Hiérarchie à plusieurs niveaux et liens transverses'),
    '01.03.002': (OK, 'B1', 'Indicateurs consolidés du groupe'), '01.03.003': (OK, 'B1', 'Dénomination, rattachement, transfert et fusion tracés'),
    '01.04.001': (OK, 'F6', 'Listes de valeurs paramétrables'), '01.04.002': (OK, 'B1', 'Plusieurs classifications par compte, historique conservé'),
    '01.06.001': (OK, 'B7', 'Comptes et contacts, critères paramétrables, fusion validée'), '01.06.002': (OK, 'B7', 'Champs attendus, formats, référentiel, cohérences'),
    '02.01.002': (OK, 'F6', 'Onglets de la fiche par profil, filtres par site, période, activité'), '02.04.003': (OK, 'B1', 'Onglet Qualité des données : provisoire, validée, consolidée'),
    '02.05.002': (OK, 'B1', 'Onglet Échanges : type, auteur, site, période, statut, pièces'), '02.06.001': (SIM, 'B6', 'Boîte partagée simulée ; rattachement par adresse réel'),
    '02.06.002': (SIM, 'B1', 'Portail, QR, saisie et messagerie réunis ; messagerie simulée'), '02.06.003': (OK, 'B7', 'Registre des défauts suivi jusqu’à correction'),
    '02.07.003': (OK, 'F6', 'Durées de conservation et journal scellé'), '03.01.003': (SIM, 'B6', 'Messagerie simulée, droits respectés'),
    '03.02.002': (SIM, 'B3', 'Invitation iCalendar et créneaux communs réels ; agenda d’entreprise simulé'), '03.03.003': (OK, 'B3', 'Versions du compte rendu conservées'),
    '03.05.003': (OK, 'B5', 'Relances faites, en retard, reportées, avec motif'), '03.06.001': (OK, 'B1', 'Commentaires avec citation d’un collègue'),
    '03.06.002': (OK, 'B3', 'Intervenants, dépendances et contributions'), '04.01.001': (OK, 'B5', 'Règles d’affectation paramétrables'),
    '04.01.002': (OK, 'B5', 'Écran Portefeuille par responsable'), '04.01.003': (OK, 'B5', 'Transfert en masse avec historique et actions ouvertes'),
    '04.02.003': (OK, 'F6', 'Automatismes sur changement de statut, historique sur la fiche'), '04.03.001': (OK, 'B5', 'Critères paramétrables et proposition de classement'),
    '04.03.002': (OK, 'B1', 'Cartographie des interlocuteurs et référents internes'), '04.04.003': (OK, 'B1', 'Versions du plan et motif de révision'),
    '04.05.001': (OK, 'B1', 'Indice calculé, facteurs et poids paramétrables'), '04.05.003': (OK, 'B5', 'Bilan face à l’objectif, évolution mensuelle'),
    '04.06.002': (OK, 'F6', 'Seuils paramétrables, risque orienté vers le responsable'), '04.06.003': (OK, 'B5', 'Registre des risques avec évolution et décisions'),
    '04.07.003': (OK, 'B1', 'Effet mesuré contre un groupe témoin, suite décidée'),
    '05.03.001': (OK, 'F6', 'Règles par aéroport, activité ou source'), '05.04.001': (OK, 'F6', 'Barème paramétrable'), '05.04.002': (OK, 'C1', 'Facteurs affichés, barème réglable par l’administrateur'),
    '12.02.002': (OK, 'F6', 'Catégories paramétrables'), '12.03.001': (OK, 'F6', 'Règles d’affectation paramétrables'), '12.05.001': (OK, 'F6', 'Délais par catégorie, priorité et aéroport'),
    '12.01.001': (SIM, 'B6', 'Portail, QR, saisie et e-mails ; relève de la boîte simulée'),
    '16.01.003': (OK, 'F6', 'Création de règles : création, changement de statut, échéance'), '16.02.001': (OK, 'F6', 'Alertes paramétrables par événement, échéance et statut'),
    '16.06.002': (OK, 'A1', 'Vues personnelles et partagées'), '16.10.001': (OK, 'F6', 'Champs supplémentaires, listes, onglets par profil'),
    '16.10.002': (PART, 'F6', 'Affectation, indicateurs, seuils, automatismes ; statuts non paramétrables'), '16.10.003': (OK, 'F6', 'Essai, validation par un tiers, déploiement, retour arrière'),
    # --- lot 2 : développement commercial
    '05.01.001': (OK, 'C1', 'Saisie, import, campagne, événement, messagerie et formulaire web public'), '05.02.002': (OK, 'C1', 'Interlocuteurs, implantations souhaitées, pièces, complétude'),
    '05.03.002': (OK, 'C1', 'Transfert motivé, escalade automatique, affectations tracées'), '05.07.001': (OK, 'C1', 'Volumes, conversion et délais par période et par axe'),
    '06.02.001': (OK, 'F6', 'Étapes, probabilités, critères et champs exigés paramétrables'), '06.03.003': (OK, 'C2', 'Entrées, sorties, reports et changements de valeur entre deux dates'),
    '06.04.001': (OK, 'C2', 'Devise, hypothèses et revenu périodique'), '06.04.003': (OK, 'C2', 'Révisions du montant, de la probabilité et de la date, avec motif'),
    '06.05.001': (OK, 'C2', 'Équipe interne et contacts du client, avec leurs rôles'), '06.05.003': (OK, 'C2', 'Fil de commentaires et de décisions'),
    '06.07.001': (OK, 'C2', 'Modèles de convention paramétrables, données reprises'), '06.08.001': (OK, 'C2', 'Taux de passage et de réussite, comparés à la période précédente'),
    '07.03.002': (OK, 'C5', 'Dossiers des candidats sur toutes les consultations'), '07.03.003': (OK, 'C5', 'Candidats rattachés avec intérêt et participation'),
    '07.04.002': (OK, 'C5', 'Jalons et questions des candidats, réponses diffusées'), '07.05.002': (OK, 'C5', 'Critères et poids modifiables avant l’ouverture, avis motivés'),
    '07.06.001': (OK, 'C5', 'Attribution ou non-attribution, autorité et référence'), '07.06.003': (OK, 'C5', 'Affaires liées closes à la décision'),
    '07.07.001': (OK, 'D1', 'Modèles de convention'), '07.07.002': (OK, 'D1', 'Pièces exigées et bloquantes paramétrables'), '07.07.003': (OK, 'C5', 'Liens consultation, affaires et convention'),
    '08.01.001': (OK, 'A6', 'Sept indicateurs, quantitatifs ou qualitatifs, par année et périmètre'), '08.02.001': (OK, 'A6', 'Déclinaison par aéroport, activité, commercial, équipe, portefeuille'),
    '08.02.002': (OK, 'A6', 'Répartition linéaire, saisonnière, trimestrielle ou saisie'), '08.02.003': (OK, 'A6', 'Écarts de ventilation et doubles affectations signalés'),
    '08.03.002': (OK, 'A6', 'Cible, réalisé, écart et atteinte par période'), '08.04.002': (OK, 'A6', 'Montant ajusté avec hypothèse, historique conservé'),
    '08.05.001': (OK, 'A6', 'Par trimestre et responsable, direction, aéroport, activité, portefeuille, client'), '08.05.003': (OK, 'A6', 'Comparaison par axe'),
    '08.06.001': (OK, 'A6', 'Consolidation par niveau de responsabilité'), '08.06.002': (OK, 'A6', 'Calendrier mensuel : mise à jour, validation, gel'),
    '08.06.003': (OK, 'A6', 'Écart entre deux versions expliqué affaire par affaire'),
    '09.01.001': (OK, 'C3', 'Modèles d’offre, prix repris du barème'), '09.01.002': (OK, 'C3', 'Statuts datés, expiration automatique'),
    '09.02.003': (SIM, 'C3', 'Référence ERP sur chaque prestation, contrôlée avant envoi ; ERP simulé'), '09.03.001': (OK, 'F6', 'Barèmes par période, site et catégorie de client'),
    '09.05.002': (OK, 'C3', 'Lignes, quantités, prix, remise et montant comparés, motif et auteur'), '09.06.002': (OK, 'C3', 'Contrôles bloquants, pièce de dérogation exigée'),
    '09.08.002': (SIM, 'C3', 'Devis transmis à l’ERP avec références et statut ; ERP simulé'), '09.08.003': (SIM, 'C3', 'Refus d’un second devis pour le même client et le même objet'),
    # --- lot 3 : exploitation
    '10.02.002': (OK, 'D1', 'Avenants de conditions, de durée et de périmètre (surface, espace, activité, modalités)'), '10.03.002': (OK, 'D1', 'Périodicité, base de calcul, échéance, indexation et prochaines périodes'),
    '10.03.003': (OK, 'D1', 'Clauses reprises du modèle, figées après validation'), '10.04.001': (OK, 'D1', 'Contractant, facturé, payeur, bénéficiaire, exploitant, enseigne'),
    '10.06.002': (OK, 'D1', 'Constitution, renouvellement, mobilisation, reconstitution, mainlevée'), '10.07.002': (OK, 'D1', 'Agréments exigés par activité, contrôle des pièces, demande de renouvellement'),
    '10.07.003': (OK, 'D1', 'Tâche et notification avant expiration, délai paramétrable'), '10.08.003': (SIM, 'D1', 'Circuit de signature et empreinte du document ; prestataire de signature simulé'),
    '10.10.002': (OK, 'D1', 'Constat point par point, comparé à l’entrée, remise en état demandée'), '10.10.003': (OK, 'D1', 'Statuts datés et notifiés'),
    '10.11.002': (OK, 'D3', 'Visites planifiées, annulées avec motif, vues par le concessionnaire'), '10.11.003': (OK, 'D3', 'Délais de correction paramétrables, suivi des actions'),
    '11.03.001': (OK, 'A5', 'Format, référentiel, périodes et montants, essai à blanc d’un lot'), '11.03.002': (OK, 'A5', 'Annulations et retours anormaux en plus des manques et décrochages'),
    '12.08.002': (OK, 'F6', 'Questionnaires par population et catégorie de demande'), '12.08.003': (OK, 'B4', 'Notes par question, taux de réponse, motifs d’insatisfaction'),
    '12.09.001': (OK, 'B4', 'Évolution mensuelle, répartition par axe, diffusion programmée'), '12.10.001': (OK, 'B4', 'Pièce jointe, ticket, date d’achat, QR par terminal'),
    '08.07.001': (OK, 'A3', 'Diffusion programmée des états'), '16.05.003': (OK, 'A4', 'Diffusion hebdomadaire ou mensuelle, lien ou export joint ; envoi simulé'),
    # --- lot 4 : marketing et performance
    '13.01.002': (OK, 'E1', 'Critères de comportement : échanges, participations, réponses, évolution du CA'), '13.01.003': (OK, 'E1', 'Segments statiques ou actualisables, exécutions datées avec volumes'),
    '13.02.001': (OK, 'E1', 'Listes tirées d’un segment, ajustées par interlocuteur, organisation ou prospect'), '13.03.002': (OK, 'E1', 'Plan de préparation : tâches, approbation, jalon, responsables'),
    '13.03.003': (OK, 'E1', 'Statuts, suspension motivée, journal des décisions'), '13.04.002': (OK, 'E1', 'Champs personnalisés, aperçu, approbation par un tiers'),
    '13.04.003': (SIM, 'E1', 'Retours et suites par destinataire ; plateforme d’envoi simulée, retours saisis'), '13.05.001': (SIM, 'E1', 'Audience en masse depuis les factures, règles paramétrables ; ERP simulé'),
    '13.05.002': (SIM, 'E1', 'Rappel préventif et relances après échéance, messages et responsables par scénario ; ERP simulé'), '13.05.003': (SIM, 'E1', 'Réponses suivies ; paiements, contestations et engagements écartent la relance ; ERP simulé'),
    '13.06.002': (OK, 'E1', 'Messages, attentes, conditions de sortie, fréquence maximale ; envois simulés'), '13.06.003': (OK, 'E1', 'État des parcours, anomalies de diffusion, suspension motivée'),
    '13.07.001': (OK, 'B2', 'Canaux, thèmes et restrictions, par contact et par organisation'), '13.09.003': (OK, 'E2', 'Par organisation, segment et période'),
    '13.10.001': (OK, 'E1', 'Comparaison des campagnes, diffusion programmée'),
    '14.01.003': (OK, 'C4', 'Région, aéroport, terminal ou annexe, zone, espace et concessionnaire, avec niveau de performance visuel'), '14.02.001': (SIM, 'A2', 'Familles réelles ; détail par article simulé, COSMOS ne remontant ici que les familles'),
    '14.02.003': (OK, 'A2', 'Un même produit comparé entre aéroports ou points de vente, sur deux années'), '14.03.003': (OK, 'A2', 'Hausses, baisses, ruptures ; alertes sur les ventes, les redevances et l’écart au budget ; seuil paramétrable'),
    '14.04.001': (SIM, 'A2', 'Mois et périodes commerciales calculés ; profil par jour simulé'), '14.04.002': (OK, 'A2', 'CA, quantités et composition ; périmètre constant hors ouvertures, fermetures et points de vente modifiés par avenant'),
    '14.04.003': (OK, 'A2', 'Pics et creux repris dans les recommandations et la synthèse de revue'), '14.06.001': (OK, 'F6', 'Activité, emplacement, surface, durée d’exploitation et trafic de l’aéroport, tous paramétrables'),
    '14.07.002': (OK, 'A2', 'Par point de vente et par famille, à 3 mois ; saisonnalité, trafic et dépense par passager ; erreur constatée affichée'), '14.07.004': (OK, 'A2', 'Rang, écart au groupe, évolution sur quatre trimestres, carte'),
    '14.08.001': (OK, 'A2', 'Recommandations calculées : assortiment, panier, saison, surface'), '14.09.001': (OK, 'A2', 'Synthèse générée : mensuel et cumul, N-1, familles en tête et en retrait, écarts, rang ; export Excel et PDF'),
    '14.10.002': (OK, 'A2', 'Avancement, retards, commentaires, pièces, porteur prévenu'), '14.10.003': (OK, 'A2', 'Avant et après face à des témoins, limite de l’estimation indiquée'),
    # --- lot 5 : portail, sécurité et transverse
    '15.01.001': (OK, 'F1', 'Périmètre par point de vente pour chaque utilisateur du portail'), '15.01.002': (OK, 'F1', 'Rôles Gestionnaire, Déclarant, Lecteur ; mot de passe et double facteur en mode sécurisé'),
    '15.01.003': (OK, 'F1', 'Connexions, rubriques consultées et opérations'), '15.06.002': (OK, 'P10', 'Conversations libres avec l’Office, en plus des demandes suivies'),
    '15.08.003': (OK, 'P6', 'Objectif partagé, atteinte, rythme attendu, rang parmi des comparables anonymes'), '11.05.002': (OK, 'D2', 'Questions, pièces, vérifications et corrections, côté Office et côté portail'),
    '16.01.002': (OK, 'A1', 'Liste à valider, réaffectation motivée, datée et tracée'), '16.02.002': (SIM, 'F7', 'Application, e-mail, SMS par catégorie et par utilisateur ; e-mail et SMS simulés'),
    '03.05.001': (SIM, 'B3', 'Rappel la veille par les canaux choisis ; e-mail et SMS simulés'), '17.05.003': (SIM, 'F2', 'Notifications par canal selon les préférences ; envois simulés'),
    '17.08.001': (PART, 'F2', 'Alertes du navigateur tant que l’application est ouverte ; rien quand elle est fermée'), '17.08.002': (OK, 'F7', 'Canaux, rythme et catégories coupées, par utilisateur'),
    '17.08.003': (OK, 'F7', 'Mode discret : aucun contenu hors de l’application'), '17.01.002': (OK, 'F2', 'Favoris et fiches récentes sur l’écran mobile'),
    '17.09.003': (OK, 'B1', 'Conflit détecté champ par champ à l’enregistrement, rien n’est écrasé ; hors ligne limité aux visites'),
    '17.10.001': (OK, 'F7', 'Mot de passe, verrouillage, double facteur, sessions ; annuaire d’entreprise non raccordé'), '17.10.003': (PART, 'F7', 'Perte ou vol déclarés, sessions fermées, incident suivi ; pas de contrôle de conformité des terminaux'),
    '16.03.001': (OK, 'B9', 'Recherche par nom, mots-clés, description, organisation et catégorie'), '16.03.002': (OK, 'B9', 'Versions, partage au portail, accès restreint par profil'),
    '16.03.003': (SIM, 'B9', 'Versement au coffre documentaire avec référence et empreinte ; coffre simulé'), '16.07.001': (OK, 'F6', 'Droit d’export par profil et par domaine, appliqué par le serveur'),
    '16.07.002': (OK, 'F7', 'Délégations datées, revue périodique des habilitations, décisions tracées'), '16.09.001': (OK, 'F4', 'Import contrôlé (champs, doublons) ; export soumis au droit du profil et journalisé'),
    '16.11.003': (SIM, 'B1', 'Assistants paramétrables : objet, consigne, sources ; note composée par règles, sans modèle de langage'), '16.11.004': (OK, 'F7', 'Ouverture par profil, respect des droits, usages tracés, rien n’est écrit'),
    '16.12.001': (OK, 'F4', 'Correspondances, simulation à blanc, lots, rapport des rejets'), '16.12.002': (PART, 'F4', 'Comptes, contacts, leads et historique des échanges ; conventions et garanties à saisir'),
    '16.12.003': (OK, 'F4', 'Contrôles, dédoublonnage, rapport, validation par un tiers avant intégration'),
}
# --- clôture : exigences partielles fermées et exigences relues sur leur texte complet (lignes de suite comprises)
V3.update({
    '16.01.001': (OK, 'F6', 'Étapes, conditions et profils paramétrables : offres, conventions, pénalités contestées, coordonnées du portail'),
    '16.10.002': (OK, 'F6', 'Statuts ajoutés aux demandes et aux leads, règles de validation, affectation, indicateurs, automatismes'),
    '16.04.001': (OK, 'F4', 'Création et maintien de modèles de courrier, e-mail, notification, compte rendu et SMS'),
    '16.04.002': (OK, 'F4', 'Dix champs autorisés, remplis depuis le compte et le dossier : demande, facture, convention'),
    '16.04.003': (OK, 'F4', 'Brouillon, soumission, publication par une autre personne, historique des versions, droits d’usage par profil'),
    '16.05.002': (OK, 'A8', 'Synthèse de direction, de responsable d’aéroport et de gestionnaire de portefeuille, selon les droits et le périmètre'),
    '16.12.002': (OK, 'F4', 'Comptes, contacts, leads, échanges, conventions et garanties ; références et dates d’origine conservées'),
    '17.03.003': (OK, 'F2', 'Saisies préparées transmises à la connexion ; erreurs, essais, rejet et abandon selon les règles paramétrées'),
    '17.09.001': (OK, 'F2', 'Trousse limitée, chiffrée par un code, lisible sans réseau ; comptes rendus et notes préparés hors ligne'),
    '17.09.002': (OK, 'F2', 'Transmission au retour du réseau, journal des saisies réussies, en erreur, rejetées ou abandonnées'),
    '14.03.001': (SIM, 'A2', 'Deux axes croisés parmi treize, évolution sur un an, axes passagers réservés et tracés, cases masquées sous le seuil ; détail des tickets simulé'),
    '14.01.002': (SIM, 'A2', 'Zones chaudes et froides par période, ventes par passage, dictionnaire, classements ; ventes et fréquentation simulées'),
    '05.07.001': (OK, 'A7', 'État standard : volumes par axe, taux et délais à chaque étape, motifs d’abandon, contribution des campagnes, événements et canaux'),
    '06.08.001': (OK, 'A7', 'État standard : ouvertes, gagnées, perdues, reportées, à risque ; taux de passage ; écarts de valeur et d’échéance'),
    '08.05.003': (OK, 'A7', 'Comparaison par activité, aéroport, équipe et portefeuille'),
    '08.07.001': (OK, 'A7', 'État standard : objectifs, réalisations, pipeline, prévisions, contributrices, retards, tendance ; filtres, Excel, PDF, diffusion programmée'),
    '12.09.001': (OK, 'A7', 'État standard : volumes, délais, engagements de service, motifs récurrents, actions correctives, comparaisons ; Excel, PDF, diffusion'),
    '13.10.001': (OK, 'A7', 'État standard : résultats par axe, non distribués, désabonnements, événements, leads et opportunités, bilans ; Excel, PDF, diffusion'),
    '07.06.003': (OK, 'C5', 'Chaîne tracée : consultation, candidatures, décision, convention de l’attributaire, début d’exploitation'),
    '11.07.002': (SIM, 'F3', 'Contenu transmis consultable : convention, avenant, client, période, loyer, taux, minimum garanti, CA validé ; ERP simulé'),
})
if __name__ == '__main__':
    R = json.load(open(F, encoding='utf-8')); vus = set()
    for x in R:
        if x['r'] in V3: x['s'], x['e'], x['n'] = V3[x['r']]; x['v'] = 3; vus.add(x['r'])
    assert vus == set(V3), set(V3) - vus
    json.dump(R, open(F, 'w', encoding='utf-8'), ensure_ascii=False)
    print(len(R), dict(collections.Counter(x['s'] for x in R)))
