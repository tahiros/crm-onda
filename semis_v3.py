"""Jeu de données complémentaire de la version 3. Tout est fictif et déterministe."""
import copy
from datetime import date, datetime, timedelta


def H(n, h=10, mn=0): return datetime.combine(date.today() + timedelta(days=n), datetime.min.time()).replace(hour=h, minute=mn).isoformat(timespec='minutes')
def D(n): return (date.today() + timedelta(days=n)).isoformat()


COURRIELS = [  # (identifiant, jours, heure, expéditeur : index de contact ou adresse libre, objet, texte)
 ('ML-001', -6, 9, 0, 'Travaux dans la zone départs', 'Bonjour,\n\nNous avons appris que des travaux sont prévus devant notre boutique en février. Pouvez-vous nous confirmer les dates et les mesures prévues pour maintenir l’accès des passagers ?\n\nCordialement'),
 ('ML-002', -3, 15, 4, 'Demande de rendez-vous', 'Bonjour,\n\nNous souhaitons vous présenter notre nouveau concept de restauration rapide. Auriez-vous une disponibilité la semaine prochaine ?'),
 ('ML-003', -1, 11, ('h.bennis@atlas-saveurs.example', 'Hicham Bennis'), 'Candidature pour un espace à Rabat', 'Bonjour,\n\nNotre société exploite six points de vente de produits du terroir. Nous cherchons un local de 30 à 50 m² à l’aéroport de Rabat-Salé. Comment candidater ?'),
]
RELEVE = [
 ('ML-101', 0, 8, 2, 'Facture de novembre contestée', 'Bonjour,\n\nLa facture de novembre reprend un chiffre d’affaires supérieur à notre déclaration. Merci de nous indiquer la marche à suivre pour la rectifier.'),
 ('ML-102', 0, 9, 7, 'Attestation d’assurance renouvelée', 'Bonjour,\n\nVous trouverez ci-joint notre attestation de responsabilité civile renouvelée pour l’année à venir.'),
 ('ML-103', 0, 9, ('contact@maison-argan.example', 'Leïla Fassi'), 'Corner cosmétique à Marrakech', 'Bonjour,\n\nNous sommes une marque de cosmétiques à l’argan. Nous aimerions ouvrir un corner en zone départs à Marrakech. Qui pouvons-nous contacter ?'),
 ('ML-104', 0, 10, 11, 'Horaires pendant le ramadan', 'Bonjour,\n\nPouvez-vous nous confirmer les horaires d’ouverture attendus pendant le ramadan ? Nous devons organiser nos équipes.'),
 ('ML-105', 0, 10, 15, 'Participation à la rencontre annuelle', 'Bonjour,\n\nNous confirmons la présence de deux personnes à la rencontre annuelle des concessionnaires.'),
]
_CONTACTS = []


def _courriel(q, quand=None):
    i, j, h, de, objet, texte = q
    if isinstance(de, int):
        p = _CONTACTS[de % len(_CONTACTS)] if _CONTACTS else {'email': 'inconnu@exemple.example', 'nom': 'Inconnu'}; ad, nom = p['email'], p['nom']
    else: ad, nom = de
    return {'id': i, 'de': ad, 'deNom': nom, 'a': 'commercial@onda.example', 'objet': objet, 'texte': texte, 'date': quand or H(j, h), 'pj': ['Attestation RC.pdf'] if 'ci-joint' in texte else []}


def boite(maintenant, contacts=None):
    """Messages que la relève de la boîte partagée fera arriver, dans l'ordre."""
    global _CONTACTS
    if contacts: _CONTACTS = sorted(contacts, key=lambda p: p['id'])
    return [_courriel(q, maintenant) for q in RELEVE]


def semer(x, pose):
    import actions_v3 as A
    global _CONTACTS
    cts = x.liste('contacts'); _CONTACTS = sorted(cts, key=lambda p: p['id']); cs = {c['id']: c for c in x.liste('comptes')}; par = {}
    for p in _CONTACTS: par.setdefault(p['compte'], []).append(p)
    # comptes : rôles datés, classifications, liens transverses
    for i, c in enumerate(sorted(cs.values(), key=lambda c: c['id'])):
        c['rolesDates'] = [{'role': r, 'debut': c.get('cree', ''), 'fin': ''} for r in c.get('roles', [])]
        c['classes'] = {'typesConcessionnaire': [['Opérateur international', 'Opérateur national', 'Franchisé', 'Artisan local'][i % 4]] if 'Concessionnaire' in c.get('roles', []) else [], 'importances': [['Clé', 'Important', 'Courant'][0 if c.get('categorie') == 'Stratégique' else 1 + i % 2]]}
        c['liens'] = []; c['evolutions'] = []; c['perso'] = {}
    if 'C004' in cs and 'C001' in cs: cs['C004']['liens'] = [{'compte': 'C001', 'nature': 'Franchisé de', 'depuis': D(-400)}]
    if 'C002' in cs: cs['C002']['rolesDates'].append({'role': 'Payeur', 'debut': D(-200), 'fin': D(-20)}); cs['C002']['evolutions'] = [{'date': H(-210), 'champ': 'Dénomination', 'avant': 'Atlas Restauration', 'apres': cs['C002']['nom'], 'par': 'u6', 'motif': 'Changement de raison sociale'}]; cs['C002']['anciensNoms'] = ['Atlas Restauration']
    for c in cs.values(): pose(x, 'comptes', c)
    # contacts : liens hiérarchiques, référent interne, rattachements multiples
    for cid, l in par.items():
        chef = next((p for p in l if p.get('principal')), l[0])
        for p in l:
            p['superieur'] = None if p is chef else chef['id']; p['referent'] = cs.get(cid, {}).get('resp'); p['rattachements'] = []
    if len(_CONTACTS) > 5 and 'C015' in cs and _CONTACTS[1]['compte'] != 'C015': _CONTACTS[1]['rattachements'] = [{'compte': 'C015', 'fonction': 'Administrateur du groupe', 'roles': ['Décision'], 'debut': D(-300), 'fin': ''}]
    for p in _CONTACTS: pose(x, 'contacts', p)
    # activités : une tâche partagée avec dépendance
    acts = sorted(x.liste('activites', lambda a: a['statut'] == 'Prévu'), key=lambda a: a['date'])
    if len(acts) >= 2:
        acts[1]['intervenants'] = ['u3', 'u7']; acts[1]['dependDe'] = [acts[0]['id']]; pose(x, 'activites', acts[1])
    # automatismes
    AU = [('AU1', 'Compte désactivé : clôturer les dossiers', 'comptes', 'statut', 'statut', '', 'Désactivé', 0, {}, 'tache', 'responsable', 'Clôturer les dossiers ouverts de {nom}', 3),
          ('AU2', 'Demande prioritaire : prévenir la direction', 'reclamations', 'creation', 'statut', '', '', 0, {'priorite': 'Haute'}, 'notification', 'role:directeur', 'Demande prioritaire {reference} : {objet}', 1),
          ('AU3', 'Plan d’action proche de son terme', 'plans', 'echeance', 'fin', '', '', 15, {}, 'notification', 'responsable', 'Le plan « {titre} » se termine le {fin}', 1),
          ('AU4', 'Affaire en négociation : préparer la convention', 'opps', 'statut', 'etape', '', 'Négociation', 0, {}, 'tache', 'responsable', 'Préparer le projet de convention pour {nom}', 5)]
    for i, n, o, q, ch, de, vers, j, si, a, dest, t, delai in AU:
        pose(x, 'automatismes', {'id': i, 'nom': n, 'objet': o, 'quand': q, 'champ': ch, 'de': de, 'vers': vers, 'jours': j, 'si': si, 'action': a, 'dest': dest, 'texte': t, 'delai': delai, 'modele': '', 'valeur': '', 'niveau': 'alerte', 'actif': True, 'declenchements': 0, 'journal': [], 'cree': H(-40), 'par': 'u6'})
    # messagerie : trois messages déjà relevés
    for q in COURRIELS:
        m = A.rattacher(x, {**_courriel(q), 'sens': 'Reçu', 'statut': 'À rattacher', 'compte': None, 'contact': None, 'lien': None, 'origine': 'Messagerie'}); pose(x, 'courriels', m)
    # un changement de paramétrage déjà déployé, pour montrer le circuit
    pose(x, 'changements', {'id': 'CH-001', 'cle': 'risque', 'libelle': 'Alertes de rétention', 'avant': {**A.cfg(x, 'risque'), 'baisseCA': 10}, 'apres': A.cfg(x, 'risque'), 'motif': 'Détecter plus tôt les baisses de chiffre d’affaires', 'statut': 'Déployé', 'auteur': 'u6', 'cree': H(-20, 9),
                            'test': {'controles': [{'ok': True, 'texte': 'Tous les réglages attendus sont présents'}], 'impact': ['2 compte(s) seraient classés en risque élevé'], 'reussi': True, 'date': H(-20, 9, 30), 'par': 'u6'}, 'validation': {'par': 'u2', 'date': H(-19, 14), 'avis': 'Validé', 'commentaire': 'Seuil cohérent avec la saisonnalité'}, 'deploye': {'par': 'u6', 'date': H(-19, 16)}, 'fil': []})
    # engagement : six relevés mensuels calculés à partir des données
    T = date.today().replace(day=1)
    for k in range(6, 0, -1):
        fin = (T - timedelta(days=30 * (k - 1) + 1)) if k > 1 else T - timedelta(days=1); m = fin.isoformat()[:7]
        for cid, v in A.indices(x, fin.isoformat()).items(): pose(x, 'engagements', {'id': f'EG-{cid}-{m}', 'compte': cid, 'mois': m, **v})
