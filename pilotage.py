"""Pilotage des concessions : calculs inspirés des pratiques des aéroports de référence.

Fonctions pures (listes de dictionnaires en entrée, aucun accès à la base), donc testables seules.
Le CRM ne calcule ici que des indicateurs et des simulations : la redevance définitive et la
facturation restent dans l'ERP.
"""
from datetime import date
from statistics import median

SEUILS = {'panier': 0.40, 'decrochage': 25.0, 'produits': 0.01}   # tolérances des contrôles de ventes
POIDS_AUDIT = {'ecarts': 30, 'retards': 20, 'anomalies': 25, 'decrochage': 15, 'controle': 10}


# ---- utilitaires ----
def an_avant(m): return f'{int(m[:4]) - 1}{m[4:]}'
def an_apres(m): return f'{int(m[:4]) + 1}{m[4:]}'
def mois_suivant(m): a, b = int(m[:4]), int(m[5:7]); return f'{a + (b == 12)}-{b % 12 + 1:02d}'
def les_mois(ventes): return sorted({v['mois'] for v in ventes})
def index_ventes(ventes): return {(v['pdv'], v['mois']): v for v in ventes}
def _evo(a, b): return (a / b - 1) * 100 if b else None
def _r(x, n=1): return None if x is None else round(x, n)
def _n(x): return f'{round(x):,}'.replace(',', '\u202f')


def condition(conv, mois):
    l = [k for k in conv['conditions'] if k['effet'][:7] <= mois]; return (l or conv['conditions'][:1])[-1]


def redevance(conv, mois, ca):
    """Part variable, minimum garanti mensuel et montant retenu (le plus élevé des deux), plus le loyer fixe."""
    c = condition(conv, mois); var = ca * c['taux'] / 100; mg = c['mg'] / 12
    return {'taux': c['taux'], 'variable': var, 'minimum': mg, 'retenu': max(var, mg), 'fixe': c['loyer'] / 12, 'au_minimum': var < mg}


def _quartile(v, serie):
    """Position d'une valeur dans une série : 1 (quart le plus bas) à 4 (quart le plus haut)."""
    s = sorted(x for x in serie if x is not None)
    if v is None or len(s) < 4: return None
    return min(4, sum(x < v for x in s) * 4 // len(s) + 1)


# ---- 1. Indicateurs de référence ----
def indicateurs(aeroports, pdvs, ventes):
    """Par aéroport, sur 12 mois glissants : dépense par passager, taux de pénétration, panier moyen, CA au m²."""
    ms = les_mois(ventes); n, n1 = ms[-12:], ms[-24:-12]; X = index_ventes(ventes); out = []
    for a in aeroports:
        ps = [p for p in pdvs if p['aeroport'] == a['id']]
        if not ps: continue
        ca = sum(X.get((p['id'], m), {}).get('ca', 0) for p in ps for m in n); tk = sum(X.get((p['id'], m), {}).get('tickets', 0) for p in ps for m in n)
        ca1 = sum(X.get((p['id'], m), {}).get('ca', 0) for p in ps for m in n1)
        pax = sum(a['pax'].get(m, 0) for m in n); pax1 = sum(a['pax'].get(m, 0) for m in n1); surf = sum(p.get('surface') or 0 for p in ps if p.get('statut') == 'Ouvert')
        out.append({'aeroport': a['id'], 'nom': a['nom'], 'ca': ca, 'pax': pax, 'tickets': tk, 'surface': surf, 'pdvs': len(ps),
                    'depense_pax': _r(ca / pax, 2) if pax else None, 'depense_pax_n1': _r(ca1 / pax1, 2) if pax1 else None,
                    'penetration': _r(tk / pax * 100, 1) if pax else None, 'panier': _r(ca / tk, 1) if tk else None, 'ca_m2': _r(ca / surf, 0) if surf else None,
                    'evo_ca': _r(_evo(ca, ca1)), 'evo_pax': _r(_evo(pax, pax1))})
    for k in ('depense_pax', 'penetration', 'ca_m2'):
        serie = [o[k] for o in out]
        for o in out: o['q_' + k] = _quartile(o[k], serie)
    tp = sum(o['pax'] for o in out); tc = sum(o['ca'] for o in out); tt = sum(o['tickets'] for o in out); ts = sum(o['surface'] for o in out)
    reseau = {'ca': tc, 'pax': tp, 'depense_pax': _r(tc / tp, 2) if tp else None, 'penetration': _r(tt / tp * 100, 1) if tp else None, 'panier': _r(tc / tt, 1) if tt else None, 'ca_m2': _r(tc / ts, 0) if ts else None}
    return {'mois': n, 'aeroports': sorted(out, key=lambda o: -(o['depense_pax'] or 0)), 'reseau': reseau}


# ---- 2. Minimum garanti ----
def minimum_garanti(conventions, pdvs, ventes, comptes):
    """Pour chaque convention en vigueur : la part variable dépasse-t-elle le minimum garanti ?
    Une convention « au minimum » signale un point de vente sous son potentiel ou un minimum mal calibré."""
    ms = les_mois(ventes)[-12:]; X = index_ventes(ventes); noms = {c['id']: c['nom'] for c in comptes}; P = {p['id']: p for p in pdvs}; out = []
    for v in conventions:
        if v.get('statut') != 'En vigueur' or not v.get('pdv') or v['pdv'] not in P: continue
        suivis = [m for m in ms if m >= v['debut'][:7] and (v['pdv'], m) in X]
        if len(suivis) < 3: continue
        ca = var = mg = fixe = 0; sous = 0
        for m in suivis:
            c = X[(v['pdv'], m)]['ca']; r = redevance(v, m, c); ca += c; var += r['variable']; mg += r['minimum']; fixe += r['fixe']; sous += r['au_minimum']
        k = condition(v, suivis[-1]); seuil = k['mg'] / (k['taux'] / 100) if k['taux'] else None  # CA annuel à partir duquel la part variable dépasse le minimum
        ca_an = ca * 12 / len(suivis)
        out.append({'convention': v['id'], 'ref': v['ref'], 'compte': v['compte'], 'nom': noms.get(v['compte'], ''), 'pdv': v['pdv'], 'enseigne': P[v['pdv']]['enseigne'], 'activite': v.get('activite'), 'aeroport': v.get('aeroport'),
                    'mois': len(suivis), 'mois_au_minimum': sous, 'ca': round(ca), 'variable': round(var), 'minimum': round(mg), 'retenu': round(max(var, mg)), 'fixe': round(fixe),
                    'au_minimum': var < mg, 'couverture': _r(var / mg * 100) if mg else None, 'seuil_ca': round(seuil) if seuil else None, 'ecart_seuil': _r(_evo(ca_an, seuil)) if seuil else None,
                    'taux_effort': _r((max(var, mg) + fixe) / ca * 100) if ca else None, 'fin': v.get('fin')})
    out.sort(key=lambda o: o['couverture'] if o['couverture'] is not None else 1e9)
    n = len(out); au = [o for o in out if o['au_minimum']]
    return {'conventions': out, 'synthese': {'suivies': n, 'au_minimum': len(au), 'part': _r(len(au) / n * 100) if n else None,
            'manque': round(sum(o['minimum'] - o['variable'] for o in au)), 'redevance_variable': round(sum(o['retenu'] for o in out))}}


# ---- 3. Échéancier des conventions ----
def echeancier(conventions, comptes, consultations, aujourd_hui=None, espaces=()):
    """Conventions qui se terminent dans les 18 mois, avec l'action à engager.
    La remise en concurrence d'un espace se prépare 12 à 18 mois avant l'échéance."""
    T = aujourd_hui or date.today(); noms = {c['id']: c['nom'] for c in comptes}; refs = {e['id']: e['ref'] for e in espaces}; out = []
    encours = {k['espace']: k for k in consultations if k.get('espace') and k.get('etape') not in ('Attribuée', 'Infructueuse', 'Annulée')}
    for v in conventions:
        if v.get('statut') != 'En vigueur' or not v.get('fin'): continue
        j = (date.fromisoformat(v['fin'][:10]) - T).days
        if j > 548: continue
        k = encours.get(v.get('espace')); pre = v.get('preavis') or 0
        if j < 0: tranche, action = 'Échue', 'Régulariser : convention échue encore en vigueur'
        elif k: tranche, action = _tranche(j), 'Suivre la consultation ' + k['ref']
        elif j <= 183: tranche, action = _tranche(j), 'Urgent : décider du renouvellement ou lancer la consultation'
        elif j <= 365: tranche, action = _tranche(j), 'Lancer la consultation de l’espace'
        else: tranche, action = _tranche(j), 'Préparer le cahier des charges et le prix de réserve'
        out.append({'convention': v['id'], 'ref': v['ref'], 'compte': v['compte'], 'nom': noms.get(v['compte'], ''), 'objet': v.get('objet'), 'aeroport': v.get('aeroport'), 'activite': v.get('activite'),
                    'espace': v.get('espace'), 'espace_ref': refs.get(v.get('espace')), 'fin': v['fin'], 'jours': j, 'tranche': tranche, 'action': action, 'consultation': k['id'] if k else None,
                    'preavis_depasse': bool(pre and j < pre and not k)})
    out.sort(key=lambda o: o['jours'])
    ordre = ['Échue', 'Moins de 6 mois', '6 à 12 mois', '12 à 18 mois']
    return {'conventions': out, 'tranches': [[t, sum(o['tranche'] == t for o in out)] for t in ordre], 'sans_consultation': sum(not o['consultation'] and o['jours'] <= 365 for o in out)}


def _tranche(j): return 'Moins de 6 mois' if j <= 183 else '6 à 12 mois' if j <= 365 else '12 à 18 mois'


# ---- 4. Qualité des ventes remontées par COSMOS ----
def qualite_ventes(pdvs, ventes, aeroports, dernier_mois=None):
    """Contrôle les ventes des 12 derniers mois. Renvoie les anomalies, chacune avec un identifiant stable."""
    ms = les_mois(ventes)
    if ms:  # calendrier continu : un mois que personne n'a remonté reste un mois attendu
        m, fin, ms = ms[0], ms[-1], []
        while m <= fin: ms.append(m); m = mois_suivant(m)
    if dernier_mois: ms = [m for m in ms if m <= dernier_mois]
    n = ms[-12:]; X = index_ventes(ventes); pax = {a['id']: a['pax'] for a in aeroports}; out = []
    def ajoute(p, m, regle, gravite, detail, **k): out.append({'id': f'AN-{p["id"]}-{m}-{regle}', 'pdv': p['id'], 'compte': p['compte'], 'aeroport': p['aeroport'], 'mois': m, 'regle': regle, 'libelle': REGLES[regle], 'gravite': gravite, 'detail': detail, **k})
    for p in pdvs:
        if p.get('statut') != 'Ouvert': continue
        hist = [X[(p['id'], m)] for m in ms if (p['id'], m) in X]
        paniers = [v['ca'] / v['tickets'] for v in hist if v.get('tickets', 0) > 0 and v.get('ca', 0) > 0]; ref = median(paniers) if len(paniers) >= 6 else None
        for m in n:
            if m < (p.get('ouvert') or '')[:7]: continue
            v = X.get((p['id'], m)); trafic = pax.get(p['aeroport'], {}).get(m, 0)
            if v is None:
                ajoute(p, m, 'manquante', 'Haute', f'Aucune vente reçue alors que le point de vente est ouvert et que l’aéroport a accueilli {_n(trafic)} passagers.'); continue
            ca, tk = v.get('ca') or 0, v.get('tickets') or 0
            if ca < 0 or tk < 0: ajoute(p, m, 'negatif', 'Haute', 'Montant ou nombre de tickets négatif.', valeur=ca)
            elif ca == 0 and trafic > 0: ajoute(p, m, 'nul', 'Haute', 'Chiffre d’affaires nul sur un mois d’activité.', valeur=0)
            elif tk == 0 and ca > 0: ajoute(p, m, 'tickets', 'Moyenne', 'Chiffre d’affaires sans aucun ticket.', valeur=ca)
            else:
                sp = sum(l[2] for l in v.get('prod') or [])
                if v.get('prod') and ca and abs(sp - ca) / ca > SEUILS['produits']:
                    ajoute(p, m, 'produits', 'Moyenne', f'Le détail par produit ({_n(sp)} MAD) ne correspond pas au total ({_n(ca)} MAD).', valeur=ca, attendu=round(sp))
                if ref and tk and abs(ca / tk / ref - 1) > SEUILS['panier']:
                    ajoute(p, m, 'panier', 'Moyenne', f'Panier moyen de {_n(ca / tk)} MAD, contre {_n(ref)} MAD habituellement.', valeur=round(ca / tk), attendu=round(ref))
                a = X.get((p['id'], an_avant(m))); t1 = pax.get(p['aeroport'], {}).get(an_avant(m), 0)
                if a and a.get('ca') and t1 and trafic:
                    ec, et = _evo(ca, a['ca']), _evo(trafic, t1)
                    if et - ec >= SEUILS['decrochage']:
                        ajoute(p, m, 'decrochage', 'Haute' if et - ec >= 40 else 'Moyenne', f'Ventes en recul de {abs(ec):.0f} % sur un an alors que le trafic évolue de {et:+.0f} %.', valeur=round(ca), attendu=round(a['ca'] * trafic / t1), ecart=_r(et - ec))
    return out


REGLES = {'manquante': 'Remontée manquante', 'negatif': 'Montant négatif', 'nul': 'Chiffre d’affaires nul', 'tickets': 'Tickets incohérents', 'produits': 'Détail par produit incohérent',
          'panier': 'Panier moyen atypique', 'decrochage': 'Baisse non expliquée par le trafic'}


# ---- 5. Plan d'audit du CA fondé sur le risque ----
def plan_audit(comptes, pdvs, declarations, ecarts, anomalies, controles, aujourd_hui=None):
    """Classe les concessionnaires par risque de sous-déclaration, pour décider où auditer en premier."""
    T = (aujourd_hui or date.today()).isoformat(); out = []
    for c in comptes:
        ps = [p for p in pdvs if p['compte'] == c['id']]
        if not ps: continue
        ds = [d for d in declarations if d['compte'] == c['id'] and d.get('echeance')]; rendues = [d for d in ds if d.get('recueLe')]
        retard = sum((d['recueLe'] or '')[:10] > d['echeance'] for d in rendues) + sum(not d.get('recueLe') and d['echeance'] < T for d in ds)
        p_ret = retard / len(ds) if ds else 0
        es = [e for e in ecarts if e['compte'] == c['id']]; manque = sum(-e['montant'] for e in es if (e.get('montant') or 0) < 0)
        an = [a for a in anomalies if a['compte'] == c['id'] and a.get('statut', 'Ouverte') in ('Ouverte', 'Rejetée')]
        dec = max([a.get('ecart') or 0 for a in an if a['regle'] == 'decrochage'] or [0])
        ct = sorted([k['date'] for k in controles if k['compte'] == c['id'] and k.get('date')]); dernier = ct[-1][:10] if ct else None
        anciennete = (date.fromisoformat(T) - date.fromisoformat(dernier)).days if dernier else 999
        f = {'ecarts': min(1, len(es) / 3), 'retards': min(1, p_ret / 0.25), 'anomalies': min(1, sum(2 if a['gravite'] == 'Haute' else 1 for a in an) / 4),
             'decrochage': min(1, dec / 50), 'controle': min(1, anciennete / 365)}
        score = round(sum(POIDS_AUDIT[k] * v for k, v in f.items()))
        motifs = [t for t, ok in ((f'{len(es)} écart(s) avec COSMOS', es), (f'{retard} déclaration(s) en retard', retard), (f'{len(an)} anomalie(s) de remontée', an),
                                  (f'ventes décrochées du trafic ({dec:.0f} points)', dec), ('aucun contrôle depuis plus d’un an' if dernier else 'jamais contrôlé', anciennete >= 365)) if ok]
        out.append({'compte': c['id'], 'nom': c['nom'], 'pdvs': len(ps), 'score': score, 'niveau': 'Élevé' if score >= 55 else 'Modéré' if score >= 30 else 'Faible', 'facteurs': {k: round(v * POIDS_AUDIT[k]) for k, v in f.items()},
                    'ecarts': len(es), 'manque': round(manque), 'retards': retard, 'anomalies': len(an), 'dernier_controle': dernier, 'motifs': motifs,
                    'action': 'Audit sur site et rapprochement avec les caisses' if score >= 55 else 'Audit sur pièces : relevés certifiés et rapprochement COSMOS' if score >= 30 else 'Surveillance courante'})
    out.sort(key=lambda o: -o['score'])
    return {'concessionnaires': out, 'poids': POIDS_AUDIT, 'synthese': {n: sum(o['niveau'] == n for o in out) for n in ('Élevé', 'Modéré', 'Faible')}}


# ---- 6. Prévisions de ventes ----
def _prevoir(ca, pax, connus, cible):
    """Prévoit le CA d'un mois : trafic attendu × dépense par passager attendue.
    Trafic : même mois un an plus tôt, corrigé de la tendance des 6 derniers mois connus.
    Dépense par passager : même mois un an plus tôt, corrigée de la tendance des 3 derniers mois connus."""
    def tendance(serie, k):
        a = [m for m in connus[-k:] if serie.get(m) and serie.get(an_avant(m))]
        return sum(serie[m] for m in a) / sum(serie[an_avant(m)] for m in a) if a else 1.0
    ref = an_avant(cible)
    if not pax.get(ref) or not ca.get(ref): return None
    spp = {m: ca[m] / pax[m] for m in ca if pax.get(m)}
    trafic = pax[ref] * min(1.5, max(0.6, tendance(pax, 6))); depense = spp[ref] * min(1.5, max(0.6, tendance(spp, 3)))
    return {'pax': round(trafic), 'depense_pax': round(depense, 2), 'ca': round(trafic * depense)}


def previsions(aeroports, pdvs, ventes, horizon=3):
    """Prévision à trois mois par aéroport, avec une fourchette tirée de l'erreur constatée sur les trois derniers mois connus."""
    ms = les_mois(ventes)
    if len(ms) < 16: return {'mois': [], 'aeroports': [], 'reseau': [], 'erreur': None}
    futurs = []; m = ms[-1]
    for _ in range(horizon): m = mois_suivant(m); futurs.append(m)
    out = []; erreurs = []
    for a in aeroports:
        ids = {p['id'] for p in pdvs if p['aeroport'] == a['id']}
        if not ids: continue
        ca = {}
        for v in ventes:
            if v['pdv'] in ids: ca[v['mois']] = ca.get(v['mois'], 0) + v['ca']
        pax = dict(a['pax']); err = []
        for k in range(1, 4):  # contrôle a posteriori : on rejoue la méthode sur les trois derniers mois connus
            cible = ms[-k]; p = _prevoir(ca, pax, ms[:-k], cible)
            if p and ca.get(cible): err.append(abs(p['ca'] / ca[cible] - 1))
        e = sum(err) / len(err) if err else None
        if e is not None: erreurs.append(e)
        lignes = []; connus = list(ms); ca2, pax2 = dict(ca), dict(pax)
        for f in futurs:
            p = _prevoir(ca2, pax2, connus, f)
            if not p: break
            lignes.append({'mois': f, **p, 'bas': round(p['ca'] * (1 - (e or 0))), 'haut': round(p['ca'] * (1 + (e or 0))), 'n1': round(ca.get(an_avant(f), 0))})
        if lignes: out.append({'aeroport': a['id'], 'nom': a['nom'], 'erreur': _r(e * 100) if e is not None else None, 'previsions': lignes, 'historique': [[m, round(ca.get(m, 0))] for m in ms[-12:]]})
    reseau = [{'mois': f, 'ca': sum(l['ca'] for o in out for l in o['previsions'] if l['mois'] == f), 'bas': sum(l['bas'] for o in out for l in o['previsions'] if l['mois'] == f),
               'haut': sum(l['haut'] for o in out for l in o['previsions'] if l['mois'] == f), 'n1': sum(l['n1'] for o in out for l in o['previsions'] if l['mois'] == f)} for f in futurs]
    hist = [[m, round(sum(v['ca'] for v in ventes if v['mois'] == m))] for m in ms[-12:]]
    return {'mois': futurs, 'aeroports': sorted(out, key=lambda o: -o['previsions'][0]['ca']), 'reseau': reseau, 'historique': hist, 'erreur': _r(sum(erreurs) / len(erreurs) * 100) if erreurs else None}


# ---- 7. Référentiel des pratiques ----
PRATIQUES = [
    {'theme': 'Redevances', 'pratique': 'Redevance égale au plus élevé du minimum garanti et d’un pourcentage du chiffre d’affaires', 'pourquoi': 'Protège le revenu de l’aéroport tout en l’associant à la croissance des ventes. Une convention qui reste au minimum signale une sous-performance.',
     'source': 'ACRP, Resource Manual for Airport In-Terminal Concessions ; enquêtes ACI-NA sur les concessions', 'ecran': 'pilotage/minimum', 'statut': 'Nouveau'},
    {'theme': 'Redevances', 'pratique': 'Relevé annuel certifié du chiffre d’affaires et rapprochement de fin d’année', 'pourquoi': 'Les audits publiés par de grands aéroports rapprochent les caisses, la comptabilité et les déclarations ; le relevé annuel certifié engage le concessionnaire. La maquette ne prévoit aujourd’hui que la certification mensuelle, au dépôt de la déclaration.',
     'source': 'Rapports d’audit de concessions publiés (Port of Seattle, Phoenix, Dallas)', 'ecran': 'declarations', 'statut': 'À prévoir'},
    {'theme': 'Contrôle du chiffre d’affaires', 'pratique': 'Collecte automatique des ventes aux caisses et contrôles de qualité à la réception', 'pourquoi': 'Réduit le délai de collecte et repère les remontées manquantes ou incohérentes avant la facturation.',
     'source': 'Solutions spécialisées de gestion des concessions (collecte en temps réel, portail par rôle)', 'ecran': 'pilotage/qualite', 'statut': 'Nouveau'},
    {'theme': 'Contrôle du chiffre d’affaires', 'pratique': 'Plan d’audit fondé sur le risque', 'pourquoi': 'Les moyens d’audit vont d’abord aux concessionnaires qui cumulent écarts, retards et ventes décrochées du trafic.',
     'source': 'Démarche d’audit interne ; rapports d’audit de concessions publiés par des autorités aéroportuaires', 'ecran': 'pilotage/audit', 'statut': 'Nouveau'},
    {'theme': 'Performance', 'pratique': 'Dépense par passager, taux de pénétration et chiffre d’affaires au m², comparés entre sites', 'pourquoi': 'Ce sont les indicateurs standard du secteur. Rapporter les ventes au trafic permet de comparer des aéroports de tailles différentes.',
     'source': 'ACI, Guide to Airport Performance Measures ; ACRP ; études de comparaison des revenus commerciaux', 'ecran': 'pilotage/reperes', 'statut': 'Nouveau'},
    {'theme': 'Performance', 'pratique': 'Prévision des ventes à partir du trafic attendu', 'pourquoi': 'Croiser ventes et passagers permet d’anticiper les saisons et de préparer les actions commerciales.',
     'source': 'Solutions spécialisées de gestion des concessions ; ACRP', 'ecran': 'pilotage/previsions', 'statut': 'Nouveau'},
    {'theme': 'Cycle des conventions', 'pratique': 'Échéancier des conventions et remise en concurrence préparée 12 à 18 mois à l’avance', 'pourquoi': 'Évite les prolongations subies et laisse le temps de fixer un prix de réserve fondé sur les ventes réelles.',
     'source': 'ACI Europe, code des consultations commerciales ; ACRP', 'ecran': 'pilotage/echeances', 'statut': 'Nouveau'},
    {'theme': 'Cycle des conventions', 'pratique': 'Consultations transparentes : plis scellés, critères pondérés qualité et prix', 'pourquoi': 'L’équilibre entre qualité et offre financière et la transparence des données fournies aux candidats sont au cœur des codes de consultation.',
     'source': 'ACI Europe, code des consultations commerciales', 'ecran': 'consultations', 'statut': 'En place'},
    {'theme': 'Relation avec les concessionnaires', 'pratique': 'Portail partagé : ventes, factures, demandes et documents visibles par le concessionnaire', 'pourquoi': 'Les aéroports de référence partagent les données et les demandes avec leurs concessionnaires pour traiter plus vite et plus clairement.',
     'source': 'Changi Airport Group, plateforme partagée avec les concessionnaires', 'ecran': 'portail-gestion', 'statut': 'En place'},
    {'theme': 'Relation avec les concessionnaires', 'pratique': 'Revues d’affaires périodiques, plans d’action et recommandations partagés', 'pourquoi': 'Passer d’une relation de bailleur à une relation de partenaire qui cherche à faire croître les ventes.',
     'source': 'ACRP ; pratiques des aéroports européens', 'ecran': 'performance/revues', 'statut': 'En place'},
    {'theme': 'Qualité de service', 'pratique': 'Réclamations des passagers rattachées au point de vente et partagées avec le concessionnaire', 'pourquoi': 'Le passager voit l’aéroport comme un tout : le suivi commun permet de tenir les engagements de service.',
     'source': 'Changi Airport Group ; enquêtes ACI-NA (programmes de satisfaction et de suivi)', 'ecran': 'reclamations', 'statut': 'En place'},
    {'theme': 'Qualité de service', 'pratique': 'Contrôles sur site, grilles d’évaluation et pénalités prévues au contrat', 'pourquoi': 'Les normes de service (horaires, propreté, prix, accueil) sont contrôlées et leur non-respect a une conséquence contractuelle.',
     'source': 'ACRP ; enquêtes ACI-NA (audits d’exploitation, visites mystère)', 'ecran': 'controles', 'statut': 'En place'},
    {'theme': 'Sécurité des accès', 'pratique': 'Authentification individuelle, sessions révocables et journal des accès', 'pourquoi': 'Le portail expose des données financières à plusieurs centaines d’utilisateurs externes.',
     'source': 'Exigences du lot 2 (16.07, 16.08, 17.10)', 'ecran': 'administration/habilitations', 'statut': 'Nouveau'},
    {'theme': 'Cartographie et lecture par site', 'pratique': 'Carte du réseau : occupation et ventes de chaque site, comparées à l’an passé, avec descente jusqu’à la concession', 'pourquoi': 'À Pittsburgh, le SIG sert à savoir quels espaces de concession sont occupés et un tableau de bord en donne les statistiques. L’affichage des ventes de chaque emplacement sur la carte est rapporté pour Charlotte. La lecture va du réseau à l’aéroport, puis au local et à son exploitant.',
     'source': 'Esri, aéroport de Pittsburgh (suivi cartographique des espaces de concession, tableau de bord Concessions) ; ACRP, rapport 279 (Charlotte)', 'ecran': 'carte', 'statut': 'Nouveau', 'controle': 'Pittsburgh : source lue le 28/12/2026. Charlotte : page non consultable, à confirmer avant diffusion.'},
    {'theme': 'Cartographie et lecture par site', 'pratique': 'Chaque espace cartographié relié à sa convention et à ses ventes par un identifiant unique', 'pourquoi': 'Les logiciels de gestion du domaine aéroportuaire relient chaque bail à l’inventaire des espaces fourni par le SIG, et enregistrent les ventes mensuelles et le minimum garanti. La carte ouvre alors le contrat, l’échéance et le chiffre d’affaires du local sans ressaisie.',
     'source': 'Amadeus, fiche produit PROPworks (baux reliés aux espaces du SIG, ventes des concessions, interfaces ERP et SIG)', 'ecran': 'carte/CMN', 'statut': 'Nouveau', 'controle': 'Source lue le 28/12/2026.'},
    {'theme': 'Cartographie et lecture par site', 'pratique': 'Espaces loués et espaces disponibles lus séparément, avec l’échéance des conventions', 'pourquoi': 'Deux vues sont rapportées pour l’aéroport de Miami : ce qui est loué, et ce qui est à commercialiser ou se libère bientôt.',
     'source': 'Esri, ArcGIS Indoors à l’aéroport de Miami', 'ecran': 'espaces', 'statut': 'En place', 'controle': 'Page non consultable lors de la vérification : à confirmer avant diffusion.'},
    {'theme': 'Cartographie et lecture par site', 'pratique': 'Taux d’occupation donné en surface et en nombre d’espaces, règle de calcul affichée', 'pourquoi': 'Le code ACI EUROPE des consultations commerciales demande la surface totale et la surface par boutique, mais ne définit pas de taux d’occupation. Un taux publié sans sa règle ne se compare pas d’un aéroport à l’autre : la maquette retient la surface et donne le nombre d’espaces à côté.',
     'source': 'ACI EUROPE, Tender Code (novembre 2026) ; choix de la maquette', 'ecran': 'carte', 'statut': 'Nouveau', 'controle': 'Source lue le 28/12/2026.'},
    {'theme': 'Cartographie et lecture par site', 'pratique': 'Ventes par passager lues avant les ventes au m²', 'pourquoi': 'Les ventes par passager mesurent la performance d’ensemble du programme commercial. Les ventes au m² mesurent la productivité de la surface : elles flattent un aéroport qui manque de boutiques. Le code ACI EUROPE cite les deux indicateurs sans les hiérarchiser.',
     'source': 'ACRP, Resource Manual for Airport In-Terminal Concessions (rapport 54) ; ACI EUROPE, Tender Code (novembre 2026)', 'ecran': 'carte', 'statut': 'Nouveau', 'controle': 'ACI EUROPE : source lue le 28/12/2026. ACRP 54 : page non consultable, à confirmer avant diffusion.'},
    {'theme': 'Cartographie et lecture par site', 'pratique': 'Plans intérieurs géoréférencés des terminaux, tenus à jour dans le SIG', 'pourquoi': 'La maquette montre un contour schématique du pays et des plans fictifs. Les plans réels viendront du SIG du projet, avec le même identifiant d’espace, pour situer chaque concession dans son terminal.',
     'source': 'Esri, aéroport de Pittsburgh (SIG, maquette numérique du bâtiment et jumeau numérique) ; Amadeus PROPworks (espaces issus du SIG)', 'ecran': 'espaces', 'statut': 'À prévoir', 'controle': 'Source lue le 28/12/2026.'},
    {'theme': 'Relation avec les concessionnaires', 'pratique': 'Comparaison rendue au concessionnaire : ses résultats face à la moyenne anonyme de son activité', 'pourquoi': 'Un concessionnaire partage plus volontiers ses ventes quand il reçoit en retour de quoi se situer. La moyenne reste masquée sous un nombre minimal d’exploitants.',
     'source': 'Veovo, Concessionaire Analyzer+ ; ACRP, rapport 279', 'ecran': 'portail-gestion', 'statut': 'En place', 'controle': 'Page non consultable lors de la vérification : à confirmer avant diffusion.'},
    {'theme': 'Relation avec les concessionnaires', 'pratique': 'Partage de données à double sens inscrit au contrat : ventes et indicateurs du concessionnaire, trafic par terminal fourni chaque mois par l’aéroport', 'pourquoi': 'Le code ACI EUROPE recommande une obligation réciproque dans la convention : le concessionnaire fournit ventes, dépense par passager, panier moyen, taux de pénétration et ventes au m² ; l’aéroport fournit le trafic par terminal, réalisé et prévu, au moins chaque mois. Le portail de la maquette ne donne pas encore le trafic au concessionnaire.',
     'source': 'ACI EUROPE, Tender Code (novembre 2026), partage réciproque de données pendant le contrat', 'ecran': 'portail-gestion', 'statut': 'À prévoir', 'controle': 'Source lue le 28/12/2026.'},
]
