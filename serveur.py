#!/usr/bin/env python3
"""CRM ONDA, maquette fonctionnelle. Python 3.9+ sans aucune dépendance.
Lancer : python3 serveur.py   puis ouvrir http://localhost:8080"""
import base64, copy, http.server, io, json, os, re, secrets, socketserver, sqlite3, sys, threading, time, webbrowser, zipfile
from datetime import date, datetime, timedelta
from html import escape
from urllib.parse import urlparse, unquote
import donnees, pilotage, securite

ICI = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get('CRM_DATA') or os.path.join(ICI, 'data'); FICH = os.path.join(DATA, 'fichiers')
PORT = int(os.environ.get('PORT', 8080)); VERROU = threading.RLock()
os.makedirs(FICH, exist_ok=True)
securite.MODE = 'securise' if (os.environ.get('CRM_MODE', '').lower().startswith('sec') or '--securise' in sys.argv) else 'demo'
HOTES = {'localhost', '127.0.0.1'} | {h.strip().lower() for h in os.environ.get('CRM_HOTES', '').split(',') if h.strip()}
ECOUTE = os.environ.get('CRM_ECOUTE', '127.0.0.1'); HTTPS = os.environ.get('CRM_HTTPS') == '1'
DEBIT_PUBLIC = securite.Debit(10, 3600); DEBIT_CONNEXION = securite.Debit(30, 600)
BD = sqlite3.connect(os.path.join(DATA, 'crm.db'), check_same_thread=False); BD.isolation_level = None

# ---- Habilitations : l lire, c créer, m modifier, v valider ----
OBJ = {  # type d'enregistrement -> objet d'habilitation
 'comptes': 'comptes', 'contacts': 'comptes', 'pdvs': 'espaces', 'espaces': 'espaces', 'aeroports': 'espaces', 'ventes': 'performance', 'leads': 'ventes', 'opps': 'ventes', 'offres': 'ventes', 'catalogue': 'ventes', 'previsions': 'ventes',
 'consultations': 'ventes', 'objectifs': 'ventes', 'conventions': 'conventions', 'controles': 'conventions', 'grilles': 'conventions', 'penalites': 'conventions', 'factures': 'finances', 'declarations': 'declarations', 'ecarts': 'declarations',
 'reclamations': 'reclamations', 'activites': 'activites', 'segments': 'marketing', 'campagnes': 'marketing', 'evenements': 'marketing', 'messages': 'marketing', 'modeles': 'marketing', 'plans': 'performance', 'revues': 'performance', 'recos': 'performance',
 'flux': 'administration', 'regles': 'administration', 'roles': 'administration', 'users': 'administration', 'params': 'administration', 'documents': 'activites', 'rapports': 'activites', 'notifications': 'activites', 'majs': 'declarations'}
TOUS = ['comptes', 'espaces', 'activites', 'ventes', 'conventions', 'declarations', 'finances', 'reclamations', 'marketing', 'performance', 'administration']
def P(**k): return {o: k.get(o, k.get('_', 'l')) for o in TOUS}
ROLES = {'admin': ('Administrateur CRM', 'Paramétrage, habilitations et supervision', P(_='lcmv')),
 'directeur': ('Directeur commercial', 'Valide les offres, conventions et objectifs', P(_='lcmv', administration='l', finances='l')),
 'expert': ('Expert commercial', 'Gère les comptes, affaires et conventions', P(_='lcm', administration='', finances='l', declarations='l', marketing='l')),
 'portail': ('Gestionnaire du portail', 'Traite les déclarations de CA et les accès externes', P(_='l', activites='lcm', declarations='lcmv', reclamations='lcm', marketing='', administration='')),
 'marketing': ('Expert marketing', 'Segments, campagnes et événements', P(_='l', marketing='lcmv', activites='lcm', ventes='lcm', finances='', administration='')),
 'consultation': ('Consultation', 'Lecture seule', P(_='l', administration='')),
 'concessionnaire': ('Concessionnaire', 'Accès au portail externe', P(_=''))}
INTERNES = {'roles', 'users', 'params'}
REQUIS = {'comptes': ['nom', 'secteur', 'statut'], 'contacts': ['nom', 'compte'], 'leads': ['nom', 'societe', 'activite', 'source'], 'opps': ['nom', 'compte', 'montant', 'cloture'], 'activites': ['type', 'objet', 'date'], 'reclamations': ['objet', 'categorie', 'priorite'],
 'espaces': ['ref', 'aeroport', 'zone', 'surface'], 'campagnes': ['nom', 'segment', 'debut'], 'evenements': ['nom', 'date', 'lieu'], 'segments': ['nom'], 'objectifs': ['nom', 'cible'], 'offres': ['objet', 'compte', 'validite'], 'consultations': ['objet', 'espace', 'limite', 'ouverture'], 'plans': ['titre', 'compte', 'fin'], 'conventions': ['objet', 'compte', 'debut', 'fin']}
# champs qu'une simple modification ne peut pas changer : il faut passer par l'action métier
OBJ['anomalies'] = 'declarations'
PROTEGES = {'anomalies': '*', 'conventions': {'statut', 'validations', 'contratERP', 'conditions', 'avenants', 'compte'}, 'declarations': '*', 'factures': '*', 'flux': '*', 'penalites': '*', 'ventes': '*', 'offres': {'statut', 'validations'}, 'comptes': {'numeroERP'}, 'consultations': {'ouverteLe', 'ouvertePar', 'candidats', 'decision', 'limite', 'ouverture'}, 'ecarts': '*', 'messages': '*', 'previsions': '*', 'majs': '*', 'documents': '*', 'controles': '*', 'users': {'role', 'compte'}, 'objectifs': {'versions', 'statut'}, 'campagnes': {'stats', 'envois'}, 'reclamations': {'fil', 'escalade', 'recue', 'delais', 'satisfaction', 'passager'}, 'notifications': '*'}
ACTIF = 'En vigueur'

class Erreur(Exception):
    def __init__(s, m, code=400, **k): super().__init__(m); s.code = code; s.extra = k

def iso(): return datetime.now().isoformat(timespec='minutes')
def jour(): return date.today().isoformat()
def dans(n): return (date.today() + timedelta(days=n)).isoformat()

def init(force=False):
    BD.execute('CREATE TABLE IF NOT EXISTS rec(type TEXT,id TEXT,json TEXT,PRIMARY KEY(type,id))')
    BD.execute('CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,ts TEXT,user TEXT,type TEXT,rid TEXT,op TEXT,detail TEXT)')
    securite.init(BD)
    if force or not BD.execute('SELECT 1 FROM rec LIMIT 1').fetchone():
        BD.execute('BEGIN'); BD.execute('DELETE FROM rec'); BD.execute('DELETE FROM audit')
        for t, l in donnees.generer(ROLES).items(): BD.executemany('INSERT INTO rec VALUES(?,?,?)', [(t, r['id'], json.dumps(r, ensure_ascii=False)) for r in l])
        BD.execute('COMMIT')

class Ctx:
    """Une requête = une transaction : lecture, écriture tracée, liste des enregistrements modifiés."""
    def __init__(s, user): s.user = user; s.change = {}; s.sid = None; s.role = s.get('roles', user['role']) if user else None; s.ext = bool(user and user.get('compte'))
    def get(s, t, i, oblig=True):
        r = BD.execute('SELECT json FROM rec WHERE type=? AND id=?', (t, i)).fetchone()
        if not r and oblig: raise Erreur('Enregistrement introuvable', 404)
        return json.loads(r[0]) if r else None
    def liste(s, t, f=None):
        l = [json.loads(r[0]) for r in BD.execute('SELECT json FROM rec WHERE type=?', (t,))]
        return [x for x in l if f(x)] if f else l
    def peut(s, t, op):
        o = OBJ.get(t, t); return bool(s.role and op in s.role['perms'].get(o, ''))
    def exige(s, t, op):
        if not s.peut(t, op): raise Erreur('Votre profil ne permet pas cette opération.', 403)
    def journal(s, t, i, op, detail): BD.execute('INSERT INTO audit(ts,user,type,rid,op,detail) VALUES(?,?,?,?,?,?)', (datetime.now().isoformat(timespec='seconds'), s.user['id'] if s.user else 'système', t, i, op, json.dumps(detail, ensure_ascii=False)))
    def ecrit(s, t, r, op=None):
        a = s.get(t, r['id'], False)
        if a is None: op = op or 'Création'; det = {}
        else:
            op = op or 'Modification'; det = {k: [court(a.get(k)), court(r.get(k))] for k in r if a.get(k) != r.get(k)}
            if not det: return r
            if t == 'consultations' and not r.get('ouverteLe') and 'candidats' in det: det['candidats'] = ['plis scellés', 'plis scellés']
        BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', (t, r['id'], json.dumps(r, ensure_ascii=False)))
        if t not in ('notifications', 'messages'): s.journal(t, r['id'], op, det)
        s.change.setdefault(t, {})[r['id']] = r; return r
    def nid(s, pre): return pre + '-' + secrets.token_hex(3)
    def notifie(s, qui, texte, lien='', niveau='info', cle=None):
        i = 'N-' + (re.sub(r'\W+', '_', cle) if cle else secrets.token_hex(5))
        if cle and s.get('notifications', i, False): return False
        s.ecrit('notifications', {'id': i, 'pour': qui, 'texte': texte, 'lien': lien, 'niveau': niveau, 'date': iso(), 'lu': False}); return True
    def message(s, modele, compte, vals, lien='', dest=None):
        m = s.get('modeles', modele); c = s.get('comptes', compte, False) if compte else None; vals = {'societe': c['nom'] if c else '', **vals}
        f = lambda x: re.sub(r'\{(\w+)\}', lambda k: str(vals.get(k[1], '')), x)
        s.ecrit('messages', {'id': s.nid('MSG'), 'compte': compte, 'dest': dest or (c or {}).get('email', ''), 'objet': f(m['objet']), 'texte': f(m['texte']), 'canal': m['canal'], 'date': iso(), 'statut': 'Simulé', 'lien': lien})
    def tache(s, objet, compte, resp, jours, lien='', cle=None, prio='Haute'):
        i = 'T-' + (re.sub(r'\W+', '_', cle) if cle else secrets.token_hex(4))
        if cle and s.get('activites', i, False): return False
        s.ecrit('activites', {'id': i, 'type': 'Tâche', 'objet': objet, 'compte': compte, 'date': dans(jours) + 'T09:00', 'resp': resp, 'statut': 'Prévu', 'priorite': prio, 'resultat': '', 'compteRendu': '', 'lien': lien, 'canal': 'Règle automatique'}); return True
    def flux(s, code, objet, sens, source, ref, volume=1, erreur=None, message=''):
        return s.ecrit('flux', {'id': s.nid('FX'), 'code': code, 'objet': objet, 'sens': sens, 'statut': 'Rejeté' if erreur else 'Intégré', 'date': iso(), 'volume': volume, 'message': erreur or message or 'Traitement terminé', 'source': source, 'ref': ref, 'essais': 1})

def court(v):
    x = v if isinstance(v, (str, int, float, bool, type(None))) else json.dumps(v, ensure_ascii=False)
    return x if not isinstance(x, str) or len(x) < 160 else x[:157] + '…'

def normalise(x): return re.sub(r'\W|sarl|sa$', '', (x or '').lower())

# ---- Vue autorisée ----
def scelle(k):
    """Les propositions restent illisibles tant que les plis n'ont pas été ouverts, y compris pour l'administrateur."""
    if k.get('ouverteLe'): return k
    k = copy.deepcopy(k)
    for i, c in enumerate(k['candidats']): c.update(nom=f'Pli n° {i+1}', compte=None, montant=None, notes={}, pieces=[], scelle=True)
    return k
def vue(x, t, r):
    """Renvoie l'enregistrement visible par l'utilisateur, ou None."""
    if x.ext:
        c = x.user['compte']
        if t == 'comptes': return {k: r.get(k) for k in ('id', 'nom', 'secteur', 'ice', 'rc', 'ville', 'adresse', 'tel', 'email', 'enseignes', 'statut')} if r['id'] == c else None
        if t == 'declarations':  # le chiffre COSMOS et l'écart restent internes : le concessionnaire déclare sans les voir
            return {**{k: v for k, v in r.items() if k != 'cosmos'}, 'historique': [h for h in r['historique'] if 'COSMOS' not in h['texte'] and not h['texte'].startswith('CA validé')]} if r['compte'] == c else None
        if t in ('contacts', 'pdvs', 'factures', 'penalites', 'messages'): return r if r.get('compte') == c else None
        if t == 'conventions': 
            if r['compte'] != c or r['statut'] in ('Préparation', 'Instruction', 'Validation'): return None
            return {k: v for k, v in r.items() if k not in ('validations', 'derogations', 'opp')}
        if t == 'reclamations': return {**{k: v for k, v in r.items() if k != 'passager'}, 'fil': [f for f in r['fil'] if f.get('public')]} if r.get('compte') == c else None
        if t in ('plans', 'recos', 'revues'): return r if r['compte'] == c and (r.get('partage') or r.get('statut') == 'Partagée') else None
        if t == 'controles': return r if r['compte'] == c else None
        if t == 'documents': return r if r.get('compte') == c and r.get('partage') else None
        if t == 'ventes': return r if x._pdv().get(r['pdv']) == c and (r['pdv'], r['mois']) not in x._masque() else None
        if t == 'notifications': return r if r['pour'] == x.user['id'] else None
        if t == 'aeroports': return {'id': r['id'], 'nom': r['nom']}
        if t == 'espaces': return {k: r[k] for k in ('id', 'ref', 'zone', 'terminal', 'surface')} if r.get('compte') == c else None
        if t == 'majs': return r if r['compte'] == c else None
        if t == 'users': return {'id': r['id'], 'nom': r['nom'], 'role': r['role']} if r['id'] == x.user['id'] else None
        if t == 'params' and r['id'] == 'general': return {k: r[k] for k in ('id', 'tolerance', 'delaiDeclaration', 'minAnonyme')}
        return None
    if t == 'notifications': return r if r['pour'] in (x.user['id'], x.user['role']) else None
    if t in ('users', 'params', 'aeroports', 'modeles'): return r
    if t == 'regles' or t == 'roles': return r
    if t == 'previsions' and not x.peut('ventes', 'l'): return None
    if not x.peut(t, 'l'): return None
    return scelle(r) if t == 'consultations' else r
def _pdv(s):
    if not hasattr(s, '_p'): s._p = {p['id']: p['compte'] for p in s.liste('pdvs')}
    return s._p
Ctx._pdv = _pdv
def _masque(s):  # mois non déclarés, et même mois un an plus tôt pour garder une comparaison juste
    if not hasattr(s, '_m'): s._m = {(d['pdv'], m) for d in s.liste('declarations') if d['montant'] is None for m in (d['mois'], f"{int(d['mois'][:4]) - 1}{d['mois'][4:]}")}
    return s._m
Ctx._masque = _masque

def etat(x):
    out = {}
    for t, j in BD.execute('SELECT type,json FROM rec ORDER BY rowid'):
        r = vue(x, t, json.loads(j)); out.setdefault(t, [])
        if r: out[t].append(r)
    if x.ext:  # repères anonymisés par activité : moyenne de CA/m², jamais sous le seuil de concessionnaires
        mn = x.get('params', 'general')['minAnonyme']; ps = x.liste('pdvs'); ms = sorted({v['mois'] for v in x.liste('ventes')})[-12:]; tot = {}
        for v in x.liste('ventes'):
            if v['mois'] in ms: tot[v['pdv']] = tot.get(v['pdv'], 0) + v['ca']
        rep = {}
        for a in {p['activite'] for p in ps}:
            g = [p for p in ps if p['activite'] == a and p['compte'] != x.user['compte']]
            if len({p['compte'] for p in g}) >= mn: rep[a] = round(sum(tot.get(p['id'], 0) for p in g) / sum(p['surface'] for p in g))
        out['reperes'] = rep
    return out

# ---- Règles métier ----
def redevance(conv, mois, ca):
    c = [k for k in conv['conditions'] if k['effet'][:7] <= mois] or conv['conditions'][:1]; c = c[-1]
    var = ca * c['taux'] / 100; plancher = c['mg'] / 12
    return {'taux': c['taux'], 'variable': round(var), 'minimum': round(plancher), 'retenu': round(max(var, plancher)), 'fixe': round(c['loyer'] / 12)}

def erp_client(x, c):
    if c.get('numeroERP'): return c['numeroERP']
    if not c.get('ice'): x.flux('F01', 'Compte ' + c['nom'], 'CRM → ERP', 'comptes', c['id'], erreur='Identifiant fiscal (ICE) manquant'); return None
    n = max([int(k['numeroERP']) for k in x.liste('comptes') if k.get('numeroERP')] + [104400]) + 1
    c['numeroERP'] = str(n); x.ecrit('comptes', c); x.flux('F01', 'Compte ' + c['nom'], 'CRM → ERP', 'comptes', c['id'])
    x.flux('F05', 'Identifiant client ' + str(n), 'ERP → CRM', 'comptes', c['id'], message=f'Client {n} créé dans l’ERP'); return str(n)

def erp_convention(x, v):
    c = x.get('comptes', v['compte'])
    if not erp_client(x, c): x.flux('F02', v['ref'], 'CRM → ERP', 'conventions', v['id'], erreur='Client inconnu dans l’ERP'); return False
    if not v.get('contratERP'): v['contratERP'] = 'RE' + str(71000 + secrets.randbelow(900))
    x.ecrit('conventions', v); x.flux('F02', v['ref'], 'CRM → ERP', 'conventions', v['id'], message=f'Contrat {v["contratERP"]} à jour dans l’ERP'); return True

def erp_ca(x, d):
    v = x.get('conventions', d['convention'])
    if not v.get('contratERP'): x.flux('F04', f'CA {d["mois"]} {d["pdv"]}', 'CRM → ERP', 'declarations', d['id'], erreur='Contrat absent de l’ERP'); return False
    r = redevance(v, d['mois'], d['montant']); ht = r['retenu'] + r['fixe']; f = f'FA-{d["mois"].replace("-", "")}-{d["pdv"][1:]}'
    x.ecrit('factures', {'id': f, 'compte': d['compte'], 'convention': v['id'], 'pdv': d['pdv'], 'periode': d['mois'], 'emise': jour(), 'echeance': dans(30), 'ht': ht, 'tva': round(ht * .2), 'ttc': round(ht * 1.2), 'paye': 0, 'type': 'Facture', 'variable': r['retenu'], 'fixe': r['fixe']})
    d.update(statut='Facturée', facture=f); hist(x, d, 'CA transmis à l’ERP, facture ' + f); x.ecrit('declarations', d)
    x.flux('F04', f'CA {d["mois"]} {d["pdv"]}', 'CRM → ERP', 'declarations', d['id']); x.flux('F06', 'Facture ' + f, 'ERP → CRM', 'factures', f); return True

def hist(x, r, t): r.setdefault('historique', []).append({'date': iso(), 'par': x.user['id'] if x.user else 'système', 'texte': t})

def recoit(x, d, montant, declarant, justif=''):
    if d['statut'] in ('Validée', 'Facturée'): raise Erreur('Cette période est déjà validée. Déposez une demande pour la rectifier.')
    if not isinstance(montant, (int, float)) or montant < 0: raise Erreur('Le montant doit être un nombre positif.')
    tol = x.get('params', 'general')['tolerance']; e = (montant - d['cosmos']) / d['cosmos'] * 100 if d['cosmos'] else 0
    rect = d['montant'] is not None
    d.update(montant=round(montant), recueLe=jour(), declarant=declarant, justificatif=justif or d.get('justificatif', ''), statut='Contrôlée' if abs(e) <= tol else 'Reçue', rectifiee=rect); hist(x, d, ('Déclaration rectifiée' if rect else 'Déclaration reçue') + f' : écart de {e:.1f} % avec COSMOS'.replace('.', ','))
    x.ecrit('declarations', d); ouv = x.liste('ecarts', lambda k: k['declaration'] == d['id'] and k['statut'] != 'Clos')
    if abs(e) > tol:
        if ouv: ouv[0]['montant'] = d['montant'] - d['cosmos']; x.ecrit('ecarts', ouv[0])
        else: x.ecrit('ecarts', {'id': x.nid('EC'), 'declaration': d['id'], 'compte': d['compte'], 'pdv': d['pdv'], 'mois': d['mois'], 'montant': d['montant'] - d['cosmos'], 'cause': 'À qualifier', 'statut': 'Ouvert', 'resp': 'u3', 'fil': [], 'ouvert': jour()})
        x.notifie('portail', f'Écart de CA à instruire : {x.get("comptes", d["compte"])["nom"]}, {d["mois"]}', '#/declarations', 'alerte')
    else:
        for o in ouv: o['statut'] = 'Clos'; x.ecrit('ecarts', o)
    return e

ACTIONS = {}
def action(f): ACTIONS[f.__name__] = f; return f
def controler_ventes(x):
    """Contrôle les ventes reçues de COSMOS et ouvre une anomalie par défaut constaté. Une anomalie déjà connue n'est pas rouverte."""
    deja = x.liste('anomalies'); connues = {a['id'] for a in deja}; ecartees = {(a['pdv'], a['mois']) for a in deja if a['statut'] == 'Rejetée'}; n = 0
    for a in pilotage.qualite_ventes(x.liste('pdvs'), x.liste('ventes'), x.liste('aeroports')):
        if a['id'] not in connues and (a['pdv'], a['mois']) not in ecartees: x.ecrit('anomalies', {**a, 'statut': 'Ouverte', 'ouverte': jour(), 'decision': None, 'fil': []}); n += 1
    if n: x.notifie('portail', f'{n} anomalie(s) dans les ventes reçues de COSMOS', '#/pilotage/qualite', 'action', cle=f'anomalies-{jour()}-{n}')
    return n
def tableau_pilotage(x):
    pd, ve, ae, cv, cp = x.liste('pdvs'), x.liste('ventes'), x.liste('aeroports'), x.liste('conventions'), x.liste('comptes'); fin = x.peut('declarations', 'l')
    return {'reperes': pilotage.indicateurs(ae, pd, ve), 'minimum': pilotage.minimum_garanti(cv, pd, ve, cp) if x.peut('conventions', 'l') else None,
            'echeances': pilotage.echeancier(cv, cp, x.liste('consultations'), espaces=x.liste('espaces')) if x.peut('conventions', 'l') else None,
            'audit': pilotage.plan_audit(cp, pd, x.liste('declarations'), x.liste('ecarts'), x.liste('anomalies'), x.liste('controles')) if fin else None,
            'previsions': pilotage.previsions(ae, pd, ve), 'pratiques': pilotage.PRATIQUES, 'regles': pilotage.REGLES, 'seuils': pilotage.SEUILS}
def interne(x):
    if x.ext: raise Erreur('Action réservée aux équipes internes.', 403)

@action
def doublons(x, d):
    interne(x); x.exige('comptes', 'l'); n, ice, em = normalise(d.get('nom')), d.get('ice'), (d.get('email') or '').lower()
    return [{'id': c['id'], 'nom': c['nom'], 'motif': m} for c in x.liste('comptes') if c['id'] != d.get('id') for m in [('Raison sociale proche' if n and (n == normalise(c['nom']) or (len(n) > 5 and (n in normalise(c['nom']) or normalise(c['nom']) in n))) else 'Même ICE' if ice and ice == c.get('ice') else 'Même e-mail' if em and em == (c.get('email') or '').lower() else None)] if m]

@action
def fusionner(x, d):
    interne(x); x.exige('comptes', 'v'); a, b = x.get('comptes', d['garder']), x.get('comptes', d['absorber'])
    if a['id'] == b['id']: raise Erreur('Choisissez deux comptes différents.')
    if b.get('numeroERP'): raise Erreur('Ce compte existe dans l’ERP : la fusion doit partir de l’ERP.')
    for t in ('contacts', 'activites', 'opps', 'offres', 'reclamations', 'plans', 'revues', 'recos', 'documents', 'leads', 'conventions', 'messages'):
        for r in x.liste(t, lambda k: k.get('compte') == b['id']): r['compte'] = a['id']; x.ecrit(t, r, 'Rattachement après fusion')
    for k in b:
        if not a.get(k) and k not in ('id',): a[k] = b[k]
    x.ecrit('comptes', a, 'Fusion'); b['statut'] = 'Fusionné'; b['fusionneDans'] = a['id']; x.ecrit('comptes', b, 'Fusion')

@action
def referencer_erp(x, d):
    interne(x); x.exige('comptes', 'm'); c = x.get('comptes', d['id'])
    if not erp_client(x, c): return {'avertissement': 'Rejeté par l’ERP : renseignez l’ICE du compte, puis relancez.'}

@action
def convertir_lead(x, d):
    interne(x); x.exige('leads', 'm'); l = x.get('leads', d['id'])
    if l['statut'] != 'Qualifié': raise Erreur('Seul un lead qualifié peut être converti.')
    if d.get('compte'): c = x.get('comptes', d['compte'])
    else:
        x.exige('comptes', 'c')
        c = x.ecrit('comptes', {'id': x.nid('C'), 'nom': l['societe'], 'roles': ['Prospect'], 'statut': 'Prospect', 'secteur': l['activite'], 'categorie': 'Standard', 'ice': '', 'rc': '', 'ville': '', 'adresse': '', 'tel': l.get('tel', ''), 'email': l.get('email', ''), 'enseignes': [], 'taille': 'PME', 'resp': l['resp'], 'numeroERP': None, 'parent': None, 'cree': jour(), 'satisfaction': None, 'engagement': 30})
    x.ecrit('contacts', {'id': x.nid('P'), 'compte': c['id'], 'nom': l['nom'], 'fonction': '', 'email': l.get('email', ''), 'tel': l.get('tel', ''), 'role': 'Décision', 'influence': 'Forte', 'principal': True, 'consent': {'email': True, 'sms': False, 'portail': True}, 'themes': [], 'statut': 'Actif'})
    if d.get('opportunite', True):
        o = x.ecrit('opps', {'id': x.nid('O'), 'nom': f'{l["activite"]} à {l["aeroport"]}', 'compte': c['id'], 'aeroport': l['aeroport'], 'activite': l['activite'], 'montant': int(d.get('montant') or 500000), 'etape': 'Identification', 'proba': 10, 'cloture': dans(120), 'resp': l['resp'], 'besoin': l.get('besoin', ''), 'prochaine': 'Prendre un premier rendez-vous', 'motif': '', 'cree': jour(), 'historique': [{'date': jour(), 'etape': 'Identification', 'par': x.user['id'], 'montant': int(d.get('montant') or 500000)}], 'espace': None, 'equipe': [l['resp']], 'convention': None, 'lead': l['id'], 'campagne': l.get('campagne')}); l['opp'] = o['id']
    for a in x.liste('activites', lambda k: k.get('lien') == '#/leads/' + l['id']): a['compte'] = c['id']; x.ecrit('activites', a)
    l.update(statut='Converti', compte=c['id'], convertiLe=jour(), convertiPar=x.user['id']); x.ecrit('leads', l); return {'compte': c['id'], 'opp': l['opp']}

@action
def etape_opp(x, d):
    interne(x); x.exige('opps', 'm'); o = x.get('opps', d['id']); e = d['etape']; probas = dict(x.get('params', 'general')['etapes'], Gagnée=100, Perdue=0)
    if e not in probas: raise Erreur('Étape inconnue.')
    if o['etape'] in ('Gagnée', 'Perdue') and not x.peut('opps', 'v'): raise Erreur('Une affaire close ne peut être rouverte que par un responsable.', 403)
    if e == 'Perdue' and not d.get('motif'): raise Erreur('Indiquez le motif de perte.')
    if e in ('Proposition', 'Négociation', 'Gagnée') and not (o.get('besoin') and o.get('montant') and o.get('cloture')): raise Erreur('Complétez le besoin, le montant et la date avant de changer d’étape.')
    o.update(etape=e, proba=probas[e], motif=d.get('motif', ''), commentaireCloture=d.get('commentaire', '')); 
    if e in ('Gagnée', 'Perdue'): o['cloture'] = jour()
    o['historique'].append({'date': jour(), 'etape': e, 'par': x.user['id'], 'montant': o['montant']}); x.ecrit('opps', o)

def nouvelle_convention(x, compte, objet, aeroport, activite, espace, montant, opp=None, cons=None):
    e = x.get('espaces', espace, False) if espace else None; an = date.today(); fin = an.replace(year=an.year + 5, day=min(an.day, 28))
    taux = donnees.ACT.get(activite, (0, .12))[1] * 100
    n = max([int(v['ref'].split('-')[-1]) for v in x.liste('conventions')] + [100]) + 1
    v = {'id': x.nid('CV'), 'ref': f'CONV-{an.year}-{n}', 'compte': compte, 'objet': objet, 'activite': activite, 'aeroport': aeroport, 'espace': espace, 'pdv': None, 'debut': dans(30), 'fin': fin.isoformat(), 'statut': 'Préparation', 'preavis': 180, 'conditions': [{'effet': dans(30), 'loyer': round((montant or 0) / 5), 'taux': round(taux, 1), 'mg': round((montant or 0) / 10), 'indexation': 2, 'motif': 'Projet de convention'}], 'periodicite': 'Mensuelle', 'avenants': [], 'garanties': [], 'assurances': [], 'agrements': [], 'edl': [], 'contratERP': None, 'opp': opp, 'consultation': cons, 'derogations': '', 'validations': []}
    x.ecrit('conventions', v)
    if e and e['statut'] == 'Disponible': e['statut'] = 'Réservé'; x.ecrit('espaces', e)
    return v

@action
def contractualiser(x, d):
    interne(x); x.exige('conventions', 'c')
    if d['type'] == 'opps':
        o = x.get('opps', d['id'])
        if o['etape'] != 'Gagnée': raise Erreur('L’opportunité doit être gagnée avant de préparer la convention.')
        if o.get('convention'): raise Erreur('Une convention existe déjà pour cette opportunité.')
        v = nouvelle_convention(x, o['compte'], o['nom'], o['aeroport'], o['activite'], o.get('espace'), o['montant'], opp=o['id']); o['convention'] = v['id']; x.ecrit('opps', o)
    elif d['type'] == 'offres':
        o = x.get('offres', d['id'])
        if o['statut'] != 'Acceptée': raise Erreur('L’offre doit être acceptée par le client.')
        if o.get('convention'): raise Erreur('Une convention existe déjà pour cette offre.')
        op = x.get('opps', o['opp'], False) if o.get('opp') else None; c = x.get('comptes', o['compte'])
        if op and op.get('convention'): raise Erreur('Une convention existe déjà pour l’opportunité liée.')
        v = nouvelle_convention(x, o['compte'], o['objet'], op['aeroport'] if op else 'CMN', op['activite'] if op else c['secteur'], op.get('espace') if op else None, total_offre(o), opp=o.get('opp')); o['convention'] = v['id']; x.ecrit('offres', o)
        if op: op['convention'] = v['id']; x.ecrit('opps', op)
    else:
        k = x.get('consultations', d['id'])
        if not k.get('decision') or not k['decision'].get('compte'): raise Erreur('Aucune attribution enregistrée.')
        if k.get('convention'): raise Erreur('Une convention existe déjà pour cette consultation.')
        g = k['decision']; v = nouvelle_convention(x, g['compte'], k['objet'], k['aeroport'], k['activite'], k['espace'], g['montant'], cons=k['id']); k['convention'] = v['id']; x.ecrit('consultations', k)
    return {'id': v['id']}

def total_offre(o, i=-1):
    v = o['versions'][i]; return round(sum(l['qte'] * l['prix'] for l in v['lignes']) * (1 - v['remise'] / 100))

@action
def reviser_offre(x, d):
    interne(x); x.exige('offres', 'm'); o = x.get('offres', d['id'])
    if not d.get('lignes'): raise Erreur('Ajoutez au moins une ligne.')
    if o['statut'] in ('Acceptée', 'Refusée'): raise Erreur('Cette offre est close.')
    lg = [{'produit': l['produit'], 'qte': float(l['qte']), 'prix': float(l['prix'])} for l in d['lignes']]; rm = float(d.get('remise') or 0)
    if not 0 <= rm <= 100 or any(l['qte'] <= 0 or l['prix'] < 0 for l in lg): raise Erreur('Vérifiez les quantités, les prix et la remise.')
    if o['statut'] == 'Brouillon' and len(o['versions']) == 1 and not d.get('motif'): o['versions'][-1].update(lignes=lg, remise=rm, date=jour(), auteur=x.user['id'])
    else:
        if not d.get('motif'): raise Erreur('Indiquez le motif de révision.')
        o['versions'].append({'v': len(o['versions']) + 1, 'lignes': lg, 'remise': rm, 'date': jour(), 'auteur': x.user['id'], 'motif': d['motif']})
    o['statut'] = 'Brouillon'; o['derogation'] = d.get('derogation', o.get('derogation', '')); x.ecrit('offres', o)

@action
def statut_offre(x, d):
    interne(x); o = x.get('offres', d['id']); s = d['statut']; p = x.get('params', 'general'); v = o['versions'][-1]
    trans = {'Brouillon': ['En validation'], 'En validation': ['Validée', 'Brouillon'], 'Validée': ['Envoyée'], 'Envoyée': ['Acceptée', 'Refusée', 'En négociation'], 'En négociation': ['Acceptée', 'Refusée']}
    if s not in trans.get(o['statut'], []): raise Erreur(f'Passage de « {o["statut"]} » à « {s} » impossible.')
    if o['statut'] == 'En validation':
        x.exige('offres', 'v')
        if v['auteur'] == x.user['id']: raise Erreur('L’auteur d’une offre ne peut pas la valider.', 403)
        o['validations'].append({'par': x.user['id'], 'date': iso(), 'avis': 'Approuvée' if s == 'Validée' else 'Refusée', 'commentaire': d.get('commentaire', ''), 'v': v['v']}); x.notifie(o['resp'], f'Offre {o["ref"]} : {"approuvée" if s == "Validée" else "à corriger"}', '#/offres/' + o['id'])
    else:
        x.exige('offres', 'm')
        if s == 'En validation':
            if not v['lignes']: raise Erreur('Ajoutez au moins une ligne.')
            hors = v['remise'] > p['seuilRemise'] or total_offre(o) > p['seuilMontant']
            if v['remise'] > p['seuilRemise'] and not o.get('derogation'): raise Erreur(f'Une remise supérieure à {p["seuilRemise"]} % demande une justification.')
            if not hors: s = 'Validée'; o['validations'].append({'par': 'système', 'date': iso(), 'avis': 'Dans les seuils', 'commentaire': 'Aucune validation requise', 'v': v['v']})
            else: x.notifie('directeur', f'Offre {o["ref"]} à valider', '#/offres/' + o['id'], 'action')
        if s == 'Envoyée':
            if o['validite'] < jour(): raise Erreur('La date de validité est dépassée : prolongez l’offre avant de l’envoyer.')
            o['envoyee'] = jour(); c = x.get('comptes', o['compte']); x.ecrit('messages', {'id': x.nid('MSG'), 'compte': c['id'], 'dest': c['email'], 'objet': f'Offre {o["ref"]}', 'texte': f'Bonjour,\n\nVeuillez trouver notre offre « {o["objet"]} », valable jusqu’au {o["validite"]}.', 'canal': 'E-mail', 'date': iso(), 'statut': 'Simulé', 'lien': '#/offres/' + o['id']})
    o['statut'] = s; x.ecrit('offres', o)

@action
def statut_convention(x, d):
    interne(x); v = x.get('conventions', d['id']); s = d['statut']
    trans = {'Préparation': ['Instruction'], 'Instruction': ['Validation', 'Préparation'], 'Validation': ['Signature', 'Instruction'], 'Signature': [ACTIF], ACTIF: ['Suspendue', 'Résiliée', 'Expirée'], 'Suspendue': [ACTIF, 'Résiliée']}
    if s not in trans.get(v['statut'], []): raise Erreur(f'Passage de « {v["statut"]} » à « {s} » impossible.')
    if v['statut'] == 'Validation':
        x.exige('conventions', 'v'); v['validations'].append({'par': x.user['id'], 'date': iso(), 'avis': 'Approuvée' if s == 'Signature' else 'Refusée', 'commentaire': d.get('commentaire', '')})
    else: x.exige('conventions', 'm')
    if s == 'Validation':
        m = [n for n, ok in (('un espace', v.get('espace')), ('un loyer', v['conditions'][-1]['loyer']), ('une garantie', v['garanties']), ('une assurance', v['assurances'])) if not ok]
        if m: raise Erreur('Pièces ou données manquantes : ' + ', '.join(m) + '.')
        x.notifie('directeur', f'Convention {v["ref"]} à valider', '#/conventions/' + v['id'], 'action')
    if s in ('Résiliée', 'Suspendue') and not d.get('commentaire'): raise Erreur('Indiquez le motif.')
    av = None
    if s == ACTIF and v['statut'] == 'Signature':
        if not erp_convention(x, v): av = 'Convention non activée : l’ERP a rejeté le client. Complétez l’ICE du compte, puis réessayez.'; return {'avertissement': av}
        c = x.get('comptes', v['compte']); c['statut'] = 'Actif'; c['roles'] = sorted(set([r for r in c['roles'] if r != 'Prospect'] + ['Concessionnaire', 'Client facturé'])); x.ecrit('comptes', c)
        e = x.get('espaces', v['espace']); p = {'id': x.nid('V'), 'compte': c['id'], 'enseigne': (c.get('enseignes') or [c['nom']])[0], 'activite': v['activite'], 'aeroport': v['aeroport'], 'espace': e['id'], 'convention': v['id'], 'surface': e['surface'], 'ouvert': v['debut'], 'statut': 'Ouvert', 'horaires': '05:00–23:00', 'effectif': 0}
        if e.get('compte') and e['statut'] != 'Réservé': raise Erreur('Cet espace est déjà occupé.')
        x.ecrit('pdvs', p); v['pdv'] = p['id']; e.update(statut='Loué', compte=c['id'], pdv=p['id'], convention=v['id']); x.ecrit('espaces', e)
        v['edl'].append({'type': 'Entrée', 'date': v['debut'], 'statut': 'Planifié', 'constats': '', 'reserves': ''})
    if s in ('Résiliée', 'Expirée'):
        e = x.get('espaces', v['espace'], False)
        if e: e['statut'] = 'À libérer'; x.ecrit('espaces', e)
        v['edl'].append({'type': 'Sortie', 'date': dans(15), 'statut': 'Planifié', 'constats': '', 'reserves': ''}); x.flux('F02', v['ref'] + ' (' + s.lower() + ')', 'CRM → ERP', 'conventions', v['id'])
    v['statut'] = s; v['motifStatut'] = d.get('commentaire', ''); x.ecrit('conventions', v)

@action
def avenant(x, d):
    interne(x); x.exige('conventions', 'm'); v = x.get('conventions', d['id'])
    if v['statut'] in ('Préparation', 'Instruction'):
        v['conditions'][-1].update(loyer=float(d['loyer']), taux=float(d['taux']), mg=float(d['mg']), indexation=float(d.get('indexation') or 0)); return x.ecrit('conventions', v) and None
    if v['statut'] != ACTIF: raise Erreur('Un avenant porte sur une convention en vigueur.')
    if not d.get('motif') or not d.get('effet'): raise Erreur('Indiquez le motif et la date d’effet.')
    if any(a['statut'] == 'À valider' for a in v['avenants']): raise Erreur('Un avenant attend déjà sa validation.')
    v['avenants'].append({'n': len(v['avenants']) + 1, 'motif': d['motif'], 'effet': d['effet'], 'loyer': float(d['loyer']), 'taux': float(d['taux']), 'mg': float(d['mg']), 'indexation': float(d.get('indexation') or 0), 'fin': d.get('fin') or v['fin'], 'statut': 'À valider', 'par': x.user['id'], 'cree': jour()})
    x.ecrit('conventions', v); x.notifie('directeur', f'Avenant à valider sur {v["ref"]}', '#/conventions/' + v['id'], 'action')

@action
def valider_avenant(x, d):
    interne(x); x.exige('conventions', 'v'); v = x.get('conventions', d['id']); a = v['avenants'][-1]
    if a['statut'] != 'À valider': raise Erreur('Aucun avenant à valider.')
    if a['par'] == x.user['id']: raise Erreur('L’auteur d’un avenant ne peut pas le valider.', 403)
    if d['ok']:
        a['statut'] = 'Approuvé'; v['conditions'].append({k: a[k] for k in ('effet', 'loyer', 'taux', 'mg', 'indexation')} | {'motif': f'Avenant {a["n"]} : {a["motif"]}'}); v['conditions'].sort(key=lambda c: c['effet']); v['fin'] = a['fin']; x.ecrit('conventions', v); erp_convention(x, v)
    else: a['statut'] = 'Refusé'; x.ecrit('conventions', v)

@action
def element_convention(x, d):
    """Garanties, assurances, agréments et états des lieux."""
    interne(x); x.exige('conventions', 'm'); v = x.get('conventions', d['id']); l = d['liste']
    if l not in ('garanties', 'assurances', 'agrements', 'edl'): raise Erreur('Liste inconnue.')
    if d.get('index') is None: v[l].append(d['valeur'])
    else: v[l][int(d['index'])].update(d['valeur'])
    if l == 'edl' and d['valeur'].get('statut') == 'Restitué':
        e = x.get('espaces', v['espace']); e.update(statut='Disponible', pdv=None, compte=None, convention=None); x.ecrit('espaces', e)
        if v.get('pdv'): p = x.get('pdvs', v['pdv']); p.update(statut='Fermé', ferme=jour()); x.ecrit('pdvs', p)
    x.ecrit('conventions', v)

# --- consultations ---
@action
def ouvrir_plis(x, d):
    interne(x); x.exige('consultations', 'v'); k = x.get('consultations', d['id'])
    if k.get('ouverteLe'): raise Erreur('Les plis sont déjà ouverts.')
    if iso() < k['ouverture']:
        x.journal('consultations', k['id'], 'Ouverture refusée', {'heure autorisée': [k['ouverture'], iso()]}); BD.execute('COMMIT'); BD.execute('BEGIN')
        raise Erreur(f'Ouverture autorisée à partir du {k["ouverture"][8:10]}/{k["ouverture"][5:7]} à {k["ouverture"][11:16]}. La tentative est inscrite au journal.', 403)
    k.update(ouverteLe=iso(), ouvertePar=x.user['id'], etape='Analyse'); x.ecrit('consultations', k, 'Ouverture des plis')

@action
def candidater(x, d):
    interne(x); x.exige('consultations', 'm'); k = x.get('consultations', d['id'])
    if k.get('ouverteLe') or iso() > k['limite']: raise Erreur('La date limite de réception est dépassée.')
    c = x.get('comptes', d['compte'])
    if any(q.get('compte') == c['id'] for q in k['candidats']): raise Erreur('Ce candidat a déjà déposé un pli.')
    k['candidats'].append({'nom': c['nom'], 'compte': c['id'], 'montant': float(d['montant']), 'recu': iso(), 'recevable': 'À examiner', 'notes': {}, 'avis': '', 'pieces': ['Offre financière']}); x.ecrit('consultations', k, 'Réception d’un pli')

@action
def noter_candidat(x, d):
    interne(x); x.exige('consultations', 'm'); k = x.get('consultations', d['id'])
    if not k.get('ouverteLe'): raise Erreur('Les plis ne sont pas ouverts.', 403)
    if k.get('decision'): raise Erreur('La décision est déjà prise.')
    n = {c: float(v) for c, v in d['notes'].items() if v not in ('', None)}
    if any(not 0 <= v <= 20 for v in n.values()): raise Erreur('Les notes vont de 0 à 20.')
    k['candidats'][int(d['index'])].update(notes=n, avis=d.get('avis', ''), recevable=d.get('recevable', 'Recevable')); x.ecrit('consultations', k)

@action
def rattacher_candidat(x, d):
    interne(x); x.exige('consultations', 'm'); k = x.get('consultations', d['id'])
    if not k.get('ouverteLe'): raise Erreur('Les plis ne sont pas ouverts.', 403)
    c = k['candidats'][int(d['index'])]
    if c.get('compte'): raise Erreur('Ce candidat a déjà un compte.')
    c['compte'] = x.get('comptes', d['compte'])['id']; x.ecrit('consultations', k)

@action
def attribuer(x, d):
    interne(x); x.exige('consultations', 'v'); k = x.get('consultations', d['id'])
    if not k.get('ouverteLe'): raise Erreur('Les plis ne sont pas ouverts.', 403)
    if k.get('decision'): raise Erreur('La décision est déjà prise.')
    g = k['candidats'][int(d['index'])]
    if g['recevable'] != 'Recevable': raise Erreur('Ce candidat n’est pas recevable.')
    if not d.get('reference'): raise Erreur('Indiquez la référence de la décision.')
    if not g.get('compte'): raise Erreur('Créez d’abord le compte de ce candidat.')
    k['decision'] = {'index': int(d['index']), 'compte': g['compte'], 'nom': g['nom'], 'montant': g['montant'], 'date': jour(), 'par': x.user['id'], 'reference': d['reference']}; k['etape'] = 'Attribuée'; x.ecrit('consultations', k, 'Attribution')
    for i, c in enumerate(k['candidats']): x.tache(('Notifier l’attribution à ' if i == int(d['index']) else 'Notifier le rejet à ') + c['nom'], c.get('compte'), k['resp'], 2, '#/consultations/' + k['id'])

# --- déclarations ---
@action
def declarer(x, d):
    k = x.get('declarations', d['id'])
    if x.ext:
        if k['compte'] != x.user['compte']: raise Erreur('Accès refusé.', 403)
    else: x.exige('declarations', 'm')
    e = recoit(x, k, d.get('montant'), x.user['nom'], d.get('justificatif', '')); return {'ecart': None if x.ext else round(e, 1), 'accuse': f'AR-{k["pdv"]}-{k["mois"].replace("-", "")}-{secrets.token_hex(2).upper()}'}

@action
def valider_declaration(x, d):
    interne(x); x.exige('declarations', 'v'); k = x.get('declarations', d['id'])
    if k['statut'] not in ('Reçue', 'Contrôlée', 'Validée'): raise Erreur('Aucune déclaration à valider.')
    ouv = x.liste('ecarts', lambda q: q['declaration'] == k['id'] and q['statut'] != 'Clos')
    if ouv and not d.get('justification'): raise Erreur('Un écart est ouvert : justifiez la validation.')
    for o in ouv: o.update(statut='Clos', cause=d.get('cause') or o['cause'], cloture=jour(), justification=d['justification']); x.ecrit('ecarts', o)
    k['statut'] = 'Validée'; hist(x, k, 'CA validé' + (' : ' + d['justification'] if d.get('justification') else '')); x.ecrit('declarations', k)
    if not erp_ca(x, k): return {'avertissement': 'CA validé, mais rejeté par l’ERP. Voir les interfaces.'}
    return {'facture': k['facture']}

@action
def demander_correction(x, d):
    interne(x); x.exige('declarations', 'm'); k = x.get('declarations', d['id'])
    if k['statut'] not in ('Reçue', 'Contrôlée'): raise Erreur('Cette déclaration ne peut pas être renvoyée.')
    if not d.get('message'): raise Erreur('Précisez la correction attendue.')
    k['statut'] = 'Incomplète'; hist(x, k, 'Correction demandée : ' + d['message']); x.ecrit('declarations', k)
    for o in x.liste('ecarts', lambda q: q['declaration'] == k['id'] and q['statut'] != 'Clos'): o['statut'] = 'Justification demandée'; o['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': d['message']}); x.ecrit('ecarts', o)
    for u in x.liste('users', lambda u: u.get('compte') == k['compte']): x.notifie(u['id'], f'Déclaration {k["mois"]} à corriger : {d["message"]}', '#/portail/declarer', 'alerte')

def relance(x, k):
    c = x.get('comptes', k['compte']); p = x.get('pdvs', k['pdv']); x.message('M1', c['id'], {'periode': k['mois'], 'pdv': f'{p["enseigne"]}, {p["aeroport"]}'}, '#/declarations')
    k['relances'].append(iso()); hist(x, k, 'Relance envoyée'); x.ecrit('declarations', k)
    for u in x.liste('users', lambda u: u.get('compte') == k['compte']): x.notifie(u['id'], f'Déclaration de CA attendue pour {k["mois"]}', '#/portail/declarer', 'action')
@action
def relancer(x, d):
    interne(x); x.exige('declarations', 'm')
    for i in d['ids']:
        k = x.get('declarations', i)
        if k['statut'] in ('Attendue', 'Incomplète'): relance(x, k)

# --- réclamations ---
def creer_recla(x, d, canal, public=False):
    pr = d.get('priorite') if d.get('priorite') in ('Haute', 'Moyenne', 'Basse') else 'Moyenne'; p = x.get('pdvs', d['pdv'], False) if d.get('pdv') else None; c = p['compte'] if p else d.get('compte')
    if not (d.get('objet') or '').strip(): raise Erreur('Indiquez l’objet de la demande.')
    n = 210 + len(x.liste('reclamations')); a = p['aeroport'] if p else d.get('aeroport')
    resp = actions_v3.resp_reclamation(x, d.get('categorie') or 'Demande d’information', a)
    r = {'id': x.nid('R'), 'ref': f'REC-{date.today().year}-{n}', 'compte': c, 'pdv': p['id'] if p else None, 'aeroport': a, 'canal': canal, 'categorie': d.get('categorie') or 'Demande d’information', 'objet': d['objet'][:160], 'description': (d.get('description') or '')[:4000], 'priorite': pr, 'statut': 'Ouverte', 'recue': iso(), 'premiereReponse': None, 'resolue': None, 'delais': actions_v3.delais(x, d.get('categorie') or 'Demande d’information', pr, a), 'resp': resp, 'escalade': False, 'passager': None, 'fil': [{'date': iso(), 'par': x.user['nom'] if x.user else 'Passager', 'texte': (d.get('description') or d['objet'])[:4000], 'public': True}], 'satisfaction': None, 'penalite': d.get('penalite')}
    if public: r['passager'] = {'nom': (d.get('nom') or 'Passager')[:80], 'email': (d.get('email') or '')[:120], 'ticket': (d.get('ticket') or '')[:40]}
    x.ecrit('reclamations', r); x.message('M2', c, {'reference': r['ref'], 'objet': r['objet']}, '#/reclamations/' + r['id'], dest=r['passager']['email'] if public else None); x.notifie(resp, f'Nouvelle demande {r["ref"]} : {r["objet"]}', '#/reclamations/' + r['id'], 'action'); return r

@action
def deposer_reclamation(x, d):
    if x.ext:
        d['compte'] = x.user['compte']
        if d.get('pdv') and x.get('pdvs', d['pdv'])['compte'] != x.user['compte']: raise Erreur('Accès refusé.', 403)
    else: x.exige('reclamations', 'c')
    if d.get('penalite'):
        p = x.get('penalites', d['penalite'])
        if x.ext and p['compte'] != x.user['compte']: raise Erreur('Accès refusé.', 403)
        if p.get('reclamation'): raise Erreur('Une contestation existe déjà pour cette pénalité.')
        d['pdv'] = p['pdv']
    r = creer_recla(x, d, 'Portail' if x.ext else d.get('canal') or 'Téléphone')
    if d.get('penalite'): p['reclamation'] = r['id']; p['statut'] = 'Contestée'; x.ecrit('penalites', p)
    return {'id': r['id'], 'ref': r['ref']}

@action
def repondre(x, d):
    r = x.get('reclamations', d['id']); t = (d.get('texte') or '').strip()
    if x.ext and r['compte'] != x.user['compte']: raise Erreur('Accès refusé.', 403)
    if not x.ext: x.exige('reclamations', 'm')
    if not t: raise Erreur('Le message est vide.')
    pub = True if x.ext else bool(d.get('public')); r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': t[:4000], 'public': pub})
    if x.ext:
        if r['statut'] == 'En attente de réponse': r['statut'] = 'En instruction'
        x.notifie(r['resp'], f'Réponse du concessionnaire sur {r["ref"]}', '#/reclamations/' + r['id'])
    elif pub:
        if not r['premiereReponse']: r['premiereReponse'] = iso()
        if r['statut'] == 'Ouverte': r['statut'] = 'En instruction'
        for u in x.liste('users', lambda u: u.get('compte') == r['compte']): x.notifie(u['id'], f'Réponse sur votre demande {r["ref"]}', '#/portail/demandes')
    x.ecrit('reclamations', r)

@action
def statut_reclamation(x, d):
    interne(x); x.exige('reclamations', 'm'); r = x.get('reclamations', d['id']); s = d['statut']
    if s not in ('Ouverte', 'En instruction', 'En attente de réponse', 'Résolue', 'Clôturée'): raise Erreur('Statut inconnu.')
    if s == 'Clôturée' and r['statut'] != 'Résolue': raise Erreur('La demande doit être résolue avant d’être clôturée.')
    r['statut'] = s; r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': 'Statut : ' + s, 'public': False, 'systeme': True})
    if s == 'Résolue': r['resolue'] = iso()
    if s == 'Clôturée': x.message('M4', r['compte'], {'reference': r['ref']}, dest=(r.get('passager') or {}).get('email')); [x.notifie(u['id'], f'Votre demande {r["ref"]} est clôturée. Donnez votre avis.', '#/portail/demandes') for u in x.liste('users', lambda u: u.get('compte') == r['compte'])]
    x.ecrit('reclamations', r)

@action
def reaffecter(x, d):
    interne(x); x.exige('reclamations', 'm'); r = x.get('reclamations', d['id']); u = x.get('users', d['resp'])
    if u.get('compte'): raise Erreur('Choisissez un agent interne.')
    if not d.get('motif'): raise Erreur('Indiquez le motif du transfert.')
    r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': f'Transfert à {u["nom"]} : {d["motif"]}', 'public': False, 'systeme': True}); r['resp'] = u['id']; r['escalade'] = bool(d.get('escalade')) or r['escalade']; x.ecrit('reclamations', r); x.notifie(u['id'], f'Demande {r["ref"]} transférée : {d["motif"]}', '#/reclamations/' + r['id'], 'action')

@action
def evaluer(x, d):
    r = x.get('reclamations', d['id'])
    if not x.ext or r['compte'] != x.user['compte'] or r['statut'] != 'Clôturée' or r.get('satisfaction'): raise Erreur('Évaluation impossible.', 403)
    n = int(d['note'])
    if not 1 <= n <= 5: raise Erreur('La note va de 1 à 5.')
    r['satisfaction'] = {'note': n, 'commentaire': (d.get('commentaire') or '')[:1000]}; x.ecrit('reclamations', r)

@action
def decider_penalite(x, d):
    interne(x); x.exige('penalites', 'v'); p = x.get('penalites', d['id']); dec = d['decision']
    if p['statut'] != 'Contestée': raise Erreur('Cette pénalité n’est pas contestée.')
    if dec not in ('Maintien', 'Réduction', 'Annulation'): raise Erreur('Décision inconnue.')
    m = {'Maintien': p['montant'], 'Annulation': 0}.get(dec)
    if m is None:
        m = float(d.get('montant') or 0)
        if not 0 < m < p['montant']: raise Erreur('Le montant réduit doit être inférieur au montant initial.')
    p.update(decision={'type': dec, 'montant': m, 'par': x.user['id'], 'date': jour(), 'initial': p['montant']}, montant=m, statut={'Maintien': 'Maintenue', 'Réduction': 'Réduite', 'Annulation': 'Annulée'}[dec]); x.ecrit('penalites', p); x.flux('F07', f'Décision {p["id"]} : {dec.lower()}', 'CRM → ERP', 'penalites', p['id'])
    r = x.get('reclamations', p['reclamation'], False)
    if r: r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': f'Décision : {dec.lower()} de la pénalité.', 'public': True}); r.update(statut='Résolue', resolue=iso(), premiereReponse=r['premiereReponse'] or iso()); x.ecrit('reclamations', r)

# --- contrôles ---
@action
def controle(x, d):
    interne(x); x.exige('controles', 'c'); p = x.get('pdvs', d['pdv']); g = x.get('grilles', d['grille']); rep = d['reponses']
    if any(rep.get(c['nom']) not in ('Conforme', 'Non conforme', 'Sans objet') for c in g['criteres']): raise Erreur('Répondez à tous les critères.')
    ap = [c for c in g['criteres'] if rep[c['nom']] != 'Sans objet']; tot = sum(c['poids'] for c in ap) or 1
    if d.get('cle') and x.get('controles', d['cle'], False): return {'id': d['cle']}
    r = {'id': d.get('cle') or x.nid('CT'), 'pdv': p['id'], 'compte': p['compte'], 'grille': g['id'], 'date': d.get('date') or iso(), 'controleur': x.user['id'], 'reponses': rep, 'note': round(100 * sum(c['poids'] for c in ap if rep[c['nom']] == 'Conforme') / tot), 'observations': (d.get('observations') or '')[:4000], 'ecarts': [{'critere': c['nom'], 'action': 'Mise en conformité', 'delai': dans(15), 'statut': 'Ouvert'} for c in ap if rep[c['nom']] == 'Non conforme'], 'statut': 'Réalisé', 'signataire': (d.get('signataire') or '')[:120], 'photos': d.get('photos', [])[:6], 'horsLigne': bool(d.get('horsLigne'))}
    x.ecrit('controles', r)
    if r['ecarts']:
        for u in x.liste('users', lambda u: u.get('compte') == p['compte']): x.notifie(u['id'], f'{len(r["ecarts"])} écart(s) relevé(s) lors du contrôle de {p["enseigne"]}', '#/portail', 'alerte')
    return {'id': r['id'], 'note': r['note']}
@action
def lever_ecart(x, d):
    interne(x); x.exige('controles', 'm'); r = x.get('controles', d['id']); r['ecarts'][int(d['index'])].update(statut='Levé', leve=jour()); x.ecrit('controles', r)

# --- marketing ---
def membres(x, s):
    def ok(c): 
        for ch, op, v in s['regles']:
            a = c.get(ch)
            if op == '=' and str(a) != str(v): return False
            if op == '≠' and str(a) == str(v): return False
            if op == '>' and not (a or 0) > float(v): return False
            if op == '<' and not (a is not None and a < float(v)): return False
        return c['statut'] not in ('Fusionné', 'Désactivé')
    return x.liste('comptes', ok)
def audience(x, k):
    ids = {c['id']: c for c in membres(x, x.get('segments', k['segment']))}; vus = set(); ok = []; ex = []
    can = {'E-mail': 'email', 'SMS': 'sms', 'Portail': 'portail'}[k['canal']]
    for p in x.liste('contacts', lambda p: p['compte'] in ids):
        m = 'Inactif' if p.get('statut') != 'Actif' else 'Canal refusé par le contact' if not p['consent'].get(can) else 'Adresse invalide' if can == 'email' and '@' not in (p.get('email') or '') else 'Doublon' if (p.get('email') or p['id']) in vus else None
        vus.add(p.get('email') or p['id']); (ex.append({'contact': p['id'], 'motif': m}) if m else ok.append(p))
    return ok, ex, ids
@action
def cibler(x, d):
    interne(x); x.exige('marketing', 'l'); ok, ex, _ = audience(x, d if d.get('segment') else x.get('campagnes', d['id'])); return {'retenus': [p['id'] for p in ok], 'exclus': ex}
@action
def segment_membres(x, d): interne(x); x.exige('marketing', 'l'); return [c['id'] for c in membres(x, d)]
@action
def lancer_campagne(x, d):
    interne(x); x.exige('marketing', 'v'); k = x.get('campagnes', d['id'])
    if k['statut'] not in ('Planifiée', 'Brouillon'): raise Erreur('Cette campagne est déjà lancée.')
    ok, ex, cs = audience(x, k)
    if not ok: raise Erreur('Aucun destinataire autorisé dans ce segment.')
    for p in ok:
        f = lambda t: t.replace('{contact}', p['nom']).replace('{societe}', cs[p['compte']]['nom'])
        x.ecrit('messages', {'id': x.nid('MSG'), 'compte': p['compte'], 'contact': p['id'], 'dest': p['email'], 'objet': f(k['objetMessage']), 'texte': f(k['message']), 'canal': k['canal'], 'date': iso(), 'statut': 'Simulé', 'lien': '#/campagnes/' + k['id'], 'campagne': k['id']})
    k.update(statut='Active', envois=[p['id'] for p in ok], exclus=ex, lancee=iso(), stats={'cibles': len(ok) + len(ex), 'envoyes': len(ok), 'delivres': len(ok), 'ouverts': 0, 'clics': 0, 'reponses': 0, 'desabonnes': 0}); x.ecrit('campagnes', k); return {'envoyes': len(ok), 'exclus': len(ex)}
@action
def relances_paiement(x, d):
    interne(x); x.exige('marketing', 'c'); n = 0
    for f in x.liste('factures', lambda f: f['id'] in d['ids'] and f['paye'] < f['ttc'] and f['echeance'] < jour()):
        if x.liste('messages', lambda m: m.get('facture') == f['id'] and m['date'][:10] == jour()): continue
        x.message('M5', f['compte'], {'reference': f['id']}, '#/comptes/' + f['compte']); n += 1
    return {'envoyes': n}

# --- objectifs et prévisions ---
@action
def reviser_objectif(x, d):
    interne(x); x.exige('objectifs', 'm'); o = x.get('objectifs', d['id'])
    if not d.get('motif'): raise Erreur('Indiquez le motif.')
    o['versions'].append({'cible': o['cible'], 'date': jour(), 'par': x.user['id'], 'motif': d['motif']}); o['cible'] = float(d['cible']); o['statut'] = 'À valider'; x.ecrit('objectifs', o); x.notifie('directeur', 'Objectif à valider : ' + o['nom'], '#/objectifs', 'action')
@action
def publier_objectif(x, d): interne(x); x.exige('objectifs', 'v'); o = x.get('objectifs', d['id']); o['statut'] = 'Publié'; x.ecrit('objectifs', o)
@action
def figer_prevision(x, d):
    interne(x); x.exige('ventes', 'v'); o = x.liste('opps', lambda o: o['etape'] not in ('Gagnée', 'Perdue')); x.ecrit('previsions', {'id': x.nid('PV'), 'date': jour(), 'total': sum(k['montant'] for k in o), 'pondere': round(sum(k['montant'] * k['proba'] / 100 for k in o)), 'commentaire': d.get('commentaire', ''), 'par': x.user['id'], 'gele': True})

# --- portail ---
@action
def proposer_maj(x, d):
    if not x.ext: raise Erreur('Action réservée au portail.', 403)
    ch = {k: str(v)[:200] for k, v in d['champs'].items() if k in ('adresse', 'ville', 'tel', 'email')}; x.ecrit('majs', {'id': x.nid('MJ'), 'compte': x.user['compte'], 'champs': ch, 'date': iso(), 'par': x.user['id'], 'statut': 'À valider'}); x.notifie('portail', 'Mise à jour de coordonnées à valider', '#/portail-gestion', 'action')
@action
def traiter_maj(x, d):
    interne(x); x.exige('declarations', 'v'); m = x.get('majs', d['id'])
    if m['statut'] != 'À valider': raise Erreur('Demande déjà traitée.')
    m['statut'] = 'Acceptée' if d['ok'] else 'Refusée'; x.ecrit('majs', m)
    if d['ok']: c = x.get('comptes', m['compte']); c.update(m['champs']); x.ecrit('comptes', c, 'Mise à jour par le portail')
    x.notifie(m['par'], 'Vos coordonnées sont ' + ('à jour.' if d['ok'] else 'inchangées : la demande a été refusée.'), '#/portail/compte')
@action
def avancer_plan(x, d):
    p = x.get('plans', d['id']); a = p['actions'][int(d['index'])]
    if x.ext:
        if p['compte'] != x.user['compte'] or not p.get('partage') or a['resp'] != 'Concessionnaire': raise Erreur('Accès refusé.', 403)
    else: x.exige('plans', 'm')
    if d['statut'] not in ('À faire', 'En cours', 'Fait'): raise Erreur('Statut inconnu.')
    a.update(statut=d['statut'], commentaire=(d.get('commentaire') or a.get('commentaire', ''))[:1000]); x.ecrit('plans', p)
@action
def acces_externe(x, d):
    interne(x); x.exige('declarations', 'v')
    if d.get('id'):
        u = x.get('users', d['id'])
        if not u.get('compte'): raise Erreur('Utilisateur interne.', 403)
        u['actif'] = bool(d['actif']); x.ecrit('users', u); securite.revoquer(BD, u['id'])
    else:
        if not d.get('nom'): raise Erreur('Indiquez le nom.')
        c = x.get('comptes', d['compte']); n = x.ecrit('users', {'id': x.nid('x'), 'nom': d['nom'][:80], 'role': 'concessionnaire', 'fonction': c['nom'], 'compte': c['id'], 'actif': True, 'email': (d.get('email') or '').strip().lower()[:120]})
        if securite.MODE == 'securise':
            if not n['email'] or any(v['id'] != n['id'] and (v.get('email') or '').lower() == n['email'] for v in x.liste('users')): raise Erreur('Indiquez une adresse e-mail qui n’est pas déjà utilisée : elle sert d’identifiant.')
            return {'motDePasseProvisoire': securite.provisionner(BD, [n])[n['id']], 'identifiant': n['email']}

# --- automatisation, interfaces, administration ---
@action
def lancer_regles(x, d=None):
    if x.user: interne(x); x.exige('administration', 'm')
    n = controler_ventes(x); T = jour(); act = {r['id']: r for r in x.liste('regles') if r['actif']}; S = lambda k: act[k]['seuil']; cs = {c['id']: c for c in x.liste('comptes')}
    if 'RG1' in act or 'RG2' in act:
        for v in x.liste('conventions', lambda v: v['statut'] == ACTIF):
            c = cs[v['compte']]
            if 'RG1' in act and v['fin'] <= dans(S('RG1')): n += x.tache(f'Préparer la fin ou le renouvellement de {v["ref"]}', c['id'], c['resp'], 3, '#/conventions/' + v['id'], 'RG1' + v['id'] + v['fin']); x.notifie(c['resp'], f'{v["ref"]} ({c["nom"]}) se termine le {v["fin"][8:]}/{v["fin"][5:7]}/{v["fin"][:4]}', '#/conventions/' + v['id'], 'alerte', 'RG1' + v['id'] + v['fin'])
            if 'RG2' in act:
                for a in v['assurances']:
                    if a['fin'] <= dans(S('RG2')) and x.tache(f'Obtenir l’attestation « {a["nature"]} » de {c["nom"]}', c['id'], c['resp'], 5, '#/conventions/' + v['id'], 'RG2' + v['id'] + a['nature'] + a['fin']): n += 1; x.message('M3', c['id'], {'objet': a['nature']}, '#/conventions/' + v['id'])
    if 'RG3' in act:
        for k in x.liste('declarations', lambda k: k['statut'] == 'Attendue' and k['echeance'] <= dans(-S('RG3')) and not k['relances']): relance(x, k); n += 1
    if 'RG4' in act:
        for r in x.liste('reclamations', lambda r: r['statut'] not in ('Résolue', 'Clôturée') and not r['escalade'] and datetime.fromisoformat(r['recue']) + timedelta(hours=r['delais'][1] + S('RG4')) < datetime.now()):
            r['escalade'] = True; r['fil'].append({'date': iso(), 'par': 'système', 'texte': 'Délai de résolution dépassé : escalade au directeur commercial', 'public': False, 'systeme': True}); x.ecrit('reclamations', r); x.notifie('directeur', f'Demande {r["ref"]} hors délai', '#/reclamations/' + r['id'], 'alerte'); n += 1
    if 'RG5' in act:
        for l in x.liste('leads', lambda l: l['statut'] == 'Nouveau' and l['recu'] <= dans(-S('RG5'))): n += x.notifie(l['resp'], f'Lead sans prise en charge : {l["societe"]}', '#/leads/' + l['id'], 'alerte', 'RG5' + l['id'])
    if 'RG6' in act:
        for o in x.liste('offres', lambda o: o['statut'] == 'Envoyée' and o['validite'] <= dans(S('RG6'))): n += x.tache(f'Relancer le client sur l’offre {o["ref"]}', o['compte'], o['resp'], 1, '#/offres/' + o['id'], 'RG6' + o['id'] + o['validite'])
    if 'RG7' in act:
        ms = sorted({v['mois'] for v in x.liste('ventes')}); a, b = ms[-3:], ms[-15:-12]; tot = {}; pc = x._pdv()
        for v in x.liste('ventes'):
            q = tot.setdefault(pc[v['pdv']], [0, 0])
            if v['mois'] in a: q[0] += v['ca']
            if v['mois'] in b: q[1] += v['ca']
        for c, (p, q) in tot.items():
            if q and (p / q - 1) * 100 <= -S('RG7'): n += x.notifie(cs[c]['resp'], f'{cs[c]["nom"]} : CA en baisse de {abs(p/q-1)*100:.0f} % sur 3 mois', '#/comptes/' + c, 'alerte', 'RG7' + c + ms[-1])
    if 'RG8' in act:
        e = {}
        for f in x.liste('factures', lambda f: f['paye'] < f['ttc'] and f['echeance'] <= dans(-S('RG8'))): e.setdefault(f['compte'], []).append(f)
        for c, l in e.items(): n += x.notifie(cs[c]['resp'], f'{cs[c]["nom"]} : {len(l)} facture(s) échue(s)', '#/comptes/' + c + '/finances', 'alerte', 'RG8' + c + str(len(l)))
    n += actions_v3.cycle(x)
    return {'declenchements': int(n)}

@action
def rejouer_flux(x, d):
    interne(x); x.exige('administration', 'm'); f = x.get('flux', d['id'])
    if f['statut'] != 'Rejeté': raise Erreur('Seul un flux rejeté peut être rejoué.')
    if f['code'] == 'F08': raise Erreur('Cette remontée de ventes se traite dans Pilotage des concessions, onglet Qualité des ventes.')
    av = set(x.change.get('flux', {}))
    ok = {'F01': lambda: erp_client(x, x.get('comptes', f['ref'])), 'F02': lambda: erp_convention(x, x.get('conventions', f['ref'])), 'F04': lambda: erp_ca(x, x.get('declarations', f['ref']))}[f['code']]()
    if ok: f.update(statut='Repris', essais=f['essais'] + 1); x.ecrit('flux', f)
    else:
        for i in [i for i in x.change.get('flux', {}) if i not in av]: BD.execute("DELETE FROM rec WHERE type='flux' AND id=?", (i,)); f['message'] = x.change['flux'].pop(i)['message']
        f['essais'] += 1; x.ecrit('flux', f); return {'avertissement': 'Toujours rejeté : ' + f['message'] + '. Corrigez la donnée, puis rejouez.'}

@action
def importer(x, d):
    interne(x); t = d['type']
    if t not in ('comptes', 'contacts', 'leads'): raise Erreur('Type non pris en charge.')
    x.exige(t, 'c'); ok = []; rej = []; noms = {normalise(c['nom']): c['id'] for c in x.liste('comptes')}
    base = {'comptes': dict(roles=['Prospect'], statut='Prospect', categorie='Standard', ice='', rc='', ville='', adresse='', tel='', email='', enseignes=[], taille='PME', resp=x.user['id'], numeroERP=None, parent=None, cree=jour(), satisfaction=None, engagement=30), 'contacts': dict(fonction='', email='', tel='', role='Exploitation', influence='Moyenne', principal=False, consent={'email': False, 'sms': False, 'portail': True}, themes=[], statut='Actif'), 'leads': dict(source='Import', aeroport='CMN', recu=jour(), statut='Nouveau', potentiel='Moyen', interactions=0, besoin='', echeance=dans(90), email='', tel='', resp=x.user['id'], motif='', campagne=None, compte=None, opp=None)}[t]
    champs = {'comptes': ['nom', 'secteur', 'ice', 'rc', 'ville', 'adresse', 'tel', 'email', 'categorie'], 'contacts': ['nom', 'compte', 'fonction', 'email', 'tel'], 'leads': ['nom', 'societe', 'activite', 'aeroport', 'email', 'tel', 'besoin']}[t]
    for i, l in enumerate(d['lignes'][:2000]):
        r = {**base, **{k: str(v).strip()[:300] for k, v in l.items() if k in champs and str(v).strip()}}; m = [k for k in REQUIS[t] if not r.get(k)]
        if t == 'contacts' and r.get('compte'): r['compte'] = noms.get(normalise(r['compte']), ''); m = m or ([] if r['compte'] else ['compte inconnu'])
        if m: rej.append({'ligne': i + 2, 'motif': 'Manquant : ' + ', '.join(m)}); continue
        if t == 'comptes' and normalise(r['nom']) in noms: rej.append({'ligne': i + 2, 'motif': 'Doublon de ' + noms[normalise(r['nom'])]}); continue
        r['id'] = x.nid({'comptes': 'C', 'contacts': 'P', 'leads': 'L'}[t])
        if t == 'comptes': noms[normalise(r['nom'])] = r['id']
        ok.append(r)
    if not d.get('blanc'):
        for r in ok: x.ecrit(t, r, 'Import')
    return {'acceptes': len(ok), 'rejets': rej, 'blanc': bool(d.get('blanc'))}

@action
def role_utilisateur(x, d):
    interne(x); x.exige('administration', 'v'); u = x.get('users', d['id'])
    if u.get('compte') or d['role'] == 'concessionnaire': raise Erreur('Rôle incompatible.')
    x.get('roles', d['role'])
    if u['id'] == x.user['id']: raise Erreur('Vous ne pouvez pas changer votre propre rôle.', 403)
    u['role'] = d['role']; x.ecrit('users', u)
@action
def traiter_anomalie(x, d):
    """Traite une anomalie de remontée : la justifier, corriger la vente, ou rejeter la remontée et demander un nouvel envoi."""
    interne(x); x.exige('declarations', 'v'); a = x.get('anomalies', d['id']); dec = d.get('decision'); motif = str(d.get('motif') or '').strip()[:400]
    if a['statut'] not in ('Ouverte', 'Rejetée'): raise Erreur('Cette anomalie est déjà traitée.')
    if dec not in ('justifier', 'corriger', 'rejeter'): raise Erreur('Décision inconnue.')
    if not motif: raise Erreur('Indiquez le motif de la décision.')
    p = x.get('pdvs', a['pdv'])
    if dec == 'corriger':
        try: ca = float(d['ca']); tk = int(d['tickets'])
        except (KeyError, TypeError, ValueError): raise Erreur('Indiquez le chiffre d’affaires et le nombre de tickets corrigés.')
        if ca < 0 or tk <= 0 or ca > 1e10: raise Erreur('Le chiffre d’affaires doit être positif et le nombre de tickets supérieur à zéro.')
        vid = f"{a['pdv']}-{a['mois']}"; v = x.get('ventes', vid, False) or a.pop('isolee', None) or {'id': vid, 'pdv': a['pdv'], 'mois': a['mois'], 'ca': 0, 'tickets': 0, 'prod': []}
        avant = {'ca': v['ca'], 'tickets': v['tickets']}; k = ca / v['ca'] if v['ca'] else 0
        v.update(ca=round(ca), tickets=tk, prod=[[l[0], l[1], round(l[2] * k)] for l in v['prod']] if k else [], correction={'par': x.user['id'], 'date': iso(), 'avant': avant, 'motif': motif, 'anomalie': a['id']})
        x.ecrit('ventes', v, 'Correction'); a['statut'] = 'Corrigée'
        x.flux('F08', f"Correction des ventes {a['mois']}, {p['enseigne']}", 'COSMOS → CRM', 'ventes', a['mois'], message='Vente corrigée après contrôle : ' + motif)
    elif dec == 'justifier': a['statut'] = 'Justifiée'
    else:
        if a['statut'] == 'Rejetée': raise Erreur('Cette remontée est déjà rejetée. Corrigez-la à réception du nouvel envoi.')
        vid = f"{a['pdv']}-{a['mois']}"; v = x.get('ventes', vid, False)
        if v:  # la donnée douteuse est mise à l'écart : elle ne sert plus aux analyses ni aux rapprochements tant qu'elle n'est pas corrigée
            a['isolee'] = v; BD.execute("DELETE FROM rec WHERE type='ventes' AND id=?", (vid,)); x.journal('ventes', vid, 'Mise à l’écart', {'anomalie': a['id'], 'ca': v['ca'], 'tickets': v['tickets']})
        a['statut'] = 'Rejetée'; x.flux('F08', f"Ventes {a['mois']}, {p['enseigne']}", 'COSMOS → CRM', 'ventes', a['mois'], erreur='Remontée rejetée au contrôle : ' + a['libelle'] + '. Nouvel envoi demandé.')
        x.tache(f"Obtenir un nouvel envoi des ventes de {p['enseigne']} ({a['mois']})", a['compte'], x.user['id'], 5, '#/pilotage/qualite', 'AN' + a['id'])
    a['decision'] = {'type': dec, 'par': x.user['id'], 'date': iso(), 'motif': motif}
    a['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': {'justifier': 'Anomalie justifiée', 'corriger': 'Vente corrigée', 'rejeter': 'Remontée rejetée, nouvel envoi demandé'}[dec] + ' : ' + motif})
    x.ecrit('anomalies', a); return {'statut': a['statut'], 'recharger': dec == 'rejeter'}
@action
def reinit_mot_de_passe(x, d):
    """L'administrateur remet un mot de passe provisoire, à changer à la première connexion. Toutes les sessions de l'utilisateur sont fermées."""
    interne(x); u = x.get('users', d['id']); x.exige('declarations' if u.get('compte') else 'administration', 'v')  # accès externes : gestionnaire du portail
    if securite.MODE != 'securise': raise Erreur('Les mots de passe ne sont gérés qu’en mode sécurisé.')
    if u['id'] == x.user['id']: raise Erreur('Changez votre propre mot de passe depuis « Mon accès ».', 403)
    mdp = securite.temporaire(); securite.definir(BD, u['id'], mdp, True); n = securite.revoquer(BD, u['id'])
    x.journal('users', u['id'], 'Mot de passe réinitialisé', {'sessions fermées': n}); return {'motDePasseProvisoire': mdp, 'identifiant': u.get('email')}
@action
def revoquer_sessions(x, d):
    """Perte ou vol d'un terminal : l'administrateur ferme toutes les sessions d'un utilisateur."""
    interne(x); x.exige('administration', 'v'); u = x.get('users', d['id']); n = securite.revoquer(BD, u['id'], sauf=x.sid if u['id'] == x.user['id'] else None)
    x.journal('users', u['id'], 'Sessions révoquées', {'nombre': n, 'motif': str(d.get('motif') or '')[:120]}); return {'fermees': n}
@action
def lire_notifications(x, d):
    for n in x.liste('notifications', lambda n: n['pour'] in (x.user['id'], x.user['role']) and not n['lu'] and (not d.get('id') or n['id'] == d['id'])): n['lu'] = True; x.ecrit('notifications', n)
@action
def reinitialiser(x, d):
    interne(x); x.exige('administration', 'v')
    if securite.MODE == 'securise': raise Erreur('La remise à zéro des données est réservée au mode démonstration.', 403)
    BD.execute('COMMIT'); init(True); BD.execute('BEGIN'); lancer_regles(Ctx(None)); return {'recharger': True}
@action
def fichier(x, d):
    if x.ext: d['compte'] = x.user['compte']; d['partage'] = True
    else: x.exige('activites', 'c')
    b = base64.b64decode(d['contenu'].split(',')[-1]); 
    if len(b) > 8_000_000: raise Erreur('Fichier limité à 8 Mo.')
    i = x.nid('DOC'); open(os.path.join(FICH, i), 'wb').write(b); ant = x.liste('documents', lambda k: k['nom'] == d['nom'] and k.get('compte') == d.get('compte') and k.get('lien') == d.get('lien', ''))
    x.ecrit('documents', {'id': i, 'nom': os.path.basename(d['nom'])[:120], 'compte': d.get('compte'), 'lien': d.get('lien', ''), 'categorie': d.get('categorie', 'Document'), 'taille': len(b), 'mime': d.get('mime', '')[:80], 'date': iso(), 'par': x.user['id'], 'version': len(ant) + 1, 'partage': bool(d.get('partage'))}); return {'id': i}
@action
def partager_document(x, d): interne(x); x.exige('activites', 'm'); k = x.get('documents', d['id']); k['partage'] = bool(d['partage']); x.ecrit('documents', k)

def xlsx(titre, lignes):
    col = lambda n: (chr(64 + n // 26) if n // 26 else '') + chr(65 + n % 26)
    def cel(r, c, v):
        p = f'{col(c)}{r}'; st = ' s="1"' if r == 1 else ''
        if isinstance(v, (int, float)) and not isinstance(v, bool): return f'<c r="{p}"{st}><v>{v}</v></c>'
        v = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', str('' if v is None else v)); return f'<c r="{p}" t="inlineStr"{st}><is><t xml:space="preserve">{escape(v)}</t></is></c>'
    rows = ''.join(f'<row r="{i}">' + ''.join(cel(i, j, v) for j, v in enumerate(l)) + '</row>' for i, l in enumerate(lignes, 1)); N = 'http://schemas.openxmlformats.org/'; X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    larg = ''.join(f'<col min="{j+1}" max="{j+1}" width="{min(48, max(10, max(len(str(l[j])) for l in lignes[:200] if j < len(l)) + 2))}" customWidth="1"/>' for j in range(len(lignes[0])))
    feuille = escape(re.sub(r'[^\w -]', ' ', titre)[:30])
    b = io.BytesIO(); z = zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED)
    z.writestr('[Content_Types].xml', X + f'<Types xmlns="{N}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
    z.writestr('_rels/.rels', X + f'<Relationships xmlns="{N}package/2006/relationships"><Relationship Id="rId1" Type="{N}officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    z.writestr('xl/workbook.xml', X + f'<workbook xmlns="{N}spreadsheetml/2006/main" xmlns:r="{N}officeDocument/2006/relationships"><sheets><sheet name="{feuille}" sheetId="1" r:id="rId1"/></sheets></workbook>')
    z.writestr('xl/_rels/workbook.xml.rels', X + f'<Relationships xmlns="{N}package/2006/relationships"><Relationship Id="rId1" Type="{N}officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="{N}officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
    z.writestr('xl/styles.xml', X + f'<styleSheet xmlns="{N}spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Arial"/></font><font><b/><sz val="11"/><name val="Arial"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf fontId="0"/><xf fontId="1" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
    z.writestr('xl/worksheets/sheet1.xml', X + f'<worksheet xmlns="{N}spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews><cols>{larg}</cols><sheetData>{rows}</sheetData></worksheet>'); z.close(); return b.getvalue()

def creer(x, t, r):
    interne(x); x.exige(t, 'c')
    if PROTEGES.get(t) == '*' or t in INTERNES or t not in OBJ or t == 'reclamations': raise Erreur('Création non autorisée par cette voie.', 403)
    for k in REQUIS.get(t, []):
        if r.get(k) in (None, '', []): raise Erreur('Champ obligatoire manquant : ' + k)
    r = dict(r); r['id'] = x.nid({'comptes': 'C', 'contacts': 'P', 'leads': 'L', 'opps': 'O', 'activites': 'A', 'offres': 'OF', 'consultations': 'K', 'espaces': 'E'}.get(t, t[:2].upper()))
    if t == 'comptes': r['numeroERP'] = None
    if t == 'opps': r.update(etape='Identification', proba=10, cree=jour(), motif='', convention=None, equipe=[r.get('resp') or x.user['id']], historique=[{'date': jour(), 'etape': 'Identification', 'par': x.user['id'], 'montant': r['montant']}])
    if t == 'offres': r.update(ref=f'DEV-{date.today().year}-{31+len(x.liste("offres")):03d}', statut='Brouillon', validations=[], relances=[], envoyee=None, versions=[{'v': 1, 'lignes': [], 'remise': 0, 'date': jour(), 'auteur': x.user['id'], 'motif': 'Version initiale'}])
    if t == 'consultations':
        if r['ouverture'] < r['limite']: raise Erreur('L’ouverture des plis doit suivre la date limite de réception.')
        e = x.get('espaces', r['espace']); r.update(ref=f'CONS-{date.today().year}-{10+len(x.liste(t)):02d}', aeroport=e['aeroport'], activite=e['activite'], etape='Réception des plis', lancement=jour(), ouverteLe=None, ouvertePar=None, decision=None, candidats=[], criteres=[{'nom': 'Offre financière', 'poids': 50}, {'nom': 'Qualité du concept', 'poids': 30}, {'nom': 'Références', 'poids': 20}])
    if t == 'conventions': n = nouvelle_convention(x, r['compte'], r['objet'], r['aeroport'], r['activite'], r.get('espace'), 0); n['debut'] = r['debut']; n['fin'] = r['fin']; n['conditions'][0]['effet'] = r['debut']; return x.ecrit(t, n)
    if t == 'campagnes': r.update(statut='Planifiée', stats=None, envois=[], resp=x.user['id'])
    if t == 'objectifs': r.update(statut='À valider', versions=[], justification='', unite='MAD', resp=x.user['id'])
    if t == 'leads' and not r.get('resp'): r['resp'] = actions_v3.resp_lead(x, r)
    r.setdefault('resp', x.user['id']); return x.ecrit(t, r)

def modifier(x, t, i, m):
    interne(x); x.exige(t, 'm'); p = PROTEGES.get(t, set())
    if p == '*' or t not in OBJ: raise Erreur('Cet enregistrement se modifie par son circuit de traitement.', 403)
    a = x.get(t, i)
    if t == 'roles' and i == 'admin': raise Erreur('Le profil administrateur ne se modifie pas.', 403)
    if t == 'params' and i != 'general': raise Erreur('Non modifiable.', 403)
    for k in m:
        if k == 'id' or (k in p and m[k] != a.get(k)): raise Erreur(f'Le champ « {k} » se modifie par une action dédiée.', 403)
    if t == 'opps' and ('etape' in m and m['etape'] != a['etape']): raise Erreur('Utilisez le changement d’étape.')
    n = {**a, **m}
    for k in REQUIS.get(t, []):
        if n.get(k) in (None, '', []): raise Erreur('Champ obligatoire manquant : ' + k)
    if t == 'opps' and n['montant'] != a['montant']: n['historique'] = a['historique'] + [{'date': jour(), 'etape': a['etape'], 'par': x.user['id'], 'montant': n['montant']}]
    if t == 'modeles' and n != a: n['version'] = a.get('version', 1) + 1
    return x.ecrit(t, n)

MIME = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.woff2': 'font/woff2', '.svg': 'image/svg+xml'}
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(s, *a): pass
    def rep(s, code, corps, mime='application/json; charset=utf-8', **h):
        s._repondu = True
        b = corps if isinstance(corps, bytes) else json.dumps(corps, ensure_ascii=False).encode()
        s.send_response(code); s.send_header('Content-Type', mime); s.send_header('Content-Length', str(len(b))); s.send_header('Cache-Control', 'no-store')
        for k, v in securite.ENTETES.items(): s.send_header(k, v)
        for k, v in h.items(): s.send_header(k.replace('_', '-'), v)
        s.end_headers(); s.wfile.write(b)
    def jeton(s): m = re.search(r'crm_session=([\w-]+)', s.headers.get('Cookie', '')); return m and m[1]
    def cookie(s, t, duree=securite.DUREE_MAX):
        return f'crm_session={t}; Path=/; HttpOnly; SameSite=Strict; Max-Age={duree}' + ('; Secure' if HTTPS or s.headers.get('X-Forwarded-Proto') == 'https' else '')
    def user(s):
        r = securite.session(BD, s.jeton()); s._sid = r[1] if r else None
        u = r and BD.execute("SELECT json FROM rec WHERE type='users' AND id=?", (r[0],)).fetchone()
        u = json.loads(u[0]) if u else None; return u if u and u['actif'] else None
    def local(s): return (s.headers.get('Host') or '').split(':')[0].lower() in HOTES
    def do_GET(s):
        if not s.local(): return s.rep(403, {'erreur': 'Hôte non autorisé'})
        p = unquote(urlparse(s.path).path)
        with VERROU:
            if p == '/api/mode': return s.rep(200, {'mode': securite.MODE, 'longueurMin': securite.LONGUEUR_MIN})
            if p == '/api/profils' and securite.MODE == 'securise': return s.rep(403, {'erreur': 'Connectez-vous avec votre identifiant.'})
            if p == '/api/profils': return s.rep(200, [dict(id=u['id'], nom=u['nom'], fonction=u['fonction'], role=u['role']) for u in Ctx(None).liste('users') if u['actif']])
            if p.startswith('/api/public/pdv/'):
                q = Ctx(None).get('pdvs', p.split('/')[-1], False)
                return s.rep(200, {'enseigne': q['enseigne'], 'aeroport': Ctx(None).get('aeroports', q['aeroport'])['nom']}) if q else s.rep(404, {'erreur': 'Point de vente inconnu'})
            for f in extensions.LECTURES_PUBLIQUES:
                s._repondu = False; r = f(p, s)
                if r is not None or s._repondu: return r
            if p.startswith('/api/') or p.startswith('/fichier/'):
                u = s.user()
                if not u: return s.rep(401, {'erreur': 'Choisissez un profil.'})
                x = Ctx(u); x.sid = s._sid
                if securite.MODE == 'securise' and securite.doit_changer(BD, u['id']):
                    return s.rep(200, {'moi': u, 'role': x.role, 'data': {}, 'mode': securite.MODE, 'doitChanger': True}) if p == '/api/etat' else s.rep(403, {'erreur': 'Changez d’abord votre mot de passe.'})
                if p == '/api/etat': return s.rep(200, {'moi': u, 'role': x.role, 'data': etat(x), 'mode': securite.MODE})
                if p == '/api/pilotage':
                    if x.ext or not x.peut('performance', 'l'): return s.rep(403, {'erreur': 'Accès refusé'})
                    return s.rep(200, tableau_pilotage(x))
                if p == '/api/sessions':
                    q = dict(k.split('=', 1) for k in urlparse(s.path).query.split('&') if '=' in k).get('user')
                    if q and q != u['id'] and not (x.peut('administration', 'v') and not x.ext): return s.rep(403, {'erreur': 'Accès refusé'})
                    return s.rep(200, securite.lister(BD, q or u['id'], s._sid))
                if p == '/api/journal':
                    if not x.peut('administration', 'l'): return s.rep(403, {'erreur': 'Accès refusé'})
                    return s.rep(200, [dict(zip(('id', 'ts', 'user', 'type', 'rid', 'op', 'detail'), r)) for r in BD.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 1500')])
                if p.startswith('/api/journal/'):
                    _, _, _, t, i = p.split('/'); r = x.get(t, i, False)
                    if x.ext or not r or not vue(x, t, r): return s.rep(403, {'erreur': 'Accès refusé'})
                    return s.rep(200, [dict(zip(('id', 'ts', 'user', 'type', 'rid', 'op', 'detail'), r)) for r in BD.execute('SELECT * FROM audit WHERE type=? AND rid=? ORDER BY id DESC', (t, i))])
                if p.startswith('/fichier/'):
                    d = x.get('documents', p.split('/')[-1], False)
                    if not d or not vue(x, 'documents', d): return s.rep(404, {'erreur': 'Document introuvable'})
                    sur = d['mime'] if d['mime'] in ('application/pdf', 'image/png', 'image/jpeg', 'image/webp') else 'application/octet-stream'
                    from urllib.parse import quote
                    return s.rep(200, open(os.path.join(FICH, d['id']), 'rb').read(), sur, Content_Disposition=("inline" if sur != 'application/octet-stream' else 'attachment') + "; filename*=UTF-8''" + quote(d['nom']))
                for f in extensions.LECTURES:
                    s._repondu = False; r = f(x, p, s)
                    if r is not None or getattr(s, '_repondu', False): return r
                return s.rep(404, {'erreur': 'Inconnu'})
        f = 'index.html' if p == '/' else 'reclamation.html' if p.startswith('/r/') else p.lstrip('/'); base = os.path.join(ICI, 'static'); c = os.path.realpath(os.path.join(base, f))
        if not c.startswith(os.path.realpath(base) + os.sep) or not os.path.isfile(c): return s.rep(404, {'erreur': 'Page introuvable'})
        s.rep(200, open(c, 'rb').read(), MIME.get(os.path.splitext(c)[1], 'application/octet-stream'))
    def do_POST(s): s.ecriture('POST')
    def do_PATCH(s): s.ecriture('PATCH')
    def ecriture(s, m):
        n = int(s.headers.get('Content-Length') or 0)
        if n > 14_000_000: s.close_connection = True; return s.rep(413, {'erreur': 'Envoi trop volumineux.'})
        corps = s.rfile.read(n)
        if not s.local() or 'json' not in (s.headers.get('Content-Type') or '') or not securite.meme_origine(s.headers.get('Origin'), s.headers.get('Host')): return s.rep(403, {'erreur': 'Requête refusée'})
        p = unquote(urlparse(s.path).path).strip('/').split('/')
        with VERROU:
            try:
                d = json.loads(corps or b'{}')
                ip = s.client_address[0]; agent = s.headers.get('User-Agent') or ''
                if p[:2] == ['api', 'connexion']:
                    if securite.MODE == 'securise':
                        if not DEBIT_CONNEXION.passe(ip): raise Erreur('Trop de tentatives. Réessayez plus tard.', 429)
                        ident = str(d.get('email') or '').strip().lower()
                        u = next((v for v in Ctx(None).liste('users') if ident and (v.get('email') or '').lower() == ident), None)
                        try: securite.verifier(BD, u['id'] if u and u['actif'] else None, str(d.get('motdepasse') or '')); actions_v3e.second_facteur(u, d)
                        except securite.Refus as r:
                            Ctx(None).journal('users', u['id'] if u else ident[:80], 'Échec de connexion', {'ip': ip, 'appareil': securite.appareil(agent)}); raise Erreur(str(r), r.code)
                    else:
                        u = Ctx(None).get('users', d['id'])
                        if not u['actif']: raise Erreur('Cet accès est suspendu.', 403)
                    t = securite.ouvrir(BD, u['id'], agent, ip); Ctx(u).journal('users', u['id'], 'Connexion', {'appareil': securite.appareil(agent)})
                    return s.rep(200, {'ok': 1, 'doitChanger': securite.MODE == 'securise' and securite.doit_changer(BD, u['id'])}, Set_Cookie=s.cookie(t))
                if p[:3] == ['api', 'public', 'reclamation']:
                    if not DEBIT_PUBLIC.passe(ip): raise Erreur('Trop de demandes depuis cet appareil. Réessayez plus tard.', 429)
                    BD.execute('BEGIN'); r = creer_recla(Ctx(None), {k: d.get(k) for k in ('pdv', 'objet', 'description', 'nom', 'email', 'ticket')} | {'categorie': 'Qualité de service', 'priorite': 'Moyenne'}, 'QR passager', True); BD.execute('COMMIT'); return s.rep(200, {'ref': r['ref']})
                if p[:2] == ['api', 'public'] and len(p) == 3 and p[2] in extensions.PUBLICS:
                    if not DEBIT_PUBLIC.passe(ip): raise Erreur('Trop de demandes depuis cet appareil. Réessayez plus tard.', 429)
                    BD.execute('BEGIN'); r = extensions.PUBLICS[p[2]](Ctx(None), d); BD.execute('COMMIT'); return s.rep(200, r)
                u = s.user()
                if not u: return s.rep(401, {'erreur': 'Choisissez un profil.'})
                x = Ctx(u); x.sid = s._sid
                if p == ['api', 'deconnexion']:
                    securite.fermer(BD, s.jeton()); x.journal('users', u['id'], 'Déconnexion', {}); return s.rep(200, {'ok': 1}, Set_Cookie=s.cookie('', 0))
                if p == ['api', 'motdepasse']:
                    if securite.MODE != 'securise': raise Erreur('Les mots de passe ne sont gérés qu’en mode sécurisé.')
                    try: securite.verifier(BD, u['id'], str(d.get('ancien') or ''))
                    except securite.Refus as r: raise Erreur('Le mot de passe actuel est incorrect.' if r.code == 401 else str(r), 403 if r.code == 401 else r.code)
                    nv = d.get('nouveau'); motif = securite.politique(nv, u.get('email'))
                    if motif: raise Erreur(motif)
                    if nv == d.get('ancien'): raise Erreur('Choisissez un mot de passe différent de l’actuel.')
                    securite.definir(BD, u['id'], nv); n = securite.revoquer(BD, u['id'], sauf=s._sid); x.journal('users', u['id'], 'Mot de passe changé', {'autres sessions fermées': n}); return s.rep(200, {'ok': 1})
                if p == ['api', 'sessions', 'revoquer']:
                    n = securite.revoquer(BD, u['id'], sid=int(d['id'])) if d.get('id') else securite.revoquer(BD, u['id'], sauf=s._sid)
                    x.journal('users', u['id'], 'Sessions révoquées', {'nombre': n}); return s.rep(200, {'ok': 1, 'fermees': n})
                if securite.MODE == 'securise' and securite.doit_changer(BD, u['id']): raise Erreur('Changez d’abord votre mot de passe.', 403)
                if p == ['api', 'export']:
                    if x.ext: raise Erreur('Export réservé aux équipes internes.', 403)
                    sec = [q for q in d['sections'] if isinstance(q, dict)][:20] if isinstance(d.get('sections'), list) else None; fmt = 'PDF' if d.get('format') == 'pdf' else 'Excel'
                    if not sec and not (isinstance(d.get('lignes'), list) and d['lignes']): raise Erreur('Rien à exporter.')
                    sec = sec or [{'titre': '', 'colonnes': d['lignes'][0], 'lignes': d['lignes'][1:]}]; prop = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else str('' if v is None else v)[:400]
                    sec = [{'titre': str(q.get('titre') or '')[:150], 'note': str(q.get('note') or '')[:200], 'colonnes': [str(c)[:60] for c in q.get('colonnes') or []], 'lignes': [[prop(v) for v in (list(r) + [''] * 60)[:len(q.get('colonnes') or [])]] for r in (q.get('lignes') or []) if isinstance(r, list)]} for q in sec]
                    refus = actions_v3e.controler_export(x, d.get('objet'), sum(len(q['lignes']) for q in sec), d['titre'], fmt)
                    if refus: raise Erreur(*refus)
                    if fmt == 'PDF': import actions_v3f; return s.rep(200, actions_v3f.pdf(str(d['titre'])[:120], str(d.get('sousTitre') or f'Situation au {date.today():%d/%m/%Y}')[:200], sec), 'application/pdf')
                    plat = sec[0]['colonnes'] and [sec[0]['colonnes']] + sec[0]['lignes'] if len(sec) == 1 else [r for q in sec for r in ([[q['titre']], q['colonnes']] + q['lignes'] + [[]])]
                    return s.rep(200, xlsx(d['titre'], plat or [['Aucune ligne']]), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                BD.execute('BEGIN'); res = None
                if p[:2] == ['api', 'action'] and p[2] in ACTIONS: res = ACTIONS[p[2]](x, d)
                elif p[:2] == ['api', 'rec'] and m == 'POST' and len(p) == 3: res = {'id': creer(x, p[2], d)['id']}
                elif p[:2] == ['api', 'rec'] and m == 'PATCH' and len(p) == 4: res = {'id': modifier(x, p[2], p[3], d)['id']}
                else: raise Erreur('Action inconnue', 404)
                BD.execute('COMMIT'); x.__dict__.pop('_p', None); x.__dict__.pop('_m', None)
                ch = {t: [q for q in (vue(x, t, r) for r in l.values()) if q] for t, l in x.change.items()}
                s.rep(200, {'ok': True, 'res': res, 'change': ch})
            except Erreur as e:
                if BD.in_transaction: BD.execute('ROLLBACK')
                s.rep(e.code, {'erreur': str(e)})
            except (KeyError, ValueError, TypeError, IndexError) as e:
                if BD.in_transaction: BD.execute('ROLLBACK')
                if os.environ.get('CRM_DEBUG'): import traceback; traceback.print_exc()
                s.rep(400, {'erreur': 'Données incomplètes ou invalides.'})

import extensions
extensions.installer(sys.modules[__name__])
import actions_v3, actions_v3e

class Serveur(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = os.name != 'nt'
def _err(s, *a):
    if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionError)): socketserver.BaseServer.handle_error(s, *a)
Serveur.handle_error = _err

if __name__ == '__main__':
    if sys.version_info < (3, 9): sys.exit('Python 3.9 ou plus récent est nécessaire.')
    if securite.MODE == 'demo' and ECOUTE not in ('127.0.0.1', 'localhost'): sys.exit('Le mode démonstration n’écoute que sur cet ordinateur. Ajoutez --securise pour ouvrir l’accès au réseau.')
    init('--reset' in sys.argv); BD.execute('BEGIN'); lancer_regles(Ctx(None)); BD.execute('COMMIT')
    if securite.MODE == 'securise':
        nouveaux = securite.provisionner(BD, Ctx(None).liste('users'), os.environ.get('CRM_MDP_INITIAL'))
        if nouveaux:
            f = os.path.join(DATA, 'mots_de_passe_initiaux.txt'); noms = {u['id']: u for u in Ctx(None).liste('users')}
            with open(f, 'w', encoding='utf-8') as o: o.write('Mots de passe provisoires, à changer à la première connexion. Supprimez ce fichier après distribution.\n' + ''.join(f"{noms[i].get('email') or i};{m}\n" for i, m in nouveaux.items()))
            try: os.chmod(f, 0o600)
            except OSError: pass
            print(f'  {len(nouveaux)} mot(s) de passe provisoire(s) écrit(s) dans {f}')
    for p in range(PORT, PORT + 20):
        try: srv = Serveur((ECOUTE, p), H); break
        except OSError: continue
    else: sys.exit('Aucun port libre.')
    print(f'\n  CRM, maquette fonctionnelle\n  Mode : {"sécurisé (identifiant et mot de passe)" if securite.MODE == "securise" else "démonstration (choix d’un profil)"}\n  Ouvrir : http://localhost:{p}\n  Arrêter : Ctrl + C\n', flush=True)
    if '--sans-navigateur' not in sys.argv: threading.Timer(.8, lambda: webbrowser.open(f'http://localhost:{p}')).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: print('\n  Serveur arrêté.')
