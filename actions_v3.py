"""Actions métier et contrôles de la version 3 (relation, portefeuille, collaboration, paramétrage)."""
import copy, json, re, secrets
from datetime import date, datetime, timedelta
import calculs, extensions as X
from extensions import action, avant, apres, cfg, iso, jour, dans, E, S


def interne(x):
    if x.ext: raise E('Action réservée aux équipes internes.', 403)


def texte(v, n=4000, oblig=None):
    v = str(v or '').strip()[:n]
    if oblig and not v: raise E(oblig)
    return v


def ok_date(v, nom='date'):
    try: date.fromisoformat(str(v)[:10]); return str(v)
    except ValueError: raise E(f'La {nom} n’est pas valide.')


# ================================================================== paramétrage maîtrisé (16.10)
@action
def proposer_config(x, d):
    """Toute modification de paramétrage est d'abord une proposition : rien ne change avant le déploiement."""
    interne(x); x.exige('administration', 'm'); k = d['cle']
    if k not in X.CONFIG: raise E('Paramètre inconnu.')
    v = d['valeur']
    if not X.CONFIG[k][2](v): raise E('La forme de ce paramètre n’est pas valide.')
    c = {'id': x.nid('CH'), 'cle': k, 'libelle': X.CONFIG[k][0], 'avant': cfg(x, k), 'apres': v, 'motif': texte(d.get('motif'), 400, 'Indiquez le motif du changement.'), 'statut': 'Proposé', 'auteur': x.user['id'], 'cree': iso(), 'test': None, 'validation': None, 'deploye': None, 'fil': []}
    if json.dumps(c['avant'], sort_keys=True) == json.dumps(v, sort_keys=True): raise E('Aucune différence avec le paramétrage en service.')
    x.ecrit('changements', c); x.notifie('directeur', f'Changement de paramétrage à valider : {c["libelle"]}', '#/parametrage/changements', 'action'); return {'id': c['id']}


def essai(x, c):
    """Essai à blanc : mesure ce que le changement ferait, sans rien écrire."""
    k, v = c['cle'], c['apres']; r = {'controles': [], 'impact': []}
    def ctl(ok, t): r['controles'].append({'ok': bool(ok), 'texte': t})
    users = {u['id'] for u in x.liste('users') if u['actif'] and not u.get('compte')}
    if k == 'listes':
        ctl(all(isinstance(l, list) and all(isinstance(i, str) and i.strip() for i in l) for l in v.values()), 'Chaque liste contient des libellés non vides')
        ctl(all(len(set(l)) == len(l) for l in v.values()), 'Aucun libellé en double')
        for cle, champ, t in (('categoriesCompte', 'categorie', 'comptes'), ('tailles', 'taille', 'comptes'), ('categoriesDemande', 'categorie', 'reclamations')):
            n = sum(1 for q in x.liste(t) if q.get(champ) and q[champ] not in v.get(cle, []))
            r['impact'].append(f'{n} enregistrement(s) de « {t} » portent une valeur absente de la liste « {cle} »'); ctl(n == 0, f'Aucune valeur orpheline dans « {cle} »')
    elif k == 'champs':
        ctl(all(re.match(r'^[a-z][A-Za-z0-9]{1,30}$', str(f.get('cle', ''))) and f.get('libelle') and f.get('objet') in ('comptes', 'contacts', 'leads', 'opps', 'conventions', 'reclamations') and f.get('type') in ('texte', 'nombre', 'date', 'liste', 'case') for f in v), 'Chaque champ a une clé, un libellé, un objet et un type reconnus')
        ctl(len({(f['objet'], f['cle']) for f in v}) == len(v), 'Aucune clé en double pour un même objet'); ctl(all(f['type'] != 'liste' or f.get('options') for f in v), 'Chaque liste a ses options')
        for f in v:
            if f.get('requis'): r['impact'].append(f'{sum(1 for q in x.liste(f["objet"]) if not (q.get("perso") or {}).get(f["cle"]))} fiche(s) « {f["objet"]} » devront renseigner « {f["libelle"]} » à leur prochaine modification')
    elif k == 'affectation':
        ctl(all(q.get('resp') in users for o in ('comptes', 'leads', 'reclamations') for q in v.get(o, [])), 'Chaque règle désigne un utilisateur interne actif')
        ctl(all(v.get(q) in users for q in ('defautComptes', 'defautLeads', 'defautReclamations')), 'Un responsable par défaut est désigné pour chaque objet')
        if r['controles'][0]['ok'] and r['controles'][1]['ok']: r['impact'].append(f'{len(plan_affectation(x, "comptes", v))} compte(s) changeraient de responsable si les règles étaient appliquées')
    elif k == 'scoring':
        ctl(all(isinstance(v.get(q), (int, float)) for q in ('parInteraction', 'interactionsMax', 'echeanceProche', 'coordonnees', 'besoin', 'seuilHaut', 'seuilMoyen')), 'Tous les points sont des nombres'); ctl(v.get('seuilHaut', 0) > v.get('seuilMoyen', 0), 'Le seuil haut dépasse le seuil moyen')
        if all(q['ok'] for q in r['controles']):
            av = cfg(x, 'scoring'); ch = sum(1 for l in x.liste('leads') if calculs.score_lead(l, av)['priorite'] != calculs.score_lead(l, v)['priorite']); r['impact'].append(f'{ch} lead(s) changeraient de priorité')
    elif k == 'sla':
        ctl(all(isinstance(q.get('reponse'), (int, float)) and isinstance(q.get('resolution'), (int, float)) and 0 < q['reponse'] <= q['resolution'] for q in v), 'Le délai de réponse est positif et ne dépasse pas le délai de résolution')
        r['impact'].append('Les nouveaux délais s’appliquent aux demandes créées après le déploiement ; les demandes en cours gardent les leurs')
    elif k in ('engagement', 'risque', 'strategique', 'conservation', 'doublons', 'completude', 'vue360'):
        ref = X.CONFIG[k][1]; ctl(set(ref) <= set(v), 'Tous les réglages attendus sont présents')
        if k == 'engagement': ctl(sum(float(p) for p in v.get('poids', {}).values()) > 0, 'La somme des poids est positive')
        if k == 'risque' and set(ref) <= set(v): r['impact'].append(f'{sum(1 for q in diagnostic_risques(x, v) if q["niveau"] == "Élevé")} compte(s) seraient classés en risque élevé')
        if k == 'strategique' and set(ref) <= set(v): r['impact'].append(f'{len([q for q in candidats_strategiques(x, v) if q["propose"]])} compte(s) rempliraient les critères')
        if k == 'conservation': ctl(all(isinstance(q, (int, float)) and q >= 6 for q in v.values()), 'Aucune durée inférieure à six mois'); r['impact'].append(f'{sum(q["nombre"] for q in a_purger(x, v))} enregistrement(s) dépasseraient leur durée de conservation')
    if k in X.ESSAIS: X.ESSAIS[k](x, v, ctl, r['impact'])
    if not r['controles']: ctl(X.CONFIG[k][2](v), 'La forme du paramètre est valide')
    r['reussi'] = all(q['ok'] for q in r['controles']); return r


@action
def tester_changement(x, d):
    interne(x); x.exige('administration', 'm'); c = x.get('changements', d['id'])
    if c['statut'] not in ('Proposé', 'Testé', 'Test en échec'): raise E('Ce changement n’est plus à l’essai.')
    c['test'] = {**essai(x, c), 'date': iso(), 'par': x.user['id']}; c['statut'] = 'Testé' if c['test']['reussi'] else 'Test en échec'; x.ecrit('changements', c); return c['test']


@action
def valider_changement(x, d):
    interne(x); c = x.get('changements', d['id'])
    if x.user['role'] not in ('admin', 'directeur'): raise E('La validation revient au directeur commercial ou à un administrateur.', 403)
    if c['auteur'] == x.user['id']: raise E('Un changement ne peut pas être validé par son auteur.', 403)
    if c['statut'] != 'Testé': raise E('Le changement doit d’abord réussir son essai.')
    if d.get('avis') == 'Rejeté': c['statut'] = 'Rejeté'
    else: c['statut'] = 'Validé'
    c['validation'] = {'par': x.user['id'], 'date': iso(), 'avis': c['statut'], 'commentaire': texte(d.get('commentaire'), 400)}; x.ecrit('changements', c); x.notifie(c['auteur'], f'Changement « {c["libelle"]} » {c["statut"].lower()}', '#/parametrage/changements', 'info')


@action
def deployer_changement(x, d):
    interne(x); x.exige('administration', 'v'); c = x.get('changements', d['id'])
    if c['statut'] != 'Validé': raise E('Seul un changement validé peut être déployé.')
    actuel = cfg(x, c['cle'])
    if json.dumps(actuel, sort_keys=True) != json.dumps(c['avant'], sort_keys=True): raise E('Le paramétrage en service a changé depuis cette proposition. Refaites-la à partir de l’état actuel.')
    x.ecrit('config', {'id': c['cle'], 'v': c['apres']}); c['statut'] = 'Déployé'; c['deploye'] = {'par': x.user['id'], 'date': iso()}; x.ecrit('changements', c)


@action
def annuler_changement(x, d):
    """Retour arrière d'un changement déployé, ou abandon d'une proposition."""
    interne(x); x.exige('administration', 'v'); c = x.get('changements', d['id'])
    if c['statut'] == 'Déployé':
        if json.dumps(cfg(x, c['cle']), sort_keys=True) != json.dumps(c['apres'], sort_keys=True): raise E('Un changement plus récent a été déployé sur ce paramètre : annulez d’abord celui-là.')
        x.ecrit('config', {'id': c['cle'], 'v': c['avant']}); c['statut'] = 'Annulé'
    elif c['statut'] in ('Proposé', 'Testé', 'Test en échec', 'Validé'): c['statut'] = 'Abandonné'
    else: raise E('Ce changement est déjà clos.')
    c['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': texte(d.get('motif'), 400, 'Indiquez le motif.')}); x.ecrit('changements', c)


# ================================================================== champs supplémentaires
def controle_perso(x, t, r):
    champs = [f for f in cfg(x, 'champs') if f['objet'] == t]
    if not champs and not r.get('perso'): return
    p = r.get('perso') or {}; connus = {f['cle']: f for f in champs}
    for k, v in list(p.items()):
        f = connus.get(k)
        if not f: continue                                   # champ retiré du paramétrage : la valeur est conservée
        if f['type'] == 'liste' and v not in ('', None) and v not in f.get('options', []): raise E(f'« {f["libelle"]} » : valeur hors liste.')
        if f['type'] == 'nombre' and v not in ('', None) and not isinstance(v, (int, float)): raise E(f'« {f["libelle"]} » attend un nombre.')
    for f in champs:
        if f.get('requis') and p.get(f['cle']) in (None, ''): raise E(f'Renseignez « {f["libelle"]} ».')


for _t in ('comptes', 'contacts', 'leads', 'opps', 'conventions', 'reclamations'):
    avant(_t)(lambda x, a, r, _t=_t: controle_perso(x, _t, r) if (a is None or a.get('perso') != r.get('perso')) else None)


# ================================================================== comptes : rôles datés, classes, structure
SUIVIS = {'nom': 'Dénomination', 'parent': 'Rattachement', 'resp': 'Responsable', 'statut': 'Statut', 'categorie': 'Catégorie', 'taille': 'Taille', 'secteur': 'Activité'}


@avant('comptes')
def compte_avant(x, a, r):
    L = cfg(x, 'listes'); T = jour(); motif = texte(r.pop('_motif', ''), 300)
    if r.get('rolesDates') is not None:
        for q in r['rolesDates']:
            if q.get('role') not in L['rolesCompte']: raise E('Rôle de compte inconnu : ' + str(q.get('role')))
            for k in ('debut', 'fin'):
                if q.get(k): ok_date(q[k], 'date de validité')
            if q.get('debut') and q.get('fin') and q['fin'] < q['debut']: raise E(f'Rôle « {q["role"]} » : la fin précède le début.')
        r['roles'] = list(dict.fromkeys(q['role'] for q in r['rolesDates'] if (not q.get('debut') or q['debut'] <= T) and (not q.get('fin') or q['fin'] >= T)))
    for axe, vals in (r.get('classes') or {}).items():
        ref = L.get(axe)
        if ref is None or any(v not in ref for v in vals): raise E('Classification hors référentiel : ' + axe)
    for l in r.get('liens') or []:
        if l.get('nature') not in L['naturesLien'] or not x.get('comptes', l.get('compte'), False) or l['compte'] == r['id']: raise E('Lien entre organisations non valide.')
    p = r.get('parent'); vus = {r['id']}
    while p:
        if p in vus: raise E('Ce rattachement créerait une boucle dans la hiérarchie.')
        vus.add(p); q = x.get('comptes', p, False)
        if not q: raise E('Société mère introuvable.')
        p = q.get('parent')
    if a is None: return
    for k, lib in SUIVIS.items():
        if a.get(k) != r.get(k):
            r.setdefault('evolutions', []).append({'date': iso(), 'champ': lib, 'avant': a.get(k), 'apres': r.get(k), 'par': x.user['id'] if x.user else 'système', 'motif': motif})
            if k == 'nom' and a.get('nom'): r['anciensNoms'] = list(dict.fromkeys((r.get('anciensNoms') or []) + [a['nom']]))


@avant('contacts')
def contact_avant(x, a, r):
    ra = r.get('rattachements')
    if ra is None: return
    for q in ra:
        if not x.get('comptes', q.get('compte'), False): raise E('Rattachement : compte introuvable.')
        if q['compte'] == r.get('compte'): raise E('Le compte principal du contact ne se répète pas dans ses autres rattachements.')
        if q.get('debut') and q.get('fin') and q['fin'] < q['debut']: raise E('Rattachement : la fin précède le début.')
    if len({q['compte'] for q in ra}) != len(ra): raise E('Un même compte figure deux fois dans les rattachements.')


@action
def doublons_contacts(x, d):
    interne(x); x.exige('comptes', 'l'); k = cfg(x, 'doublons')
    return calculs.doublons([p for p in x.liste('contacts') if p.get('statut', 'Actif') != 'Fusionné'], k['contacts'], k.get('seuilContacts', 1))


@action
def doublons_comptes(x, d):
    interne(x); x.exige('comptes', 'l'); k = cfg(x, 'doublons'); cs = [c for c in x.liste('comptes') if c['statut'] != 'Fusionné']
    l = calculs.doublons(cs, k['comptes'], k.get('seuilComptes', 1)); vus = {(p['a'], p['b']) for p in l}
    if 'nom' in k['comptes'] and k.get('seuilComptes', 1) <= 1:      # raisons sociales contenues l'une dans l'autre
        n = {c['id']: calculs.norme(c['nom']) for c in cs}; ids = sorted(n)
        l += [{'a': a, 'b': b, 'criteres': ['nom proche']} for i, a in enumerate(ids) for b in ids[i + 1:] if (a, b) not in vus and len(n[a]) > 5 and len(n[b]) > 5 and (n[a] in n[b] or n[b] in n[a])]
    erp = {c['id'] for c in cs if c.get('numeroERP')}      # le compte connu de l'ERP est proposé comme compte à conserver
    for p in l:
        if p['b'] in erp and p['a'] not in erp: p['a'], p['b'] = p['b'], p['a']
        p['bloque'] = p['a'] in erp and p['b'] in erp
    return l


@action
def fusionner_contacts(x, d):
    """Le contact « b » est absorbé par « a » : ses rattachements, invitations et activités suivent."""
    interne(x); x.exige('comptes', 'v' if x.peut('comptes', 'v') else 'm'); a = x.get('contacts', d['a']); b = x.get('contacts', d['b'])
    if a['id'] == b['id'] or b.get('statut') == 'Fusionné': raise E('Fusion impossible.')
    for k in ('fonction', 'email', 'tel', 'role', 'influence'):
        if not a.get(k) and b.get(k): a[k] = b[k]
    ra = a.get('rattachements') or []
    if b['compte'] != a['compte'] and all(q['compte'] != b['compte'] for q in ra): ra.append({'compte': b['compte'], 'fonction': b.get('fonction', ''), 'roles': [b['role']] if b.get('role') else [], 'debut': jour(), 'fin': ''})
    for q in b.get('rattachements') or []:
        if q['compte'] != a['compte'] and all(z['compte'] != q['compte'] for z in ra): ra.append(q)
    a['rattachements'] = ra; a['themes'] = sorted(set(a.get('themes', [])) | set(b.get('themes', []))); a.setdefault('fusionDe', []).append({'id': b['id'], 'nom': b['nom'], 'date': iso(), 'par': x.user['id']})
    b['statut'] = 'Fusionné'; b['principal'] = False; b['fusionVers'] = a['id']; x.ecrit('contacts', a); x.ecrit('contacts', b); n = 0
    for ev in x.liste('evenements'):
        ids = {i['contact'] for i in ev['invites']}; ch = False
        for i in ev['invites']:
            if i['contact'] == b['id']: ch = True; i['contact'] = a['id'] if a['id'] not in ids else None
        if ch: ev['invites'] = [i for i in ev['invites'] if i['contact']]; x.ecrit('evenements', ev); n += 1
    for act in x.liste('activites', lambda q: q.get('contact') == b['id']): act['contact'] = a['id']; x.ecrit('activites', act); n += 1
    return {'reportes': n}


# ================================================================== qualité des données (01.06.002, 02.06.003)
def defauts(x):
    l = calculs.qualite_donnees(x.liste('comptes'), x.liste('contacts'), x.liste('pdvs'), x.liste('conventions'), cfg(x, 'completude'), cfg(x, 'listes'))
    cs = {c['id']: c for c in x.liste('comptes')}
    for f in x.liste('flux', lambda f: f['statut'] == 'Rejeté'):
        l.append({'id': f'Q-flux-{f["id"]}', 'type': f.get('source') or 'flux', 'rid': f.get('ref') or f['id'], 'nom': f['objet'], 'regle': 'Non synchronisé', 'champ': f['code'], 'texte': f'Flux {f["code"]} rejeté : {f["message"]}'})
    for c in cs.values():
        if c['statut'] == 'Actif' and not c.get('numeroERP'): l.append({'id': f'Q-comptes-{c["id"]}-erp', 'type': 'comptes', 'rid': c['id'], 'nom': c['nom'], 'regle': 'Non synchronisé', 'champ': 'numeroERP', 'texte': 'Compte actif sans numéro de client ERP'})
    return l


@action
def controler_donnees(x, d=None):
    """Met à jour le registre des défauts : ouvre les nouveaux, clôt ceux qui ont disparu."""
    if x.user: interne(x); x.exige('comptes', 'l')
    vus = {q['id']: q for q in defauts(x)}; connus = {q['id']: q for q in x.liste('qualite')}; n = 0
    for i, q in vus.items():
        if i not in connus: x.ecrit('qualite', {**q, 'statut': 'Ouvert', 'detecte': jour(), 'fil': []}); n += 1
        elif connus[i]['statut'] == 'Corrigé': connus[i].update(statut='Ouvert', detecte=jour()); x.ecrit('qualite', connus[i]); n += 1
    for i, q in connus.items():
        if i not in vus and q['statut'] in ('Ouvert', 'Pris en charge'): q['statut'] = 'Corrigé'; q['corrige'] = jour(); x.ecrit('qualite', q)
    return {'nouveaux': n, 'ouverts': sum(1 for q in x.liste('qualite') if q['statut'] in ('Ouvert', 'Pris en charge'))}


@action
def traiter_defaut(x, d):
    interne(x); x.exige('comptes', 'm'); q = x.get('qualite', d['id'])
    if d['statut'] not in ('Pris en charge', 'Ignoré', 'Ouvert'): raise E('Statut inconnu.')
    if d['statut'] == 'Ignoré' and not texte(d.get('motif')): raise E('Indiquez pourquoi ce défaut est écarté.')
    q['statut'] = d['statut']; q['resp'] = x.user['id']; q['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': f'{d["statut"]}' + (' : ' + texte(d.get('motif'), 300) if d.get('motif') else '')}); x.ecrit('qualite', q)


# ================================================================== collaboration (03.06, 06.05.003, 13.03.003)
COMMENTABLES = ('comptes', 'opps', 'leads', 'offres', 'conventions', 'consultations', 'campagnes', 'plans', 'reclamations', 'objectifs', 'previsions')


@action
def commenter(x, d):
    interne(x); x.exige('activites', 'c'); t = d['type']
    if t not in COMMENTABLES: raise E('Cet objet ne se commente pas.')
    r = x.get(t, d['rid'])
    if not S.vue(x, t, r): raise E('Accès refusé.', 403)
    tx = texte(d.get('texte'), 2000, 'Écrivez votre commentaire.'); us = [u for u in x.liste('users') if u['actif'] and not u.get('compte')]
    cites = [u['id'] for u in us if '@' + u['nom'].split()[0].lower() in tx.lower() or '@' + u['nom'].lower() in tx.lower()]
    c = {'id': x.nid('CM'), 'type': t, 'rid': r['id'], 'texte': tx, 'par': x.user['id'], 'date': iso(), 'nature': d.get('nature') if d.get('nature') in ('Décision', 'Information', 'Question') else 'Information', 'cites': cites}
    x.ecrit('commentaires', c); lien = X.LIENS.get(t, '#/') + r['id']
    for u in cites:
        if u != x.user['id']: x.notifie(u, f'{x.user["nom"]} vous cite : {tx[:90]}', lien, 'action')
    resp = r.get('resp')
    if resp and resp != x.user['id'] and resp not in cites and x.get('users', resp, False): x.notifie(resp, f'Nouveau commentaire de {x.user["nom"]} sur {r.get("ref") or r.get("nom") or r.get("titre") or r["id"]}', lien, 'info')
    return {'id': c['id']}


@avant('activites')
def activite_avant(x, a, r):
    us = {u['id'] for u in x.liste('users') if u['actif'] and not u.get('compte')}
    for u in r.get('intervenants') or []:
        if u not in us: raise E('Intervenant inconnu.')
    dep = r.get('dependDe') or []
    if r['id'] in dep: raise E('Une tâche ne dépend pas d’elle-même.')
    for i in dep:
        q = x.get('activites', i, False)
        if not q: raise E('Tâche préalable introuvable.')
        if r['id'] in (q.get('dependDe') or []): raise E('Dépendance circulaire entre deux tâches.')
        if r.get('statut') == 'Fait' and (a is None or a.get('statut') != 'Fait') and q['statut'] != 'Fait': raise E(f'Terminez d’abord « {q["objet"]} ».')
    if a and a.get('compteRendu') and a['compteRendu'] != r.get('compteRendu'):
        r.setdefault('versions', []).append({'date': iso(), 'par': x.user['id'] if x.user else 'système', 'compteRendu': a['compteRendu'], 'resultat': a.get('resultat', '')})


@action
def reporter_activite(x, d):
    interne(x); x.exige('activites', 'm'); a = x.get('activites', d['id'])
    if a['statut'] != 'Prévu': raise E('Seule une activité prévue se reporte.')
    m = d.get('motif')
    if m not in cfg(x, 'listes')['motifsReport']: raise E('Choisissez un motif de report.')
    nv = ok_date(d['date'])
    if nv[:10] < jour(): raise E('La nouvelle date est passée.')
    a.setdefault('reports', []).append({'de': a['date'], 'a': nv, 'motif': m, 'commentaire': texte(d.get('commentaire'), 300), 'par': x.user['id'], 'le': iso()}); a['date'] = nv; x.ecrit('activites', a)
    for u in a.get('intervenants') or []:
        if u != x.user['id']: x.notifie(u, f'Reporté au {nv[8:10]}/{nv[5:7]} : {a["objet"]}', '#/activites/' + a['id'], 'info')


@action
def contribuer(x, d):
    """Contribution d'un intervenant à une tâche partagée."""
    interne(x); a = x.get('activites', d['id'])
    if x.user['id'] not in [a.get('resp')] + (a.get('intervenants') or []): raise E('Vous n’intervenez pas sur cette tâche.', 403)
    a.setdefault('contributions', []).append({'date': iso(), 'par': x.user['id'], 'texte': texte(d.get('texte'), 1000, 'Décrivez votre contribution.'), 'termine': bool(d.get('termine'))}); x.ecrit('activites', a)
    if a.get('resp') != x.user['id']: x.notifie(a['resp'], f'{x.user["nom"]} a contribué à « {a["objet"]} »', '#/activites/' + a['id'], 'info')


def participants(x, a):
    l = [{'nom': u['nom'], 'email': u.get('email', '')} for u in x.liste('users') if u['id'] in [a.get('resp')] + (a.get('intervenants') or [])]
    p = x.get('contacts', a['contact'], False) if a.get('contact') else None
    return l + ([{'nom': p['nom'], 'email': p.get('email', '')}] if p else [])


@action
def inviter(x, d):
    """Envoie l'invitation (fichier iCalendar joint) aux participants. L'envoi est simulé, le fichier est réel."""
    interne(x); x.exige('activites', 'm'); a = x.get('activites', d['id']); ps = participants(x, a)
    if a['statut'] != 'Prévu': raise E('Cette activité n’est plus à venir.')
    x.ecrit('messages', {'id': x.nid('MSG'), 'compte': a.get('compte'), 'dest': ', '.join(p['email'] for p in ps if p['email']), 'objet': f'Invitation : {a["objet"]}', 'texte': f'{a["type"]} le {a["date"][8:10]}/{a["date"][5:7]}/{a["date"][:4]} à {a["date"][11:16]}. Invitation au format iCalendar jointe.', 'canal': 'E-mail', 'date': iso(), 'statut': 'Simulé', 'lien': '#/activites/' + a['id']})
    a['invitation'] = {'le': iso(), 'par': x.user['id'], 'destinataires': len(ps)}; x.ecrit('activites', a)
    for u in a.get('intervenants') or []:
        if u != x.user['id']: x.notifie(u, f'Invitation : {a["objet"]}', '#/activites/' + a['id'], 'action')
    return {'destinataires': len(ps)}


@action
def disponibilites(x, d):
    """Créneaux communs à plusieurs personnes sur les jours ouvrés qui viennent."""
    interne(x); x.exige('activites', 'l'); us = set(d.get('users') or [x.user['id']]); dur = int(d.get('duree') or 60); out = []; j = date.fromisoformat(d.get('depuis') or jour())
    occ = [(a['date'], a.get('duree') or 60) for a in x.liste('activites', lambda a: a['statut'] == 'Prévu' and (a.get('resp') in us or us & set(a.get('intervenants') or [])) and len(a['date']) > 10)]
    while len(out) < 5 and (j - date.today()).days < 30:
        if j.weekday() < 5:
            c = calculs.creneaux_libres([o for o in occ if o[0][:10] == j.isoformat()], j.isoformat(), dur)
            if c: out.append({'jour': j.isoformat(), 'creneaux': c[:6]})
        j += timedelta(days=1)
    return out


def lecture_ics(x, p, req):
    if not p.startswith('/api/ics'): return None
    if x.ext or not x.peut('activites', 'l'): return req.rep(403, {'erreur': 'Accès refusé'})
    i = p.split('/')[3] if len(p.split('/')) > 3 else None
    l = [x.get('activites', i)] if i else x.liste('activites', lambda a: a.get('resp') == x.user['id'] and a['statut'] == 'Prévu' and len(a['date']) > 10)
    for a in l: a['participants'] = participants(x, a); a['description'] = a.get('prochaine') or ''
    return req.rep(200, calculs.ics(l, 'Agenda CRM').encode(), 'text/calendar; charset=utf-8', Content_Disposition='attachment; filename="agenda.ics"')


X.LECTURES.append(lecture_ics)


@avant('plans')
def plan_avant(x, a, r):
    if a is None: return
    cle = lambda p: (p.get('titre'), p.get('objectif'), p.get('fin'), p.get('risques'), [(q['nom'], q.get('fin')) for q in p.get('actions', [])])
    if cle(a) != cle(r):
        r.setdefault('versions', []).append({'date': iso(), 'par': x.user['id'] if x.user else 'système', 'titre': a.get('titre'), 'objectif': a.get('objectif'), 'fin': a.get('fin'), 'actions': len(a.get('actions', [])), 'motif': texte(r.pop('_motif', ''), 300)})
    r.pop('_motif', None)


# ================================================================== portefeuille (04.01, 04.03)
def aeroport_principal(x, cid, pdvs=None):
    ps = [p for p in (pdvs if pdvs is not None else x.liste('pdvs')) if p['compte'] == cid and p['statut'] == 'Ouvert']
    if not ps: return ''
    n = {}
    for p in ps: n[p['aeroport']] = n.get(p['aeroport'], 0) + p['surface']
    return max(n, key=n.get)


def plan_affectation(x, objet, regles=None):
    """Ce que les règles d'affectation changeraient : [(fiche, responsable actuel, responsable prévu, règle)]."""
    k = regles or cfg(x, 'affectation'); out = []
    if objet == 'comptes':
        pd = x.liste('pdvs')
        for c in x.liste('comptes', lambda c: c['statut'] not in ('Fusionné', 'Désactivé')):
            r, regle = calculs.affecter(k['comptes'], {**c, 'aeroport': aeroport_principal(x, c['id'], pd), 'activite': c.get('secteur')}, k['defautComptes'])
            if regle and r != c.get('resp'): out.append({'id': c['id'], 'nom': c['nom'], 'actuel': c.get('resp'), 'prevu': r, 'regle': regle['si']})
    elif objet == 'leads':
        for l in x.liste('leads', lambda l: l['statut'] in ('Nouveau', 'En qualification')):
            r, regle = calculs.affecter(k['leads'], l, k['defautLeads'])
            if regle and r != l.get('resp'): out.append({'id': l['id'], 'nom': l['societe'], 'actuel': l.get('resp'), 'prevu': r, 'regle': regle['si']})
    else: raise E('Objet non géré.')
    return out


@action
def appliquer_affectation(x, d):
    interne(x); x.exige('comptes' if d['objet'] == 'comptes' else 'leads', 'v' if d['objet'] == 'comptes' else 'm'); pl = plan_affectation(x, d['objet'])
    if d.get('simuler'): return {'plan': pl}
    ids = set(d.get('ids') or [p['id'] for p in pl])
    for p in pl:
        if p['id'] in ids:
            r = x.get(d['objet'], p['id']); r['resp'] = p['prevu']
            if d['objet'] == 'comptes': r['_motif'] = 'Règle d’affectation'
            else: r.setdefault('affectations', []).append({'date': iso(), 'de': p['actuel'], 'a': p['prevu'], 'par': x.user['id'], 'motif': 'Règle d’affectation'})
            x.ecrit(d['objet'], r); x.notifie(p['prevu'], f'{p["nom"]} vous est affecté', X.LIENS[d['objet']] + p['id'], 'action')
    return {'modifies': len([p for p in pl if p['id'] in ids])}


def resp_lead(x, l):
    k = cfg(x, 'affectation'); return calculs.affecter(k['leads'], l, k['defautLeads'])[0]


def resp_reclamation(x, categorie, aeroport):
    k = cfg(x, 'affectation'); return calculs.affecter(k['reclamations'], {'categorie': categorie, 'aeroport': aeroport}, k['defautReclamations'])[0]


def delais(x, categorie, priorite, aeroport):
    return calculs.delais_service(cfg(x, 'sla'), x.get('params', 'general')['sla'], categorie, priorite, aeroport)


@action
def transferer_portefeuille(x, d):
    """Change le responsable de plusieurs comptes d'un coup, avec leurs actions ouvertes."""
    interne(x); x.exige('comptes', 'v'); vers = x.get('users', d['vers'])
    if vers.get('compte') or not vers['actif']: raise E('Le repreneur doit être un utilisateur interne actif.')
    motif = texte(d.get('motif'), 300, 'Indiquez le motif du transfert.'); n = {'comptes': 0, 'activites': 0, 'opps': 0, 'reclamations': 0}; ids = set(d['comptes'])
    if not ids: raise E('Sélectionnez au moins un compte.')
    for i in ids:
        c = x.get('comptes', i); de = c.get('resp')
        if de == vers['id']: continue
        c['resp'] = vers['id']; c['_motif'] = 'Transfert de portefeuille : ' + motif; x.ecrit('comptes', c); n['comptes'] += 1
        if d.get('ouverts', True):
            for a in x.liste('activites', lambda a: a.get('compte') == i and a['statut'] == 'Prévu' and a.get('resp') == de): a['resp'] = vers['id']; x.ecrit('activites', a); n['activites'] += 1
            for o in x.liste('opps', lambda o: o['compte'] == i and o['etape'] not in ('Gagnée', 'Perdue') and o.get('resp') == de): o['resp'] = vers['id']; o['equipe'] = list(dict.fromkeys([vers['id']] + [u for u in o.get('equipe', []) if u != de])); x.ecrit('opps', o); n['opps'] += 1
            for r in x.liste('reclamations', lambda r: r.get('compte') == i and r['statut'] not in ('Résolue', 'Clôturée') and r.get('resp') == de): r['resp'] = vers['id']; r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': 'Transférée avec le portefeuille : ' + motif, 'public': False, 'systeme': True}); x.ecrit('reclamations', r); n['reclamations'] += 1
    if n['comptes']: x.notifie(vers['id'], f'{n["comptes"]} compte(s) vous sont transférés : {motif}', '#/portefeuille', 'action')
    return n


def candidats_strategiques(x, k=None):
    k = k or cfg(x, 'strategique'); ms = sorted({v['mois'] for v in x.liste('ventes')})[-12:]; pd = x.liste('pdvs'); ca = {}; pc = {p['id']: p['compte'] for p in pd}
    for v in x.liste('ventes'):
        if v['mois'] in ms: ca[pc[v['pdv']]] = ca.get(pc[v['pdv']], 0) + v['ca']
    pot = {o['compte'] for o in x.liste('opps', lambda o: o['etape'] not in ('Gagnée', 'Perdue') and o['montant'] >= 2000000)}; out = []
    for c in x.liste('comptes', lambda c: c['statut'] == 'Actif'):
        na = len({p['aeroport'] for p in pd if p['compte'] == c['id'] and p['statut'] == 'Ouvert'}); m = []
        if ca.get(c['id'], 0) >= k['caMin']: m.append('CA sur 12 mois')
        if na >= k['aeroportsMin']: m.append(f'{na} aéroports')
        if k.get('potentiel') and c['id'] in pot: m.append('Affaire importante en cours')
        out.append({'id': c['id'], 'nom': c['nom'], 'ca': ca.get(c['id'], 0), 'aeroports': na, 'motifs': m, 'propose': len(m) >= 2, 'actuel': c.get('categorie') == 'Stratégique'})
    return sorted(out, key=lambda q: -q['ca'])


@action
def comptes_strategiques(x, d):
    interne(x); x.exige('comptes', 'l'); l = candidats_strategiques(x)
    if d.get('appliquer'):
        x.exige('comptes', 'v'); ids = set(d['appliquer'])
        for q in l:
            if q['id'] in ids and q['propose'] != q['actuel']:
                c = x.get('comptes', q['id']); c['categorie'] = 'Stratégique' if q['propose'] else 'Standard'; c['_motif'] = 'Critères des comptes stratégiques : ' + (', '.join(q['motifs']) or 'critères non remplis'); x.ecrit('comptes', c)
        l = candidats_strategiques(x)
    return l


# ================================================================== engagement et risque (04.05, 04.06)
def indices(x, T=None):
    k = cfg(x, 'engagement'); ct, ac, ev, de, re_ = x.liste('contacts'), x.liste('activites'), x.liste('evenements'), x.liste('declarations'), x.liste('reclamations')
    recus = [(m['compte'], m['date']) for m in x.liste('courriels', lambda m: m['sens'] == 'Reçu' and m.get('compte'))] + [(a.get('compte'), a['date']) for a in ac if a['statut'] == 'Fait']
    def suivi(m):  # une sollicitation compte comme suivie d'effet si un échange a lieu dans les 15 jours
        f = (datetime.fromisoformat(m['date']) + timedelta(days=15)).isoformat(); return any(c == m.get('compte') and m['date'] <= d <= f for c, d in recus)
    ms = [dict(m, reponse=suivi(m)) for m in x.liste('messages') + x.liste('courriels', lambda m: m['sens'] == 'Envoyé') if m.get('compte')]
    return {c['id']: calculs.engagement(c, ct, ac, ev, de, re_, ms, k['poids'], T, k.get('fenetre', 180)) for c in x.liste('comptes', lambda c: c['statut'] == 'Actif')}


@action
def mesurer_engagement(x, d=None):
    """Calcule l'indice d'engagement de chaque compte actif et garde un relevé par mois."""
    if x.user: interne(x); x.exige('performance', 'm')      # le relevé mensuel est une écriture : un profil en lecture seule ne le déclenche pas
    m = jour()[:7]; ind = indices(x); n = 0
    for cid, v in ind.items():
        c = x.get('comptes', cid)
        if c.get('engagement') != v['indice']: c['engagement'] = v['indice']; S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('comptes', cid, json.dumps(c, ensure_ascii=False))); x.change.setdefault('comptes', {})[cid] = c
        x._auto = True
        try: x.ecrit('engagements', {'id': f'EG-{cid}-{m}', 'compte': cid, 'mois': m, **v}); n += 1
        finally: x._auto = False
    return {'comptes': n}


def diagnostic_risques(x, k=None):
    k = k or cfg(x, 'risque'); ms = sorted({v['mois'] for v in x.liste('ventes')}); a, b = set(ms[-12:]), set(ms[-24:-12]); pc = {p['id']: p['compte'] for p in x.liste('pdvs')}; ca = {}
    for v in x.liste('ventes'):
        q = ca.setdefault(pc[v['pdv']], [0, 0])
        if v['mois'] in a: q[0] += v['ca']
        elif v['mois'] in b: q[1] += v['ca']
    lim = dans(-183); T = jour(); out = []
    for c in x.liste('comptes', lambda c: c['statut'] == 'Actif'):
        i = c['id']; n, n1 = ca.get(i, [0, 0]); evo = (n / n1 - 1) * 100 if n1 else None
        ret = sum(1 for q in x.liste('declarations', lambda q: q['compte'] == i and q['echeance'] >= lim and ((q['statut'] == 'Attendue' and q['echeance'] < T) or (q.get('recueLe') and q['recueLe'] > q['echeance']))))
        rec = sum(1 for r in x.liste('reclamations', lambda r: r.get('compte') == i and r['statut'] not in ('Résolue', 'Clôturée')))
        fins = [v['fin'] for v in x.liste('conventions', lambda v: v['compte'] == i and v['statut'] == 'En vigueur')]
        jf = (date.fromisoformat(min(fins)) - date.today()).days if fins else None
        s = calculs.signaux_risque(c, evo, ret, rec, jf, c.get('engagement'), k); niv, pts = calculs.niveau_risque(s, k['seuilEleve'])
        if s: out.append({'compte': i, 'nom': c['nom'], 'resp': c.get('resp'), 'signaux': [{'code': q[0], 'texte': q[1], 'points': q[2]} for q in s], 'niveau': niv, 'points': pts})
    return sorted(out, key=lambda q: -q['points'])


@action
def evaluer_risques(x, d=None):
    """Tient le registre des risques : ouvre, met à jour (avec l'historique du niveau) ou clôt selon les signaux du jour."""
    if x.user: interne(x); x.exige('performance', 'l')
    diag = {q['compte']: q for q in diagnostic_risques(x) if q['niveau'] != 'Faible'}; ouverts = {r['compte']: r for r in x.liste('risques', lambda r: r['statut'] not in ('Clos', 'Écarté'))}; n = 0
    for cid, q in diag.items():
        r = ouverts.get(cid)
        if not r:
            r = {'id': x.nid('RQ'), 'compte': cid, 'resp': q['resp'], 'niveau': q['niveau'], 'points': q['points'], 'signaux': q['signaux'], 'statut': 'Détecté', 'detecte': jour(), 'priorite': 'Haute' if q['niveau'] == 'Élevé' else 'Moyenne', 'plan': None, 'evolution': [{'date': jour(), 'niveau': q['niveau'], 'points': q['points']}], 'fil': []}
            x.ecrit('risques', r); n += 1
            if q['resp']: x.notifie(q['resp'], f'Risque {q["niveau"].lower()} de désengagement : {q["nom"]}', '#/portefeuille/risques', 'alerte', f'RQ{cid}{jour()[:7]}')
        elif (r['niveau'], r['points']) != (q['niveau'], q['points']):
            r.update(niveau=q['niveau'], points=q['points'], signaux=q['signaux']); r['evolution'].append({'date': jour(), 'niveau': q['niveau'], 'points': q['points']}); x.ecrit('risques', r)
    for cid, r in ouverts.items():
        if cid not in diag: r['statut'] = 'Clos'; r['clos'] = jour(); r['evolution'].append({'date': jour(), 'niveau': 'Faible', 'points': 0}); r['fil'].append({'date': iso(), 'par': 'système', 'texte': 'Les signaux ont disparu'}); x.ecrit('risques', r)
    return {'nouveaux': n}


@action
def traiter_risque(x, d):
    interne(x); x.exige('performance', 'm'); r = x.get('risques', d['id'])
    if d.get('statut') not in ('En analyse', 'Plan engagé', 'Écarté', 'Clos'): raise E('Statut inconnu.')
    if d['statut'] == 'Plan engagé':
        if not d.get('plan') or x.get('plans', d['plan'])['compte'] != r['compte']: raise E('Reliez un plan d’action de ce compte.')
        r['plan'] = d['plan']
    r['statut'] = d['statut']; r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': f'{d["statut"]} : ' + texte(d.get('commentaire'), 600, 'Justifiez la décision.')}); x.ecrit('risques', r)


def bilan_plan(x, p):
    """Avant et après le début du plan, comparé aux autres points de vente de la même activité (témoins)."""
    pd = x.liste('pdvs'); miens = [q for q in pd if q['compte'] == p['compte']]
    if not miens: return None
    act = {q['activite'] for q in miens}; tem = [q['id'] for q in pd if q['activite'] in act and q['compte'] != p['compte'] and q['statut'] == 'Ouvert']; ve = x.liste('ventes'); der = max(v['mois'] for v in ve)
    av, ap = calculs.mois_autour(p['debut'][:7], 3, der)
    if not ap: return None
    ids = [q['id'] for q in miens]; e = calculs.effet(calculs.moyenne_mois(ve, ids, av), calculs.moyenne_mois(ve, ids, ap), calculs.moyenne_mois(ve, tem, av), calculs.moyenne_mois(ve, tem, ap))
    eg = sorted(x.liste('engagements', lambda q: q['compte'] == p['compte']), key=lambda q: q['mois']); e0 = next((q['indice'] for q in reversed(eg) if q['mois'] < p['debut'][:7]), None)
    fa = [a for a in p.get('actions', [])]; return {**e, 'avant': av, 'apres': ap, 'temoins': len(tem), 'engagementAvant': e0, 'engagementApres': eg[-1]['indice'] if eg else None, 'realisees': sum(1 for a in fa if a['statut'] == 'Fait'), 'actions': len(fa), 'retard': sum(1 for a in fa if a['statut'] != 'Fait' and a.get('fin') and a['fin'] < jour())}


@action
def bilan_action(x, d):
    interne(x); x.exige('performance', 'l'); p = x.get('plans', d['id']); b = bilan_plan(x, p)
    if not b: raise E('Pas assez de ventes après le début du plan pour mesurer un effet.')
    if d.get('conclure'):
        x.exige('performance', 'm'); p.setdefault('bilans', []).append({'date': iso(), 'par': x.user['id'], 'effet': b['effet'], 'evolution': b['evolution'], 'temoin': b['temoin'], 'conclusion': texte(d.get('conclusion'), 600, 'Rédigez la conclusion du bilan.'), 'suite': d.get('suite') if d.get('suite') in ('Poursuivre', 'Ajuster', 'Arrêter') else 'Poursuivre'}); x.ecrit('plans', p)
    return b


# ================================================================== messagerie (02.06, 03.01.003, 12.01.001)
def rattacher(x, m):
    """Rattache un courriel par l'adresse de l'expéditeur : contact connu, puis domaine du compte."""
    ad = (m['de'] if m['sens'] == 'Reçu' else m['a']).lower(); dom = ad.split('@')[-1]
    p = next((p for p in x.liste('contacts') if (p.get('email') or '').lower() == ad and p.get('statut', 'Actif') == 'Actif'), None)
    if p: m.update(contact=p['id'], compte=p['compte'], statut='Rattaché', rattachePar='Adresse du contact'); return m
    c = next((c for c in x.liste('comptes') if (c.get('email') or '').lower().split('@')[-1] == dom and dom not in ('gmail.com', 'outlook.com', 'yahoo.fr')), None)
    if c: m.update(compte=c['id'], statut='Rattaché', rattachePar='Domaine du compte')
    return m


@action
def relever_messagerie(x, d=None):
    """Relève la boîte partagée. Dans la maquette, les messages viennent d'un jeu d'exemples : la connexion est simulée."""
    if x.user: interne(x); x.exige('activites', 'm')
    import semis_v3
    deja = {m['id'] for m in x.liste('courriels')}; n = 0
    for m in semis_v3.boite(iso(), x.liste('contacts')):
        if m['id'] not in deja and n < int((d or {}).get('max', 3)):
            m = rattacher(x, {**m, 'sens': 'Reçu', 'statut': 'À rattacher', 'compte': None, 'contact': None, 'lien': None, 'origine': 'Messagerie'}); x.ecrit('courriels', m); n += 1
            c = x.get('comptes', m['compte'], False) if m['compte'] else None
            x.notifie((c or {}).get('resp') or 'portail', f'Message de {m["deNom"]} : {m["objet"]}', '#/messagerie/' + m['id'], 'action' if c else 'alerte')
    return {'recus': n}


@action
def rattacher_courriel(x, d):
    interne(x); x.exige('activites', 'm'); m = x.get('courriels', d['id']); c = x.get('comptes', d['compte'])
    if d.get('contact') and x.get('contacts', d['contact'])['compte'] != c['id'] and all(q['compte'] != c['id'] for q in x.get('contacts', d['contact']).get('rattachements') or []): raise E('Ce contact n’appartient pas à ce compte.')
    m.update(compte=c['id'], contact=d.get('contact') or None, statut='Rattaché' if m['statut'] == 'À rattacher' else m['statut'], rattachePar=x.user['nom'])
    if d.get('lien'): m['lien'] = d['lien']
    x.ecrit('courriels', m)


@action
def transformer_courriel(x, d):
    """Fait d'un message reçu une demande, un lead ou une activité, en gardant le lien avec le message."""
    interne(x); m = x.get('courriels', d['id'])
    if m.get('transforme'): raise E('Ce message a déjà été transformé.')
    if d['en'] == 'reclamation':
        x.exige('reclamations', 'c'); r = S.creer_recla(x, {'objet': m['objet'], 'description': m['texte'], 'compte': m['compte'], 'categorie': d.get('categorie') or 'Demande d’information', 'priorite': d.get('priorite') or 'Moyenne'}, 'E-mail'); lien = '#/reclamations/' + r['id']
    elif d['en'] == 'lead':
        x.exige('opps', 'c'); l = {'id': x.nid('L'), 'nom': m['deNom'], 'societe': d.get('societe') or m['deNom'], 'activite': d.get('activite') or 'Restauration', 'source': 'Appel entrant', 'aeroport': d.get('aeroport') or '', 'recu': jour(), 'statut': 'Nouveau', 'potentiel': 'Moyen', 'interactions': 1, 'besoin': m['texte'][:400], 'echeance': '', 'email': m['de'], 'tel': '', 'motif': '', 'campagne': None, 'compte': None, 'opp': None}
        l['resp'] = resp_lead(x, l); x.ecrit('leads', l); lien = '#/leads/' + l['id']
    elif d['en'] == 'activite':
        x.exige('activites', 'c')
        if not m['compte']: raise E('Rattachez d’abord le message à un compte.')
        a = {'id': x.nid('A'), 'type': 'E-mail', 'objet': m['objet'], 'compte': m['compte'], 'contact': m.get('contact'), 'date': m['date'], 'resp': x.user['id'], 'statut': 'Fait', 'priorite': 'Moyenne', 'resultat': 'Information', 'compteRendu': m['texte'][:1500], 'lien': None, 'canal': 'E-mail'}; x.ecrit('activites', a); lien = '#/activites/' + a['id']
    else: raise E('Transformation inconnue.')
    m.update(transforme=d['en'], lien=lien, statut='Traité'); x.ecrit('courriels', m); return {'lien': lien}


@action
def repondre_courriel(x, d):
    interne(x); x.exige('activites', 'c'); m = x.get('courriels', d['id'])
    r = {'id': x.nid('ML'), 'de': x.user.get('email', ''), 'deNom': x.user['nom'], 'a': m['de'], 'objet': ('' if m['objet'].lower().startswith('re') else 'Re : ') + m['objet'], 'texte': texte(d.get('texte'), 4000, 'Écrivez votre réponse.'), 'date': iso(), 'sens': 'Envoyé', 'statut': 'Simulé', 'compte': m['compte'], 'contact': m.get('contact'), 'lien': m.get('lien'), 'origine': 'Messagerie', 'reponseA': m['id']}
    x.ecrit('courriels', r); m['reponse'] = r['id']; m['statut'] = 'Traité'; x.ecrit('courriels', m)


# ================================================================== conservation et intégrité (02.07.003)
def a_purger(x, k=None):
    k = k or cfg(x, 'conservation'); lim = lambda m: (date.today() - timedelta(days=30.44 * m)).isoformat(); out = []
    def lot(cle, t, f, lib): l = [r for r in x.liste(t) if f(r, lim(k[cle]))]; out.append({'cle': cle, 'type': t, 'libelle': lib, 'mois': k[cle], 'nombre': len(l), 'ids': [r['id'] for r in l]})
    lot('notifications', 'notifications', lambda r, d: r['lu'] and r['date'][:10] < d, 'Notifications lues')
    lot('messages', 'messages', lambda r, d: r['date'][:10] < d, 'Messages envoyés')
    lot('courriels', 'courriels', lambda r, d: r['date'][:10] < d, 'Courriels')
    lot('leadsPerdus', 'leads', lambda r, d: r['statut'] in ('Non retenu', 'Perdu', 'Rejeté') and r['recu'] < d and not r.get('anonymise'), 'Leads non aboutis (anonymisation)')
    lot('passagers', 'reclamations', lambda r, d: r.get('passager') and r['passager'].get('nom') != 'Anonymisé' and r['recue'][:10] < d and r['statut'] in ('Résolue', 'Clôturée'), 'Coordonnées des passagers (anonymisation)')
    return out


@action
def appliquer_conservation(x, d):
    interne(x); x.exige('administration', 'l' if d.get('simuler', True) else 'v'); l = a_purger(x)      # voir ce qui serait purgé demande la lecture ; purger demande la validation
    if d.get('simuler', True): return [{k: v for k, v in q.items() if k != 'ids'} for q in l]
    n = 0
    for q in l:
        for i in q['ids']:
            if q['cle'] in ('notifications', 'messages', 'courriels'): S.BD.execute('DELETE FROM rec WHERE type=? AND id=?', (q['type'], i))
            else:
                r = x.get(q['type'], i)
                if q['cle'] == 'leadsPerdus': r.update(nom='Anonymisé', email='', tel='', anonymise=jour())
                else: r['passager'] = {'nom': 'Anonymisé', 'email': '', 'ticket': ''}
                S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', (q['type'], i, json.dumps(r, ensure_ascii=False))); x.change.setdefault(q['type'], {})[i] = r
            n += 1
        if q['ids']: x.journal(q['type'], q['cle'], 'Conservation', {'regle': q['libelle'], 'duree en mois': q['mois'], 'nombre': len(q['ids'])})
    return {'traites': n, 'recharger': True}


@action
def integrite_journal(x, d=None):
    interne(x); x.exige('administration', 'l'); return X.verifier_journal()


# ================================================================== automatismes (16.01.003, 16.02.001, 04.02.003)
OBJETS_AUTO = {'comptes': ['statut', 'categorie'], 'leads': ['statut'], 'opps': ['etape'], 'offres': ['statut'], 'conventions': ['statut'], 'reclamations': ['statut', 'priorite'], 'activites': ['statut'], 'consultations': ['etape'], 'campagnes': ['statut'], 'declarations': ['statut'], 'risques': ['statut', 'niveau']}
DATES_AUTO = {'conventions': ['fin', 'debut'], 'offres': ['validite'], 'opps': ['cloture'], 'leads': ['echeance', 'recu'], 'activites': ['date'], 'plans': ['fin'], 'campagnes': ['debut', 'fin'], 'consultations': ['limite'], 'declarations': ['echeance']}


@action
def enregistrer_automatisme(x, d):
    interne(x); x.exige('administration', 'v'); a = x.get('automatismes', d['id']) if d.get('id') else {'id': x.nid('AU'), 'declenchements': 0, 'journal': [], 'cree': iso(), 'par': x.user['id']}
    q = d['quand']
    if q not in ('creation', 'statut', 'echeance'): raise E('Déclencheur inconnu.')
    o = d['objet']
    if o not in (DATES_AUTO if q == 'echeance' else OBJETS_AUTO): raise E('Cet objet n’accepte pas ce déclencheur.')
    ch = d.get('champ') or ('fin' if q == 'echeance' else OBJETS_AUTO[o][0])
    if q == 'echeance' and ch not in DATES_AUTO[o]: raise E('Date de référence inconnue pour cet objet.')
    if q == 'statut' and ch not in OBJETS_AUTO[o]: raise E('Champ suivi inconnu pour cet objet.')
    if d['action'] not in ('tache', 'notification', 'message', 'statut'): raise E('Action inconnue.')
    dest = d.get('dest') or 'responsable'
    if dest.startswith('user:') and not x.get('users', dest[5:], False): raise E('Destinataire inconnu.')
    if dest.startswith('role:') and dest[5:] not in S.ROLES: raise E('Profil destinataire inconnu.')
    si = {k: v for k, v in (d.get('si') or {}).items() if k and v not in ('', None)}
    a.update(nom=texte(d.get('nom'), 120, 'Nommez la règle.'), objet=o, quand=q, champ=ch, de=d.get('de') or '', vers=d.get('vers') or '', jours=int(d.get('jours') or 0), si=si, action=d['action'], dest=dest, texte=texte(d.get('texte'), 300, 'Rédigez le texte de l’alerte ou de la tâche.'), delai=int(d.get('delai') or 1), modele=d.get('modele') or '', valeur=d.get('valeur') or '', niveau=d.get('niveau') or 'alerte', actif=bool(d.get('actif', True)))
    x.ecrit('automatismes', a); return {'id': a['id']}


@action
def basculer_automatisme(x, d):
    interne(x); x.exige('administration', 'v'); a = x.get('automatismes', d['id']); a['actif'] = bool(d['actif']); x.ecrit('automatismes', a)


# ================================================================== préférences et vues partagées (16.06.002, 17.08)
CATEGORIES_NOTIF = {'action': 'Actions à réaliser', 'alerte': 'Alertes', 'info': 'Informations'}


def prefs_de(x, uid):
    return x.get('prefs', 'PF-' + uid, False) or {'id': 'PF-' + uid, 'user': uid, 'canaux': {'action': ['application', 'email'], 'alerte': ['application', 'email'], 'info': ['application']}, 'frequence': 'immediate', 'discret': True, 'favoris': [], 'recents': [], 'silence': []}


@action
def preferences(x, d):
    """Préférences de notification de l'utilisateur : canaux par catégorie, fréquence, mode discret, catégories coupées."""
    p = prefs_de(x, x.user['id'])
    if 'canaux' in d:
        for k, l in d['canaux'].items():
            if k not in CATEGORIES_NOTIF or any(c not in ('application', 'email', 'sms') for c in l): raise E('Canal de notification inconnu.')
            if k == 'alerte' and 'application' not in l: raise E('Les alertes restent toujours visibles dans l’application.')
        p['canaux'] = {**p['canaux'], **d['canaux']}
    if d.get('frequence') in ('immediate', 'quotidienne', 'hebdomadaire'): p['frequence'] = d['frequence']
    if 'discret' in d: p['discret'] = bool(d['discret'])
    if 'silence' in d: p['silence'] = [k for k in d['silence'] if k == 'info']
    if 'favoris' in d: p['favoris'] = [f for f in d['favoris'] if isinstance(f, dict) and f.get('lien', '').startswith('#/')][:30]
    x._auto = True
    try: x.ecrit('prefs', p)
    finally: x._auto = False


@action
def consulter(x, d):
    """Mémorise la dernière fiche ouverte (accès rapide) et trace la consultation des fiches sensibles."""
    t, i = d['type'], d['id']; r = x.get(t, i, False)
    if not r or not S.vue(x, t, r): raise E('Accès refusé.', 403)
    p = prefs_de(x, x.user['id']); lien = d.get('lien') or X.LIENS.get(t, '#/') + i; lib = r.get('nom') or r.get('ref') or r.get('objet') or i
    p['recents'] = ([{'lien': lien, 'nom': lib, 'type': t}] + [q for q in p.get('recents', []) if q['lien'] != lien])[:12]
    S.BD.execute('INSERT OR REPLACE INTO rec VALUES(?,?,?)', ('prefs', p['id'], json.dumps(p, ensure_ascii=False))); x.change.setdefault('prefs', {})[p['id']] = p
    if x.ext or t in ('conventions', 'factures', 'declarations'): x.journal(t, i, 'Consultation', {})


@action
def enregistrer_vue(x, d):
    interne(x); v = {'id': x.nid('VU'), 'user': x.user['id'], 'liste': texte(d.get('liste'), 40, 'Liste inconnue.'), 'nom': texte(d.get('nom'), 80, 'Nommez la vue.'), 'etat': d.get('etat') or {}, 'partage': bool(d.get('partage')), 'cree': iso()}
    if v['partage'] and not x.peut('activites', 'm'): raise E('Votre profil ne permet pas de partager une vue.', 403)
    x.ecrit('vues', v); return {'id': v['id']}


@action
def supprimer_vue(x, d):
    v = x.get('vues', d['id'])
    if v['user'] != x.user['id'] and not x.peut('administration', 'v'): raise E('Seul l’auteur peut supprimer cette vue.', 403)
    S.BD.execute('DELETE FROM rec WHERE type=? AND id=?', ('vues', v['id'])); x.journal('vues', v['id'], 'Suppression', {'nom': v['nom']}); return {'supprime': v['id']}


def cycle(x):
    """Traitements périodiques de la version 3, lancés avec les règles automatiques."""
    import actions_v3b, actions_v3c, actions_v3d, actions_v3e
    n = X.sur_echeance(x); controler_donnees(x); mesurer_engagement(x); n += evaluer_risques(x)['nouveaux']; n += actions_v3b.cycle(x); n += actions_v3c.cycle(x); n += actions_v3d.cycle(x); n += actions_v3e.cycle(x)
    return n
