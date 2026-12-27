"""Version 3, portail, sécurité et transverse : périmètres et rôles du portail, messagerie libre, canaux de notification,
double facteur, délégations, revue des habilitations, droit d'export, documents, terminaux, assistants."""
import base64, hashlib, json, re, secrets, time
from datetime import date, datetime, timedelta
import calculs, extensions as X
from extensions import action, avant, apres, cfg, iso, jour, dans, E, S
from actions_v3 import interne, texte, ok_date, prefs_de

X.CONFIG.update({
 'securite': ('Sécurité des accès', {'doubleFacteur': ['admin', 'directeur'], 'revueTousLes': 6, 'delegationMaxJours': 30}, lambda v: isinstance(v, dict)),
 'exports': ('Droit d’export par profil', {'admin': ['*'], 'directeur': ['*'], 'expert': ['comptes', 'espaces', 'activites', 'ventes', 'conventions', 'declarations', 'reclamations', 'performance', 'rapports'], 'marketing': ['comptes', 'marketing', 'activites', 'ventes', 'rapports'], 'portail': ['declarations', 'reclamations', 'activites', 'rapports'], 'consultation': []}, lambda v: isinstance(v, dict)),
 'assistants': ('Assistants', [
    {'id': 'AS1', 'nom': 'Note de situation du compte', 'objet': 'comptes', 'consigne': 'Faire le point sur le compte : échanges, ventes, demandes, conventions, factures', 'sources': ['activites', 'ventes', 'reclamations', 'conventions', 'factures'], 'profils': [], 'actif': True},
    {'id': 'AS2', 'nom': 'Résumer une demande', 'objet': 'reclamations', 'consigne': 'Résumer la demande et proposer la prochaine étape', 'sources': ['reclamations', 'activites'], 'profils': ['expert', 'directeur', 'portail', 'admin'], 'actif': True}], lambda v: isinstance(v, list)),
})
X.NOUVEAUX.update({'reprises': 'administration', 'fils': 'activites', 'delegations': 'administration', 'revuesAcces': 'administration', 'incidents': 'administration', 'objectifsPortail': 'performance'})
ROLES_PORTAIL = {'Gestionnaire': 'Tout le portail', 'Déclarant': 'Déclarations de chiffre d’affaires et pièces', 'Lecteur': 'Consultation seule'}
LECTURE = {'consulter', 'consulter_portail', 'performance_portail', 'questionnaire', 'preferences', 'totp_preparer', 'totp_activer', 'totp_desactiver', 'etat_securite', 'declarer_perte', 'lire_notifications'}
DECLARANT = LECTURE | {'declarer', 'fichier', 'instruire_ecart', 'ecrire_fil', 'ouvrir_fil'}
PDV_DE = {'declarer': 'declarations', 'instruire_ecart': 'ecarts'}


def _essai_securite(x, v, ctl, impact):
    ok = isinstance(v.get('doubleFacteur'), list) and all(r in S.ROLES for r in v['doubleFacteur']); ctl(ok, 'Le double facteur vise des profils existants'); ctl(isinstance(v.get('revueTousLes'), (int, float)) and 1 <= v['revueTousLes'] <= 24, 'La revue des habilitations revient tous les 1 à 24 mois'); ctl(isinstance(v.get('delegationMaxJours'), (int, float)) and 1 <= v['delegationMaxJours'] <= 180, 'Une délégation dure de 1 à 180 jours')
    if ok: impact.append(f'{sum(1 for u in x.liste("users") if u["actif"] and u["role"] in v["doubleFacteur"] and not totp_actif(u["id"]))} utilisateur(s) devront activer le double facteur')


X.ESSAIS.update({
 'securite': _essai_securite,
 'exports': lambda x, v, ctl, impact: (ctl(all(r in S.ROLES and isinstance(l, list) and all(o in S.TOUS or o in ('*', 'rapports') for o in l) for r, l in v.items()), 'Chaque ligne vise un profil existant et des domaines connus : ' + ', '.join(S.TOUS) + ', rapports, ou * pour tout'), ctl('concessionnaire' not in v or not v['concessionnaire'], 'Le portail n’exporte rien par cette voie'), impact.append(f'{sum(1 for r, l in v.items() if l)} profil(s) pourront exporter')),
 'assistants': lambda x, v, ctl, impact: (ctl(all(a.get('id') and a.get('nom') and a.get('objet') in ('comptes', 'reclamations') and isinstance(a.get('sources'), list) and set(a['sources']) <= SOURCES and set(a.get('profils') or []) <= set(S.ROLES) - {'concessionnaire'} for a in v), 'Chaque assistant a un nom, un objet, des sources autorisées et des profils internes existants'), ctl(len({a.get('id') for a in v}) == len(v), 'Aucun code en double')),
})
SOURCES = {'activites', 'ventes', 'reclamations', 'conventions', 'factures', 'opps'}


# ================================================================== portail : périmètre, rôle, traçabilité (15.01)
def _vue(x, t, r):
    if x.ext and t in ('fils', 'objectifsPortail'): return r if r['compte'] == x.user['compte'] else None
    v = _vue.origine(x, t, r)
    if v is None: return v
    if x.ext:
        P = x.user.get('pdvs') or []
        if P and ((t == 'pdvs' and v['id'] not in P) or (t != 'pdvs' and isinstance(v, dict) and v.get('pdv') and v['pdv'] not in P)): return None
        if t == 'users': v = {**v, 'pdvs': r.get('pdvs') or [], 'rolePortail': r.get('rolePortail') or 'Gestionnaire'}
        if t == 'messages' and r.get('notification') and r.get('pour') != x.user['id']: return None
        return v
    if t == 'messages' and r.get('notification') and r.get('pour') != x.user['id'] and x.user['role'] != 'admin': return None
    if t == 'documents' and r.get('niveau') == 'Restreint' and x.user and r.get('par') != x.user['id'] and x.user['role'] not in (r.get('roles') or []) and x.user['role'] != 'admin': return None
    if t == 'delegations' and not x.peut('administration', 'l') and x.user['id'] not in (r['de'], r['a']): return None
    return v


def garde_portail(nom, f):
    """Applique à chaque action le rôle du portail et le périmètre de points de vente de l'utilisateur externe."""
    def g(x, d=None):
        if x.ext:
            rp = x.user.get('rolePortail') or 'Gestionnaire'
            if (rp == 'Lecteur' and nom not in LECTURE) or (rp == 'Déclarant' and nom not in DECLARANT): raise E('Votre accès au portail ne permet pas cette opération.', 403)
            P = x.user.get('pdvs') or []
            if P and isinstance(d, dict):
                cible = d.get('pdv') or ((x.get(PDV_DE[nom], d.get('id'), False) or {}).get('pdv') if nom in PDV_DE and d.get('id') else None)
                if cible and cible not in P: raise E('Ce point de vente n’entre pas dans votre périmètre.', 403)
        return f(x, d)
    g.__name__ = getattr(f, '__name__', nom); g.__doc__ = f.__doc__; return g


@action
def acces_portail(x, d):
    """Périmètre et rôle d'un utilisateur du portail : points de vente visibles, et ce qu'il peut y faire."""
    interne(x)
    if not (x.peut('declarations', 'v') or x.peut('users', 'm')): raise E('Votre profil ne permet pas cette opération.', 403)
    u = x.get('users', d['user'])
    if not u.get('compte'): raise E('Ce réglage concerne les utilisateurs du portail.')
    pd = {p['id'] for p in x.liste('pdvs', lambda p: p['compte'] == u['compte'])}; P = d.get('pdvs') or []
    if any(p not in pd for p in P): raise E('Un point de vente n’appartient pas à ce concessionnaire.')
    if d.get('rolePortail') not in ROLES_PORTAIL: raise E('Rôle du portail inconnu.')
    u['pdvs'] = sorted(P); u['rolePortail'] = d['rolePortail']; x.ecrit('users', u); x.journal('users', u['id'], 'Périmètre du portail', {'points de vente': len(P) or 'tous', 'rôle': u['rolePortail']})


VUS = {}
RUBRIQUES = {'accueil', 'declarer', 'conventions', 'factures', 'demandes', 'performance', 'plans', 'documents', 'compte', 'messages'}


@action
def consulter_portail(x, d):
    """Trace la consultation d'une rubrique du portail, une fois par quart d'heure et par rubrique."""
    if not x.ext: return
    r = str(d.get('rubrique') or 'accueil'); k = (x.user['id'], r)
    if r not in RUBRIQUES: return
    if time.time() - VUS.get(k, 0) > 900: VUS[k] = time.time(); x.journal('portail', r, 'Consultation', {'compte': x.user['compte']})


@action
def journal_portail(x, d=None):
    """Connexions, consultations et opérations des utilisateurs du portail, les plus récentes d'abord."""
    interne(x)
    if not (x.peut('declarations', 'l') or x.peut('administration', 'l')): raise E('Votre profil ne permet pas cette opération.', 403)
    U = {u['id']: u for u in x.liste('users') if u.get('compte')}; cid = (d or {}).get('compte')
    if not U: return []
    l = S.BD.execute(f'SELECT ts,user,type,rid,op FROM audit WHERE user IN ({",".join("?" * len(U))}) ORDER BY id DESC LIMIT 400', list(U)).fetchall()
    return [{'date': ts, 'user': u, 'nom': U[u]['nom'], 'compte': U[u]['compte'], 'type': t, 'objet': i, 'operation': op} for ts, u, t, i, op in l if not cid or U[u]['compte'] == cid][:200]


# ================================================================== messagerie libre avec le concessionnaire (15.06.002)
def _destinataires_fil(x, f):
    if x.ext: c = x.get('comptes', f['compte']); return [c.get('resp')] if c.get('resp') else ['portail']
    return [u['id'] for u in x.liste('users', lambda u: u.get('compte') == f['compte'] and u['actif'] and (u.get('rolePortail') or 'Gestionnaire') != 'Lecteur')]


@action
def ouvrir_fil(x, d):
    """Ouvre une conversation libre entre le concessionnaire et l'Office."""
    cid = x.user['compte'] if x.ext else d.get('compte')
    if not x.ext: x.exige('activites', 'c')
    elif len(x.liste('fils', lambda f: f['compte'] == cid and f['statut'] == 'Ouvert')) >= 10: raise E('Dix conversations sont déjà ouvertes. Poursuivez l’une d’elles, ou attendez qu’elle soit close.', 429)
    x.get('comptes', cid); f = {'id': x.nid('FL'), 'compte': cid, 'objet': texte(d.get('objet'), 120, 'Donnez un objet à la conversation.'), 'cree': iso(), 'par': x.user['id'], 'statut': 'Ouvert', 'messages': [{'date': iso(), 'par': x.user['id'], 'nom': x.user['nom'], 'externe': x.ext, 'texte': texte(d.get('texte'), 3000, 'Rédigez votre message.')}], 'lus': {x.user['id']: iso()}}
    x.ecrit('fils', f)
    for q in _destinataires_fil(x, f): x.notifie(q, f'Nouveau message de {x.user["nom"]} : {f["objet"]}', ('#/portail/messages/' if not x.ext else '#/conversations/') + f['id'], 'action')
    return {'id': f['id']}


@action
def ecrire_fil(x, d):
    f = x.get('fils', d['id'])
    if x.ext and f['compte'] != x.user['compte']: raise E('Accès refusé.', 403)
    if not x.ext: x.exige('activites', 'm')
    if d.get('clore'):
        if x.ext: raise E('Seul l’Office clôt une conversation.', 403)
        f['statut'] = 'Clos'
    elif d.get('lu'): pass
    else:
        if f['statut'] == 'Clos': raise E('Cette conversation est close. Ouvrez-en une nouvelle.')
        if x.ext and sum(1 for q in x.liste('fils', lambda q: q['compte'] == f['compte']) for m in q['messages'] if m['par'] == x.user['id'] and m['date'][:10] == jour()) >= 60: raise E('Vous avez envoyé beaucoup de messages aujourd’hui. Réessayez demain, ou appelez votre interlocuteur.', 429)
        f['messages'].append({'date': iso(), 'par': x.user['id'], 'nom': x.user['nom'], 'externe': x.ext, 'texte': texte(d.get('texte'), 3000, 'Rédigez votre message.')})
        for q in _destinataires_fil(x, f): x.notifie(q, f'Réponse de {x.user["nom"]} : {f["objet"]}', ('#/portail/messages/' if not x.ext else '#/conversations/') + f['id'], 'action')
    f.setdefault('lus', {})[x.user['id']] = iso(); x._auto = True
    try: x.ecrit('fils', f)
    finally: x._auto = False


# ================================================================== résultats comparés aux objectifs, sur le portail (15.08.003)
@action
def objectif_portail(x, d):
    """Objectif annuel de chiffre d'affaires convenu avec un concessionnaire, visible sur son portail."""
    interne(x); x.exige('revues', 'm'); x.get('comptes', d['compte']); an = int(d.get('annee') or date.today().year); c = d.get('cible')
    if not isinstance(c, (int, float)) or c <= 0: raise E('Indiquez une cible positive.')
    o = {'id': f'OP-{d["compte"]}-{an}', 'compte': d['compte'], 'annee': an, 'cible': round(c), 'note': texte(d.get('note'), 300), 'par': x.user['id'], 'date': iso()}; x.ecrit('objectifsPortail', o); return {'id': o['id']}


@action
def performance_portail(x, d=None):
    """Résultats du concessionnaire face à son objectif et à des implantations comparables, sans nommer celles-ci."""
    cid = x.user['compte'] if x.ext else (d or {}).get('compte')
    if not x.ext: x.exige('ventes', 'l')
    import actions_v3d as M
    P = x.user.get('pdvs') or [] if x.ext else []; pd = [p for p in x.liste('pdvs') if p['compte'] == cid and p['statut'] == 'Ouvert' and (not P or p['id'] in P)]; ids = {p['id'] for p in pd}; V = [v for v in x.liste('ventes') if v['pdv'] in ids]
    obj = sorted(x.liste('objectifsPortail', lambda o: o['compte'] == cid), key=lambda o: -o['annee']); out = {'objectifs': [], 'rangs': []}
    for o in obj[:2]:
        ms = sorted({v['mois'] for v in V if v['mois'][:4] == str(o['annee'])}); r = sum(v['ca'] for v in V if v['mois'][:4] == str(o['annee'])); pro = o['cible'] * len(ms) / 12
        out['objectifs'].append({'annee': o['annee'], 'cible': o['cible'], 'realise': r, 'mois': len(ms), 'attendu': round(pro), 'atteinte': round(100 * r / o['cible'], 1), 'avance': round((r / pro - 1) * 100, 1) if pro else None, 'note': o['note'], 'mensuel': [{'mois': m, 'ca': sum(v['ca'] for v in V if v['mois'] == m), 'cible': round(o['cible'] / 12)} for m in ms]})
    A = set(sorted({v['mois'] for v in x.liste('ventes')})[-12:]); ca = {}
    for v in x.liste('ventes'):
        if v['mois'] in A: ca[v['pdv']] = ca.get(v['pdv'], 0) + v['ca']
    mn = x.get('params', 'general')['minAnonyme']      # même règle que les repères du portail : rien n'est comparé à moins de quelques concessionnaires
    for p in pd:
        autres = [q for q in M.pairs_de(x, p) if q['compte'] != cid]; moi = ca.get(p['id'], 0) / p['surface'] if p['surface'] else 0
        if len({q['compte'] for q in autres}) < mn: out['rangs'].append({'pdv': p['id'], 'rang': None, 'sur': None, 'caM2': round(moi), 'mediane': None}); continue
        m2 = sorted([ca.get(q['id'], 0) / q['surface'] if q['surface'] else 0 for q in autres] + [moi], reverse=True)
        out['rangs'].append({'pdv': p['id'], 'rang': m2.index(moi) + 1, 'sur': len(m2), 'caM2': round(moi), 'mediane': round(m2[len(m2) // 2])})
    out['minimum'] = mn; return out


# ================================================================== canaux de notification (16.02.002, 17.08, 03.05.001)
def _notifie(x, qui, texte_, lien='', niveau='info', cle=None):
    """Notifie dans l'application, puis par e-mail ou SMS selon les préférences de chaque destinataire (envois simulés)."""
    cibles = [u for u in x.liste('users') if u['actif'] and (u['id'] == qui or (u['role'] == qui and not u.get('compte')))]
    P = {u['id']: prefs_de(x, u['id']) for u in cibles}
    if cibles and niveau == 'info' and all('info' in (P[u['id']].get('silence') or []) for u in cibles): return False
    r = _notifie.origine(x, qui, texte_, lien, niveau, cle)
    if not r: return r
    for u in cibles:
        p = P[u['id']]
        if niveau == 'info' and 'info' in (p.get('silence') or []): continue
        for c in p['canaux'].get(niveau if niveau in p['canaux'] else 'info', []):
            if c == 'application' or p.get('frequence', 'immediate') != 'immediate': continue
            if c == 'sms' and not u.get('tel'): continue
            x.ecrit('messages', {'id': x.nid('MSG'), 'compte': u.get('compte'), 'dest': u.get('email', '') if c == 'email' else u.get('tel', ''), 'objet': 'Notification du CRM' if p.get('discret') else texte_[:90], 'texte': 'Vous avez une nouvelle notification. Ouvrez l’application pour la lire.' if p.get('discret') else texte_, 'canal': 'E-mail' if c == 'email' else 'SMS', 'date': iso(), 'statut': 'Simulé', 'lien': lien, 'notification': True, 'pour': u['id']})
    return r


def resumes(x):
    """Envoie le résumé quotidien ou hebdomadaire à ceux qui ont choisi de regrouper leurs notifications."""
    n = 0; T = jour(); lundi = date.today().weekday() == 0
    for u in x.liste('users', lambda u: u['actif']):
        p = prefs_de(x, u['id']); f = p.get('frequence', 'immediate')
        if f == 'immediate' or (f == 'hebdomadaire' and not lundi) or p.get('dernierResume') == T: continue
        depuis = p.get('dernierResume') or dans(-7 if f == 'hebdomadaire' else -1); l = x.liste('notifications', lambda q: q['pour'] in (u['id'], u['role']) and q['date'][:10] >= depuis and not q.get('lu'))
        if l and any('email' in c for c in p['canaux'].values()):
            x.ecrit('messages', {'id': x.nid('MSG'), 'compte': u.get('compte'), 'dest': u.get('email', ''), 'objet': f'Résumé du CRM : {len(l)} notification(s)', 'texte': 'Ouvrez l’application pour les lire.' if p.get('discret') else '\n'.join('• ' + q['texte'] for q in l[:30]), 'canal': 'E-mail', 'date': iso(), 'statut': 'Simulé', 'lien': '#/', 'notification': True, 'pour': u['id']}); n += 1
        p['dernierResume'] = T; S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('prefs', p['id'], json.dumps(p, ensure_ascii=False)))
    return n


def rappels(x):
    """Rappelle la veille les rendez-vous, appels et tâches à venir, par les canaux choisis par chacun."""
    n = 0; d = dans(1)
    for a in x.liste('activites', lambda a: a['statut'] == 'Prévu' and a['date'][:10] == d and a.get('resp')):
        n += bool(x.notifie(a['resp'], f'Rappel pour demain {a["date"][11:16]} : {a["type"].lower()}, {a["objet"]}', '#/activites/' + a['id'], 'action', f'RAPPEL{a["id"]}{d}'))
    return n


# ================================================================== double facteur (17.10.001)
def _table(): S.BD.execute('CREATE TABLE IF NOT EXISTS totp(user TEXT PRIMARY KEY,secret TEXT,actif INTEGER DEFAULT 0,secours TEXT DEFAULT "[]",cree TEXT,dernier INTEGER DEFAULT 0)')


def totp_actif(uid):
    r = S.BD.execute('SELECT actif FROM totp WHERE user=?', (uid,)).fetchone(); return bool(r and r[0])


def _h(c): return hashlib.sha256(re.sub(r'\W', '', str(c)).lower().encode()).hexdigest()


def verifier_second_facteur(uid, code, maintenant=None):
    """Vrai si le code du moment ou un code de secours est bon. Un code n'est accepté qu'une fois."""
    r = S.BD.execute('SELECT secret,secours,dernier FROM totp WHERE user=? AND actif=1', (uid,)).fetchone()
    if not r: return True
    t = maintenant if maintenant is not None else time.time(); c = re.sub(r'\s', '', str(code or ''))
    if re.fullmatch(r'\d{6}', c):
        for dlt in (-1, 0, 1):
            pas = int(t // 30) + dlt
            if pas > r[2] and secrets.compare_digest(calculs.totp(r[0], pas * 30), c): S.BD.execute('UPDATE totp SET dernier=? WHERE user=?', (pas, uid)); return True
        return False
    l = json.loads(r[1]); h = _h(c)
    if c and h in l: l.remove(h); S.BD.execute('UPDATE totp SET secours=? WHERE user=?', (json.dumps(l), uid)); return True
    return False


ECHECS = {}


def second_facteur(u, d, maintenant=None):
    """Appelé à la connexion, après le mot de passe. Cinq codes faux de suite bloquent le second facteur un quart d'heure."""
    if not totp_actif(u['id']): return
    t = maintenant if maintenant is not None else time.time(); n, jusque = ECHECS.get(u['id'], (0, 0))
    if jusque > t: raise E('Trop de codes incorrects. Réessayez dans quelques minutes.', 429)
    if not d.get('code'): raise E('Saisissez le code de votre application d’authentification.', 428)
    if not verifier_second_facteur(u['id'], d['code'], maintenant):
        n += 1; ECHECS[u['id']] = (0, t + 900) if n >= 5 else (n, 0); S.Ctx(None).journal('users', u['id'], 'Échec du second facteur', {'essais': n}); S.BD.commit(); raise E('Code de vérification incorrect.', 401)
    ECHECS.pop(u['id'], None)


@action
def etat_securite(x, d=None):
    k = cfg(x, 'securite'); r = S.BD.execute('SELECT actif,secours,cree FROM totp WHERE user=?', (x.user['id'],)).fetchone()
    return {'doubleFacteur': bool(r and r[0]), 'depuis': r[2] if r and r[0] else None, 'codesRestants': len(json.loads(r[1])) if r and r[0] else 0, 'exige': x.user['role'] in k.get('doubleFacteur', []), 'mode': S.securite.MODE}


@action
def totp_preparer(x, d=None):
    """Prépare l'activation : renvoie le secret à enregistrer dans l'application d'authentification."""
    if totp_actif(x.user['id']): raise E('Le double facteur est déjà actif.')
    s = base64.b32encode(secrets.token_bytes(20)).decode().rstrip('='); S.BD.execute('INSERT OR REPLACE INTO totp(user,secret,actif,secours,cree,dernier) VALUES(?,?,0,"[]",?,0)', (x.user['id'], s, iso()))
    from urllib.parse import quote
    return {'secret': s, 'uri': f'otpauth://totp/{quote("CRM ONDA")}:{quote(x.user.get("email") or x.user["id"])}?secret={s}&issuer={quote("CRM ONDA")}&digits=6&period=30'}


@action
def totp_activer(x, d):
    r = S.BD.execute('SELECT secret,actif FROM totp WHERE user=?', (x.user['id'],)).fetchone()
    if not r or r[1]: raise E('Préparez d’abord l’activation.')
    if not calculs.totp_valide(r[0], d.get('code')): raise E('Code incorrect. Vérifiez l’heure de votre téléphone et réessayez.')
    codes = ['-'.join(secrets.token_hex(2) for _ in range(2)) for _ in range(8)]; S.BD.execute('UPDATE totp SET actif=1,secours=?,dernier=? WHERE user=?', (json.dumps([_h(c) for c in codes]), int(time.time() // 30), x.user['id']))
    x.journal('users', x.user['id'], 'Double facteur activé', {}); return {'codes': codes}


@action
def totp_desactiver(x, d):
    """L'utilisateur désactive son double facteur avec un code ; un administrateur le réinitialise pour quelqu'un d'autre."""
    uid = d.get('user') or x.user['id']
    if uid != x.user['id']:
        interne(x); x.exige('users', 'v'); x.get('users', uid)
    else:
        if not totp_actif(uid): raise E('Le double facteur n’est pas actif.')
        if x.user['role'] in cfg(x, 'securite').get('doubleFacteur', []): raise E('Votre profil exige le double facteur. Un administrateur peut le réinitialiser.', 403)
        if not verifier_second_facteur(uid, d.get('code')): raise E('Code incorrect.', 403)
    S.BD.execute('DELETE FROM totp WHERE user=?', (uid,)); x.journal('users', uid, 'Double facteur désactivé' if uid == x.user['id'] else 'Double facteur réinitialisé', {})


@action
def double_facteur_des_utilisateurs(x, d=None):
    interne(x); x.exige('users', 'l'); k = cfg(x, 'securite').get('doubleFacteur', []); A = {r[0] for r in S.BD.execute('SELECT user FROM totp WHERE actif=1')}
    return [{'user': u['id'], 'actif': u['id'] in A, 'exige': u['role'] in k} for u in x.liste('users', lambda u: u['actif'])]


# ================================================================== délégations et revue des habilitations (16.07.002, 16.01.002)
def _peut(x, t, op):
    if _peut.origine(x, t, op): return True
    if not x.user or x.ext or op != 'v': return False
    T = jour(); o = S.OBJ.get(t, t)
    if o == 'administration': return False      # l'administration des accès ne se délègue pas
    for g in x.liste('delegations', lambda g: g['a'] == x.user['id'] and g['actif'] and g['du'] <= T <= g['au'] and (not g.get('objets') or o in g['objets'])):
        de = x.get('users', g['de'], False); r = x.get('roles', de['role'], False) if de and de['actif'] else None
        if r and 'v' in r['perms'].get(o, ''):
            if g['id'] not in getattr(x, '_deleg', set()): x._deleg = getattr(x, '_deleg', set()) | {g['id']}; x.journal('delegations', g['id'], 'Usage', {'objet': o, 'pour le compte de': de['nom']})
            return True
    return False


@action
def deleguer(x, d):
    """Confie ses validations à un collègue pour une période, ou une validation précise (réaffectation)."""
    interne(x); de = d.get('de') or x.user['id']
    if de != x.user['id']: x.exige('users', 'v')
    a = x.get('users', d['a']); src = x.get('users', de)
    if a.get('compte') or not a['actif'] or a['id'] == de: raise E('Choisissez un collègue actif.')
    if not any('v' in p for p in x.get('roles', src['role'])['perms'].values()): raise E('Ce profil ne valide rien : il n’y a rien à déléguer.')
    du = ok_date(d.get('du') or jour())[:10]; au = ok_date(d.get('au') or dans(7))[:10]; mx = cfg(x, 'securite').get('delegationMaxJours', 30)
    if au < du or au < jour(): raise E('La période de délégation est incohérente.')
    if (date.fromisoformat(au) - date.fromisoformat(du)).days > mx: raise E(f'Une délégation dure au plus {mx} jours.')
    ob = [o for o in d.get('objets') or [] if o in S.TOUS]
    cb = d.get('cible') if isinstance(d.get('cible'), dict) and str(d['cible'].get('lien', '')).startswith('#/') else None
    g = {'id': x.nid('DG'), 'de': de, 'a': a['id'], 'du': du, 'au': au, 'motif': texte(d.get('motif'), 200, 'Indiquez le motif.'), 'objets': ob, 'cible': {'lien': cb['lien'][:120], 'libelle': texte(cb.get('libelle'), 120)} if cb else None, 'actif': True, 'cree': iso(), 'par': x.user['id']}
    x.ecrit('delegations', g); x.notifie(a['id'], f'{src["nom"]} vous confie ses validations du {du[8:]}/{du[5:7]} au {au[8:]}/{au[5:7]}' + (f' : {g["cible"]["libelle"]}' if g['cible'] else ''), (g['cible'] or {}).get('lien') or '#/moncompte', 'action'); return {'id': g['id']}


@action
def revoquer_delegation(x, d):
    interne(x); g = x.get('delegations', d['id'])
    if x.user['id'] not in (g['de'], g['par']): x.exige('users', 'v')
    g['actif'] = False; g['revoquee'] = iso(); x.ecrit('delegations', g)


@action
def ouvrir_revue_acces(x, d=None):
    """Revue périodique des habilitations : chaque accès est confirmé, modifié ou retiré, et la décision est tracée."""
    interne(x); x.exige('users', 'v')
    if x.liste('revuesAcces', lambda r: r['statut'] == 'En cours'): raise E('Une revue est déjà en cours.')
    der = dict(S.BD.execute("SELECT user,MAX(ts) FROM audit WHERE op='Connexion' GROUP BY user").fetchall()); A = {r[0] for r in S.BD.execute('SELECT user FROM totp WHERE actif=1')}; T = date.today()
    lg = [{'user': u['id'], 'nom': u['nom'], 'role': u['role'], 'compte': u.get('compte'), 'actif': u['actif'], 'derniereConnexion': der.get(u['id']), 'inactifJours': (T - date.fromisoformat(der[u['id']][:10])).days if der.get(u['id']) else None, 'doubleFacteur': u['id'] in A, 'decision': None, 'commentaire': ''} for u in x.liste('users')]
    r = {'id': x.nid('RH'), 'date': iso(), 'par': x.user['id'], 'statut': 'En cours', 'lignes': lg}; x.ecrit('revuesAcces', r); return {'id': r['id']}


@action
def decider_acces(x, d):
    interne(x); x.exige('users', 'v'); r = x.get('revuesAcces', d['id'])
    if r['statut'] != 'En cours': raise E('Cette revue est close.')
    if d.get('clore'):
        if any(l['decision'] is None for l in r['lignes']): raise E('Chaque accès doit recevoir une décision avant la clôture.')
        r['statut'] = 'Close'; r['close'] = iso(); x.ecrit('revuesAcces', r); return
    l = next((l for l in r['lignes'] if l['user'] == d['user']), None)
    if not l: raise E('Utilisateur absent de la revue.', 404)
    if d.get('decision') not in ('Maintenu', 'Retiré', 'À modifier'): raise E('Décision inconnue.')
    if d['decision'] == 'Retiré':
        if l['user'] == x.user['id']: raise E('Vous ne pouvez pas retirer votre propre accès.')
        u = x.get('users', l['user']); u['actif'] = False; x.ecrit('users', u); S.securite.revoquer(S.BD, u['id'])
    if d['decision'] != 'Maintenu' and not texte(d.get('commentaire')): raise E('Motivez la décision.')
    l.update(decision=d['decision'], commentaire=texte(d.get('commentaire'), 300), le=iso(), par=x.user['id']); x.ecrit('revuesAcces', r)


# ================================================================== droit d'export (16.07.001, 16.09.001)
def controler_export(x, objet, lignes, titre='', fmt='Excel'):
    """Vérifie le droit d'export du profil sur l'objet et trace l'export : qui, quoi, combien de lignes. Renvoie le motif du refus, ou None."""
    brut = str(objet or 'rapports'); o = S.OBJ.get(brut, brut); l = cfg(x, 'exports').get(x.user['role'], [])
    if x.ext or not ('*' in l or brut in l or o in l): x.journal('exports', brut[:40], 'Export refusé', {}); return 'Votre profil ne permet pas d’exporter ces données.', 403
    if lignes > 20000: return 'Export limité à 20 000 lignes. Affinez les filtres.', 400
    x.journal('exports', brut[:40], 'Export', {'lignes': lignes, 'format': str(fmt)[:12], 'titre': str(titre)[:80]}); return None


@action
def autoriser_export(x, d):
    """Contrôle et trace un export réalisé hors de l'export Excel du serveur (impression, copie)."""
    interne(x); r = controler_export(x, d.get('objet'), int(d.get('lignes') or 0), d.get('titre') or '', d.get('format') or 'Excel')
    if r: S.BD.execute('COMMIT'); S.BD.execute('BEGIN'); raise E(*r)
    return {'ok': True}


@action
def journal_exports(x, d=None):
    interne(x); x.exige('users', 'l'); U = {u['id']: u['nom'] for u in x.liste('users')}
    return [{'date': ts, 'par': U.get(u, u), 'objet': i, 'operation': op, **json.loads(det or '{}')} for ts, u, i, op, det in S.BD.execute("SELECT ts,user,rid,op,detail FROM audit WHERE type='exports' ORDER BY id DESC LIMIT 100")]


# ================================================================== documents : recherche, droits, coffre documentaire (16.03)
@action
def classer_document(x, d):
    """Mots-clés, description et niveau d'accès d'un document. « Restreint » le réserve à son auteur et aux profils cités."""
    interne(x); x.exige('activites', 'm'); doc = x.get('documents', d['id'])
    if not S.vue(x, 'documents', doc): raise E('Accès refusé.', 403)
    if d.get('niveau') not in ('Interne', 'Restreint'): raise E('Niveau d’accès inconnu.')
    rl = [r for r in d.get('roles') or [] if r in S.ROLES and r != 'concessionnaire']
    if d['niveau'] == 'Restreint' and doc.get('partage'): raise E('Un document partagé sur le portail ne peut pas être restreint. Retirez d’abord le partage.')
    doc.update(tags=[texte(t, 30) for t in (d.get('tags') or []) if texte(t)][:10], description=texte(d.get('description'), 300), niveau=d['niveau'], roles=rl if d['niveau'] == 'Restreint' else []); x._auto = True
    try: S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('documents', doc['id'], json.dumps(doc, ensure_ascii=False))); x.change.setdefault('documents', {})[doc['id']] = doc; x.journal('documents', doc['id'], 'Classement', {'niveau': doc['niveau'], 'profils': rl})
    finally: x._auto = False


@action
def rechercher_documents(x, d):
    """Recherche par nom, mots-clés, description, catégorie, organisation, objet lié et période, dans les documents visibles par l'utilisateur."""
    interne(x); x.exige('activites', 'l'); q = [calculs.norme(m) for m in str(d.get('q') or '').split() if m.strip()]; cs = {c['id']: c['nom'] for c in x.liste('comptes')}; out = []
    for doc in x.liste('documents'):
        if not S.vue(x, 'documents', doc): continue
        if d.get('categorie') and doc.get('categorie') != d['categorie']: continue
        if d.get('compte') and doc.get('compte') != d['compte']: continue
        if d.get('du') and doc['date'][:10] < d['du']: continue
        if d.get('au') and doc['date'][:10] > d['au']: continue
        if d.get('objet') and not (doc.get('lien') or '').startswith('#/' + d['objet']): continue
        foin = calculs.norme(' '.join([doc['nom'], doc.get('categorie', ''), doc.get('description', ''), ' '.join(doc.get('tags') or []), cs.get(doc.get('compte'), ''), doc.get('lien', '')]))
        if all(m in foin for m in q): out.append({k: doc.get(k) for k in ('id', 'nom', 'categorie', 'compte', 'lien', 'date', 'par', 'version', 'taille', 'tags', 'description', 'niveau', 'partage', 'ged')})
    return sorted(out, key=lambda r: r['date'], reverse=True)[:100]


@action
def verser_ged(x, d):
    """Verse le document au coffre documentaire de l'Office et garde sa référence (coffre simulé)."""
    interne(x); x.exige('activites', 'm'); doc = x.get('documents', d['id'])
    if not S.vue(x, 'documents', doc): raise E('Accès refusé.', 403)
    if doc.get('ged'): raise E('Ce document est déjà versé.')
    doc['ged'] = {'ref': 'GED-' + date.today().strftime('%Y') + '-' + secrets.token_hex(3).upper(), 'date': iso(), 'par': x.user['id'], 'statut': 'Versé', 'empreinte': hashlib.sha256((doc['id'] + doc['nom'] + str(doc['taille'])).encode()).hexdigest()[:16]}
    S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('documents', doc['id'], json.dumps(doc, ensure_ascii=False))); x.change.setdefault('documents', {})[doc['id']] = doc; x.journal('documents', doc['id'], 'Versement au coffre documentaire', {'référence': doc['ged']['ref']}); return doc['ged']


# ================================================================== terminaux et incidents (17.10.003)
@action
def declarer_perte(x, d):
    """Terminal perdu ou volé : ses sessions sont fermées tout de suite et l'administrateur est prévenu."""
    sid = d.get('session'); n = S.securite.revoquer(S.BD, x.user['id'], sid=int(sid)) if sid else S.securite.revoquer(S.BD, x.user['id'], sauf=x.sid)
    i = {'id': x.nid('IN'), 'user': x.user['id'], 'date': iso(), 'nature': d.get('nature') if d.get('nature') in ('Perte', 'Vol', 'Accès suspect') else 'Perte', 'appareil': texte(d.get('appareil'), 120), 'detail': texte(d.get('detail'), 400), 'sessionsFermees': n, 'statut': 'Ouvert', 'suites': []}
    x._auto = True
    try: x.ecrit('incidents', i)
    finally: x._auto = False
    x.notifie('admin', f'{i["nature"]} de terminal déclaré par {x.user["nom"]} : {n} session(s) fermée(s)', '#/administration', 'alerte'); return {'id': i['id'], 'sessionsFermees': n}


@action
def traiter_incident(x, d):
    interne(x); x.exige('users', 'v'); i = x.get('incidents', d['id']); i['suites'].append({'date': iso(), 'par': x.user['id'], 'texte': texte(d.get('texte'), 400, 'Décrivez la suite donnée.')})
    if d.get('clore'): i['statut'] = 'Clos'
    if d.get('motdepasse') and S.securite.MODE == 'securise': S.securite.revoquer(S.BD, i['user']); i['suites'].append({'date': iso(), 'par': x.user['id'], 'texte': 'Toutes les sessions de l’utilisateur ont été fermées'})
    x.ecrit('incidents', i)


# ================================================================== assistants encadrés (16.11.003, 16.11.004)
@action
def assistant(x, d):
    """Produit une note de synthèse à partir des seules sources autorisées pour cet assistant et visibles par l'utilisateur.
    Aucun modèle de langage n'est branché sur la maquette : la note est composée par règles. Rien n'est écrit dans le CRM."""
    interne(x); a = next((q for q in cfg(x, 'assistants') if q['id'] == d.get('assistant')), None)
    if not a or not a.get('actif'): raise E('Cet assistant n’est pas en service.', 404)
    if a.get('profils') and x.user['role'] not in a['profils']: raise E('Cet assistant n’est pas ouvert à votre profil.', 403)
    x.exige(a['objet'], 'l'); r = x.get(a['objet'], d['id'])
    if not S.vue(x, a['objet'], r): raise E('Accès refusé.', 403)
    src = [s for s in a['sources'] if x.peut(s, 'l')]; ecartees = [s for s in a['sources'] if s not in src]; L_ = []; T = jour(); cid = r['id'] if a['objet'] == 'comptes' else r.get('compte')
    def vis(t, f): return [q for q in x.liste(t, f) if S.vue(x, t, q)]
    if a['objet'] == 'reclamations':
        L_.append(('Demande', f'{r["objet"]} ({r["categorie"]}, priorité {r["priorite"].lower()}), reçue le {r["recue"][8:10]}/{r["recue"][5:7]}, statut : {r["statut"].lower()}.')); pub = [f for f in r.get('fil', [])]
        if pub: L_.append(('Dernier échange', f'{pub[-1]["texte"][:220]}'))
        L_.append(('Prochaine étape proposée', 'Clore après confirmation du demandeur.' if r['statut'] == 'Résolue' else 'Répondre au demandeur : aucune réponse publique n’a encore été faite.' if not any(f.get('public') and f.get('par') != r.get('auteur') for f in pub) else 'Suivre l’action en cours et tenir le demandeur informé.'))
    if cid and 'activites' in src:
        ac = sorted(vis('activites', lambda q: q.get('compte') == cid and q['statut'] == 'Fait'), key=lambda q: q['date'])[-3:]; pr = sorted(vis('activites', lambda q: q.get('compte') == cid and q['statut'] == 'Prévu' and q['date'][:10] >= T), key=lambda q: q['date'])[:2]
        L_.append(('Derniers échanges', '; '.join(f'{q["date"][8:10]}/{q["date"][5:7]} {q["type"].lower()} : {q["objet"]}' for q in ac) or 'Aucun échange enregistré.'))
        if pr: L_.append(('À venir', '; '.join(f'{q["date"][8:10]}/{q["date"][5:7]} {q["type"].lower()} : {q["objet"]}' for q in pr)))
    if cid and 'ventes' in src and a['objet'] == 'comptes':
        pd = {p['id'] for p in x.liste('pdvs', lambda p: p['compte'] == cid)}; ms = sorted({v['mois'] for v in x.liste('ventes')}); A, B = set(ms[-12:]), set(ms[-24:-12]); n = sum(v['ca'] for v in x.liste('ventes') if v['pdv'] in pd and v['mois'] in A); n1 = sum(v['ca'] for v in x.liste('ventes') if v['pdv'] in pd and v['mois'] in B)
        if pd: L_.append(('Ventes', f'{n:,.0f} MAD sur douze mois'.replace(',', ' ') + (f', {"en hausse" if n >= n1 else "en baisse"} de {abs(n / n1 - 1) * 100:.1f} % sur un an.'.replace('.', ',', 1) if n1 else '.')))
    if cid and 'reclamations' in src and a['objet'] == 'comptes':
        rc = vis('reclamations', lambda q: q.get('compte') == cid and q['statut'] not in ('Résolue', 'Clôturée')); L_.append(('Demandes ouvertes', '; '.join(q['objet'] for q in rc[:4]) or 'Aucune.'))
    if cid and 'conventions' in src and a['objet'] == 'comptes':
        cv = sorted(vis('conventions', lambda q: q['compte'] == cid and q['statut'] == S.ACTIF), key=lambda q: q['fin'])
        if cv: L_.append(('Conventions', '; '.join(f'{q["objet"]}, échéance le {q["fin"][8:10]}/{q["fin"][5:7]}/{q["fin"][:4]}' for q in cv[:3])))
    if cid and 'factures' in src and a['objet'] == 'comptes':
        fa = vis('factures', lambda q: q['compte'] == cid and q['paye'] < q['ttc'] and q['echeance'] < T)
        L_.append(('Factures échues', f'{len(fa)} facture(s), {sum(q["ttc"] - q["paye"] for q in fa):,.0f} MAD.'.replace(',', ' ') if fa else 'Aucune.'))
    x.journal('assistants', a['id'], 'Assistance', {'objet': a['objet'], 'cible': r['id'], 'sources': src, 'sources écartées': ecartees})
    return {'assistant': a['nom'], 'consigne': a['consigne'], 'sections': [{'titre': t, 'texte': v} for t, v in L_], 'sources': src, 'ecartees': ecartees, 'avertissement': 'Note composée automatiquement à partir des données du CRM auxquelles vous avez accès. À relire avant tout usage. Aucune donnée n’a été modifiée.'}


@action
def journal_assistants(x, d=None):
    interne(x); x.exige('users', 'l'); U = {u['id']: u['nom'] for u in x.liste('users')}
    return [{'date': ts, 'par': U.get(u, u), 'assistant': i, **json.loads(det or '{}')} for ts, u, i, det in S.BD.execute("SELECT ts,user,rid,detail FROM audit WHERE type='assistants' ORDER BY id DESC LIMIT 100")]


# ================================================================== reprise de données : périmètre élargi et validation formelle (16.12)
def _importer(x, d):
    """Ajoute l'historique des échanges au périmètre de la reprise ; les autres objets gardent leur import d'origine."""
    if d.get('type') != 'activites': return _importer.origine(x, d)
    interne(x); x.exige('activites', 'c'); noms = {calculs.norme(c['nom']): c['id'] for c in x.liste('comptes')}; types = {a['type'] for a in x.liste('activites')} | {'Appel', 'Rendez-vous', 'Réunion', 'Visite'}; ok = []; rej = []; vus = {(a.get('compte'), a['date'][:10], calculs.norme(a['objet'])) for a in x.liste('activites')}
    for i, l in enumerate(d['lignes'][:2000]):
        r = {k: str(v).strip()[:800] for k, v in l.items() if k in ('type', 'objet', 'compte', 'date', 'compteRendu') and str(v).strip()}; m = [k for k in ('type', 'objet', 'compte', 'date') if not r.get(k)]; c = noms.get(calculs.norme(r.get('compte', '')))
        if m: rej.append({'ligne': i + 2, 'motif': 'Manquant : ' + ', '.join(m)}); continue
        if r['type'] not in types: rej.append({'ligne': i + 2, 'motif': 'Type d’échange inconnu : ' + r['type'][:30]}); continue
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2})?', r['date']): rej.append({'ligne': i + 2, 'motif': 'Date illisible, attendue au format 2026-03-31'}); continue
        if not c: rej.append({'ligne': i + 2, 'motif': 'Compte inconnu : ' + r['compte'][:40]}); continue
        k = (c, r['date'][:10], calculs.norme(r['objet']))
        if k in vus: rej.append({'ligne': i + 2, 'motif': 'Doublon d’un échange déjà enregistré'}); continue
        vus.add(k); ok.append({'id': x.nid('A'), 'type': r['type'], 'objet': r['objet'][:200], 'compte': c, 'date': r['date'][:10] + 'T' + (r['date'][11:16] or '09:00'), 'resp': x.user['id'], 'statut': 'Fait', 'priorite': 'Moyenne', 'resultat': 'Repris de l’ancien système', 'compteRendu': r.get('compteRendu', ''), 'lien': '', 'canal': 'Reprise de données'})
    if not d.get('blanc'):
        for r in ok: x.ecrit('activites', r, 'Import')
    return {'acceptes': len(ok), 'rejets': rej, 'blanc': bool(d.get('blanc'))}


@action
def preparer_reprise(x, d):
    """Constitue un lot de reprise : contrôle à blanc, puis attente de la validation d'une autre personne avant intégration."""
    interne(x); t = d.get('type'); r = S.ACTIONS['importer'](x, {'type': t, 'lignes': d.get('lignes') or [], 'blanc': True})
    if not r['acceptes']: raise E('Aucune ligne de ce fichier ne passe les contrôles : rien à soumettre.')
    lot = {'id': x.nid('LR'), 'nom': texte(d.get('nom'), 100, 'Nommez le lot.'), 'type': t, 'date': iso(), 'par': x.user['id'], 'lignes': (d.get('lignes') or [])[:2000], 'acceptes': r['acceptes'], 'rejets': r['rejets'][:200], 'statut': 'À valider', 'decision': None}
    x.ecrit('reprises', lot); x.notifie('directeur', f'Lot de reprise à valider : {lot["nom"]} ({lot["acceptes"]} ligne(s))', '#/administration/import', 'action'); return {'id': lot['id'], 'acceptes': r['acceptes'], 'rejets': len(r['rejets'])}


@action
def decider_reprise(x, d):
    interne(x); lot = x.get('reprises', d['id'])
    if lot['statut'] != 'À valider': raise E('Ce lot a déjà reçu sa décision.')
    if lot['par'] == x.user['id']: raise E('Celui qui prépare un lot ne le valide pas lui-même.', 403)
    x.exige('conventions' if lot['type'] == 'garanties' else lot['type'], 'v'); ok = d.get('decision') == 'Valider'
    if not ok and not texte(d.get('commentaire')): raise E('Motivez le rejet.')
    if ok:
        aut = x.get('users', lot['par']); y = S.Ctx(aut); y.change = x.change; r = S.ACTIONS['importer'](y, {'type': lot['type'], 'lignes': lot['lignes']}); lot.update(statut='Intégré', integres=r['acceptes'], rejets=r['rejets'][:200])
    else: lot['statut'] = 'Rejeté'
    lot['decision'] = {'par': x.user['id'], 'date': iso(), 'avis': 'Validé' if ok else 'Rejeté', 'commentaire': texte(d.get('commentaire'), 300)}; lot['lignes'] = []; x.ecrit('reprises', lot)
    x.notifie(lot['par'], f'Lot de reprise « {lot["nom"]} » {"intégré : " + str(lot.get("integres")) + " ligne(s)" if ok else "rejeté"}', '#/administration/import', 'info'); return {'statut': lot['statut'], 'integres': lot.get('integres')}


# ================================================================== modifications concurrentes (17.09.003)
def _modifier(x, t, i, m):
    """Refuse d'écraser un champ qu'un collègue a changé depuis que l'utilisateur a chargé la fiche. Les autres champs se fusionnent."""
    av = m.pop('_avant', None) if isinstance(m, dict) else None
    if isinstance(av, dict):
        r = x.get(t, i, False) or {}; conflit = [k for k, v in av.items() if k in m and r.get(k) != v and r.get(k) != m[k]]
        if conflit:
            q = S.BD.execute('SELECT user,ts FROM audit WHERE type=? AND rid=? ORDER BY id DESC LIMIT 1', (t, i)).fetchone(); u = x.get('users', q[0], False) if q else None
            raise E(f'{"Ce champ a" if len(conflit) == 1 else "Ces champs ont"} été modifié{"" if len(conflit) == 1 else "s"} entre-temps{" par " + u["nom"] if u else ""} : {", ".join(conflit)}. Rien n’a été enregistré. La fiche vient d’être rechargée : vérifiez la nouvelle valeur, puis refaites votre modification si elle reste utile.', 409)
    return _modifier.origine(x, t, i, m)


# ================================================================== pouls : y a-t-il du nouveau depuis mon dernier chargement ?
def lecture_pouls(x, p, req):
    if p != '/api/pouls': return None
    return req.rep(200, {'v': S.BD.execute('SELECT COALESCE(MAX(id),0) FROM audit').fetchone()[0]})


X.LECTURES.append(lecture_pouls)


# ================================================================== traitements périodiques et installation
def _ecrit(x, t, r, op=None):
    """Un lien enregistré dans une fiche ne peut mener qu'à un écran du CRM : tout autre lien est retiré avant l'écriture."""
    if isinstance(r, dict) and 'lien' in r and not (isinstance(r['lien'], str) and (r['lien'] == '' or r['lien'].startswith('#/'))): r['lien'] = ''
    return _ecrit.origine(x, t, r, op) if op is not None else _ecrit.origine(x, t, r)


def cycle(x):
    n = rappels(x) + resumes(x); T = jour()
    if S.securite.MODE == 'securise':
        for u in x.liste('users', lambda u: u['actif'] and u['role'] in cfg(x, 'securite').get('doubleFacteur', []) and not totp_actif(u['id'])): n += bool(x.notifie(u['id'], 'Votre profil doit activer le double facteur d’authentification', '#/moncompte', 'action', f'DF{u["id"]}{date.today().isocalendar()[1]}'))
    for g in x.liste('delegations', lambda g: g['actif'] and g['au'] < T): g['actif'] = False; x.ecrit('delegations', g); n += 1
    k = cfg(x, 'securite'); der = max((r['date'] for r in x.liste('revuesAcces')), default=None)
    if not der or (date.today() - date.fromisoformat(der[:10])).days > 30.4 * k.get('revueTousLes', 6): n += bool(x.notifie('admin', 'Revue des habilitations à ouvrir : aucune depuis ' + (f'le {der[8:10]}/{der[5:7]}/{der[:4]}' if der else 'la mise en service'), '#/moncompte/habilitations', 'action', 'REVUEACCES' + T[:7]))
    return n


def installer():
    _table()
    _vue.origine = S.vue; S.vue = _vue
    _peut.origine = S.Ctx.peut; S.Ctx.peut = _peut
    _notifie.origine = S.Ctx.notifie; S.Ctx.notifie = _notifie
    _importer.origine = S.ACTIONS['importer']; S.ACTIONS['importer'] = _importer
    _modifier.origine = S.modifier; S.modifier = _modifier
    _ecrit.origine = S.Ctx.ecrit; S.Ctx.ecrit = _ecrit
    for k in list(S.ACTIONS): S.ACTIONS[k] = garde_portail(k, S.ACTIONS[k])
    S.PROTEGES['users'] = set(S.PROTEGES['users']) | {'pdvs', 'rolePortail'}
