"""Version 3, exploitation : conventions, garanties, agréments, états des lieux, contrôles, ventes, écarts, réclamations, diffusion des rapports."""
import base64, hashlib, json, os, re, secrets
from datetime import date, datetime, timedelta
import calculs, extensions as X
from extensions import action, avant, apres, cfg, iso, jour, dans, E, S
from actions_v3 import interne, texte, ok_date

X.CONFIG.update({
 'agrements': ('Agréments exigés par activité', {'Restauration': ['Agrément sanitaire'], 'Duty free': ['Agrément douanier'], 'Change et services financiers': ['Agrément de l’autorité de change'], 'Location de voitures': ['Autorisation d’exercer'], 'alerteJours': 60}, lambda v: isinstance(v, dict)),
 'controles': ('Visites de contrôle', {'delaiDefaut': 15, 'delais': {'Hygiène et propreté': 3, 'Prix affichés': 7}, 'notifier': True, 'frequenceJours': 90, 'seuilRetours': 5}, lambda v: isinstance(v, dict)),
 'questionnaires': ('Questionnaires de satisfaction', [
    {'id': 'QS1', 'nom': 'Traitement d’une demande de concessionnaire', 'population': 'Concessionnaire', 'categories': [], 'questions': [{'texte': 'La réponse a-t-elle résolu votre demande ?', 'echelle': 'Oui/Non'}, {'texte': 'Délai de traitement', 'echelle': '1-5'}, {'texte': 'Clarté des échanges', 'echelle': '1-5'}, {'texte': 'Recommanderiez-vous ce service ?', 'echelle': '0-10'}]},
    {'id': 'QS2', 'nom': 'Réclamation d’un passager', 'population': 'Passager', 'categories': ['Qualité de service'], 'questions': [{'texte': 'Êtes-vous satisfait de la réponse ?', 'echelle': '1-5'}, {'texte': 'Reviendriez-vous dans ce point de vente ?', 'echelle': 'Oui/Non'}]},
    {'id': 'QS3', 'nom': 'Demande de facturation', 'population': 'Concessionnaire', 'categories': ['Facturation'], 'questions': [{'texte': 'L’explication de la facture était-elle claire ?', 'echelle': '1-5'}, {'texte': 'Délai de traitement', 'echelle': '1-5'}]}], lambda v: isinstance(v, list)),
 'motifsInsatisfaction': ('Motifs d’insatisfaction', ['Délai trop long', 'Réponse incomplète', 'Problème non résolu', 'Manque de suivi', 'Ton des échanges'], lambda v: isinstance(v, list)),
})
X.NOUVEAUX.update({'visites': 'conventions', 'abonnements': 'activites'})
X.ESSAIS.update({
 'agrements': lambda x, v, ctl, impact: (ctl(isinstance(v.get('alerteJours'), (int, float)) and v['alerteJours'] > 0, 'Le délai d’alerte est un nombre de jours positif'), ctl(all(k == 'alerteJours' or (k in S.donnees.ACT and isinstance(l, list)) for k, l in v.items()), 'Chaque liste porte sur une activité connue'),
    impact.append(f'{sum(1 for c in x.liste("conventions") if c["statut"] == S.ACTIF and any(not any(calculs.norme(n) in calculs.norme(a["nature"]) for a in c["agrements"]) for n in (v.get(c["activite"]) or []) if isinstance(v.get(c["activite"]), list)))} convention(s) en vigueur auraient une autorisation manquante')),
 'controles': lambda x, v, ctl, impact: (ctl(all(isinstance(v.get(k), (int, float)) and v[k] > 0 for k in ('delaiDefaut', 'frequenceJours', 'seuilRetours')), 'Délai par défaut, fréquence et seuil de retours sont positifs'), ctl(isinstance(v.get('delais'), dict) and all(isinstance(j, (int, float)) and j > 0 for j in v['delais'].values()), 'Chaque délai par critère est positif'), impact.append('Les nouveaux délais s’appliquent aux contrôles enregistrés après le déploiement')),
 'questionnaires': lambda x, v, ctl, impact: (ctl(all(q.get('id') and q.get('nom') and q.get('population') in ('Concessionnaire', 'Passager', 'Tous') and isinstance(q.get('questions'), list) and q['questions'] for q in v), 'Chaque questionnaire a un code, un nom, une population et des questions'), ctl(len({q.get('id') for q in v}) == len(v), 'Aucun code en double'),
    ctl(all(z.get('texte') and z.get('echelle') in ('1-5', '0-10', 'Oui/Non', 'Texte') for q in v for z in q.get('questions') or []), 'Chaque question a un texte et une échelle reconnue'), ctl(any(not q.get('categories') and q.get('population') in ('Concessionnaire', 'Tous') for q in v), 'Un questionnaire général couvre les concessionnaires'), impact.append('Les enquêtes déjà remplies gardent leurs questions d’origine')),
 'motifsInsatisfaction': lambda x, v, ctl, impact: ctl(all(isinstance(m, str) and m.strip() for m in v) and len(set(v)) == len(v) and len(v) > 0, 'La liste contient des motifs distincts et non vides'),
})
ROLES_PARTIE = ['Contractant', 'Client facturé', 'Payeur', 'Bénéficiaire', 'Concessionnaire exploitant', 'Enseigne']
ELEMENTS_EDL = ['Sols', 'Murs et cloisons', 'Plafond et éclairage', 'Vitrine et façade', 'Installations électriques', 'Plomberie et extraction', 'Mobilier fixe', 'Enseigne', 'Compteurs']


def conv(x, i, droit='m'):
    interne(x); x.exige('conventions', droit); return x.get('conventions', i)


# ================================================================== parties, modalités, avenants de périmètre (10.02 à 10.04)
@avant('conventions')
def convention_avant(x, a, r):
    L = cfg(x, 'listes')
    for p in r.get('parties') or []:
        if p.get('role') not in ROLES_PARTIE or not x.get('comptes', p.get('compte'), False): raise E('Partie à la convention : rôle ou organisation inconnu.')
    for c in r.get('clauses') or []:
        if not c.get('titre') or c.get('type') not in ('Générale', 'Spécifique'): raise E('Chaque clause a un titre et une nature, générale ou spécifique.')
    if a is not None and a.get('clauses') != r.get('clauses') and r['statut'] not in ('Préparation', 'Instruction'): raise E('Les clauses d’une convention validée se modifient par avenant.', 403)
    if a is not None and a.get('edl') != r.get('edl'):
        for i, e in enumerate(r.get('edl') or []):
            av = (a.get('edl') or [None] * 99)[i] if i < len(a.get('edl') or []) else None
            if av is None or av.get('statut') != e.get('statut'):
                r.setdefault('edlHistorique', []).append({'date': iso(), 'type': e['type'], 'statut': e['statut'], 'par': x.user['id'] if x.user else 'système'})


@apres('conventions')
def convention_apres(x, a, r):
    """Chaque changement de statut d'un état des lieux prévient le responsable du compte et le concessionnaire."""
    if a is None or len(a.get('edlHistorique') or []) == len(r.get('edlHistorique') or []): return
    h = r['edlHistorique'][-1]; c = x.get('comptes', r['compte'], False) or {}; t = f'État des lieux de {h["type"].lower()} de {r["ref"]} : {h["statut"].lower()}'
    if c.get('resp'): x.notifie(c['resp'], t, '#/conventions/' + r['id'] + '/edl', 'info')
    for u in x.liste('users', lambda u: u.get('compte') == r['compte'] and u['actif']): x.notifie(u['id'], t, '#/portail/conventions', 'info')


@action
def modalites_convention(x, d):
    """Périodicité, jour d'échéance, base de calcul, indexation et conditions particulières de facturation."""
    v = conv(x, d['id'])
    if v['statut'] not in ('Préparation', 'Instruction') and not x.peut('conventions', 'v'): raise E('Après validation, les modalités se modifient par un responsable habilité.', 403)
    if d.get('periodicite') not in ('Mensuelle', 'Trimestrielle', 'Annuelle'): raise E('Périodicité inconnue.')
    j = int(d.get('echeanceJour') or 10)
    if not 1 <= j <= 28: raise E('Le jour d’échéance va de 1 à 28.')
    m = {'periodicite': d['periodicite'], 'echeanceJour': j, 'base': d.get('base') if d.get('base') in ('Mois civil', 'Période glissante', 'Année civile') else 'Mois civil', 'indexationType': d.get('indexationType') if d.get('indexationType') in ('Taux fixe', 'Indice des prix', 'Aucune') else 'Taux fixe', 'indexationDate': d.get('indexationDate') if d.get('indexationDate') in ('Date anniversaire', '1er janvier') else 'Date anniversaire', 'particulieres': texte(d.get('particulieres'), 800), 'maj': iso(), 'par': x.user['id']}
    v['modalites'] = m; v['periodicite'] = m['periodicite']; x.ecrit('conventions', v)


@action
def avenant_perimetre(x, d):
    """Avenant qui ne touche pas aux conditions financières : surface, espace, activité, horaires ou autres modalités d'exploitation."""
    v = conv(x, d['id'])
    if v['statut'] != S.ACTIF: raise E('Un avenant porte sur une convention en vigueur.')
    if any(a['statut'] == 'À valider' for a in v['avenants']): raise E('Un avenant attend déjà sa validation.')
    nat = d.get('nature')
    if nat not in ('Surface', 'Espace', 'Activité', 'Modalités d’exploitation'): raise E('Nature d’avenant inconnue.')
    c = v['conditions'][-1]; val = d.get('valeur')
    if nat == 'Surface' and (not isinstance(val, (int, float)) or val <= 0): raise E('Indiquez la nouvelle surface en m².')
    if nat == 'Espace':
        e = x.get('espaces', val)
        if e['statut'] != 'Disponible': raise E('L’espace choisi n’est pas disponible.')
    if nat == 'Activité' and val not in S.donnees.ACT: raise E('Activité inconnue.')
    if nat == 'Modalités d’exploitation' and not texte(val): raise E('Décrivez la modalité modifiée, par exemple les horaires.')
    v['avenants'].append({'n': len(v['avenants']) + 1, 'motif': texte(d.get('motif'), 300, 'Indiquez le motif.'), 'effet': ok_date(d.get('effet') or jour()), 'loyer': c['loyer'], 'taux': c['taux'], 'mg': c['mg'], 'indexation': c.get('indexation', 0), 'fin': v['fin'], 'statut': 'À valider', 'par': x.user['id'], 'cree': jour(), 'perimetre': {'nature': nat, 'valeur': val}})
    x.ecrit('conventions', v); x.notifie('directeur', f'Avenant de périmètre à valider sur {v["ref"]}', '#/conventions/' + v['id'], 'action')


def _valider_avenant(x, d):
    r = _valider_avenant.origine(x, d); v = x.get('conventions', d['id']); a = v['avenants'][-1]; p = a.get('perimetre')
    if not p or a['statut'] != 'Approuvé' or a.get('applique'): return r
    pdv = x.get('pdvs', v['pdv'], False) if v.get('pdv') else None; esp = x.get('espaces', v['espace'], False) if v.get('espace') else None
    if p['nature'] == 'Surface':
        for o, t in ((pdv, 'pdvs'), (esp, 'espaces')):
            if o: o['surface'] = p['valeur']; x.ecrit(t, o)
    elif p['nature'] == 'Activité':
        v['activite'] = p['valeur']
        if pdv: pdv['activite'] = p['valeur']; x.ecrit('pdvs', pdv)
    elif p['nature'] == 'Espace':
        nv = x.get('espaces', p['valeur'])
        if esp: esp.update(statut='À libérer', pdv=None, compte=None, convention=None); x.ecrit('espaces', esp)
        nv.update(statut='Loué', compte=v['compte'], pdv=v.get('pdv'), convention=v['id']); x.ecrit('espaces', nv); v['espace'] = nv['id']
        if pdv: pdv.update(espace=nv['id'], surface=nv['surface'], aeroport=nv['aeroport']); x.ecrit('pdvs', pdv)
    else:
        v.setdefault('exploitation', []).append({'date': a['effet'], 'texte': p['valeur'], 'avenant': a['n']})
        if pdv and re.search(r'\d{1,2}[:h]\d{0,2}', str(p['valeur'])): pdv['horaires'] = str(p['valeur'])[:40]; x.ecrit('pdvs', pdv)
    a['applique'] = iso(); v['conditions'][-1]['motif'] = f'Avenant {a["n"]} ({p["nature"].lower()}) : {a["motif"]}'; x.ecrit('conventions', v); return r


# ================================================================== garanties (10.06.002)
TRANSITIONS_GARANTIE = {'Constitution': (None, 'Constituée'), 'Renouvellement': ('Constituée', 'Constituée'), 'Mobilisation': ('Constituée', 'Mobilisée'), 'Reconstitution': ('Mobilisée', 'Constituée'), 'Mainlevée': ('Constituée', 'Levée')}


@action
def evenement_garantie(x, d):
    v = conv(x, d['id']); g = v['garanties'][int(d['index'])]; t = d.get('type')
    if t not in TRANSITIONS_GARANTIE: raise E('Événement de garantie inconnu.')
    de, vers = TRANSITIONS_GARANTIE[t]; st = g.get('statut') or 'Demandée'
    if de and st != de: raise E(f'« {t} » suppose une garantie {de.lower()} ; celle-ci est {st.lower()}.')
    if t == 'Constitution' and st == 'Constituée': raise E('Cette garantie est déjà constituée.')
    if t in ('Mobilisation', 'Mainlevée') and not x.peut('conventions', 'v'): raise E('La mobilisation et la mainlevée d’une garantie reviennent à un responsable habilité.', 403)
    m = d.get('montant')
    if t == 'Mobilisation' and (not isinstance(m, (int, float)) or not 0 < m <= g['montant']): raise E('Le montant mobilisé est positif et ne dépasse pas la garantie.')
    ev = {'date': iso(), 'type': t, 'par': x.user['id'], 'motif': texte(d.get('motif'), 400, 'Indiquez le motif.'), 'montant': m if t == 'Mobilisation' else None, 'document': d.get('document') or None, 'resp': d.get('resp') or x.user['id']}
    if t == 'Renouvellement': g['fin'] = ok_date(d.get('fin') or '', 'nouvelle échéance')
    if t == 'Mobilisation': g['mobilise'] = (g.get('mobilise') or 0) + m
    if t == 'Reconstitution': g['mobilise'] = 0
    g['statut'] = vers; g.setdefault('evenements', []).append(ev); x.ecrit('conventions', v); c = x.get('comptes', v['compte'])
    if t == 'Mobilisation': x.tache(f'Obtenir la reconstitution de la garantie de {c["nom"]}', c['id'], c['resp'], 15, '#/conventions/' + v['id'] + '/garanties'); x.message('M3', c['id'], {'objet': 'garantie mobilisée, à reconstituer'}, '#/conventions/' + v['id'])
    return {'statut': vers}


# ================================================================== assurances, agréments (10.07)
@action
def demander_renouvellement(x, d):
    """Demande au concessionnaire de renouveler une attestation ou un agrément, et suit la réponse."""
    v = conv(x, d['id']); l = d['liste']
    if l not in ('assurances', 'agrements'): raise E('Liste inconnue.')
    a = v[l][int(d['index'])]
    if a.get('demande') and a['demande'].get('statut') == 'Envoyée': raise E('Une demande de renouvellement est déjà en cours.')
    c = x.get('comptes', v['compte']); a['demande'] = {'le': iso(), 'par': x.user['id'], 'statut': 'Envoyée', 'limite': dans(int(d.get('delai') or 15))}
    if d.get('restriction'): a['restriction'] = texte(d['restriction'], 300)
    x.ecrit('conventions', v); x.message('M3', c['id'], {'objet': a['nature']}, '#/conventions/' + v['id']); x.tache(f'Suivre le renouvellement « {a["nature"]} » de {c["nom"]}', c['id'], c['resp'], int(d.get('delai') or 15), '#/conventions/' + v['id'] + '/garanties')
    for u in x.liste('users', lambda u: u.get('compte') == c['id'] and u['actif']): x.notifie(u['id'], f'À renouveler : {a["nature"]}', '#/portail/conventions', 'action')


@action
def controler_piece(x, d):
    """Statut de contrôle d'une attestation ou d'un agrément : conforme, non conforme, avec restriction d'exploitation éventuelle."""
    v = conv(x, d['id']); l = d['liste']
    if l not in ('assurances', 'agrements'): raise E('Liste inconnue.')
    a = v[l][int(d['index'])]
    if d.get('statut') not in ('Conforme', 'Non conforme', 'À compléter'): raise E('Statut de contrôle inconnu.')
    a['controle'] = {'statut': d['statut'], 'le': iso(), 'par': x.user['id'], 'commentaire': texte(d.get('commentaire'), 300)}; a['restriction'] = texte(d.get('restriction'), 300)
    if d.get('fin'): a['fin'] = ok_date(d['fin'], 'nouvelle échéance')
    if d['statut'] == 'Conforme' and a.get('demande'): a['demande']['statut'] = 'Satisfaite'
    x.ecrit('conventions', v)


def conformite(x, v):
    """Agréments exigés pour l'activité : présents, expirés, à renouveler ou manquants."""
    k = cfg(x, 'agrements'); T = jour(); lim = dans(int(k.get('alerteJours', 60))); out = []
    for n in k.get(v['activite'], []):
        a = next((q for q in v['agrements'] if calculs.norme(n) in calculs.norme(q['nature']) or calculs.norme(q['nature']) in calculs.norme(n)), None)
        out.append({'nature': n, 'etat': 'Manquant' if not a else 'Expiré' if a['fin'] < T else 'À renouveler' if a['fin'] <= lim else 'Valide', 'fin': a['fin'] if a else None})
    for a in v['agrements']:
        if all(calculs.norme(o['nature']) not in calculs.norme(a['nature']) and calculs.norme(a['nature']) not in calculs.norme(o['nature']) for o in out): out.append({'nature': a['nature'], 'etat': 'Expiré' if a['fin'] < T else 'À renouveler' if a['fin'] <= lim else 'Valide', 'fin': a['fin']})
    return out


# ================================================================== signature électronique (10.08.003), simulée
def empreinte_convention(v):
    c = {k: v.get(k) for k in ('ref', 'compte', 'objet', 'debut', 'fin', 'conditions', 'clauses', 'parties', 'modalites')}
    return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@action
def lancer_signature(x, d):
    v = conv(x, d['id'])
    if v['statut'] != 'Signature': raise E('La signature se lance une fois la convention validée.')
    if (v.get('signature') or {}).get('statut') == 'En cours' and v['signature']['empreinte'] == empreinte_convention(v): raise E('Un circuit de signature est déjà en cours.')
    c = x.get('comptes', v['compte']); p = next((q for q in x.liste('contacts') if q['compte'] == c['id'] and q.get('principal')), None); dr = next((u for u in x.liste('users') if u['role'] == 'directeur' and u['actif']), None)
    if not p or not p.get('email'): raise E('Le contact principal du concessionnaire doit avoir une adresse e-mail.')
    v['signature'] = {'statut': 'En cours', 'lancee': iso(), 'par': x.user['id'], 'empreinte': empreinte_convention(v), 'prestataire': 'Service de signature électronique (simulé)', 'signataires': [{'nom': p['nom'], 'qualite': 'Concessionnaire, ' + (p.get('fonction') or ''), 'email': p['email'], 'signe': None}, {'nom': dr['nom'], 'qualite': 'Gestionnaire, ' + dr['fonction'], 'email': dr.get('email', ''), 'signe': None}]}
    x.ecrit('conventions', v); x.message('M2', c['id'], {'reference': v['ref'], 'objet': 'Convention à signer électroniquement'}, '#/conventions/' + v['id'], dest=p['email'])


@action
def signer(x, d):
    """Enregistre la signature d'un signataire. Dans la maquette, le retour du prestataire est simulé par ce bouton."""
    v = conv(x, d['id']); s = v.get('signature')
    if not s or s['statut'] != 'En cours': raise E('Aucun circuit de signature en cours.')
    if empreinte_convention(v) != s['empreinte']: s['statut'] = 'Invalidée'; x.ecrit('conventions', v); raise E('Le document a changé depuis le lancement : le circuit est invalidé, relancez-le.')
    q = s['signataires'][int(d['index'])]
    if q['signe']: raise E('Ce signataire a déjà signé.')
    q['signe'] = iso(); q['preuve'] = hashlib.sha256((s['empreinte'] + q['email'] + q['signe']).encode()).hexdigest()[:32]
    if all(z['signe'] for z in s['signataires']): s['statut'] = 'Signée'; s['terminee'] = iso(); v['validations'].append({'par': x.user['id'], 'date': iso(), 'avis': 'Signée électroniquement', 'commentaire': 'Empreinte ' + s['empreinte'][:16]})
    x.ecrit('conventions', v); return {'statut': s['statut']}


# ================================================================== états des lieux (10.10)
@action
def edl_points(x, d):
    """Constat point par point d'un état des lieux. À la sortie, la comparaison avec l'entrée propose les remises en état."""
    v = conv(x, d['id']); e = v['edl'][int(d['index'])]; pts = []
    for p in d['points']:
        if p.get('etat') not in calculs.RANG_ETAT: raise E('État inconnu pour « ' + str(p.get('element')) + ' ».')
        pts.append({'element': texte(p.get('element'), 60, 'Nommez chaque élément.'), 'etat': p['etat'], 'commentaire': texte(p.get('commentaire'), 200)})
    e['points'] = pts; e['releve'] = {'le': iso(), 'par': x.user['id']}
    if e['type'] == 'Sortie':
        ent = next((q for q in v['edl'] if q['type'] == 'Entrée' and q.get('points')), None); cmp = calculs.comparer_edl(ent['points'] if ent else [], pts); e['comparaison'] = cmp; rem = [c['element'] for c in cmp if c['remise']]
        e['remiseEnEtat'] = rem
        if rem and e.get('statut') in ('Planifié', 'Réalisé'): e['statut'] = 'Avec réserves'; e['reserves'] = 'Remise en état demandée : ' + ', '.join(rem)
        elif e.get('statut') == 'Planifié': e['statut'] = 'Réalisé'
    elif e.get('statut') == 'Planifié': e['statut'] = 'Réalisé'
    x.ecrit('conventions', v); return {'statut': e['statut'], 'remise': e.get('remiseEnEtat', [])}


# ================================================================== visites de contrôle (10.11)
@action
def planifier_visite(x, d):
    interne(x); x.exige('controles', 'c'); p = x.get('pdvs', d['pdv']); g = x.get('grilles', d['grille']); u = x.get('users', d.get('controleur') or x.user['id']); q = ok_date(d['date'])
    if q[:10] < jour(): raise E('La visite se planifie à une date à venir.')
    v = {'id': x.nid('VS'), 'pdv': p['id'], 'compte': p['compte'], 'grille': g['id'], 'date': q, 'controleur': u['id'], 'statut': 'Planifiée', 'type': d.get('type') if d.get('type') in cfg(x, 'listes')['typesVisite'] else 'Visite de contrôle', 'controle': None, 'par': x.user['id'], 'cree': iso()}
    x.ecrit('visites', v); x.ecrit('activites', {'id': 'A-' + v['id'], 'type': 'Visite', 'objet': f'Contrôle de {p["enseigne"]} ({g["nom"].lower()})', 'compte': p['compte'], 'date': q if len(q) > 10 else q + 'T10:00', 'resp': u['id'], 'statut': 'Prévu', 'priorite': 'Moyenne', 'resultat': '', 'compteRendu': '', 'lien': '#/controles', 'canal': 'Terrain'})
    if u['id'] != x.user['id']: x.notifie(u['id'], f'Visite de contrôle planifiée : {p["enseigne"]}', '#/controles', 'action')
    return {'id': v['id']}


@action
def annuler_visite(x, d):
    interne(x); x.exige('controles', 'm'); v = x.get('visites', d['id'])
    if v['statut'] != 'Planifiée': raise E('Cette visite n’est plus planifiée.')
    v['statut'] = 'Annulée'; v['motif'] = texte(d.get('motif'), 200, 'Indiquez le motif.'); x.ecrit('visites', v); a = x.get('activites', 'A-' + v['id'], False)
    if a: a['statut'] = 'Annulé'; x.ecrit('activites', a)


@apres('controles')
def controle_apres(x, a, r):
    """À l'enregistrement d'un contrôle : délais de correction selon le paramétrage, visite planifiée soldée, concessionnaire prévenu."""
    if a is not None: return
    k = cfg(x, 'controles'); ch = False
    for e in r.get('ecarts', []):
        j = int(k.get('delais', {}).get(e['critere'], k.get('delaiDefaut', 15))); nv = (date.fromisoformat(r['date'][:10]) + timedelta(days=j)).isoformat()
        if e.get('delai') != nv: e['delai'] = nv; e['delaiJours'] = j; ch = True
    if ch: S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('controles', r['id'], json.dumps(r, ensure_ascii=False))); x.change.setdefault('controles', {})[r['id']] = r
    for v in x.liste('visites', lambda v: v['pdv'] == r['pdv'] and v['statut'] == 'Planifiée' and v['date'][:10] <= r['date'][:10]):
        v['statut'] = 'Réalisée'; v['controle'] = r['id']; x.ecrit('visites', v); q = x.get('activites', 'A-' + v['id'], False)
        if q and q['statut'] == 'Prévu': q['statut'] = 'Fait'; q['resultat'] = f'Note {r["note"]} / 100'; x._auto = True; x.ecrit('activites', q); x._auto = False
    if r.get('ecarts') and k.get('notifier'): x.message('M2', r['compte'], {'reference': r['id'], 'objet': f'{len(r["ecarts"])} écart(s) à corriger avant le {min(e["delai"] for e in r["ecarts"])}'}, '#/controles/' + r['id'])


@action
def action_corrective(x, d):
    """Suivi d'un écart de contrôle : action décidée, nouvelle échéance, preuve de correction."""
    interne(x); x.exige('controles', 'm'); r = x.get('controles', d['id']); e = r['ecarts'][int(d['index'])]
    if e['statut'] == 'Levé': raise E('Cet écart est déjà levé.')
    if d.get('delai'): e['delai'] = ok_date(d['delai'], 'nouvelle échéance')
    if d.get('action'): e['action'] = texte(d['action'], 200)
    e.setdefault('suivi', []).append({'date': iso(), 'par': x.user['id'], 'texte': texte(d.get('texte'), 400, 'Décrivez le suivi.')}); x.ecrit('controles', r)


# ================================================================== ventes : contrôle d'un lot, annulations et retours (11.03)
@action
def controler_lot_ventes(x, d):
    """Essai à blanc d'un lot de ventes COSMOS : ce qui serait accepté et ce qui serait rejeté, sans rien intégrer."""
    interne(x); x.exige('declarations', 'm'); lg = d.get('lignes') or []
    if len(lg) > 5000: raise E('Lot limité à 5 000 lignes par essai.')
    ok, rej = calculs.controle_lot_ventes([dict(l) for l in lg], x.liste('pdvs'), {(v['pdv'], v['mois']) for v in x.liste('ventes')}); par = {}
    for r in rej:
        for m in r['motifs']: par[m.split(' : ')[0]] = par.get(m.split(' : ')[0], 0) + 1
    x.journal('ventes', 'lot', 'Contrôle à blanc', {'lignes': len(lg), 'acceptees': len(ok), 'rejetees': len(rej)}); return {'lignes': len(lg), 'acceptees': len(ok), 'rejets': rej[:200], 'parMotif': par}


def anomalies_retours(x):
    """Ouvre une anomalie quand les annulations et retours d'un mois dépassent le seuil paramétré."""
    k = cfg(x, 'controles'); ms = sorted({v['mois'] for v in x.liste('ventes')})[-12:]; pd = {p['id']: p for p in x.liste('pdvs')}; deja = {a['id'] for a in x.liste('anomalies')}; n = 0
    for r in calculs.retours_anormaux(x.liste('ventes'), k.get('seuilRetours', 5), set(ms)):
        p = pd.get(r['pdv']); i = f'AN-{r["pdv"]}-{r["mois"]}-retours'
        if p and i not in deja:
            x.ecrit('anomalies', {'id': i, 'pdv': p['id'], 'compte': p['compte'], 'aeroport': p['aeroport'], 'mois': r['mois'], 'regle': 'retours', 'libelle': 'Annulations et retours élevés', 'gravite': 'Moyenne', 'detail': f'{r["taux"]} % des tickets annulés ou retournés ({r["annulations"]} annulations, {r["retours"]} retours), pour un seuil de {k.get("seuilRetours", 5)} %'.replace('.', ','), 'statut': 'Ouverte', 'ouverte': jour(), 'decision': None, 'fil': []}); n += 1
    return n


# ================================================================== dossiers d'écart : instruction avec le concessionnaire (11.05.002)
@action
def instruire_ecart(x, d):
    """Échange sur un dossier d'écart : question, pièce communiquée, vérification, correction proposée ou acceptée."""
    e = x.get('ecarts', d['id'])
    if x.ext:
        if e['compte'] != x.user['compte']: raise E('Accès refusé.', 403)
        if d.get('nature') not in ('Réponse', 'Pièce communiquée', 'Correction proposée'): raise E('Nature d’échange non autorisée depuis le portail.', 403)
    else: x.exige('declarations', 'm')
    nat = d.get('nature') if d.get('nature') in ('Question', 'Réponse', 'Pièce communiquée', 'Vérification', 'Correction proposée', 'Correction acceptée', 'Correction refusée') else 'Question'
    if e['statut'] == 'Clos': raise E('Ce dossier est clos.')
    q = {'date': iso(), 'par': x.user['id'], 'nature': nat, 'texte': texte(d.get('texte'), 1500, 'Rédigez votre message.'), 'document': d.get('document') or None, 'externe': x.ext}
    if nat == 'Correction proposée':
        if not isinstance(d.get('montant'), (int, float)) or d['montant'] < 0: raise E('Indiquez le montant corrigé.')
        q['montant'] = d['montant']; e['correction'] = {'montant': d['montant'], 'par': x.user['id'], 'le': iso(), 'statut': 'Proposée'}
    if nat in ('Correction acceptée', 'Correction refusée'):
        if not e.get('correction') or e['correction']['statut'] != 'Proposée': raise E('Aucune correction proposée à examiner.')
        e['correction']['statut'] = 'Acceptée' if nat == 'Correction acceptée' else 'Refusée'
    e['fil'].append(q); e['statut'] = 'En attente de réponse' if not x.ext and nat == 'Question' else 'Justification demandée' if e['statut'] == 'Ouvert' and nat == 'Question' else e['statut'] if e['statut'] != 'En attente de réponse' or not x.ext else 'Ouvert'
    x.ecrit('ecarts', e)
    if x.ext: x.notifie(e.get('resp') or 'portail', f'Réponse du concessionnaire sur l’écart de {e["mois"]}', '#/declarations/dossiers', 'action')
    else:
        for u in x.liste('users', lambda u: u.get('compte') == e['compte'] and u['actif']): x.notifie(u['id'], f'Écart de CA de {e["mois"]} : {q["texte"][:80]}', '#/portail/declarer', 'action')
    if nat == 'Correction acceptée':
        k = x.get('declarations', e['declaration']); S.recoit(x, k, e['correction']['montant'], 'Correction acceptée', 'Dossier ' + e['id'])


# ================================================================== questionnaires de satisfaction (12.08)
def questionnaire_pour(x, r):
    pop = 'Passager' if r.get('passager') else 'Concessionnaire'; l = [q for q in cfg(x, 'questionnaires') if q['population'] in (pop, 'Tous')]
    return next((q for q in l if r['categorie'] in q.get('categories', [])), None) or next((q for q in l if not q.get('categories')), None) or (l[0] if l else None)


@action
def questionnaire(x, d):
    """Questionnaire applicable à une demande, selon sa catégorie et la population interrogée."""
    r = x.get('reclamations', d['id'])
    if x.ext and r.get('compte') != x.user['compte']: raise E('Accès refusé.', 403)
    return questionnaire_pour(x, r)


@action
def repondre_enquete(x, d):
    r = x.get('reclamations', d['id'])
    if x.ext:
        if r.get('compte') != x.user['compte']: raise E('Accès refusé.', 403)
    else: x.exige('reclamations', 'm')
    if r['statut'] not in ('Résolue', 'Clôturée'): raise E('L’enquête se remplit une fois la demande résolue.')
    q = questionnaire_pour(x, r)
    if not q: raise E('Aucun questionnaire ne s’applique à cette demande.')
    rep = d.get('reponses') or []
    if len(rep) != len(q['questions']): raise E('Répondez à chaque question.')
    out = []; notes = []
    for qu, v in zip(q['questions'], rep):
        e = qu['echelle']
        if e == '1-5' and v not in (1, 2, 3, 4, 5): raise E(f'« {qu["texte"]} » : note de 1 à 5.')
        if e == '0-10' and v not in range(11): raise E(f'« {qu["texte"]} » : note de 0 à 10.')
        if e == 'Oui/Non' and v not in ('Oui', 'Non'): raise E(f'« {qu["texte"]} » : oui ou non.')
        out.append({'question': qu['texte'], 'echelle': e, 'valeur': v if e != 'Texte' else texte(v, 400)})
        if e == '1-5': notes.append(v * 20)
        elif e == '0-10': notes.append(v * 10)
        elif e == 'Oui/Non': notes.append(100 if v == 'Oui' else 0)
    n = round(sum(notes) / len(notes)) if notes else None; mo = d.get('motif') if d.get('motif') in cfg(x, 'motifsInsatisfaction') else None
    if n is not None and n < 60 and not mo and not x.ext: raise E('Indiquez le motif d’insatisfaction.')
    r['enquete'] = {'questionnaire': q['id'], 'nom': q['nom'], 'reponses': out, 'note': n, 'motif': mo, 'commentaire': texte(d.get('commentaire'), 800), 'date': iso(), 'par': x.user['id'], 'canal': 'Portail' if x.ext else 'Saisie interne'}
    r['satisfaction'] = {'note': max(1, min(5, round((n or 0) / 20))) if n is not None else None, 'commentaire': r['enquete']['commentaire']}
    S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('reclamations', r['id'], json.dumps(r, ensure_ascii=False))); x.change.setdefault('reclamations', {})[r['id']] = r; x.journal('reclamations', r['id'], 'Enquête de satisfaction', {'note': n, 'motif': mo})
    if n is not None and n < 60 and r.get('resp'): x.notifie(r['resp'], f'Insatisfaction sur {r["ref"]} : {mo or "motif non précisé"}', '#/reclamations/' + r['id'], 'alerte')
    return {'note': n}


@action
def analyse_reclamations(x, d):
    """Évolution mensuelle, répartition par axe et retours d'enquête des demandes reçues sur une période."""
    interne(x); x.exige('reclamations', 'l'); du = d.get('du') or dans(-365); au = d.get('au') or jour(); axe = d.get('axe') or 'categorie'
    if axe not in ('categorie', 'aeroport', 'canal', 'priorite', 'resp'): raise E('Axe inconnu.')
    R = x.liste('reclamations', lambda r: du <= r['recue'][:10] <= au); h = lambda a, b: (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600
    def mesure(l):
        res = [r for r in l if r.get('resolue')]; dl = [h(r['recue'], r['resolue']) for r in res]; ok = [r for r in res if h(r['recue'], r['resolue']) <= r['delais'][1]]; enq = [r['enquete'] for r in l if r.get('enquete')]; nt = [e['note'] for e in enq if e['note'] is not None]
        return {'recues': len(l), 'resolues': len(res), 'ouvertes': len(l) - len(res), 'delaiMoyen': round(sum(dl) / len(dl), 1) if dl else None, 'dansLesDelais': round(100 * len(ok) / len(res)) if res else None, 'escalades': sum(1 for r in l if r.get('escalade')), 'enquetes': len(enq), 'tauxReponse': round(100 * len(enq) / len(res)) if res else None, 'note': round(sum(nt) / len(nt)) if nt else None}
    mois = {}; ax = {}
    for r in R: mois.setdefault(r['recue'][:7], []).append(r); ax.setdefault(r.get(axe) or 'Non renseigné', []).append(r)
    enq = [(r, r['enquete']) for r in R if r.get('enquete')]; mo = {}; pq = {}
    for r, e in enq:
        if e.get('motif'): mo.setdefault(e['motif'], []).append({'id': r['id'], 'ref': r['ref']})
        for q in e['reponses']:
            if q['echelle'] != 'Texte': pq.setdefault(q['question'], []).append(q['valeur'] * 20 if q['echelle'] == '1-5' else q['valeur'] * 10 if q['echelle'] == '0-10' else (100 if q['valeur'] == 'Oui' else 0))
    return {'du': du, 'au': au, 'axe': axe, 'total': mesure(R), 'mois': [{'mois': m, **mesure(l)} for m, l in sorted(mois.items())], 'axes': sorted(({'cle': k, **mesure(l)} for k, l in ax.items()), key=lambda q: -q['recues']),
            'motifs': sorted(({'motif': k, 'nombre': len(v), 'dossiers': v[:8]} for k, v in mo.items()), key=lambda q: -q['nombre']), 'questions': [{'question': k, 'note': round(sum(v) / len(v)), 'reponses': len(v)} for k, v in pq.items()],
            'commentaires': [{'id': r['id'], 'ref': r['ref'], 'note': e['note'], 'texte': e['commentaire']} for r, e in enq if e.get('commentaire')][:20]}


# ================================================================== réclamation publique avec pièce jointe (12.10.001)
SIGNATURES = {b'\xff\xd8\xff': ('image/jpeg', '.jpg'), b'\x89PNG\r\n\x1a\n': ('image/png', '.png'), b'%PDF-': ('application/pdf', '.pdf')}


def piece_publique(x, d):
    """Pièce jointe d'un passager : un jeton à usage unique, valable trente minutes, image ou PDF de 3 Mo au plus."""
    r = next((q for q in x.liste('reclamations') if q['ref'] == d.get('ref')), None); j = (r or {}).get('jetonPiece')
    if not r or not j or not secrets.compare_digest(str(j.get('valeur')), str(d.get('jeton') or '')) or j['expire'] < iso() or j.get('utilise'): raise E('Le dépôt de pièce n’est plus possible pour cette réclamation.', 403)
    try: b = base64.b64decode(str(d.get('contenu') or '').split(',')[-1], validate=True)
    except ValueError: raise E('Fichier illisible.')
    if not b or len(b) > 3_000_000: raise E('Fichier limité à 3 Mo.')
    sg = next((v for k, v in SIGNATURES.items() if b.startswith(k)), None)
    if not sg: raise E('Seules les images JPEG ou PNG et les PDF sont acceptés.')
    i = x.nid('DOC'); open(os.path.join(S.FICH, i), 'wb').write(b)
    x.ecrit('documents', {'id': i, 'nom': 'Pièce du passager ' + r['ref'] + sg[1], 'compte': r.get('compte'), 'lien': '#/reclamations/' + r['id'], 'categorie': 'Justificatif', 'taille': len(b), 'mime': sg[0], 'date': iso(), 'par': 'Passager', 'version': 1, 'partage': False})
    j['utilise'] = iso(); r['fil'].append({'date': iso(), 'par': 'Passager', 'texte': 'Pièce jointe déposée', 'public': True, 'systeme': True}); x.ecrit('reclamations', r); return {'ok': 1}


def reclamation_publique(x, d):
    """Réclamation d'un passager depuis le QR code d'un point de vente ou d'un terminal, avec date de l'achat."""
    p = x.get('pdvs', d.get('pdv'), False) if d.get('pdv') else None; a = x.get('aeroports', d.get('aeroport'), False) if d.get('aeroport') else None
    if not p and not a: raise E('Ce QR code ne correspond à aucun point de vente ni terminal.')
    da = str(d.get('date') or '')[:10]
    if da:
        try:
            if date.fromisoformat(da) > date.today(): raise E('La date de l’achat ne peut pas être à venir.')
        except ValueError: raise E('Date non valide.')
    r = S.creer_recla(x, {**{k: d.get(k) for k in ('objet', 'description', 'nom', 'email', 'ticket')}, 'pdv': p['id'] if p else None, 'aeroport': a['id'] if a else None, 'categorie': 'Qualité de service', 'priorite': 'Moyenne'}, 'QR passager', True)
    r['passager'].update(dateAchat=da, terminal=texte(d.get('terminal'), 40)); r['jetonPiece'] = {'valeur': secrets.token_urlsafe(18), 'expire': (datetime.now() + timedelta(minutes=30)).isoformat(timespec='minutes'), 'utilise': None}; x.ecrit('reclamations', r)
    return {'ref': r['ref'], 'jeton': r['jetonPiece']['valeur']}


X.PUBLICS.update({'reclamation2': reclamation_publique, 'piece': piece_publique})


# ================================================================== diffusion programmée des rapports (16.05.003, 08.07.001, 12.09.001, 13.10.001)
ETATS = {'reclamations': ('Demandes et réclamations', 'reclamations', '#/reclamations/suivi'), 'leads': ('Conversion des leads', 'leads', '#/leads/analyse'), 'pipeline': ('Portefeuille d’affaires et prévisions', 'opps', '#/cibles/axes'),
         'objectifs': ('Atteinte des objectifs', 'objectifs', '#/cibles/periodes'), 'campagnes': ('Campagnes et événements', 'campagnes', '#/campagnes'), 'performance': ('Performance des concessionnaires', 'ventes', '#/performance'), 'portefeuille': ('Suivi du portefeuille', 'comptes', '#/portefeuille')}


def resume_etat(x, cle):
    """Chiffres clés joints au message de diffusion."""
    if cle == 'reclamations': R = x.liste('reclamations'); return f'{sum(1 for r in R if r["statut"] not in ("Résolue", "Clôturée"))} demande(s) en cours, {sum(1 for r in R if r.get("escalade"))} escaladée(s)'
    if cle == 'leads': L = x.liste('leads'); return f'{len(L)} lead(s), dont {sum(1 for l in L if l["statut"] == "Converti")} converti(s) et {sum(1 for l in L if l["statut"] == "Nouveau")} à prendre en charge'
    if cle in ('pipeline', 'objectifs'): O = [o for o in x.liste('opps') if o['etape'] not in ('Gagnée', 'Perdue')]; return f'{len(O)} affaire(s) ouverte(s), {sum(o["montant"] * o["proba"] / 100 for o in O):,.0f} MAD pondérés'.replace(',', ' ')
    if cle == 'campagnes': return f'{sum(1 for c in x.liste("campagnes") if c["statut"] in ("Active", "En cours"))} campagne(s) en cours, {len(x.liste("evenements"))} événement(s)'
    if cle == 'portefeuille': return f'{sum(1 for r in x.liste("risques") if r["statut"] not in ("Clos", "Écarté"))} risque(s) suivi(s), {sum(1 for q in x.liste("qualite") if q["statut"] == "Ouvert")} défaut(s) de données'
    ms = sorted({v['mois'] for v in x.liste('ventes')}); return f'Ventes connues jusqu’à {ms[-1]}' if ms else 'Aucune vente'


@action
def abonner_rapport(x, d):
    interne(x); x.exige('rapports', 'c'); cle = d['etat']; rp = x.get('rapports', cle, False)
    if cle not in ETATS and not rp: raise E('État inconnu.')
    if cle in ETATS and not x.peut(ETATS[cle][1], 'l'): raise E('Votre profil ne donne pas accès à cet état.', 403)
    f = d.get('frequence')
    if f not in ('Hebdomadaire', 'Mensuelle'): raise E('Fréquence inconnue.')
    j = int(d.get('jour') if d.get('jour') not in (None, '') else (0 if f == 'Hebdomadaire' else 1))
    if not (0 <= j <= 6 if f == 'Hebdomadaire' else 1 <= j <= 28): raise E('Jour de diffusion non valide.')
    us = {u['id']: u for u in x.liste('users') if u['actif'] and not u.get('compte')}; dest = [u for u in (d.get('destinataires') or [x.user['id']]) if u in us]
    if not dest: raise E('Choisissez au moins un destinataire interne.')
    if cle in ETATS: dest = [u for u in dest if ETATS[cle][1] in S.OBJ and S.ROLES[us[u]['role']][2].get(S.OBJ[ETATS[cle][1]], '').find('l') >= 0]
    if not dest: raise E('Aucun destinataire n’a le droit de consulter cet état.')
    a = x.get('abonnements', d['id']) if d.get('id') else {'id': x.nid('AB'), 'cree': iso(), 'par': x.user['id'], 'envois': []}
    a.update(etat=cle, nom=ETATS[cle][0] if cle in ETATS else rp['nom'], frequence=f, jour=j, destinataires=dest, format=d.get('format') if d.get('format') in ('Lien', 'Excel', 'PDF') else 'Lien', actif=bool(d.get('actif', True)), prochain=calculs.prochaine_diffusion(f, j)); x.ecrit('abonnements', a); return {'id': a['id'], 'prochain': a['prochain']}


def diffuser(x, a):
    lien = ETATS[a['etat']][2] if a['etat'] in ETATS else '#/rapports/' + a['etat']; r = resume_etat(x, a['etat']) if a['etat'] in ETATS else 'Rapport personnalisé'; per = f'Situation au {jour()[8:]}/{jour()[5:7]}/{jour()[:4]}'
    us = {u['id']: u for u in x.liste('users')}
    x.ecrit('messages', {'id': x.nid('MSG'), 'compte': None, 'dest': ', '.join(us[u].get('email', '') for u in a['destinataires'] if u in us), 'objet': f'{a["nom"]} : diffusion {a["frequence"].lower()}', 'texte': f'{per}.\n{r}.\n\nOuvrir l’état : {lien}' + ('\nUn export Excel est joint.' if a['format'] == 'Excel' else '\nUn export PDF est joint.' if a['format'] == 'PDF' else ''), 'canal': 'E-mail', 'date': iso(), 'statut': 'Simulé', 'lien': lien})
    for u in a['destinataires']: x.notifie(u, f'{a["nom"]} : {r}', lien, 'info')
    a['envois'] = ([{'date': iso(), 'periode': per, 'resume': r, 'destinataires': len(a['destinataires'])}] + a.get('envois', []))[:24]; a['dernier'] = iso(); a['prochain'] = calculs.prochaine_diffusion(a['frequence'], a['jour']); x._auto = True
    try: x.ecrit('abonnements', a)
    finally: x._auto = False


@action
def diffuser_maintenant(x, d):
    interne(x); a = x.get('abonnements', d['id'])
    if a['par'] != x.user['id'] and not x.peut('administration', 'l'): raise E('Seul l’auteur de l’abonnement peut le déclencher.', 403)
    diffuser(x, a); return {'envois': len(a['envois'])}


@action
def basculer_abonnement(x, d):
    interne(x); a = x.get('abonnements', d['id'])
    if a['par'] != x.user['id'] and not x.peut('administration', 'v'): raise E('Seul l’auteur peut modifier cet abonnement.', 403)
    if d.get('supprimer'): S.BD.execute('DELETE FROM rec WHERE type=? AND id=?', ('abonnements', a['id'])); x.journal('abonnements', a['id'], 'Suppression', {'nom': a['nom']}); return {'supprime': a['id']}
    a['actif'] = bool(d.get('actif')); x.ecrit('abonnements', a)


# ================================================================== traitements périodiques
def cycle(x):
    n = 0; T = jour(); k = cfg(x, 'agrements'); lim = dans(int(k.get('alerteJours', 60))); cs = {c['id']: c for c in x.liste('comptes')}
    for v in x.liste('conventions', lambda v: v['statut'] == S.ACTIF):
        c = cs.get(v['compte'])
        if not c: continue
        for q in conformite(x, v):
            if q['etat'] in ('Manquant', 'Expiré', 'À renouveler'):
                lib = {'Manquant': 'Obtenir', 'Expiré': 'Régulariser', 'À renouveler': 'Faire renouveler'}[q['etat']]
                if x.tache(f'{lib} « {q["nature"]} » de {c["nom"]} ({q["etat"].lower()})', c['id'], c['resp'], 5 if q['etat'] != 'À renouveler' else 20, '#/conventions/' + v['id'] + '/garanties', f'AGR{v["id"]}{q["nature"]}{q["etat"]}{q.get("fin") or ""}'):
                    n += 1; x.notifie(c['resp'], f'{q["nature"]} {q["etat"].lower()} : {c["nom"]}', '#/conventions/' + v['id'] + '/garanties', 'alerte', f'AGRN{v["id"]}{q["nature"]}{q["etat"]}')
        for g in v['garanties']:
            if g.get('statut') == 'Constituée' and g['fin'] <= lim and x.tache(f'Faire renouveler la garantie de {c["nom"]} avant le {g["fin"][8:]}/{g["fin"][5:7]}/{g["fin"][:4]}', c['id'], c['resp'], 10, '#/conventions/' + v['id'] + '/garanties', f'GAR{v["id"]}{g["nature"]}{g["fin"]}'): n += 1
    n += anomalies_retours(x)
    for a in x.liste('abonnements', lambda a: a['actif'] and a.get('prochain') and a['prochain'] <= T): diffuser(x, a); n += 1
    return n


def installer():
    _valider_avenant.origine = S.ACTIONS['valider_avenant']; S.ACTIONS['valider_avenant'] = _valider_avenant
