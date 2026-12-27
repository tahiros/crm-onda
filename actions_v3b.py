"""Version 3, développement commercial : leads, opportunités, consultations, objectifs, prévisions, offres."""
import copy, json, re
from datetime import date, datetime, timedelta
import calculs, extensions as X
from extensions import action, avant, apres, cfg, iso, jour, dans, E, S
from actions_v3 import interne, texte, ok_date, resp_lead

X.CONFIG.update({
 'pipeline': ('Étapes de vente', [
    {'nom': 'Identification', 'proba': 10, 'exige': [], 'entree': 'Un besoin ou un espace est identifié', 'sortie': 'Le besoin est décrit et un interlocuteur est connu', 'actions': 'Premier échange, visite du site'},
    {'nom': 'Qualification', 'proba': 25, 'exige': ['besoin'], 'entree': 'Le besoin est décrit', 'sortie': 'Montant, échéance et décideur confirmés', 'actions': 'Rendez-vous de cadrage, vérification de la solvabilité'},
    {'nom': 'Proposition', 'proba': 50, 'exige': ['besoin', 'montant', 'cloture'], 'entree': 'Montant et échéance confirmés', 'sortie': 'Une offre validée est envoyée', 'actions': 'Préparer l’offre, la faire valider'},
    {'nom': 'Négociation', 'proba': 75, 'exige': ['besoin', 'montant', 'cloture'], 'entree': 'Offre envoyée, décideur identifié', 'sortie': 'Accord du client ou abandon', 'actions': 'Négocier les conditions, préparer la convention'}], lambda v: isinstance(v, list)),
 'devises': ('Devises et cours de conversion', {'EUR': 10.85, 'USD': 9.95}, lambda v: isinstance(v, dict)),
 'modeles': ('Modèles de convention et d’offre', {
    'conventions': [
      {'id': 'MC1', 'nom': 'Convention d’occupation commerciale', 'activites': [], 'duree': 5, 'preavis': 180, 'periodicite': 'Mensuelle', 'indexation': 2, 'clauses': [
        {'titre': 'Objet et destination des lieux', 'type': 'Générale', 'texte': 'Le concessionnaire exploite l’espace pour la seule activité désignée aux conditions particulières.'},
        {'titre': 'Redevance', 'type': 'Générale', 'texte': 'La redevance comprend une part fixe et une part variable assise sur le chiffre d’affaires, avec un minimum garanti annuel.'},
        {'titre': 'Déclaration du chiffre d’affaires', 'type': 'Générale', 'texte': 'Le concessionnaire déclare son chiffre d’affaires chaque mois sur le portail, au plus tard à la date convenue.'},
        {'titre': 'Garantie et assurances', 'type': 'Générale', 'texte': 'Une garantie et une assurance de responsabilité civile en cours de validité sont exigées pendant toute la durée de la convention.'}]},
      {'id': 'MC2', 'nom': 'Convention de restauration', 'activites': ['Restauration'], 'duree': 7, 'preavis': 240, 'periodicite': 'Mensuelle', 'indexation': 2.5, 'clauses': [
        {'titre': 'Objet et destination des lieux', 'type': 'Générale', 'texte': 'Le concessionnaire exploite un point de restauration aux horaires fixés par le gestionnaire.'},
        {'titre': 'Redevance', 'type': 'Générale', 'texte': 'La redevance comprend une part fixe et une part variable assise sur le chiffre d’affaires, avec un minimum garanti annuel.'},
        {'titre': 'Hygiène et sécurité alimentaire', 'type': 'Spécifique', 'texte': 'Le concessionnaire détient les agréments sanitaires et se soumet aux visites de contrôle.'},
        {'titre': 'Extraction et fluides', 'type': 'Spécifique', 'texte': 'Les installations d’extraction sont entretenues par le concessionnaire, à ses frais.'}]},
      {'id': 'MC3', 'nom': 'Occupation temporaire (moins d’un an)', 'activites': [], 'duree': 1, 'preavis': 30, 'periodicite': 'Trimestrielle', 'indexation': 0, 'clauses': [
        {'titre': 'Durée', 'type': 'Spécifique', 'texte': 'L’occupation est consentie à titre précaire pour une durée inférieure à un an, sans droit au renouvellement.'},
        {'titre': 'Redevance', 'type': 'Générale', 'texte': 'La redevance forfaitaire est payable d’avance pour chaque période.'}]}],
    'offres': [
      {'id': 'MO1', 'nom': 'Location d’espace commercial', 'validiteJours': 45, 'lignes': [{'produit': 'PR1', 'qte': 40}], 'conditions': 'Offre soumise à la signature d’une convention d’occupation.'},
      {'id': 'MO2', 'nom': 'Espace et prestations associées', 'validiteJours': 30, 'lignes': [{'produit': 'PR1', 'qte': 40}, {'produit': 'PR2', 'qte': 1}, {'produit': 'PR3', 'qte': 4}], 'conditions': 'Prestations facturées par l’ERP selon le barème en vigueur.'}]}, lambda v: isinstance(v, dict)),
 'pieces': ('Pièces exigées', {
    'Consultation': ['Registre du commerce', 'Attestation fiscale', 'Références', 'Offre financière'], 'Gré à gré': ['Registre du commerce', 'Attestation fiscale'],
    'Convention': ['Garantie', 'Attestation d’assurance', 'Statuts de la société'], 'bloquantes': [], 'derogationOffre': True}, lambda v: isinstance(v, dict)),
 'baremes': ('Barèmes tarifaires', [
    {'id': 'B2026', 'nom': 'Barème 2026', 'debut': '2026-01-01', 'fin': '2027-12-31', 'aeroports': [], 'categories': [], 'coef': 1},
    {'id': 'B2026-CMN', 'nom': 'Barème 2026, Casablanca', 'debut': '2026-01-01', 'fin': '2027-12-31', 'aeroports': ['CMN'], 'categories': [], 'coef': 1.15},
    {'id': 'B2026-REG', 'nom': 'Barème 2026, aéroports régionaux', 'debut': '2026-01-01', 'fin': '2027-12-31', 'aeroports': ['OUD', 'NDR', 'FEZ'], 'categories': [], 'coef': 0.85}], lambda v: isinstance(v, list)),
 'revue': ('Calendrier de revue des prévisions', {'majAvant': 20, 'validationAvant': 25, 'gelLe': 28}, lambda v: isinstance(v, dict)),
})
X.NOUVEAUX.update({'ajustements': 'ventes', 'cycles': 'ventes'})


# ================================================================== essais à blanc des paramètres de ce lot
def _essai_pipeline(x, v, ctl, impact):
    ok = isinstance(v, list) and v and all(isinstance(e, dict) and str(e.get('nom') or '').strip() and isinstance(e.get('proba'), (int, float)) and 0 <= e['proba'] <= 100 for e in v); ctl(ok, 'Chaque étape a un nom et une probabilité entre 0 et 100')
    if not ok: return
    ctl(len({e['nom'] for e in v}) == len(v), 'Aucune étape en double'); ctl(all(a['proba'] <= b['proba'] for a, b in zip(v, v[1:])), 'Les probabilités ne diminuent pas d’une étape à la suivante')
    ctl(all(set(e.get('exige') or []) <= {'besoin', 'montant', 'cloture', 'contacts', 'prochaine', 'hypotheses'} for e in v), 'Les champs exigés sont connus'); ctl(not {'Gagnée', 'Perdue'} & {e['nom'] for e in v}, '« Gagnée » et « Perdue » restent des états de clôture')
    noms = {e['nom'] for e in v}; n = sum(1 for o in x.liste('opps') if o['etape'] not in ('Gagnée', 'Perdue') and o['etape'] not in noms); ctl(n == 0, 'Aucune affaire ouverte ne se trouve dans une étape supprimée'); impact.append(f'{n} affaire(s) ouverte(s) dans une étape qui disparaîtrait')


def _essai_baremes(x, v, ctl, impact):
    ok = isinstance(v, list) and all(isinstance(b, dict) and b.get('id') and b.get('nom') and isinstance(b.get('coef'), (int, float)) and b['coef'] > 0 and str(b.get('debut') or '') <= str(b.get('fin') or '') and b.get('debut') for b in v); ctl(ok, 'Chaque barème a un code, un nom, une période cohérente et un coefficient positif')
    if not ok: return
    ctl(len({b['id'] for b in v}) == len(v), 'Aucun code en double'); aer = {a['id'] for a in x.liste('aeroports')}; ctl(all(set(b.get('aeroports') or []) <= aer for b in v), 'Les aéroports cités existent')
    ctl(any(not b.get('aeroports') and not b.get('categories') and b['debut'] <= jour() <= b['fin'] for b in v), 'Un barème général couvre la date du jour')
    impact.append(f'{sum(1 for o in x.liste("offres") if o["statut"] in ("Brouillon", "En validation", "Validée"))} offre(s) en préparation seront comparées au nouveau barème')


def _essai_modeles(x, v, ctl, impact):
    cv = v.get('conventions') if isinstance(v, dict) else None; ok = isinstance(cv, list) and all(m.get('id') and m.get('nom') and isinstance(m.get('duree'), (int, float)) and m['duree'] >= 1 and isinstance(m.get('clauses'), list) for m in cv) and isinstance(v.get('offres'), list); ctl(ok, 'Chaque modèle a un code, un nom, une durée et ses clauses')
    if not ok: return
    ctl(len({m['id'] for m in cv}) == len(cv), 'Aucun code de modèle en double'); ctl(all(m['clauses'] for m in cv), 'Aucun modèle sans clause'); ctl(all(c.get('titre') and c.get('texte') and c.get('type') in ('Générale', 'Spécifique') for m in cv for c in m['clauses']), 'Chaque clause a un titre, un texte et une nature')
    cat = {p['id'] for p in x.liste('catalogue')}; ctl(all(l.get('produit') in cat for m in v['offres'] for l in m.get('lignes', [])), 'Les modèles d’offre citent des prestations du catalogue'); impact.append('Les conventions déjà créées gardent les clauses reprises à leur création')


X.ESSAIS.update({
 'pipeline': _essai_pipeline, 'baremes': _essai_baremes, 'modeles': _essai_modeles,
 'devises': lambda x, v, ctl, impact: (ctl(all(isinstance(c, (int, float)) and c > 0 for c in v.values()) and all(re.match(r'^[A-Z]{3}$', k) for k in v), 'Chaque devise a un code de trois lettres et un cours positif'), impact.append(f'{sum(1 for o in x.liste("opps") if o.get("devise") in v and o["etape"] not in ("Gagnée", "Perdue"))} affaire(s) en devise seront réévaluées à leur prochaine modification')),
 'pieces': lambda x, v, ctl, impact: (ctl(all(isinstance(v.get(k), list) for k in ('Consultation', 'Gré à gré', 'Convention', 'bloquantes')), 'Les quatre listes sont présentes'), ctl(set(v.get('bloquantes') or []) <= set(v.get('Convention') or []), 'Une pièce bloquante figure dans la liste des pièces de la convention'), impact.append(f'{sum(1 for c in x.liste("conventions") if c["statut"] in ("Préparation", "Instruction", "Validation"))} convention(s) en préparation devront fournir les pièces bloquantes avant la signature')),
 'revue': lambda x, v, ctl, impact: ctl(all(isinstance(v.get(k), (int, float)) for k in ('majAvant', 'validationAvant', 'gelLe')) and 1 <= v['majAvant'] < v['validationAvant'] < v['gelLe'] <= 28, 'Les trois échéances se suivent, entre le 1er et le 28 du mois'),
})


# ================================================================== leads (05)
@avant('leads')
def lead_avant(x, a, r):
    if a is None: r.setdefault('parcours', [{'date': iso(), 'statut': r.get('statut', 'Nouveau'), 'par': x.user['id'] if x.user else 'Formulaire web'}])
    elif a.get('statut') != r.get('statut'): r.setdefault('parcours', []).append({'date': iso(), 'statut': r['statut'], 'par': x.user['id'] if x.user else 'système'})
    for q in r.get('interlocuteurs') or []:
        if not str(q.get('nom') or '').strip(): raise E('Chaque interlocuteur a un nom.')
    for q in r.get('implantations') or []:
        if q.get('aeroport') and not x.get('aeroports', q['aeroport'], False): raise E('Implantation souhaitée : aéroport inconnu.')
    if a is not None and a.get('resp') != r.get('resp') and not any(q.get('a') == r.get('resp') and q.get('date', '')[:16] == iso() for q in r.get('affectations') or []):
        r.setdefault('affectations', []).append({'date': iso(), 'de': a.get('resp'), 'a': r.get('resp'), 'par': x.user['id'] if x.user else 'système', 'motif': texte(r.pop('_motif', ''), 200) or 'Modification de la fiche'})
    r.pop('_motif', None)


@action
def reaffecter_lead(x, d):
    interne(x); x.exige('opps', 'm'); l = x.get('leads', d['id']); u = x.get('users', d['resp'])
    if u.get('compte') or not u['actif']: raise E('Le lead se confie à un utilisateur interne actif.')
    if u['id'] == l.get('resp'): raise E('Ce lead lui est déjà confié.')
    l['_motif'] = texte(d.get('motif'), 200, 'Indiquez le motif du transfert.'); l['resp'] = u['id']; l['escalade'] = False; x.ecrit('leads', l)
    x.notifie(u['id'], f'Lead transféré : {l["societe"]} ({d["motif"]})', '#/leads/' + l['id'], 'action')


def lead_public(x, d):
    """Formulaire web de candidature : crée un lead sans compte utilisateur."""
    if d.get('site'): return {'ref': 'reçu'}                     # champ piège, invisible pour une personne
    act = d.get('activite'); aer = d.get('aeroport')
    if not x.get('aeroports', aer, False): raise E('Choisissez un aéroport.')
    if act not in S.donnees.ACT: raise E('Choisissez une activité.')
    em = str(d.get('email') or '').strip()
    if not re.match(calculs.FORMATS['email'][0], em): raise E('Indiquez une adresse e-mail valide.')
    l = {'id': x.nid('L'), 'nom': texte(d.get('nom'), 80, 'Indiquez votre nom.'), 'societe': texte(d.get('societe'), 120, 'Indiquez votre société.'), 'activite': act, 'source': 'Formulaire web', 'aeroport': aer, 'recu': jour(), 'statut': 'Nouveau', 'potentiel': 'Moyen', 'interactions': 0,
         'besoin': texte(d.get('besoin'), 1500), 'echeance': '', 'email': em[:120], 'tel': texte(d.get('tel'), 30), 'motif': '', 'campagne': None, 'compte': None, 'opp': None, 'implantations': [{'aeroport': aer, 'zone': '', 'surface': texte(d.get('surface'), 20)}]}
    l['resp'] = resp_lead(x, l); x.ecrit('leads', l); x.notifie(l['resp'], f'Candidature reçue par le formulaire web : {l["societe"]}', '#/leads/' + l['id'], 'action'); return {'ref': l['id']}


X.PUBLICS = {'lead': lead_public}


def referentiel_public(p, req):
    """Listes nécessaires au formulaire web : aéroports et activités, rien d'autre."""
    if p != '/api/public/referentiel': return None
    x = S.Ctx(None); return req.rep(200, {'aeroports': [{'id': a['id'], 'nom': a['nom']} for a in x.liste('aeroports')], 'activites': list(S.donnees.ACT)})


X.LECTURES_PUBLIQUES.append(referentiel_public)


@action
def lead_evenement(x, d):
    """Crée un lead à partir d'un invité d'un événement."""
    interne(x); x.exige('opps', 'c'); ev = x.get('evenements', d['evenement']); p = x.get('contacts', d['contact'])
    if all(i['contact'] != p['id'] for i in ev['invites']): raise E('Cette personne n’est pas invitée à l’événement.')
    c = x.get('comptes', p['compte']); l = {'id': x.nid('L'), 'nom': p['nom'], 'societe': c['nom'], 'activite': c['secteur'], 'source': 'Salon', 'aeroport': d.get('aeroport') or '', 'recu': jour(), 'statut': 'Nouveau', 'potentiel': 'Moyen', 'interactions': 1, 'besoin': texte(d.get('besoin'), 600, 'Décrivez l’intérêt exprimé.'), 'echeance': '', 'email': p.get('email', ''), 'tel': p.get('tel', ''), 'motif': '', 'campagne': None, 'compte': c['id'], 'opp': None, 'evenement': ev['id']}
    l['resp'] = resp_lead(x, l); x.ecrit('leads', l); return {'id': l['id']}


def h_entre(a, b): return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600


@action
def analyse_leads(x, d):
    """Indicateurs des leads reçus sur une période : volumes, conversion et délais, selon un axe."""
    interne(x); x.exige('opps', 'l'); du, au = d.get('du') or dans(-365), d.get('au') or jour(); axe = d.get('axe') or 'source'
    if axe not in ('source', 'activite', 'resp', 'aeroport', 'mois'): raise E('Axe inconnu.')
    L = x.liste('leads', lambda l: du <= l['recu'] <= au); g = {}
    def delai(l, statuts):
        t = next((q['date'] for q in l.get('parcours', [])[1:] if q['statut'] in statuts), None); return h_entre(l['recu'] + 'T09:00', t) / 24 if t else None
    for l in L:
        k = l['recu'][:7] if axe == 'mois' else (l.get(axe) or 'Non renseigné'); q = g.setdefault(k, {'cle': k, 'crees': 0, 'qualifies': 0, 'rejetes': 0, 'convertis': 0, 'encours': 0, 'prise': [], 'conv': []}); q['crees'] += 1
        s = l['statut']; q['qualifies'] += s in ('Qualifié', 'Converti'); q['rejetes'] += s in ('Non retenu', 'Perdu', 'Rejeté'); q['convertis'] += s == 'Converti'; q['encours'] += s in ('Nouveau', 'En qualification')
        p = delai(l, ('En qualification', 'Qualifié', 'Converti', 'Non retenu')); c = delai(l, ('Converti',))
        if p is not None: q['prise'].append(p)
        if c is not None: q['conv'].append(c)
    moy = lambda v: round(sum(v) / len(v), 1) if v else None
    lignes = [{**{k: v for k, v in q.items() if k not in ('prise', 'conv')}, 'tauxQualif': round(100 * q['qualifies'] / q['crees']), 'tauxConv': round(100 * q['convertis'] / q['crees']), 'delaiPrise': moy(q['prise']), 'delaiConv': moy(q['conv'])} for q in g.values()]
    tous = [p for q in g.values() for p in q['prise']]; cv = [p for q in g.values() for p in q['conv']]
    return {'du': du, 'au': au, 'axe': axe, 'lignes': sorted(lignes, key=lambda q: q['cle'] if axe == 'mois' else -q['crees']), 'total': {'crees': len(L), 'convertis': sum(q['convertis'] for q in lignes), 'delaiPrise': moy(tous), 'delaiConv': moy(cv), 'escalades': sum(1 for l in L if l.get('escalade'))}}


# ================================================================== opportunités (06)
SUIVIS_OPP = {'montant': 'Montant', 'proba': 'Probabilité', 'cloture': 'Date de clôture'}


@avant('opps')
def opp_avant(x, a, r):
    dv = cfg(x, 'devises'); motif = texte(r.pop('_motif', ''), 300)
    if r.get('devise') and r['devise'] != 'MAD':
        if r['devise'] not in dv: raise E('Devise inconnue.')
        if not isinstance(r.get('montantDevise'), (int, float)) or r['montantDevise'] < 0: raise E('Indiquez le montant dans la devise choisie.')
        r['cours'] = dv[r['devise']]; r['montant'] = round(r['montantDevise'] * r['cours'])
    rc = r.get('recurrent')
    if rc and (not isinstance(rc.get('montant'), (int, float)) or rc.get('periodicite') not in ('Mensuelle', 'Trimestrielle', 'Annuelle') or not isinstance(rc.get('duree'), (int, float))): raise E('Revenu périodique : montant, périodicité et durée en années sont attendus.')
    us = {u['id'] for u in x.liste('users') if u['actif'] and not u.get('compte')}
    if r.get('equipeRoles') is not None:
        if any(q.get('user') not in us for q in r['equipeRoles']): raise E('Équipe : utilisateur inconnu.')
        r['equipe'] = list(dict.fromkeys([r.get('resp')] + [q['user'] for q in r['equipeRoles']]))
    for q in r.get('contacts') or []:
        p = x.get('contacts', q.get('contact'), False)
        if not p or (p['compte'] != r['compte'] and all(z['compte'] != r['compte'] for z in p.get('rattachements') or [])): raise E('Les contacts de l’affaire appartiennent à son compte.')
    if r.get('consultation') and not x.get('consultations', r['consultation'], False): raise E('Consultation inconnue.')
    if a is None: return
    for k, lib in SUIVIS_OPP.items():
        if a.get(k) != r.get(k) and not (k in ('proba', 'cloture') and a.get('etape') != r.get('etape')):
            r.setdefault('revisions', []).append({'date': iso(), 'champ': lib, 'avant': a.get(k), 'apres': r.get(k), 'par': x.user['id'] if x.user else 'système', 'motif': motif, 'etape': r.get('etape')})
    if a.get('etape') != r.get('etape') and r['etape'] not in ('Gagnée', 'Perdue'):
        et = next((e for e in cfg(x, 'pipeline') if e['nom'] == r['etape']), None); lib = {'besoin': 'le besoin', 'montant': 'le montant', 'cloture': 'la date de clôture', 'contacts': 'au moins un contact du client', 'prochaine': 'la prochaine action', 'hypotheses': 'les hypothèses de valorisation'}
        mq = [lib.get(k, k) for k in (et or {}).get('exige', []) if not r.get(k)]
        if mq: raise E(f'Pour entrer en « {r["etape"]} », renseignez ' + ', '.join(mq) + '.')


@apres('config')
def config_apres(x, a, r):
    if r['id'] == 'pipeline':   # les probabilités par étape restent lues dans les paramètres généraux
        g = x.get('params', 'general'); g['etapes'] = [[e['nom'], e['proba']] for e in r['v']]; x._auto = True
        try: x.ecrit('params', g)
        finally: x._auto = False


def etat_au(o, d):
    """Étape et montant d'une affaire à une date, d'après son historique."""
    if o['cree'] > d: return None
    h = [q for q in o['historique'] if q['date'][:10] <= d]
    return (h[-1]['etape'], h[-1]['montant']) if h else (o['historique'][0]['etape'], o['historique'][0]['montant'])


@action
def mouvements_pipeline(x, d):
    """Ce qui a fait bouger le portefeuille d'affaires entre deux dates."""
    interne(x); x.exige('opps', 'l'); d1, d2 = ok_date(d['du']), ok_date(d['au'])
    if d2 < d1: raise E('La période est inversée.')
    O = x.liste('opps'); out = {'du': d1, 'au': d2, 'entrees': [], 'gagnees': [], 'perdues': [], 'reports': [], 'valeur': [], 'debut': 0, 'fin': 0}; clos = ('Gagnée', 'Perdue'); L = lambda o, **k: {'id': o['id'], 'nom': o['nom'], 'compte': o['compte'], **k}
    for o in O:
        a, b = etat_au(o, d1), etat_au(o, d2)
        if a and a[0] not in clos: out['debut'] += a[1]
        if b and b[0] not in clos: out['fin'] += b[1]
        if d1 < o['cree'] <= d2: out['entrees'].append(L(o, montant=o['historique'][0]['montant'], date=o['cree']))
        for q in o['historique']:
            if d1 < q['date'][:10] <= d2 and q['etape'] in clos: out['gagnees' if q['etape'] == 'Gagnée' else 'perdues'].append(L(o, montant=q['montant'], date=q['date'], motif=o.get('motif', '')))
        for q in o.get('revisions', []):
            if not d1 < q['date'][:10] <= d2: continue
            if q['champ'] == 'Date de clôture' and q['apres'] and q['avant'] and q['apres'] > q['avant']: out['reports'].append(L(o, de=q['avant'], a=q['apres'], motif=q['motif'], montant=o['montant']))
            if q['champ'] == 'Montant': out['valeur'].append(L(o, de=q['avant'], a=q['apres'], ecart=(q['apres'] or 0) - (q['avant'] or 0), motif=q['motif']))
    out['bilan'] = {'entrees': sum(q['montant'] for q in out['entrees']), 'gagnees': sum(q['montant'] for q in out['gagnees']), 'perdues': sum(q['montant'] for q in out['perdues']), 'valeur': sum(q['ecart'] for q in out['valeur'])}
    return out


@action
def analyse_opps(x, d):
    """Taux de passage par étape et taux de réussite par axe, sur une période et sur la période précédente de même durée."""
    interne(x); x.exige('opps', 'l'); d1, d2 = ok_date(d['du']), ok_date(d['au']); axe = d.get('axe') or 'resp'
    if axe not in ('resp', 'activite', 'aeroport', 'source'): raise E('Axe inconnu.')
    n = (date.fromisoformat(d2[:10]) - date.fromisoformat(d1[:10])).days; p1 = (date.fromisoformat(d1[:10]) - timedelta(days=n)).isoformat(); et = [e['nom'] for e in cfg(x, 'pipeline')]; ld = {l['opp']: l for l in x.liste('leads') if l.get('opp')}
    def mesure(a, b):
        O = [o for o in x.liste('opps') if a < o['cree'] <= b or any(a < q['date'][:10] <= b for q in o['historique'])]
        atteint = lambda o, e: any(q['etape'] == e for q in o['historique']) or (o['etape'] == 'Gagnée' and e in et)
        pas = [{'etape': e, 'entrees': sum(1 for o in O if atteint(o, e)), 'suivante': sum(1 for o in O if (atteint(o, et[i + 1]) if i + 1 < len(et) else o['etape'] == 'Gagnée'))} for i, e in enumerate(et)]
        g = {}
        for o in O:
            k = (ld.get(o['id'], {}).get('source') or 'Sans lead') if axe == 'source' else o.get(axe) or 'Non renseigné'; q = g.setdefault(k, {'cle': k, 'affaires': 0, 'gagnees': 0, 'perdues': 0, 'montant': 0})
            q['affaires'] += 1; q['gagnees'] += o['etape'] == 'Gagnée'; q['perdues'] += o['etape'] == 'Perdue'; q['montant'] += o['montant'] if o['etape'] == 'Gagnée' else 0
        for q in g.values(): c = q['gagnees'] + q['perdues']; q['reussite'] = round(100 * q['gagnees'] / c) if c else None
        return {'passages': [{**q, 'taux': round(100 * q['suivante'] / q['entrees']) if q['entrees'] else None} for q in pas], 'axes': sorted(g.values(), key=lambda q: -q['affaires']), 'affaires': len(O)}
    return {'du': d1, 'au': d2, 'precedent': [p1, d1], 'axe': axe, 'periode': mesure(d1, d2), 'avant': mesure(p1, d1)}


# ================================================================== modèles de convention et d'offre (06.07, 07.07, 09.01)
@action
def appliquer_modele(x, d):
    """Reprend sur un projet de convention la durée, les modalités et les clauses d'un modèle."""
    interne(x); x.exige('conventions', 'm'); v = x.get('conventions', d['id']); m = next((q for q in cfg(x, 'modeles')['conventions'] if q['id'] == d['modele']), None)
    if not m: raise E('Modèle inconnu.')
    if v['statut'] != 'Préparation': raise E('Le modèle se choisit tant que la convention est en préparation.')
    if m['activites'] and v['activite'] not in m['activites']: raise E(f'Ce modèle est réservé à : {", ".join(m["activites"])}.')
    deb = date.fromisoformat(v['debut']); v['fin'] = deb.replace(year=deb.year + int(m['duree']), day=min(deb.day, 28)).isoformat(); v['preavis'] = m['preavis']; v['periodicite'] = m['periodicite']; v['modele'] = {'id': m['id'], 'nom': m['nom'], 'le': iso()}
    c0 = dict(v['conditions'][0], indexation=m['indexation'])
    garder = [c for c in v.get('clauses', []) if c.get('origine') != 'Modèle']
    v['clauses'] = [{'titre': c['titre'], 'type': c['type'], 'texte': c['texte'], 'origine': 'Modèle', 'derogation': ''} for c in m['clauses']] + garder
    v['conditions'] = [c0] + v['conditions'][1:]; x.ecrit('conventions', v); return {'clauses': len(v['clauses'])}


def tarif(x, produit, aeroport, categorie, le=None):
    """Prix applicable d'une prestation : barème le plus précis en vigueur pour le site et la catégorie du client."""
    le = le or jour(); best, sc = None, -1
    for b in cfg(x, 'baremes'):
        if not (b['debut'] <= le <= b['fin']): continue
        if b.get('aeroports') and aeroport not in b['aeroports']: continue
        if b.get('categories') and categorie not in b['categories']: continue
        n = bool(b.get('aeroports')) + bool(b.get('categories'))
        if n > sc: best, sc = b, n
    return {'prix': round(produit['prix'] * (best['coef'] if best else 1)), 'bareme': best['nom'] if best else 'Prix catalogue', 'coef': best['coef'] if best else 1}


def contexte_offre(x, o):
    op = x.get('opps', o['opp'], False) if o.get('opp') else None; c = x.get('comptes', o['compte'], False) or {}
    return (o.get('aeroport') or (op or {}).get('aeroport') or ''), c.get('categorie', '')


@action
def tarifs_applicables(x, d):
    interne(x); x.exige('opps', 'l'); c = x.get('comptes', d['compte'], False) or {}
    return [{'id': p['id'], 'nom': p['nom'], 'unite': p['unite'], 'catalogue': p['prix'], 'codeERP': p.get('codeERP'), 'valable': p.get('valable'), **tarif(x, p, d.get('aeroport') or '', c.get('categorie', ''), d.get('le'))} for p in x.liste('catalogue', lambda p: p['actif'])]


@action
def offre_modele(x, d):
    """Crée une offre à partir d'un modèle : lignes, validité et conditions reprises, prix du barème applicable."""
    interne(x); x.exige('offres', 'c'); m = next((q for q in cfg(x, 'modeles')['offres'] if q['id'] == d['modele']), None)
    if not m: raise E('Modèle inconnu.')
    op = x.get('opps', d['opp']) if d.get('opp') else None; cid = op['compte'] if op else d['compte']; c = x.get('comptes', cid); aer = (op or {}).get('aeroport') or d.get('aeroport') or ''
    o = S.creer(x, 'offres', {'objet': texte(d.get('objet') or (op or {}).get('nom'), 160, 'Indiquez l’objet de l’offre.'), 'compte': cid, 'opp': op['id'] if op else None, 'validite': dans(int(m['validiteJours'])), 'resp': x.user['id'], 'derogation': ''})
    cat = {p['id']: p for p in x.liste('catalogue')}; lg = [{'produit': l['produit'], 'qte': l['qte'], 'prix': tarif(x, cat[l['produit']], aer, c.get('categorie', ''))['prix']} for l in m['lignes'] if l['produit'] in cat and cat[l['produit']]['actif']]
    o['versions'][0]['lignes'] = lg; o['modele'] = {'id': m['id'], 'nom': m['nom']}; o['conditions'] = m.get('conditions', ''); o['aeroport'] = aer; x.ecrit('offres', o); return {'id': o['id']}


def controle_offre(x, o):
    """Contrôles avant émission : lignes, tarifs en vigueur, référence ERP, pièce de dérogation, validation."""
    v = o['versions'][-1]; cat = {p['id']: p for p in x.liste('catalogue')}; g = x.get('params', 'general'); aer, categ = contexte_offre(x, o); out = []
    def c(ok, t, bloque=True): out.append({'ok': bool(ok), 'texte': t, 'bloquant': bloque})
    c(v['lignes'], 'Au moins une ligne')
    c(all(l['produit'] in cat and cat[l['produit']]['actif'] for l in v['lignes']), 'Toutes les prestations figurent au catalogue en vigueur')
    c(all(cat.get(l['produit'], {}).get('valable', '9') >= jour() for l in v['lignes']), 'Tarifs en cours de validité')
    c(all(cat.get(l['produit'], {}).get('codeERP') for l in v['lignes']), 'Chaque prestation a sa référence de facturation ERP')
    ec = [cat[l['produit']]['nom'] for l in v['lignes'] if l['produit'] in cat and l['prix'] != tarif(x, cat[l['produit']], aer, categ)['prix']]
    c(not ec, 'Prix conformes au barème applicable' + (' (écart : ' + ', '.join(ec) + ')' if ec else ''), False)
    c(o['validite'] >= jour(), 'Date de validité à venir')
    der = v['remise'] > g['seuilRemise']
    if der:
        c(bool(o.get('derogation')), 'Dérogation justifiée')
        if cfg(x, 'pieces').get('derogationOffre'): c(any(k.get('lien') == '#/offres/' + o['id'] for k in x.liste('documents')), 'Pièce justificative de la dérogation jointe')
    c(o['statut'] in ('Validée', 'Envoyée', 'Acceptée', 'En négociation') or not (der or S.total_offre(o) > g['seuilMontant']) or any(q['avis'] == 'Approuvée' and q['v'] == v['v'] for q in o['validations']), 'Validation obtenue si les seuils sont dépassés')
    return out


@action
def controles_offre(x, d):
    interne(x); x.exige('offres', 'l'); return controle_offre(x, x.get('offres', d['id']))


@avant('offres')
def offre_avant(x, a, r):
    if a is None or a.get('statut') == r.get('statut'): return
    if r['statut'] == 'Envoyée':
        ko = [q['texte'] for q in controle_offre(x, r) if q['bloquant'] and not q['ok']]
        if ko: raise E('L’offre ne peut pas partir : ' + ' ; '.join(ko).lower() + '.')
    r.setdefault('cycle', []).append({'date': iso(), 'statut': r['statut'], 'par': x.user['id'] if x.user else 'système'})


@action
def synchroniser_devis(x, d):
    """Transmet l'offre à l'ERP pour qu'il crée son devis (interface simulée) et évite les doublons."""
    interne(x); x.exige('offres', 'm'); o = x.get('offres', d['id']); cat = {p['id']: p for p in x.liste('catalogue')}
    if o['statut'] not in ('Validée', 'Envoyée', 'Acceptée', 'En négociation'): raise E('Seule une offre validée se transmet à l’ERP.')
    if o.get('erp'): raise E(f'Cette offre est déjà transmise sous la référence {o["erp"]["ref"]}.')
    cle = (o['compte'], calculs.norme(o['objet']))
    dbl = next((q for q in x.liste('offres') if q['id'] != o['id'] and q.get('erp') and (q['compte'], calculs.norme(q['objet'])) == cle and q['statut'] not in ('Refusée', 'Expirée')), None)
    if dbl: raise E(f'Un devis ERP existe déjà pour ce client et cet objet : {dbl["erp"]["ref"]} (offre {dbl["ref"]}).')
    c = x.get('comptes', o['compte']); sans = [cat[l['produit']]['nom'] for l in o['versions'][-1]['lignes'] if not cat.get(l['produit'], {}).get('codeERP')]; err = 'Client inconnu de l’ERP' if not c.get('numeroERP') else ('Prestation sans référence ERP : ' + ', '.join(sans)) if sans else None
    f = x.flux('F09', f'Devis {o["ref"]}', 'CRM → ERP', 'offres', o['id'], len(o['versions'][-1]['lignes']), err)
    if err: return {'avertissement': 'Devis rejeté par l’ERP : ' + err}
    o['erp'] = {'ref': 'QT-' + o['ref'][4:], 'statut': 'Créé', 'date': iso(), 'flux': f['id'], 'lignes': [{'code': cat[l['produit']]['codeERP'], 'qte': l['qte'], 'prix': l['prix']} for l in o['versions'][-1]['lignes']]}; x.ecrit('offres', o); return {'ref': o['erp']['ref']}


# ================================================================== consultations (07)
@avant('consultations')
def consultation_avant(x, a, r):
    if a is not None and a.get('criteres') != r.get('criteres'):
        if a.get('ouverteLe'): raise E('Les critères ne changent plus après l’ouverture des plis.', 403)
        cr = r.get('criteres') or []
        if not cr or any(not str(c.get('nom') or '').strip() or not isinstance(c.get('poids'), (int, float)) or c['poids'] <= 0 for c in cr): raise E('Chaque critère a un nom et un poids positif.')
        if abs(sum(c['poids'] for c in cr) - 100) > .01: raise E('La somme des poids doit faire 100.')
        if len({c['nom'] for c in cr}) != len(cr): raise E('Deux critères portent le même nom.')
    for j in r.get('jalons') or []:
        if not j.get('nom') or not j.get('date'): raise E('Chaque jalon a un nom et une date.')


@action
def interesser(x, d):
    """Rattache une organisation intéressée à la consultation, avant tout dépôt de pli."""
    interne(x); x.exige('consultations', 'm'); k = x.get('consultations', d['id']); c = x.get('comptes', d['compte'])
    if d.get('interet') not in ('Fort', 'Moyen', 'Faible'): raise E('Précisez le niveau d’intérêt.')
    if d.get('statut') not in ('Invité', 'Dossier retiré', 'Visite du site', 'Désisté'): raise E('Statut de participation inconnu.')
    l = k.setdefault('interesses', []); q = next((q for q in l if q['compte'] == c['id']), None)
    if q: q.update(interet=d['interet'], statut=d['statut'], maj=iso())
    else: l.append({'compte': c['id'], 'interet': d['interet'], 'statut': d['statut'], 'depuis': jour(), 'maj': iso(), 'par': x.user['id']})
    x.ecrit('consultations', k)
    for o in x.liste('opps', lambda o: o['compte'] == c['id'] and o['etape'] not in ('Gagnée', 'Perdue') and not o.get('consultation') and (o.get('espace') == k['espace'] or (o['aeroport'] == k['aeroport'] and o['activite'] == k['activite']))): o['consultation'] = k['id']; x.ecrit('opps', o)


@action
def question_consultation(x, d):
    interne(x); x.exige('consultations', 'm'); k = x.get('consultations', d['id'])
    if k.get('ouverteLe'): raise E('Les questions se posent avant l’ouverture des plis.')
    k.setdefault('questions', []).append({'date': iso(), 'compte': d.get('compte') or None, 'question': texte(d.get('question'), 1000, 'Saisissez la question.'), 'reponse': '', 'repondue': None, 'diffusee': False, 'par': x.user['id']}); x.ecrit('consultations', k)


@action
def repondre_question(x, d):
    """La réponse est diffusée à tous les candidats intéressés, pour garder l'égalité de traitement."""
    interne(x); x.exige('consultations', 'm'); k = x.get('consultations', d['id']); q = k['questions'][int(d['index'])]
    q.update(reponse=texte(d.get('reponse'), 2000, 'Rédigez la réponse.'), repondue=iso(), diffusee=True, reponduPar=x.user['id']); x.ecrit('consultations', k); n = 0
    for i in k.get('interesses', []):
        if i['statut'] != 'Désisté': x.message('M2', i['compte'], {'reference': k['ref'], 'objet': 'Réponse à une question : ' + q['question'][:80]}, '#/consultations/' + k['id']); n += 1
    return {'diffusion': n}


@action
def declarer_infructueuse(x, d):
    interne(x); x.exige('consultations', 'v'); k = x.get('consultations', d['id'])
    if k.get('decision'): raise E('La décision est déjà prise.')
    if not k.get('ouverteLe') and k['limite'] > iso(): raise E('La consultation est encore ouverte aux candidatures.')
    k['decision'] = {'type': 'Non-attribution', 'index': None, 'compte': None, 'nom': None, 'montant': None, 'date': jour(), 'par': x.user['id'], 'reference': texte(d.get('reference'), 80, 'Indiquez la référence de la décision.'), 'autorite': texte(d.get('autorite'), 120, 'Indiquez l’autorité qui décide.'), 'motif': texte(d.get('motif'), 600, 'Indiquez le motif.')}
    k['etape'] = 'Sans suite'; x.ecrit('consultations', k, 'Non-attribution')


def _attribuer(x, d):
    r = _attribuer.origine(x, d); k = x.get('consultations', d['id']); k['decision'].update(type='Attribution', autorite=texte(d.get('autorite'), 120) or 'Direction commerciale'); x.ecrit('consultations', k); return r


@apres('consultations')
def consultation_apres(x, a, r):
    """À la décision, les affaires liées sont closes : gagnée pour l'attributaire, perdue pour les autres."""
    if not r.get('decision') or (a and a.get('decision')): return
    g = r['decision'].get('compte'); n = []
    for o in x.liste('opps', lambda o: o.get('consultation') == r['id'] and o['etape'] not in ('Gagnée', 'Perdue')):
        e = 'Gagnée' if g and o['compte'] == g else 'Perdue'
        o.update(etape=e, proba=100 if e == 'Gagnée' else 0, cloture=jour(), motif='' if e == 'Gagnée' else ('Consultation sans suite' if not g else 'Non retenu à la consultation ' + r['ref']))
        o['historique'].append({'date': jour(), 'etape': e, 'par': x.user['id'] if x.user else 'système', 'montant': o['montant']}); x.ecrit('opps', o); n.append({'opp': o['id'], 'etape': e})
    if n: r['suites'] = n; S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('consultations', r['id'], json.dumps(r, ensure_ascii=False)))


def pieces_manquantes(x, cle, lien):
    k = cfg(x, 'pieces'); dc = [q for q in x.liste('documents') if q.get('lien') == lien]; norm = lambda s: calculs.norme(s)
    return [{'piece': p, 'presente': any(norm(p) in norm(q.get('categorie', '') + q['nom']) for q in dc), 'bloquante': p in k.get('bloquantes', [])} for p in k.get(cle, [])]


@action
def controle_prealable(x, d):
    """Pièces exigées avant de finaliser une convention ou d'analyser un candidat, selon le mode de consultation."""
    interne(x); t = d['type']
    if t == 'conventions':
        v = x.get('conventions', d['id']); x.exige('conventions', 'l'); l = pieces_manquantes(x, 'Convention', '#/conventions/' + v['id'])
        l += [{'piece': 'Garantie constituée', 'presente': any(g['statut'] == 'Constituée' for g in v['garanties']), 'bloquante': False}, {'piece': 'Assurance en cours de validité', 'presente': any(a['fin'] >= jour() for a in v['assurances']), 'bloquante': False}]
        if v.get('consultation'): l.append({'piece': 'Décision d’attribution', 'presente': bool((x.get('consultations', v['consultation'], False) or {}).get('decision')), 'bloquante': True})
        return {'mode': 'Consultation' if v.get('consultation') else 'Gré à gré', 'pieces': l}
    k = x.get('consultations', d['id']); x.exige('consultations', 'l'); return {'mode': 'Consultation', 'pieces': pieces_manquantes(x, 'Consultation', '#/consultations/' + k['id'])}


@avant('conventions')
def convention_pieces(x, a, r):
    if a is None or a.get('statut') == r.get('statut') or r['statut'] != 'Signature': return
    mq = [p['piece'] for p in pieces_manquantes(x, 'Convention', '#/conventions/' + r['id']) if p['bloquante'] and not p['presente']]
    if mq: raise E('Pièces obligatoires manquantes avant la signature : ' + ', '.join(mq) + '.')


# ================================================================== objectifs (08.01 à 08.03)
INDICATEURS = {'CA des ventes': 'MAD', 'Opportunités gagnées': 'MAD', 'Redevances facturées': 'MAD', 'Taux d’occupation': '%', 'Visites réalisées': 'visites', 'Satisfaction': '/ 100', 'Qualitatif': 'niveau'}
AXES = {'aeroport': 'Aéroport', 'activite': 'Activité', 'resp': 'Commercial', 'equipe': 'Équipe', 'categorie': 'Portefeuille'}


@avant('objectifs')
def objectif_avant(x, a, r):
    if r.get('indicateur') not in INDICATEURS: raise E('Indicateur inconnu.')
    r['unite'] = INDICATEURS[r['indicateur']]; r.setdefault('periode', str(date.today().year)); r['type'] = 'Qualitatif' if r['indicateur'] == 'Qualitatif' else 'Quantitatif'
    if r.get('parent') and not x.get('objectifs', r['parent'], False): raise E('Objectif parent introuvable.')
    if r.get('periodes') and r.get('cleRepartition') == 'Saisie' and abs(sum(p['cible'] for p in r['periodes']) - r['cible']) > max(1, abs(r['cible']) * .001): raise E('La somme des périodes diffère de la cible annuelle.')


def perimetre_pdvs(x, per, pdvs, comptes, users):
    """Points de vente couverts par un périmètre d'objectif."""
    eq = {u['id'] for u in users if u.get('superieur') == per.get('equipe')} | {per.get('equipe')} if per.get('equipe') else None
    def ok(p):
        c = comptes.get(p['compte'], {})
        return (not per.get('aeroport') or p['aeroport'] == per['aeroport']) and (not per.get('activite') or p['activite'] == per['activite']) and (not per.get('compte') or p['compte'] == per['compte']) and (not per.get('resp') or c.get('resp') == per['resp']) and (not per.get('categorie') or c.get('categorie') == per['categorie']) and (eq is None or c.get('resp') in eq)
    return [p for p in pdvs if ok(p)]


def realise_mensuel(x, o, ctx):
    """Réalisé mois par mois de l'année de l'objectif. Renvoie {mois: valeur} ou None si l'indicateur ne se mesure pas."""
    an = str(o.get('periode') or date.today().year)[:4]; per = o.get('perimetre') or {}; ind = o['indicateur']; ps = perimetre_pdvs(x, per, ctx['pdvs'], ctx['comptes'], ctx['users']); ids = {p['id'] for p in ps}; cids = {p['compte'] for p in ps}; out = {}
    if ind == 'CA des ventes':
        for v in ctx['ventes']:
            if v['mois'][:4] == an and v['pdv'] in ids: out[v['mois']] = out.get(v['mois'], 0) + v['ca']
    elif ind == 'Opportunités gagnées':
        eq = {u['id'] for u in ctx['users'] if u.get('superieur') == per.get('equipe')} | {per.get('equipe')} if per.get('equipe') else None
        for q in ctx['opps']:
            c = ctx['comptes'].get(q['compte'], {})
            if q['etape'] == 'Gagnée' and q['cloture'][:4] == an and (not per.get('aeroport') or q['aeroport'] == per['aeroport']) and (not per.get('activite') or q['activite'] == per['activite']) and (not per.get('resp') or q['resp'] == per['resp']) and (not per.get('categorie') or c.get('categorie') == per['categorie']) and (eq is None or q['resp'] in eq) and (not per.get('compte') or q['compte'] == per['compte']): out[q['cloture'][:7]] = out.get(q['cloture'][:7], 0) + q['montant']
    elif ind == 'Redevances facturées':
        for f in ctx['factures']:
            if f['periode'][:4] == an and f['pdv'] in ids: out[f['periode']] = out.get(f['periode'], 0) + f['ht']
    elif ind == 'Visites réalisées':
        for a in ctx['activites']:
            if a['statut'] == 'Fait' and a['type'] in ('Visite', 'Rendez-vous') and a['date'][:4] == an and (not per or a.get('compte') in cids): out[a['date'][:7]] = out.get(a['date'][:7], 0) + 1
    else: return None
    return out


def contexte(x):
    return {'pdvs': x.liste('pdvs'), 'comptes': {c['id']: c for c in x.liste('comptes')}, 'users': x.liste('users'), 'ventes': x.liste('ventes'), 'opps': x.liste('opps'), 'factures': x.liste('factures') if x.peut('finances', 'l') or not x.user else [], 'activites': x.liste('activites'), 'espaces': x.liste('espaces')}


def ponctuel(x, o, ctx):
    per = o.get('perimetre') or {}
    if o['indicateur'] == 'Taux d’occupation':
        e = [q for q in ctx['espaces'] if (not per.get('aeroport') or q['aeroport'] == per['aeroport']) and (not per.get('activite') or q['activite'] == per['activite'])]
        return round(100 * sum(q['surface'] for q in e if q['statut'] == 'Loué') / sum(q['surface'] for q in e), 1) if e else None
    if o['indicateur'] == 'Satisfaction':
        cs = {p['compte'] for p in perimetre_pdvs(x, per, ctx['pdvs'], ctx['comptes'], ctx['users'])}; v = [ctx['comptes'][c]['satisfaction'] for c in cs if ctx['comptes'][c].get('satisfaction')]
        return round(sum(v) / len(v), 1) if v else None
    if o['indicateur'] == 'Qualitatif': return (o.get('evaluations') or [{}])[-1].get('niveau')
    return None


@action
def tableau_objectifs(x, d=None):
    """Pour chaque objectif : cible et réalisé par période, cumul, taux d'atteinte, et les incohérences de ventilation."""
    interne(x); x.exige('objectifs', 'l'); ctx = contexte(x); O = x.liste('objectifs'); out = []; mois_connus = sorted({v['mois'] for v in ctx['ventes']}); der = mois_connus[-1] if mois_connus else jour()[:7]
    for o in O:
        an = str(o.get('periode') or date.today().year)[:4]; rm = realise_mensuel(x, o, ctx); per = o.get('periodes') or calculs.periodiser(o['cible'], 'Linéaire', annee=int(an))
        if rm is None: v = ponctuel(x, o, ctx); out.append({'id': o['id'], 'mesure': 'ponctuelle', 'realise': v, 'atteinte': round(100 * v / o['cible'], 1) if v is not None and o['cible'] and o['type'] == 'Quantitatif' else None, 'periodes': []}); continue
        cum = cc = 0; lg = []
        for p in per:
            ms = [p['mois']] if 'T' not in p['mois'] else [f'{an}-{m:02d}' for m in range((int(p['mois'][-1]) - 1) * 3 + 1, int(p['mois'][-1]) * 3 + 1)]; ech = ms[-1] <= max(der, jour()[:7]); r = sum(rm.get(m, 0) for m in ms)
            if ech: cum += r; cc += p['cible']
            lg.append({'mois': p['mois'], 'cible': p['cible'], 'realise': r if ech else None, 'ecart': r - p['cible'] if ech else None, 'atteinte': round(100 * r / p['cible'], 1) if ech and p['cible'] else None})
        out.append({'id': o['id'], 'mesure': 'cumulée', 'realise': cum, 'cibleADate': cc, 'atteinte': round(100 * cum / cc, 1) if cc else None, 'atteinteAnnuelle': round(100 * cum / o['cible'], 1) if o['cible'] else None, 'periodes': lg})
    return {'objectifs': out, 'coherence': calculs.coherence(O), 'saison': calculs.poids_saisonniers(ctx['ventes'])}


@action
def periodiser_objectif(x, d):
    interne(x); x.exige('objectifs', 'm'); o = x.get('objectifs', d['id']); cle = d.get('cle')
    if cle == 'Saisie': per = [{'mois': p['mois'], 'cible': float(p['cible'])} for p in d['periodes']]
    elif cle in ('Linéaire', 'Saisonnière', 'Trimestrielle'): per = calculs.periodiser(o['cible'], cle, calculs.poids_saisonniers(x.liste('ventes')) if cle == 'Saisonnière' else None, int(str(o.get('periode') or date.today().year)[:4]))
    else: raise E('Clé de répartition inconnue.')
    o['periodes'] = per; o['cleRepartition'] = cle; x.ecrit('objectifs', o); return per


@action
def decliner_objectif(x, d):
    """Répartit un objectif entre aéroports, activités, commerciaux, équipes ou portefeuilles, au prorata du réalisé de l'an dernier."""
    interne(x); x.exige('objectifs', 'c'); o = x.get('objectifs', d['id']); axe = d['axe']
    if axe not in AXES: raise E('Axe de déclinaison inconnu.')
    if o['indicateur'] not in ('CA des ventes', 'Opportunités gagnées', 'Redevances facturées'): raise E('Cet indicateur ne se décline pas automatiquement.')
    if any(e.get('parent') == o['id'] and axe in (e.get('perimetre') or {}) for e in x.liste('objectifs')): raise E('Cet objectif est déjà décliné selon cet axe.')
    if axe in (o.get('perimetre') or {}): raise E('Cet objectif porte déjà sur une seule valeur de cet axe.')
    ctx = contexte(x); per = o.get('perimetre') or {}; ps = perimetre_pdvs(x, per, ctx['pdvs'], ctx['comptes'], ctx['users']); ms = sorted({v['mois'] for v in ctx['ventes']})[-12:]; ca = {}
    for v in ctx['ventes']:
        if v['mois'] in ms: ca[v['pdv']] = ca.get(v['pdv'], 0) + v['ca']
    us = {u['id']: u for u in ctx['users']}
    def cle(p):
        c = ctx['comptes'].get(p['compte'], {})
        return {'aeroport': p['aeroport'], 'activite': p['activite'], 'resp': c.get('resp'), 'categorie': c.get('categorie'), 'equipe': us.get(c.get('resp'), {}).get('superieur') or c.get('resp')}[axe]
    w = {}
    for p in ps:
        k = cle(p)
        if k: w[k] = w.get(k, 0) + ca.get(p['id'], 0)
    tot = sum(w.values())
    if not tot: raise E('Aucune vente sur ce périmètre pour calculer la répartition.')
    noms = {'aeroport': lambda k: x.get('aeroports', k)['nom'], 'resp': lambda k: us[k]['nom'], 'equipe': lambda k: 'Équipe de ' + us[k]['nom']}; n = 0; reste = o['cible']; cles = sorted(w, key=lambda k: -w[k])
    for i, k in enumerate(cles):
        c = round(o['cible'] * w[k] / tot) if i < len(cles) - 1 else reste; reste -= c
        S.creer(x, 'objectifs', {'nom': f'{o["nom"].split(",")[0]}, {noms.get(axe, lambda v: v)(k)}', 'cible': c, 'indicateur': o['indicateur'], 'perimetre': {**per, axe: k}, 'parent': o['id'], 'periode': o.get('periode'), 'resp': k if axe in ('resp', 'equipe') else o.get('resp')}); n += 1
    return {'crees': n}


@action
def evaluer_objectif(x, d):
    """Appréciation d'un objectif qualitatif, sur une échelle de 1 à 4."""
    interne(x); x.exige('objectifs', 'm'); o = x.get('objectifs', d['id'])
    if o.get('type') != 'Qualitatif': raise E('Seul un objectif qualitatif s’apprécie ainsi.')
    if d.get('niveau') not in (1, 2, 3, 4): raise E('Le niveau va de 1 (non atteint) à 4 (dépassé).')
    o.setdefault('evaluations', []).append({'date': iso(), 'par': x.user['id'], 'niveau': d['niveau'], 'commentaire': texte(d.get('commentaire'), 600, 'Justifiez l’appréciation.')}); x.ecrit('objectifs', o)


# ================================================================== prévisions (08.04 à 08.06)
def trimestre(d): return f'{d[:4]}-T{(int(d[5:7]) - 1) // 3 + 1}'


def subordonnes(users, uid):
    out, pile = [], [uid]
    while pile:
        p = pile.pop()
        for u in users:
            if u.get('superieur') == p and u['id'] not in out: out.append(u['id']); pile.append(u['id'])
    return out


@action
def prevision_detail(x, d):
    """Prévision des affaires ouvertes par trimestre de clôture et par axe, avec les ajustements des responsables."""
    interne(x); x.exige('previsions', 'l'); axe = d.get('axe') or 'resp'
    if axe not in ('resp', 'aeroport', 'activite', 'categorie', 'compte', 'direction'): raise E('Axe inconnu.')
    cs = {c['id']: c for c in x.liste('comptes')}; us = {u['id']: u for u in x.liste('users')}; g = {}; aj = {(a['resp'], a['trimestre']): a for a in x.liste('ajustements')}
    for o in x.liste('opps', lambda o: o['etape'] not in ('Gagnée', 'Perdue')):
        k = {'categorie': cs.get(o['compte'], {}).get('categorie'), 'direction': us.get(o['resp'], {}).get('superieur') or o['resp']}.get(axe, o.get(axe)) or 'Non renseigné'; t = trimestre(o['cloture'])
        q = g.setdefault((k, t), {'cle': k, 'trimestre': t, 'affaires': 0, 'total': 0, 'pondere': 0}); q['affaires'] += 1; q['total'] += o['montant']; q['pondere'] += round(o['montant'] * o['proba'] / 100)
    l = sorted(g.values(), key=lambda q: (q['trimestre'], -q['pondere']))
    if axe == 'resp':
        for q in l: a = aj.get((q['cle'], q['trimestre'])); q['ajuste'] = a['ajuste'] if a else None; q['hypothese'] = a['hypothese'] if a else ''
    return l


@action
def ajuster_prevision(x, d):
    """Un responsable corrige sa prévision calculée pour un trimestre et garde l'hypothèse de la révision."""
    interne(x); x.exige('previsions', 'l'); resp = d.get('resp') or x.user['id']; us = x.liste('users')
    if resp != x.user['id'] and resp not in subordonnes(us, x.user['id']) and not x.peut('previsions', 'v'): raise E('Vous ajustez votre prévision ou celle de votre équipe.', 403)
    t = d['trimestre']
    if not re.match(r'^\d{4}-T[1-4]$', t): raise E('Trimestre non valide.')
    cy = x.get('cycles', 'CY-' + jour()[:7], False)
    if cy and cy['statut'] == 'Gelé': raise E('Les prévisions du mois sont gelées.')
    calc = sum(round(o['montant'] * o['proba'] / 100) for o in x.liste('opps', lambda o: o['resp'] == resp and o['etape'] not in ('Gagnée', 'Perdue') and trimestre(o['cloture']) == t))
    if not isinstance(d.get('ajuste'), (int, float)) or d['ajuste'] < 0: raise E('Indiquez le montant ajusté.')
    a = x.get('ajustements', f'AJ-{resp}-{t}', False) or {'id': f'AJ-{resp}-{t}', 'resp': resp, 'trimestre': t, 'historique': []}
    a['historique'].append({'date': iso(), 'par': x.user['id'], 'calcule': calc, 'ajuste': d['ajuste'], 'hypothese': texte(d.get('hypothese'), 500, 'Décrivez l’hypothèse de la révision.')}); a.update(calcule=calc, ajuste=d['ajuste'], hypothese=a['historique'][-1]['hypothese'], date=iso(), par=x.user['id']); x.ecrit('ajustements', a)


@action
def consolidation_previsions(x, d=None):
    """Prévisions remontées par niveau de responsabilité : chacun, puis son équipe, puis la direction."""
    interne(x); x.exige('previsions', 'l'); us = [u for u in x.liste('users') if not u.get('compte') and u['actif']]; O = x.liste('opps', lambda o: o['etape'] not in ('Gagnée', 'Perdue')); aj = x.liste('ajustements'); t = (d or {}).get('trimestre') or trimestre(jour())
    visibles = {x.user['id'], *subordonnes(us, x.user['id'])} if not x.peut('previsions', 'v') else {u['id'] for u in us}
    def propre(u):
        c = sum(round(o['montant'] * o['proba'] / 100) for o in O if o['resp'] == u and trimestre(o['cloture']) == t); a = next((q for q in aj if q['resp'] == u and q['trimestre'] == t), None)
        return {'calcule': c, 'ajuste': a['ajuste'] if a else None, 'retenu': a['ajuste'] if a else c, 'hypothese': a['hypothese'] if a else '', 'affaires': sum(1 for o in O if o['resp'] == u and trimestre(o['cloture']) == t)}
    def noeud(u, niv=0):
        p = propre(u['id']); enf = [noeud(e, niv + 1) for e in us if e.get('superieur') == u['id']]; eq = p['retenu'] + sum(e['equipe'] for e in enf)
        return {'user': u['id'], 'nom': u['nom'], 'niveau': niv, **p, 'equipe': eq, 'enfants': enf, 'visible': u['id'] in visibles}
    return {'trimestre': t, 'arbre': [noeud(u) for u in us if not u.get('superieur') and (any(e.get('superieur') == u['id'] for e in us) or any(o['resp'] == u['id'] for o in O))]}


def cycle_du_mois(x, cree=True):
    m = jour()[:7]; c = x.get('cycles', 'CY-' + m, False)
    if c or not cree: return c
    k = cfg(x, 'revue'); c = {'id': 'CY-' + m, 'mois': m, 'statut': 'Ouvert', 'majAvant': f'{m}-{int(k["majAvant"]):02d}', 'validationAvant': f'{m}-{int(k["validationAvant"]):02d}', 'gelLe': f'{m}-{int(k["gelLe"]):02d}', 'soumissions': [], 'validation': None, 'gel': None, 'commentaires': []}
    x._auto = True
    try: x.ecrit('cycles', c)
    finally: x._auto = False
    return c


@action
def soumettre_prevision(x, d):
    """Chaque responsable d'affaires confirme que sa prévision du mois est à jour."""
    interne(x); x.exige('opps', 'm'); c = cycle_du_mois(x)
    if c['statut'] in ('Validé', 'Gelé'): raise E('La revue du mois est close.')
    if any(s['user'] == x.user['id'] for s in c['soumissions']): raise E('Vous avez déjà soumis votre prévision ce mois-ci.')
    c['soumissions'].append({'user': x.user['id'], 'date': iso(), 'commentaire': texte(d.get('commentaire'), 400), 'retard': jour() > c['majAvant']}); x.ecrit('cycles', c)


@action
def valider_cycle(x, d):
    interne(x); x.exige('previsions', 'v'); c = cycle_du_mois(x)
    if c['statut'] != 'Ouvert': raise E('La revue du mois est déjà validée.')
    att = [u['nom'] for u in x.liste('users') if any(o['resp'] == u['id'] and o['etape'] not in ('Gagnée', 'Perdue') for o in x.liste('opps')) and all(s['user'] != u['id'] for s in c['soumissions'])]
    if att and not d.get('forcer'): raise E('Prévision non soumise par : ' + ', '.join(att) + '. Relancez-les ou validez en l’état.')
    c['statut'] = 'Validé'; c['validation'] = {'par': x.user['id'], 'date': iso(), 'commentaire': texte(d.get('commentaire'), 400), 'manquants': att}; x.ecrit('cycles', c)


def _figer(x, d):
    """Le gel garde le détail des affaires, pour expliquer plus tard les variations d'une version à l'autre."""
    _figer.origine(x, d); p = sorted(x.liste('previsions'), key=lambda p: (p['date'], p['id']))[-1]
    p['detail'] = [{'id': o['id'], 'nom': o['nom'], 'montant': o['montant'], 'proba': o['proba'], 'cloture': o['cloture'], 'etape': o['etape'], 'resp': o['resp']} for o in x.liste('opps', lambda o: o['etape'] not in ('Gagnée', 'Perdue'))]
    p['ajuste'] = sum(a['ajuste'] - a['calcule'] for a in x.liste('ajustements')) + p['pondere']; S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('previsions', p['id'], json.dumps(p, ensure_ascii=False))); x.change.setdefault('previsions', {})[p['id']] = p
    c = cycle_du_mois(x); c['statut'] = 'Gelé'; c['gel'] = {'par': x.user['id'], 'date': iso(), 'prevision': p['id']}; x.ecrit('cycles', c)


@action
def volatilite(x, d):
    """Compare deux versions gelées de la prévision et explique l'écart : entrées, sorties, montants, dates, étapes."""
    interne(x); x.exige('previsions', 'l'); a, b = x.get('previsions', d['a']), x.get('previsions', d['b'])
    if a['date'] > b['date']: a, b = b, a
    if not a.get('detail') or not b.get('detail'): raise E('Le détail des affaires n’a pas été conservé pour l’une de ces versions.')
    A, B = {q['id']: q for q in a['detail']}, {q['id']: q for q in b['detail']}; pond = lambda q: round(q['montant'] * q['proba'] / 100); O = {o['id']: o for o in x.liste('opps')}; out = {'a': a['id'], 'b': b['id'], 'dateA': a['date'], 'dateB': b['date'], 'pondereA': a['pondere'], 'pondereB': b['pondere'], 'lignes': []}
    for i, q in B.items():
        if i not in A: out['lignes'].append({'opp': i, 'nom': q['nom'], 'nature': 'Entrée', 'effet': pond(q), 'detail': f'Nouvelle affaire en {q["etape"]}'})
    for i, q in A.items():
        if i not in B: e = O.get(i, {}).get('etape', 'Close'); out['lignes'].append({'opp': i, 'nom': q['nom'], 'nature': 'Sortie : ' + e.lower(), 'effet': -pond(q), 'detail': O.get(i, {}).get('motif') or ''}); continue
        n = B[i]
        if n['montant'] != q['montant']: out['lignes'].append({'opp': i, 'nom': q['nom'], 'nature': 'Montant', 'effet': round((n['montant'] - q['montant']) * q['proba'] / 100), 'detail': f'{q["montant"]:,.0f} → {n["montant"]:,.0f}'.replace(',', ' ')})
        if n['proba'] != q['proba']: out['lignes'].append({'opp': i, 'nom': q['nom'], 'nature': 'Étape', 'effet': round(n['montant'] * (n['proba'] - q['proba']) / 100), 'detail': f'{q["etape"]} → {n["etape"]}'})
        if n['cloture'] != q['cloture']: out['lignes'].append({'opp': i, 'nom': q['nom'], 'nature': 'Date', 'effet': 0, 'detail': f'{q["cloture"]} → {n["cloture"]}' + (' (change de trimestre)' if trimestre(n['cloture']) != trimestre(q['cloture']) else '')})
    out['explique'] = sum(q['effet'] for q in out['lignes']); out['ecart'] = b['pondere'] - a['pondere']; return out


# ================================================================== traitements périodiques
def cycle(x):
    n = 0; k = cfg(x, 'affectation').get('escaladeLeads', 5)
    for l in x.liste('leads', lambda l: l['statut'] == 'Nouveau' and l['recu'] <= dans(-int(k)) and not l.get('escalade')):
        l['escalade'] = True; l.setdefault('affectations', []).append({'date': iso(), 'de': l.get('resp'), 'a': l.get('resp'), 'par': 'système', 'motif': f'Escalade : sans prise en charge depuis {k} jours'}); x._auto = True
        try: x.ecrit('leads', l)
        finally: x._auto = False
        n += x.notifie('directeur', f'Lead à réaffecter, sans prise en charge depuis {k} jours : {l["societe"]}', '#/leads/' + l['id'], 'alerte', 'ESC' + l['id'])
    for o in x.liste('offres', lambda o: o['statut'] in ('Envoyée', 'En négociation') and o['validite'] < jour()):
        o['statut'] = 'Expirée'; x.ecrit('offres', o); n += x.notifie(o['resp'], f'Offre {o["ref"]} expirée sans réponse', '#/offres/' + o['id'], 'alerte', 'EXP' + o['id'])
    cycle_du_mois(x); return n


def installer():
    _attribuer.origine = S.ACTIONS['attribuer']; S.ACTIONS['attribuer'] = _attribuer
    _figer.origine = S.ACTIONS['figer_prevision']; S.ACTIONS['figer_prevision'] = _figer
