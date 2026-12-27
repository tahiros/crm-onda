"""Calculs de la version 3 : fonctions pures."""
import os, sys, unittest
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import calculs as C

J = lambda n: (date.today() + timedelta(days=n)).isoformat()


class Doublons(unittest.TestCase):
    L = [{'id': 'a', 'nom': 'Société Atlas SARL', 'email': 'x@atlas.example', 'tel': '05 22 11 22 33'}, {'id': 'b', 'nom': 'ATLAS', 'email': 'X@atlas.example', 'tel': ''}, {'id': 'c', 'nom': 'Rif Café', 'email': '', 'tel': '+212 5 22 11 22 33'}, {'id': 'd', 'nom': 'Autre', 'email': 'd@d.example', 'tel': '06 00 00 00 00'}, {'id': 'e', 'nom': 'Encore', 'email': '', 'tel': '06 00 00 00 00'}]
    def test_nom_et_email(s):
        p = C.doublons(s.L, ['nom', 'email', 'tel']); s.assertEqual((p[0]['a'], p[0]['b'], p[0]['criteres']), ('a', 'b', ['email', 'nom']))
    def test_telephone_normalise(s): s.assertIn(('a', 'c'), [(p['a'], p['b']) for p in C.doublons(s.L, ['tel'])])
    def test_numero_factice_ignore(s): s.assertNotIn(('d', 'e'), [(p['a'], p['b']) for p in C.doublons(s.L, ['tel'])])
    def test_seuil(s): s.assertEqual([(p['a'], p['b']) for p in C.doublons(s.L, ['nom', 'email', 'tel'], 2)], [('a', 'b')])


class Qualite(unittest.TestCase):
    def cas(s, compte, contacts=(), conv=()):
        c = {'id': 'C1', 'nom': 'X', 'statut': 'Actif', 'roles': [], 'ice': '123456789012345', 'email': 'a@b.example', 'tel': '05 22 00 11 22', **compte}
        return {(d['regle'], d['champ']) for d in C.qualite_donnees([c], list(contacts), [], list(conv), {'comptes': ['ice', 'email'], 'contacts': ['email']}, {'categoriesCompte': ['Standard']})}
    def test_manquant_et_format(s):
        r = s.cas({'ice': '12', 'email': ''}); s.assertIn(('Format invalide', 'ice'), r); s.assertIn(('Champ manquant', 'email'), r)
    def test_prospect_sans_ice_tolere(s): s.assertNotIn(('Champ manquant', 'ice'), s.cas({'statut': 'Prospect', 'ice': ''}))
    def test_referentiel(s): s.assertIn(('Valeur hors référentiel', 'categorie'), s.cas({'categorie': 'Inconnue'}))
    def test_contact_principal(s):
        p = {'id': 'P1', 'nom': 'A', 'compte': 'C1', 'email': 'a@b.example'}
        s.assertIn(('Incohérence', 'contacts'), s.cas({}, [p])); s.assertNotIn(('Incohérence', 'contacts'), s.cas({}, [{**p, 'principal': True}], [{'compte': 'C1', 'statut': 'En vigueur'}]))
    def test_actif_sans_convention(s): s.assertIn(('Incohérence', 'statut'), s.cas({}, [{'id': 'P1', 'nom': 'A', 'compte': 'C1', 'principal': True, 'email': 'a@b.example'}]))


class Engagement(unittest.TestCase):
    P = {'interactions': 30, 'reponses': 15, 'evenements': 15, 'portail': 25, 'reclamations': 15}
    def test_compte_actif_et_ponctuel(s):
        a = [{'compte': 'C1', 'statut': 'Fait', 'date': J(-30 * i) + 'T10:00'} for i in range(6)]; d = [{'compte': 'C1', 'echeance': J(-40), 'recueLe': J(-45)}]
        r = C.engagement({'id': 'C1'}, [], a, [], d, [], [], s.P); s.assertGreaterEqual(r['indice'], 85); s.assertEqual(r['facteurs']['portail'], 100)
    def test_compte_silencieux(s):
        d = [{'compte': 'C1', 'echeance': J(-40), 'recueLe': None}]; rc = [{'compte': 'C1', 'recue': J(-5) + 'T09:00'}] * 4
        r = C.engagement({'id': 'C1'}, [], [], [], d, rc, [], s.P); s.assertLess(r['indice'], 30); s.assertEqual(r['facteurs']['interactions'], 0)
    def test_bornes(s): s.assertTrue(all(0 <= v <= 100 for v in C.engagement({'id': 'C1'}, [], [{'compte': 'C1', 'statut': 'Fait', 'date': J(-1) + 'T10:00'}] * 90, [], [], [], [], s.P)['facteurs'].values()))


class Risque(unittest.TestCase):
    K = {'baisseCA': 8, 'retards': 2, 'reclamations': 2, 'satisfaction': 60, 'echeance': 180, 'engagement': 45, 'seuilEleve': 4}
    def test_aucun_signal(s): s.assertEqual(C.signaux_risque({'satisfaction': 80}, 3, 0, 0, 400, 70, s.K), [])
    def test_cumul(s):
        l = C.signaux_risque({'satisfaction': 50}, -20, 3, 0, 90, 30, s.K); s.assertEqual({x[0] for x in l}, {'ca', 'declarations', 'satisfaction', 'echeance', 'engagement'}); s.assertEqual(C.niveau_risque(l, 4)[0], 'Élevé')
    def test_modere(s): s.assertEqual(C.niveau_risque(C.signaux_risque({}, -9, 0, 0, None, None, s.K), 4)[0], 'Modéré')


class Regles(unittest.TestCase):
    def test_affectation_premiere_regle(s):
        R = [{'si': {'aeroport': 'TNG'}, 'resp': 'u7'}, {'si': {'activite': 'Duty free'}, 'resp': 'u1'}]
        s.assertEqual(C.affecter(R, {'aeroport': 'TNG', 'activite': 'Duty free'}, 'u9')[0], 'u7'); s.assertEqual(C.affecter(R, {'aeroport': 'CMN', 'activite': 'Duty free'}, 'u9')[0], 'u1'); s.assertEqual(C.affecter(R, {'aeroport': 'CMN'}, 'u9'), ('u9', None))
    def test_score_lead(s):
        B = {'potentiel': {'Fort': 40, 'Moyen': 22, 'Faible': 6}, 'source': {'Salon': 12, '*': 5}, 'parInteraction': 6, 'interactionsMax': 18, 'echeanceProche': 12, 'coordonnees': 8, 'besoin': 7, 'seuilHaut': 70, 'seuilMoyen': 40}
        f = C.score_lead({'potentiel': 'Fort', 'source': 'Salon', 'interactions': 5, 'echeance': J(30), 'email': 'a@b.c', 'tel': '06', 'besoin': 'Un local de 40 m² en zone départs'}, B); s.assertEqual(f['total'], 97); s.assertEqual(f['priorite'], 'Haute')
        g = C.score_lead({'potentiel': 'Faible', 'source': 'Autre', 'interactions': 0}, B); s.assertEqual((g['total'], g['priorite']), (11, 'Basse'))
    def test_delais_regle_la_plus_precise(s):
        M = [{'categorie': 'Facturation', 'priorite': '', 'aeroport': '', 'reponse': 6, 'resolution': 60}, {'categorie': 'Facturation', 'priorite': 'Haute', 'aeroport': '', 'reponse': 2, 'resolution': 24}]; D = {'Haute': [4, 48], 'Moyenne': [8, 120]}
        s.assertEqual(C.delais_service(M, D, 'Facturation', 'Haute', 'CMN'), [2, 24]); s.assertEqual(C.delais_service(M, D, 'Facturation', 'Moyenne', 'CMN'), [6, 60]); s.assertEqual(C.delais_service(M, D, 'Exploitation', 'Haute', 'CMN'), [4, 48])


class Objectifs(unittest.TestCase):
    def test_lineaire_somme_exacte(s):
        m = C.periodiser(1000001, 'Linéaire', annee=2027); s.assertEqual(len(m), 12); s.assertEqual(sum(x['cible'] for x in m), 1000001)
    def test_saisonniere(s):
        m = C.periodiser(1200, 'Saisonnière', [1] * 6 + [3] * 6, 2027); s.assertEqual(m[0]['cible'], 50); s.assertEqual(m[11]['cible'], 150)
    def test_trimestrielle(s): s.assertEqual([x['cible'] for x in C.periodiser(1200, 'Trimestrielle', annee=2027)], [300] * 4)
    def test_coherence(s):
        O = [{'id': 'A', 'nom': 'Réseau', 'cible': 100}, {'id': 'B', 'nom': 'Nord', 'cible': 40, 'parent': 'A', 'perimetre': {'aeroport': 'TNG'}}, {'id': 'C', 'nom': 'Nord bis', 'cible': 40, 'parent': 'A', 'perimetre': {'aeroport': 'TNG'}}]
        s.assertEqual({x['type'] for x in C.coherence(O)}, {'Écart de ventilation', 'Double affectation'}); s.assertEqual(C.coherence([O[0], {**O[1], 'cible': 100}]), [])


class Effet(unittest.TestCase):
    def test_effet_net_du_contexte(s):
        e = C.effet(100, 120, 200, 220); s.assertAlmostEqual(e['evolution'], 20); s.assertAlmostEqual(e['temoin'], 10); s.assertAlmostEqual(e['effet'], 10)
    def test_mois_autour(s): s.assertEqual(C.mois_autour('2026-02', 3, '2026-03'), (['2025-11', '2025-12', '2026-01'], ['2026-02', '2026-03']))


class Agenda(unittest.TestCase):
    def test_ics(s):
        t = C.ics([{'id': 'A1', 'type': 'Réunion', 'objet': 'Point; mensuel', 'date': '2027-01-14T09:30', 'participants': [{'nom': 'Salma', 'email': 's@x.example'}]}])
        s.assertIn('BEGIN:VEVENT', t); s.assertIn('DTSTART:20270114T093000', t); s.assertIn('DTEND:20270114T103000', t); s.assertIn('SUMMARY:Réunion : Point\\; mensuel', t); s.assertIn('mailto:s@x.example', t); s.assertTrue(t.endswith('END:VCALENDAR\r\n'))
    def test_creneaux(s):
        c = C.creneaux_libres([('2027-01-14T09:30', 60), ('2027-01-14T14:00', 120)], '2027-01-14'); s.assertNotIn('2027-01-14T09:00', c); s.assertIn('2027-01-14T10:30', c); s.assertNotIn('2027-01-14T15:00', c); s.assertIn('2027-01-14T16:00', c)


class DoubleFacteur(unittest.TestCase):
    def test_vecteurs_rfc6238(s):
        k = 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'  # « 12345678901234567890 »
        s.assertEqual(C.totp(k, 59, chiffres=8), '94287082'); s.assertEqual(C.totp(k, 1111111109, chiffres=8), '07081804'); s.assertEqual(C.totp(k, 1234567890, chiffres=8), '89005924')
    def test_tolerance(s):
        k = 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'; c = C.totp(k, 1000)
        s.assertTrue(C.totp_valide(k, c, 1000)); s.assertTrue(C.totp_valide(k, c, 1029)); s.assertFalse(C.totp_valide(k, c, 1100)); s.assertFalse(C.totp_valide(k, '', 1000))


class Journal(unittest.TestCase):
    def test_chaine(s):
        a = C.empreinte('', ('t', 'u', 'x')); b = C.empreinte(a, ('t2', 'u', 'y')); s.assertNotEqual(a, b); s.assertNotEqual(b, C.empreinte(a, ('t2', 'u', 'z'))); s.assertEqual(len(a), 64)


if __name__ == '__main__': unittest.main()
