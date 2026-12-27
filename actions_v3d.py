"""Version 3, marketing et performance : segments, listes, campagnes, relances de créances, parcours, analyses des ventes, recommandations, revues."""
import hashlib, json, re
from datetime import date, datetime, timedelta
import calculs, extensions as X
from extensions import action, avant, apres, cfg, iso, jour, dans, E, S
from actions_v3 import interne, texte, ok_date, bilan_plan

X.CONFIG.update({
 'relances': ('Scénarios de relance des créances', {'scenarios': [
    {'id': 'SR1', 'nom': 'Rappel préventif', 'jours': -5, 'ton': 'Votre facture {reference} de {montant} arrive à échéance le {echeance}.', 'resp': 'responsable'},
    {'id': 'SR2', 'nom': 'Première relance', 'jours': 7, 'ton': 'Sauf erreur de notre part, la facture {reference} de {montant}, échue le {echeance}, reste à régler.', 'resp': 'responsable'},
    {'id': 'SR3', 'nom': 'Relance ferme', 'jours': 30, 'ton': 'La facture {reference} de {montant} est échue depuis plus de trente jours. Merci de nous indiquer la date de règlement.', 'resp': 'role:directeur'}], 'joursEntre': 7, 'montantMin': 1000}, lambda v: isinstance(v, dict)),
 'calendrier': ('Périodes commerciales de l’année', [{'nom': 'Vacances d’hiver', 'mois': [12, 1]}, {'nom': 'Vacances de printemps', 'mois': [4]}, {'nom': 'Retour des résidents à l’étranger', 'mois': [7, 8]}, {'nom': 'Rentrée', 'mois': [9]}], lambda v: isinstance(v, list)),
 'comparabilite': ('Critères de comparaison des points de vente', {'memeActivite': True, 'memeZone': False, 'surfaceTolerance': 60, 'ancienneteMois': 12, 'traficTolerance': 0, 'ecartVariation': 15}, lambda v: isinstance(v, dict)),
})
X.NOUVEAUX.update({'listes': 'marketing', 'relances': 'marketing', 'parcours': 'marketing'})


def _essai_relances(x, v, ctl, impact):
    sc = v.get('scenarios') if isinstance(v, dict) else None; ok = isinstance(sc, list) and sc and all(s.get('id') and s.get('nom') and isinstance(s.get('jours'), (int, float)) and s.get('ton') for s in sc); ctl(ok, 'Chaque scénario a un code, un nom, un délai en jours et un message')
    if not ok: return
    ctl(len({s['id'] for s in sc}) == len(sc) and len({s['jours'] for s in sc}) == len(sc), 'Aucun code ni délai en double'); ctl(all(set(re.findall(r'\{(\w+)\}', s['ton'])) <= {'reference', 'montant', 'echeance', 'societe'} for s in sc), 'Les messages n’emploient que les champs {reference}, {montant}, {echeance} et {societe}')
    ctl(all(s.get('resp', 'responsable') == 'responsable' or (str(s['resp']).startswith('role:') and s['resp'][5:] in S.ROLES) for s in sc), 'Le destinataire interne est le responsable du compte ou un profil existant'); ctl(isinstance(v.get('joursEntre'), (int, float)) and v['joursEntre'] >= 1 and isinstance(v.get('montantMin'), (int, float)) and v['montantMin'] >= 0, 'Le délai entre deux relances et le montant minimal sont des nombres positifs')
    n0 = len([q for q in encours(x) if not q['exclusion']]); n1 = len([q for q in _encours(x, v) if not q['exclusion']])
    impact.append(f'{n1} facture(s) à relancer avec ces règles, contre {n0} aujourd’hui')


X.ESSAIS.update({
 'relances': _essai_relances,
 'calendrier': lambda x, v, ctl, impact: (ctl(isinstance(v, list) and all(p.get('nom') and isinstance(p.get('mois'), list) and p['mois'] and all(isinstance(m, int) and 1 <= m <= 12 for m in p['mois']) for p in v), 'Chaque période a un nom et des mois de 1 à 12'), ctl(isinstance(v, list) and len({p.get('nom') for p in v}) == len(v), 'Aucun nom de période en double')),
 'comparabilite': lambda x, v, ctl, impact: (ctl(isinstance(v, dict) and all(isinstance(v.get(k), (int, float)) and not isinstance(v.get(k), bool) and v[k] >= 0 for k in ('surfaceTolerance', 'ancienneteMois', 'ecartVariation')) and isinstance(v.get('traficTolerance', 0), (int, float)) and v.get('traficTolerance', 0) >= 0, 'Tolérances de surface et de trafic, ancienneté et seuil de variation sont des nombres positifs'), ctl(isinstance(v, dict) and 1 <= (v.get('ecartVariation') or 0) <= 100, 'Le seuil de variation est compris entre 1 et 100 %'), impact.append(f'{sum(1 for p in x.liste("pdvs") if p["statut"] == "Ouvert" and not _pairs(x, p, v))} point(s) de vente ouverts resteraient sans implantation comparable') if isinstance(v, dict) and all(isinstance(v.get(k), (int, float)) for k in ('surfaceTolerance', 'ancienneteMois')) else None),
})


# ================================================================== segments : comportement, statique ou actualisable (13.01)
COMPORTEMENT = {'engagement': 'Indice d’engagement', 'echanges90': 'Échanges sur 90 jours', 'participations': 'Participations à des événements', 'reponsesCampagnes': 'Réponses aux campagnes', 'evolutionCA': 'Évolution du CA sur un an (%)', 'retards': 'Déclarations en retard sur 6 mois', 'demandesOuvertes': 'Demandes ouvertes', 'joursSansEchange': 'Jours depuis le dernier échange', 'caM2': 'CA par m² sur 12 mois'}


def comportement(x):
    """Indicateurs de comportement par compte, utilisables comme critères de segment."""
    T = jour(); l90 = dans(-90); l183 = dans(-183); ac = x.liste('activites'); cts = {p['id']: p['compte'] for p in x.liste('contacts')}; out = {}
    ms = sorted({v['mois'] for v in x.liste('ventes')}); a, b = set(ms[-12:]), set(ms[-24:-12]); pd = x.liste('pdvs'); pc = {p['id']: p['compte'] for p in pd}; ca = {}; surf = {}
    for p in pd:
        if p['statut'] == 'Ouvert': surf[p['compte']] = surf.get(p['compte'], 0) + p['surface']
    for v in x.liste('ventes'):
        q = ca.setdefault(pc[v['pdv']], [0, 0])
        if v['mois'] in a: q[0] += v['ca']
        elif v['mois'] in b: q[1] += v['ca']
    part = {}; rep = {}
    for ev in x.liste('evenements'):
        for i in ev['invites']:
            if i.get('present') or i.get('reponse') == 'Inscrit': part[cts.get(i['contact'])] = part.get(cts.get(i['contact']), 0) + 1
    for k in x.liste('campagnes'):
        for r in k.get('retours', []):
            if r['type'] in ('Réponse', 'Clic'): rep[cts.get(r['contact'])] = rep.get(cts.get(r['contact']), 0) + 1
    for c in x.liste('comptes'):
        i = c['id']; f = [q['date'] for q in ac if q.get('compte') == i and q['statut'] == 'Fait' and q['date'][:10] <= T]; n, n1 = ca.get(i, [0, 0])
        out[i] = {'engagement': c.get('engagement') or 0, 'echanges90': sum(1 for d in f if d[:10] >= l90), 'participations': part.get(i, 0), 'reponsesCampagnes': rep.get(i, 0), 'evolutionCA': round((n / n1 - 1) * 100, 1) if n1 else 0,
                  'retards': sum(1 for q in x.liste('declarations', lambda q: q['compte'] == i and q['echeance'] >= l183 and ((q['statut'] == 'Attendue' and q['echeance'] < T) or (q.get('recueLe') and q['recueLe'] > q['echeance'])))),
                  'demandesOuvertes': sum(1 for r in x.liste('reclamations', lambda r: r.get('compte') == i and r['statut'] not in ('Résolue', 'Clôturée'))), 'joursSansEchange': (date.today() - date.fromisoformat(max(f)[:10])).days if f else 999, 'caM2': round(n / surf[i]) if surf.get(i) else 0}
    return out


def _membres(x, s):
    """Membres d'un segment : figés s'il est statique, sinon recalculés, avec les critères de comportement."""
    if s.get('type') == 'Statique' and s.get('membres') is not None:
        ids = set(s['membres']); return [c for c in x.liste('comptes') if c['id'] in ids and c['statut'] not in ('Fusionné', 'Désactivé')]
    if not any(r[0] in COMPORTEMENT for r in s.get('regles', [])): return _membres.origine(x, s)
    k = comportement(x); orig = x.liste
    def liste(t, f=None):
        l = orig(t)
        if t == 'comptes': l = [{**c, **k.get(c['id'], {})} for c in l]
        return [q for q in l if f(q)] if f else l
    x.liste = liste
    try: return [x.get('comptes', c['id']) for c in _membres.origine(x, s)]
    finally: del x.liste


@action
def executer_segment(x, d):
    """Recalcule un segment et garde la date d'exécution et le volume ; un segment statique fige alors ses membres."""
    interne(x); x.exige('segments', 'm'); s = x.get('segments', d['id'])
    if d.get('type') in ('Statique', 'Dynamique'): s['type'] = d['type']
    if s.get('type') == 'Statique': s.pop('membres', None)
    m = [c['id'] for c in S.membres(x, s)]
    if s.get('type') == 'Statique': s['membres'] = m; s['fige'] = iso()
    s.setdefault('executions', []).insert(0, {'date': iso(), 'volume': len(m), 'par': x.user['id'] if x.user else 'système', 'criteres': json.dumps(s.get('regles', []), ensure_ascii=False)}); s['executions'] = s['executions'][:24]; x.ecrit('segments', s); return {'volume': len(m)}


@action
def comportements(x, d=None):
    interne(x); x.exige('segments', 'l'); return {'libelles': COMPORTEMENT, 'comptes': comportement(x)}


# ================================================================== listes de diffusion (13.02.001)
@action
def creer_liste(x, d):
    """Liste de destinataires tirée d'un segment, que l'on ajuste ensuite personne par personne."""
    interne(x); x.exige('campagnes', 'c'); m = []
    if d.get('segment'):
        ids = {c['id'] for c in S.membres(x, x.get('segments', d['segment']))}; m = [{'type': 'contact', 'id': p['id']} for p in x.liste('contacts', lambda p: p['compte'] in ids and p.get('statut', 'Actif') == 'Actif')]
    l = {'id': x.nid('LD'), 'nom': texte(d.get('nom'), 100, 'Nommez la liste.'), 'segment': d.get('segment') or None, 'membres': m, 'cree': iso(), 'par': x.user['id'], 'historique': [{'date': iso(), 'par': x.user['id'], 'texte': f'{len(m)} destinataire(s) tirés du segment' if m else 'Liste créée vide'}]}
    x.ecrit('listes', l); return {'id': l['id'], 'membres': len(m)}


@action
def modifier_liste(x, d):
    interne(x); x.exige('campagnes', 'm'); l = x.get('listes', d['id']); cle = lambda m: (m['type'], m['id']); deja = {cle(m) for m in l['membres']}; n = r = 0
    for m in d.get('ajouter') or []:
        if m.get('type') not in ('contact', 'compte', 'lead') or not x.get({'contact': 'contacts', 'compte': 'comptes', 'lead': 'leads'}[m['type']], m.get('id'), False): raise E('Destinataire inconnu.')
        if cle(m) not in deja: l['membres'].append({'type': m['type'], 'id': m['id']}); deja.add(cle(m)); n += 1
    ret = {(m['type'], m['id']) for m in d.get('retirer') or []}
    if ret: av = len(l['membres']); l['membres'] = [m for m in l['membres'] if cle(m) not in ret]; r = av - len(l['membres'])
    l['historique'].insert(0, {'date': iso(), 'par': x.user['id'], 'texte': f'{n} ajout(s), {r} retrait(s)'}); x.ecrit('listes', l); return {'membres': len(l['membres'])}


def destinataires_liste(x, l):
    """Contacts visés par une liste : le contact lui-même, le contact principal d'un compte, ou l'adresse d'un lead."""
    cts = {p['id']: p for p in x.liste('contacts')}; out = []
    for m in l['membres']:
        if m['type'] == 'contact' and m['id'] in cts: out.append(cts[m['id']])
        elif m['type'] == 'compte': out += [p for p in cts.values() if p['compte'] == m['id'] and p.get('principal')][:1]
        elif m['type'] == 'lead':
            q = x.get('leads', m['id'], False)
            if q and q.get('email'): out.append({'id': 'lead:' + q['id'], 'nom': q['nom'], 'email': q['email'], 'compte': q.get('compte'), 'statut': 'Actif', 'consent': {'email': True, 'sms': bool(q.get('tel')), 'portail': False}, 'themes': []})
    return out


def _audience(x, k):
    """Audience d'une campagne : segment ou liste, filtrée par consentement, restrictions et thèmes choisis."""
    if k.get('liste'):
        can = {'E-mail': 'email', 'SMS': 'sms', 'Portail': 'portail'}[k['canal']]; vus = set(); ok = []; ex = []; cs = {c['id']: c for c in x.liste('comptes')}
        for p in destinataires_liste(x, x.get('listes', k['liste'])):
            m = 'Inactif' if p.get('statut') != 'Actif' else 'Canal refusé par le contact' if not p['consent'].get(can) else 'Adresse invalide' if can == 'email' and '@' not in (p.get('email') or '') else 'Doublon' if (p.get('email') or p['id']) in vus else None
            vus.add(p.get('email') or p['id']); (ex.append({'contact': p['id'], 'motif': m}) if m else ok.append(p))
        ids = {p['compte']: cs.get(p['compte'], {'nom': ''}) for p in ok}
    else: ok, ex, ids = _audience.origine(x, k)
    cs = {c['id']: c for c in x.liste('comptes')}; th = k.get('theme'); garde = []
    for p in ok:
        c = cs.get(p.get('compte'), {}); pf = c.get('preferences') or {}
        m = 'Ne souhaite pas être sollicité' if p.get('neJamaisContacter') else 'Organisation : aucune sollicitation' if pf.get('aucuneSollicitation') else 'Thème non souhaité par le contact' if th and p.get('themes') and th not in p['themes'] else 'Thème refusé par l’organisation' if th and th in (pf.get('themesRefuses') or []) else None
        (ex.append({'contact': p['id'], 'motif': m}) if m else garde.append(p))
    return garde, ex, ids


# ================================================================== campagnes : étapes, approbation, suivi (13.03, 13.04)
PLAN_CAMPAGNE = [('Brief et objectif', 'Tâche', -14), ('Ciblage et liste des destinataires', 'Tâche', -10), ('Rédaction du message', 'Tâche', -7), ('Approbation du message', 'Approbation', -4), ('Envoi de test', 'Tâche', -2), ('Diffusion', 'Jalon', 0), ('Bilan de la campagne', 'Tâche', 21)]


@action
def preparer_campagne(x, d):
    """Pose le plan de préparation de la campagne : tâches, approbation du message, jalon de diffusion."""
    interne(x); x.exige('campagnes', 'm'); k = x.get('campagnes', d['id'])
    if k.get('etapes'): raise E('Cette campagne a déjà son plan de préparation.')
    deb = date.fromisoformat(k['debut'][:10]); dr = next((u['id'] for u in x.liste('users') if u['role'] == 'directeur' and u['actif']), k['resp'])
    k['etapes'] = [{'nom': n, 'type': t, 'resp': dr if t == 'Approbation' else k['resp'], 'date': (deb + timedelta(days=j)).isoformat(), 'statut': 'À faire', 'commentaire': ''} for n, t, j in PLAN_CAMPAGNE]; k.setdefault('decisions', []).append({'date': iso(), 'par': x.user['id'], 'texte': 'Plan de préparation créé'}); x.ecrit('campagnes', k)
    x.notifie(dr, f'Message de la campagne « {k["nom"]} » à approuver avant le {k["etapes"][3]["date"][8:]}/{k["etapes"][3]["date"][5:7]}', '#/campagnes/' + k['id'], 'action')


@action
def etape_campagne(x, d):
    interne(x); k = x.get('campagnes', d['id']); e = k['etapes'][int(d['index'])]; s = d.get('statut')
    if e['type'] == 'Approbation':
        if s not in ('Approuvé', 'Refusé'): raise E('Une approbation se rend par « Approuvé » ou « Refusé ».')
        if not x.peut('campagnes', 'v'): raise E('Votre profil ne permet pas d’approuver un message.', 403)
        if x.user['id'] == k.get('redacteur', k['resp']) and x.user['role'] != 'admin': raise E('Le rédacteur du message ne l’approuve pas lui-même.', 403)
        if s == 'Refusé' and not texte(d.get('commentaire')): raise E('Indiquez ce qui est à reprendre.')
        e['empreinte'] = hashlib.sha256((k.get('objetMessage', '') + '|' + k.get('message', '')).encode()).hexdigest()[:16] if s == 'Approuvé' else None
    else:
        x.exige('campagnes', 'm')
        if s not in ('À faire', 'En cours', 'Fait'): raise E('Statut inconnu.')
    e.update(statut=s, commentaire=texte(d.get('commentaire'), 300), le=iso(), par=x.user['id'])
    if d.get('date'): e['date'] = ok_date(d['date'])
    if d.get('resp') and x.get('users', d['resp'], False): e['resp'] = d['resp']
    k.setdefault('decisions', []).append({'date': iso(), 'par': x.user['id'], 'texte': f'{e["nom"]} : {s.lower()}' + (' (' + e['commentaire'] + ')' if e['commentaire'] else '')}); x.ecrit('campagnes', k)
    if e['type'] == 'Approbation': x.notifie(k['resp'], f'Message de « {k["nom"]} » {s.lower()}', '#/campagnes/' + k['id'], 'info' if s == 'Approuvé' else 'alerte')


@avant('campagnes')
def campagne_avant(x, a, r):
    """Modifier un message déjà approuvé annule l'approbation."""
    if a is None: r.setdefault('redacteur', x.user['id'] if x.user else None); return
    if (a.get('message'), a.get('objetMessage')) != (r.get('message'), r.get('objetMessage')):
        r['redacteur'] = x.user['id'] if x.user else r.get('redacteur')
        for e in r.get('etapes') or []:
            if e['type'] == 'Approbation' and e['statut'] == 'Approuvé': e.update(statut='À faire', commentaire='Message modifié après approbation', empreinte=None); r.setdefault('decisions', []).append({'date': iso(), 'par': x.user['id'] if x.user else 'système', 'texte': 'Message modifié : l’approbation est à redemander'})
    if a.get('statut') != r.get('statut'): r.setdefault('decisions', []).append({'date': iso(), 'par': x.user['id'] if x.user else 'système', 'texte': f'Statut : {a.get("statut")} → {r["statut"]}'})


def _lancer_campagne(x, d):
    k = x.get('campagnes', d['id']); ap = [e for e in k.get('etapes') or [] if e['type'] == 'Approbation']
    if ap and any(e['statut'] != 'Approuvé' for e in ap): raise E('Le message doit être approuvé avant la diffusion.')
    r = _lancer_campagne.origine(x, d); k = x.get('campagnes', d['id']); cts = {p['id']: p for p in x.liste('contacts')}
    for m in x.liste('messages', lambda m: m.get('campagne') == k['id'] and '{' in m['objet'] + m['texte']):
        p = cts.get(m.get('contact'))
        if p: v = personnaliser(x, p, x.get('comptes', p['compte'], False)); m['objet'] = remplir(m['objet'], v); m['texte'] = remplir(m['texte'], v); x.ecrit('messages', m)
    for e in k.get('etapes') or []:
        if e['type'] == 'Jalon' and e['statut'] != 'Fait': e.update(statut='Fait', le=iso(), par=x.user['id'])
    k.setdefault('retours', []); x.ecrit('campagnes', k); return r


@action
def suspendre_campagne(x, d):
    interne(x); x.exige('campagnes', 'v'); k = x.get('campagnes', d['id'])
    if d.get('reprendre'):
        if k['statut'] != 'Suspendue': raise E('Cette campagne n’est pas suspendue.')
        k['statut'] = k.pop('avantSuspension', 'Planifiée')
    else:
        if k['statut'] not in ('Planifiée', 'Active', 'En cours'): raise E('Seule une campagne prévue ou active se suspend.')
        k['avantSuspension'] = k['statut']; k['statut'] = 'Suspendue'
    k['motifSuspension'] = texte(d.get('motif'), 300, 'Indiquez le motif.'); x.ecrit('campagnes', k)


def personnaliser(x, p, c):
    """Champs disponibles dans un message, pour un destinataire."""
    u = x.get('users', (c or {}).get('resp'), False) or {}
    return {'contact': p['nom'], 'societe': (c or {}).get('nom', ''), 'fonction': p.get('fonction', ''), 'enseigne': ((c or {}).get('enseignes') or [(c or {}).get('nom', '')])[0], 'responsable': u.get('nom', '')}


def remplir(t, v): return re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]) if m[1] in v else m[0], t or '')


@action
def apercu_message(x, d):
    """Message tel que le recevra un destinataire, avec ses champs remplis."""
    interne(x); x.exige('campagnes', 'l'); k = x.get('campagnes', d['id']); p = x.get('contacts', d['contact']); v = personnaliser(x, p, x.get('comptes', p['compte']))
    return {'objet': remplir(k.get('objetMessage'), v), 'texte': remplir(k.get('message'), v), 'champs': list(v), 'inconnus': sorted(set(re.findall(r'\{(\w+)\}', (k.get('objetMessage') or '') + (k.get('message') or ''))) - set(v))}


@action
def retour_campagne(x, d):
    """Enregistre la réaction d'un destinataire : ouverture, clic, réponse, désabonnement ou rebond."""
    interne(x); x.exige('campagnes', 'm'); k = x.get('campagnes', d['id']); t = d.get('type')
    if t not in ('Ouvert', 'Clic', 'Réponse', 'Désabonnement', 'Rebond'): raise E('Type de retour inconnu.')
    if d['contact'] not in (k.get('envois') or []): raise E('Ce contact n’a pas reçu la campagne.')
    if any(r['contact'] == d['contact'] and r['type'] == t for r in k.get('retours', [])): raise E('Ce retour est déjà enregistré.')
    p = x.get('contacts', d['contact'], False) or {'id': d['contact'], 'nom': (x.get('leads', d['contact'][5:], False) or {}).get('nom', 'Prospect'), 'compte': None, 'prospect': True}; r = {'contact': p['id'], 'type': t, 'date': iso(), 'note': texte(d.get('note'), 400), 'par': x.user['id'], 'suite': None}
    cle = {'Ouvert': 'ouverts', 'Clic': 'clics', 'Réponse': 'reponses', 'Désabonnement': 'desabonnes', 'Rebond': 'rebonds'}[t]; k['stats'][cle] = k['stats'].get(cle, 0) + 1
    if t == 'Réponse':
        c = x.get('comptes', p['compte'], False) or {}; x.tache(f'Donner suite à la réponse de {p["nom"]} (campagne « {k["nom"]} »)', p['compte'], c.get('resp') or k['resp'], 2, '#/campagnes/' + k['id'], k['id'] + p['id']); r['suite'] = 'Tâche créée pour ' + ((x.get('users', c.get('resp') or k['resp'], False) or {}).get('nom') or 'le responsable')
    if t == 'Désabonnement' and not p.get('prospect'): can = {'E-mail': 'email', 'SMS': 'sms', 'Portail': 'portail'}[k['canal']]; p['consent'][can] = False; p.setdefault('consentHistorique', []).append({'date': iso(), 'canal': can, 'valeur': False, 'origine': 'Campagne ' + k['nom']}); x.ecrit('contacts', p)
    if t == 'Rebond': k['stats']['delivres'] = max(0, k['stats'].get('delivres', 0) - 1)
    k.setdefault('retours', []).append(r); x.ecrit('campagnes', k); return {'stats': k['stats']}


# ================================================================== relances de créances (13.05)
def encours(x, le=None): return _encours(x, cfg(x, 'relances'), le)


def _encours(x, k, le=None):
    """Factures à relancer selon les scénarios, avec les motifs d'exclusion : payée, contestée, engagement, relance récente."""
    T = le or jour(); R = x.liste('relances'); out = []; cs = {c['id']: c for c in x.liste('comptes')}
    cont = {p.get('facture') for p in x.liste('penalites') if p['statut'] == 'Contestée'} | {f for r in x.liste('reclamations') if r['categorie'] == 'Facturation' and r['statut'] not in ('Résolue', 'Clôturée') for f in [r.get('facture')] if f}
    cptes_cont = {r['compte'] for r in x.liste('reclamations') if r['categorie'] == 'Facturation' and r['statut'] not in ('Résolue', 'Clôturée') and not r.get('facture')}
    for f in x.liste('factures', lambda f: f['paye'] < f['ttc']):
        j = (date.fromisoformat(T) - date.fromisoformat(f['echeance'])).days; sc = None
        for s in sorted(k['scenarios'], key=lambda s: s['jours']):
            if j >= s['jours']: sc = s
        if not sc or j > 400: continue
        mes = sorted([r for r in R if r['facture'] == f['id']], key=lambda r: r['date']); der = mes[-1] if mes else None; reste = f['ttc'] - f['paye']
        ex = 'Montant sous le seuil' if reste < k.get('montantMin', 0) else 'Facture contestée' if f['id'] in cont or f['compte'] in cptes_cont else None
        if not ex and der:
            rp = max((r['reponse'] for r in mes if r.get('reponse') and r['reponse'].get('type') != 'Sans réponse'), key=lambda q: q['le'], default={})
            if rp.get('type') == 'Engagement' and rp.get('date', '') >= T: ex = f'Engagement de paiement au {rp["date"][8:]}/{rp["date"][5:7]}'
            elif rp.get('type') == 'Paiement annoncé' and (date.fromisoformat(T) - date.fromisoformat(rp['le'][:10])).days < 10: ex = 'Paiement annoncé, en attente de l’ERP'
            elif rp.get('type') == 'Contestation': ex = 'Facture contestée'
            elif der['scenario'] == sc['id']: ex = 'Déjà relancée à ce stade'
            elif (date.fromisoformat(T) - date.fromisoformat(der['date'][:10])).days < k.get('joursEntre', 7): ex = 'Relance trop récente'
        out.append({'facture': f['id'], 'compte': f['compte'], 'nom': cs.get(f['compte'], {}).get('nom', ''), 'reste': reste, 'echeance': f['echeance'], 'jours': j, 'scenario': sc['id'], 'scenarioNom': sc['nom'], 'exclusion': ex, 'relances': len(mes)})
    return sorted(out, key=lambda q: -q['jours'])


def relanceur(x):
    """Relancer une créance suppose de voir les finances, et soit de gérer les campagnes, soit de gérer les comptes."""
    interne(x); x.exige('factures', 'l')
    if not (x.peut('campagnes', 'c') or x.peut('comptes', 'm')): raise E('Votre profil ne permet pas cette opération.', 403)


@action
def creances_a_relancer(x, d=None):
    relanceur(x); return encours(x)


@action
def lancer_relances(x, d):
    """Envoie les relances du scénario choisi à toute l'audience retenue, en écartant les exclusions."""
    relanceur(x); k = cfg(x, 'relances'); sc = {s['id']: s for s in k['scenarios']}; ids = set(d.get('factures') or []); n = 0; ex = 0
    for q in encours(x):
        if (d.get('scenario') and q['scenario'] != d['scenario']) or (ids and q['facture'] not in ids): continue
        if q['exclusion']: ex += 1; continue
        s = sc[q['scenario']]; c = x.get('comptes', q['compte']); v = {'reference': q['facture'], 'montant': f'{q["reste"]:,.0f} MAD'.replace(',', ' '), 'echeance': f'{q["echeance"][8:]}/{q["echeance"][5:7]}/{q["echeance"][:4]}', 'societe': c['nom']}
        t = re.sub(r'\{(\w+)\}', lambda m: v.get(m[1], ''), s['ton']); resp = c.get('resp') if s.get('resp', 'responsable') == 'responsable' else s['resp'][5:]
        x.ecrit('messages', {'id': x.nid('MSG'), 'compte': c['id'], 'dest': c.get('email', ''), 'objet': f'{s["nom"]} : facture {q["facture"]}', 'texte': f'Bonjour,\n\n{t}\n\nSi le règlement est parti, merci d’ignorer ce message.', 'canal': 'E-mail', 'date': iso(), 'statut': 'Simulé', 'lien': '#/comptes/' + c['id'] + '/finances', 'facture': q['facture']})
        x.ecrit('relances', {'id': x.nid('RL'), 'facture': q['facture'], 'compte': c['id'], 'scenario': s['id'], 'scenarioNom': s['nom'], 'date': iso(), 'montant': q['reste'], 'resp': resp, 'par': x.user['id'], 'statut': 'Envoyée', 'reponse': None}); n += 1
        if s['jours'] >= 30: x.notifie(resp if resp in S.ROLES else (resp or 'directeur'), f'Relance ferme envoyée à {c["nom"]} : {v["montant"]}', '#/comptes/' + c['id'] + '/finances', 'alerte')
    return {'envoyees': n, 'exclues': ex}


@action
def reponse_relance(x, d):
    """Suite donnée par le concessionnaire : paiement annoncé, engagement à une date, contestation, ou rien."""
    relanceur(x); r = x.get('relances', d['id']); t = d.get('type')
    if t not in ('Paiement annoncé', 'Engagement', 'Contestation', 'Sans réponse'): raise E('Type de réponse inconnu.')
    if t == 'Engagement' and ok_date(d.get('date') or '', 'date d’engagement')[:10] < jour(): raise E('La date d’engagement est passée.')
    r['reponse'] = {'type': t, 'date': d.get('date') or '', 'note': texte(d.get('note'), 400), 'le': iso(), 'par': x.user['id']}; r['statut'] = 'Répondue' if t != 'Sans réponse' else 'Sans réponse'; x.ecrit('relances', r)
    if t == 'Contestation': c = x.get('comptes', r['compte']); x.tache(f'Instruire la contestation de la facture {r["facture"]} ({c["nom"]})', c['id'], c.get('resp'), 3, '#/comptes/' + c['id'] + '/finances')


# ================================================================== parcours (13.06)
TYPES_ETAPE = ('message', 'attente', 'tache', 'condition', 'sortie')
CONDITIONS = {'declaration_recue': 'Toutes les déclarations échues sont reçues', 'echange_recent': 'Un échange a eu lieu depuis l’entrée', 'aucune_facture_echue': 'Aucune facture échue', 'convention_renouvelee': 'Plus de convention à moins de 90 jours'}


@action
def enregistrer_parcours(x, d):
    interne(x); x.exige('campagnes', 'v'); p = x.get('parcours', d['id']) if d.get('id') else {'id': x.nid('PC'), 'inscriptions': [], 'anomalies': [], 'cree': iso(), 'par': x.user['id'], 'actif': False}
    et = d.get('etapes') or []
    if not et: raise E('Un parcours a au moins une étape.')
    for e in et:
        if e.get('type') not in TYPES_ETAPE: raise E('Type d’étape inconnu.')
        if e['type'] == 'attente' and (not isinstance(e.get('jours'), (int, float)) or e['jours'] < 1): raise E('Une attente dure au moins un jour.')
        if e['type'] in ('message', 'tache') and not texte(e.get('texte')): raise E('Rédigez le texte de chaque message et de chaque tâche.')
        if e['type'] == 'condition' and e.get('condition') not in CONDITIONS: raise E('Condition de sortie inconnue.')
    if not x.get('segments', d.get('segment'), False): raise E('Choisissez le segment qui alimente le parcours.')
    if p.get('inscriptions') and json.dumps(et, sort_keys=True) != json.dumps(p.get('etapes'), sort_keys=True) and any(i['statut'] == 'En cours' for i in p['inscriptions']): raise E('Des comptes sont en cours de parcours : suspendez-le et attendez leur sortie avant de changer les étapes.')
    p.update(nom=texte(d.get('nom'), 100, 'Nommez le parcours.'), segment=d['segment'], canal=d.get('canal') if d.get('canal') in ('E-mail', 'SMS', 'Portail') else 'E-mail', etapes=[{'type': e['type'], 'texte': texte(e.get('texte'), 600), 'jours': int(e.get('jours') or 0), 'condition': e.get('condition') or ''} for e in et], frequenceJours=max(0, int(d.get('frequenceJours') or 3)), reentree=bool(d.get('reentree')))
    x.ecrit('parcours', p); return {'id': p['id']}


@action
def basculer_parcours(x, d):
    """Active ou suspend un parcours. La suspension gèle les inscriptions là où elles sont."""
    interne(x); x.exige('campagnes', 'v'); p = x.get('parcours', d['id']); p['actif'] = bool(d.get('actif')); p.setdefault('journal', []).insert(0, {'date': iso(), 'par': x.user['id'], 'texte': ('Activé' if p['actif'] else 'Suspendu') + (' : ' + texte(d.get('motif'), 200) if d.get('motif') else '')}); x.ecrit('parcours', p)


def condition_vraie(x, cle, cid, entre, T):
    if cle == 'declaration_recue': return not x.liste('declarations', lambda q: q['compte'] == cid and q['statut'] == 'Attendue' and q['echeance'] < T)
    if cle == 'echange_recent': return bool(x.liste('activites', lambda a: a.get('compte') == cid and a['statut'] == 'Fait' and entre[:10] <= a['date'][:10] <= T))
    if cle == 'aucune_facture_echue': return not x.liste('factures', lambda f: f['compte'] == cid and f['paye'] < f['ttc'] and f['echeance'] < T)
    if cle == 'convention_renouvelee': lim = (date.fromisoformat(T) + timedelta(days=90)).isoformat(); return not x.liste('conventions', lambda v: v['compte'] == cid and v['statut'] == S.ACTIF and v['fin'] <= lim)
    return False


def avancer(x, p, T):
    """Fait avancer un parcours jusqu'à la date T : inscrit les nouveaux membres du segment, exécute les étapes arrivées à échéance."""
    can = {'E-mail': 'email', 'SMS': 'sms', 'Portail': 'portail'}[p['canal']]; ins = p['inscriptions']; n = {'inscrits': 0, 'messages': 0, 'taches': 0, 'sortis': 0, 'termines': 0, 'anomalies': 0}; cs = {c['id']: c for c in x.liste('comptes')}
    def anomalie(cid, t):
        p['anomalies'].insert(0, {'date': T, 'compte': cid, 'texte': t}); p['anomalies'] = p['anomalies'][:60]; n['anomalies'] += 1
    for c in S.membres(x, x.get('segments', p['segment'])):
        anc = [i for i in ins if i['compte'] == c['id']]
        if not anc or (p.get('reentree') and all(i['statut'] != 'En cours' for i in anc) and max(i['maj'] for i in anc)[:10] < (date.fromisoformat(T) - timedelta(days=90)).isoformat()): ins.append({'compte': c['id'], 'etape': 0, 'entre': T, 'prochain': T, 'statut': 'En cours', 'maj': T, 'journal': [], 'dernierMessage': ''}); n['inscrits'] += 1
    for i in ins:
        garde = 0
        while i['statut'] == 'En cours' and i['prochain'] <= T and garde < 20:
            garde += 1
            if i['etape'] >= len(p['etapes']): i['statut'] = 'Terminé'; n['termines'] += 1; break
            e = p['etapes'][i['etape']]; c = cs.get(i['compte'])
            if not c or c['statut'] in ('Fusionné', 'Désactivé'): i['statut'] = 'Sorti'; i['journal'].append({'date': T, 'texte': 'Compte inactif'}); n['sortis'] += 1; break
            if e['type'] == 'attente': i['prochain'] = (date.fromisoformat(i['prochain']) + timedelta(days=e['jours'])).isoformat(); i['journal'].append({'date': T, 'texte': f'Attente de {e["jours"]} jour(s)'})
            elif e['type'] == 'condition':
                if condition_vraie(x, e['condition'], c['id'], i['entre'], T): i['statut'] = 'Sorti'; i['journal'].append({'date': T, 'texte': 'Sortie : ' + CONDITIONS[e['condition']].lower()}); n['sortis'] += 1; break
                i['journal'].append({'date': T, 'texte': 'Condition non remplie : le parcours continue'})
            elif e['type'] == 'sortie': i['statut'] = 'Terminé'; n['termines'] += 1; i['journal'].append({'date': T, 'texte': 'Fin du parcours'}); break
            elif e['type'] == 'tache': x.tache(re.sub(r'\{societe\}', c['nom'], e['texte']), c['id'], c.get('resp'), 2, '#/comptes/' + c['id'], f'PC{p["id"]}{c["id"]}{i["etape"]}{i["entre"]}'); n['taches'] += 1; i['journal'].append({'date': T, 'texte': 'Tâche créée'})
            else:
                ct = next((q for q in x.liste('contacts') if q['compte'] == c['id'] and q.get('principal') and q.get('statut', 'Actif') == 'Actif'), None)
                if i['dernierMessage'] and (date.fromisoformat(T) - date.fromisoformat(i['dernierMessage'])).days < p['frequenceJours']: i['prochain'] = (date.fromisoformat(i['dernierMessage']) + timedelta(days=p['frequenceJours'])).isoformat(); i['journal'].append({'date': T, 'texte': 'Message reporté : fréquence maximale atteinte'}); continue
                if not ct or not ct['consent'].get(can) or ct.get('neJamaisContacter') or (c.get('preferences') or {}).get('aucuneSollicitation'): anomalie(c['id'], 'Message non envoyé : ' + ('aucun contact principal' if not ct else 'canal refusé ou sollicitation interdite')); i['journal'].append({'date': T, 'texte': 'Message non envoyé (consentement)'})
                elif can == 'email' and '@' not in (ct.get('email') or ''): anomalie(c['id'], 'Message non envoyé : adresse e-mail manquante'); i['journal'].append({'date': T, 'texte': 'Message non envoyé (adresse)'})
                else:
                    t = e['texte'].replace('{contact}', ct['nom']).replace('{societe}', c['nom']); x.ecrit('messages', {'id': x.nid('MSG'), 'compte': c['id'], 'contact': ct['id'], 'dest': ct.get('email', ''), 'objet': p['nom'], 'texte': t, 'canal': p['canal'], 'date': T + 'T09:00', 'statut': 'Simulé', 'lien': '#/parcours/' + p['id'], 'parcours': p['id']}); n['messages'] += 1; i['dernierMessage'] = T; i['journal'].append({'date': T, 'texte': 'Message envoyé à ' + ct['nom']})
            i['etape'] += 1; i['maj'] = T
            if i['statut'] == 'En cours' and i['etape'] >= len(p['etapes']): i['statut'] = 'Terminé'; n['termines'] += 1
    p['dernierPassage'] = T; x._auto = True
    try: x.ecrit('parcours', p)
    finally: x._auto = False
    return n


@action
def avancer_parcours(x, d):
    """Exécute les parcours actifs. `jours` simule le temps qui passe, pour montrer les attentes et les relances dans la maquette."""
    interne(x); x.exige('campagnes', 'v'); j = max(0, min(120, int(d.get('jours') or 0))); tot = {}
    P = [x.get('parcours', d['id'])] if d.get('id') else x.liste('parcours', lambda p: p['actif'])
    for p in P:
        if not p['actif']: raise E('Ce parcours est suspendu.')
        base = date.fromisoformat(p.get('dernierPassage') or jour())
        for k in range(j + 1):
            r = avancer(x, p, max(base + timedelta(days=k), date.today() if not j else base + timedelta(days=k)).isoformat())
            for a, b in r.items(): tot[a] = tot.get(a, 0) + b
    return tot


# ================================================================== préférences de communication (13.07.001)
@avant('contacts')
def consentement_trace(x, a, r):
    if a is None or a.get('consent') == r.get('consent') or len(r.get('consentHistorique') or []) > len(a.get('consentHistorique') or []): return
    for k, v in (r.get('consent') or {}).items():
        if (a.get('consent') or {}).get(k) != v: r.setdefault('consentHistorique', []).append({'date': iso(), 'canal': k, 'valeur': bool(v), 'origine': 'Saisie de ' + (x.user['nom'] if x.user else 'système')})


@avant('comptes')
def preferences_compte(x, a, r):
    p = r.get('preferences')
    if p is None: return
    th = cfg(x, 'listes')['themes']
    if any(t not in th for t in p.get('themesRefuses') or []) or any(c not in ('email', 'sms', 'portail', 'telephone') for c in p.get('canaux') or []): raise E('Préférence de communication inconnue.')


# ================================================================== analyses des ventes (14)
def articles(famille):
    """Détail par article d'une famille. COSMOS ne remonte ici que les familles : les articles sont une répartition simulée, stable d'un appel à l'autre."""
    h = int(hashlib.md5(famille.encode()).hexdigest(), 16); noms = ['premium', 'classique', 'format voyage', 'coffret']; parts = [[.46, .31, .23], [.5, .3, .2], [.4, .35, .25]][h % 3]; prix = [1.45, .95, .6]
    return [{'article': f'{famille} {noms[(h + i) % 4]}', 'part': parts[i], 'prix': prix[i]} for i in range(3)]


def filtre_pdvs(x, f):
    return [p for p in x.liste('pdvs') if all(not f.get(k) or p.get(k) == f[k] for k in ('aeroport', 'activite', 'compte')) and (not f.get('pdv') or p['id'] == f['pdv'])]


@action
def analyse_produits(x, d):
    """Quantités, chiffre d'affaires, prix moyen et part de chaque famille ou article, sur 12 mois et sur les 12 mois précédents."""
    interne(x); x.exige('ventes', 'l'); niv = d.get('niveau') or 'famille'; ids = {p['id'] for p in filtre_pdvs(x, d)}; ms = sorted({v['mois'] for v in x.liste('ventes')}); a, b = set(ms[-12:]), set(ms[-24:-12]); g = {}
    for v in x.liste('ventes'):
        if v['pdv'] not in ids or (v['mois'] not in a and v['mois'] not in b): continue
        for fam, q, ca in v['prod']:
            for art in (articles(fam) if niv == 'article' else [{'article': fam, 'part': 1, 'prix': 1}]):
                if d.get('famille') and fam != d['famille']: continue
                r = g.setdefault(art['article'], {'cle': art['article'], 'famille': fam, 'q': 0, 'ca': 0, 'q1': 0, 'ca1': 0, 'pdvs': set()}); k = '' if v['mois'] in a else '1'
                cq = ca * art['part']; r['ca' + k] += cq; r['q' + k] += q * art['part'] / art['prix'] if niv == 'article' else q
                if not k: r['pdvs'].add(v['pdv'])
    tot = sum(r['ca'] for r in g.values()) or 1
    return {'niveau': niv, 'simule': niv == 'article', 'lignes': sorted(({'cle': r['cle'], 'famille': r['famille'], 'quantite': round(r['q']), 'ca': round(r['ca']), 'prixMoyen': round(r['ca'] / r['q'], 1) if r['q'] else None, 'part': round(100 * r['ca'] / tot, 1), 'evolutionCA': round((r['ca'] / r['ca1'] - 1) * 100, 1) if r['ca1'] else None, 'evolutionQ': round((r['q'] / r['q1'] - 1) * 100, 1) if r['q1'] else None, 'pdvs': len(r['pdvs'])} for r in g.values()), key=lambda r: -r['ca'])}


@action
def comparer_produit(x, d):
    """Un même produit comparé entre points de vente ou aéroports, sur 12 mois et l'année précédente."""
    interne(x); x.exige('ventes', 'l'); fam = d['famille']; axe = d.get('axe') or 'aeroport'; pd = {p['id']: p for p in filtre_pdvs(x, d)}; ms = sorted({v['mois'] for v in x.liste('ventes')}); a, b = set(ms[-12:]), set(ms[-24:-12]); g = {}
    for v in x.liste('ventes'):
        p = pd.get(v['pdv'])
        if not p: continue
        for f, q, ca in v['prod']:
            if f != fam: continue
            k = p['aeroport'] if axe == 'aeroport' else p['id']; r = g.setdefault(k, {'cle': k, 'ca': 0, 'q': 0, 'ca1': 0, 'q1': 0, 'total': 0})
            if v['mois'] in a: r['ca'] += ca; r['q'] += q
            elif v['mois'] in b: r['ca1'] += ca; r['q1'] += q
        if v['mois'] in a:
            k = p['aeroport'] if axe == 'aeroport' else p['id']
            if k in g: g[k]['total'] += v['ca']
    return sorted(({'cle': r['cle'], 'ca': r['ca'], 'quantite': r['q'], 'prixMoyen': round(r['ca'] / r['q'], 1) if r['q'] else None, 'part': round(100 * r['ca'] / r['total'], 1) if r['total'] else None, 'evolution': round((r['ca'] / r['ca1'] - 1) * 100, 1) if r['ca1'] else None} for r in g.values() if r['ca'] or r['ca1']), key=lambda r: -r['ca'])


JOURS_SEMAINE = {'Duty free': [92, 90, 94, 100, 112, 110, 102], 'Restauration': [96, 94, 96, 100, 110, 106, 98], '*': [95, 94, 96, 100, 108, 106, 101]}


@action
def saisonnalite(x, d):
    """Profil saisonnier : indice de chaque mois (calculé), périodes commerciales du calendrier (calculé), jours de la semaine (profil simulé)."""
    interne(x); x.exige('ventes', 'l'); pd = filtre_pdvs(x, d); ids = {p['id'] for p in pd}; V = [v for v in x.liste('ventes') if v['pdv'] in ids]; ms = sorted({v['mois'] for v in V})[-24:]; par = [0.0] * 12; nb = [0] * 12
    for m in ms: i = int(m[5:7]) - 1; par[i] += sum(v['ca'] for v in V if v['mois'] == m); nb[i] += 1
    moy = [par[i] / nb[i] if nb[i] else 0 for i in range(12)]; ref = sum(moy) / 12 or 1; ind = [round(100 * q / ref) for q in moy]; cal = []
    for p in cfg(x, 'calendrier'):
        dans_ = [moy[m - 1] for m in p['mois']]; hors = [moy[i] for i in range(12) if i + 1 not in p['mois']]
        cal.append({'nom': p['nom'], 'mois': p['mois'], 'indice': round(100 * (sum(dans_) / len(dans_)) / (sum(hors) / len(hors))) if dans_ and hors and sum(hors) else None})
    act = d.get('activite') or (pd[0]['activite'] if pd and len({p['activite'] for p in pd}) == 1 else '*')
    an = sorted({m[:4] for m in ms}); inter = [{'annee': a, 'ca': sum(v['ca'] for v in V if v['mois'][:4] == a), 'tickets': sum(v['tickets'] for v in V if v['mois'][:4] == a), 'mois': len({v['mois'] for v in V if v['mois'][:4] == a})} for a in an]
    return {'mois': ind, 'pic': [i + 1 for i in range(12) if ind[i] >= 112], 'creux': [i + 1 for i in range(12) if ind[i] <= 90], 'calendrier': cal, 'semaine': JOURS_SEMAINE.get(act, JOURS_SEMAINE['*']), 'annees': inter}


@action
def comparaison_annuelle(x, d):
    """Deux périodes de douze mois comparées : chiffre d'affaires, quantités et composition des ventes, à périmètre constant ou courant."""
    interne(x); x.exige('ventes', 'l'); pd = filtre_pdvs(x, d); ms = sorted({v['mois'] for v in x.liste('ventes')}); a, b = ms[-12:], ms[-24:-12]; V = x.liste('ventes'); pres = {}
    for v in V: pres.setdefault(v['pdv'], set()).add(v['mois'])
    cv = {c['id']: c for c in x.liste('conventions')}; deb = (b[0] if b else a[0]) + '-01'
    modif = {p['id'] for p in pd if any(av.get('perimetre') and av.get('applique') and av['perimetre'].get('nature') in ('Surface', 'Espace', 'Activité') and av.get('effet', '') >= deb for av in cv.get(p.get('convention'), {}).get('avenants', []))}
    const = {p['id'] for p in pd if set(a) <= pres.get(p['id'], set()) and set(b) <= pres.get(p['id'], set())} - modif; tous = {p['id'] for p in pd}
    def mesure(ids, mois):
        m = set(mois); l = [v for v in V if v['pdv'] in ids and v['mois'] in m]; fam = {}
        for v in l:
            for f, q, ca in v['prod']: z = fam.setdefault(f, [0, 0]); z[0] += q; z[1] += ca
        return {'ca': sum(v['ca'] for v in l), 'tickets': sum(v['tickets'] for v in l), 'quantites': sum(z[0] for z in fam.values()), 'familles': fam}
    def ecart(ids):
        n, n1 = mesure(ids, a), mesure(ids, b); e = lambda u, w: round((u / w - 1) * 100, 1) if w else None; tn, t1 = n['ca'] or 1, n1['ca'] or 1
        return {'ca': n['ca'], 'ca1': n1['ca'], 'evolutionCA': e(n['ca'], n1['ca']), 'evolutionTickets': e(n['tickets'], n1['tickets']), 'evolutionQuantites': e(n['quantites'], n1['quantites']), 'panier': round(n['ca'] / n['tickets']) if n['tickets'] else None, 'panier1': round(n1['ca'] / n1['tickets']) if n1['tickets'] else None,
                'composition': sorted(({'famille': f, 'part': round(100 * z[1] / tn, 1), 'part1': round(100 * n1['familles'].get(f, [0, 0])[1] / t1, 1), 'evolution': e(z[1], n1['familles'].get(f, [0, 0])[1])} for f, z in n['familles'].items()), key=lambda q: -q['part'])}
    return {'periode': [a[0], a[-1]], 'precedente': [b[0], b[-1]] if b else None, 'constant': {**ecart(const), 'pdvs': len(const)}, 'courant': {**ecart(tous), 'pdvs': len(tous)}, 'entrants': len([p for p in tous - const if not set(b) & pres.get(p, set())]), 'sortants': len([p for p in tous - const if not set(a[-3:]) & pres.get(p, set())]), 'modifies': len(modif)}


@action
def variations(x, d):
    """Hausses, baisses et ruptures des trois derniers mois, face à l'an dernier et face au budget."""
    interne(x); x.exige('ventes', 'l'); k = cfg(x, 'comparabilite'); seuil = float(d.get('seuil') or k.get('ecartVariation', 15)); V = x.liste('ventes'); ms = sorted({v['mois'] for v in V}); a = ms[-3:]; b = [f'{int(m[:4]) - 1}{m[4:]}' for m in a]; pd = filtre_pdvs(x, d); par = {}
    for v in V: par.setdefault(v['pdv'], {})[v['mois']] = v['ca']
    out = []
    for p in pd:
        if p['statut'] != 'Ouvert': continue
        n = sum(par.get(p['id'], {}).get(m, 0) for m in a); n1 = sum(par.get(p['id'], {}).get(m, 0) for m in b); der = par.get(p['id'], {}).get(a[-1]); av = par.get(p['id'], {}).get(a[-2])
        if n1 and abs(n / n1 - 1) * 100 >= seuil: out.append({'pdv': p['id'], 'compte': p['compte'], 'nature': 'Hausse' if n > n1 else 'Baisse', 'ecart': round((n / n1 - 1) * 100, 1), 'reference': 'Mêmes mois de l’an dernier', 'ca': n})
        if der is not None and av and abs(der / av - 1) * 100 >= 2 * seuil: out.append({'pdv': p['id'], 'compte': p['compte'], 'nature': 'Rupture de tendance', 'ecart': round((der / av - 1) * 100, 1), 'reference': 'Mois précédent', 'ca': der})
    bud = ecarts_budget(x, a, seuil)
    return {'seuil': seuil, 'mois': a, 'points': sorted(out, key=lambda q: q['ecart']), 'budget': sorted(bud, key=lambda q: q['ecart'])}


def _pairs(x, p, k): return pairs_de(x, p, k)


def ecarts_budget(x, mois_, seuil):
    """Réalisé face au budget des objectifs de chiffre d'affaires publiés, sur les mois donnés."""
    import actions_v3b as B
    ctx = None; bud = []
    for o in x.liste('objectifs', lambda o: o['indicateur'] == 'CA des ventes' and o.get('statut') == 'Publié' and (o.get('perimetre') or {}).keys() <= {'aeroport', 'activite'}):
        ctx = ctx or B.contexte(x); rm = B.realise_mensuel(x, o, ctx) or {}; per = {q['mois']: q['cible'] for q in (o.get('periodes') or calculs.periodiser(o['cible'], 'Linéaire', annee=int(str(o.get('periode') or date.today().year)[:4])))}
        r = sum(rm.get(m, 0) for m in mois_ if m in per); c = sum(per[m] for m in mois_ if m in per)
        if c: bud.append({'objectif': o['id'], 'nom': o['nom'], 'resp': o.get('resp'), 'realise': r, 'budget': c, 'ecart': round((r / c - 1) * 100, 1), 'alerte': abs(r / c - 1) * 100 >= seuil})
    return bud


def baisses_redevances(x, seuil=None):
    """Concessionnaires dont les redevances facturées sur les trois derniers mois reculent de plus que le seuil face aux mêmes mois de l'an dernier."""
    seuil = seuil or cfg(x, 'comparabilite').get('ecartVariation', 15); F = [f for f in x.liste('factures') if f.get('type') == 'Facture' and f.get('periode')]; ms = sorted({f['periode'] for f in F})[-3:]; av = [f'{int(m[:4]) - 1}{m[4:]}' for m in ms]; t = {}
    for f in F:
        z = t.setdefault(f['compte'], [0, 0]); r = f.get('fixe', 0) + f.get('variable', 0)
        if f['periode'] in ms: z[0] += r
        elif f['periode'] in av: z[1] += r
    return [{'compte': c, 'ecart': round((n / n1 - 1) * 100, 1), 'mois': ms[-1]} for c, (n, n1) in t.items() if n1 and (n / n1 - 1) * 100 <= -seuil]


def pairs_de(x, p, k=None):
    """Points de vente comparables à un autre selon le paramétrage : activité, emplacement (zone), surface, durée d'exploitation et flux de passagers de l'aéroport."""
    k = k or cfg(x, 'comparabilite'); es = {e['id']: e for e in x.liste('espaces')}; z = es.get(p.get('espace'), {}).get('zone'); lim = (date.today() - timedelta(days=30.4 * k.get('ancienneteMois', 12))).isoformat(); tt = k.get('traficTolerance') or 0
    pax = {a['id']: sum(v for m, v in sorted(a.get('pax', {}).items())[-12:]) for a in x.liste('aeroports')} if tt else {}; ref = pax.get(p['aeroport']) or 0
    return [q for q in x.liste('pdvs') if q['id'] != p['id'] and q['statut'] == 'Ouvert' and q['ouvert'] <= lim and (not k.get('memeActivite') or q['activite'] == p['activite']) and (not k.get('memeZone') or es.get(q.get('espace'), {}).get('zone') == z) and abs(q['surface'] / p['surface'] - 1) * 100 <= k.get('surfaceTolerance', 60) and (not tt or not ref or abs(pax.get(q['aeroport'], 0) / ref - 1) * 100 <= tt)]


@action
def comparables(x, d):
    interne(x); x.exige('ventes', 'l'); p = x.get('pdvs', d['pdv']); ms = set(sorted({v['mois'] for v in x.liste('ventes')})[-12:]); ca = {}; tk = {}
    for v in x.liste('ventes'):
        if v['mois'] in ms: ca[v['pdv']] = ca.get(v['pdv'], 0) + v['ca']; tk[v['pdv']] = tk.get(v['pdv'], 0) + v['tickets']
    l = [p] + pairs_de(x, p); r = sorted(({'pdv': q['id'], 'compte': q['compte'], 'aeroport': q['aeroport'], 'surface': q['surface'], 'ca': ca.get(q['id'], 0), 'caM2': round(ca.get(q['id'], 0) / q['surface']) if q['surface'] else 0, 'panier': round(ca.get(q['id'], 0) / tk[q['id']]) if tk.get(q['id']) else None, 'soi': q['id'] == p['id']} for q in l), key=lambda q: -q['caM2'])
    for i, q in enumerate(r): q['rang'] = i + 1
    return {'criteres': cfg(x, 'comparabilite'), 'lignes': r, 'rang': next(q['rang'] for q in r if q['soi']), 'sur': len(r)}


@action
def prevision_ventes(x, d):
    """Projection à trois mois par point de vente ou par famille : même mois de l'an dernier, corrigé de la tendance récente. L'erreur est mesurée sur les trois derniers mois connus."""
    interne(x); x.exige('ventes', 'l'); niv = d.get('niveau') or 'pdv'; pd = filtre_pdvs(x, d); ids = {p['id'] for p in pd}; ms = sorted({v['mois'] for v in x.liste('ventes')}); serie = {}
    for v in x.liste('ventes'):
        if v['pdv'] not in ids: continue
        if niv == 'pdv': serie.setdefault(v['pdv'], {})[v['mois']] = v['ca']
        else:
            for f, q, ca in v['prod']: z = serie.setdefault(f, {}); z[v['mois']] = z.get(v['mois'], 0) + ca
    def suiv(m, k=1): y, mo = int(m[:4]), int(m[5:7]) - 1 + k; return f'{y + mo // 12}-{mo % 12 + 1:02d}'
    AE = {q['id']: q.get('pax', {}) for q in x.liste('aeroports')}; apd = {p['id']: p['aeroport'] for p in pd}; r6 = ms[-6:]
    def trafic(aer): n = sum(AE.get(q, {}).get(m, 0) for q in aer for m in r6); n1 = sum(AE.get(q, {}).get(an(m), 0) for q in aer for m in r6); return n / n1 if n1 else None
    def an(m): return f'{int(m[:4]) - 1}{m[4:]}'
    def proj(s, base, cible):
        r6 = [m for m in ms if m <= base][-6:]; n = sum(s.get(m, 0) for m in r6); n1 = sum(s.get(an(m), 0) for m in r6); t = n / n1 if n1 else 1
        return s[an(cible)] * min(1.5, max(.6, t)) if an(cible) in s else None
    out = []
    for k, s in serie.items():
        if len(s) < 15: continue
        err = [abs(proj(s, ms[-4], ms[-3 + i]) / s[ms[-3 + i]] - 1) for i in range(3) if s.get(ms[-3 + i]) and proj(s, ms[-4], ms[-3 + i])]
        pv = [{'mois': suiv(ms[-1], i), 'ca': round(proj(s, ms[-1], suiv(ms[-1], i)) or 0)} for i in (1, 2, 3)]
        n = sum(s.get(m, 0) for m in r6); n1 = sum(s.get(an(m), 0) for m in r6); tv = n / n1 if n1 else None; tp = trafic([apd[k]] if niv == 'pdv' else sorted({q['aeroport'] for q in pd}))
        out.append({'cle': k, 'previsions': pv, 'total': sum(q['ca'] for q in pv), 'erreur': round(100 * sum(err) / len(err), 1) if err else None, 'dernier': s.get(ms[-1], 0), 'tendance': round((tv - 1) * 100, 1) if tv else None, 'trafic': round((tp - 1) * 100, 1) if tp else None, 'depense': round((tv / tp - 1) * 100, 1) if tv and tp else None})
    return {'niveau': niv, 'methode': 'Même mois de l’année précédente, pour la saisonnalité, corrigé de l’évolution des six derniers mois. Cette évolution est décomposée entre le trafic de l’aéroport et la dépense par passager', 'lignes': sorted(out, key=lambda q: -q['total'])[:40]}


# ================================================================== recommandations et revues (14.04.003, 14.08, 14.09, 14.10)
def suggestions(x, cid):
    """Recommandations tirées des ventes d'un concessionnaire, chacune avec les chiffres qui la justifient."""
    pd = [p for p in x.liste('pdvs') if p['compte'] == cid and p['statut'] == 'Ouvert']; out = []
    if not pd: return out
    ms = sorted({v['mois'] for v in x.liste('ventes')}); a = set(ms[-12:]); V = [v for v in x.liste('ventes') if v['mois'] in a]; ids = {p['id'] for p in pd}; act = pd[0]['activite']; pairs = {q['id'] for p in pd for q in pairs_de(x, p)} - ids
    def fam(s):
        f = {}; t = 0; tk = 0
        for v in V:
            if v['pdv'] in s:
                t += v['ca']; tk += v['tickets']
                for n, q, ca in v['prod']: f[n] = f.get(n, 0) + ca
        return {n: 100 * c / t for n, c in f.items()} if t else {}, (t / tk if tk else 0), t
    mf, mp, mt = fam(ids); pf, pp, pt = fam(pairs); pc = {p['id']: p['compte'] for p in x.liste('pdvs')}
    if len({pc[i] for i in pairs}) < x.get('params', 'general')['minAnonyme']: pf, pp, pt, pairs = {}, 0, 0, set()      # une recommandation peut être partagée sur le portail : elle ne doit pas laisser deviner les chiffres d'un concurrent isolé
    for n, part in sorted(pf.items(), key=lambda q: -q[1]):
        if part - mf.get(n, 0) >= 5: out.append({'cle': 'famille-' + calculs.norme(n), 'titre': f'Développer la famille « {n} »', 'potentiel': 'Fort' if part - mf.get(n, 0) >= 10 else 'Moyen', 'faisabilite': 'Moyenne', 'justification': f'{n} pèse {mf.get(n, 0):.0f} % des ventes, contre {part:.0f} % chez les points de vente comparables.', 'levier': 'Assortiment'})
    if pp and mp and mp < pp * .85: out.append({'cle': 'panier', 'titre': 'Relever le panier moyen par la vente croisée', 'potentiel': 'Moyen', 'faisabilite': 'Facile', 'justification': f'Panier moyen de {mp:,.0f} MAD, contre {pp:,.0f} MAD chez les comparables.'.replace(',', ' '), 'levier': 'Promotion'})
    s = saisonnalite_compte(x, ids); m0 = date.today().month
    for k in (1, 2):
        m = (m0 - 1 + k) % 12 + 1
        if s[m - 1] >= 112: out.append({'cle': f'saison-{m}', 'titre': f'Préparer le pic de {["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"][m - 1]}', 'potentiel': 'Fort', 'faisabilite': 'Facile', 'justification': f'Ce mois réalise {s[m - 1]} % d’un mois moyen : stocks, effectifs et horaires sont à ajuster dès maintenant.', 'levier': 'Saisonnalité'})
    surf = sum(p['surface'] for p in pd); ps = sum(p['surface'] for p in x.liste('pdvs') if p['id'] in pairs)
    if surf and ps and pt and mt / surf < (pt / ps) * .8: out.append({'cle': 'm2', 'titre': 'Revoir l’agencement pour mieux utiliser la surface', 'potentiel': 'Moyen', 'faisabilite': 'Difficile', 'justification': f'{mt / surf:,.0f} MAD par m², contre {pt / ps:,.0f} MAD chez les comparables.'.replace(',', ' '), 'levier': 'Implantation'})
    deja = {r.get('cle') for r in x.liste('recos') if r['compte'] == cid}
    return [dict(q, deja=q['cle'] in deja) for q in out]


def saisonnalite_compte(x, ids):
    V = [v for v in x.liste('ventes') if v['pdv'] in ids]; ms = sorted({v['mois'] for v in V})[-24:]; par = [0.0] * 12; nb = [0] * 12
    for m in ms: i = int(m[5:7]) - 1; par[i] += sum(v['ca'] for v in V if v['mois'] == m); nb[i] += 1
    moy = [par[i] / nb[i] if nb[i] else 0 for i in range(12)]; ref = sum(moy) / 12 or 1
    return [round(100 * q / ref) for q in moy]


@action
def recommandations(x, d):
    interne(x); x.exige('recos', 'l'); cid = d['compte']
    if d.get('retenir'):
        x.exige('recos', 'c'); q = next((s for s in suggestions(x, cid) if s['cle'] == d['retenir']), None)
        if not q: raise E('Cette recommandation n’est plus proposée.')
        if q['deja']: raise E('Cette recommandation est déjà enregistrée pour ce compte.')
        r = {'id': x.nid('RE'), 'titre': q['titre'], 'compte': cid, 'potentiel': q['potentiel'], 'faisabilite': q['faisabilite'], 'justification': q['justification'], 'statut': 'À examiner', 'date': jour(), 'cle': q['cle'], 'levier': q['levier'], 'origine': 'Analyse des ventes', 'resp': x.user['id']}; x.ecrit('recos', r); return {'id': r['id']}
    return suggestions(x, cid)


@action
def preparer_revue(x, d):
    """Synthèse de revue de performance d'un concessionnaire, prête à être discutée puis partagée."""
    interne(x); x.exige('revues', 'c'); c = x.get('comptes', d['compte']); pd = [p for p in x.liste('pdvs') if p['compte'] == c['id'] and p['statut'] == 'Ouvert']
    if not pd: raise E('Ce compte n’exploite aucun point de vente ouvert.')
    ms = sorted({v['mois'] for v in x.liste('ventes')}); a, b = set(ms[-12:]), set(ms[-24:-12]); ids = {p['id'] for p in pd}; V = [v for v in x.liste('ventes') if v['pdv'] in ids]; n = sum(v['ca'] for v in V if v['mois'] in a); n1 = sum(v['ca'] for v in V if v['mois'] in b); fam = {}
    for v in V:
        if v['mois'] in a:
            for f, q, ca in v['prod']: fam[f] = fam.get(f, 0) + ca
    s = saisonnalite_compte(x, ids); rangs = []
    for p in pd:
        q = comparables(x, {'pdv': p['id']}); rangs.append({'pdv': p['id'], 'rang': q['rang'], 'sur': q['sur'], 'caM2': next(z['caM2'] for z in q['lignes'] if z['soi'])})
    ct = x.liste('controles', lambda k: k['compte'] == c['id']); ouverts = sum(1 for k in ct for e in k.get('ecarts', []) if e['statut'] != 'Levé')
    tk = sum(v['tickets'] for v in V if v['mois'] in a); surf = sum(p['surface'] for p in pd); sc = d.get('score')
    kpi = {'ca': n, 'evolution': round((n / n1 - 1) * 100, 1) if n1 else None, 'evo': round((n / n1 - 1) * 100, 1) if n1 else None, 'm2': round(n / surf) if surf else None, 'panier': round(n / tk) if tk else None, 'score': sc if isinstance(sc, (int, float)) and 0 <= sc <= 100 else None, 'familles': sorted(([f, round(100 * v / n, 1)] for f, v in fam.items()), key=lambda q: -q[1])[:4] if n else [], 'pic': [i + 1 for i in range(12) if s[i] >= 112], 'creux': [i + 1 for i in range(12) if s[i] <= 90], 'rangs': rangs, 'noteControles': round(sum(k['note'] for k in ct) / len(ct)) if ct else None, 'ecartsOuverts': ouverts, 'engagement': c.get('engagement'), 'recommandations': [q['titre'] for q in suggestions(x, c['id'])][:4]}
    mens = []; cu = cu1 = 0
    for m in ms[-12:]: q = sum(v['ca'] for v in V if v['mois'] == m); q1 = sum(v['ca'] for v in V if v['mois'] == f'{int(m[:4]) - 1}{m[4:]}'); cu += q; cu1 += q1; mens.append({'mois': m, 'ca': q, 'ca1': q1, 'cumul': cu, 'cumul1': cu1})
    fam1 = {}
    for v in V:
        if v['mois'] in b:
            for f, q, ca in v['prod']: fam1[f] = fam1.get(f, 0) + ca
    evf = sorted(([f, round((fam[f] / fam1[f] - 1) * 100, 1)] for f in fam if fam1.get(f)), key=lambda q: -q[1]); seuil = cfg(x, 'comparabilite').get('ecartVariation', 15); m3 = ms[-3:]; ec = []
    for p in pd:
        q = sum(v['ca'] for v in V if v['pdv'] == p['id'] and v['mois'] in m3); q1 = sum(v['ca'] for v in V if v['pdv'] == p['id'] and v['mois'] in [f'{int(m[:4]) - 1}{m[4:]}' for m in m3])
        if q1 and abs(q / q1 - 1) * 100 >= seuil: ec.append({'pdv': p['id'], 'ecart': round((q / q1 - 1) * 100, 1)})
    kpi.update(mensuel=mens, top=evf[:3], flop=[q for q in evf[::-1][:3] if q not in evf[:3]], ecarts=ec, seuilEcart=seuil)
    prec = sorted(x.liste('revues', lambda r: r['compte'] == c['id']), key=lambda r: r['date']); ant = [a_ for r in prec[-1:] for a_ in r.get('actions', []) if a_['statut'] != 'Fait']
    r = {'id': x.nid('RV'), 'compte': c['id'], 'date': ok_date(d.get('date') or dans(7)), 'participants': '', 'decisions': '', 'vigilance': '', 'engagements': '', 'kpi': kpi, 'partage': False, 'statut': 'Préparée', 'actions': [dict(a_, reporte=True) for a_ in ant], 'resp': x.user['id'], 'cree': iso()}
    x.ecrit('revues', r); return {'id': r['id']}


@action
def engagement_revue(x, d):
    """Engagements pris en revue : qui fait quoi pour quand, avec l'avancement, un commentaire et une pièce."""
    interne(x); x.exige('revues', 'm'); r = x.get('revues', d['id']); l = r.setdefault('actions', []); v = d.get('valeur') or {}
    if 'valeur' not in d: pass
    elif d.get('index') is None:
        a = {'nom': texte(v.get('nom'), 160, 'Décrivez l’engagement.'), 'resp': v.get('resp') if v.get('resp') in ('ONDA', 'Concessionnaire') else 'ONDA', 'porteur': v.get('porteur') or x.user['id'], 'fin': ok_date(v.get('fin') or dans(30)), 'statut': 'À faire', 'commentaire': '', 'piece': None, 'suivi': []}; l.append(a)
        if a['porteur'] != x.user['id'] and x.get('users', a['porteur'], False): x.notifie(a['porteur'], f'Engagement de revue à tenir avant le {a["fin"][8:]}/{a["fin"][5:7]} : {a["nom"]}', '#/comptes/' + r['compte'] + '/plans', 'action')
        if a['resp'] == 'Concessionnaire':
            for u in x.liste('users', lambda u: u.get('compte') == r['compte'] and u['actif']): x.notifie(u['id'], f'Engagement pris en revue : {a["nom"]}', '#/portail/performance', 'action')
    else:
        a = l[int(d['index'])]
        if v.get('statut') not in ('À faire', 'En cours', 'Fait', 'Abandonné'): raise E('Avancement inconnu.')
        a['suivi'].append({'date': iso(), 'par': x.user['id'], 'statut': v['statut'], 'commentaire': texte(v.get('commentaire'), 400)}); a.update(statut=v['statut'], commentaire=texte(v.get('commentaire'), 400), piece=v.get('piece') or a.get('piece'))
        if v.get('fin'): a['fin'] = ok_date(v['fin'])
    for k in ('participants', 'decisions', 'vigilance', 'engagements'):
        if k in d: r[k] = texte(d[k], 1500)
    if 'partage' in d: r['partage'] = bool(d['partage']); r['statut'] = 'Partagée' if r['partage'] else r.get('statut', 'Préparée')
    x.ecrit('revues', r)


@action
def effet_action(x, d):
    """Avant et après une action sur un compte, comparé aux points de vente de même activité."""
    interne(x); x.exige('revues', 'l'); b = bilan_plan(x, {'compte': d['compte'], 'debut': ok_date(d['date']), 'actions': []})
    if not b: raise E('Pas assez de ventes après cette date pour mesurer un effet.')
    return b


# ================================================================== fiche de site et évaluation des concessionnaires (14.01.003, 14.07.004)
@action
def fiche_site(x, d):
    """Performance d'un site, du réseau à l'espace : région, aéroport, terminal ou annexe, zone, espace et son concessionnaire. Chaque niveau liste le niveau en dessous."""
    interne(x); x.exige('espaces', 'l'); x.exige('ventes', 'l'); AE = {a['id']: a for a in x.liste('aeroports')}; es = x.liste('espaces'); niv = 'reseau'; nom = 'Réseau'
    if d.get('aeroport'): a = x.get('aeroports', d['aeroport']); es = [q for q in es if q['aeroport'] == a['id']]; niv = 'aeroport'; nom = a['nom']
    elif d.get('region'): es = [q for q in es if AE.get(q['aeroport'], {}).get('region') == d['region']]; niv = 'region'; nom = d['region']
    if d.get('aeroport') and d.get('terminal'): es = [q for q in es if q.get('terminal') == d['terminal']]; niv = 'terminal'
    if d.get('aeroport') and d.get('zone'): es = [q for q in es if q['zone'] == d['zone']]; niv = 'zone'
    if d.get('aeroport') and d.get('espace'): es = [q for q in es if q['id'] == d['espace']]; niv = 'espace'
    if not es: raise E('Aucun espace à ce niveau.', 404)
    ms = sorted({v['mois'] for v in x.liste('ventes')}); A, B = set(ms[-12:]), set(ms[-24:-12]); V = {}; fin = x.peut('factures', 'l'); cs = {c['id']: c['nom'] for c in x.liste('comptes')}
    for v in x.liste('ventes'): z = V.setdefault(v['pdv'], [0, 0]); z[0] += v['ca'] if v['mois'] in A else 0; z[1] += v['ca'] if v['mois'] in B else 0
    R = {}
    if fin:
        for f in x.liste('factures', lambda f: f.get('periode') in A and f.get('type') == 'Facture'): R[f['pdv']] = R.get(f['pdv'], 0) + f.get('fixe', 0) + f.get('variable', 0)
    def mesure(l):
        occ = [q for q in l if q['statut'] in ('Loué', 'Occupé', 'À libérer')]; pv = [q['pdv'] for q in l if q.get('pdv')]; n = sum(V.get(p, [0, 0])[0] for p in pv); n1 = sum(V.get(p, [0, 0])[1] for p in pv); st = sum(q['surface'] for q in l); so = sum(q['surface'] for q in occ)
        return {'espaces': len(l), 'surface': st, 'occupation': round(100 * so / st) if st else None, 'ca': n, 'evolution': round((n / n1 - 1) * 100, 1) if n1 else None, 'caM2': round(n / so) if so else None, 'redevances': sum(R.get(p, 0) for p in pv) if fin else None}
    cle = {'reseau': 'region', 'region': 'aeroport', 'aeroport': 'terminal', 'terminal': 'zone', 'zone': 'id'}.get(niv); val = (lambda q: AE.get(q['aeroport'], {}).get('region') or 'Non précisée') if cle == 'region' else (lambda q: q.get(cle) or 'Non précisé'); enf = []
    if cle:
        for k in sorted({val(q) for q in es}):
            l = [q for q in es if val(q) == k]; enf.append({'cle': k, 'libelle': l[0]['ref'] if cle == 'id' else AE[k]['nom'] if cle == 'aeroport' else k, 'statut': l[0]['statut'] if cle == 'id' else None, 'concessionnaire': cs.get(l[0].get('compte')) if cle == 'id' else None, 'compte': l[0].get('compte') if cle == 'id' else None, **mesure(l)})
    return {'niveau': niv, 'aeroport': d.get('aeroport'), 'nom': nom, 'region': AE[d['aeroport']].get('region') if d.get('aeroport') else d.get('region'), 'terminal': d.get('terminal'), 'zone': d.get('zone'), 'espace': d.get('espace'), **mesure(es), 'enfants': enf, 'niveauEnfants': {'region': 'Régions', 'aeroport': 'Aéroports', 'terminal': 'Terminaux', 'zone': 'Zones', 'id': 'Espaces'}.get(cle)}


@action
def evaluation_concessionnaires(x, d):
    """Évolution des concessionnaires sur quatre trimestres, par groupe (activité, aéroport, zone, région ou catégorie), avec l'écart à la moyenne du groupe. Le score lui-même reste calculé par l'écran de classement, avec ses poids paramétrés."""
    interne(x); x.exige('ventes', 'l'); axe = d.get('axe') if d.get('axe') in ('activite', 'aeroport', 'zone', 'region', 'categorie') else 'activite'; es = {q['id']: q for q in x.liste('espaces')}; ae = {q['id']: q for q in x.liste('aeroports')}; cs = {c['id']: c for c in x.liste('comptes')}
    ms = sorted({v['mois'] for v in x.liste('ventes')}); A, B = set(ms[-12:]), set(ms[-24:-12]); tr = [set(ms[-12 + 3 * i: -9 + 3 * i or None]) for i in range(4)]; par = {}
    for v in x.liste('ventes'): par.setdefault(v['pdv'], {})[v['mois']] = v['ca']
    g = {}
    for p in x.liste('pdvs', lambda p: p['statut'] == 'Ouvert'):
        cle = {'activite': p['activite'], 'aeroport': p['aeroport'], 'zone': es.get(p.get('espace'), {}).get('zone', 'Non précisée'), 'region': ae.get(p['aeroport'], {}).get('region', 'Non précisée'), 'categorie': cs.get(p['compte'], {}).get('categorie', 'Standard')}[axe]
        r = g.setdefault((cle, p['compte']), {'groupe': cle, 'compte': p['compte'], 'ca': 0, 'ca1': 0, 'surface': 0, 'pdvs': 0, 'tr': [0, 0, 0, 0]}); s_ = par.get(p['id'], {}); r['pdvs'] += 1; r['surface'] += p['surface']; r['ca'] += sum(c for m, c in s_.items() if m in A); r['ca1'] += sum(c for m, c in s_.items() if m in B)
        for i in range(4): r['tr'][i] += sum(c for m, c in s_.items() if m in tr[i])
    out = []
    for r in g.values():
        r['caM2'] = round(r['ca'] / r['surface']) if r['surface'] else 0; r['evolution'] = round((r['ca'] / r['ca1'] - 1) * 100, 1) if r['ca1'] else None; t = [round(q / r['surface'] / 3) if r['surface'] else 0 for q in r.pop('tr')]; r['trimestres'] = t; r['tendance'] = round((t[3] / t[0] - 1) * 100, 1) if t[0] else None
    for cle in sorted({r['groupe'] for r in g.values()}):
        l = sorted((r for r in g.values() if r['groupe'] == cle), key=lambda r: -r['caM2']); moy = sum(r['ca'] for r in l) / (sum(r['surface'] for r in l) or 1)
        for i, r in enumerate(l): r['rang'] = i + 1; r['sur'] = len(l); r['ecartMoyenne'] = round((r['caM2'] / moy - 1) * 100, 1) if moy else None; out.append(r)
    return {'axe': axe, 'lignes': out, 'groupes': [{'groupe': k, 'comptes': len([r for r in out if r['groupe'] == k]), 'caM2': round(sum(r['ca'] for r in out if r['groupe'] == k) / (sum(r['surface'] for r in out if r['groupe'] == k) or 1))} for k in sorted({r['groupe'] for r in out})]}


# ================================================================== traitements périodiques
def baisses(x, seuil=None):
    """Points de vente dont les trois derniers mois reculent de plus que le seuil face aux mêmes mois de l'an dernier."""
    seuil = seuil or cfg(x, 'comparabilite').get('ecartVariation', 15); V = x.liste('ventes'); ms = sorted({v['mois'] for v in V}); a = ms[-3:]; b = [f'{int(m[:4]) - 1}{m[4:]}' for m in a]; par = {}; out = []
    for v in V: par.setdefault(v['pdv'], {})[v['mois']] = v['ca']
    for p in x.liste('pdvs', lambda p: p['statut'] == 'Ouvert'):
        n = sum(par.get(p['id'], {}).get(m, 0) for m in a); n1 = sum(par.get(p['id'], {}).get(m, 0) for m in b)
        if n1 and (n / n1 - 1) * 100 <= -seuil: out.append({'pdv': p['id'], 'compte': p['compte'], 'enseigne': p['enseigne'], 'aeroport': p['aeroport'], 'ecart': round((n / n1 - 1) * 100, 1), 'mois': a[-1]})
    return out


def cycle(x):
    n = 0; T = jour(); cs = {c['id']: c for c in x.liste('comptes')}
    for q in baisses(x):
        r = cs.get(q['compte'], {}).get('resp')
        if r: n += bool(x.notifie(r, f'Baisse des ventes de {str(q["ecart"]).replace(".", ",").replace("-", "")} % sur trois mois : {q["enseigne"]}, {q["aeroport"]}', '#/performance', 'alerte', f'BAISSE{q["pdv"]}{q["mois"]}'))
    for q in baisses_redevances(x):
        c = cs.get(q['compte'], {})
        if c.get('resp'): n += bool(x.notifie(c['resp'], f'Baisse des redevances de {str(q["ecart"]).replace(".", ",").replace("-", "")} % sur trois mois : {c["nom"]}', '#/comptes/' + q['compte'] + '/finances', 'alerte', f'REDEV{q["compte"]}{q["mois"]}'))
    ms = sorted({v['mois'] for v in x.liste('ventes')})[-3:]
    for q in ecarts_budget(x, ms, cfg(x, 'comparabilite').get('ecartVariation', 15)):
        if q['alerte'] and q.get('resp'): n += bool(x.notifie(q['resp'], f'Écart de {str(q["ecart"]).replace(".", ",")} % au budget sur trois mois : {q["nom"]}', '#/performance', 'alerte', f'BUDGET{q["objectif"]}{ms[-1]}'))
    for p in x.liste('parcours', lambda p: p['actif']): n += sum(avancer(x, p, T).values())
    for r in x.liste('revues'):
        for i, a in enumerate(r.get('actions', [])):
            if a['statut'] in ('À faire', 'En cours') and a['fin'] < T and x.get('users', a.get('porteur'), False): n += x.notifie(a['porteur'], f'Engagement de revue en retard : {a["nom"]}', '#/comptes/' + r['compte'] + '/plans', 'alerte', f'ENG{r["id"]}{i}{a["fin"]}')
    for k in x.liste('campagnes', lambda k: k['statut'] in ('Active', 'En cours') and k.get('fin') and k['fin'] < T): k['statut'] = 'Terminée'; x.ecrit('campagnes', k)
    return n


def installer():
    _membres.origine = S.membres; S.membres = _membres
    _audience.origine = S.audience; S.audience = _audience
    _lancer_campagne.origine = S.ACTIONS['lancer_campagne']; S.ACTIONS['lancer_campagne'] = _lancer_campagne
