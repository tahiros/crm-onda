"""Contrôles statiques de l'interface : pas de commande définie deux fois par mégarde, pas de bouton sans commande."""
import glob, os, re, unittest
from base import RACINE

JS = sorted(glob.glob(os.path.join(RACINE, 'static', 'js', '*.js')))
DEF = re.compile(r"(?:^|[{,]\s*|\n\s*)'([a-z0-9]+(?:-[a-z0-9]+)+)'\s*:\s*(?:async\s*)?(?:\(\s*\)|d|\(d\)|\(\s*d\s*,[^)]*\))\s*=>")
SIMPLES = re.compile(r"(?:^|[{,]\s*|\n\s*)'?([a-z]+)'?\s*:\s*(?:async\s*)?(?:\(\s*\)|d|\(d\))\s*=>")
# Remplacements voulus : la version 3 reprend ces trois commandes pour les enrichir.
VOULUS = {'rv-voir': {'analyse.js', 'v3mkt.js'}, 'sg-voir': {'plateforme.js', 'v3mkt.js'}, 'ob-new': {'analyse.js', 'v3dev.js'}}


class Commandes(unittest.TestCase):
    def setUp(s):
        s.ou = {}; s.src = {os.path.basename(f): open(f, encoding='utf-8').read() for f in JS if not f.endswith('qr.js')}
        for f, t in s.src.items():
            for k in DEF.findall(t): s.ou.setdefault(k, []).append(f)
    def test_aucune_commande_definie_deux_fois(s):
        doubles = {k: sorted(v) for k, v in s.ou.items() if len(v) > 1 and set(v) != VOULUS.get(k)}
        s.assertEqual(doubles, {}, 'une commande redéfinie masque la première : renommer la nouvelle')
    def test_chaque_bouton_a_sa_commande(s):
        connues = set(s.ou) | {k for t in s.src.values() for k in SIMPLES.findall(t)} | {k for t in s.src.values() for k in re.findall(r"'([a-z0-9-]+)'\s*:", t)} | {k for t in s.src.values() for k in re.findall(r"[{,]\s*([a-z]+)\s*:\s*(?:async\b|\(|[a-zA-Z]+\s*=>|[a-zA-Z]+\s*[,}])", t)}; manquantes = {}
        for f, t in s.src.items():
            for k in set(re.findall(r"btn\((?:[^()]|\([^()]*\))*?,\s*'([a-z0-9-]+)'", t)) | set(re.findall(r'data-a="([a-z0-9-]+)"', t)):
                if k not in connues: manquantes.setdefault(k, []).append(f)
        s.assertEqual(manquantes, {}, 'bouton sans commande associée')
    def test_aucune_donnee_nommee_a_dans_un_bouton(s):
        for f, t in s.src.items(): s.assertEqual(re.findall(r"btn\([^;]{0,160}?\{\s*a\s*:|btn\([^;]{0,160}?,\s*a\s*:\s", t), [], f)



class Modules(unittest.TestCase):
    def lire(s, f):
        with open(os.path.join(RACINE, 'static', 'js', f), encoding='utf-8') as h: return h.read()

    def test_chaque_nom_importe_est_exporte(s):
        """Un nom importé d'un module voisin doit y être exporté : sinon l'écran entier ne se charge pas."""
        exp = {}
        for f in JS:
            t = s.lire(os.path.basename(f)); noms = set(re.findall(r'export\s+(?:async\s+)?(?:const|let|function\*?|class)\s+([A-Za-z_$][\w$]*)', t))
            for l in re.findall(r'export\s+(?:const|let)\s+([^;\n]+)', t): noms |= set(re.findall(r'(?:^|,\s*)([A-Za-z_$][\w$]*)\s*=', l))
            for l in re.findall(r'export\s*\{([^}]*)\}', t): noms |= {q.split(' as ')[-1].strip() for q in l.split(',') if q.strip()}
            exp[os.path.basename(f)] = noms
        for f in JS:
            for noms, src in re.findall(r"import\s+(?:[A-Za-z_$][\w$]*\s*,\s*)?\{([^}]*)\}\s*from\s*'\./([\w.]+)'", s.lire(os.path.basename(f))):
                manque = {q.split(' as ')[0].strip() for q in noms.split(',') if q.strip()} - exp[src]
                s.assertFalse(manque, f'{os.path.basename(f)} importe de {src} des noms qui n’y sont pas exportés')

    def test_une_fonction_du_noyau_utilisee_est_importee(s):
        """Appeler une fonction du noyau sans l'importer ne casse l'écran qu'au moment du clic : on le détecte ici."""
        t0 = s.lire('noyau.js'); noyau = set(re.findall(r'export\s+(?:async\s+)?(?:const|let|function\*?)\s+([A-Za-z_$][\w$]*)', t0))
        for l in re.findall(r'export\s+(?:const|let)\s+([^\n]+)', t0): noyau |= set(re.findall(r'(?:;\s*export\s+(?:const|let)\s+|,\s*)([A-Za-z_$][\w$]{2,})\s*=\s*(?:async\s*)?(?:\(|[a-z]\w*\s*=>)', l))
        for f in JS:
            n = os.path.basename(f)
            if n in ('noyau.js', 'qrcode.js', 'qr.js', 'candidature.js', 'reclamation.js'): continue
            t = s.lire(n); imp = set()
            for noms in re.findall(r"import\s+(?:[A-Za-z_$][\w$]*\s*,\s*)?\{([^}]*)\}\s*from", t): imp |= {q.split(' as ')[-1].strip() for q in noms.split(',')}
            sans = re.sub(r"'(?:[^'\\\n]|\\.)*'", "''", t)   # les libellés entre apostrophes ne sont pas du code
            for k in sorted(noyau - imp):
                if len(k) < 3 or not re.search(r'(?<![\w.$])' + re.escape(k) + r'\(', sans): continue
                local = re.search(r'(?:const|let|var|function)\s+(?:[^;=]*,\s*)?' + re.escape(k) + r'\b|[({,]\s*' + re.escape(k) + r'\s*[,)}=]|\b' + re.escape(k) + r'\s*=>|\{[^{}]*\b' + re.escape(k) + r'\b[^{}]*\}\s*=\s*await import', sans)
                s.assertTrue(local, f'{n} appelle {k}() sans l’importer du noyau')

    def test_la_coque_hors_ligne_garde_tous_les_modules_de_l_application(s):
        """Le service de cache doit garder chaque module chargé par app.js, sinon l'application ne s'ouvre pas sans réseau."""
        with open(os.path.join(RACINE, 'static', 'sw.js'), encoding='utf-8') as h: sw = h.read()
        gardes = set(re.search(r"\.\.\.\[([^\]]*)\]\.map", sw)[1].replace("'", '').replace(' ', '').split(',')); vus = set(); file = ['app.js']
        while file:
            f = file.pop()
            if f in vus: continue
            vus.add(f); file += re.findall(r"(?:from|import\()\s*'\./([\w.]+)'", s.lire(f))
        s.assertEqual({f[:-3] for f in vus} - gardes, set(), 'modules absents de la coque hors ligne')
        for chemin in re.findall(r"'(/(?:fonts|js)/[^']+|/app\.css)'", sw): s.assertTrue(os.path.isfile(os.path.join(RACINE, 'static', chemin.lstrip('/'))), chemin)


if __name__ == '__main__': unittest.main()
