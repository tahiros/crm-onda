"""Outillage des tests : lance un serveur isolé (base temporaire, port libre) et fournit un client HTTP à cookies."""
import http.client, json, os, shutil, socket, subprocess, sys, tempfile, time, unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MDP_INITIAL = 'Provisoire-Test-2026'


def port_libre():
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


class Client:
    """Client HTTP minimal qui conserve le cookie de session."""
    def __init__(s, port, hote=None): s.port = port; s.cookie = None; s.hote = hote
    def req(s, m, chemin, corps=None, entetes=None):
        c = http.client.HTTPConnection('127.0.0.1', s.port, timeout=30); h = {'Host': s.hote or f'localhost:{s.port}'}
        if corps is not None: h['Content-Type'] = 'application/json'
        if s.cookie: h['Cookie'] = s.cookie
        h.update(entetes or {}); c.request(m, chemin, json.dumps(corps).encode() if corps is not None else None, h); r = c.getresponse(); b = r.read()
        sc = r.getheader('Set-Cookie')
        if sc: s.cookie = sc.split(';')[0] if sc.split(';')[0].split('=')[1] else None
        s.entetes = dict(r.getheaders()); s.set_cookie = sc
        try: j = json.loads(b) if 'json' in (r.getheader('Content-Type') or '') else b
        except ValueError: j = b
        c.close(); return r.status, j
    def get(s, c): return s.req('GET', c)
    def post(s, c, d=None): return s.req('POST', c, d if d is not None else {})
    def patch(s, c, d): return s.req('PATCH', c, d)
    def action(s, _action, **d): return s.post('/api/action/' + _action, d)
    def etat(s): return s.get('/api/etat')[1]['data']
    def entrer(s, uid): return s.post('/api/connexion', {'id': uid})
    def login(s, email, mdp): return s.post('/api/connexion', {'email': email, 'motdepasse': mdp})


class Serveur(unittest.TestCase):
    """Classe de base : un serveur par classe de tests."""
    MODE = 'demo'; ENV = {}
    @classmethod
    def setUpClass(cls):
        cls.dossier = tempfile.mkdtemp(prefix='crm-test-'); cls.port = port_libre()
        env = dict(os.environ, CRM_DATA=cls.dossier, PORT=str(cls.port), CRM_MODE=cls.MODE, CRM_MDP_INITIAL=MDP_INITIAL, PYTHONDONTWRITEBYTECODE='1', **cls.ENV)
        cls.journal = open(os.path.join(cls.dossier, 'serveur.log'), 'w')
        cls.proc = subprocess.Popen([sys.executable, os.path.join(RACINE, 'serveur.py'), '--sans-navigateur'], env=env, stdout=cls.journal, stderr=subprocess.STDOUT, cwd=RACINE)
        for _ in range(100):
            try: socket.create_connection(('127.0.0.1', cls.port), timeout=.3).close(); break
            except OSError: time.sleep(.1)
        else: raise RuntimeError('Le serveur de test ne démarre pas : ' + open(os.path.join(cls.dossier, 'serveur.log')).read())
    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(10); cls.journal.close(); shutil.rmtree(cls.dossier, ignore_errors=True)
    def client(s, uid=None, hote=None):
        c = Client(s.port, hote)
        if uid: st, _ = c.entrer(uid); s.assertEqual(st, 200)
        return c
