"""Version 3, sécurité : contrôle d'accès de toutes les actions, liens, délégations, traçabilité du portail."""
import glob, os, re, unittest
from base import Serveur, RACINE

ACTIONS = sorted({m for f in ['serveur.py'] + [os.path.basename(p) for p in glob.glob(os.path.join(RACINE, 'actions_v3*.py'))] for m in re.findall(r'@action\ndef (\w+)\(', open(os.path.join(RACINE, f), encoding='utf-8').read())})
PORTAIL = {'declarer', 'deposer_reclamation', 'repondre', 'evaluer', 'proposer_maj', 'avancer_plan', 'lire_notifications', 'fichier', 'preferences', 'consulter', 'instruire_ecart', 'questionnaire', 'repondre_enquete', 'consulter_portail', 'ouvrir_fil', 'ecrire_fil', 'performance_portail', 'etat_securite', 'totp_preparer', 'totp_activer', 'totp_desactiver', 'declarer_perte'}
DESTRUCTRICES = {'reinitialiser', 'restaurer', 'purger'}
CORPS = [{}, {'id': 'C001', 'compte': 'C001', 'type': 'comptes', 'rid': 'C001', 'user': 'u1', 'cle': 'risque', 'valeur': {}, 'motif': 'x', 'texte': 'x', 'objet': 'comptes', 'lignes': [], 'pdv': 'V001', 'a': 'u1', 'famille': 'Parfums', 'date': '2026-06-01', 'assistant': 'AS1', 'nom': 'x', 'segment': 'S1', 'decision': 'Valider', 'statut': 'Fait', 'index': 0, 'aeroport': 'CMN'}]


class Acces(Serveur):
    def test_inventaire_des_actions(s): s.assertGreater(len(ACTIONS), 150); s.assertTrue(PORTAIL <= set(ACTIONS), PORTAIL - set(ACTIONS))
    def test_le_portail_n_atteint_que_ses_actions(s):
        x = s.client('x1'); ouverts = []
        for a in ACTIONS:
            for c in CORPS:
                st, r = x.action(a, **c); s.assertLess(st, 500, a)
                if st == 200 and a not in PORTAIL: ouverts.append(a)
        s.assertEqual(sorted(set(ouverts)), [], 'actions internes atteintes depuis le portail')
    def test_un_profil_en_lecture_seule_n_ecrit_rien(s):
        u = s.client('u5'); avant = {t: len(v) for t, v in s.client('u6').etat().items()}
        for a in ACTIONS:
            if a in DESTRUCTRICES: s.assertIn(u.action(a)[0], (400, 403, 404), a); continue
            for c in CORPS: s.assertLess(u.action(a, **c)[0], 500, a)
        j = [q for q in s.client('u6').get('/api/journal')[1] if q['user'] == 'u5' and q['op'] not in ('Connexion', 'Déconnexion', 'Consultation', 'Export refusé', 'Assistance') and q['type'] not in ('prefs', 'incidents')]
        s.assertEqual([(q['type'], q['op']) for q in j], [], 'écritures faites par le profil de consultation'); apres = {t: len(v) for t, v in s.client('u6').etat().items()}
        s.assertEqual({t: (avant.get(t), n) for t, n in apres.items() if n != avant.get(t) and t not in ('notifications', 'prefs', 'incidents', 'messages')}, {})
    def test_ecriture_directe_des_types_proteges(s):
        u = s.client('u6')
        for t in ('fils', 'delegations', 'revuesAcces', 'incidents', 'objectifsPortail', 'reprises', 'relances', 'parcours', 'listes', 'config', 'changements'):
            s.assertEqual(u.post('/api/rec/' + t, {'nom': 'x'})[0], 403, t); s.assertIn(u.patch(f'/api/rec/{t}/ZZ', {'nom': 'x'})[0], (403, 404), t)


class Durcissement(Serveur):
    def test_lien_dangereux_neutralise(s):
        u = s.client('u1'); i = u.action('fichier', nom='n.pdf', contenu='data:application/pdf;base64,JVBERi0xLjQK', mime='application/pdf', compte='C003', lien='javascript:alert(1)')[1]['res']['id']; s.assertEqual(next(q for q in u.etat()['documents'] if q['id'] == i)['lien'], '')
        a = u.post('/api/rec/activites', {'type': 'Appel', 'objet': 'x', 'compte': 'C001', 'date': '2027-01-05T10:00', 'resp': 'u1', 'statut': 'Prévu', 'lien': 'https://exemple.invalid/'})[1]['res']['id']; s.assertEqual(next(q for q in u.etat()['activites'] if q['id'] == a)['lien'], '')
        b = u.post('/api/rec/activites', {'type': 'Appel', 'objet': 'y', 'compte': 'C001', 'date': '2027-01-05T10:00', 'resp': 'u1', 'statut': 'Prévu', 'lien': '#/comptes/C001'})[1]['res']['id']; s.assertEqual(next(q for q in u.etat()['activites'] if q['id'] == b)['lien'], '#/comptes/C001')
        x = s.client('x1'); j = x.action('fichier', nom='p.pdf', contenu='data:application/pdf;base64,JVBERi0xLjQK', mime='text/html', lien='data:text/html,<script>1</script>')[1]['res']['id']; d = next(q for q in u.etat()['documents'] if q['id'] == j); s.assertEqual(d['lien'], ''); st, _ = u.get('/fichier/' + j); s.assertEqual(st, 200); s.assertEqual(u.entetes.get('Content-Type'), 'application/octet-stream', 'un type inattendu est servi en téléchargement')
    def test_la_delegation_ne_donne_pas_l_administration(s):
        a = s.client('u6'); s.assertEqual(a.action('deleguer', a='u1', motif='Congés')[0], 200); u = s.client('u1'); s.assertEqual(u.action('totp_desactiver', user='u2')[0], 403); s.assertEqual(u.action('ouvrir_revue_acces')[0], 403); s.assertEqual(u.action('role_utilisateur', id='u5', role='admin')[0], 403)
        k = next(q for q in a.etat()['campagnes'] if q['statut'] == 'Planifiée'); s.assertEqual(u.action('suspendre_campagne', id=k['id'], motif='Par délégation')[0], 200, 'les validations métier, elles, se délèguent')
    def test_portail_rubrique_inconnue_et_recherche_hostile(s):
        x = s.client('x1')
        for r in ('factures', "x'; DROP TABLE rec;--", '../../etc', 'A' * 5000): s.assertEqual(x.action('consulter_portail', rubrique=r)[0], 200)
        j = s.client('u3').action('journal_portail')[1]['res']; s.assertEqual({q['objet'] for q in j if q['operation'] == 'Consultation'}, {'factures'})
        u = s.client('u1'); s.assertEqual(u.action('rechercher_documents', q="' OR 1=1 --", categorie='"', compte="';--")[1]['res'], []); s.assertTrue(u.etat()['comptes'], 'la base est intacte')
    def test_conversations_plafonnees_depuis_le_portail(s):
        x = s.client('x2'); codes = [x.action('ouvrir_fil', objet=f'Sujet {i}', texte='a')[0] for i in range(12)]; s.assertEqual(codes[:10], [200] * 10); s.assertEqual(codes[10:], [429, 429])
    def test_pouls_et_entetes(s):
        s.assertEqual(s.client().get('/api/pouls')[0], 401); u = s.client('u1'); st, r = u.get('/api/pouls'); s.assertEqual(st, 200); s.assertIsInstance(r['v'], int); s.assertIn("script-src 'self'", u.entetes.get('Content-Security-Policy', '')); s.assertEqual(u.entetes.get('X-Content-Type-Options'), 'nosniff')


if __name__ == '__main__': unittest.main()
