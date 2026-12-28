"""Carte du réseau : occupation et chiffre d'affaires par aéroport, puis détail par concession et par concessionnaire.

Fonctions pures (listes de dictionnaires en entrée, aucun accès à la base), donc testables seules.
Le chiffre d'affaires vient des ventes remontées par COSMOS : le CRM le présente et le compare, il ne facture rien.

Trois niveaux, du plus large au plus fin :
- `carte_reseau` : un point par aéroport, avec le total du réseau ;
- `fiche_aeroport` : les concessions (une ligne par espace) et les concessionnaires d'un aéroport ;
- `fiche_concessionnaire` : un concessionnaire dans un aéroport, avec le journal de son activité.

Périodes comparées : le dernier mois reçu, l'année en cours jusqu'à ce mois, et les douze derniers mois,
chacune face à la même période un an plus tôt.
"""
from datetime import date, timedelta

OCCUPES = ('Loué', 'Occupé', 'À libérer')     # un espace « À libérer » est encore exploité jusqu'à la fin de sa convention
CLOSES = ('Résolue', 'Clôturée')              # demandes qui n'appellent plus de suite
SUIVIS = ('activites', 'reclamations', 'declarations', 'controles')
FENETRE = 90                                  # jours retenus pour compter les échanges récents
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')


# ---------------------------------------------------------------- périodes et sommes
def an_avant(m):
    return f'{int(m[:4]) - 1}{m[4:]}'


def mois_fr(m):
    return f'{MOIS[int(m[5:7]) - 1]} {m[:4]}'


def mois_avant(m):
    a, b = int(m[:4]), int(m[5:7])
    return f'{a - (b == 1)}-{(b - 2) % 12 + 1:02d}'


def periodes(ventes):
    """Périodes de comparaison, calées sur le dernier mois reçu. Sans vente, les listes sont vides."""
    ms = sorted({v['mois'] for v in ventes})
    if not ms:
        return {'mois': None, 'mois_n1': None, 'annee': [], 'annee_n1': [], 'glissant': [], 'glissant_n1': []}
    m = ms[-1]
    annee = [f'{m[:4]}-{i:02d}' for i in range(1, int(m[5:7]) + 1)]
    glissant = [m]
    while len(glissant) < 12:
        glissant.insert(0, mois_avant(glissant[0]))
    return {'mois': m, 'mois_n1': an_avant(m), 'annee': annee, 'annee_n1': [an_avant(q) for q in annee],
            'glissant': glissant, 'glissant_n1': [an_avant(q) for q in glissant]}


def index_ventes(ventes):
    return {(v['pdv'], v['mois']): v.get('ca') or 0 for v in ventes}


def _ca(X, ids, mois):
    return sum(X.get((p, m), 0) for p in ids for m in mois)


def _evo(a, b):
    return round((a / b - 1) * 100, 1) if b else None


def _part(a, total):
    return round(100 * a / total, 1) if total else None


def _comparable(X, ids, mois, mois_n1):
    """Évolution à périmètre comparable : seuls comptent les points de vente qui ont vendu sur les deux périodes."""
    communs = [p for p in ids if any(X.get((p, m)) for m in mois) and any(X.get((p, m)) for m in mois_n1)]
    return _evo(_ca(X, communs, mois), _ca(X, communs, mois_n1))


def _chiffres(X, ids, P):
    """Chiffre d'affaires du mois, de l'année et des douze mois, chacun avec la même période un an avant."""
    out = {}
    for k, a, b in (('mois', [P['mois']] if P['mois'] else [], [P['mois_n1']] if P['mois_n1'] else []),
                    ('annee', P['annee'], P['annee_n1']), ('glissant', P['glissant'], P['glissant_n1'])):
        n, n1 = _ca(X, ids, a), _ca(X, ids, b)
        out['ca_' + k] = n
        out['ca_' + k + '_n1'] = n1
        out['evo_' + k] = _evo(n, n1)
    return out


def mesure(espaces, pdvs, X, P, pax=None):
    """Indicateurs d'un ensemble d'espaces et de leurs points de vente.

    Le taux d'occupation est donné en surface (m² occupés sur m² commercialisables) et en nombre d'espaces.
    """
    occ = [e for e in espaces if e.get('statut') in OCCUPES]
    st = sum(e.get('surface') or 0 for e in espaces)
    so = sum(e.get('surface') or 0 for e in occ)
    ouverts = [p for p in pdvs if p.get('statut', 'Ouvert') == 'Ouvert']
    ids = [p['id'] for p in pdvs]
    compte = lambda s: sum(1 for e in espaces if e.get('statut') == s)
    out = {'espaces': len(espaces), 'occupes': len(occ), 'disponibles': compte('Disponible'), 'reserves': compte('Réservé'), 'a_liberer': compte('À libérer'),
           'surface': st, 'surface_occupee': so, 'occupation': round(100 * so / st, 1) if st else None,
           'occupation_nombre': round(100 * len(occ) / len(espaces), 1) if espaces else None,
           'concessions': len(ouverts), 'concessionnaires': len({p['compte'] for p in ouverts if p.get('compte')}),
           **_chiffres(X, ids, P)}
    out['evo_annee_comparable'] = _comparable(X, ids, P['annee'], P['annee_n1'])
    out['ca_m2'] = round(out['ca_glissant'] / so) if so else None
    if pax is not None:
        pa, pa1 = sum(pax.get(m, 0) for m in P['annee']), sum(pax.get(m, 0) for m in P['annee_n1'])
        out.update(pax_annee=pa, evo_pax=_evo(pa, pa1),
                   depense_pax=round(out['ca_annee'] / pa, 2) if pa else None,
                   depense_pax_n1=round(out['ca_annee_n1'] / pa1, 2) if pa1 else None)
    return out


# ---------------------------------------------------------------- niveau 1 : le réseau
def carte_reseau(aeroports, espaces, pdvs, ventes, activite=None, region=None):
    """Un point par aéroport, avec les indicateurs à poser sur la carte, et le total du réseau.

    `activite` et `region` restreignent le calcul ; les listes de choix, elles, restent complètes.
    """
    P = periodes(ventes)
    X = index_ventes(ventes)
    activites = sorted({e['activite'] for e in espaces if e.get('activite')})
    regions = sorted({a['region'] for a in aeroports if a.get('region')})
    if activite:
        espaces = [e for e in espaces if e.get('activite') == activite]
        pdvs = [p for p in pdvs if p.get('activite') == activite]
    retenus = [a for a in aeroports if not region or a.get('region') == region]
    points, pax_reseau = [], {}
    for a in retenus:
        es = [e for e in espaces if e.get('aeroport') == a['id']]
        ps = [p for p in pdvs if p.get('aeroport') == a['id']]
        pax = a.get('pax') or {}
        for m, n in pax.items():
            pax_reseau[m] = pax_reseau.get(m, 0) + n
        points.append({'id': a['id'], 'nom': a['nom'], 'region': a.get('region'), 'lat': a.get('lat'), 'lon': a.get('lon'), **mesure(es, ps, X, P, pax)})
    ids = {a['id'] for a in retenus}
    reseau = mesure([e for e in espaces if e.get('aeroport') in ids], [p for p in pdvs if p.get('aeroport') in ids], X, P, pax_reseau)
    points.sort(key=lambda o: (-o['ca_annee'], o['nom']))
    return {'periodes': P, 'aeroports': points, 'reseau': reseau, 'regions': regions, 'activites': activites,
            'filtres': {'activite': activite or '', 'region': region or ''}}


def couche_geojson(carte):
    """La même carte au format GeoJSON (RFC 7946), pour la charger comme couche dans un SIG."""
    P = carte['periodes']
    cles = ('nom', 'region', 'espaces', 'occupes', 'disponibles', 'surface', 'surface_occupee', 'occupation', 'concessions', 'concessionnaires',
            'ca_mois', 'ca_mois_n1', 'evo_mois', 'ca_annee', 'ca_annee_n1', 'evo_annee', 'ca_glissant', 'evo_glissant', 'ca_m2', 'depense_pax')
    return {'type': 'FeatureCollection',
            'periode': {'mois': P['mois'], 'annee_jusqu_a': P['mois'], 'devise': 'MAD', **carte['filtres']},
            'features': [{'type': 'Feature', 'id': a['id'],
                          'geometry': {'type': 'Point', 'coordinates': [a['lon'], a['lat']]},
                          'properties': {'code': a['id'], **{k: a.get(k) for k in cles}}}
                         for a in carte['aeroports'] if a.get('lat') is not None and a.get('lon') is not None]}


# ---------------------------------------------------------------- suivi de l'activité
def _acces(suivi):
    """Ce que le profil a le droit de lire : une liste absente (None) vaut « réservé »."""
    return {k: (suivi or {}).get(k) is not None for k in SUIVIS}


def suivi_compte(compte, ids_pdv, aeroport, suivi, jour=None):
    """Activité d'un concessionnaire dans un aéroport : échanges, demandes ouvertes, déclarations en retard, dernier contrôle.

    Les échanges (visites, appels, réunions) sont tenus par compte, pas par aéroport : ils valent pour tous ses sites.
    Une valeur à None signifie que le profil n'a pas accès à la donnée, ou qu'il n'y a rien à montrer : `_acces` les départage.
    """
    suivi = suivi or {}
    j = jour or date.today().isoformat()
    depuis = (date.fromisoformat(j) - timedelta(days=FENETRE)).isoformat()
    ids = set(ids_pdv)
    out = {'derniere_interaction': None, 'interactions': None, 'prochaine': None, 'demandes_ouvertes': None, 'declarations_retard': None, 'dernier_controle': None}
    acts = suivi.get('activites')
    if acts is not None:
        faits = [a for a in acts if a.get('compte') == compte and a.get('type') != 'Tâche' and a.get('statut') == 'Fait']
        prevus = [a for a in acts if a.get('compte') == compte and a.get('type') != 'Tâche' and a.get('statut') == 'Prévu' and a['date'][:10] >= j]
        out['derniere_interaction'] = max((a['date'][:10] for a in faits), default=None)
        out['interactions'] = sum(1 for a in faits if a['date'][:10] >= depuis)
        out['prochaine'] = min((a['date'][:10] for a in prevus), default=None)
    recs = suivi.get('reclamations')
    if recs is not None:
        out['demandes_ouvertes'] = sum(1 for r in recs if r.get('compte') == compte and _ici(r, ids, aeroport) and r.get('statut') not in CLOSES)
    decl = suivi.get('declarations')
    if decl is not None:
        out['declarations_retard'] = sum(1 for d in decl if d.get('pdv') in ids and d.get('statut') == 'Attendue' and d.get('echeance', '') < j)
    ctrl = suivi.get('controles')
    if ctrl is not None:
        l = sorted((c for c in ctrl if c.get('pdv') in ids and c.get('note') is not None), key=lambda c: c['date'])
        out['dernier_controle'] = {'date': l[-1]['date'][:10], 'note': l[-1]['note']} if l else None
    return out


def _ici(r, ids, aeroport):
    """Une demande concerne l'aéroport si elle vise un de ses points de vente ou, à défaut, l'aéroport lui-même."""
    return r.get('pdv') in ids if r.get('pdv') else r.get('aeroport') == aeroport


def journal_compte(compte, pdvs_ici, aeroport, suivi, jour=None, limite=15):
    """Derniers événements d'un concessionnaire dans un aéroport, du plus récent au plus ancien."""
    suivi = suivi or {}
    j = jour or date.today().isoformat()
    ids = {p['id'] for p in pdvs_ici}
    enseigne = {p['id']: p.get('enseigne') or p['id'] for p in pdvs_ici}
    l = []
    for a in suivi.get('activites') or []:
        if a.get('compte') == compte and a.get('type') != 'Tâche':
            l.append({'date': a['date'][:10], 'nature': a['type'], 'libelle': a.get('objet', ''), 'statut': a.get('statut'), 'lien': '#/activites/' + a['id'], 'site': False})
    for r in suivi.get('reclamations') or []:
        if r.get('compte') == compte and _ici(r, ids, aeroport):
            l.append({'date': r['recue'][:10], 'nature': 'Demande', 'libelle': f"{r.get('ref', r['id'])} : {r.get('objet', '')}", 'statut': r.get('statut'), 'lien': '#/reclamations/' + r['id'], 'site': True})
    for d in suivi.get('declarations') or []:
        retard = d.get('statut') == 'Attendue' and d.get('echeance', '') < j
        if d.get('pdv') in ids and (retard or (d.get('recueLe') or '') >= (date.fromisoformat(j) - timedelta(days=FENETRE)).isoformat()):
            l.append({'date': d.get('recueLe') or d['echeance'], 'nature': 'Déclaration de CA', 'libelle': f"{enseigne[d['pdv']]}, {mois_fr(d['mois'])}",
                      'statut': 'En retard' if retard else d.get('statut'), 'lien': '#/declarations', 'site': True})
    for c in suivi.get('controles') or []:
        if c.get('pdv') in ids:
            l.append({'date': c['date'][:10], 'nature': 'Contrôle', 'libelle': f"{enseigne[c['pdv']]}" + (f", note {c['note']} sur 100" if c.get('note') is not None else ''),
                      'statut': c.get('statut'), 'lien': '#/controles', 'site': True})
    l.sort(key=lambda q: (q['date'], q['nature'], q['libelle']), reverse=True)
    return l[:limite]


# ---------------------------------------------------------------- niveau 2 : un aéroport
def _ligne_concession(e, p, X, P, noms, conv, total):
    """Une ligne par espace : qui l'occupe, ce qu'il vend, et sa place dans le chiffre d'affaires de l'aéroport."""
    o = {'espace': e.get('id'), 'ref': e.get('ref') or (p or {}).get('enseigne'), 'zone': e.get('zone'), 'terminal': e.get('terminal'), 'surface': e.get('surface') or (p or {}).get('surface'),
         'activite': e.get('activite') or (p or {}).get('activite'), 'statut': e.get('statut'), 'pdv': None, 'enseigne': None, 'compte': None, 'concessionnaire': None,
         'convention': None, 'convention_ref': None, 'fin': None,
         'ca_mois': None, 'evo_mois': None, 'ca_annee': None, 'evo_annee': None, 'ca_m2': None, 'part': None}
    if not p:
        return o
    c = _chiffres(X, [p['id']], P)
    v = (conv or {}).get(p.get('convention'))
    surf = o['surface'] or 0
    o.update(pdv=p['id'], enseigne=p.get('enseigne'), compte=p.get('compte'), concessionnaire=noms.get(p.get('compte')),
             convention=v['id'] if v else None, convention_ref=v.get('ref') if v else None, fin=v.get('fin') if v else None,
             ca_mois=c['ca_mois'], evo_mois=c['evo_mois'], ca_annee=c['ca_annee'], evo_annee=c['evo_annee'],
             ca_m2=round(c['ca_glissant'] / surf) if surf else None, part=_part(c['ca_annee'], total))
    return o


def _concessions(es, ps, X, P, noms, conv, total):
    par_id = {p['id']: p for p in ps}
    lignes, vus = [], set()
    for e in es:
        p = par_id.get(e.get('pdv'))
        if p:
            vus.add(p['id'])
        lignes.append(_ligne_concession(e, p, X, P, noms, conv, total))
    for p in ps:                                  # point de vente sans espace rattaché : il vend, il doit apparaître
        if p['id'] not in vus:
            lignes.append(_ligne_concession({'statut': 'Occupé'}, p, X, P, noms, conv, total))
    lignes.sort(key=lambda o: (o['ca_annee'] is None, -(o['ca_annee'] or 0), o['ref'] or ''))
    return lignes


def _repartition(es, ps, X, P, cle):
    out = []
    for k in sorted({e.get(cle) or 'Non précisé' for e in es}):
        l = [e for e in es if (e.get(cle) or 'Non précisé') == k]
        ids = {e.get('pdv') for e in l if e.get('pdv')}
        m = mesure(l, [p for p in ps if p['id'] in ids], X, P)
        out.append({'cle': k, **{q: m[q] for q in ('espaces', 'surface', 'occupation', 'ca_annee', 'evo_annee', 'ca_mois', 'evo_mois')}})
    return sorted(out, key=lambda o: -o['ca_annee'])


def _serie(X, ids, P, pax=None):
    return [{'mois': m, 'ca': _ca(X, ids, [m]), 'ca_n1': _ca(X, ids, [an_avant(m)]), 'pax': (pax or {}).get(m)} for m in P['glissant']]


def fiche_aeroport(aeroport, espaces, pdvs, ventes, comptes, conventions=None, suivi=None, jour=None):
    """Détail d'un aéroport : ses indicateurs, ses concessions (une ligne par espace) et ses concessionnaires avec leur activité."""
    P = periodes(ventes)
    X = index_ventes(ventes)
    es = [e for e in espaces if e.get('aeroport') == aeroport['id']]
    ps = [p for p in pdvs if p.get('aeroport') == aeroport['id']]
    pax = aeroport.get('pax') or {}
    synthese = mesure(es, ps, X, P, pax)
    total = synthese['ca_annee']
    noms = {c['id']: c['nom'] for c in comptes}
    par_compte = {c['id']: c for c in comptes}
    conv = {v['id']: v for v in conventions} if conventions is not None else None
    concessionnaires = []
    for cid in sorted({p['compte'] for p in ps if p.get('compte')}):
        siens = [p for p in ps if p.get('compte') == cid]
        ids = [p['id'] for p in siens]
        c = par_compte.get(cid, {})
        ch = _chiffres(X, ids, P)
        surf = sum(p.get('surface') or 0 for p in siens)
        fins = [conv[p['convention']]['fin'] for p in siens if conv and p.get('convention') in conv and conv[p['convention']].get('statut') == 'En vigueur']
        concessionnaires.append({'compte': cid, 'nom': noms.get(cid, cid), 'categorie': c.get('categorie'), 'secteur': c.get('secteur'), 'statut': c.get('statut'),
                                 'concessions': len(siens), 'enseignes': sorted({p.get('enseigne') for p in siens if p.get('enseigne')}), 'surface': surf,
                                 'ca_mois': ch['ca_mois'], 'evo_mois': ch['evo_mois'], 'ca_annee': ch['ca_annee'], 'evo_annee': ch['evo_annee'],
                                 'ca_m2': round(ch['ca_glissant'] / surf) if surf else None, 'part': _part(ch['ca_annee'], total),
                                 'fin_convention': min(fins) if fins else None,
                                 'suivi': suivi_compte(cid, ids, aeroport['id'], suivi, jour)})
    concessionnaires.sort(key=lambda o: (-o['ca_annee'], o['nom']))
    return {'aeroport': {k: aeroport.get(k) for k in ('id', 'nom', 'region', 'lat', 'lon')}, 'periodes': P, 'synthese': synthese,
            'serie': _serie(X, [p['id'] for p in ps], P, pax),
            'concessions': _concessions(es, ps, X, P, noms, conv, total), 'concessionnaires': concessionnaires,
            'zones': _repartition(es, ps, X, P, 'zone'), 'activites': _repartition(es, ps, X, P, 'activite'),
            'acces': {**_acces(suivi), 'conventions': conv is not None}}


# ---------------------------------------------------------------- niveau 3 : un concessionnaire dans un aéroport
def fiche_concessionnaire(aeroport, compte, aeroports, espaces, pdvs, ventes, conventions=None, suivi=None, jour=None):
    """Un concessionnaire dans un aéroport : performance, concessions, journal d'activité, et ses autres aéroports.

    Renvoie None si ce compte n'exploite aucun point de vente dans cet aéroport.
    """
    siens = [p for p in pdvs if p.get('compte') == compte['id']]
    ici = [p for p in siens if p.get('aeroport') == aeroport['id']]
    if not ici:
        return None
    P = periodes(ventes)
    X = index_ventes(ventes)
    ids = [p['id'] for p in ici]
    tous_ici = [p['id'] for p in pdvs if p.get('aeroport') == aeroport['id']]
    total = _ca(X, tous_ici, P['annee'])
    es = [e for e in espaces if e.get('aeroport') == aeroport['id'] and e.get('pdv') in set(ids)]
    conv = {v['id']: v for v in conventions} if conventions is not None else None
    noms = {compte['id']: compte['nom']}
    perf = mesure(es, ici, X, P)
    perf['part'] = _part(perf['ca_annee'], total)
    ailleurs = []
    for a in aeroports:
        la = [p for p in siens if p.get('aeroport') == a['id']]
        if la and a['id'] != aeroport['id']:
            ch = _chiffres(X, [p['id'] for p in la], P)
            ailleurs.append({'aeroport': a['id'], 'nom': a['nom'], 'concessions': len(la), 'ca_annee': ch['ca_annee'], 'evo_annee': ch['evo_annee']})
    ailleurs.sort(key=lambda o: -o['ca_annee'])
    return {'aeroport': {k: aeroport.get(k) for k in ('id', 'nom', 'region')},
            'compte': {k: compte.get(k) for k in ('id', 'nom', 'categorie', 'secteur', 'statut', 'resp')},
            'periodes': P, 'performance': perf, 'serie': _serie(X, ids, P),
            'concessions': _concessions(es, ici, X, P, noms, conv, total),
            'suivi': suivi_compte(compte['id'], ids, aeroport['id'], suivi, jour),
            'journal': journal_compte(compte['id'], ici, aeroport['id'], suivi, jour),
            'ailleurs': ailleurs, 'acces': {**_acces(suivi), 'conventions': conv is not None}}
