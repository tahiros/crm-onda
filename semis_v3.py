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
    semer_b(x, pose); semer_c(x, pose); semer_d(x, pose); semer_f(x, pose)


def semer_b(x, pose):
    """Lot 2 : références ERP du catalogue, hiérarchie des équipes, parcours des leads, consultations, prévisions."""
    for i, p in enumerate(sorted(x.liste('catalogue'), key=lambda p: p['id'])): p['codeERP'] = None if i == 4 else f'PREST-{100 + i * 10}'; pose(x, 'catalogue', p)
    for u in x.liste('users'):
        if not u.get('compte'): u['superieur'] = None if u['id'] == 'u2' else 'u2' if u['id'] in ('u1', 'u7', 'u3', 'u4') else None; pose(x, 'users', u)
    ordre = ['Nouveau', 'En qualification', 'Qualifié', 'Converti']
    for k, l in enumerate(sorted(x.liste('leads'), key=lambda l: l['id'])):
        d0 = datetime.fromisoformat(l['recu'] + 'T09:00'); cible = l['statut']; etapes = ordre[:ordre.index(cible) + 1] if cible in ordre else ['Nouveau', 'En qualification', cible]
        l['parcours'] = [{'date': (d0 + timedelta(days=i * (2 + k % 3), hours=i * 3)).isoformat(timespec='minutes'), 'statut': s, 'par': l.get('resp') or 'u1'} for i, s in enumerate(etapes)]
        l['interlocuteurs'] = [{'nom': l['nom'], 'fonction': 'Gérant', 'email': l.get('email', ''), 'tel': l.get('tel', '')}]; l['implantations'] = [{'aeroport': l.get('aeroport') or '', 'zone': 'Départs sous douane', 'surface': '20 à 60 m²'}] if l.get('aeroport') else []; l['affectations'] = []; pose(x, 'leads', l)
    cons = sorted(x.liste('consultations'), key=lambda k: k['id']); cs = [c for c in sorted(x.liste('comptes'), key=lambda c: c['id']) if c['statut'] in ('Actif', 'Prospect')]
    for n, k in enumerate(cons):
        k['interesses'] = [{'compte': c['id'], 'interet': ['Fort', 'Moyen', 'Faible'][i % 3], 'statut': ['Dossier retiré', 'Visite du site', 'Invité', 'Désisté'][i % 4], 'depuis': D(-50 + i), 'maj': H(-40 + i), 'par': 'u1'} for i, c in enumerate([c for c in cs if c['secteur'] == k['activite']][:4])]
        k['questions'] = [{'date': H(-35), 'compte': k['interesses'][0]['compte'] if k['interesses'] else None, 'question': 'La puissance électrique disponible permet-elle une cuisson sur place ?', 'reponse': 'Oui, 36 kVA sont disponibles ; l’extraction est à la charge du concessionnaire.', 'repondue': H(-33), 'diffusee': True, 'par': 'u1', 'reponduPar': 'u1'}]
        k['jalons'] = [{'nom': 'Lancement', 'date': k['lancement']}, {'nom': 'Fin des questions', 'date': (datetime.fromisoformat(k['limite']) - timedelta(days=10)).date().isoformat()}, {'nom': 'Réception des candidatures', 'date': k['limite'][:10]}, {'nom': 'Ouverture des plis', 'date': k['ouverture'][:10]}, {'nom': 'Analyse', 'date': (datetime.fromisoformat(k['ouverture']) + timedelta(days=15)).date().isoformat()}, {'nom': 'Décision', 'date': (datetime.fromisoformat(k['ouverture']) + timedelta(days=30)).date().isoformat()}]
        k['mode'] = 'Consultation'; pose(x, 'consultations', k)
    opps = sorted(x.liste('opps'), key=lambda o: o['id']); cts = x.liste('contacts')
    for o in opps:
        p = [q for q in cts if q['compte'] == o['compte']][:2]; o['contacts'] = [{'contact': q['id'], 'role': q.get('role') or 'Décision'} for q in p]; o['equipeRoles'] = [{'user': u, 'role': 'Responsable commercial' if u == o['resp'] else 'Contributeur'} for u in o.get('equipe', [o['resp']])]
        o['devise'] = 'MAD'; o['hypotheses'] = ''; o['revisions'] = []; o['consultation'] = next((k['id'] for k in cons if not k.get('decision') and k['aeroport'] == o['aeroport'] and k['activite'] == o['activite'] and o['etape'] not in ('Gagnée', 'Perdue')), None)
    ouv = [o for o in opps if o['etape'] not in ('Gagnée', 'Perdue')]
    if len(ouv) >= 3:
        ouv[0]['revisions'] = [{'date': H(-12), 'champ': 'Date de clôture', 'avant': D(-5), 'apres': ouv[0]['cloture'], 'par': ouv[0]['resp'], 'motif': 'Décision du client repoussée après son conseil', 'etape': ouv[0]['etape']}]
        ouv[1]['revisions'] = [{'date': H(-8), 'champ': 'Montant', 'avant': round(ouv[1]['montant'] * .8), 'apres': ouv[1]['montant'], 'par': ouv[1]['resp'], 'motif': 'Surface étendue à la demande du client', 'etape': ouv[1]['etape']}]
        ouv[2]['recurrent'] = {'montant': round(ouv[2]['montant'] / 60), 'periodicite': 'Mensuelle', 'duree': 5}; ouv[2]['hypotheses'] = 'Loyer de marché de la zone, taux d’occupation de 100 % dès l’ouverture.'
    for o in opps: pose(x, 'opps', o)
    det = [{'id': o['id'], 'nom': o['nom'], 'montant': round(o['montant'] * (.8 if i == 1 else 1)), 'proba': max(10, o['proba'] - (25 if i == 0 else 0)), 'cloture': D(-5) if i == 0 else o['cloture'], 'etape': o['etape'], 'resp': o['resp']} for i, o in enumerate(ouv) if i != 3]
    pose(x, 'previsions', {'id': 'PV2', 'date': D(-15), 'total': sum(q['montant'] for q in det), 'pondere': round(sum(q['montant'] * q['proba'] / 100 for q in det)), 'commentaire': 'Revue de mi-mois', 'par': 'u2', 'gele': True, 'detail': det})
    pose(x, 'previsions', {'id': 'PV3', 'date': D(-4), 'total': sum(o['montant'] for o in ouv), 'pondere': round(sum(o['montant'] * o['proba'] / 100 for o in ouv)), 'commentaire': 'Revue de fin de mois', 'par': 'u2', 'gele': True, 'detail': [{'id': o['id'], 'nom': o['nom'], 'montant': o['montant'], 'proba': o['proba'], 'cloture': o['cloture'], 'etape': o['etape'], 'resp': o['resp']} for o in ouv]})
    if ouv: pose(x, 'ajustements', {'id': f'AJ-{ouv[0]["resp"]}-{ouv[0]["cloture"][:4]}-T{(int(ouv[0]["cloture"][5:7]) - 1) // 3 + 1}', 'resp': ouv[0]['resp'], 'trimestre': f'{ouv[0]["cloture"][:4]}-T{(int(ouv[0]["cloture"][5:7]) - 1) // 3 + 1}', 'calcule': round(ouv[0]['montant'] * ouv[0]['proba'] / 100), 'ajuste': round(ouv[0]['montant'] * ouv[0]['proba'] / 100 * .85), 'hypothese': 'Une affaire risque de glisser au trimestre suivant', 'date': H(-3), 'par': ouv[0]['resp'], 'historique': []})
    for o in x.liste('objectifs'): o.setdefault('periode', str(date.today().year)); o.setdefault('type', 'Quantitatif'); o.setdefault('parent', None); pose(x, 'objectifs', o)
    pose(x, 'objectifs', {'id': 'OB20', 'nom': 'Relation de confiance avec les opérateurs stratégiques', 'indicateur': 'Qualitatif', 'type': 'Qualitatif', 'perimetre': {'categorie': 'Stratégique'}, 'cible': 3, 'unite': 'niveau', 'statut': 'Publié', 'resp': 'u2', 'versions': [], 'justification': '', 'periode': str(date.today().year), 'parent': None, 'evaluations': [{'date': H(-60), 'par': 'u2', 'niveau': 2, 'commentaire': 'Revues tenues, mais plans d’action peu suivis.'}]})


def semer_c(x, pose):
    """Lot 3 : annulations et retours, parties et modalités des conventions, états des lieux détaillés, visites, enquêtes, abonnements."""
    import actions_v3c as C
    pdvs = sorted(x.liste('pdvs'), key=lambda p: p['id']); rang = {p['id']: i for i, p in enumerate(pdvs)}; ms = sorted({v['mois'] for v in x.liste('ventes')})
    for v in x.liste('ventes'):
        k = rang.get(v['pdv'], 0); v['annulations'] = round(v['tickets'] * (4 + k % 5) / 1000); v['retours'] = round(v['tickets'] * (6 + k % 7) / 1000)
        if k == 6 and v['mois'] == ms[-2]: v['retours'] = round(v['tickets'] * .09)        # un mois de retours anormalement élevés
        pose(x, 'ventes', v)
    cs = {c['id']: c for c in x.liste('comptes')}
    for i, v in enumerate(sorted(x.liste('conventions'), key=lambda v: v['id'])):
        c = cs.get(v['compte'], {}); v['parties'] = [{'role': 'Contractant', 'compte': v['compte'], 'depuis': v['debut']}, {'role': 'Client facturé', 'compte': c.get('parent') or v['compte'], 'depuis': v['debut']}]
        v['modalites'] = {'periodicite': v.get('periodicite', 'Mensuelle'), 'echeanceJour': 10, 'base': 'Mois civil', 'indexationType': 'Taux fixe', 'indexationDate': 'Date anniversaire', 'particulieres': '', 'maj': v['debut'], 'par': 'u1'}
        v['clauses'] = v.get('clauses') or []; v['edlHistorique'] = []
        if i < 6:
            for e in v['edl']:
                if e['type'] == 'Entrée': e['points'] = [{'element': el, 'etat': 'Bon' if (i + j) % 4 else 'Usage normal', 'commentaire': ''} for j, el in enumerate(C.ELEMENTS_EDL)]
        for g in v['garanties']: g.setdefault('evenements', [{'date': v['debut'] + 'T10:00', 'type': 'Constitution', 'par': 'u1', 'motif': 'Garantie remise à la signature', 'montant': None, 'document': None, 'resp': 'u1'}])
        pose(x, 'conventions', v)
    gr = sorted(x.liste('grilles'), key=lambda g: g['id'])
    for i, p in enumerate([p for p in pdvs if p['statut'] == 'Ouvert'][3:6]):
        g = gr[0 if p['activite'] == 'Restauration' else -1]; d = H(3 + i * 4, 10 + i); vid = f'VS-00{i+1}'
        pose(x, 'visites', {'id': vid, 'pdv': p['id'], 'compte': p['compte'], 'grille': g['id'], 'date': d, 'controleur': 'u7' if p['aeroport'] in ('TNG', 'FEZ', 'NDR', 'OUD') else 'u1', 'statut': 'Planifiée', 'type': 'Visite de contrôle', 'controle': None, 'par': 'u1', 'cree': H(-2)})
        pose(x, 'activites', {'id': 'A-' + vid, 'type': 'Visite', 'objet': f'Contrôle de {p["enseigne"]} ({g["nom"].lower()})', 'compte': p['compte'], 'date': d, 'resp': 'u1', 'statut': 'Prévu', 'priorite': 'Moyenne', 'resultat': '', 'compteRendu': '', 'lien': '#/controles', 'canal': 'Terrain'})
    Q = {q['id']: q for q in C.cfg(x, 'questionnaires')}
    for i, r in enumerate(sorted(x.liste('reclamations', lambda r: r.get('resolue')), key=lambda r: r['id'])[:4]):
        q = C.questionnaire_pour(x, r)
        if not q: continue
        vals = [('Oui' if i % 3 else 'Non') if z['echelle'] == 'Oui/Non' else (4 - i % 3 if z['echelle'] == '1-5' else 8 - 2 * (i % 3)) for z in q['questions']]; nt = [100 if v == 'Oui' else 0 if v == 'Non' else v * 20 if z['echelle'] == '1-5' else v * 10 for v, z in zip(vals, q['questions'])]; n = round(sum(nt) / len(nt))
        r['enquete'] = {'questionnaire': q['id'], 'nom': q['nom'], 'reponses': [{'question': z['texte'], 'echelle': z['echelle'], 'valeur': v} for z, v in zip(q['questions'], vals)], 'note': n, 'motif': 'Délai trop long' if n < 60 else None, 'commentaire': 'Réponse arrivée trop tard pour notre week-end de forte affluence.' if n < 60 else 'Traitement rapide, merci.', 'date': r['resolue'], 'par': r.get('resp') or 'u1', 'canal': 'Saisie interne'}
        pose(x, 'reclamations', r)
    import calculs
    pose(x, 'abonnements', {'id': 'AB-001', 'etat': 'reclamations', 'nom': 'Demandes et réclamations', 'frequence': 'Hebdomadaire', 'jour': 0, 'destinataires': ['u2', 'u3'], 'format': 'Lien', 'actif': True, 'prochain': calculs.prochaine_diffusion('Hebdomadaire', 0), 'cree': H(-30), 'par': 'u2', 'dernier': H(-6, 7), 'envois': [{'date': H(-6, 7), 'periode': 'Situation de la semaine', 'resume': '5 demande(s) en cours, 1 escaladée(s)', 'destinataires': 2}]})
    pose(x, 'abonnements', {'id': 'AB-002', 'etat': 'pipeline', 'nom': 'Portefeuille d’affaires et prévisions', 'frequence': 'Mensuelle', 'jour': 1, 'destinataires': ['u2'], 'format': 'Excel', 'actif': True, 'prochain': calculs.prochaine_diffusion('Mensuelle', 1), 'cree': H(-45), 'par': 'u2', 'envois': []})


def semer_d(x, pose):
    """Lot 4 : campagne suivie de bout en bout, liste de diffusion, relances, parcours, préférences, revue."""
    import actions_v3d as M
    for s in x.liste('segments'): s.setdefault('executions', [{'date': H(-20), 'volume': len(M.S.membres(x, s)), 'par': 'u4', 'criteres': ''}]); pose(x, 'segments', s)
    pose(x, 'segments', {'id': 'S4', 'nom': 'Comptes peu engagés', 'regles': [['engagement', '<', 60], ['statut', '=', 'Actif']], 'type': 'Dynamique', 'cree': D(-15), 'executions': []})
    pose(x, 'segments', {'id': 'S5', 'nom': 'Invités de la rencontre annuelle (liste figée)', 'regles': [['categorie', '=', 'Stratégique']], 'type': 'Statique', 'cree': D(-25), 'membres': [c['id'] for c in x.liste('comptes') if c.get('categorie') == 'Stratégique'], 'fige': H(-25), 'executions': [{'date': H(-25), 'volume': 4, 'par': 'u4', 'criteres': ''}]})
    for k in x.liste('campagnes'):
        deb = date.fromisoformat(k['debut'][:10]); fin = k['statut'] == 'Terminée'
        k['etapes'] = [{'nom': n, 'type': t, 'resp': 'u2' if t == 'Approbation' else k['resp'], 'date': (deb + timedelta(days=j)).isoformat(), 'statut': ('Approuvé' if t == 'Approbation' else 'Fait') if fin or j < 0 else 'À faire', 'commentaire': ''} for n, t, j in M.PLAN_CAMPAGNE]
        k['decisions'] = [{'date': H(-50), 'par': k['resp'], 'texte': 'Plan de préparation créé'}, {'date': H(-44), 'par': 'u2', 'texte': 'Approbation du message : approuvé'}]; k['redacteur'] = k['resp']; k['theme'] = 'Offres d’espaces' if fin else 'Événements'
        if fin and not k.get('envois'): k['envois'] = [p['id'] for p in sorted(x.liste('contacts'), key=lambda p: p['id'])[:12]]
        k['retours'] = [{'contact': c, 'type': t, 'date': H(-30 + i), 'note': n, 'par': k['resp'], 'suite': None} for i, (c, t, n) in enumerate(zip(k.get('envois') or [], ['Ouvert', 'Clic', 'Réponse', 'Ouvert', 'Désabonnement', 'Ouvert', 'Réponse'], ['', '', 'Souhaite visiter l’espace CMN-DD', '', '', '', 'Demande le barème']))] if fin else []
        pose(x, 'campagnes', k)
    pose(x, 'campagnes', {'id': 'K0H', 'nom': 'Invitation à la rencontre de printemps', 'type': 'Invitation', 'canal': 'E-mail', 'segment': 'S1', 'objectif': 'Réunir les concessionnaires stratégiques', 'debut': D(-200), 'fin': D(-185), 'budget': 25000, 'resp': 'u4', 'redacteur': 'u4', 'statut': 'Terminée', 'theme': 'Événements', 'objetMessage': 'Rencontre de printemps', 'message': 'Bonjour {contact},\n\nNous serions heureux de vous compter parmi nous.', 'stats': {'cibles': 46, 'envoyes': 44, 'delivres': 43, 'ouverts': 30, 'clics': 14, 'reponses': 9, 'desabonnes': 0}, 'envois': [], 'retours': [], 'etapes': [], 'decisions': [{'date': H(-205), 'par': 'u2', 'texte': 'Approbation du message : approuvé'}], 'bilan': 'Bonne participation, format à reconduire.'})
    cts = sorted(x.liste('contacts'), key=lambda p: p['id'])
    pose(x, 'listes', {'id': 'LD-001', 'nom': 'Décideurs des comptes stratégiques', 'segment': 'S1', 'membres': [{'type': 'contact', 'id': p['id']} for p in cts if p.get('principal')][:8], 'cree': H(-18), 'par': 'u4', 'historique': [{'date': H(-18), 'par': 'u4', 'texte': '8 destinataire(s) tirés du segment'}]})
    if len(cts) > 9: cts[9]['neJamaisContacter'] = True; cts[9]['restrictions'] = 'Ne souhaite recevoir aucune sollicitation commerciale'; pose(x, 'contacts', cts[9])
    cs = sorted(x.liste('comptes'), key=lambda c: c['id'])
    if len(cs) > 6: cs[6]['preferences'] = {'canaux': ['email', 'portail'], 'themesRefuses': ['Événements'], 'aucuneSollicitation': False, 'note': 'Regrouper les envois en début de mois'}; pose(x, 'comptes', cs[6])
    ech = sorted([f for f in x.liste('factures') if f['paye'] < f['ttc'] and f['echeance'] < D(0)], key=lambda f: f['echeance'])
    for i, f in enumerate(ech[:3]):
        pose(x, 'relances', {'id': f'RL-00{i+1}', 'facture': f['id'], 'compte': f['compte'], 'scenario': 'SR2', 'scenarioNom': 'Première relance', 'date': H(-9 + i), 'montant': f['ttc'] - f['paye'], 'resp': 'u1', 'par': 'u4', 'statut': 'Répondue' if i < 2 else 'Envoyée', 'reponse': [{'type': 'Engagement', 'date': D(6), 'note': 'Virement prévu en fin de semaine prochaine', 'le': H(-7), 'par': 'u4'}, {'type': 'Contestation', 'date': '', 'note': 'Conteste la part variable', 'le': H(-6), 'par': 'u4'}, None][i]})
    ins = [{'compte': c['id'], 'etape': 2 if i % 2 else 1, 'entre': D(-6), 'prochain': D(1 if i % 2 else -1), 'statut': 'En cours', 'maj': D(-6), 'journal': [{'date': D(-6), 'texte': 'Message envoyé'}], 'dernierMessage': D(-6)} for i, c in enumerate([c for c in cs if c['statut'] == 'Actif'][:4])]
    pose(x, 'parcours', {'id': 'PC-001', 'nom': 'Relance des déclarations en retard', 'segment': 'S4', 'canal': 'E-mail', 'etapes': [{'type': 'message', 'texte': 'Bonjour {contact}, une déclaration de chiffre d’affaires de {societe} est attendue. Vous pouvez la déposer sur le portail.', 'jours': 0, 'condition': ''}, {'type': 'attente', 'texte': '', 'jours': 5, 'condition': ''}, {'type': 'condition', 'texte': '', 'jours': 0, 'condition': 'declaration_recue'}, {'type': 'message', 'texte': 'Bonjour {contact}, sauf erreur de notre part, la déclaration de {societe} n’est toujours pas déposée.', 'jours': 0, 'condition': ''}, {'type': 'attente', 'texte': '', 'jours': 7, 'condition': ''}, {'type': 'condition', 'texte': '', 'jours': 0, 'condition': 'declaration_recue'}, {'type': 'tache', 'texte': 'Appeler {societe} au sujet de sa déclaration en retard', 'jours': 0, 'condition': ''}, {'type': 'sortie', 'texte': '', 'jours': 0, 'condition': ''}],
                         'frequenceJours': 3, 'reentree': True, 'actif': True, 'inscriptions': ins, 'anomalies': [{'date': D(-6), 'compte': cs[8]['id'] if len(cs) > 8 else cs[0]['id'], 'texte': 'Message non envoyé : canal refusé ou sollicitation interdite'}], 'cree': H(-12), 'par': 'u4', 'dernierPassage': D(-1), 'journal': [{'date': H(-12), 'par': 'u2', 'texte': 'Activé'}]})
    pose(x, 'parcours', {'id': 'PC-002', 'nom': 'Accueil d’un nouveau concessionnaire', 'segment': 'S1', 'canal': 'E-mail', 'etapes': [{'type': 'message', 'texte': 'Bienvenue {contact}. Voici comment déclarer votre chiffre d’affaires sur le portail.', 'jours': 0, 'condition': ''}, {'type': 'attente', 'texte': '', 'jours': 14, 'condition': ''}, {'type': 'tache', 'texte': 'Faire le point d’installation avec {societe}', 'jours': 0, 'condition': ''}], 'frequenceJours': 3, 'reentree': False, 'actif': False, 'inscriptions': [], 'anomalies': [], 'cree': H(-5), 'par': 'u4', 'journal': []})
    for r in x.liste('revues'): r.setdefault('actions', [{'nom': 'Tester une caisse mobile pendant deux mois', 'resp': 'Concessionnaire', 'porteur': 'u1', 'fin': D(-8), 'statut': 'En cours', 'commentaire': 'Matériel commandé', 'piece': None, 'suivi': []}, {'nom': 'Étudier un second point d’encaissement', 'resp': 'ONDA', 'porteur': 'u1', 'fin': D(20), 'statut': 'À faire', 'commentaire': '', 'piece': None, 'suivi': []}]); r.setdefault('statut', 'Partagée'); pose(x, 'revues', r)
    pose(x, 'objectifsPortail', {'id': f'OP-C003-{date.today().year}', 'compte': 'C003', 'annee': date.today().year, 'cible': 150_000_000, 'note': 'Convenu en revue annuelle', 'par': 'u1', 'date': H(-40)})
    for r in x.liste('recos'): r.setdefault('cle', None); r.setdefault('origine', 'Saisie'); r.setdefault('levier', 'Assortiment'); pose(x, 'recos', r)


def semer_f(x, pose):
    """Clôture de la version 3 : motifs et actions correctives des demandes, statut ajouté, bibliothèque de modèles avec versions, périmètre d'aéroports, bilan de campagne, journal de synchronisation."""
    import json, extensions
    def maj(t, r): extensions.S.BD.execute('UPDATE rec SET json=? WHERE type=? AND id=?', (json.dumps(r, ensure_ascii=False), t, r['id']))   # met à jour sans déplacer la fiche dans les listes
    MOTS = [('climatisation', 'Panne ou défaut technique'), ('éclairage', 'Panne ou défaut technique'), ('redevance', 'Écart de facturation'), ('factur', 'Écart de facturation'), ('avenant', 'Document contractuel'), ('prix', 'Prix et affichage'), ('attente', 'Attente et accueil'), ('livraison', 'Accès et logistique'), ('servi', 'Qualité du produit ou du service'), ('horaires', 'Information pratique')]
    for r in x.liste('reclamations'):
        r.setdefault('motif', next((m for k, m in MOTS if k in r['objet'].lower()), 'Autre motif')); r.setdefault('correctives', [])
        if r['id'] == 'R001': r['correctives'] = [{'action': 'Remplacer le groupe de climatisation du local', 'resp': 'u1', 'echeance': D(5), 'statut': 'En cours', 'cree': H(-2), 'par': 'u1', 'suivi': 'Devis accepté, intervention planifiée'}]
        if r['id'] == 'R003': r['correctives'] = [{'action': 'Mettre en place une astreinte pour l’éclairage des zones commerciales', 'resp': 'u7', 'echeance': D(-2), 'statut': 'À faire', 'cree': H(-8), 'par': 'u1'}]
        if r['id'] == 'R007': r['correctives'] = [{'action': 'Réserver un créneau de livraison avant 7 h', 'resp': 'u1', 'echeance': D(-18), 'statut': 'Terminée', 'cree': H(-21), 'par': 'u1', 'suivi': 'Créneau en place depuis le 9 décembre', 'maj': H(-18)}]
        if r['id'] == 'R008' and r['statut'] == 'En instruction': r['statut'] = 'En expertise technique'; r['fil'].append({'date': H(-1), 'par': 'u7', 'texte': 'Statut : En expertise technique', 'public': False, 'systeme': True})
        maj('reclamations', r)
    for m in x.liste('modeles'):
        m.setdefault('usage', []); m.setdefault('versions', []); m.setdefault('brouillon', None); m.setdefault('redacteur', 'u4'); m.setdefault('publiePar', 'u2'); m.setdefault('publieLe', H(-120))
        if m['id'] == 'M3' and m['version'] == 1: m['versions'] = [{'v': 1, 'objet': 'Attestation d’assurance', 'texte': 'Bonjour,\n\nVotre attestation « {objet} » arrive à échéance. Merci de nous transmettre son renouvellement.', 'jusquAu': H(-40), 'redacteur': 'u4', 'publiePar': 'u2', 'publieLe': H(-200)}]; m['version'] = 2; m['publieLe'] = H(-40); m['motif'] = 'Objet du message plus explicite'
        if m['id'] == 'M5': m['brouillon'] = {'objet': 'Facture {reference} échue depuis le {echeance}', 'texte': 'Bonjour,\n\nSauf erreur de notre part, la facture {reference} de {montant}, échue le {echeance}, reste à régler pour {societe}. Merci de nous indiquer la date de paiement prévue.\n\n{responsable}', 'par': 'u4', 'date': H(-1), 'motif': 'Rappeler le montant et l’échéance dans le message', 'statut': 'À valider', 'soumis': H(-1)}
        maj('modeles', m)
    base = {'usage': [], 'versions': [], 'brouillon': None, 'version': 1, 'statut': 'Publié', 'redacteur': 'u4', 'publiePar': 'u2', 'publieLe': H(-60)}
    pose(x, 'modeles', {'id': 'M6', 'nom': 'Compte rendu de visite', 'canal': 'Compte rendu', 'objet': 'Visite de {societe} du {date}', 'texte': 'Participants : {contact}, {responsable}\n\nPoints abordés :\n\nDécisions :\n\nActions à mener, responsables et échéances :', **base})
    pose(x, 'modeles', {'id': 'M7', 'nom': 'Courrier de mise en demeure', 'canal': 'Courrier', 'objet': 'Mise en demeure, facture {reference}', 'texte': '{societe}\nÀ l’attention de {contact}\n\nLe {date}\n\nMadame, Monsieur,\n\nMalgré nos relances, la facture {reference} d’un montant de {montant}, échue le {echeance}, demeure impayée. Nous vous mettons en demeure de la régler sous huit jours.\n\n{responsable}', **{**base, 'usage': ['directeur', 'admin']}})
    pose(x, 'modeles', {'id': 'M8', 'nom': 'Rappel de rendez-vous', 'canal': 'Notification', 'objet': 'Rendez-vous avec {societe}', 'texte': 'Rappel : rendez-vous avec {contact} ({societe}) à préparer. Dossier : {reference}.', **base})
    import actions_v3f as F
    for t, ouvert in (('offres', lambda r: r['statut'] == 'En validation'), ('conventions', lambda r: r['statut'] == 'Validation')):
        for r in x.liste(t, ouvert): r.setdefault('circuit', F.etapes_de(x, t, r)); maj(t, r)
    u = x.get('users', 'u7'); u.setdefault('aeroports', ['NDR', 'OUD', 'TNG']); maj('users', u)
    k = x.get('campagnes', 'K001', False)
    if k: k.setdefault('bilan', 'Douze demandes d’information, trois leads qualifiés.'); k.setdefault('enseignements', 'Le message envoyé le mardi matin est deux fois plus ouvert que celui du vendredi. Les contacts sans prénom répondent peu.'); k.setdefault('ameliorations', 'Compléter les prénoms manquants avant la prochaine vague. Envoyer le mardi. Proposer une visite de l’espace dans le message.'); maj('campagnes', k)
    pose(x, 'synchros', {'id': 'SY-demo-0001-u1', 'cle': 'demo-0001-u1', 'user': 'u1', 'type': 'echange', 'prepare': H(-3, 16), 'recu': H(-3, 18), 'essais': 1, 'resume': 'Point sur les travaux de la zone départs', 'statut': 'Réussie', 'message': 'Enregistrée dans l’historique du compte.', 'lien': ''})
    pose(x, 'synchros', {'id': 'SY-demo-0002-u1', 'cle': 'demo-0002-u1', 'user': 'u1', 'type': 'note', 'prepare': H(-30, 11), 'recu': H(-3, 18), 'essais': 1, 'resume': 'Note de terrain', 'statut': 'Rejetée', 'message': 'Saisie préparée il y a plus de 15 jours : elle n’est plus reprise automatiquement. Ressaisissez-la après vérification.', 'lien': ''})
    pose(x, 'opps', {'id': 'O013', 'nom': 'Distributeurs automatiques du hall public', 'compte': 'C005', 'aeroport': 'RAK', 'activite': 'Restauration', 'montant': 420000, 'etape': 'Proposition', 'proba': 40, 'cloture': D(-6), 'resp': 'u7', 'besoin': 'Six distributeurs de boissons et d’encas', 'prochaine': 'Relancer la direction du concessionnaire', 'motif': '', 'cree': D(-110), 'espace': None, 'equipe': ['u7'], 'convention': None,
                     'historique': [{'date': D(-110), 'etape': 'Identification', 'par': 'u7', 'montant': 600000}, {'date': D(-80), 'etape': 'Qualification', 'par': 'u7', 'montant': 600000}, {'date': D(-70), 'etape': 'Proposition', 'par': 'u7', 'montant': 420000}],
                     'revisions': [{'date': H(-70), 'champ': 'Montant', 'avant': 600000, 'apres': 420000, 'par': 'u7', 'motif': 'Périmètre ramené de neuf à six distributeurs', 'etape': 'Qualification'}, {'date': H(-45), 'champ': 'Date de clôture', 'avant': D(-40), 'apres': D(-20), 'par': 'u7', 'motif': 'Décision repoussée par le client', 'etape': 'Proposition'}, {'date': H(-21), 'champ': 'Date de clôture', 'avant': D(-20), 'apres': D(-6), 'par': 'u7', 'motif': 'Attente de l’accord du siège', 'etape': 'Proposition'}]})
