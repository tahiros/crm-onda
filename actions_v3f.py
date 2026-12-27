"""Version 3, clôture : circuits de validation et statuts paramétrables, bibliothèque de modèles validés, synthèse par rôle,
reprise des conventions et garanties, trousse hors ligne et synchronisation, habitudes d'achat croisées, états de reporting standard."""
import hashlib, re
from datetime import date, datetime, timedelta
import calculs, extensions as X
from extensions import action, cfg, iso, jour, dans, E, S
from actions_v3 import interne, texte, ok_date

# objet du circuit -> (libellé, type dont le droit de validation est exigé, conditions admises)
CIRCUITS = {'offres': ('Offres et devis', 'offres', ('toujours', 'horsSeuils', 'montant', 'remise')), 'conventions': ('Conventions', 'conventions', ('toujours', 'montant', 'duree')),
            'penalites': ('Demandes : pénalités contestées', 'penalites', ('toujours', 'montant')), 'majs': ('Données : coordonnées proposées par le portail', 'declarations', ('toujours',)),
            'comptes': ('Comptes : référencement dans l’ERP', 'comptes', ('toujours',))}
CONDITIONS = {'toujours': 'Toujours', 'horsSeuils': 'Hors des seuils de remise ou de montant', 'montant': 'Montant supérieur au seuil', 'remise': 'Remise supérieure au seuil, en %', 'duree': 'Durée supérieure au seuil, en années'}
# objet -> (libellé, statuts de base non modifiables, phases admises pour un statut ajouté)
STATUTS = {'reclamations': ('Demandes et réclamations', ['Ouverte', 'En instruction', 'En attente de réponse', 'Résolue', 'Clôturée'], ('Traitement', 'Attente du demandeur')),
           'leads': ('Leads', ['Nouveau', 'En qualification', 'Qualifié', 'Converti', 'Non retenu'], ('En cours',))}

X.CONFIG.update({
 'circuits': ('Circuits de validation', [
    {'objet': 'offres', 'nom': 'Direction commerciale', 'roles': ['directeur', 'admin'], 'si': 'horsSeuils', 'seuil': 0},
    {'objet': 'conventions', 'nom': 'Direction commerciale', 'roles': ['directeur', 'admin'], 'si': 'toujours', 'seuil': 0},
    {'objet': 'penalites', 'nom': 'Décision de la direction', 'roles': ['directeur', 'admin'], 'si': 'toujours', 'seuil': 0},
    {'objet': 'majs', 'nom': 'Gestionnaire du portail', 'roles': ['portail', 'directeur', 'admin'], 'si': 'toujours', 'seuil': 0},
    {'objet': 'comptes', 'nom': 'Contrôle de la fiche client', 'roles': ['directeur', 'admin'], 'si': 'toujours', 'seuil': 0}], lambda v: isinstance(v, list)),
 'statuts': ('Statuts supplémentaires', [
    {'objet': 'reclamations', 'nom': 'En expertise technique', 'phase': 'Traitement', 'motif': False},
    {'objet': 'reclamations', 'nom': 'En attente de pièces', 'phase': 'Attente du demandeur', 'motif': True},
    {'objet': 'leads', 'nom': 'En attente de dossier', 'phase': 'En cours', 'motif': False}], lambda v: isinstance(v, list)),
})
X.NOUVEAUX.update({'synchros': 'activites', 'trousses': 'activites'})


def _essai_circuits(x, v, ctl, impact):
    internes = set(S.ROLES) - {'concessionnaire'}; forme = all(isinstance(e, dict) and e.get('objet') in CIRCUITS and str(e.get('nom') or '').strip() and isinstance(e.get('roles'), list) and e['roles'] and set(e['roles']) <= internes and e.get('si') in CIRCUITS[e['objet']][2] and isinstance(e.get('seuil', 0), (int, float)) and not isinstance(e.get('seuil', 0), bool) and e.get('seuil', 0) >= 0 for e in v)
    ctl(forme, 'Chaque étape a un objet connu, un nom, au moins un profil interne, une condition admise pour cet objet et un seuil positif')
    if not forme: return
    droit = lambda r, t: 'v' in x.get('roles', r)['perms'].get(S.OBJ.get(t, t), '')
    faux = sorted({f'{r} sur {CIRCUITS[e["objet"]][0].lower()}' for e in v for r in e['roles'] if not droit(r, CIRCUITS[e['objet']][1])})
    ctl(not faux, 'Chaque profil nommé détient le droit de valider l’objet' + (' ; sans ce droit : ' + ', '.join(faux) if faux else ''))
    par = {o: [e for e in v if e['objet'] == o] for o in CIRCUITS}
    ctl(any(e['si'] in ('toujours', 'horsSeuils') for e in par['offres']), 'Une étape couvre toujours les offres hors seuils')
    ctl(all(any(e['si'] == 'toujours' for e in par[o]) for o in ('conventions', 'penalites', 'majs')), 'Conventions, pénalités contestées et coordonnées gardent au moins une étape sans condition')
    ctl(all(len(l) <= 5 for l in par.values()), 'Cinq étapes au plus par circuit')
    ctl(all(len({e['nom'] for e in l}) == len(l) for l in par.values()), 'Dans un même circuit, chaque étape a son propre nom')
    n = len(x.liste('offres', lambda o: o['statut'] == 'En validation')) + len(x.liste('conventions', lambda c: c['statut'] == 'Validation')) + len(x.liste('penalites', lambda p: p['statut'] == 'Contestée' and p.get('circuit')))
    impact.append(f'{n} dossier(s) déjà en validation gardent le circuit avec lequel ils ont été soumis ; les suivants prennent le nouveau')


def _essai_statuts(x, v, ctl, impact):
    forme = all(isinstance(e, dict) and e.get('objet') in STATUTS and 2 <= len(str(e.get('nom') or '').strip()) <= 40 and e.get('phase') in STATUTS[e['objet']][2] for e in v)
    ctl(forme, 'Chaque statut a un objet connu, un nom de 2 à 40 caractères et une phase admise pour cet objet')
    if not forme: return
    ctl(all(e['nom'].strip() not in STATUTS[e['objet']][1] for e in v), 'Un statut ajouté ne reprend pas le nom d’un statut de base')
    ctl(len({(e['objet'], e['nom'].strip().lower()) for e in v}) == len(v), 'Aucun statut en double')
    noms = {o: {e['nom'] for e in v if e['objet'] == o} for o in STATUTS}; perdus = [(o, r['statut']) for o in STATUTS for r in x.liste(o) if r['statut'] not in STATUTS[o][1] and r['statut'] not in noms[o]]
    ctl(not perdus, 'Aucune fiche ne porte un statut retiré' + (f' ; {len(perdus)} fiche(s) portent encore : ' + ', '.join(sorted({p[1] for p in perdus})) if perdus else ''))
    impact.append(f'{len(v)} statut(s) supplémentaire(s) proposé(s) aux équipes')


X.ESSAIS.update({'circuits': _essai_circuits, 'statuts': _essai_statuts})


# ================================================================== circuits de validation configurables (16.01.001)
def _mesures(x, objet, r):
    if objet == 'offres':
        v = r['versions'][-1]; p = x.get('params', 'general'); tot = S.total_offre(r)
        return {'toujours': True, 'horsSeuils': v['remise'] > p['seuilRemise'] or tot > p['seuilMontant'], 'montant': tot, 'remise': v['remise']}
    if objet == 'conventions':
        c = r['conditions'][-1]; return {'toujours': True, 'montant': c.get('loyer') or 0, 'duree': (date.fromisoformat(r['fin'][:10]) - date.fromisoformat(r['debut'][:10])).days / 365.25}
    if objet == 'penalites': return {'toujours': True, 'montant': r.get('montant') or 0}
    return {'toujours': True}


def etapes_de(x, objet, r):
    """Étapes du circuit qui s'appliquent à ce dossier, dans l'ordre du paramétrage."""
    m = _mesures(x, objet, r); out = []
    for e in cfg(x, 'circuits'):
        if e['objet'] != objet: continue
        v = m.get(e['si'])
        if v is True or (not isinstance(v, bool) and isinstance(v, (int, float)) and v > float(e.get('seuil') or 0)): out.append({'nom': e['nom'], 'roles': list(e['roles']), 'statut': 'En attente'})
    return out


def _tient_le_role(x, roles, t):
    """Vrai si l'utilisateur a l'un des profils de l'étape, ou une délégation en cours reçue d'une personne qui l'a."""
    if x.user['role'] in roles: return True
    T = jour(); o = S.OBJ.get(t, t)
    for g in x.liste('delegations', lambda g: g['a'] == x.user['id'] and g['actif'] and g['du'] <= T <= g['au'] and (not g.get('objets') or o in g['objets'])):
        de = x.get('users', g['de'], False)
        if de and de['actif'] and de['role'] in roles: return True
    return False


def en_attente(r):
    c = r.get('circuit') or []; return next((e for e in c if e['statut'] == 'En attente'), None)


def decider_etape(x, objet, r, ok, commentaire='', auteur=None, **plus):
    """Enregistre la décision sur la première étape en attente. Renvoie 'suite' s'il reste des étapes, 'fin' si le circuit est complet, 'refus' en cas de refus."""
    c = r.get('circuit') or []; i = next((k for k, e in enumerate(c) if e['statut'] == 'En attente'), None)
    if i is None: return 'fin'
    e = c[i]; x.exige(CIRCUITS[objet][1], 'v')
    if not _tient_le_role(x, e['roles'], CIRCUITS[objet][1]): raise E(f'L’étape « {e["nom"]} » revient au profil ' + ' ou '.join(S.ROLES[q][0] for q in e['roles'] if q in S.ROLES) + '.', 403)
    if auteur and auteur == x.user['id']: raise E('L’auteur d’un dossier ne peut pas le valider.', 403)
    if any(q.get('par') == x.user['id'] for q in c[:i]): raise E('Une même personne ne valide pas deux étapes du même circuit.', 403)
    e.update(statut='Approuvée' if ok else 'Refusée', par=x.user['id'], date=iso(), commentaire=texte(commentaire, 400), **plus)
    if not ok: return 'refus'
    return 'suite' if any(q['statut'] == 'En attente' for q in c[i + 1:]) else 'fin'


def _prevenir(x, r, objet, libelle, lien):
    e = en_attente(r)
    if e:
        for q in e['roles']: x.notifie(q, f'{libelle} à valider, étape « {e["nom"]} »', lien, 'action')


def _muet(x, f, d):
    """Appelle l'action d'origine sans ses notifications : le circuit prévient lui-même les profils de l'étape."""
    n = x.notifie; x.notifie = lambda *a, **k: False
    try: return f(x, d)
    finally: x.notifie = n


def _statut_offre(x, d):
    interne(x); o = x.get('offres', d['id']); s = d.get('statut'); lien = '#/offres/' + o['id']
    if o['statut'] == 'Brouillon' and s == 'En validation':
        r = _muet(x, _statut_offre.origine, d); o = x.get('offres', d['id']); et = etapes_de(x, 'offres', o)
        if et:
            if o['statut'] == 'Validée': o['statut'] = 'En validation'; o['validations'] = [q for q in o['validations'] if q.get('par') != 'système' or q.get('v') != o['versions'][-1]['v']]
            o['circuit'] = et; x.ecrit('offres', o); _prevenir(x, o, 'offres', f'Offre {o["ref"]}', lien)
        elif o.get('circuit'): o['circuit'] = []; x.ecrit('offres', o)
        return r
    if o['statut'] == 'En validation' and s in ('Validée', 'Brouillon') and en_attente(o):
        v = o['versions'][-1]; e = en_attente(o); res = decider_etape(x, 'offres', o, s == 'Validée', d.get('commentaire'), v['auteur'])
        if res == 'suite':
            o['validations'].append({'par': x.user['id'], 'date': iso(), 'avis': 'Approuvée', 'commentaire': texte(d.get('commentaire'), 400), 'v': v['v'], 'etape': e['nom']}); x.ecrit('offres', o, 'Étape de validation')
            _prevenir(x, o, 'offres', f'Offre {o["ref"]}', lien); return {'etape': en_attente(o)['nom']}
        x.ecrit('offres', o, 'Étape de validation'); r = _statut_offre.origine(x, d); o = x.get('offres', d['id']); o['validations'][-1]['etape'] = e['nom']; x.ecrit('offres', o); return r
    return _statut_offre.origine(x, d)


def _statut_convention(x, d):
    interne(x); v = x.get('conventions', d['id']); s = d.get('statut'); lien = '#/conventions/' + v['id']
    if v['statut'] == 'Instruction' and s == 'Validation':
        r = _muet(x, _statut_convention.origine, d); v = x.get('conventions', d['id']); v['circuit'] = etapes_de(x, 'conventions', v); x.ecrit('conventions', v); _prevenir(x, v, 'conventions', f'Convention {v["ref"]}', lien); return r
    if v['statut'] == 'Validation' and s in ('Signature', 'Instruction') and en_attente(v):
        e = en_attente(v); res = decider_etape(x, 'conventions', v, s == 'Signature', d.get('commentaire'))
        if res == 'suite':
            v['validations'].append({'par': x.user['id'], 'date': iso(), 'avis': 'Approuvée', 'commentaire': texte(d.get('commentaire'), 400), 'etape': e['nom']}); x.ecrit('conventions', v, 'Étape de validation')
            _prevenir(x, v, 'conventions', f'Convention {v["ref"]}', lien); return {'etape': en_attente(v)['nom']}
        x.ecrit('conventions', v, 'Étape de validation'); r = _statut_convention.origine(x, d); v = x.get('conventions', d['id']); v['validations'][-1]['etape'] = e['nom']; x.ecrit('conventions', v); return r
    return _statut_convention.origine(x, d)


def _decider_penalite(x, d):
    """Chaque étape du circuit donne son avis sur la contestation ; la décision de la dernière étape s'applique."""
    interne(x); p = x.get('penalites', d['id'])
    if p['statut'] != 'Contestée': return _decider_penalite.origine(x, d)
    if d.get('decision') not in ('Maintien', 'Réduction', 'Annulation'): raise E('Décision inconnue.')
    if not p.get('circuit'): p['circuit'] = etapes_de(x, 'penalites', p)
    e = en_attente(p)
    if not e: return _decider_penalite.origine(x, d)
    m = float(d.get('montant') or 0) if d['decision'] == 'Réduction' else None
    if m is not None and not 0 < m < p['montant']: raise E('Le montant réduit doit être inférieur au montant initial.')
    res = decider_etape(x, 'penalites', p, True, d.get('commentaire'), avis=d['decision'], montant=m)
    x.ecrit('penalites', p, 'Étape de validation')
    if res == 'suite': _prevenir(x, p, 'penalites', f'Contestation de la pénalité {p["id"]}', '#/penalites'); return {'etape': en_attente(p)['nom']}
    return _decider_penalite.origine(x, d)


def _traiter_maj(x, d):
    interne(x); m = x.get('majs', d['id'])
    if m['statut'] != 'À valider': return _traiter_maj.origine(x, d)
    if not m.get('circuit'): m['circuit'] = etapes_de(x, 'majs', m)
    if not en_attente(m): return _traiter_maj.origine(x, d)
    res = decider_etape(x, 'majs', m, bool(d.get('ok')), d.get('commentaire')); x.ecrit('majs', m, 'Étape de validation')
    if res == 'suite': _prevenir(x, m, 'majs', 'Mise à jour de coordonnées', '#/portail-gestion'); return {'etape': en_attente(m)['nom']}
    return _traiter_maj.origine(x, d)


def _referencer_erp(x, d):
    """Le référencement d'un compte dans l'ERP passe par le circuit défini : la demande attend sa validation, puis le compte est transmis à l'ERP."""
    interne(x); x.exige('comptes', 'm'); c = x.get('comptes', d['id']); dem = c.get('referencement') or {}
    if c.get('numeroERP'): raise E('Ce compte est déjà référencé dans l’ERP.')
    if dem.get('statut') == 'En attente': raise E('Une demande de référencement attend déjà sa validation.')
    et = etapes_de(x, 'comptes', c)
    if not et: return _referencer_erp.origine(x, d)
    c['referencement'] = {'statut': 'En attente', 'par': x.user['id'], 'date': iso()}; c['circuit'] = et; x.ecrit('comptes', c, 'Demande de référencement dans l’ERP')
    _prevenir(x, c, 'comptes', f'Référencement de {c["nom"]} dans l’ERP', '#/comptes/' + c['id']); return {'demande': True, 'etape': et[0]['nom']}


@action
def decider_referencement(x, d):
    """Valide ou refuse la demande de référencement. À la dernière validation, le compte part vers l'ERP, qui crée le client et renvoie son identifiant."""
    interne(x); c = x.get('comptes', d['id']); dem = c.get('referencement') or {}
    if dem.get('statut') != 'En attente': raise E('Aucune demande de référencement n’attend de validation.')
    ok = bool(d.get('ok'))
    if not ok and not texte(d.get('commentaire')): raise E('Indiquez le motif du refus.')
    res = decider_etape(x, 'comptes', c, ok, d.get('commentaire'), dem['par'])
    if res == 'refus': dem.update(statut='Refusée', decide=iso()); x.ecrit('comptes', c, 'Référencement refusé'); x.notifie(dem['par'], f'Référencement de {c["nom"]} refusé : {texte(d.get("commentaire"), 200)}', '#/comptes/' + c['id']); return {'statut': 'Refusée'}
    if res == 'suite': x.ecrit('comptes', c, 'Étape de validation'); _prevenir(x, c, 'comptes', f'Référencement de {c["nom"]} dans l’ERP', '#/comptes/' + c['id']); return {'etape': en_attente(c)['nom']}
    dem.update(statut='Validée', decide=iso()); x.ecrit('comptes', c, 'Référencement validé'); r = _referencer_erp.origine(x, {'id': c['id']}) or {}; c = x.get('comptes', c['id'])
    c['referencement']['statut'] = 'Référencé' if c.get('numeroERP') else 'Rejeté par l’ERP'; x.ecrit('comptes', c); x.notifie(dem['par'], f'{c["nom"]} : ' + (f'client {c["numeroERP"]} créé dans l’ERP' if c.get('numeroERP') else 'référencement rejeté par l’ERP, à corriger'), '#/comptes/' + c['id'])
    return {'statut': c['referencement']['statut'], **r}


@action
def circuits_en_cours(x, d=None):
    """Dossiers engagés dans un circuit : étape attendue, profils concernés, décisions déjà rendues."""
    interne(x); out = []
    for t, lib, ouvert, nomf in (('offres', 'Offre', lambda r: r['statut'] == 'En validation', lambda r: r['ref']), ('conventions', 'Convention', lambda r: r['statut'] == 'Validation', lambda r: r['ref']), ('penalites', 'Pénalité contestée', lambda r: r['statut'] == 'Contestée', lambda r: r['id']), ('majs', 'Coordonnées', lambda r: r['statut'] == 'À valider', lambda r: r['id']), ('comptes', 'Référencement ERP', lambda r: (r.get('referencement') or {}).get('statut') == 'En attente', lambda r: r['nom'])):
        if not x.peut(CIRCUITS[t][1], 'l'): continue
        for r in x.liste(t, ouvert):
            if not S.vue(x, t, r): continue
            c = r.get('circuit') or etapes_de(x, t, r); e = next((q for q in c if q['statut'] == 'En attente'), None)
            out.append({'type': t, 'id': r['id'], 'libelle': f'{lib} {nomf(r)}', 'compte': r['id'] if t == 'comptes' else r.get('compte'), 'etape': e and e['nom'], 'roles': e['roles'] if e else [], 'pourMoi': bool(e and x.peut(CIRCUITS[t][1], 'v') and _tient_le_role(x, e['roles'], CIRCUITS[t][1])), 'circuit': c})
    return out


# ================================================================== statuts paramétrables (16.10.002)
def statuts_ajoutes(x, objet): return {e['nom']: e for e in cfg(x, 'statuts') if e['objet'] == objet}


def _statut_reclamation(x, d):
    plus = statuts_ajoutes(x, 'reclamations'); s = d.get('statut')
    if s not in plus: return _statut_reclamation.origine(x, d)
    interne(x); x.exige('reclamations', 'm'); r = x.get('reclamations', d['id'])
    if r['statut'] in ('Résolue', 'Clôturée'): raise E('Une demande résolue ou clôturée ne change plus de statut de traitement.')
    if plus[s].get('motif') and not str(d.get('motif') or '').strip(): raise E('Ce statut demande un motif.')
    r['statut'] = s; r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': 'Statut : ' + s + (' (' + texte(d.get('motif'), 300) + ')' if d.get('motif') else ''), 'public': False, 'systeme': True}); x.ecrit('reclamations', r)


def _repondre(x, d):
    """Une réponse du demandeur relance l'instruction, y compris depuis un statut d'attente ajouté par le paramétrage."""
    r = _repondre.origine(x, d)
    if x.ext:
        q = x.get('reclamations', d['id']); e = statuts_ajoutes(x, 'reclamations').get(q['statut'])
        if e and e['phase'] == 'Attente du demandeur': q['statut'] = 'En instruction'; x.ecrit('reclamations', q)
    return r


@action
def statut_lead(x, d):
    """Pose sur un lead en cours un statut ajouté par le paramétrage, ou le remet en qualification."""
    interne(x); x.exige('leads', 'm'); l = x.get('leads', d['id']); plus = statuts_ajoutes(x, 'leads'); s = d.get('statut')
    if s not in plus and s != 'En qualification': raise E('Statut inconnu.')
    if l['statut'] in ('Converti', 'Non retenu'): raise E('Ce lead est déjà converti ou écarté.')
    if s in plus and plus[s].get('motif') and not str(d.get('motif') or '').strip(): raise E('Ce statut demande un motif.')
    l['statut'] = s; l.setdefault('parcours', []).append({'statut': s, 'date': iso(), 'par': x.user['id'], 'motif': texte(d.get('motif'), 300)}); x.ecrit('leads', l)


# ================================================================== bibliothèque de modèles : versions, droits d'usage, validation avant publication (16.04)
CANAUX_MODELE = ('E-mail', 'Courrier', 'Notification', 'Compte rendu', 'SMS')
CHAMPS_MODELE = {'societe': 'Raison sociale du compte', 'contact': 'Contact principal', 'responsable': 'Responsable du compte', 'reference': 'Référence du dossier', 'objet': 'Objet de la demande ou du dossier',
                 'periode': 'Période concernée', 'pdv': 'Point de vente', 'date': 'Date du jour', 'echeance': 'Date d’échéance', 'montant': 'Montant communiqué par l’ERP'}
MODELES_SYSTEME = {'M1': 'relances de déclaration', 'M2': 'accusés de réception', 'M3': 'relances d’assurance', 'M4': 'enquêtes de satisfaction', 'M5': 'relances de paiement'}


def _champs_ok(*textes):
    inconnus = sorted({k for t in textes for k in re.findall(r'\{(\w+)\}', t or '')} - set(CHAMPS_MODELE))
    if inconnus: raise E('Champ(s) non autorisé(s) : ' + ', '.join('{' + k + '}' for k in inconnus) + '. Champs admis : ' + ', '.join('{' + k + '}' for k in CHAMPS_MODELE) + '.')


def _usage_ok(x, m): return not m.get('usage') or x.user['role'] in m['usage']


@action
def modele_creer(x, d):
    """Crée un modèle à l'état de brouillon : rien n'est utilisable avant sa validation par une autre personne."""
    interne(x); x.exige('modeles', 'c'); canal = d.get('canal')
    if canal not in CANAUX_MODELE: raise E('Nature de modèle inconnue.')
    nom = texte(d.get('nom'), 80, 'Nommez le modèle.'); obj = texte(d.get('objet'), 200, 'Indiquez l’objet.'); txt = texte(d.get('texte'), 4000, 'Rédigez le texte.'); _champs_ok(obj, txt)
    if any(calculs.norme(m['nom']) == calculs.norme(nom) for m in x.liste('modeles')): raise E('Un modèle porte déjà ce nom.')
    us = [r for r in (d.get('usage') or []) if r in S.ROLES and r != 'concessionnaire']
    m = {'id': x.nid('M'), 'nom': nom, 'canal': canal, 'objet': '', 'texte': '', 'version': 0, 'statut': 'Brouillon', 'usage': us, 'versions': [], 'brouillon': {'objet': obj, 'texte': txt, 'par': x.user['id'], 'date': iso(), 'motif': 'Création', 'statut': 'En rédaction'}}
    x.ecrit('modeles', m); return {'id': m['id']}


@action
def modele_rediger(x, d):
    """Prépare une nouvelle version sans toucher à la version en service."""
    interne(x); x.exige('modeles', 'm'); m = x.get('modeles', d['id'])
    if m.get('statut') == 'Retiré': raise E('Ce modèle est retiré : remettez-le en service avant de le modifier.')
    obj = texte(d.get('objet'), 200, 'Indiquez l’objet.'); txt = texte(d.get('texte'), 4000, 'Rédigez le texte.'); _champs_ok(obj, txt)
    if obj == m['objet'] and txt == m['texte']: raise E('Le texte proposé est identique à la version en service.')
    m['brouillon'] = {'objet': obj, 'texte': txt, 'par': x.user['id'], 'date': iso(), 'motif': texte(d.get('motif'), 300, 'Indiquez le motif de la modification.'), 'statut': 'En rédaction'}; x.ecrit('modeles', m, 'Nouvelle version en préparation')


@action
def modele_soumettre(x, d):
    interne(x); x.exige('modeles', 'm'); m = x.get('modeles', d['id']); b = m.get('brouillon')
    if not b or b['statut'] != 'En rédaction': raise E('Aucune version en rédaction à soumettre.')
    b['statut'] = 'À valider'; b['soumis'] = iso(); x.ecrit('modeles', m, 'Soumission à validation')
    for r in ('marketing', 'directeur', 'admin'): x.notifie(r, f'Modèle « {m["nom"]} » à valider avant publication', '#/administration/modeles', 'action')


@action
def modele_publier(x, d):
    """Valide ou refuse la version soumise. La publication archive la version précédente ; le rédacteur ne valide pas son propre texte."""
    interne(x); x.exige('modeles', 'v'); m = x.get('modeles', d['id']); b = m.get('brouillon')
    if not b or b['statut'] != 'À valider': raise E('Aucune version n’attend de validation.')
    if b['par'] == x.user['id']: raise E('Le rédacteur d’une version ne peut pas la publier lui-même.', 403)
    if not d.get('ok'):
        b['statut'] = 'En rédaction'; b['avis'] = {'par': x.user['id'], 'date': iso(), 'commentaire': texte(d.get('commentaire'), 400, 'Indiquez ce qui est à reprendre.')}; x.ecrit('modeles', m, 'Version refusée')
        x.notifie(b['par'], f'Modèle « {m["nom"]} » : version à reprendre', '#/administration/modeles'); return
    m.setdefault('versions', [])
    if m.get('version'): m['versions'].append({'v': m['version'], 'objet': m['objet'], 'texte': m['texte'], 'jusquAu': iso(), **{k: m[k] for k in ('redacteur', 'publiePar', 'publieLe') if m.get(k)}})
    m.update(objet=b['objet'], texte=b['texte'], version=(m.get('version') or 0) + 1, statut='Publié', redacteur=b['par'], publiePar=x.user['id'], publieLe=iso(), motif=b.get('motif', ''), brouillon=None)
    x.ecrit('modeles', m, 'Publication'); x.notifie(b['par'], f'Modèle « {m["nom"]} » publié en version {m["version"]}', '#/administration/modeles')


@action
def modele_restaurer(x, d):
    """Reprend une ancienne version comme brouillon : elle repasse par la validation avant de revenir en service."""
    interne(x); x.exige('modeles', 'm'); m = x.get('modeles', d['id']); v = next((q for q in m.get('versions') or [] if str(q['v']) == str(d.get('v'))), None)
    if not v: raise E('Version introuvable.')
    m['brouillon'] = {'objet': v['objet'], 'texte': v['texte'], 'par': x.user['id'], 'date': iso(), 'motif': f'Retour à la version {v["v"]}', 'statut': 'En rédaction'}; x.ecrit('modeles', m, 'Reprise d’une version')


@action
def modele_service(x, d):
    """Retire un modèle du service ou l'y remet. Les modèles dont dépendent les envois automatiques restent en service."""
    interne(x); x.exige('modeles', 'v'); m = x.get('modeles', d['id']); actif = bool(d.get('actif'))
    if actif:
        if m.get('statut') != 'Retiré': raise E('Ce modèle n’est pas retiré.')
        m['statut'] = 'Publié' if m.get('version') else 'Brouillon'
    else:
        if m['id'] in MODELES_SYSTEME: raise E(f'Ce modèle sert aux {MODELES_SYSTEME[m["id"]]} automatiques : il ne peut pas être retiré.')
        if m.get('statut') != 'Publié': raise E('Seul un modèle publié peut être retiré.')
        m['statut'] = 'Retiré'; m['retrait'] = {'par': x.user['id'], 'date': iso(), 'motif': texte(d.get('motif'), 300, 'Indiquez le motif du retrait.')}
    x.ecrit('modeles', m, 'Remise en service' if actif else 'Retrait')


@action
def modele_usage(x, d):
    """Réserve l'usage d'un modèle à certains profils. Liste vide : tous les profils internes."""
    interne(x); x.exige('modeles', 'v'); m = x.get('modeles', d['id']); us = d.get('usage') or []
    if not isinstance(us, list) or not set(us) <= set(S.ROLES) - {'concessionnaire'}: raise E('Profils inconnus.')
    m['usage'] = sorted(us); x.ecrit('modeles', m, 'Droits d’usage')


def contexte_modele(x, d):
    """Valeurs des champs autorisés pour un compte et, s'il y en a un, un dossier : demande, facture ou convention."""
    c = x.get('comptes', d['compte']) if d.get('compte') else None
    if c is not None and not S.vue(x, 'comptes', c): raise E('Ce compte n’entre pas dans votre périmètre.', 403)
    v = {'date': date.today().strftime('%d/%m/%Y'), 'societe': c['nom'] if c else '', 'periode': jour()[:7]}
    if c:
        p = next((q for q in x.liste('contacts', lambda q: q['compte'] == c['id'] and q.get('statut') == 'Actif') if q.get('principal')), None); u = x.get('users', c.get('resp'), False) if c.get('resp') else None
        v.update(contact=p['nom'] if p else '', responsable=u['nom'] if u else '')
    for t, k in (('reclamations', 'reclamation'), ('factures', 'facture'), ('conventions', 'convention')):
        if not d.get(k): continue
        r = x.get(t, d[k])
        if not S.vue(x, t, r) or (c and r.get('compte') != c['id']): raise E('Ce dossier n’appartient pas au compte choisi.', 403)
        pdv = x.get('pdvs', r['pdv'], False) if r.get('pdv') else None
        if t == 'reclamations': v.update(reference=r['ref'], objet=r['objet'])
        if t == 'factures': v.update(reference=r['id'], montant=f"{r['ttc']:,.0f}".replace(',', ' ') + ' MAD TTC', echeance=date.fromisoformat(r['echeance']).strftime('%d/%m/%Y'), periode=r['periode'], objet='Facture ' + r['id'])
        if t == 'conventions': v.update(reference=r['ref'], objet=r['objet'], echeance=date.fromisoformat(r['fin'][:10]).strftime('%d/%m/%Y'))
        if pdv: v['pdv'] = pdv['enseigne']
    return v, c


@action
def modele_rendre(x, d):
    """Texte d'un modèle rempli avec les informations du CRM. `brouillon` montre la version en préparation à ceux qui la rédigent ou la valident."""
    interne(x); m = x.get('modeles', d['id']); br = bool(d.get('brouillon')) and m.get('brouillon')
    if br: x.exige('modeles', 'm')
    else:
        if m.get('statut') != 'Publié': raise E('Ce modèle n’est pas en service.')
        if not _usage_ok(x, m): raise E('Votre profil n’a pas l’usage de ce modèle.', 403)
    v, _ = contexte_modele(x, d); src = m['brouillon'] if br else m; f = lambda t: re.sub(r'\{(\w+)\}', lambda k: str(v.get(k[1], '')), t)
    vides = sorted({k for k in re.findall(r'\{(\w+)\}', src['objet'] + src['texte']) if not v.get(k)})
    return {'objet': f(src['objet']), 'texte': f(src['texte']), 'canal': m['canal'], 'vides': vides}


@action
def modele_utiliser(x, d):
    """Produit un message à partir d'un modèle publié, pour un compte. L'envoi est simulé ; le message rejoint la boîte d'envoi."""
    interne(x); x.exige('activites', 'c'); m = x.get('modeles', d['id'])
    if not d.get('compte'): raise E('Choisissez le compte destinataire.')
    r = modele_rendre(x, {**d, 'brouillon': False}); _, c = contexte_modele(x, d)
    if m['canal'] == 'Compte rendu': raise E('Un modèle de compte rendu se reprend dans une activité, il ne s’envoie pas.')
    if m['canal'] in ('E-mail', 'Courrier') and r['vides'] and not texte(d.get('texte')): raise E('Champ(s) sans valeur pour ce dossier : ' + ', '.join('{' + k + '}' for k in r['vides']) + '. Choisissez le dossier concerné.')
    msg = {'id': x.nid('MSG'), 'compte': c['id'], 'dest': c.get('email', ''), 'objet': r['objet'], 'texte': texte(d.get('texte'), 4000) or r['texte'], 'canal': m['canal'], 'date': iso(), 'statut': 'Simulé', 'lien': '#/comptes/' + c['id'], 'modele': m['id'], 'versionModele': m['version'], 'par': x.user['id']}
    x.ecrit('messages', msg); x.journal('modeles', m['id'], 'Usage', {'compte': c['nom'], 'version': m['version']}); return {'id': msg['id']}


# ================================================================== synthèse par rôle (16.05.002)
VUES = {'direction': 'Direction', 'aeroport': 'Responsable d’aéroport', 'portefeuille': 'Gestionnaire de portefeuille'}


def _mois(n=12, fin=None):
    a = date.fromisoformat((fin or jour())[:7] + '-01'); out = []
    for _ in range(n): a = (a - timedelta(days=1)).replace(day=1); out.append(a.isoformat()[:7])
    return out[::-1]


def _evo(a, b): return round(100 * (a - b) / b, 1) if b else None


@action
def perimetre_utilisateur(x, d):
    """Rattache un utilisateur interne à un ou plusieurs aéroports : sa synthèse s'ouvre sur ce périmètre."""
    interne(x); x.exige('users', 'm'); u = x.get('users', d['id']); A = {a['id'] for a in x.liste('aeroports')}; l = d.get('aeroports') or []
    if u.get('compte'): raise E('Le périmètre d’aéroports concerne les utilisateurs internes.')
    if not isinstance(l, list) or not set(l) <= A: raise E('Aéroport inconnu.')
    u['aeroports'] = sorted(l); x.ecrit('users', u, 'Périmètre d’aéroports')


@action
def synthese_role(x, d=None):
    """Indicateurs synthétiques selon le rôle : direction (réseau), responsable d'aéroport (un aéroport), gestionnaire de portefeuille (ses comptes)."""
    interne(x); d = d or {}; role = x.user['role']; mes = x.user.get('aeroports') or []
    vue = d.get('vue') or ('direction' if role in ('directeur', 'admin', 'consultation') else 'aeroport' if mes else 'portefeuille')
    if vue not in VUES: raise E('Vue inconnue.')
    if vue == 'direction' and role not in ('directeur', 'admin', 'consultation', 'marketing'): raise E('La synthèse de direction est réservée à la direction et au contrôle de gestion.', 403)
    A = {a['id']: a for a in x.liste('aeroports')}; aer = d.get('aeroport') or (mes[0] if mes else 'CMN'); qui = d.get('resp') or x.user['id']
    if vue == 'aeroport' and aer not in A: raise E('Aéroport inconnu.')
    if vue == 'aeroport' and mes and aer not in mes and role not in ('directeur', 'admin', 'consultation'): raise E('Cet aéroport n’entre pas dans votre périmètre.', 403)
    if vue == 'portefeuille' and qui != x.user['id'] and role not in ('directeur', 'admin', 'consultation') and (x.get('users', qui, False) or {}).get('superieur') != x.user['id']: raise E('Vous ne consultez que votre portefeuille et celui de votre équipe.', 403)
    comptes = [c for c in x.liste('comptes') if c.get('statut') != 'Fusionné' and S.vue(x, 'comptes', c)]
    if vue == 'portefeuille': comptes = [c for c in comptes if c.get('resp') == qui]
    ids = {c['id'] for c in comptes}; pdvs = [p for p in x.liste('pdvs') if (vue != 'aeroport' or p['aeroport'] == aer) and (vue != 'portefeuille' or p['compte'] in ids)]
    if vue == 'aeroport': ids = {p['compte'] for p in pdvs} | {c['id'] for c in comptes if c.get('aeroport') == aer}
    idp = {p['id'] for p in pdvs}; dans_ = lambda r: (vue == 'direction') or (r.get('aeroport') == aer if vue == 'aeroport' and r.get('aeroport') else r.get('compte') in ids)
    n = _mois(12); q = _mois(12, n[0] + '-01'); T = jour(); ok = {}
    def lit(t, dom=None):
        if not x.peut(dom or t, 'l'): ok[t] = False; return []
        ok[t] = True; return [r for r in x.liste(t) if S.vue(x, t, r)]
    V = [v for v in lit('ventes') if v['pdv'] in idp]; ca = lambda ms: sum(v['ca'] for v in V if v['mois'] in ms); can, caq = ca(set(n)), ca(set(q)); surf = sum(p.get('surface') or 0 for p in pdvs if p.get('statut') == 'Ouvert')
    conv = [c for c in lit('conventions') if dans_(c)]; actives = [c for c in conv if c['statut'] == 'En vigueur']; ech = [c for c in actives if c['fin'] <= dans(180)]
    opps = [o for o in lit('opps') if dans_(o) and o['etape'] not in ('Gagnée', 'Perdue')]; rec = [r for r in lit('reclamations') if dans_(r) and r['statut'] not in ('Résolue', 'Clôturée')]
    retard = [r for r in rec if datetime.fromisoformat(r['recue']) + timedelta(hours=r['delais'][1]) < datetime.now()]
    decl = [k for k in lit('declarations') if k['pdv'] in idp and k['statut'] in ('Attendue', 'En retard') and k['echeance'] < T]
    fact = [f for f in lit('factures') if f['compte'] in ids and (vue != 'aeroport' or f.get('pdv') in idp) and f['ttc'] - f.get('paye', 0) > 0 and f['echeance'] < T]
    esp = [e for e in lit('espaces') if vue == 'direction' or (vue == 'aeroport' and e['aeroport'] == aer) or (vue == 'portefeuille' and e.get('compte') in ids)]; loues = [e for e in esp if e['statut'] == 'Loué']
    risq = [r for r in lit('risques') if r['compte'] in ids and r['statut'] not in ('Clos', 'Écarté', 'Levé')]; act = [a for a in lit('activites') if a.get('statut') == 'Prévu' and a['date'][:10] < T and (a.get('compte') in ids if vue != 'direction' else True) and (vue != 'portefeuille' or a.get('resp') == qui)]
    mad = lambda v: round(v)
    K = [{'cle': 'ca', 'nom': 'Chiffre d’affaires des concessions, 12 mois', 'valeur': mad(can), 'unite': 'MAD', 'evolution': _evo(can, caq), 'lien': '#/performance', 'ok': ok.get('ventes')},
         {'cle': 'm2', 'nom': 'CA par m²', 'valeur': round(can / surf) if surf else None, 'unite': 'MAD', 'lien': '#/performance', 'ok': ok.get('ventes')},
         {'cle': 'pipeline', 'nom': 'Affaires en cours', 'valeur': len(opps), 'detail': f"{sum(o['montant'] for o in opps):,.0f}".replace(',', ' ') + ' MAD', 'lien': '#/opps', 'ok': ok.get('opps')},
         {'cle': 'pondere', 'nom': 'Prévision pondérée', 'valeur': mad(sum(o['montant'] * o.get('proba', 0) / 100 for o in opps)), 'unite': 'MAD', 'lien': '#/objectifs', 'ok': ok.get('opps')},
         {'cle': 'conventions', 'nom': 'Conventions en vigueur', 'valeur': len(actives), 'detail': f'{len(ech)} à échéance sous 6 mois', 'alerte': bool(ech), 'lien': '#/conventions', 'ok': ok.get('conventions')},
         {'cle': 'occupation', 'nom': 'Taux d’occupation des espaces', 'valeur': round(100 * len(loues) / len(esp)) if esp else None, 'unite': '%', 'detail': f'{len(esp) - len(loues)} espace(s) à commercialiser', 'lien': '#/espaces', 'ok': ok.get('espaces')},
         {'cle': 'demandes', 'nom': 'Demandes en cours', 'valeur': len(rec), 'detail': f'{len(retard)} hors délai', 'alerte': bool(retard), 'lien': '#/reclamations', 'ok': ok.get('reclamations')},
         {'cle': 'declarations', 'nom': 'Déclarations de CA en retard', 'valeur': len(decl), 'alerte': bool(decl), 'lien': '#/declarations', 'ok': ok.get('declarations')},
         {'cle': 'impayes', 'nom': 'Factures échues non réglées', 'valeur': len(fact), 'detail': f"{sum(f['ttc'] - f.get('paye', 0) for f in fact):,.0f}".replace(',', ' ') + ' MAD', 'alerte': bool(fact), 'lien': '#/campagnes/relances', 'ok': ok.get('factures')},
         {'cle': 'risques', 'nom': 'Comptes à risque', 'valeur': len({r['compte'] for r in risq}), 'alerte': any(r['niveau'] == 'Élevé' for r in risq), 'lien': '#/portefeuille/risques', 'ok': ok.get('risques')},
         {'cle': 'taches', 'nom': 'Tâches en retard', 'valeur': len(act), 'alerte': bool(act), 'lien': '#/activites', 'ok': ok.get('activites')}]
    ordre = {'direction': ['ca', 'm2', 'pondere', 'pipeline', 'occupation', 'conventions', 'impayes', 'risques', 'demandes', 'declarations'], 'aeroport': ['ca', 'm2', 'occupation', 'conventions', 'demandes', 'declarations', 'pipeline', 'risques'], 'portefeuille': ['ca', 'pipeline', 'pondere', 'conventions', 'risques', 'demandes', 'impayes', 'declarations', 'taches']}[vue]
    K = [k for c in ordre for k in K if k['cle'] == c and k['ok']]
    for k in K: k.pop('ok')
    mens = [{'mois': m, 'ca': ca({m}), 'avant': ca({q[i]})} for i, m in enumerate(n)] if ok.get('ventes') else []
    # ventilation propre à chaque rôle : par aéroport pour la direction, par zone pour l'aéroport, par compte pour le portefeuille
    E_ = {e['id']: e for e in x.liste('espaces')}; C = {c['id']: c for c in x.liste('comptes')}; g = {}
    for p in pdvs:
        k = p['aeroport'] if vue == 'direction' else (E_.get(p.get('espace')) or {}).get('zone', 'Zone non renseignée') if vue == 'aeroport' else p['compte']
        y = g.setdefault(k, {'cle': k, 'pdvs': 0, 'ca': 0, 'avant': 0, 'surface': 0}); y['pdvs'] += 1; y['surface'] += p.get('surface') or 0
    P = {p['id']: p for p in pdvs}
    for v in V:
        p = P[v['pdv']]; k = p['aeroport'] if vue == 'direction' else (E_.get(p.get('espace')) or {}).get('zone', 'Zone non renseignée') if vue == 'aeroport' else p['compte']
        if v['mois'] in n: g[k]['ca'] += v['ca']
        elif v['mois'] in q: g[k]['avant'] += v['ca']
    lib = lambda k: A[k]['nom'] if vue == 'direction' and k in A else C[k]['nom'] if vue == 'portefeuille' and k in C else k
    vent = sorted(({**y, 'nom': lib(y['cle']), 'evolution': _evo(y['ca'], y['avant']), 'm2': round(y['ca'] / y['surface']) if y['surface'] else None, 'lien': ('#/synthese/aeroport/' + y['cle']) if vue == 'direction' else ('#/comptes/' + y['cle']) if vue == 'portefeuille' else ''} for y in g.values()), key=lambda y: -y['ca']) if ok.get('ventes') else []
    alertes = [{'texte': f'Convention {c["ref"]} à échéance le {c["fin"][8:10]}/{c["fin"][5:7]}/{c["fin"][:4]}', 'lien': '#/conventions/' + c['id']} for c in sorted(ech, key=lambda c: c['fin'])[:5]] + [{'texte': f'Demande {r["ref"]} hors délai : {r["objet"]}', 'lien': '#/reclamations/' + r['id']} for r in retard[:5]] + [{'texte': f'Risque {r["niveau"].lower()} sur {C[r["compte"]]["nom"]}', 'lien': '#/portefeuille/risques'} for r in risq if r['niveau'] == 'Élevé' and r['compte'] in C][:5]
    equipe = [u for u in x.liste('users') if not u.get('compte') and u['actif'] and (u['id'] == x.user['id'] or u.get('superieur') == x.user['id'] or role in ('directeur', 'admin', 'consultation'))]
    return {'vue': vue, 'vues': [k for k in VUES if k != 'direction' or role in ('directeur', 'admin', 'consultation', 'marketing')], 'aeroport': aer if vue == 'aeroport' else None, 'aeroports': mes if mes and role not in ('directeur', 'admin', 'consultation') else sorted(A), 'resp': qui if vue == 'portefeuille' else None,
            'personnes': [{'id': u['id'], 'nom': u['nom']} for u in equipe if u['role'] in ('expert', 'directeur', 'portail', 'marketing') or u['id'] == x.user['id']], 'titre': VUES[vue] + (' : ' + A[aer]['nom'] if vue == 'aeroport' else ' : ' + (x.get('users', qui, False) or {}).get('nom', '') if vue == 'portefeuille' else ' : réseau'),
            'periode': [n[0], n[-1]], 'maj': iso(), 'indicateurs': K, 'mensuel': mens, 'ventilation': vent, 'axe': {'direction': 'Aéroport', 'aeroport': 'Zone commerciale', 'portefeuille': 'Compte'}[vue], 'alertes': alertes, 'comptes': len(ids), 'pdvs': len(pdvs)}


# ================================================================== reprise des conventions et des garanties (16.12.002)
def _importer(x, d):
    """Ajoute conventions et garanties au périmètre de la reprise, en gardant les références et les dates d'origine."""
    t = d.get('type')
    if t not in ('conventions', 'garanties'): return _importer.origine(x, d)
    interne(x); x.exige('conventions', 'c'); ok = []; rej = []; bon = lambda v: bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', v or ''))
    def nombre(v):
        try: return float(str(v).replace(' ', '').replace('\u202f', '').replace(',', '.'))
        except ValueError: return None
    noms = {calculs.norme(c['nom']): c for c in x.liste('comptes') if c.get('statut') != 'Fusionné'}; erp = {c['numeroERP']: c for c in x.liste('comptes') if c.get('numeroERP')}
    A = {a['id'] for a in x.liste('aeroports')}; ESP = {e['ref']: e for e in x.liste('espaces')}; CV = x.liste('conventions'); refs = {calculs.norme(v['ref']): v for v in CV}
    if t == 'conventions':
        STAT = {'En vigueur', 'Expirée', 'Résiliée', 'Suspendue'}; vus = set()
        for i, l in enumerate(d['lignes'][:2000]):
            r = {k: str(v).strip()[:300] for k, v in l.items() if k in ('ref', 'compte', 'objet', 'activite', 'aeroport', 'espace', 'debut', 'fin', 'loyer', 'taux', 'mg', 'statut', 'contratERP', 'signature') and str(v).strip()}; n = i + 2
            m = [k for k in ('ref', 'compte', 'objet', 'debut', 'fin', 'loyer') if not r.get(k)]
            if m: rej.append({'ligne': n, 'motif': 'Manquant : ' + ', '.join(m)}); continue
            c = erp.get(r['compte']) or noms.get(calculs.norme(r['compte'])); k = calculs.norme(r['ref'])
            if not c: rej.append({'ligne': n, 'motif': 'Compte inconnu : ' + r['compte'][:40]}); continue
            if k in refs or k in vus: rej.append({'ligne': n, 'motif': 'Référence déjà présente : ' + r['ref'][:40]}); continue
            if not bon(r['debut']) or not bon(r['fin']) or (r.get('signature') and not bon(r['signature'])): rej.append({'ligne': n, 'motif': 'Date illisible, attendue au format 2026-03-31'}); continue
            if r['fin'] <= r['debut']: rej.append({'ligne': n, 'motif': 'La date de fin précède la date de début'}); continue
            nb = {q: nombre(r.get(q, '0')) for q in ('loyer', 'taux', 'mg')}
            if None in nb.values() or nb['loyer'] < 0 or not 0 <= nb['taux'] <= 100 or nb['mg'] < 0: rej.append({'ligne': n, 'motif': 'Loyer, taux ou minimum garanti illisible'}); continue
            if r.get('aeroport') and r['aeroport'] not in A: rej.append({'ligne': n, 'motif': 'Aéroport inconnu : ' + r['aeroport'][:10]}); continue
            e = ESP.get(r.get('espace', ''))
            if r.get('espace') and not e: rej.append({'ligne': n, 'motif': 'Espace inconnu : ' + r['espace'][:30]}); continue
            st = r.get('statut') or ('En vigueur' if r['fin'] >= jour() else 'Expirée')
            if st not in STAT: rej.append({'ligne': n, 'motif': 'Statut inconnu : ' + st[:30] + '. Admis : ' + ', '.join(sorted(STAT))}); continue
            if e and st == 'En vigueur' and e.get('convention'): rej.append({'ligne': n, 'motif': f'L’espace {e["ref"]} porte déjà une convention en vigueur'}); continue
            vus.add(k)
            ok.append({'id': x.nid('CV'), 'ref': r['ref'], 'compte': c['id'], 'objet': r['objet'], 'activite': r.get('activite') or c.get('secteur', ''), 'aeroport': r.get('aeroport') or (e or {}).get('aeroport') or c.get('aeroport', ''), 'espace': e['id'] if e else None, 'pdv': None, 'debut': r['debut'], 'fin': r['fin'], 'statut': st, 'preavis': 90,
                       'conditions': [{'effet': r['debut'], 'loyer': nb['loyer'], 'taux': nb['taux'], 'mg': nb['mg'], 'indexation': 0, 'motif': 'Conditions reprises de l’ancien système'}], 'periodicite': 'Mensuelle', 'avenants': [], 'garanties': [], 'assurances': [], 'agrements': [], 'edl': [], 'contratERP': r.get('contratERP') or None, 'opp': None, 'derogations': '',
                       'validations': [{'par': x.user['id'], 'date': r.get('signature') or r['debut'], 'avis': 'Reprise', 'commentaire': 'Convention reprise de l’ancien système, référence et dates d’origine conservées'}], 'reprise': {'le': iso(), 'par': x.user['id'], 'reference': r['ref']}})
        if not d.get('blanc'):
            for v in ok: x.ecrit('conventions', v, 'Import')
        return {'acceptes': len(ok), 'rejets': rej, 'blanc': bool(d.get('blanc'))}
    NAT = {'Caution bancaire', 'Dépôt de garantie', 'Garantie à première demande', 'Autre garantie'}; STG = {'Constituée', 'Mobilisée', 'Restituée', 'Expirée'}; par = {}
    for i, l in enumerate(d['lignes'][:2000]):
        r = {k: str(v).strip()[:300] for k, v in l.items() if k in ('convention', 'nature', 'organisme', 'montant', 'constitution', 'fin', 'statut', 'reference') and str(v).strip()}; n = i + 2
        m = [k for k in ('convention', 'nature', 'montant', 'constitution') if not r.get(k)]
        if m: rej.append({'ligne': n, 'motif': 'Manquant : ' + ', '.join(m)}); continue
        v = refs.get(calculs.norme(r['convention']))
        if not v: rej.append({'ligne': n, 'motif': 'Convention inconnue : ' + r['convention'][:40] + '. Reprenez d’abord les conventions'}); continue
        if r['nature'] not in NAT: rej.append({'ligne': n, 'motif': 'Nature inconnue : ' + r['nature'][:30] + '. Admises : ' + ', '.join(sorted(NAT))}); continue
        mt = nombre(r['montant'])
        if mt is None or mt <= 0: rej.append({'ligne': n, 'motif': 'Montant illisible'}); continue
        if not bon(r['constitution']) or (r.get('fin') and not bon(r['fin'])): rej.append({'ligne': n, 'motif': 'Date illisible, attendue au format 2026-03-31'}); continue
        st = r.get('statut') or 'Constituée'
        if st not in STG: rej.append({'ligne': n, 'motif': 'Statut inconnu : ' + st[:30]}); continue
        cle = (v['id'], r['nature'], round(mt), r['constitution'])
        if cle in par or any(g['nature'] == r['nature'] and round(g['montant']) == round(mt) and (g.get('evenements') or [{}])[0].get('date', '')[:10] == r['constitution'] for g in v['garanties']): rej.append({'ligne': n, 'motif': 'Garantie déjà présente sur cette convention'}); continue
        par[cle] = {'nature': r['nature'], 'organisme': r.get('organisme', ''), 'montant': mt, 'fin': r.get('fin') or v['fin'], 'statut': st, 'reference': r.get('reference', ''), 'reprise': {'le': iso(), 'par': x.user['id']},
                    'evenements': [{'date': r['constitution'] + 'T09:00', 'type': 'Constitution', 'par': x.user['id'], 'motif': 'Garantie reprise de l’ancien système, date d’origine conservée', 'montant': None, 'document': None, 'resp': x.user['id']}]}
        ok.append(cle)
    if not d.get('blanc'):
        for cid in {k[0] for k in ok}:
            v = x.get('conventions', cid); v['garanties'] += [g for k, g in par.items() if k[0] == cid]; x.ecrit('conventions', v, 'Import')
    return {'acceptes': len(ok), 'rejets': rej, 'blanc': bool(d.get('blanc'))}


# ================================================================== trousse hors ligne et synchronisation (17.03.003, 17.09.001)
X.CONFIG.update({
 'horsLigne': ('Mode hors ligne du terminal', {'profils': ['expert', 'directeur', 'portail', 'marketing', 'admin'], 'comptesMax': 40, 'validiteJours': 3, 'ancienneteMaxJours': 15, 'essaisMax': 3}, lambda v: isinstance(v, dict)),
 'habitudes': ('Analyse des habitudes d’achat', {'profilsPassagers': ['admin', 'directeur', 'marketing'], 'minTickets': 30}, lambda v: isinstance(v, dict)),
})
TYPES_ECHANGE = ('Appel', 'Réunion', 'Visite', 'E-mail')


def _essai_hors_ligne(x, v, ctl, impact):
    nb = lambda k, a, b: isinstance(v.get(k), (int, float)) and not isinstance(v.get(k), bool) and a <= v[k] <= b
    ok = isinstance(v.get('profils'), list) and set(v['profils']) <= set(S.ROLES) - {'concessionnaire'}; ctl(ok, 'La trousse hors ligne est réservée à des profils internes existants')
    ctl(nb('comptesMax', 5, 200), 'La trousse emporte de 5 à 200 comptes'); ctl(nb('validiteJours', 1, 14), 'La trousse reste lisible de 1 à 14 jours'); ctl(nb('ancienneteMaxJours', 1, 60), 'Une saisie préparée hors ligne est acceptée pendant 1 à 60 jours'); ctl(nb('essaisMax', 1, 10), 'De 1 à 10 essais de transmission avant de demander une correction')
    if ok: impact.append(f'{sum(1 for u in x.liste("users") if u["actif"] and u["role"] in v["profils"])} utilisateur(s) pourront préparer une trousse hors ligne')


def _essai_habitudes(x, v, ctl, impact):
    ok = isinstance(v.get('profilsPassagers'), list) and set(v['profilsPassagers']) <= set(S.ROLES) - {'concessionnaire'}; ctl(ok, 'Les axes liés aux passagers sont ouverts à des profils internes existants')
    ctl(isinstance(v.get('minTickets'), (int, float)) and not isinstance(v.get('minTickets'), bool) and 10 <= v['minTickets'] <= 1000, 'Le seuil de confidentialité va de 10 à 1 000 tickets par case')
    if ok: impact.append(f'{len(v["profilsPassagers"])} profil(s) verront les axes vol, compagnie, destination et nationalité')


X.ESSAIS.update({'horsLigne': _essai_hors_ligne, 'habitudes': _essai_habitudes})


def _vue(x, t, r):
    if t in ('synchros', 'trousses') and r.get('user') != x.user['id'] and not x.peut('users', 'l'): return None
    return _vue.origine(x, t, r)


@action
def trousse_terrain(x, d=None):
    """Jeu de données limité, emporté sur le terminal pour être consulté sans réseau : les comptes de l'utilisateur, leurs contacts et points de vente, son agenda et ses demandes."""
    interne(x); K = cfg(x, 'horsLigne'); u = x.user
    if u['role'] not in K['profils'] or not x.peut('comptes', 'l'): raise E('Votre profil n’emporte pas de données hors ligne.', 403)
    rec = [q['lien'].split('/')[-1] for q in (x.get('prefs', 'PF-' + u['id'], False) or {}).get('recents', []) if q.get('type') == 'comptes']
    C = [c for c in x.liste('comptes') if c.get('statut') != 'Fusionné' and S.vue(x, 'comptes', c) and (c.get('resp') == u['id'] or c['id'] in rec)]
    C = sorted(C, key=lambda c: (c.get('resp') != u['id'], c['nom']))[:int(K['comptesMax'])]; ids = {c['id'] for c in C}
    A = {a['id']: a['nom'] for a in x.liste('aeroports')}; lim = dans(14)
    t = {'user': {'id': u['id'], 'nom': u['nom']}, 'preparee': iso(), 'expire': (datetime.now() + timedelta(days=int(K['validiteJours']))).isoformat(timespec='minutes'), 'typesEchange': list(TYPES_ECHANGE), 'essaisMax': int(K['essaisMax']),
         'comptes': [{k: c.get(k, '') for k in ('id', 'nom', 'secteur', 'statut', 'categorie', 'ville', 'adresse', 'tel', 'email')} for c in C],
         'contacts': [{k: p.get(k, '') for k in ('id', 'compte', 'nom', 'fonction', 'tel', 'email')} for p in x.liste('contacts', lambda p: p['compte'] in ids and p.get('statut') == 'Actif')],
         'pdvs': [{'id': p['id'], 'compte': p['compte'], 'enseigne': p['enseigne'], 'aeroport': A.get(p['aeroport'], p['aeroport']), 'activite': p['activite'], 'horaires': p.get('horaires', '')} for p in x.liste('pdvs', lambda p: p['compte'] in ids)],
         'conventions': [{'ref': v['ref'], 'compte': v['compte'], 'objet': v['objet'], 'fin': v['fin'], 'statut': v['statut']} for v in x.liste('conventions', lambda v: v['compte'] in ids)] if x.peut('conventions', 'l') else [],
         'agenda': sorted(({k: a.get(k, '') for k in ('id', 'type', 'objet', 'date', 'compte')} for a in x.liste('activites', lambda a: a.get('resp') == u['id'] and a.get('statut') == 'Prévu' and a['date'][:10] <= lim)), key=lambda a: a['date'])[:60],
         'demandes': [{k: r.get(k, '') for k in ('id', 'ref', 'objet', 'priorite', 'statut', 'compte')} for r in x.liste('reclamations', lambda r: r.get('resp') == u['id'] and r['statut'] not in ('Résolue', 'Clôturée'))] if x.peut('reclamations', 'l') else []}
    vol = {k: len(t[k]) for k in ('comptes', 'contacts', 'pdvs', 'conventions', 'agenda', 'demandes')}
    x.ecrit('trousses', {'id': 'TR-' + u['id'], 'user': u['id'], 'preparee': t['preparee'], 'expire': t['expire'], 'volumes': vol, 'terminal': texte((d or {}).get('terminal'), 120)}, 'Préparation de la trousse'); t['volumes'] = vol; return t


def _une_operation(x, op, K):
    typ = op.get('type'); v = op.get('donnees') or {}; prep = str(op.get('prepare') or '')
    try: quand = datetime.fromisoformat(prep[:16])
    except ValueError: raise E('Date de préparation illisible.')
    if quand > datetime.now() + timedelta(hours=26): raise E('La date de préparation est dans le futur : vérifiez l’horloge du terminal.')
    if quand < datetime.now() - timedelta(days=int(K['ancienneteMaxJours'])): raise Definitif(f'Saisie préparée il y a plus de {K["ancienneteMaxJours"]} jours : elle n’est plus reprise automatiquement. Ressaisissez-la après vérification.')
    c = x.get('comptes', v.get('compte'), False) if v.get('compte') else None; note = ''
    if not c: raise E('Le compte de cette saisie n’existe plus.')
    if c.get('statut') == 'Fusionné' and c.get('fusionneDans'): c = x.get('comptes', c['fusionneDans']); note = f'Compte fusionné entre-temps : saisie rattachée à {c["nom"]}.'
    if not S.vue(x, 'comptes', c): raise E('Ce compte n’entre plus dans votre périmètre.')
    ct = x.get('contacts', v['contact'], False) if v.get('contact') else None
    if v.get('contact') and (not ct or ct['compte'] != c['id']): ct = None; note = (note + ' Contact introuvable : saisie rattachée au compte seul.').strip()
    base = {'compte': c['id'], 'contact': ct['id'] if ct else None, 'date': prep[:16], 'statut': 'Fait', 'priorite': 'Moyenne', 'canal': 'Terrain', 'lien': '', 'resp': x.user['id'], 'horsLigne': {'prepare': prep[:16], 'synchronise': iso(), 'cle': op['cle']}}
    if typ == 'echange':
        if v.get('type') not in TYPES_ECHANGE: raise E('Type d’échange inconnu.')
        a = S.creer(x, 'activites', {**base, 'type': v['type'], 'objet': texte(v.get('objet'), 200, 'L’objet de l’échange manque.'), 'resultat': texte(v.get('resultat'), 300), 'compteRendu': texte(v.get('compteRendu'), 4000)})
    elif typ == 'note':
        parts = [(l, texte(v.get(k), 1500)) for k, l in (('constats', 'Constats'), ('decisions', 'Décisions'), ('besoins', 'Besoins exprimés'))]
        if not any(p[1] for p in parts) and not v.get('actions'): raise E('La note est vide.')
        actions = [texte(q, 200) for q in (v.get('actions') or [])[:10] if texte(q, 200)]
        a = S.creer(x, 'activites', {**base, 'type': 'Visite', 'objet': 'Note de terrain : ' + c['nom'], 'resultat': 'Note saisie sur le terrain', 'compteRendu': '\n\n'.join(f'{l} :\n{t}' for l, t in parts if t) + ('\n\nActions à mener :\n' + '\n'.join('- ' + q for q in actions) if actions else '')})
        for q in actions: S.creer(x, 'activites', {'type': 'Tâche', 'objet': q, 'compte': c['id'], 'date': dans(7) + 'T09:00', 'statut': 'Prévu', 'priorite': 'Moyenne', 'resultat': '', 'compteRendu': '', 'lien': '#/activites/' + a['id'], 'canal': 'Terrain', 'resp': x.user['id']})
    else: raise Definitif('Nature de saisie inconnue.')
    return a, note


class Definitif(Exception):
    """Erreur qu'un nouvel essai ne corrigera pas : la saisie est rejetée."""


@action
def synchroniser(x, d):
    """Reçoit les saisies préparées hors ligne. Chaque saisie est traitée seule : une erreur n'empêche pas les autres, et une saisie déjà reçue n'est jamais créée deux fois."""
    interne(x); x.exige('activites', 'c'); K = cfg(x, 'horsLigne'); ops = d.get('operations')
    if not isinstance(ops, list) or not ops: raise E('Aucune saisie à transmettre.')
    if len(ops) > 50: raise E('Cinquante saisies au plus par transmission.')
    out = []
    for op in ops:
        cle = str((op or {}).get('cle') or '')
        if not isinstance(op, dict) or not re.fullmatch(r'[\w-]{8,60}', cle): out.append({'cle': cle[:60], 'statut': 'Rejetée', 'message': 'Saisie illisible.'}); continue
        s = x.get('synchros', 'SY-' + cle, False)
        if s and s['user'] != x.user['id']: out.append({'cle': cle, 'statut': 'Rejetée', 'message': 'Cette saisie appartient à un autre utilisateur.'}); continue
        if s and s['statut'] in ('Réussie', 'Rejetée', 'Abandonnée'): out.append({'cle': cle, 'statut': s['statut'], 'message': s.get('message') or 'Saisie déjà reçue.', 'lien': s.get('lien', ''), 'deja': True}); continue
        s = s or {'id': 'SY-' + cle, 'cle': cle, 'user': x.user['id'], 'type': str(op.get('type'))[:20], 'prepare': str(op.get('prepare'))[:16], 'essais': 0, 'resume': texte((op.get('donnees') or {}).get('objet') or 'Note de terrain', 120)}
        s['essais'] += 1; s['recu'] = iso(); avant = {t: dict(v) for t, v in x.change.items()}; S.BD.execute('SAVEPOINT saisie')
        try:
            a, note = _une_operation(x, op, K); S.BD.execute('RELEASE saisie'); s.update(statut='Réussie', message=note or 'Enregistrée dans l’historique du compte.', lien='#/activites/' + a['id'])
        except (S.Erreur, Definitif, KeyError, TypeError, ValueError) as err:
            S.BD.execute('ROLLBACK TO saisie'); S.BD.execute('RELEASE saisie'); x.change.clear(); x.change.update(avant)
            dfn = isinstance(err, Definitif); msg = str(err) if isinstance(err, (S.Erreur, Definitif)) else 'Saisie incomplète ou illisible.'
            s.update(statut='Rejetée' if dfn else 'À corriger' if s['essais'] >= int(K['essaisMax']) else 'En erreur', message=msg, lien='')
        x.ecrit('synchros', s, 'Synchronisation'); out.append({'cle': cle, 'statut': s['statut'], 'message': s['message'], 'lien': s.get('lien', ''), 'essais': s['essais']})
    return {'resultats': out, 'reussies': sum(1 for r in out if r['statut'] == 'Réussie'), 'erreurs': sum(1 for r in out if r['statut'] in ('En erreur', 'À corriger')), 'rejetees': sum(1 for r in out if r['statut'] == 'Rejetée')}


@action
def abandonner_saisie(x, d):
    """Renonce à une saisie préparée hors ligne que le serveur n'a pas pu reprendre."""
    interne(x); s = x.get('synchros', 'SY-' + str(d.get('cle')), False)
    if not s or s['user'] != x.user['id']: raise E('Saisie introuvable.', 404)
    if s['statut'] == 'Réussie': raise E('Cette saisie est déjà enregistrée.')
    s.update(statut='Abandonnée', message='Abandonnée par son auteur', abandon=iso()); x.ecrit('synchros', s, 'Abandon')


# ================================================================== habitudes d'achat croisées (14.03.001), zones chaudes et froides (14.01.002)
AXES = {'mois': 'Mois', 'jour': 'Jour de la semaine', 'plage': 'Plage horaire', 'categorie': 'Catégorie de produits', 'marque': 'Marque', 'produit': 'Produit', 'pdv': 'Point de vente', 'zone': 'Zone commerciale', 'aeroport': 'Aéroport',
        'vol': 'Vol', 'compagnie': 'Compagnie aérienne', 'destination': 'Destination', 'nationalite': 'Nationalité'}
PASSAGERS = {'vol', 'compagnie', 'destination', 'nationalite'}
JOURS = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
PLAGES = [('05 h – 09 h', range(5, 9)), ('09 h – 12 h', range(9, 12)), ('12 h – 15 h', range(12, 15)), ('15 h – 19 h', range(15, 19)), ('19 h – 23 h', range(19, 23)), ('23 h – 05 h', [23, 0, 1, 2, 3, 4])]
MAISONS = ['Maison Atlas', 'Comptoir du Rif', 'Atelier Oasis', 'Signature Sahara']
COMPAGNIES = ['Atlas Lignes', 'Maghreb Jet', 'Ciel d’Europe', 'Golfe Aérien', 'Trans Sahel']
DESTINATIONS = ['Paris', 'Madrid', 'Londres', 'Bruxelles', 'Istanbul', 'Dubaï', 'Dakar', 'Montréal']


def _h(*a): return int(hashlib.md5('|'.join(map(str, a)).encode()).hexdigest()[:8], 16) / 0xffffffff


def _norme(l):
    s = sum(p for _, p in l) or 1; return [(k, p / s) for k, p in l]


def _repartition(axe, pdv, famille, an, pr, esp):
    """Parts de la vente d'une famille dans un point de vente selon un axe simulé. Stable d'un appel à l'autre ; `an` fait vivre la tendance d'une année sur l'autre."""
    a = pdv['aeroport']; act = pdv['activite']
    if axe == 'jour': return _norme([(JOURS[i], p * (.93 + .14 * _h('j', a, i, an))) for i, p in enumerate(pr['jours'])])
    if axe == 'plage': hr = pr['heures'].get(act) or next(iter(pr['heures'].values())); return _norme([(n, sum(hr[h] for h in hs) * (.9 + .2 * _h('p', a, n, an))) for n, hs in PLAGES])
    if axe == 'marque': k = int(_h('m', famille) * 4); return _norme([(f'{MAISONS[(k + i) % 4]} ({famille})', [.5, .32, .18][i] * (.85 + .3 * _h('mq', famille, i, an))) for i in range(3)])
    if axe == 'produit':
        import actions_v3d
        return _norme([(q['article'], q['part'] * (.9 + .2 * _h('ar', q['article'], an))) for q in actions_v3d.articles(famille)])
    if axe == 'compagnie': return _norme([(c, (.1 + _h('c', a, c)) * (.9 + .2 * _h('c', a, c, an))) for c in COMPAGNIES])
    if axe == 'destination': return _norme([(q, (.08 + _h('d', a, q)) * (.88 + .24 * _h('d', a, q, an))) for q in DESTINATIONS])
    if axe == 'vol': return _norme([(f'{COMPAGNIES[i % 5][:2].upper()} {200 + int(_h("v", a, i) * 700)} vers {DESTINATIONS[int(_h("vd", a, i) * 8) % 8]}', (.06 + _h('vp', a, i)) * (.9 + .2 * _h('vp', a, i, an))) for i in range(8)])
    if axe == 'nationalite': return _norme([(n, p * (.85 + .3 * _h('n', a, n, an)) * (.9 + .2 * _h('nf', famille, n))) for n, p in pr['nationalites']])
    if axe == 'mois': return None
    return [({'categorie': famille, 'pdv': pdv['enseigne'] + ', ' + a, 'zone': (esp.get(pdv.get('espace')) or {}).get('zone', 'Zone non renseignée'), 'aeroport': a}[axe], 1.0)]


@action
def habitudes_achat(x, d=None):
    """Croise deux axes des ventes sur 12 mois et compare aux 12 mois précédents. Résultats agrégés : aucune ligne ne décrit un passager, et les cases trop peu fournies sont masquées."""
    interne(x); x.exige('ventes', 'l'); d = d or {}; K = cfg(x, 'habitudes'); li = d.get('ligne') or 'categorie'; co = d.get('colonne') or ''
    if li not in AXES or (co and co not in AXES) or li == co: raise E('Choisissez deux axes différents.')
    pas = {li, co} & PASSAGERS
    if pas and x.user['role'] not in K['profilsPassagers']: raise E('Les axes liés aux passagers (vol, compagnie, destination, nationalité) sont réservés aux profils autorisés.', 403)
    pr = x.get('params', 'profils'); esp = {e['id']: e for e in x.liste('espaces')}; A = {a['id']: a['nom'] for a in x.liste('aeroports')}
    P = {p['id']: p for p in x.liste('pdvs') if (not d.get('aeroport') or p['aeroport'] == d['aeroport']) and (not d.get('activite') or p['activite'] == d['activite']) and (not pas or p['activite'] == 'Duty free')}
    n = _mois(12); q = _mois(12, n[0] + '-01'); sn, sq = set(n), set(q); cel = {}; tk = {}; avant = {}; cache = {}
    def parts(axe, p, f, an, m):
        if not axe: return [('', 1.0)]
        if axe == 'mois': return [(m, 1.0)]
        k = (axe, p['id'], f, an)
        if k not in cache: cache[k] = _repartition(axe, p, f, an, pr, esp)
        return cache[k]
    for v in x.liste('ventes'):
        p = P.get(v['pdv']); cur = v['mois'] in sn
        if not p or not (cur or v['mois'] in sq): continue
        tot = sum(z[2] for z in v['prod']) or 1
        for f, _, ca in v['prod']:
            if d.get('categorie') and f != d['categorie']: continue
            t = v.get('tickets', 0) * ca / tot
            for a, pa in parts(li, p, f, 1 if cur else 0, v['mois'] if cur else n[q.index(v['mois'])]):
                if not cur: avant[a] = avant.get(a, 0) + ca * pa; continue
                for b, pb in parts(co, p, f, 1, v['mois']):
                    w = pa * pb * ((.8 + .4 * _h('x', a, b)) if co and li != 'mois' and co != 'mois' else 1)
                    cel[(a, b)] = cel.get((a, b), 0) + ca * w; tk[(a, b)] = tk.get((a, b), 0) + t * w
    if li == 'aeroport' or co == 'aeroport': nomme = lambda k: A.get(k, k)
    else: nomme = lambda k: k
    tl = {}; tc = {}
    for (a, b), v in cel.items(): tl[a] = tl.get(a, 0) + v; tc[b] = tc.get(b, 0) + v
    ordre = sorted(tl, key=(lambda k: k) if li == 'mois' else (lambda k: JOURS.index(k)) if li == 'jour' else (lambda k: [z[0] for z in PLAGES].index(k)) if li == 'plage' else (lambda k: -tl[k]))[:30]
    cols = sorted(tc, key=(lambda k: k) if co == 'mois' else (lambda k: JOURS.index(k)) if co == 'jour' else (lambda k: [z[0] for z in PLAGES].index(k)) if co == 'plage' else (lambda k: -tc[k]))[:12] if co else []
    mini = int(K['minTickets']); masq = 0; lignes = []; total = sum(tl.values())
    for a in ordre:
        c = {}
        for b in cols:
            if tk.get((a, b), 0) < mini: c[nomme(b)] = None; masq += (a, b) in cel
            else: c[nomme(b)] = round(cel[(a, b)])
        peu = sum(tk.get((a, b), 0) for b in (cols or [''])) < mini
        lignes.append({'cle': nomme(a), 'ca': None if peu else round(tl[a]), 'part': None if peu else round(100 * tl[a] / total, 1) if total else None, 'avant': None if peu else round(avant.get(a, 0)), 'evolution': None if peu else _evo(tl[a], avant.get(a, 0)), 'cellules': c}); masq += peu and not cols
    if pas: x.journal('habitudes', li + ('×' + co if co else ''), 'Consultation', {'axes passagers': sorted(pas), 'aeroport': d.get('aeroport') or 'tous'})
    return {'ligne': li, 'colonne': co, 'axes': {k: v for k, v in AXES.items() if k not in PASSAGERS or x.user['role'] in K['profilsPassagers']}, 'passagers': sorted(PASSAGERS), 'colonnes': [nomme(b) for b in cols], 'lignes': lignes, 'total': round(total), 'masquees': masq, 'minTickets': mini, 'periode': [n[0], n[-1]], 'precedente': [q[0], q[-1]],
            'perimetre': 'Achats avec carte d’embarquement ou passeport, points de vente hors taxes' if pas else 'Tous les points de vente du périmètre'}


@action
def frequentation_zones(x, d=None):
    """Fréquentation et ventes par zone commerciale et par mois : zones chaudes et froides, et potentiel des zones très fréquentées qui vendent peu."""
    interne(x); x.exige('ventes', 'l'); d = d or {}; fr = x.get('params', 'profils')['frequentation']; A = [a for a in x.liste('aeroports') if not d.get('aeroport') or a['id'] == d['aeroport']]
    nb = int(d.get('mois') or 12)
    if nb not in (1, 3, 6, 12): raise E('Période inconnue.')
    ms = _mois(nb); esp = {e['id']: e for e in x.liste('espaces')}; P = x.liste('pdvs'); out = []; V = {}
    for v in x.liste('ventes'):
        if v['mois'] in ms: V[v['pdv']] = V.get(v['pdv'], 0) + v['ca']
    for a in A:
        for z, part in fr.get(a['id'], {}).items():
            pp = [p for p in P if p['aeroport'] == a['id'] and (esp.get(p.get('espace')) or {}).get('zone') == z]; pas = sum(a['pax'].get(m, 0) for m in ms) * part; ca = sum(V.get(p['id'], 0) for p in pp)
            out.append({'aeroport': a['id'], 'nomAeroport': a['nom'], 'zone': z, 'passages': round(pas), 'pdvs': len(pp), 'surface': sum(p.get('surface') or 0 for p in pp), 'ca': round(ca), 'parPassage': round(ca / pas, 2) if pas else None, 'mensuel': [round(a['pax'].get(m, 0) * part) for m in ms]})
    for a in {o['aeroport'] for o in out}:
        l = [o for o in out if o['aeroport'] == a]; moy = sum(o['passages'] for o in l) / len(l); pp = [o['parPassage'] for o in l if o['pdvs'] and o['parPassage'] is not None]; ref = sum(pp) / len(pp) if pp else 0
        for o in l:
            o['indice'] = round(100 * o['passages'] / moy) if moy else None; o['chaleur'] = 'Zone chaude' if o['indice'] and o['indice'] >= 115 else 'Zone froide' if o['indice'] is not None and o['indice'] <= 70 else 'Zone moyenne'
            o['lecture'] = 'Sans point de vente : emplacement à étudier' if not o['pdvs'] and o['chaleur'] == 'Zone chaude' else 'Sans point de vente' if not o['pdvs'] else 'Potentiel à exploiter : forte fréquentation, ventes faibles par passage' if o['chaleur'] == 'Zone chaude' and ref and o['parPassage'] < ref * .7 else 'Bien valorisée' if ref and o['parPassage'] >= ref else 'Dans la moyenne'
    return {'mois': ms, 'zones': sorted(out, key=lambda o: (o['nomAeroport'], -o['passages'])), 'source': 'Passages estimés à partir du trafic ; ils viendront des systèmes de comptage ou de vidéo-analytique'}


# ================================================================== motif des demandes (12.09.001)
MOTIFS_DEMANDE = ['Panne ou défaut technique', 'Accès et logistique', 'Écart de facturation', 'Document contractuel', 'Prix et affichage', 'Attente et accueil', 'Qualité du produit ou du service', 'Information pratique', 'Autre motif']
X.CONFIG['listes'][1].setdefault('motifsDemande', list(MOTIFS_DEMANDE))


def motifs_demande(x): return cfg(x, 'listes').get('motifsDemande') or list(MOTIFS_DEMANDE)


@action
def classer_demande(x, d):
    """Rattache une demande à un motif de la liste de référence, pour suivre les motifs récurrents."""
    interne(x); x.exige('reclamations', 'm'); r = x.get('reclamations', d['id']); m = d.get('motif')
    if m not in motifs_demande(x): raise E('Motif inconnu.')
    r['motif'] = m; r['fil'].append({'date': iso(), 'par': x.user['id'], 'texte': 'Motif : ' + m, 'public': False, 'systeme': True}); x.ecrit('reclamations', r)


@action
def corriger_demande(x, d):
    """Action corrective décidée à la suite d'une demande : ce qui est fait, par qui, pour quand, et où elle en est."""
    interne(x); x.exige('reclamations', 'm'); r = x.get('reclamations', d['id']); l = r.setdefault('correctives', [])
    if d.get('index') in (None, ''):
        us = x.get('users', d.get('resp') or x.user['id'], False)
        if not us or us.get('compte'): raise E('Choisissez un responsable interne.')
        l.append({'action': texte(d.get('action'), 300, 'Décrivez l’action corrective.'), 'resp': us['id'], 'echeance': ok_date(d.get('echeance') or dans(15), 'échéance'), 'statut': 'À faire', 'cree': iso(), 'par': x.user['id']})
        x.notifie(us['id'], f'Action corrective à mener sur {r["ref"]}', '#/reclamations/' + r['id'], 'action')
    else:
        try: a = l[int(d['index'])]
        except (ValueError, IndexError): raise E('Action introuvable.')
        if d.get('statut') not in ('À faire', 'En cours', 'Terminée', 'Abandonnée'): raise E('Avancement inconnu.')
        a['statut'] = d['statut']; a['suivi'] = texte(d.get('suivi'), 300); a['maj'] = iso()
    x.ecrit('reclamations', r)


# ================================================================== états de reporting standard (05.07, 06.08, 08.05, 08.07, 12.09, 13.10)
ETATS_STD = {'commercial': ('Performance commerciale', 'opps', {'activite': 'Activité', 'aeroport': 'Aéroport', 'equipe': 'Équipe commerciale', 'portefeuille': 'Portefeuille', 'etape': 'Étape', 'mois': 'Mois de clôture'}),
             'leads': ('Leads et conversion', 'leads', {'source': 'Source', 'activite': 'Activité', 'resp': 'Responsable', 'aeroport': 'Aéroport', 'mois': 'Mois de réception'}),
             'opportunites': ('Opportunités commerciales', 'opps', {'resp': 'Responsable', 'activite': 'Activité', 'aeroport': 'Aéroport', 'source': 'Source', 'etape': 'Étape'}),
             'demandes': ('Demandes et réclamations', 'reclamations', {'categorie': 'Catégorie', 'motif': 'Motif', 'priorite': 'Priorité', 'statut': 'Statut', 'equipe': 'Équipe', 'resp': 'Responsable', 'aeroport': 'Aéroport', 'canal': 'Canal', 'mois': 'Mois de réception'}),
             'marketing': ('Campagnes et événements', 'campagnes', {'canal': 'Canal', 'segment': 'Segment ciblé', 'type': 'Type de campagne', 'statut': 'Statut', 'activite': 'Activité ciblée', 'mois': 'Mois de lancement'})}


def _col(k, l, t='n'): return {'k': k, 'l': l, 't': t}


def _fr(d): return f'{d[8:10]}/{d[5:7]}/{d[:4]}'


def _noms(x):
    U = {u['id']: u for u in x.liste('users')}; A = {a['id']: a['nom'] for a in x.liste('aeroports')}; C = {c['id']: c['nom'] for c in x.liste('comptes')}
    def equipe(uid):
        u = U.get(uid); ch = U.get(u.get('superieur')) if u else None
        return ('Équipe de ' + ch['nom']) if ch else ('Équipe de ' + u['nom']) if u else 'Sans équipe'
    return U, A, C, equipe


def _commercial(x, du, au, axe, f):
    U, A, C, equipe = _noms(x); T = jour(); O = [o for o in x.liste('opps') if S.vue(x, 'opps', o) and all(not f.get(k) or o.get(k) == f[k] for k in ('aeroport', 'activite', 'resp'))]
    nj = (date.fromisoformat(au) - date.fromisoformat(du)).days; p0 = (date.fromisoformat(du) - timedelta(days=nj + 1)).isoformat()
    fin = lambda o: o['historique'][-1]['date'][:10] if o.get('historique') else o.get('cree', T); ouv = lambda o: o['etape'] not in ('Gagnée', 'Perdue')
    cle = lambda o: {'activite': o.get('activite'), 'aeroport': A.get(o.get('aeroport'), o.get('aeroport')), 'equipe': equipe(o.get('resp')), 'portefeuille': (U.get(o.get('resp')) or {}).get('nom'), 'etape': o['etape'], 'mois': (o['cloture'] if ouv(o) else fin(o))[:7]}[axe] or 'Non renseigné'
    g = {}
    for o in O:
        gagne = o['etape'] == 'Gagnée' and du <= fin(o) <= au; perdu = o['etape'] == 'Perdue' and du <= fin(o) <= au; avant = o['etape'] == 'Gagnée' and p0 <= fin(o) < du
        if not (ouv(o) or gagne or perdu or avant): continue
        y = g.setdefault(cle(o), {'cle': cle(o), 'ouvertes': 0, 'montant': 0, 'pondere': 0, 'retard': 0, 'gagnees': 0, 'gagne': 0, 'avant': 0, 'perdues': 0, '_ids': []}); y['_ids'].append(o['id'])
        if ouv(o): y['ouvertes'] += 1; y['montant'] += o['montant']; y['pondere'] += o['montant'] * o.get('proba', 0) / 100; y['retard'] += o['cloture'] < T
        y['gagnees'] += gagne; y['gagne'] += o['montant'] if gagne else 0; y['avant'] += o['montant'] if avant else 0; y['perdues'] += perdu
    for y in g.values(): c = y['gagnees'] + y['perdues']; y['reussite'] = round(100 * y['gagnees'] / c) if c else None; y['evolution'] = _evo(y['gagne'], y['avant']); y['pondere'] = round(y['pondere']); y['_type'] = 'opps'
    S1 = {'titre': 'Réalisations, portefeuille d’affaires et prévisions par ' + ETATS_STD['commercial'][2][axe].lower(), 'colonnes': [_col('cle', ETATS_STD['commercial'][2][axe], 'mois' if axe == 'mois' else 'txt'), _col('ouvertes', 'Affaires ouvertes'), _col('montant', 'Montant ouvert', 'mad'), _col('pondere', 'Prévision pondérée', 'mad'), _col('retard', 'En retard'), _col('gagnees', 'Gagnées'), _col('gagne', 'Montant gagné', 'mad'), _col('avant', 'Période précédente', 'mad'), _col('evolution', 'Évolution', 'pct'), _col('perdues', 'Perdues'), _col('reussite', 'Taux de réussite', 'pct')],
          'lignes': sorted(g.values(), key=(lambda y: y['cle']) if axe == 'mois' else (lambda y: -(y['gagne'] + y['pondere']))), 'note': f'Période précédente : du {_fr(p0)} au {_fr(du)}, de même durée.'}
    out = [S1]
    if x.peut('objectifs', 'l'):
        import actions_v3b
        tb = {q['id']: q for q in actions_v3b.tableau_objectifs(x)['objectifs']}; lg = []
        for o in x.liste('objectifs', lambda o: o.get('statut') == 'Publié' and o.get('type', 'Quantitatif') == 'Quantitatif'):
            q = tb.get(o['id']) or {}; cad = q.get('cibleADate'); r = q.get('realise'); at = q.get('atteinte')
            lg.append({'cle': o['nom'], 'periode': str(o.get('periode') or ''), 'cible': o['cible'], 'cibleADate': cad if cad is not None else o['cible'], 'realise': r, 'ecart': (r - (cad if cad is not None else o['cible'])) if r is not None else None, 'atteinte': at, 'lecture': 'Sans mesure' if at is None else 'Atteint' if at >= 100 else 'En ligne' if at >= 90 else 'À risque', '_ids': [o['id']], '_type': 'objectifs'})
        out.append({'titre': 'Objectifs commerciaux : taux de réalisation, écarts et objectifs à risque', 'colonnes': [_col('cle', 'Objectif', 'txt'), _col('periode', 'Période', 'txt'), _col('cible', 'Cible annuelle', 'mad'), _col('cibleADate', 'Cible à date', 'mad'), _col('realise', 'Réalisé', 'mad'), _col('ecart', 'Écart', 'mad'), _col('atteinte', 'Taux de réalisation', 'pct'), _col('lecture', 'Lecture', 'txt')], 'lignes': sorted(lg, key=lambda q: (q['atteinte'] is None, q['atteinte'] or 0)), 'note': 'À risque : moins de 90 % de la cible à date.'})
    et = {}
    for o in O:
        if ouv(o): y = et.setdefault(o['etape'], {'cle': o['etape'], 'ouvertes': 0, 'montant': 0, 'pondere': 0, '_ids': [], '_type': 'opps'}); y['ouvertes'] += 1; y['montant'] += o['montant']; y['pondere'] += round(o['montant'] * o.get('proba', 0) / 100); y['_ids'].append(o['id'])
    ordre = [e['nom'] for e in cfg(x, 'pipeline')]
    out.append({'titre': 'Pipeline : répartition par étape', 'colonnes': [_col('cle', 'Étape', 'txt'), _col('ouvertes', 'Affaires'), _col('montant', 'Montant', 'mad'), _col('pondere', 'Pondéré', 'mad')], 'lignes': sorted(et.values(), key=lambda y: ordre.index(y['cle']) if y['cle'] in ordre else 99)})
    fiche = lambda o: {'cle': o['nom'], 'compte': C.get(o['compte'], ''), 'etape': o['etape'], 'montant': o['montant'], 'proba': o.get('proba', 0), 'pondere': round(o['montant'] * o.get('proba', 0) / 100), 'cloture': o['cloture'], 'resp': (U.get(o.get('resp')) or {}).get('nom', ''), '_ids': [o['id']], '_type': 'opps'}
    cf_ = [_col('cle', 'Affaire', 'txt'), _col('compte', 'Compte', 'txt'), _col('etape', 'Étape', 'txt'), _col('montant', 'Montant', 'mad'), _col('proba', 'Probabilité', 'pct'), _col('pondere', 'Pondéré', 'mad'), _col('cloture', 'Clôture prévue', 'date'), _col('resp', 'Responsable', 'txt')]
    out.append({'titre': 'Affaires contributrices', 'colonnes': cf_, 'lignes': [fiche(o) for o in sorted((o for o in O if ouv(o)), key=lambda o: -o['montant'] * o.get('proba', 0))[:10]], 'note': 'Les dix affaires ouvertes qui pèsent le plus dans la prévision pondérée.'})
    out.append({'titre': 'Affaires en retard', 'colonnes': cf_, 'lignes': [fiche(o) for o in sorted((o for o in O if ouv(o) and o['cloture'] < T), key=lambda o: o['cloture'])], 'note': 'Date de clôture prévue dépassée, affaire toujours ouverte.'})
    ms = sorted({m for o in O for m in ([fin(o)[:7]] if not ouv(o) and du <= fin(o) <= au else [])} | {o['cloture'][:7] for o in O if ouv(o) and o['cloture'] >= T}); tm = []
    for m in ms: tm.append({'cle': m, 'gagne': sum(o['montant'] for o in O if o['etape'] == 'Gagnée' and fin(o)[:7] == m and du <= fin(o) <= au), 'perdues': sum(1 for o in O if o['etape'] == 'Perdue' and fin(o)[:7] == m and du <= fin(o) <= au), 'prevu': round(sum(o['montant'] * o.get('proba', 0) / 100 for o in O if ouv(o) and o['cloture'][:7] == m and o['cloture'] >= T))})
    out.append({'titre': 'Tendance : réalisé par mois, puis prévision pondérée par mois de clôture', 'colonnes': [_col('cle', 'Mois', 'mois'), _col('gagne', 'Montant gagné', 'mad'), _col('perdues', 'Affaires perdues'), _col('prevu', 'Prévision pondérée', 'mad')], 'lignes': tm})
    if x.peut('previsions', 'l'):
        pv = sorted(x.liste('previsions'), key=lambda p: p['date']); lp = [{'cle': p['date'], 'total': p['total'], 'pondere': p['pondere'], 'variation': _evo(p['pondere'], pv[i - 1]['pondere']) if i else None, 'commentaire': p.get('commentaire', '')} for i, p in enumerate(pv)]
        out.append({'titre': 'Prévisions figées et leur évolution', 'colonnes': [_col('cle', 'Date', 'date'), _col('total', 'Total du portefeuille', 'mad'), _col('pondere', 'Prévision pondérée', 'mad'), _col('variation', 'Variation', 'pct'), _col('commentaire', 'Commentaire', 'txt')], 'lignes': lp})
    return out


def _leads(x, du, au, axe, f):
    import actions_v3b
    U, A, C, _ = _noms(x); r = actions_v3b.analyse_leads(x, {'du': du, 'au': au, 'axe': axe}); lib = lambda k: (U.get(k) or {}).get('nom', k) if axe == 'resp' else A.get(k, k) if axe == 'aeroport' else k
    L = [l for l in x.liste('leads') if du <= l['recu'] <= au and S.vue(x, 'leads', l) and all(not f.get(k) or l.get(k) == f[k] for k in ('aeroport', 'activite', 'resp'))]
    par = {}
    for l in L: par.setdefault(l['recu'][:7] if axe == 'mois' else (l.get(axe) or 'Non renseigné'), []).append(l['id'])
    S1 = {'titre': 'Leads créés, qualifiés, rejetés, convertis et en cours par ' + ETATS_STD['leads'][2][axe].lower(), 'colonnes': [_col('cle', ETATS_STD['leads'][2][axe], 'mois' if axe == 'mois' else 'txt'), _col('crees', 'Créés'), _col('encours', 'En cours'), _col('qualifies', 'Qualifiés'), _col('rejetes', 'Rejetés'), _col('convertis', 'Convertis'), _col('tauxQualif', 'Taux de qualification', 'pct'), _col('tauxConv', 'Taux de conversion', 'pct'), _col('delaiPrise', 'Délai de prise en charge', 'j'), _col('delaiConv', 'Délai de conversion', 'j')],
          'lignes': [{**q, 'cle': lib(q['cle']), '_ids': par.get(q['cle'], []), '_type': 'leads'} for q in r['lignes'] if not any(f.get(k) for k in ('aeroport', 'activite', 'resp')) or par.get(q['cle'])]}
    ordre = ['Nouveau', 'En qualification', 'Qualifié', 'Converti']; et = []
    for i, e in enumerate(ordre[:-1]):
        ent = []; dl = []
        for l in L:
            p = l.get('parcours') or []; a = next((q['date'] for q in p if q['statut'] == e), l['recu'] + 'T09:00' if i == 0 else None); b = next((q['date'] for q in p if q['statut'] in ordre[i + 1:]), None)
            if a is None and not (b or l['statut'] in ordre[i:]): continue
            ent.append(l['id'])
            if a and b: dl.append((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 86400)
        passes = sum(1 for l in L if l['id'] in ent and (l['statut'] in ordre[i + 1:] or any(q['statut'] in ordre[i + 1:] for q in l.get('parcours') or [])))
        et.append({'cle': f'{e} → {ordre[i + 1]}', 'entrees': len(ent), 'passes': passes, 'taux': round(100 * passes / len(ent)) if ent else None, 'delai': round(sum(dl) / len(dl), 1) if dl else None, '_ids': ent, '_type': 'leads'})
    mo = {}
    for l in L:
        if l['statut'] in ('Non retenu', 'Perdu', 'Rejeté'): y = mo.setdefault(l.get('motif') or 'Motif non renseigné', {'cle': l.get('motif') or 'Motif non renseigné', 'nombre': 0, '_ids': [], '_type': 'leads'}); y['nombre'] += 1; y['_ids'].append(l['id'])
    K = {k['id']: k for k in x.liste('campagnes')}; EV = {e['id']: e for e in x.liste('evenements')}; OP = {o['id']: o for o in x.liste('opps')}; ca = {}
    for l in L:
        k = ('Campagne', K[l['campagne']]['nom']) if l.get('campagne') in K else ('Événement', EV[l['evenement']]['nom']) if l.get('evenement') in EV else ('Autre canal', l.get('source') or 'Non renseigné')
        y = ca.setdefault(k, {'nature': k[0], 'cle': k[1], 'leads': 0, 'qualifies': 0, 'convertis': 0, 'opps': 0, 'montant': 0, '_ids': [], '_type': 'leads'}); y['leads'] += 1; y['_ids'].append(l['id']); y['qualifies'] += l['statut'] in ('Qualifié', 'Converti'); y['convertis'] += l['statut'] == 'Converti'
        o = OP.get(l.get('opp'))
        if o: y['opps'] += 1; y['montant'] += o['montant']
    tot = len(L) or 1
    for y in ca.values(): y['part'] = round(100 * y['leads'] / tot)
    return [S1, {'titre': 'Taux et délais de conversion à chaque étape', 'colonnes': [_col('cle', 'Passage', 'txt'), _col('entrees', 'Leads entrés'), _col('passes', 'Passés à l’étape suivante'), _col('taux', 'Taux de passage', 'pct'), _col('delai', 'Délai moyen', 'j')], 'lignes': et},
            {'titre': 'Motifs de non-qualification ou d’abandon', 'colonnes': [_col('cle', 'Motif', 'txt'), _col('nombre', 'Leads')], 'lignes': sorted(mo.values(), key=lambda y: -y['nombre'])},
            {'titre': 'Contribution des campagnes, des événements et des autres canaux', 'colonnes': [_col('nature', 'Nature', 'txt'), _col('cle', 'Canal', 'txt'), _col('leads', 'Leads créés'), _col('part', 'Part des leads', 'pct'), _col('qualifies', 'Qualifiés'), _col('convertis', 'Convertis'), _col('opps', 'Opportunités générées'), _col('montant', 'Montant des opportunités', 'mad')], 'lignes': sorted(ca.values(), key=lambda y: -y['leads'])}]


def _opportunites(x, du, au, axe, f):
    import actions_v3b
    U, A, C, _ = _noms(x); T = jour(); ld = {l['opp']: l for l in x.liste('leads') if l.get('opp')}
    O = [o for o in x.liste('opps') if S.vue(x, 'opps', o) and all(not f.get(k) or o.get(k) == f[k] for k in ('aeroport', 'activite', 'resp')) and (o['etape'] not in ('Gagnée', 'Perdue') or du <= (o['historique'][-1]['date'][:10] if o.get('historique') else o['cree']) <= au)]
    ouv = lambda o: o['etape'] not in ('Gagnée', 'Perdue'); rep = lambda o: [r for r in o.get('revisions') or [] if r['champ'] == 'Date de clôture' and r['apres'] > r['avant']]
    def risque(o):
        if not ouv(o): return ''
        m = []; der = o['historique'][-1]['date'][:10] if o.get('historique') else o['cree']
        if o['cloture'] < T: m.append('clôture dépassée')
        if len(rep(o)) >= 2: m.append('reportée plusieurs fois')
        if der < dans(-60): m.append('sans avancée depuis 60 jours')
        if any(r['champ'] == 'Montant' and float(r['apres']) < float(r['avant']) * .8 for r in o.get('revisions') or []): m.append('montant revu en forte baisse')
        return ', '.join(m)
    cle = lambda o: {'resp': (U.get(o.get('resp')) or {}).get('nom'), 'activite': o.get('activite'), 'aeroport': A.get(o.get('aeroport'), o.get('aeroport')), 'source': (ld.get(o['id']) or {}).get('source') or 'Sans lead', 'etape': o['etape']}[axe] or 'Non renseigné'
    g = {}
    for o in O:
        y = g.setdefault(cle(o), {'cle': cle(o), 'ouvertes': 0, 'montant': 0, 'gagnees': 0, 'perdues': 0, 'reportees': 0, 'risque': 0, '_ids': [], '_type': 'opps'}); y['_ids'].append(o['id'])
        y['ouvertes'] += ouv(o); y['montant'] += o['montant'] if ouv(o) else 0; y['gagnees'] += o['etape'] == 'Gagnée'; y['perdues'] += o['etape'] == 'Perdue'; y['reportees'] += bool(rep(o)); y['risque'] += bool(risque(o))
    for y in g.values(): c = y['gagnees'] + y['perdues']; y['reussite'] = round(100 * y['gagnees'] / c) if c else None
    S1 = {'titre': 'Opportunités ouvertes, gagnées, perdues, reportées et à risque par ' + ETATS_STD['opportunites'][2][axe].lower(), 'colonnes': [_col('cle', ETATS_STD['opportunites'][2][axe], 'mois' if axe == 'mois' else 'txt'), _col('ouvertes', 'Ouvertes'), _col('montant', 'Montant ouvert', 'mad'), _col('gagnees', 'Gagnées'), _col('perdues', 'Perdues'), _col('reussite', 'Taux de réussite', 'pct'), _col('reportees', 'Reportées'), _col('risque', 'À risque')], 'lignes': sorted(g.values(), key=lambda y: -(y['ouvertes'] + y['gagnees'] + y['perdues']))}
    an = actions_v3b.analyse_opps(x, {'du': du, 'au': au, 'axe': 'resp'}); av = {q['etape']: q for q in an['avant']['passages']}
    S2 = {'titre': 'Taux de passage par étape', 'colonnes': [_col('cle', 'Étape', 'txt'), _col('entrees', 'Affaires entrées'), _col('suivante', 'Passées à la suite'), _col('taux', 'Taux de passage', 'pct'), _col('avant', 'Période précédente', 'pct')], 'lignes': [{'cle': q['etape'], 'entrees': q['entrees'], 'suivante': q['suivante'], 'taux': q['taux'], 'avant': (av.get(q['etape']) or {}).get('taux')} for q in an['periode']['passages']]}
    ec = []
    for o in O:
        for r in o.get('revisions') or []:
            if not du <= r['date'][:10] <= au: continue
            val = r['champ'] == 'Montant'
            try: e_ = (float(r['apres']) - float(r['avant'])) if val else (date.fromisoformat(str(r['apres'])[:10]) - date.fromisoformat(str(r['avant'])[:10])).days
            except (ValueError, TypeError): continue
            ec.append({'cle': o['nom'], 'compte': C.get(o['compte'], ''), 'date': r['date'][:10], 'nature': 'Valeur' if val else 'Échéance', 'avant': str(r['avant']), 'apres': str(r['apres']), 'ecartValeur': e_ if val else None, 'ecartJours': None if val else e_, 'motif': r.get('motif', ''), '_ids': [o['id']], '_type': 'opps'})
    S3 = {'titre': 'Principaux écarts de valeur et d’échéance', 'colonnes': [_col('cle', 'Affaire', 'txt'), _col('compte', 'Compte', 'txt'), _col('date', 'Révisée le', 'date'), _col('nature', 'Nature', 'txt'), _col('avant', 'Avant', 'txt'), _col('apres', 'Après', 'txt'), _col('ecartValeur', 'Écart de valeur', 'mad'), _col('ecartJours', 'Écart d’échéance', 'j'), _col('motif', 'Motif', 'txt')], 'lignes': sorted(ec, key=lambda q: -(abs(q['ecartValeur'] or 0) + abs(q['ecartJours'] or 0) * 1e4))[:40]}
    S4 = {'titre': 'Opportunités à risque', 'colonnes': [_col('cle', 'Affaire', 'txt'), _col('compte', 'Compte', 'txt'), _col('etape', 'Étape', 'txt'), _col('montant', 'Montant', 'mad'), _col('cloture', 'Clôture prévue', 'date'), _col('resp', 'Responsable', 'txt'), _col('signal', 'Signal', 'txt')], 'lignes': [{'cle': o['nom'], 'compte': C.get(o['compte'], ''), 'etape': o['etape'], 'montant': o['montant'], 'cloture': o['cloture'], 'resp': (U.get(o.get('resp')) or {}).get('nom', ''), 'signal': risque(o), '_ids': [o['id']], '_type': 'opps'} for o in sorted(O, key=lambda o: -o['montant']) if risque(o)]}
    return [S1, S2, S3, S4]


def _demandes(x, du, au, axe, f):
    U, A, C, equipe = _noms(x); H = lambda a, b: (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600; M = datetime.now().isoformat(timespec='minutes')
    R = [r for r in x.liste('reclamations') if du <= r['recue'][:10] <= au and S.vue(x, 'reclamations', r) and all(not f.get(k) or r.get(k) == f[k] for k in ('aeroport', 'resp', 'categorie'))]
    cle = lambda r: {'categorie': r.get('categorie'), 'motif': r.get('motif') or 'Motif à classer', 'priorite': r.get('priorite'), 'statut': r['statut'], 'equipe': equipe(r.get('resp')), 'resp': (U.get(r.get('resp')) or {}).get('nom'), 'aeroport': A.get(r.get('aeroport'), r.get('aeroport')), 'canal': r.get('canal'), 'mois': r['recue'][:7]}[axe] or 'Non renseigné'
    def mesure(l):
        res = [r for r in l if r.get('resolue')]; clo = [r for r in l if r['statut'] == 'Clôturée']; enc = [r for r in l if not r.get('resolue')]
        pr = [H(r['recue'], r['premiereReponse']) for r in l if r.get('premiereReponse')]; dr = [H(r['recue'], r['resolue']) for r in res]
        okp = [r for r in l if r.get('premiereReponse') and H(r['recue'], r['premiereReponse']) <= r['delais'][0]]; okr = [r for r in res if H(r['recue'], r['resolue']) <= r['delais'][1]]
        dep = [r for r in l if H(r['recue'], r.get('resolue') or M) > r['delais'][1]]; ret = [r for r in enc if H(r['recue'], M) > r['delais'][1]]
        moy = lambda v: round(sum(v) / len(v), 1) if v else None
        return {'recues': len(l), 'encours': len(enc), 'resolues': len(res), 'cloturees': len(clo), 'retard': len(ret), 'delaiReponse': moy(pr), 'delaiResolution': moy(dr), 'slaReponse': round(100 * len(okp) / len(pr)) if pr else None, 'slaResolution': round(100 * len(okr) / len(res)) if res else None, 'depassements': len(dep), 'escalades': sum(1 for r in l if r.get('escalade')), '_ids': [r['id'] for r in l], '_type': 'reclamations'}
    g = {}
    for r in R: g.setdefault(cle(r), []).append(r)
    cols = [_col('recues', 'Reçues'), _col('encours', 'En cours'), _col('resolues', 'Résolues'), _col('cloturees', 'Clôturées'), _col('retard', 'En retard'), _col('delaiReponse', 'Première réponse', 'h'), _col('delaiResolution', 'Résolution', 'h'), _col('slaReponse', 'Délai de réponse tenu', 'pct'), _col('slaResolution', 'Délai de résolution tenu', 'pct'), _col('depassements', 'Dépassements'), _col('escalades', 'Escalades')]
    S1 = {'titre': 'Volumes, délais et engagements de service par ' + ETATS_STD['demandes'][2][axe].lower(), 'colonnes': [_col('cle', ETATS_STD['demandes'][2][axe], 'mois' if axe == 'mois' else 'txt')] + cols, 'lignes': sorted(({'cle': k, **mesure(l)} for k, l in g.items()), key=(lambda y: y['cle']) if axe == 'mois' else (lambda y: -y['recues'])), 'total': {'cle': 'Ensemble', **mesure(R)}, 'note': 'Délais en heures. En retard : demande en cours dont le délai de résolution est dépassé. Dépassements : demandes résolues ou non au-delà du délai.'}
    nj = (date.fromisoformat(au) - date.fromisoformat(du)).days; p0 = (date.fromisoformat(du) - timedelta(days=nj + 1)).isoformat(); AV = [r for r in x.liste('reclamations') if p0 <= r['recue'][:10] < du and S.vue(x, 'reclamations', r)]; mo = {}
    for r in R: y = mo.setdefault(r.get('motif') or 'Motif à classer', {'cle': r.get('motif') or 'Motif à classer', 'nombre': 0, 'avant': 0, '_ids': [], '_type': 'reclamations'}); y['nombre'] += 1; y['_ids'].append(r['id'])
    for r in AV: mo.setdefault(r.get('motif') or 'Motif à classer', {'cle': r.get('motif') or 'Motif à classer', 'nombre': 0, 'avant': 0, '_ids': [], '_type': 'reclamations'})['avant'] += 1
    for y in mo.values(): y['evolution'] = y['nombre'] - y['avant']; y['recurrent'] = 'Récurrent' if y['nombre'] >= 2 else ''
    S2 = {'titre': 'Motifs récurrents et leur évolution', 'colonnes': [_col('cle', 'Motif', 'txt'), _col('nombre', 'Sur la période'), _col('avant', 'Période précédente'), _col('evolution', 'Écart'), _col('recurrent', 'Lecture', 'txt')], 'lignes': sorted(mo.values(), key=lambda y: -y['nombre']), 'note': f'Période précédente : du {_fr(p0)} au {_fr(du)}.'}
    ac = [{'cle': r['ref'], 'objet': r['objet'], 'action': a['action'], 'resp': (U.get(a.get('resp')) or {}).get('nom', ''), 'echeance': a['echeance'], 'statut': a['statut'], 'retard': 'En retard' if a['statut'] in ('À faire', 'En cours') and a['echeance'] < jour() else '', '_ids': [r['id']], '_type': 'reclamations'} for r in R for a in r.get('correctives') or []]
    S3 = {'titre': 'Actions correctives et avancement', 'colonnes': [_col('cle', 'Demande', 'txt'), _col('objet', 'Objet', 'txt'), _col('action', 'Action corrective', 'txt'), _col('resp', 'Responsable', 'txt'), _col('echeance', 'Échéance', 'date'), _col('statut', 'Avancement', 'txt'), _col('retard', 'Alerte', 'txt')], 'lignes': sorted(ac, key=lambda q: q['echeance'])}
    cmp = []
    for nom, f_ in (('Équipe', lambda r: equipe(r.get('resp'))), ('Aéroport', lambda r: A.get(r.get('aeroport'), r.get('aeroport') or 'Non renseigné')), ('Service', lambda r: r.get('categorie') or 'Non renseigné')):
        gg = {}
        for r in R: gg.setdefault(f_(r), []).append(r)
        cmp += [{'axe': nom, 'cle': k, **mesure(l)} for k, l in sorted(gg.items(), key=lambda q: -len(q[1]))]
    S4 = {'titre': 'Comparaison des performances de traitement par service, équipe et aéroport', 'colonnes': [_col('axe', 'Axe', 'txt'), _col('cle', 'Valeur', 'txt'), _col('recues', 'Reçues'), _col('delaiReponse', 'Première réponse', 'h'), _col('delaiResolution', 'Résolution', 'h'), _col('slaResolution', 'Délai de résolution tenu', 'pct'), _col('depassements', 'Dépassements')], 'lignes': cmp}
    return [S1, S2, S3, S4]


def _marketing(x, du, au, axe, f):
    U, A, C, _ = _noms(x); SG = {s['id']: s for s in x.liste('segments')}; L = x.liste('leads'); OP = x.liste('opps'); T = jour()
    K = [k for k in x.liste('campagnes') if S.vue(x, 'campagnes', k) and (du <= (k.get('lancee') or k['debut'])[:10] <= au or (k['statut'] == 'Planifiée' and k['debut'] >= du))]
    def cible(k):
        for r in (SG.get(k.get('segment')) or {}).get('regles') or []:
            if r[0] in ('secteur', 'activite') and r[1] == '=': return r[2]
        return 'Toutes activités'
    cle = lambda k: {'canal': k.get('canal'), 'segment': (SG.get(k.get('segment')) or {}).get('nom'), 'type': k.get('type'), 'statut': k['statut'], 'activite': cible(k), 'mois': (k.get('lancee') or k['debut'])[:7]}[axe] or 'Non renseigné'
    def mesure(l):
        s = lambda c: sum((k.get('stats') or {}).get(c, 0) or 0 for k in l); env = s('envoyes'); reb = sum(max((q.get('envoyes') or 0) - (q['delivres'] if q.get('delivres') is not None else q.get('envoyes') or 0), q.get('rebonds') or 0) for q in (k.get('stats') or {} for k in l)); dl = env - reb; ids = {k['id'] for k in l}; ld = [q for q in L if q.get('campagne') in ids]; op = [o for o in OP if o.get('campagne') in ids or any(q.get('opp') == o['id'] for q in ld)]
        t = lambda n, b: round(100 * n / b, 1) if b else None
        return {'campagnes': len(l), 'cibles': s('cibles'), 'exclus': sum(len(k.get('exclus') or []) for k in l), 'envoyes': env, 'delivres': dl, 'delivrabilite': t(dl, env), 'nonDistribues': reb, 'ouverture': t(s('ouverts'), dl), 'clics': t(s('clics'), dl), 'reponses': t(s('reponses'), dl), 'desabonnes': s('desabonnes'), 'leads': len(ld), 'opps': len(op), 'montant': sum(o['montant'] for o in op), '_ids': sorted(ids), '_type': 'campagnes'}
    g = {}
    for k in K: g.setdefault(cle(k), []).append(k)
    cols = [_col('campagnes', 'Campagnes'), _col('cibles', 'Audience ciblée'), _col('exclus', 'Exclus'), _col('envoyes', 'Envoyés'), _col('delivres', 'Délivrés'), _col('delivrabilite', 'Délivrabilité', 'pct'), _col('nonDistribues', 'Non distribués'), _col('ouverture', 'Ouverture', 'pct'), _col('clics', 'Clics', 'pct'), _col('reponses', 'Réponses', 'pct'), _col('desabonnes', 'Désabonnements'), _col('leads', 'Leads'), _col('opps', 'Opportunités'), _col('montant', 'Montant des opportunités', 'mad')]
    S1 = {'titre': 'Résultats des campagnes par ' + ETATS_STD['marketing'][2][axe].lower(), 'colonnes': [_col('cle', ETATS_STD['marketing'][2][axe], 'mois' if axe == 'mois' else 'txt')] + cols, 'lignes': sorted(({'cle': k, **mesure(l)} for k, l in g.items()), key=(lambda y: y['cle']) if axe == 'mois' else (lambda y: -y['envoyes'])), 'total': {'cle': 'Ensemble', **mesure(K)}, 'note': 'Les taux d’ouverture, de clic et de réponse sont rapportés aux messages délivrés. Envois simulés dans la maquette.'}
    S2 = {'titre': 'Campagnes réalisées, en cours ou planifiées', 'colonnes': [_col('cle', 'Campagne', 'txt'), _col('statut', 'Statut', 'txt'), _col('type', 'Type', 'txt'), _col('canal', 'Canal', 'txt'), _col('segment', 'Segment', 'txt'), _col('debut', 'Début', 'date'), _col('fin', 'Fin', 'date'), _col('envoyes', 'Envoyés'), _col('nonDistribues', 'Non distribués'), _col('leads', 'Leads')],
          'lignes': [{'cle': k['nom'], 'statut': k['statut'], 'type': k.get('type', ''), 'canal': k.get('canal', ''), 'segment': (SG.get(k.get('segment')) or {}).get('nom', ''), 'debut': k['debut'], 'fin': k.get('fin', ''), **{q: mesure([k])[q] for q in ('envoyes', 'nonDistribues', 'leads')}, '_ids': [k['id']], '_type': 'campagnes'} for k in sorted(K, key=lambda k: k['debut'], reverse=True)]}
    er = [{'cle': k['nom'], 'date': q.get('date', '')[:10], 'contact': q.get('nom') or q.get('contact', ''), 'nature': q.get('type', ''), 'detail': q.get('detail', '') or q.get('commentaire', ''), '_ids': [k['id']], '_type': 'campagnes'} for k in K for q in k.get('retours') or [] if q.get('type') in ('Rebond', 'Désabonnement')]
    S3 = {'titre': 'Erreurs d’envoi, communications non distribuées et désabonnements', 'colonnes': [_col('cle', 'Campagne', 'txt'), _col('date', 'Date', 'date'), _col('contact', 'Destinataire', 'txt'), _col('nature', 'Nature', 'txt'), _col('detail', 'Précision', 'txt')], 'lignes': sorted(er, key=lambda q: q['date'], reverse=True)}
    EV = [e for e in x.liste('evenements') if S.vue(x, 'evenements', e) and (du <= e['date'][:10] <= au or e['date'][:10] >= T)]; le = []
    for e in sorted(EV, key=lambda e: e['date']):
        iv = e.get('invites') or []; ins = [i for i in iv if i.get('reponse') == 'Inscrit']; pre = [i for i in iv if i.get('present')]; passe = e['date'][:10] < T
        le.append({'cle': e['nom'], 'date': e['date'][:10], 'statut': e.get('statut', ''), 'invites': len(iv), 'inscrits': len(ins), 'declines': sum(1 for i in iv if i.get('reponse') == 'Décliné'), 'presents': len(pre) if passe else None, 'presence': round(100 * len(pre) / len(ins)) if passe and ins else None, 'leads': sum(1 for q in L if q.get('evenement') == e['id']), '_ids': [e['id']], '_type': 'evenements'})
    S4 = {'titre': 'Événements : invitations, inscriptions, participations et taux de présence', 'colonnes': [_col('cle', 'Événement', 'txt'), _col('date', 'Date', 'date'), _col('statut', 'Statut', 'txt'), _col('invites', 'Invités'), _col('inscrits', 'Inscrits'), _col('declines', 'Déclinés'), _col('presents', 'Présents'), _col('presence', 'Taux de présence', 'pct'), _col('leads', 'Leads')], 'lignes': le}
    bl = [{'cle': k['nom'], 'nature': 'Campagne', 'bilan': k.get('bilan', ''), 'enseignements': k.get('enseignements', ''), 'ameliorations': k.get('ameliorations', ''), '_ids': [k['id']], '_type': 'campagnes'} for k in K if k.get('bilan') or k.get('enseignements')] + [{'cle': e['nom'], 'nature': 'Événement', 'bilan': e.get('bilan', ''), 'enseignements': e.get('enseignements', ''), 'ameliorations': e.get('ameliorations', ''), '_ids': [e['id']], '_type': 'evenements'} for e in EV if e.get('bilan') or e.get('enseignements')]
    S5 = {'titre': 'Bilans, enseignements et actions d’amélioration', 'colonnes': [_col('cle', 'Campagne ou événement', 'txt'), _col('nature', 'Nature', 'txt'), _col('bilan', 'Bilan', 'txt'), _col('enseignements', 'Enseignements', 'txt'), _col('ameliorations', 'Actions d’amélioration', 'txt')], 'lignes': bl}
    return [S1, S2, S3, S4, S5]


CALCULS = {'commercial': _commercial, 'leads': _leads, 'opportunites': _opportunites, 'demandes': _demandes, 'marketing': _marketing}


@action
def etat_standard(x, d=None):
    """État de reporting standard : période, regroupement et filtres au choix ; chaque ligne garde la liste des fiches qui la composent, limitée à ce que le profil peut voir."""
    interne(x); d = d or {}; cle = d.get('etat') or 'commercial'
    if cle not in ETATS_STD: raise E('État inconnu.')
    titre, t, axes = ETATS_STD[cle]; x.exige(t, 'l'); axe = d.get('axe') or next(iter(axes))
    if axe not in axes: raise E('Regroupement inconnu.')
    au = ok_date(d.get('au') or jour())[:10]; du = ok_date(d.get('du') or dans(-365))[:10]
    if du > au: raise E('La période commence après sa fin.')
    f = {k: str(v)[:60] for k, v in (d.get('filtres') or {}).items() if k in ('aeroport', 'activite', 'resp', 'categorie') and v}
    sec = CALCULS[cle](x, du, au, axe, f)
    for s in sec:
        for l in s['lignes'] + ([s['total']] if s.get('total') else []): l['_ids'] = (l.get('_ids') or [])[:200]
    return {'etat': cle, 'titre': titre, 'du': du, 'au': au, 'maj': iso(), 'axe': axe, 'axes': axes, 'filtres': f, 'sections': sec}


@action
def bilan_marketing(x, d):
    """Bilan d'une campagne ou d'un événement : résultat, enseignements, actions d'amélioration."""
    interne(x); t = d.get('type')
    if t not in ('campagnes', 'evenements'): raise E('Objet inconnu.')
    x.exige(t, 'm'); r = x.get(t, d['id']); r.update(bilan=texte(d.get('bilan'), 2000, 'Rédigez le bilan.'), enseignements=texte(d.get('enseignements'), 2000), ameliorations=texte(d.get('ameliorations'), 2000), bilanLe=iso(), bilanPar=x.user['id']); x.ecrit(t, r, 'Bilan')


def _resume_etat(x, cle):
    if not cle.startswith('etat-'): return _resume_etat.origine(x, cle)
    k = cle[5:]
    if k == 'commercial': O = [o for o in x.liste('opps') if o['etape'] not in ('Gagnée', 'Perdue')]; return f'{len(O)} affaire(s) ouverte(s), dont {sum(1 for o in O if o["cloture"] < jour())} en retard'
    if k == 'opportunites': O = x.liste('opps'); return f'{sum(1 for o in O if o["etape"] == "Gagnée")} gagnée(s), {sum(1 for o in O if o["etape"] == "Perdue")} perdue(s), {sum(1 for o in O if o["etape"] not in ("Gagnée", "Perdue"))} ouverte(s)'
    if k == 'leads': L = x.liste('leads'); return f'{len(L)} lead(s), dont {sum(1 for l in L if l["statut"] == "Converti")} converti(s)'
    if k == 'demandes': R = x.liste('reclamations'); return f'{sum(1 for r in R if not r.get("resolue"))} demande(s) en cours'
    return f'{len(x.liste("campagnes"))} campagne(s), {len(x.liste("evenements"))} événement(s)'


# ================================================================== de la consultation à l'exploitation (07.06.003)
@action
def convention_attribution(x, d):
    """Rattache à une consultation attribuée la convention de l'attributaire : une convention existante, ou une nouvelle préparée sur l'espace de la consultation."""
    interne(x); x.exige('conventions', 'c'); k = x.get('consultations', d['id']); dec = k.get('decision') or {}
    if not dec.get('compte') or k.get('etape') != 'Attribuée': raise E('La consultation n’a pas d’attributaire.')
    if k.get('convention'): raise E('Une convention est déjà rattachée à cette consultation.')
    if d.get('convention'):
        v = x.get('conventions', d['convention'])
        if v['compte'] != dec['compte']: raise E('Cette convention n’est pas celle de l’attributaire.')
        if v.get('consultation'): raise E('Cette convention est déjà rattachée à une autre consultation.')
    else:
        deb = ok_date(d.get('debut') or dans(30), 'date de début')[:10]; fin = ok_date(d.get('fin') or date.fromisoformat(deb).replace(year=date.fromisoformat(deb).year + 5, day=min(date.fromisoformat(deb).day, 28)).isoformat(), 'date de fin')[:10]
        if fin <= deb: raise E('La fin de la convention suit son début.')
        v = S.creer(x, 'conventions', {'objet': k['objet'], 'compte': dec['compte'], 'debut': deb, 'fin': fin, 'aeroport': k['aeroport'], 'activite': k['activite'], 'espace': k['espace']})
    v['consultation'] = k['id']; x.ecrit('conventions', v, 'Rattachement à la consultation'); k['convention'] = v['id']; x.ecrit('consultations', k, 'Convention de l’attributaire'); return {'convention': v['id']}


# ================================================================== contenu des transmissions vers l'ERP (11.07.002)
@action
def contenu_flux(x, d):
    """Données portées par une transmission vers l'ERP : références, client, période, conditions financières et chiffre d'affaires validé."""
    interne(x); x.exige('flux', 'l'); f = x.get('flux', d['id']); r = x.get(f['source'], f['ref'], False) if f.get('source') in ('comptes', 'conventions', 'declarations') else None
    if not r: return {'flux': f['code'], 'objet': f['objet'], 'lignes': [], 'note': 'Lot de synthèse échangé avec l’ERP : le détail se lit sur chaque fiche transmise.'}
    cpt = lambda i: x.get('comptes', i, False) or {}; cond = lambda v: sorted(v['conditions'], key=lambda c: c['effet'])
    def conv(v, le):
        c = [q for q in cond(v) if q['effet'] <= le] or cond(v)[:1]; c = c[-1]; av = [a for a in v.get('avenants') or [] if a.get('statut') == 'Approuvé']
        return [('Convention', v['ref']), ('Contrat dans l’ERP', v.get('contratERP') or 'À créer'), ('Avenant en vigueur', f"n° {av[-1]['n']}, effet au {_fr(av[-1]['effet'])}" if av else 'Aucun'), ('Conditions en vigueur depuis le', _fr(c['effet'])), ('Loyer fixe annuel', f"{c['loyer']:,.0f} MAD".replace(',', ' ')), ('Taux de redevance variable', f"{c['taux']} %".replace('.', ',')), ('Minimum garanti annuel', f"{c['mg']:,.0f} MAD".replace(',', ' ')), ('Périodicité de facturation', v.get('periodicite', 'Mensuelle'))]
    if f['source'] == 'comptes': L_ = [('Client', r['nom']), ('Identifiant ERP', r.get('numeroERP') or 'À créer'), ('ICE', r.get('ice', '')), ('Registre du commerce', r.get('rc', '')), ('Adresse', ', '.join(q for q in (r.get('adresse'), r.get('ville')) if q)), ('Secteur', r.get('secteur', ''))]
    elif f['source'] == 'conventions': c = cpt(r['compte']); L_ = [('Client', c.get('nom', '')), ('Identifiant ERP du client', c.get('numeroERP') or 'À créer'), ('Période de la convention', f"du {_fr(r['debut'])} au {_fr(r['fin'])}")] + conv(r, jour()) + [('Garanties', ', '.join(f"{g['nature']} {g['montant']:,.0f} MAD".replace(',', ' ') for g in r.get('garanties') or []) or 'Aucune')]
    else:
        v = x.get('conventions', r['convention'], False); c = cpt(r['compte']); p = x.get('pdvs', r['pdv'], False) or {}
        L_ = [('Client', c.get('nom', '')), ('Identifiant ERP du client', c.get('numeroERP') or 'À créer'), ('Point de vente', p.get('enseigne', r['pdv'])), ('Période de facturation', r['mois']), ('Chiffre d’affaires déclaré', f"{r.get('montant') or 0:,.0f} MAD".replace(',', ' ')), ('Statut de la déclaration', r['statut']), ('Chiffre d’affaires validé, base du calcul', f"{r.get('montant') or 0:,.0f} MAD".replace(',', ' ') if r['statut'] in ('Contrôlée', 'Facturée') else 'En attente de validation')] + (conv(v, r['mois'] + '-28') if v else [])
    return {'flux': f['code'], 'objet': f['objet'], 'sens': f['sens'], 'date': f['date'], 'statut': f['statut'], 'lignes': [{'champ': a, 'valeur': str(b)} for a, b in L_], 'note': 'Le calcul définitif des redevances et la facturation restent dans l’ERP.'}


# ================================================================== export PDF des états
def pdf(titre, sous_titre, sections):
    """PDF A4 paysage, sans bibliothèque externe : un tableau par section, colonnes ajustées au contenu, pagination et pied de page."""
    L, H, M = 842, 595, 36; pages = []; cur = []; y = [H - M]
    def esc(t): return str(t).replace('\u202f', ' ').replace('\u2009', ' ').replace('→', '->').replace('−', '-').encode('cp1252', 'replace').replace(b'\\', b'\\\\').replace(b'(', b'\\(').replace(b')', b'\\)')
    def larg(t, c): return len(str(t)) * c * .5
    def texte_(xx, yy, t, c=8, gras=False, droite=None):
        if droite is not None: xx = droite - larg(t, c)
        cur.append(b'BT /F%d %d Tf %.1f %.1f Td (' % (2 if gras else 1, c, xx, yy) + esc(t) + b') Tj ET')
    def saut():
        pages.append(list(cur)); cur.clear(); y[0] = H - M
    def place(h):
        if y[0] - h < M + 14: saut()
    texte_(M, y[0] - 6, titre, 15, True); y[0] -= 24; texte_(M, y[0], sous_titre, 9); y[0] -= 20
    for s in sections:
        cols = s['colonnes']; lg = s['lignes']
        if not cols: continue
        place(46); texte_(M, y[0], s['titre'][:150], 10, True); y[0] -= 14
        if not lg: texte_(M, y[0], 'Aucune ligne sur cette période.', 8); y[0] -= 18; continue
        w = [max(larg(c, 7.6) + 8, max((larg(str(r[i])[:60], 7.6) for r in lg), default=0) + 8) for i, c in enumerate(cols)]; tot = sum(w); dispo = L - 2 * M
        if tot > dispo: w = [q * dispo / tot for q in w]
        num = [any(r[i] != '' for r in lg) and all(isinstance(r[i], (int, float)) or r[i] == '' or re.fullmatch(r'[-+]?[\d\s]+([,.]\d+)?( ?(%|MAD|h|j))?', str(r[i])) for r in lg) for i in range(len(cols))]
        def rangee(r, gras=False):
            xx = M
            for i, v in enumerate(r):
                t = str(v); mx = int(w[i] / (7.6 * .5)) - 1
                if len(t) > mx: t = t[:max(1, mx - 1)] + '…'
                if num[i]: texte_(0, y[0], t, 7.6, gras, droite=xx + w[i] - 4)
                else: texte_(xx + 2, y[0], t, 7.6, gras)
                xx += w[i]
        def entete():
            cur.append(b'0.93 0.94 0.96 rg %.1f %.1f %.1f 13 re f 0 0 0 rg' % (M, y[0] - 3.5, min(tot, dispo))); rangee(cols, True); y[0] -= 13
        entete()
        for r in lg:
            if y[0] < M + 22: saut(); texte_(M, y[0], s['titre'][:140] + ' (suite)', 9, True); y[0] -= 14; entete()
            rangee(r); cur.append(b'0.85 0.86 0.88 RG 0.3 w %.1f %.1f m %.1f %.1f l S' % (M, y[0] - 3, M + min(tot, dispo), y[0] - 3)); y[0] -= 11.5
        if s.get('note'): y[0] -= 2; texte_(M, y[0], s['note'][:190], 7); y[0] -= 8
        y[0] -= 12
    saut(); objs = []; n = len(pages)
    def obj(b): objs.append(b); return len(objs)
    obj(b'<< /Type /Catalog /Pages 2 0 R >>'); obj(b''); obj(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'); obj(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'); kids = []
    for i, p in enumerate(pages):
        pied = b'BT /F1 7 Tf %d 20 Td (' % M + esc(f'{titre}, page {i + 1} sur {n}') + b') Tj ET'; flux = b'\n'.join(p + [pied]); c = obj(b'<< /Length %d >>\nstream\n' % len(flux) + flux + b'\nendstream')
        kids.append(obj(b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>' % (L, H, c)))
    objs[1] = b'<< /Type /Pages /Count %d /Kids [' % n + b' '.join(b'%d 0 R' % k for k in kids) + b'] >>'
    out = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'); pos = []
    for i, o in enumerate(objs): pos.append(len(out)); out += b'%d 0 obj\n' % (i + 1) + o + b'\nendobj\n'
    xr = len(out); out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1) + b''.join(b'%010d 00000 n \n' % p for p in pos) + b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, xr)
    return bytes(out)


def installer():
    import actions_v3c
    for nom, f in (('statut_offre', _statut_offre), ('statut_convention', _statut_convention), ('decider_penalite', _decider_penalite), ('traiter_maj', _traiter_maj), ('referencer_erp', _referencer_erp), ('statut_reclamation', _statut_reclamation), ('repondre', _repondre), ('importer', _importer)):
        f.origine = S.ACTIONS[nom]; S.ACTIONS[nom] = f
    _vue.origine = S.vue; S.vue = _vue
    _resume_etat.origine = actions_v3c.resume_etat; actions_v3c.resume_etat = _resume_etat
    for k, (titre, t, _) in ETATS_STD.items(): actions_v3c.ETATS['etat-' + k] = (titre, t, '#/etats/' + k)
    S.PROTEGES['modeles'] = '*'
    S.PROTEGES['reclamations'] = (set(S.PROTEGES.get('reclamations') or ()) | {'motif', 'correctives'}) if S.PROTEGES.get('reclamations') != '*' else '*'
    for t in ('offres', 'conventions'): S.PROTEGES[t] = set(S.PROTEGES[t]) | {'circuit'}
    S.PROTEGES['conventions'] = set(S.PROTEGES['conventions']) | {'consultation'}; S.PROTEGES['consultations'] = set(S.PROTEGES['consultations']) | {'convention'}
    S.PROTEGES['comptes'] = set(S.PROTEGES['comptes']) | {'circuit', 'referencement'}
    S.PROTEGES['users'] = (set(S.PROTEGES.get('users') or ()) | {'aeroports'}) if S.PROTEGES.get('users') != '*' else '*'
