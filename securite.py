"""Authentification, sessions et durcissement HTTP. Python 3.9+, sans dépendance.

Deux modes, choisis au démarrage :
- demo     : on entre en choisissant un profil (présentation, données fictives) ;
- securise : identifiant + mot de passe, verrouillage, sessions expirables et révocables.

Les secrets ne sont jamais rangés avec les enregistrements métier : les mots de passe
(hachés) et les sessions (jeton haché) ont leurs propres tables, que l'API d'état ne lit pas.
"""
import hashlib, hmac, os, re, secrets, time

MODE = 'demo'
INACTIVITE = {'demo': 8 * 3600, 'securise': 30 * 60}   # secondes sans activité
DUREE_MAX = 12 * 3600                                   # durée de vie absolue d'une session
ECHECS_MAX, VERROU = 5, 15 * 60
LONGUEUR_MIN = 12
_FAUX_SEL = secrets.token_bytes(16)


class Refus(Exception):
    def __init__(s, message, code=401, attente=0): super().__init__(message); s.code = code; s.attente = attente


def init(bd):
    bd.execute('CREATE TABLE IF NOT EXISTS auth(user TEXT PRIMARY KEY,algo TEXT,sel TEXT,hash TEXT,maj REAL,doit_changer INTEGER,echecs INTEGER DEFAULT 0,verrou REAL DEFAULT 0)')
    bd.execute('CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY,h TEXT UNIQUE,user TEXT,cree REAL,vu REAL,agent TEXT,ip TEXT)')
    bd.execute('DROP TABLE IF EXISTS session')  # ancienne table : jetons en clair


# ---- Mots de passe ----
def _derive(mdp, sel, algo):
    b = mdp.encode('utf-8')
    if algo == 'scrypt': return hashlib.scrypt(b, salt=sel, n=2 ** 14, r=8, p=1, dklen=32)
    return hashlib.pbkdf2_hmac('sha256', b, sel, 310_000, dklen=32)


def hacher(mdp):
    sel = secrets.token_bytes(16); algo = 'scrypt' if hasattr(hashlib, 'scrypt') else 'pbkdf2'
    try: h = _derive(mdp, sel, algo)
    except (ValueError, AttributeError): algo = 'pbkdf2'; h = _derive(mdp, sel, algo)
    return algo, sel.hex(), h.hex()


def politique(mdp, email=''):
    """Renvoie le motif de refus, ou None si le mot de passe est acceptable."""
    if not isinstance(mdp, str) or len(mdp) < LONGUEUR_MIN: return f'Le mot de passe doit compter au moins {LONGUEUR_MIN} caractères.'
    if len(mdp) > 200: return 'Le mot de passe est trop long.'
    classes = sum(bool(re.search(p, mdp)) for p in (r'[a-z]', r'[A-Z]', r'\d', r'[^A-Za-z0-9]'))
    if classes < 3: return 'Mélangez au moins trois types de caractères : minuscules, majuscules, chiffres, symboles.'
    local = (email or '').split('@')[0].lower()
    if len(local) >= 4 and local in mdp.lower(): return 'Le mot de passe ne doit pas contenir votre identifiant.'
    if len(set(mdp)) < 6: return 'Le mot de passe est trop répétitif.'
    return None


def definir(bd, user, mdp, doit_changer=False):
    algo, sel, h = hacher(mdp)
    bd.execute('INSERT OR REPLACE INTO auth(user,algo,sel,hash,maj,doit_changer,echecs,verrou) VALUES(?,?,?,?,?,?,0,0)', (user, algo, sel, h, time.time(), int(doit_changer)))


def temporaire():
    """Mot de passe provisoire lisible, conforme à la politique."""
    a = 'abcdefghjkmnpqrstuvwxyz'; return '-'.join(''.join(secrets.choice(a) for _ in range(4)) for _ in range(3)).capitalize() + '-' + str(secrets.randbelow(90) + 10)


def provisionner(bd, users, initial=None):
    """Crée un mot de passe provisoire pour chaque utilisateur qui n'en a pas. Renvoie {id: mot de passe}."""
    out = {}
    for u in users:
        if bd.execute('SELECT 1 FROM auth WHERE user=?', (u['id'],)).fetchone(): continue
        out[u['id']] = initial or temporaire(); definir(bd, u['id'], out[u['id']], doit_changer=True)
    return out


def doit_changer(bd, user):
    r = bd.execute('SELECT doit_changer FROM auth WHERE user=?', (user,)).fetchone(); return bool(r and r[0])


def verifier(bd, user, mdp, maintenant=None):
    """Vérifie un mot de passe. Lève Refus avec un message unique, pour ne pas révéler si le compte existe."""
    t = maintenant or time.time()
    r = bd.execute('SELECT algo,sel,hash,echecs,verrou FROM auth WHERE user=?', (user,)).fetchone() if user else None
    if not r:
        _derive(str(mdp), _FAUX_SEL, 'scrypt' if hasattr(hashlib, 'scrypt') else 'pbkdf2')  # même durée qu'un vrai contrôle
        raise Refus('Identifiant ou mot de passe incorrect.')
    algo, sel, h, echecs, verrou = r
    if verrou and verrou > t: raise Refus('Trop de tentatives. Réessayez dans quelques minutes.', 429, int(verrou - t))
    ok = hmac.compare_digest(_derive(str(mdp), bytes.fromhex(sel), algo).hex(), h)
    if ok:
        bd.execute('UPDATE auth SET echecs=0,verrou=0 WHERE user=?', (user,)); return True
    echecs = (echecs or 0) + 1; verrou = t + VERROU if echecs >= ECHECS_MAX else 0
    bd.execute('UPDATE auth SET echecs=?,verrou=? WHERE user=?', (0 if verrou else echecs, verrou, user))
    if verrou: raise Refus('Trop de tentatives. Réessayez dans quelques minutes.', 429, VERROU)
    raise Refus('Identifiant ou mot de passe incorrect.')


# ---- Sessions ----
def _h(jeton): return hashlib.sha256(jeton.encode()).hexdigest()


def ouvrir(bd, user, agent='', ip=''):
    j = secrets.token_urlsafe(32); t = time.time()
    bd.execute('INSERT INTO sessions(h,user,cree,vu,agent,ip) VALUES(?,?,?,?,?,?)', (_h(j), user, t, t, (agent or '')[:200], (ip or '')[:60])); return j


def session(bd, jeton, maintenant=None):
    """Renvoie (utilisateur, id de session) si le jeton est valide, sinon None. Purge la session expirée."""
    if not jeton: return None
    t = maintenant or time.time(); r = bd.execute('SELECT id,user,cree,vu FROM sessions WHERE h=?', (_h(jeton),)).fetchone()
    if not r: return None
    sid, user, cree, vu = r
    if t - vu > INACTIVITE[MODE] or t - cree > DUREE_MAX:
        bd.execute('DELETE FROM sessions WHERE id=?', (sid,)); return None
    if t - vu > 60: bd.execute('UPDATE sessions SET vu=? WHERE id=?', (t, sid))
    return user, sid


def fermer(bd, jeton):
    if jeton: bd.execute('DELETE FROM sessions WHERE h=?', (_h(jeton),))


def revoquer(bd, user, sid=None, sauf=None):
    """Ferme une session précise de l'utilisateur, ou toutes (sauf éventuellement la session courante)."""
    if sid is not None: return bd.execute('DELETE FROM sessions WHERE id=? AND user=?', (sid, user)).rowcount
    if sauf is not None: return bd.execute('DELETE FROM sessions WHERE user=? AND id<>?', (user, sauf)).rowcount
    return bd.execute('DELETE FROM sessions WHERE user=?', (user,)).rowcount


def appareil(agent):
    a = agent or ''; os_ = next((n for k, n in (('iPhone', 'iPhone'), ('iPad', 'iPad'), ('Android', 'Android'), ('Windows', 'Windows'), ('Mac OS', 'Mac'), ('Linux', 'Linux')) if k in a), 'Appareil inconnu')
    nav = next((n for k, n in (('Edg/', 'Edge'), ('Firefox/', 'Firefox'), ('Chrome/', 'Chrome'), ('Safari/', 'Safari')) if k in a), '')
    return (os_ + (', ' + nav if nav else ''))


def lister(bd, user, courant=None):
    t = time.time(); f = lambda x: time.strftime('%Y-%m-%dT%H:%M', time.localtime(x))
    return [{'id': i, 'appareil': appareil(a), 'ip': ip, 'ouverte': f(c), 'vue': f(v), 'courante': i == courant}
            for i, c, v, a, ip in bd.execute('SELECT id,cree,vu,agent,ip FROM sessions WHERE user=? ORDER BY vu DESC', (user,)) if t - v <= INACTIVITE[MODE] and t - c <= DUREE_MAX]


# ---- HTTP ----
ENTETES = {
    'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'SAMEORIGIN', 'Referrer-Policy': 'same-origin',
    'Permissions-Policy': 'geolocation=(), microphone=(), camera=(self)', 'Cross-Origin-Opener-Policy': 'same-origin',
    'Content-Security-Policy': "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'self'; object-src 'none'",
}


def meme_origine(origine, hote):
    """Refuse les écritures venues d'un autre site (défense contre la falsification de requête)."""
    if not origine: return True
    return re.sub(r'^https?://', '', origine).rstrip('/').lower() == (hote or '').lower()


class Debit:
    """Limiteur simple en mémoire : n appels par fenêtre et par clé."""
    def __init__(s, n, fenetre): s.n, s.f, s.d = n, fenetre, {}
    def passe(s, cle, maintenant=None):
        t = maintenant or time.time(); l = [x for x in s.d.get(cle, []) if t - x < s.f]
        if len(l) >= s.n: s.d[cle] = l; return False
        l.append(t); s.d[cle] = l; return True
