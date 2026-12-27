"""Calculs de la version 3 : fonctions pures, testées sans serveur.

Qualité des données, doublons, engagement, risque, affectation, score des leads, délais de service,
périodisation des objectifs, effet d'un plan d'action, agenda (iCalendar), double facteur (TOTP).
"""
import base64, hashlib, hmac, re, struct, time, unicodedata
from datetime import date, datetime, timedelta


def norme(s):
    """Forme de comparaison : sans accent, sans ponctuation, sans forme juridique."""
    s = unicodedata.normalize('NFD', str(s or '').lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    s = re.sub(r'\b(sarl|sa|sas|s\.a\.|ste|societe|groupe)\b', ' ', s)
    return re.sub(r'[^a-z0-9]', '', s)


def tel(s): return re.sub(r'\D', '', str(s or ''))[-9:]


# ---------------------------------------------------------------- doublons
def doublons(lignes, criteres, seuil=1):
    """Paires d'enregistrements qui partagent au moins `seuil` critères. Chaque critère est un nom de champ."""
    cle = {'nom': norme, 'societe': norme, 'adresse': norme, 'tel': tel, 'email': lambda v: str(v or '').strip().lower(), 'ice': lambda v: str(v or '').strip()}
    index = {}
    for r in lignes:
        for c in criteres:
            v = cle.get(c, norme)(r.get(c))
            if v and len(v) >= 4 and not (c == 'tel' and v.count('0') >= 7): index.setdefault((c, v), []).append(r['id'])
    paires = {}
    for (c, _), ids in index.items():
        ids = sorted(set(ids))
        for i, a in enumerate(ids):
            for b in ids[i + 1:]: paires.setdefault((a, b), []).append(c)
    return sorted(({'a': a, 'b': b, 'criteres': sorted(set(cs))} for (a, b), cs in paires.items() if len(set(cs)) >= seuil), key=lambda p: (-len(p['criteres']), p['a'], p['b']))


# ---------------------------------------------------------------- qualité des données
FORMATS = {'ice': (r'^\d{15}$', '15 chiffres attendus'), 'email': (r'^[^@\s]+@[^@\s]+\.[^@\s]+$', 'adresse e-mail invalide'), 'tel': (r'^[\d +().-]{9,20}$', 'numéro de téléphone invalide')}
LIBELLES = {'ice': 'ICE', 'rc': 'Registre du commerce', 'adresse': 'Adresse', 'email': 'E-mail', 'tel': 'Téléphone', 'resp': 'Responsable', 'fonction': 'Fonction', 'ville': 'Ville', 'secteur': 'Activité', 'categorie': 'Catégorie', 'role': 'Rôle dans la décision'}


def qualite_donnees(comptes, contacts, pdvs, conventions, regles, listes=None):
    """Liste des défauts : champ manquant, format invalide, incohérence entre compte, contact et organisation."""
    out = []; listes = listes or {}
    def defaut(t, r, regle, texte, champ=''): out.append({'id': f'Q-{t}-{r["id"]}-{regle}-{champ}', 'type': t, 'rid': r['id'], 'nom': r.get('nom') or r['id'], 'regle': regle, 'champ': champ, 'texte': texte})
    actifs = [c for c in comptes if c.get('statut') not in ('Fusionné', 'Désactivé')]
    ids = {c['id'] for c in comptes}; par_compte = {}
    for p in contacts: par_compte.setdefault(p.get('compte'), []).append(p)
    for c in actifs:
        prospect = c.get('statut') == 'Prospect'
        for k in regles.get('comptes', []):
            if not c.get(k) and not (prospect and k in ('ice', 'rc')): defaut('comptes', c, 'Champ manquant', f'{LIBELLES.get(k, k)} non renseigné', k)
        for k, (rx, msg) in FORMATS.items():
            if c.get(k) and not re.match(rx, str(c[k])): defaut('comptes', c, 'Format invalide', f'{LIBELLES.get(k, k)} : {msg}', k)
        if c.get('categorie') and listes.get('categoriesCompte') and c['categorie'] not in listes['categoriesCompte']: defaut('comptes', c, 'Valeur hors référentiel', f'Catégorie « {c["categorie"]} » absente du référentiel', 'categorie')
        if c.get('parent') and c['parent'] not in ids: defaut('comptes', c, 'Incohérence', 'Société mère introuvable', 'parent')
        if c.get('parent') == c['id']: defaut('comptes', c, 'Incohérence', 'Le compte est sa propre société mère', 'parent')
        ps = [p for p in par_compte.get(c['id'], []) if p.get('statut', 'Actif') == 'Actif']
        if not prospect and not ps: defaut('comptes', c, 'Incohérence', 'Aucun interlocuteur actif', 'contacts')
        elif ps and not any(p.get('principal') for p in ps): defaut('comptes', c, 'Incohérence', 'Aucun contact principal désigné', 'contacts')
        if sum(1 for p in ps if p.get('principal')) > 1: defaut('comptes', c, 'Incohérence', 'Plusieurs contacts principaux', 'contacts')
        if c.get('statut') == 'Actif' and not any(v['compte'] == c['id'] and v['statut'] == 'En vigueur' for v in conventions) and 'Partenaire' not in c.get('roles', []): defaut('comptes', c, 'Incohérence', 'Compte actif sans convention en vigueur', 'statut')
        if c.get('statut') == 'Prospect' and any(p['compte'] == c['id'] and p['statut'] == 'Ouvert' for p in pdvs): defaut('comptes', c, 'Incohérence', 'Prospect qui exploite déjà un point de vente', 'statut')
    for p in contacts:
        if p.get('statut', 'Actif') != 'Actif': continue
        for k in regles.get('contacts', []):
            if not p.get(k): defaut('contacts', p, 'Champ manquant', f'{LIBELLES.get(k, k)} non renseigné', k)
        for k in ('email', 'tel'):
            if p.get(k) and not re.match(FORMATS[k][0], str(p[k])): defaut('contacts', p, 'Format invalide', f'{LIBELLES[k]} : {FORMATS[k][1]}', k)
        if p.get('compte') not in ids: defaut('contacts', p, 'Incohérence', 'Compte de rattachement introuvable', 'compte')
    return out


def completude(r, champs):
    """Part des champs attendus renseignés, de 0 à 100."""
    return round(100 * sum(1 for k in champs if r.get(k) not in (None, '', [])) / len(champs)) if champs else 100


# ---------------------------------------------------------------- engagement et risque
def engagement(compte, contacts, activites, evenements, declarations, reclamations, messages, poids, jour=None, fenetre=180):
    """Indice d'engagement de 0 à 100, avec le détail par facteur. Chaque facteur est borné à 100."""
    T = jour or date.today().isoformat(); debut = (date.fromisoformat(T) - timedelta(days=fenetre)).isoformat(); cid = compte['id']
    ids = {p['id'] for p in contacts if p.get('compte') == cid or any(r.get('compte') == cid for r in p.get('rattachements', []))}
    acts = [a for a in activites if a.get('compte') == cid and a.get('statut') == 'Fait' and debut <= a['date'][:10] <= T]
    inv = [i for ev in evenements if debut <= ev['date'][:10] <= T or ev['date'][:10] > T for i in ev.get('invites', []) if i.get('contact') in ids]
    dec = [d for d in declarations if d['compte'] == cid and d.get('echeance') and debut <= d['echeance'] <= T]
    sol = [m for m in messages if m.get('compte') == cid and debut <= m['date'][:10] <= T]
    rec = [r for r in reclamations if r.get('compte') == cid and debut <= r['recue'][:10] <= T]
    f = {'interactions': min(100, len(acts) * 100 / max(1, fenetre / 30)),            # une interaction par mois = 100
         'reponses': 100 * sum(1 for m in sol if m.get('reponse')) / len(sol) if sol else 50,
         'evenements': 100 * sum(1 for i in inv if i.get('reponse') == 'Inscrit' or i.get('present')) / len(inv) if inv else 50,
         'portail': 100 * sum(1 for d in dec if d.get('recueLe') and d['recueLe'] <= d['echeance']) / len(dec) if dec else 50,
         'reclamations': max(0, 100 - 20 * len(rec))}
    tot = sum(float(poids.get(k, 0)) for k in f) or 1
    return {'indice': round(sum(f[k] * float(poids.get(k, 0)) for k in f) / tot), 'facteurs': {k: round(v) for k, v in f.items()}, 'volumes': {'interactions': len(acts), 'sollicitations': len(sol), 'invitations': len(inv), 'declarations': len(dec), 'reclamations': len(rec)}}


def signaux_risque(compte, evo_ca, retards, reclamations_ouvertes, jours_fin, indice, seuils):
    """Signaux de désengagement d'un compte selon les seuils paramétrés. Renvoie [(code, texte, points)]."""
    s = []
    if evo_ca is not None and evo_ca <= -seuils['baisseCA']: s.append(('ca', f'CA en baisse de {abs(evo_ca):.0f} % sur un an'.replace('.', ','), 3 if evo_ca <= -2 * seuils['baisseCA'] else 2))
    if retards >= seuils['retards']: s.append(('declarations', f'{retards} déclaration(s) en retard sur six mois', 2))
    if reclamations_ouvertes >= seuils['reclamations']: s.append(('reclamations', f'{reclamations_ouvertes} réclamation(s) ouverte(s)', 1))
    if compte.get('satisfaction') and compte['satisfaction'] < seuils['satisfaction']: s.append(('satisfaction', f'Satisfaction à {compte["satisfaction"]} / 100', 2))
    if jours_fin is not None and 0 <= jours_fin <= seuils['echeance']: s.append(('echeance', f'Convention à échéance dans {jours_fin} jours', 2))
    if indice is not None and indice < seuils['engagement']: s.append(('engagement', f'Engagement à {indice} / 100', 2))
    return s


def niveau_risque(signaux, seuil_eleve):
    p = sum(x[2] for x in signaux)
    return ('Élevé' if p >= seuil_eleve else 'Modéré' if p >= 2 else 'Faible'), p


# ---------------------------------------------------------------- affectation, score, délais
def affecter(regles, fiche, defaut=None):
    """Première règle dont tous les critères correspondent à la fiche. Une règle : {'si': {champ: valeur}, 'resp': id}."""
    for r in regles or []:
        if all(str(fiche.get(k) or '') == str(v) for k, v in (r.get('si') or {}).items()): return r['resp'], r
    return defaut, None


def score_lead(lead, bareme):
    """Score de 0 à 100 et facteurs explicatifs, selon le barème paramétré."""
    f = []
    def pt(nom, n):
        if n: f.append([nom, round(n)])
    pt('Potentiel ' + str(lead.get('potentiel', '')).lower(), bareme['potentiel'].get(lead.get('potentiel'), 0))
    pt('Source : ' + str(lead.get('source', '')), bareme['source'].get(lead.get('source'), bareme['source'].get('*', 0)))
    pt(f'{lead.get("interactions", 0)} interaction(s)', min(bareme['interactionsMax'], (lead.get('interactions') or 0) * bareme['parInteraction']))
    if lead.get('echeance'):
        j = (date.fromisoformat(lead['echeance'][:10]) - date.today()).days
        pt('Projet à moins de 3 mois' if j <= 90 else 'Projet à moins de 6 mois', bareme['echeanceProche'] if j <= 90 else bareme['echeanceProche'] / 2 if j <= 180 else 0)
    pt('Coordonnées complètes', bareme['coordonnees'] if lead.get('email') and lead.get('tel') else 0)
    pt('Besoin décrit', bareme['besoin'] if len(lead.get('besoin') or '') > 15 else 0)
    t = min(100, sum(x[1] for x in f))
    return {'total': t, 'facteurs': f, 'priorite': 'Haute' if t >= bareme['seuilHaut'] else 'Moyenne' if t >= bareme['seuilMoyen'] else 'Basse'}


def delais_service(matrice, defaut, categorie, priorite, aeroport):
    """Délais [première réponse, résolution] en heures : la règle la plus précise l'emporte."""
    best, sc = None, -1
    for r in matrice or []:
        ok = all(not r.get(k) or r[k] == v for k, v in (('categorie', categorie), ('priorite', priorite), ('aeroport', aeroport)))
        n = sum(1 for k in ('categorie', 'priorite', 'aeroport') if r.get(k))
        if ok and n > sc: best, sc = r, n
    return [best['reponse'], best['resolution']] if best else list(defaut.get(priorite) or defaut['Moyenne'])


# ---------------------------------------------------------------- objectifs
def periodiser(cible, cle, poids=None, annee=None):
    """Répartit une cible annuelle sur 12 mois. Clé « Linéaire », « Saisonnière » (poids fournis) ou « Trimestrielle »."""
    annee = annee or date.today().year
    w = [1] * 12 if cle != 'Saisonnière' or not poids or len(poids) != 12 or sum(poids) <= 0 else [max(0, float(p)) for p in poids]
    tot = sum(w); v = [round(cible * x / tot) for x in w]; v[-1] += round(cible) - sum(v)   # l'arrondi retombe sur le dernier mois
    mois = [{'mois': f'{annee}-{i+1:02d}', 'cible': v[i]} for i in range(12)]
    if cle == 'Trimestrielle': return [{'mois': f'{annee}-T{q+1}', 'cible': sum(m['cible'] for m in mois[q*3:q*3+3])} for q in range(4)]
    return mois


def poids_saisonniers(ventes, n=24):
    """Profil saisonnier observé : part de chaque mois de l'année dans le CA."""
    ms = sorted({v['mois'] for v in ventes})[-n:]; t = [0.0] * 12
    for v in ventes:
        if v['mois'] in ms: t[int(v['mois'][5:7]) - 1] += v['ca']
    s = sum(t) or 1
    return [round(100 * x / s, 2) for x in t]


def coherence(objectifs):
    """Écarts entre un objectif et la somme de ses déclinaisons, et doubles affectations d'un même périmètre."""
    out = []; enfants = {}
    for o in objectifs:
        if o.get('parent'): enfants.setdefault(o['parent'], []).append(o)
    for o in objectifs:
        l = enfants.get(o['id'])
        if l:
            s = sum(e['cible'] for e in l)
            if abs(s - o['cible']) > max(1, abs(o['cible']) * .005): out.append({'objectif': o['id'], 'type': 'Écart de ventilation', 'texte': f'La somme des déclinaisons ({s:,.0f}) diffère de la cible ({o["cible"]:,.0f})'.replace(',', ' '), 'ecart': s - o['cible']})
            vus = {}
            for e in l:
                k = repr(sorted((e.get('perimetre') or {}).items()))
                if k in vus and k != '[]': out.append({'objectif': o['id'], 'type': 'Double affectation', 'texte': f'« {e["nom"]} » et « {vus[k]["nom"]} » couvrent le même périmètre', 'ecart': 0})
                vus[k] = e
    return out


# ---------------------------------------------------------------- effet d'une action
def effet(avant, apres, temoin_avant, temoin_apres):
    """Compare l'évolution d'un groupe à celle d'un groupe témoin. Tout est en valeur moyenne par mois.

    L'effet propre est l'écart entre les deux évolutions : une part de la hausse observée vient du contexte
    (trafic, saison) et se retrouve aussi chez les témoins.
    """
    ev = (apres / avant - 1) * 100 if avant else None; et = (temoin_apres / temoin_avant - 1) * 100 if temoin_avant else None
    return {'evolution': ev, 'temoin': et, 'effet': (ev - et) if ev is not None and et is not None else None}


def moyenne_mois(ventes, pdvs, mois):
    ids = set(pdvs); m = set(mois)
    return sum(v['ca'] for v in ventes if v['pdv'] in ids and v['mois'] in m) / len(mois) if mois else 0


def mois_autour(pivot, n=3, dernier=None):
    """Les n mois complets avant le mois pivot, et les n mois à partir de lui (bornés au dernier mois connu)."""
    y, m = int(pivot[:4]), int(pivot[5:7]); f = lambda k: f'{y + (m - 1 + k) // 12}-{(m - 1 + k) % 12 + 1:02d}'
    return [f(-i) for i in range(n, 0, -1)], [x for x in (f(i) for i in range(n)) if not dernier or x <= dernier]


# ---------------------------------------------------------------- agenda
def ics(evenements, nom='CRM'):
    """Fichier iCalendar (RFC 5545) pour une liste d'activités."""
    def t(s): return re.sub(r'([,;\\])', r'\\\1', str(s or '')).replace('\n', '\\n')
    def d(s): return datetime.fromisoformat(s).strftime('%Y%m%dT%H%M%S')
    l = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//CRM maquette//FR', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', f'X-WR-CALNAME:{t(nom)}']
    for e in evenements:
        fin = (datetime.fromisoformat(e['date']) + timedelta(minutes=e.get('duree') or 60)).isoformat()
        l += ['BEGIN:VEVENT', f'UID:{e["id"]}@crm.maquette', f'DTSTAMP:{datetime.now().strftime("%Y%m%dT%H%M%S")}', f'DTSTART:{d(e["date"])}', f'DTEND:{d(fin)}', f'SUMMARY:{t(e.get("type", "") + " : " + e.get("objet", ""))}']
        if e.get('lieu'): l.append(f'LOCATION:{t(e["lieu"])}')
        if e.get('description'): l.append(f'DESCRIPTION:{t(e["description"])}')
        for a in e.get('participants', []): l.append(f'ATTENDEE;CN={t(a["nom"])}:mailto:{a.get("email", "")}')
        l += [f'STATUS:{"CANCELLED" if e.get("statut") == "Annulé" else "CONFIRMED"}', 'END:VEVENT']
    return '\r\n'.join(l + ['END:VCALENDAR']) + '\r\n'


def creneaux_libres(occupes, jour, duree=60, debut=9, fin=18, pas=30):
    """Créneaux d'un jour où personne n'est occupé. `occupes` : [(début ISO, durée en minutes)]."""
    j = datetime.fromisoformat(jour + 'T00:00'); pris = [(datetime.fromisoformat(a), datetime.fromisoformat(a) + timedelta(minutes=b or 60)) for a, b in occupes]
    out = []; t = j + timedelta(hours=debut)
    while t + timedelta(minutes=duree) <= j + timedelta(hours=fin):
        f = t + timedelta(minutes=duree)
        if not any(a < f and t < b for a, b in pris): out.append(t.isoformat(timespec='minutes'))
        t += timedelta(minutes=pas)
    return out


# ---------------------------------------------------------------- double facteur (TOTP, RFC 6238)
def totp(secret_b32, t=None, pas=30, chiffres=6):
    k = base64.b32decode(secret_b32.upper() + '=' * (-len(secret_b32) % 8)); c = struct.pack('>Q', int((t if t is not None else time.time()) // pas))
    h = hmac.new(k, c, hashlib.sha1).digest(); o = h[-1] & 15
    return str((struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 10 ** chiffres).zfill(chiffres)


def totp_valide(secret_b32, code, t=None, tolerance=1):
    """Accepte le code du pas courant et de ses voisins (dérive d'horloge), en temps constant."""
    t = t if t is not None else time.time(); code = re.sub(r'\D', '', str(code or ''))
    return any(hmac.compare_digest(totp(secret_b32, t + d * 30), code) for d in range(-tolerance, tolerance + 1))


# ---------------------------------------------------------------- journal : chaîne d'empreintes
def empreinte(precedente, ligne):
    """Empreinte d'une ligne du journal, liée à la précédente : toute altération casse la chaîne."""
    return hashlib.sha256((precedente + '|' + '|'.join(str(x) for x in ligne)).encode()).hexdigest()


# ---------------------------------------------------------------- conventions : échéancier et états des lieux
RANG_ETAT = {'Bon': 0, 'Usage normal': 1, 'Dégradé': 2, 'Manquant': 3}


def comparer_edl(entree, sortie):
    """Compare point par point l'état des lieux de sortie à celui d'entrée. Renvoie les lignes et les remises en état à demander."""
    E = {p['element']: p for p in entree or []}; S = {p['element']: p for p in sortie or []}; out = []
    for el in list(E) + [k for k in S if k not in E]:
        a, b = E.get(el), S.get(el); ra = RANG_ETAT.get((a or {}).get('etat')); rb = RANG_ETAT.get((b or {}).get('etat'))
        verdict = 'Non constaté à la sortie' if b is None else 'Absent de l’état d’entrée' if a is None else 'Dégradation' if rb > max(ra, 1) else 'Usure normale' if rb > ra else 'Conforme'
        out.append({'element': el, 'entree': (a or {}).get('etat'), 'sortie': (b or {}).get('etat'), 'verdict': verdict, 'commentaire': (b or {}).get('commentaire', ''), 'remise': verdict == 'Dégradation'})
    return out


def echeances(debut, fin, periodicite, jour_echeance=10, depuis=None, n=6):
    """Prochaines périodes de calcul d'une convention et leur date d'échéance de déclaration."""
    pas = {'Mensuelle': 1, 'Trimestrielle': 3, 'Annuelle': 12}[periodicite]; d = date.fromisoformat(debut[:10]).replace(day=1); lim = date.fromisoformat(fin[:10]); ref = date.fromisoformat((depuis or date.today().isoformat())[:10]); out = []
    def plus(x, k): m = x.month - 1 + k; return x.replace(year=x.year + m // 12, month=m % 12 + 1)
    while d <= lim and len(out) < n:
        f = plus(d, pas); ech = f.replace(day=min(int(jour_echeance), 28))
        if ech >= ref: out.append({'du': d.isoformat(), 'au': (f - timedelta(days=1)).isoformat(), 'echeance': ech.isoformat()})
        d = f
    return out


def indexer(loyer, taux, debut, le=None):
    """Loyer indexé : le taux s'applique à chaque date anniversaire de la prise d'effet."""
    a = date.fromisoformat(debut[:10]); b = date.fromisoformat((le or date.today().isoformat())[:10]); n = max(0, b.year - a.year - ((b.month, b.day) < (a.month, a.day)))
    return round(loyer * (1 + taux / 100) ** n), n


# ---------------------------------------------------------------- ventes : contrôle d'un lot reçu
def controle_lot_ventes(lignes, pdvs, connus=()):
    """Contrôle un lot de ventes avant intégration : format, référentiel, unicité, statut du point de vente, cohérence des montants."""
    P = {p['id']: p for p in pdvs}; vus = set(connus); ok, rejets = [], []
    for i, l in enumerate(lignes, 1):
        m = []; pdv = str(l.get('pdv') or '').strip(); mois = str(l.get('mois') or '').strip()
        if not re.match(r'^\d{4}-(0[1-9]|1[0-2])$', mois): m.append('Format : période attendue sous la forme AAAA-MM')
        for k in ('ca', 'tickets'):
            try: l[k] = float(str(l.get(k)).replace(' ', '').replace(',', '.')) if not isinstance(l.get(k), (int, float)) else l[k]
            except (TypeError, ValueError): m.append(f'Format : « {k} » n’est pas un nombre')
        p = P.get(pdv)
        if not p: m.append('Référentiel : point de vente inconnu')
        elif not m:
            if p.get('ouvert') and mois < p['ouvert'][:7]: m.append('Statut : vente antérieure à l’ouverture du point de vente')
            if p.get('ferme') and mois > p['ferme'][:7]: m.append('Statut : vente postérieure à la fermeture du point de vente')
        if not m:
            if (pdv, mois) in vus: m.append('Unicité : période déjà reçue pour ce point de vente')
            if l['ca'] < 0 or l['tickets'] < 0: m.append('Cohérence : montant ou nombre de tickets négatif')
            elif l['ca'] > 0 and l['tickets'] == 0: m.append('Cohérence : chiffre d’affaires sans ticket')
            elif l['tickets'] and not 5 <= l['ca'] / l['tickets'] <= 20000: m.append('Cohérence : panier moyen invraisemblable')
            if l['tickets'] != int(l['tickets']): m.append('Format : nombre de tickets non entier')
        if m: rejets.append({'ligne': i, 'pdv': pdv, 'mois': mois, 'motifs': m})
        else: vus.add((pdv, mois)); ok.append(l)
    return ok, rejets


def retours_anormaux(ventes, seuil=5.0, mois=None):
    """Mois où la part des annulations et retours dépasse le seuil (en % des tickets)."""
    out = []
    for v in ventes:
        if mois and v['mois'] not in mois: continue
        n = (v.get('annulations') or 0) + (v.get('retours') or 0)
        if v.get('tickets') and 100 * n / v['tickets'] > seuil: out.append({'pdv': v['pdv'], 'mois': v['mois'], 'taux': round(100 * n / v['tickets'], 1), 'annulations': v.get('annulations') or 0, 'retours': v.get('retours') or 0})
    return out


# ---------------------------------------------------------------- diffusion programmée
def prochaine_diffusion(frequence, jour, depuis=None):
    """Date de la prochaine diffusion : chaque semaine un jour donné (0 = lundi) ou chaque mois un quantième."""
    d = date.fromisoformat((depuis or date.today().isoformat())[:10]) + timedelta(days=1)
    for _ in range(40):
        if (frequence == 'Hebdomadaire' and d.weekday() == int(jour)) or (frequence == 'Mensuelle' and d.day == min(int(jour), 28)): return d.isoformat()
        d += timedelta(days=1)
    return d.isoformat()
