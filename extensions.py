"""Version 3 : paramétrage maîtrisé, collaboration, portefeuille, qualité des données, messagerie, automatismes.

Ce module s'installe dans le serveur (`installer`) : il ajoute des types d'enregistrement, des actions métier,
des contrôles avant écriture et des déclencheurs après écriture. Les calculs sont dans `calculs.py`.
"""
import copy, json, re, secrets
from datetime import date, datetime, timedelta
import calculs

S = None            # module serveur, renseigné par installer()
AVANT = {}          # type -> [fonction(x, ancien, nouveau)] : contrôle ou complète avant l'écriture
APRES = {}          # type -> [fonction(x, ancien, nouveau)] : déclenche après l'écriture
LECTURES = []       # fonctions (x, chemin, requête) -> réponse ou None, pour les GET ajoutés
LECTURES_PUBLIQUES = []  # fonctions (chemin, requête) -> réponse ou None, sans session : référentiels des formulaires publics
ESSAIS = {}         # clé de paramétrage -> fonction(x, valeur, controle, impact) : essai à blanc d'un changement
PUBLICS = {}        # nom -> fonction(x, corps) : dépôts publics sans session (formulaire web), limités en débit


def avant(*types):
    def deco(f):
        for t in types: AVANT.setdefault(t, []).append(f)
        return f
    return deco


def apres(*types):
    def deco(f):
        for t in types: APRES.setdefault(t, []).append(f)
        return f
    return deco


def action(f): S.ACTIONS[f.__name__] = f; return f
def iso(): return datetime.now().isoformat(timespec='minutes')
def jour(): return date.today().isoformat()
def dans(n): return (date.today() + timedelta(days=n)).isoformat()
def E(m, code=400): return S.Erreur(m, code)
def cfg(x, cle): return (x.get('config', cle, False) or {'v': copy.deepcopy(CONFIG[cle][1])})['v']
def nom_user(x, i): u = x.get('users', i, False) if i else None; return u['nom'] if u else (i or '')


# ------------------------------------------------------------------ paramétrage par défaut
# clé -> (libellé, valeur par défaut, contrôle de forme)
def _liste(v): return isinstance(v, list)
def _dico(v): return isinstance(v, dict)
CONFIG = {
 'listes': ('Listes de valeurs', {
    'categoriesCompte': ['Stratégique', 'Standard', 'Partenaire', 'À développer'], 'tailles': ['Grande entreprise', 'PME', 'TPE'],
    'typesConcessionnaire': ['Opérateur international', 'Opérateur national', 'Franchisé', 'Artisan local'],
    'importances': ['Clé', 'Important', 'Courant'], 'categoriesDemande': ['Exploitation', 'Convention', 'Facturation', 'Prestations', 'Qualité de service', 'Demande d’information'],
    'motifsReport': ['Indisponibilité du client', 'Indisponibilité interne', 'Dossier incomplet', 'Priorité revue'], 'typesVisite': ['Visite de courtoisie', 'Revue de performance', 'Visite de contrôle', 'Négociation'],
    'themes': ['Conventions', 'Événements', 'Facturation', 'Offres d’espaces', 'Résultats commerciaux'], 'sourcesLead': ['Salon', 'Site web', 'Recommandation', 'Campagne', 'Appel entrant', 'Formulaire web'],
    'naturesLien': ['Enseigne exploitée par', 'Franchisé de', 'Partenaire de', 'Sous-traitant de', 'Payeur pour'], 'rolesCompte': ['Prospect', 'Concessionnaire', 'Client contractant', 'Client facturé', 'Payeur', 'Bénéficiaire', 'Partenaire']}, _dico),
 'champs': ('Champs supplémentaires', [
    {'objet': 'comptes', 'cle': 'segmentVoyageur', 'libelle': 'Clientèle visée', 'type': 'liste', 'options': ['Affaires', 'Loisirs', 'Famille', 'Transit'], 'requis': False},
    {'objet': 'opps', 'cle': 'concurrents', 'libelle': 'Concurrents identifiés', 'type': 'texte', 'requis': False}], _liste),
 'doublons': ('Critères de détection des doublons', {'comptes': ['nom', 'ice', 'tel', 'email'], 'contacts': ['nom', 'email', 'tel'], 'seuilComptes': 1, 'seuilContacts': 1}, _dico),
 'completude': ('Champs attendus', {'comptes': ['ice', 'rc', 'adresse', 'ville', 'email', 'tel', 'resp'], 'contacts': ['email', 'fonction', 'role']}, _dico),
 'affectation': ('Règles d’affectation', {
    'comptes': [{'si': {'aeroport': 'TNG'}, 'resp': 'u7'}, {'si': {'aeroport': 'FEZ'}, 'resp': 'u7'}, {'si': {'aeroport': 'NDR'}, 'resp': 'u7'}, {'si': {'aeroport': 'OUD'}, 'resp': 'u7'}], 'defautComptes': 'u1',
    'leads': [{'si': {'aeroport': 'TNG'}, 'resp': 'u7'}, {'si': {'aeroport': 'FEZ'}, 'resp': 'u7'}, {'si': {'activite': 'Duty free'}, 'resp': 'u1'}], 'defautLeads': 'u1', 'escaladeLeads': 5,
    'reclamations': [{'si': {'categorie': 'Facturation'}, 'resp': 'u3'}, {'si': {'aeroport': 'TNG'}, 'resp': 'u7'}, {'si': {'aeroport': 'FEZ'}, 'resp': 'u7'}, {'si': {'aeroport': 'NDR'}, 'resp': 'u7'}, {'si': {'aeroport': 'OUD'}, 'resp': 'u7'}], 'defautReclamations': 'u1'}, _dico),
 'scoring': ('Barème de score des leads', {'potentiel': {'Fort': 40, 'Moyen': 22, 'Faible': 6}, 'source': {'Recommandation': 15, 'Salon': 12, 'Formulaire web': 8, 'Site web': 8, '*': 5}, 'parInteraction': 6, 'interactionsMax': 18, 'echeanceProche': 12, 'coordonnees': 8, 'besoin': 7, 'seuilHaut': 70, 'seuilMoyen': 40}, _dico),
 'sla': ('Délais de service', [{'categorie': 'Facturation', 'priorite': 'Haute', 'aeroport': '', 'reponse': 2, 'resolution': 24}, {'categorie': 'Qualité de service', 'priorite': '', 'aeroport': 'CMN', 'reponse': 4, 'resolution': 72}], _liste),
 'strategique': ('Critères des comptes stratégiques', {'caMin': 60000000, 'aeroportsMin': 2, 'potentiel': True}, _dico),
 'engagement': ('Indice d’engagement', {'poids': {'interactions': 30, 'reponses': 15, 'evenements': 15, 'portail': 25, 'reclamations': 15}, 'objectif': 70, 'fenetre': 180}, _dico),
 'risque': ('Alertes de rétention', {'baisseCA': 8, 'retards': 2, 'reclamations': 2, 'satisfaction': 60, 'echeance': 180, 'engagement': 45, 'seuilEleve': 4}, _dico),
 'conservation': ('Durées de conservation (mois)', {'notifications': 12, 'messages': 36, 'courriels': 36, 'leadsPerdus': 24, 'passagers': 12, 'journal': 120}, _dico),
 'vue360': ('Onglets de la fiche compte par profil', {'portail': ['synthese', 'contacts', 'implantations', 'contrats', 'ventes', 'demandes', 'documents', 'echanges'], 'marketing': ['synthese', 'contacts', 'organisation', 'historique', 'echanges', 'engagement', 'documents']}, _dico),
}


# ------------------------------------------------------------------ installation
NOUVEAUX = {'config': 'administration', 'changements': 'administration', 'automatismes': 'administration', 'commentaires': 'activites', 'risques': 'performance', 'engagements': 'performance',
            'courriels': 'activites', 'qualite': 'comptes', 'prefs': 'activites', 'vues': 'activites'}


def installer(serveur):
    global S
    S = serveur
    S.PROTEGES['comptes'] = set(S.PROTEGES['comptes']) | {'evolutions', 'historiqueStatut'}
    S.PROTEGES['activites'] = {'versions', 'reports'}; S.PROTEGES['plans'] = {'versions'}; S.PROTEGES['contacts'] = {'fusionDe'}
    import actions_v3, actions_v3b, actions_v3c, actions_v3d, actions_v3e, actions_v3f, actions_v3g  # noqa: F401  (enregistrent les actions métier et complètent NOUVEAUX et CONFIG)
    actions_v3b.installer(); actions_v3c.installer(); actions_v3d.installer()
    S.OBJ.update(NOUVEAUX)
    for t in NOUVEAUX: S.PROTEGES[t] = '*'
    S.PROTEGES['opps'] = {'revisions'}; S.PROTEGES['leads'] = {'parcours', 'affectations', 'escalade'}; S.PROTEGES['offres'] = set(S.PROTEGES['offres']) | {'erp', 'cycle'}
    S.PROTEGES['consultations'] = set(S.PROTEGES['consultations']) | {'interesses', 'questions', 'suites'}; S.PROTEGES['objectifs'] = set(S.PROTEGES['objectifs']) | {'evaluations'}
    S.PROTEGES['campagnes'] = set(S.PROTEGES['campagnes']) | {'etapes', 'retours', 'decisions', 'redacteur'}; S.PROTEGES['segments'] = {'membres', 'executions', 'fige'}; S.PROTEGES['revues'] = {'kpi'}; S.PROTEGES['recos'] = {'cle', 'origine'}
    S.PROTEGES['conventions'] = set(S.PROTEGES['conventions']) | {'signature', 'modalites', 'edlHistorique', 'exploitation', 'modele'}
    _envelopper()


def _envelopper():
    ecrit0, vue0, init0, journal0 = S.Ctx.ecrit, S.vue, S.init, S.Ctx.journal

    def ecrit(x, t, r, op=None):
        a = x.get(t, r['id'], False)
        for f in AVANT.get(t, []): f(x, a, r)
        r = ecrit0(x, t, r, op)
        if not getattr(x, '_auto', False):
            for f in APRES.get(t, []): f(x, a, r)
            for f in APRES.get('*', []): f(x, a, r, t)
        return r

    def vue(x, t, r):
        if x.ext and t == 'ecarts':   # le concessionnaire suit l'instruction de son dossier, sans le montant de l'écart ni les vérifications internes
            return {'id': r['id'], 'declaration': r['declaration'], 'compte': r['compte'], 'pdv': r['pdv'], 'mois': r['mois'], 'statut': r['statut'], 'correction': r.get('correction'), 'fil': [f for f in r.get('fil', []) if f.get('nature') and f['nature'] != 'Vérification']} if r['compte'] == x.user['compte'] else None
        if t in NOUVEAUX:
            if x.ext: return vue_externe(x, t, r)
            if t == 'config': return r
            if t in ('prefs', 'vues'): return r if r.get('user') == x.user['id'] or r.get('partage') else None
            if t == 'commentaires': return r if x.peut(r['type'], 'l') else None
            if t == 'courriels' and r.get('prive') and r.get('resp') != x.user['id']: return None
        return vue0(x, t, r)

    def init(force=False):
        init0(force); S.BD.execute('BEGIN'); migrer(); semer(S.Ctx(None)); S.BD.execute('COMMIT')

    def journal(x, t, i, op, detail):
        ts = datetime.now().isoformat(timespec='seconds'); u = x.user['id'] if x.user else 'système'; d = json.dumps(detail, ensure_ascii=False)
        p = S.BD.execute('SELECT sceau FROM audit ORDER BY id DESC LIMIT 1').fetchone()
        S.BD.execute('INSERT INTO audit(ts,user,type,rid,op,detail,sceau) VALUES(?,?,?,?,?,?,?)', (ts, u, t, i, op, d, calculs.empreinte((p and p[0]) or '', (ts, u, t, i, op, d))))

    S.Ctx.ecrit, S.vue, S.init, S.Ctx.journal = ecrit, vue, init, journal
    import actions_v3e, actions_v3f; actions_v3f.installer(); actions_v3e.installer()      # en dernier : ses filtres de vue et de droits s'appliquent par-dessus tous les autres


def vue_externe(x, t, r):
    """Ce qu'un utilisateur du portail voit des nouveaux types : presque rien."""
    if t == 'prefs': return r if r.get('user') == x.user['id'] else None
    if t == 'visites': return {k: r[k] for k in ('id', 'pdv', 'date', 'statut', 'type')} if r['compte'] == x.user['compte'] and r['statut'] == 'Planifiée' else None
    if t == 'config' and r['id'] == 'listes': return {'id': 'listes', 'v': {k: r['v'].get(k, []) for k in ('categoriesDemande', 'themes')}}
    return None


def migrer():
    """Ajoute la colonne de scellement du journal et scelle les lignes qui ne le sont pas encore."""
    if 'sceau' not in [c[1] for c in S.BD.execute('PRAGMA table_info(audit)')]: S.BD.execute('ALTER TABLE audit ADD COLUMN sceau TEXT')
    p = ''
    for r in S.BD.execute('SELECT id,ts,user,type,rid,op,detail,sceau FROM audit ORDER BY id').fetchall():
        if not r[7]: p = calculs.empreinte(p, r[1:7]); S.BD.execute('UPDATE audit SET sceau=? WHERE id=?', (p, r[0]))
        else: p = r[7]


def verifier_journal():
    """Recalcule la chaîne d'empreintes : renvoie la première ligne altérée, s'il y en a une."""
    p = ''; n = 0
    for r in S.BD.execute('SELECT id,ts,user,type,rid,op,detail,sceau FROM audit ORDER BY id'):
        n += 1
        if calculs.empreinte(p, r[1:7]) != r[7]: return {'lignes': n, 'intact': False, 'rupture': {'id': r[0], 'date': r[1]}}
        p = r[7]
    return {'lignes': n, 'intact': True, 'rupture': None, 'sceau': p[:16]}


def pose(x, t, r):
    """Écriture directe, sans journal ni déclencheur : réservée au jeu de données initial."""
    S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', (t, r['id'], json.dumps(r, ensure_ascii=False)))


def semer(x):
    """Complète le jeu de données d'origine avec ce que la version 3 attend. Sans effet si c'est déjà fait."""
    if x.get('config', 'listes', False): return
    for k, (_, v, _) in CONFIG.items(): pose(x, 'config', {'id': k, 'v': copy.deepcopy(v)})
    import semis_v3
    semis_v3.semer(x, pose)


# ------------------------------------------------------------------ automatismes
def gabarit(texte, r, x):
    c = x.get('comptes', r.get('compte'), False) if r.get('compte') else None
    v = {**{k: w for k, w in r.items() if isinstance(w, (str, int, float))}, 'compte': c['nom'] if c else r.get('nom', ''), 'reference': r.get('ref') or r.get('nom') or r['id']}
    return re.sub(r'\{(\w+)\}', lambda m: str(v.get(m[1], '')), texte)


def destinataire(x, a, t, r):
    d = a.get('dest') or 'responsable'
    if d.startswith('user:'): return d[5:]
    if d.startswith('role:'): return d[5:]
    c = x.get('comptes', r.get('compte'), False) if t != 'comptes' and r.get('compte') else None
    return r.get('resp') or (c or {}).get('resp') or 'directeur'


LIENS = {'comptes': '#/comptes/', 'opps': '#/opps/', 'leads': '#/leads/', 'offres': '#/offres/', 'conventions': '#/conventions/', 'reclamations': '#/reclamations/', 'activites': '#/activites/', 'consultations': '#/consultations/', 'campagnes': '#/campagnes/', 'plans': '#/comptes/'}


def declencher(x, a, t, r, cle=None):
    """Exécute l'action d'un automatisme sur un enregistrement. Renvoie True si quelque chose a été créé."""
    x._auto = True
    try:
        qui = destinataire(x, a, t, r); texte = gabarit(a.get('texte') or a['nom'], r, x); lien = LIENS.get(t, '#/') + (r.get('compte', '') if t == 'plans' else r['id']); k = cle and f'AU{a["id"]}{r["id"]}{cle}'
        cid = r['id'] if t == 'comptes' else r.get('compte')
        if a['action'] == 'tache':
            resp = qui if x.get('users', qui, False) else next((u['id'] for u in x.liste('users') if u['role'] == qui and u['actif']), 'u2')
            ok = x.tache(texte, cid, resp, int(a.get('delai') or 1), lien, k, a.get('priorite') or 'Haute')
        elif a['action'] == 'message':
            ok = bool(cid) and (not k or not x.get('notifications', 'N-' + re.sub(r'\W+', '_', k), False))
            if ok: x.message(a.get('modele') or 'M2', cid, {'reference': r.get('ref', ''), 'objet': texte, 'periode': r.get('mois', '')}, lien); x.notifie(qui, texte + ' (message envoyé)', lien, 'info', k)
        elif a['action'] == 'statut' and a.get('valeur') and r.get('statut') != a['valeur'] and t in ('leads', 'activites', 'campagnes'):
            r['statut'] = a['valeur']; x.ecrit(t, r); ok = True
        else: ok = x.notifie(qui, texte, lien, a.get('niveau') or 'alerte', k)
        if ok:
            a['declenchements'] = a.get('declenchements', 0) + 1; a['dernier'] = iso(); a.setdefault('journal', []).insert(0, {'date': iso(), 'objet': r.get('ref') or r.get('nom') or r['id'], 'lien': lien}); a['journal'] = a['journal'][:30]
            S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('automatismes', a['id'], json.dumps(a, ensure_ascii=False))); x.change.setdefault('automatismes', {})[a['id']] = a
        return bool(ok)
    finally: x._auto = False


def condition(a, r):
    return all(str(r.get(k) if r.get(k) is not None else '') == str(v) for k, v in (a.get('si') or {}).items())


def sur_ecriture(x, ancien, r, t):
    """Automatismes déclenchés par une création ou un changement de statut."""
    for a in x.liste('automatismes', lambda a: a['actif'] and a['objet'] == t and a['quand'] in ('creation', 'statut')):
        if a['quand'] == 'creation' and ancien is None and condition(a, r): declencher(x, a, t, r)
        if a['quand'] == 'statut' and ancien is not None:
            ch = a.get('champ') or 'statut'
            if ancien.get(ch) != r.get(ch) and (not a.get('vers') or str(r.get(ch)) == a['vers']) and (not a.get('de') or str(ancien.get(ch)) == a['de']) and condition(a, r): declencher(x, a, t, r)


def sur_echeance(x):
    """Automatismes à échéance : n jours avant (ou après, si négatif) une date de l'enregistrement."""
    n = 0
    for a in x.liste('automatismes', lambda a: a['actif'] and a['quand'] == 'echeance'):
        ch = a.get('champ') or 'fin'; lim = dans(int(a.get('jours') or 0))
        for r in x.liste(a['objet']):
            d = str(r.get(ch) or '')[:10]
            if d and d <= lim and (int(a.get('jours') or 0) < 0 or d >= dans(-365)) and condition(a, r): n += declencher(x, a, a['objet'], r, d)
    return n


APRES['*'] = [sur_ecriture]
