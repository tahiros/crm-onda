"""Parcours métier de bout en bout (version 1) : droits, déclarations, écarts, consultations, conventions, interfaces."""
import os, subprocess, sys
from base import Serveur, RACINE


class Parcours(Serveur):
    def test_parcours_complets(s):
        r = subprocess.run([sys.executable, os.path.join(RACINE, 'tests', 'parcours_v1.py')], env=dict(os.environ, CRM_URL=f'http://localhost:{s.port}'), capture_output=True, text=True, timeout=300)
        s.assertEqual(r.returncode, 0, r.stderr[-800:]); derniere = r.stdout.strip().splitlines()[-1]
        s.assertRegex(derniere, r'^ok \d+ ko 0$', r.stdout[-1500:])
