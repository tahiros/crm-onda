"""Authentification, sessions, durcissement HTTP."""
import os, sys, time, unittest
from base import Serveur, Client, MDP_INITIAL, RACINE
sys.path.insert(0, RACINE)
import securite

ADMIN = 'meryem.saadi@onda.example'
BON = 'Aeroport-Casa-2027!'


class Politique(unittest.TestCase):
    def test_refus(s):
        for m in ('court1A!', 'toutenminuscules', 'AAAAAAAAAAAA1a', 'Salma.idrissi-2026'):
            s.assertIsNotNone(securite.politique(m, 'salma.idrissi@onda.example'), m)
    def test_accepte(s): s.assertIsNone(securite.politique(BON, ADMIN))
    def test_provisoire_conforme(s):
        for _ in range(50): s.assertIsNone(securite.politique(securite.temporaire(), ''))
    def test_hachage_sale(s):
        a, b = securite.hacher(BON), securite.hacher(BON); s.assertNotEqual(a[1], b[1]); s.assertNotEqual(a[2], b[2]); s.assertNotIn(BON, a[2])
    def test_origine(s):
        s.assertTrue(securite.meme_origine(None, 'crm.example')); s.assertTrue(securite.meme_origine('https://crm.example', 'crm.example'))
        s.assertFalse(securite.meme_origine('https://pirate.example', 'crm.example'))
    def test_debit(s):
        d = securite.Debit(2, 60); s.assertTrue(d.passe('a', 0.1)); s.assertTrue(d.passe('a', 1)); s.assertFalse(d.passe('a', 2)); s.assertTrue(d.passe('b', 2)); s.assertTrue(d.passe('a', 100))


class ModeDemo(Serveur):
    def test_entetes_de_securite(s):
        c = s.client(); st, _ = c.get('/'); s.assertEqual(st, 200)
        s.assertIn("script-src 'self'", c.entetes['Content-Security-Policy']); s.assertEqual(c.entetes['X-Content-Type-Options'], 'nosniff'); s.assertEqual(c.entetes['X-Frame-Options'], 'SAMEORIGIN')
    def test_profils_et_session(s):
        c = s.client(); s.assertEqual(c.get('/api/mode')[1]['mode'], 'demo'); s.assertEqual(c.get('/api/etat')[0], 401)
        s.assertEqual(c.entrer('u6')[0], 200); s.assertIn('HttpOnly', c.set_cookie); s.assertIn('SameSite=Strict', c.set_cookie)
        st, e = c.get('/api/etat'); s.assertEqual(st, 200); s.assertEqual(e['mode'], 'demo'); s.assertNotIn('auth', e['data']); s.assertNotIn('sessions', e['data'])
    def test_deconnexion(s):
        c = s.client('u1'); s.assertEqual(c.post('/api/deconnexion')[0], 200); s.assertEqual(c.get('/api/etat')[0], 401)
    def test_jeton_invente(s):
        c = s.client(); c.cookie = 'crm_session=' + 'A' * 43; s.assertEqual(c.get('/api/etat')[0], 401)
    def test_hote_et_origine_refuses(s):
        s.assertEqual(s.client(hote='pirate.example').get('/api/mode')[0], 403)
        c = s.client('u1'); st, _ = c.req('POST', '/api/action/lire_notifications', {}, {'Origin': 'https://pirate.example'}); s.assertEqual(st, 403)
        st, _ = c.req('POST', '/api/action/lire_notifications', {}, {'Origin': f'http://localhost:{s.port}'}); s.assertEqual(st, 200)
    def test_sessions_par_appareil(s):
        a, b = s.client('u2'), s.client('u2'); l = a.get('/api/sessions')[1]; s.assertGreaterEqual(len(l), 2); s.assertEqual(sum(x['courante'] for x in l), 1)
        s.assertEqual(a.post('/api/sessions/revoquer')[0], 200); s.assertEqual(b.get('/api/etat')[0], 401); s.assertEqual(a.get('/api/etat')[0], 200)
    def test_revocation_par_admin(s):
        v, ad, ex = s.client('u4'), s.client('u6'), s.client('u1')
        s.assertEqual(ex.action('revoquer_sessions', id='u4')[0], 403)
        st, r = ad.action('revoquer_sessions', id='u4', motif='Téléphone perdu'); s.assertEqual(st, 200); s.assertGreaterEqual(r['res']['fermees'], 1); s.assertEqual(v.get('/api/etat')[0], 401)
        s.assertEqual(ex.get('/api/sessions?user=u6')[0], 403)
    def test_mot_de_passe_hors_mode(s):
        s.assertEqual(s.client('u6').post('/api/motdepasse', {'ancien': 'x', 'nouveau': BON})[0], 400)
    def test_limite_formulaire_public(s):
        c = s.client(); codes = [c.post('/api/public/reclamation', {'pdv': 'V001', 'objet': 'Attente', 'description': 'File trop longue', 'nom': 'Test', 'email': 't@voyage.example'})[0] for _ in range(12)]
        s.assertEqual(codes[:10], [200] * 10); s.assertEqual(codes[10:], [429, 429])


class ModeSecurise(Serveur):
    MODE = 'securise'
    def test_01_pas_de_choix_de_profil(s):
        c = s.client(); s.assertEqual(c.get('/api/mode')[1]['mode'], 'securise'); s.assertEqual(c.get('/api/profils')[0], 403); s.assertEqual(c.entrer('u6')[0], 401)
    def test_02_fichier_des_mots_de_passe_provisoires(s):
        f = os.path.join(s.dossier, 'mots_de_passe_initiaux.txt'); s.assertTrue(os.path.exists(f))
        with open(f, encoding='utf-8') as o: s.assertIn(ADMIN, o.read())
        if os.name != 'nt': s.assertEqual(os.stat(f).st_mode & 0o077, 0)
    def test_03_identifiants_incorrects_message_unique(s):
        c = s.client(); a = c.login(ADMIN, 'mauvais-mot-de-passe'); b = c.login('inconnu@onda.example', 'mauvais-mot-de-passe')
        s.assertEqual(a[0], 401); s.assertEqual(b[0], 401); s.assertEqual(a[1]['erreur'], b[1]['erreur'])
    def test_04_premiere_connexion_impose_le_changement(s):
        c = s.client(); st, r = c.login(ADMIN, MDP_INITIAL); s.assertEqual(st, 200); s.assertTrue(r['doitChanger'])
        st, e = c.get('/api/etat'); s.assertTrue(e['doitChanger']); s.assertEqual(e['data'], {})
        s.assertEqual(c.action('lire_notifications')[0], 403); s.assertEqual(c.get('/api/journal')[0], 403)
        s.assertEqual(c.post('/api/motdepasse', {'ancien': MDP_INITIAL, 'nouveau': 'tropcourt'})[0], 400)
        s.assertEqual(c.post('/api/motdepasse', {'ancien': 'faux', 'nouveau': BON})[0], 403)
        s.assertEqual(c.post('/api/motdepasse', {'ancien': MDP_INITIAL, 'nouveau': BON})[0], 200)
        st, e = c.get('/api/etat'); s.assertFalse(e.get('doitChanger')); s.assertTrue(e['data']['comptes'])
        s.assertEqual(s.client().login(ADMIN, MDP_INITIAL)[0], 401); s.assertEqual(s.client().login(ADMIN, BON)[0], 200)
    def test_05_verrouillage_apres_cinq_echecs(s):
        mail = 'salma.idrissi@onda.example'; c = s.client(); codes = [c.login(mail, 'essai-numero-%d' % i)[0] for i in range(6)]
        s.assertEqual(codes[:4], [401] * 4); s.assertEqual(codes[4], 429); s.assertEqual(codes[5], 429)
        s.assertEqual(c.login(mail, MDP_INITIAL)[0], 429, 'le bon mot de passe est refusé pendant le verrouillage')
    def test_06_reinitialisation_par_admin(s):
        ad = s.client(); ad.login(ADMIN, BON); st, r = ad.action('reinit_mot_de_passe', id='u1'); s.assertEqual(st, 200); mdp = r['res']['motDePasseProvisoire']
        c = s.client(); st, r = c.login('salma.idrissi@onda.example', mdp); s.assertEqual(st, 200, 'la réinitialisation lève le verrouillage'); s.assertTrue(r['doitChanger'])
        s.assertEqual(ad.action('reinit_mot_de_passe', id='u6')[0], 403)
    def test_07_changement_ferme_les_autres_sessions(s):
        a, b = s.client(), s.client(); a.login(ADMIN, BON); b.login(ADMIN, BON); nv = 'Marrakech-Menara-2027?'
        s.assertEqual(a.post('/api/motdepasse', {'ancien': BON, 'nouveau': BON})[0], 400)
        s.assertEqual(a.post('/api/motdepasse', {'ancien': BON, 'nouveau': nv})[0], 200); s.assertEqual(b.get('/api/etat')[0], 401); s.assertEqual(a.get('/api/etat')[0], 200)
        s.assertEqual(a.post('/api/motdepasse', {'ancien': nv, 'nouveau': BON})[0], 200)
    def test_08_acces_portail_avec_mot_de_passe_provisoire(s):
        po = s.client(); st, r = po.login('hind.raji@onda.example', MDP_INITIAL); s.assertEqual(st, 200); po.post('/api/motdepasse', {'ancien': MDP_INITIAL, 'nouveau': BON})
        st, r = po.action('acces_externe', nom='Test Portail', compte='C003', email='test.portail@concessionnaire.example'); s.assertEqual(st, 200, r); mdp = r['res']['motDePasseProvisoire']
        x = s.client(); st, r = x.login('test.portail@concessionnaire.example', mdp); s.assertEqual(st, 200); s.assertTrue(r['doitChanger'])
        s.assertEqual(po.action('acces_externe', nom='Doublon', compte='C003', email='test.portail@concessionnaire.example')[0], 400)
    def test_09_remise_a_zero_interdite(s):
        ad = s.client(); ad.login(ADMIN, BON); s.assertEqual(ad.action('reinitialiser')[0], 403)
    def test_10_journal_des_connexions(s):
        ad = s.client(); ad.login(ADMIN, BON); ops = {l['op'] for l in ad.get('/api/journal')[1]}
        for o in ('Connexion', 'Échec de connexion', 'Mot de passe changé', 'Mot de passe réinitialisé'): s.assertIn(o, ops)
        s.assertNotIn(BON, str(ad.get('/api/journal')[1]))


class Expiration(unittest.TestCase):
    def test_inactivite_et_duree_maximale(s):
        import sqlite3; bd = sqlite3.connect(':memory:'); bd.isolation_level = None; s.addCleanup(bd.close); securite.init(bd); ancien = securite.MODE; securite.MODE = 'securise'
        try:
            j = securite.ouvrir(bd, 'u1', 'Mozilla/5.0 (iPhone) Safari/604', '10.0.0.1'); t = time.time()
            s.assertEqual(securite.session(bd, j, t + 60)[0], 'u1'); s.assertIsNone(securite.session(bd, j, t + 60 + securite.INACTIVITE['securise'] + 120))
            s.assertIsNone(securite.session(bd, j, t + 5), 'une session expirée est supprimée')
            j = securite.ouvrir(bd, 'u1'); pas = securite.INACTIVITE['securise'] - 60; k = t
            while k - t < securite.DUREE_MAX - pas: k += pas; s.assertIsNotNone(securite.session(bd, j, k))
            s.assertIsNone(securite.session(bd, j, t + securite.DUREE_MAX + 5))
            s.assertEqual(securite.lister(bd, 'u1'), []); s.assertIn('iPhone', securite.appareil('Mozilla/5.0 (iPhone) Safari/604'))
        finally: securite.MODE = ancien


if __name__ == '__main__': unittest.main()
