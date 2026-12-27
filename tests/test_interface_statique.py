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


if __name__ == '__main__': unittest.main()
