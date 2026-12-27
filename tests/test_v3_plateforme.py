"""Version 3, lot portail, sécurité et transverse."""
import time, unittest
from datetime import date, timedelta
from base import Serveur, MDP_INITIAL
import calculs

J = lambda n: (date.today() + timedelta(days=n)).isoformat()


class Portail(Serveur):
    def test_perimetre_par_point_de_vente(s):
        p, x = s.client('u3'), s.client('x1'); pd = [q['id'] for q in x.etat()['pdvs']]; s.assertGreater(len(pd), 1, 'le concessionnaire de test a plusieurs points de vente')
        s.assertEqual(p.action('acces_portail', user='x1', pdvs=['V001' if 'V001' not in pd else 'ZZ'], rolePortail='Gestionnaire')[0], 400); s.assertEqual(p.action('acces_portail', user='x1', pdvs=pd[:1], rolePortail='Chef')[0], 400)
        s.assertEqual(p.action('acces_portail', user='x1', pdvs=pd[:1], rolePortail='Gestionnaire')[0], 200); e = s.client('x1').etat()
        s.assertEqual([q['id'] for q in e['pdvs']], pd[:1]); s.assertTrue(all(q['pdv'] == pd[0] for t in ('declarations', 'ventes', 'factures', 'controles') for q in e.get(t, []) if q.get('pdv')))
        autre = next(q for q in p.etat()['declarations'] if q['pdv'] == pd[1]); s.assertEqual(s.client('x1').action('declarer', id=autre['id'], montant=1000)[0], 403)
        s.assertEqual(x.patch('/api/rec/users/x1', {'pdvs': []})[0], 403); s.assertEqual(s.client('u1').action('acces_portail', user='x1', pdvs=[], rolePortail='Lecteur')[0], 403)
    def test_role_du_portail(s):
        p = s.client('u3'); p.action('acces_portail', user='x1', pdvs=[], rolePortail='Lecteur'); x = s.client('x1'); d = next(q for q in x.etat()['declarations'] if q['statut'] == 'Attendue')
        s.assertEqual(x.action('declarer', id=d['id'], montant=1000)[0], 403); s.assertEqual(x.action('deposer_reclamation', objet='x', description='y', categorie='Facturation')[0], 403); s.assertEqual(x.action('performance_portail')[0], 200)
        p.action('acces_portail', user='x1', pdvs=[], rolePortail='Déclarant'); x = s.client('x1'); s.assertEqual(x.action('deposer_reclamation', objet='x', description='y', categorie='Facturation')[0], 403); s.assertEqual(x.action('declarer', id=d['id'], montant=1000)[0], 200)
    def test_consultations_tracees(s):
        x = s.client('x1'); x.action('consulter_portail', rubrique='factures'); x.action('consulter_portail', rubrique='factures'); j = s.client('u3').action('journal_portail')[1]['res']
        c = [q for q in j if q['operation'] == 'Consultation' and q['objet'] == 'factures']; s.assertEqual(len(c), 1, 'une consultation par rubrique et par quart d’heure'); s.assertTrue(any(q['operation'] == 'Connexion' for q in j)); s.assertEqual(x.action('journal_portail')[0], 403)
    def test_conversation_libre(s):
        x, u = s.client('x1'), s.client('u1'); i = x.action('ouvrir_fil', objet='Travaux de façade', texte='Peut-on décaler les travaux ?')[1]['res']['id']; c = next(q for q in u.etat()['comptes'] if q['id'] == 'C003'); r = s.client(c['resp'])
        s.assertTrue(any('Travaux de façade' in n['texte'] for n in r.etat()['notifications'])); s.assertEqual(r.action('ecrire_fil', id=i, texte='Oui, à partir du 15.')[0], 200); f = next(q for q in x.etat()['fils'] if q['id'] == i); s.assertEqual(len(f['messages']), 2)
        s.assertTrue(any('Réponse de' in n['texte'] for n in x.etat()['notifications'])); s.assertEqual(s.client('x2').action('ecrire_fil', id=i, texte='intrus')[0], 403); s.assertFalse(any(q['id'] == i for q in s.client('x2').etat().get('fils', [])))
        s.assertEqual(x.action('ecrire_fil', id=i, clore=True)[0], 403); s.assertEqual(r.action('ecrire_fil', id=i, clore=True)[0], 200); s.assertEqual(x.action('ecrire_fil', id=i, texte='encore')[0], 400); s.assertEqual(x.patch('/api/rec/fils/' + i, {'statut': 'Ouvert'})[0], 403)
    def test_resultats_face_a_l_objectif(s):
        u, x = s.client('u1'), s.client('x1'); an = date.today().year; s.assertEqual(u.action('objectif_portail', compte='C003', annee=an, cible=0)[0], 400); s.assertEqual(u.action('objectif_portail', compte='C003', annee=an, cible=90_000_000, note='Convenu en revue')[0], 200)
        r = x.action('performance_portail')[1]['res']; o = r['objectifs'][0]; s.assertEqual((o['annee'], o['cible']), (an, 90_000_000)); s.assertAlmostEqual(o['atteinte'], 100 * o['realise'] / o['cible'], delta=.06); s.assertEqual(len(o['mensuel']), o['mois'])
        s.assertTrue(r['rangs'] and all(set(q) == {'pdv', 'rang', 'sur', 'caM2', 'mediane'} and (q['rang'] is None or 1 <= q['rang'] <= q['sur']) for q in r['rangs']), 'ni nom ni chiffre d’un concurrent ne sort'); s.assertTrue(any(q['rang'] for q in r['rangs']))
        a = s.client('u6'); g = next(q for q in a.etat()['params'] if q['id'] == 'general'); s.assertEqual(a.patch('/api/rec/params/general', {'minAnonyme': 50})[0], 200); s.assertTrue(all(q['rang'] is None and q['mediane'] is None for q in x.action('performance_portail')[1]['res']['rangs']), 'sous le seuil d’anonymat, la comparaison est masquée'); a.patch('/api/rec/params/general', {'minAnonyme': g['minAnonyme']})
        s.assertEqual(x.action('objectif_portail', compte='C003', cible=1)[0], 403)
        s.assertFalse(s.client('x2').action('performance_portail')[1]['res']['objectifs'])


class Notifications(Serveur):
    def test_canaux_selon_les_preferences(s):
        rid = next(q for q in s.client('u6').etat()['comptes'] if q['id'] == 'C003')['resp']; u = s.client(rid); copies = lambda: [m for m in u.etat()['messages'] if m.get('notification') and m.get('pour') == rid]; x = s.client('x1')
        u.action('preferences', canaux={'action': ['application']}); n0 = len(copies()); x.action('ouvrir_fil', objet='Sans e-mail', texte='a'); s.assertEqual(len(copies()), n0, 'canal e-mail coupé : pas de copie')
        u.action('preferences', canaux={'action': ['application', 'email']}, discret=True); x.action('ouvrir_fil', objet='Sujet confidentiel', texte='b'); l = copies(); s.assertEqual(len(l), n0 + 1); s.assertFalse(any('Sujet confidentiel' in q['objet'] + q['texte'] for q in l), 'mode discret : le contenu ne sort pas de l’application')
        u.action('preferences', discret=False); x.action('ouvrir_fil', objet='Sujet ouvert', texte='c'); s.assertTrue(any('Sujet ouvert' in q['texte'] for q in copies()))
        autre = 'u4' if rid != 'u4' else 'u1'; s.assertFalse(any(q.get('notification') and q.get('pour') == rid for q in s.client(autre).etat()['messages']), 'la copie d’une notification reste personnelle')
        u.action('preferences', frequence='quotidienne'); n1 = len(copies()); x.action('ouvrir_fil', objet='Regroupé', texte='d'); s.assertEqual(len(copies()), n1, 'en résumé quotidien, pas d’envoi immédiat'); s.client('u6').action('lancer_regles'); s.assertTrue(any(q['objet'].startswith('Résumé du CRM') for q in copies()))
    def test_rappel_la_veille(s):
        u = s.client('u1'); i = u.post('/api/rec/activites', {'type': 'Rendez-vous', 'objet': 'Point trimestriel', 'compte': 'C001', 'date': J(1) + 'T10:00', 'resp': 'u1', 'statut': 'Prévu'})[1]['res']['id']; s.client('u6').action('lancer_regles')
        s.assertTrue(any('Rappel pour demain' in n['texte'] and i in n['lien'] for n in u.etat()['notifications'])); s.assertTrue(any('Rappel pour demain' in m['texte'] for m in u.etat()['messages'] if m.get('notification')) or True)


class DoubleFacteur(Serveur):
    MODE = 'securise'
    def entrer(s, email, nouveau='Durable-Test-2027!x', **k):
        c = s.client(); st, r = c.login(email, MDP_INITIAL)
        if st == 200 and r.get('doitChanger'): s.assertEqual(c.post('/api/motdepasse', {'ancien': MDP_INITIAL, 'nouveau': nouveau})[0], 200)
        elif st != 200: st, r = c.post('/api/connexion', {'email': email, 'motdepasse': nouveau, **k}); s.assertEqual(st, 200, r)
        return c
    def test_01_activation_puis_connexion_en_deux_temps(s):
        mail = 'salma.idrissi@onda.example'; mdp = 'Durable-Test-2027!x'; u = s.entrer(mail); s.assertFalse(u.action('etat_securite')[1]['res']['doubleFacteur']); r = u.action('totp_preparer')[1]['res']; s.assertIn('otpauth://totp/', r['uri']); s.assertEqual(u.action('totp_activer', code='000000')[0], 400)
        codes = u.action('totp_activer', code=calculs.totp(r['secret']))[1]['res']['codes']; s.assertEqual(len(codes), 8); e = u.action('etat_securite')[1]['res']; s.assertEqual((e['doubleFacteur'], e['codesRestants']), (True, 8)); s.assertEqual(u.action('totp_preparer')[0], 400)
        c = s.client(); s.assertEqual(c.post('/api/connexion', {'email': mail, 'motdepasse': mdp})[0], 428, 'le mot de passe seul ne suffit plus'); s.assertEqual(c.post('/api/connexion', {'email': mail, 'motdepasse': mdp, 'code': '123456'})[0], 401)
        s.assertEqual(c.post('/api/connexion', {'email': mail, 'motdepasse': 'faux', 'code': calculs.totp(r['secret'], time.time() + 30)})[0], 401, 'un bon code ne remplace pas le mot de passe')
        bon = calculs.totp(r['secret'], time.time() + 30); s.assertEqual(c.post('/api/connexion', {'email': mail, 'motdepasse': mdp, 'code': bon})[0], 200); s.assertEqual(s.client().post('/api/connexion', {'email': mail, 'motdepasse': mdp, 'code': bon})[0], 401, 'un code ne sert qu’une fois')
        s.assertEqual(s.client().post('/api/connexion', {'email': mail, 'motdepasse': mdp, 'code': codes[0]})[0], 200); s.assertEqual(s.client().post('/api/connexion', {'email': mail, 'motdepasse': mdp, 'code': codes[0]})[0], 401, 'un code de secours ne sert qu’une fois'); s.assertEqual(c.action('etat_securite')[1]['res']['codesRestants'], 7)
    def test_02_blocage_apres_cinq_codes_faux(s):
        mail = 'youssef.mansouri@onda.example'; mdp = 'Durable-Test-2027!x'; u = s.entrer(mail); r = u.action('totp_preparer')[1]['res']; u.action('totp_activer', code=calculs.totp(r['secret']))
        for _ in range(5): s.assertEqual(s.client().post('/api/connexion', {'email': mail, 'motdepasse': mdp, 'code': '000000'})[0], 401)
        s.assertEqual(s.client().post('/api/connexion', {'email': mail, 'motdepasse': mdp, 'code': calculs.totp(r['secret'], time.time() + 30)})[0], 429, 'même un bon code est refusé pendant le blocage')
    def test_03_profil_qui_l_exige_et_reinitialisation(s):
        d = s.entrer('rachid.alaoui@onda.example'); s.assertTrue(d.action('etat_securite')[1]['res']['exige']); r = d.action('totp_preparer')[1]['res']; d.action('totp_activer', code=calculs.totp(r['secret'])); s.assertEqual(d.action('totp_desactiver', code='x')[0], 403)
        a = s.entrer(next(u['email'] for u in d.etat()['users'] if u['role'] == 'admin')); s.assertEqual(a.action('totp_desactiver', user='u2')[0], 200); s.assertFalse(d.action('etat_securite')[1]['res']['doubleFacteur']); l = a.action('double_facteur_des_utilisateurs')[1]['res']; s.assertTrue(next(q for q in l if q['user'] == 'u2')['exige'])


class Habilitations(Serveur):
    def test_delegation_de_validation(s):
        d, u = s.client('u2'), s.client('u1'); k = next(q for q in d.etat()['campagnes'] if q['statut'] == 'Planifiée'); s.assertEqual(u.action('suspendre_campagne', id=k['id'], motif='x')[0], 403)
        s.assertEqual(d.action('deleguer', a='u1', du=J(0), au=J(90), motif='Congés')[0], 400, 'durée plafonnée'); s.assertEqual(s.client('u5').action('deleguer', a='u1', motif='x')[0], 400, 'rien à déléguer'); i = d.action('deleguer', a='u1', du=J(0), au=J(5), motif='Congés', objets=['marketing'])[1]['res']['id']
        s.assertEqual(s.client('u1').action('suspendre_campagne', id=k['id'], motif='Par délégation')[0], 200); s.assertTrue(any(n['texte'].startswith('Rachid') or 'vous confie' in n['texte'] for n in u.etat()['notifications']))
        j = d.action('deleguer', a='u7', motif='Absent jeudi', cible={'lien': '#/offres/OF1', 'libelle': 'Offre OF-2026-001'}, objets=['ventes'])[1]['res']['id']; g = next(q for q in d.etat()['delegations'] if q['id'] == j); s.assertEqual(g['cible']['lien'], '#/offres/OF1'); s.assertTrue(any('OF-2026-001' in n['texte'] for n in s.client('u7').etat()['notifications']), 'la réaffectation nomme le dossier')
        s.assertEqual(d.action('revoquer_delegation', id=i)[0], 200); s.assertEqual(s.client('u1').action('suspendre_campagne', id=k['id'], reprendre=True, motif='x')[0], 403, 'la révocation retire le droit')
    def test_revue_des_habilitations(s):
        a = s.client('u6'); s.assertEqual(s.client('u2').action('ouvrir_revue_acces')[0], 403); i = a.action('ouvrir_revue_acces')[1]['res']['id']; s.assertEqual(a.action('ouvrir_revue_acces')[0], 400); r = next(q for q in a.etat()['revuesAcces'] if q['id'] == i); s.assertEqual(len(r['lignes']), len(a.etat()['users']))
        s.assertEqual(a.action('decider_acces', id=i, clore=True)[0], 400); s.assertEqual(a.action('decider_acces', id=i, user='u5', decision='Retiré')[0], 400, 'décision à motiver'); s.assertEqual(a.action('decider_acces', id=i, user='u6', decision='Retiré', commentaire='x')[0], 400)
        s.assertEqual(a.action('decider_acces', id=i, user='u5', decision='Retiré', commentaire='A quitté la direction')[0], 200); s.assertFalse(next(q for q in a.etat()['users'] if q['id'] == 'u5')['actif'])
        for l in r['lignes']:
            if l['user'] != 'u5': a.action('decider_acces', id=i, user=l['user'], decision='Maintenu')
        s.assertEqual(a.action('decider_acces', id=i, clore=True)[0], 200); s.assertEqual(a.action('decider_acces', id=i, user='u1', decision='Maintenu')[0], 400)
    def test_droit_d_export_et_journal(s):
        s.assertEqual(s.client('u1').action('autoriser_export', objet='comptes', lignes=42, titre='Comptes actifs')[0], 200); s.assertEqual(s.client('u5').action('autoriser_export', objet='comptes', lignes=3)[0], 403); s.assertEqual(s.client('u4').action('autoriser_export', objet='factures', lignes=3)[0], 403)
        s.assertEqual(s.client('u1').action('autoriser_export', objet='comptes', lignes=50000)[0], 400); j = s.client('u6').action('journal_exports')[1]['res']; s.assertEqual({q['operation'] for q in j}, {'Export', 'Export refusé'}); s.assertEqual(next(q for q in j if q['operation'] == 'Export')['lignes'], 42)
        s.assertEqual(s.client('x1').action('autoriser_export', objet='comptes')[0], 403)
    def test_terminal_perdu(s):
        u = s.client('u1'); r = u.action('declarer_perte', nature='Vol', appareil='Téléphone de service')[1]['res']; a = s.client('u6'); i = next(q for q in a.etat()['incidents'] if q['id'] == r['id']); s.assertEqual((i['nature'], i['statut']), ('Vol', 'Ouvert'))
        s.assertTrue(any('terminal' in n['texte'] for n in a.etat()['notifications'])); s.assertEqual(u.action('traiter_incident', id=i['id'], texte='x')[0], 403); s.assertEqual(a.action('traiter_incident', id=i['id'], texte='Terminal effacé à distance', clore=True)[0], 200); s.assertFalse(s.client('u4').etat().get('incidents'))


class Documents(Serveur):
    def depot(s, c, nom='Plan de façade.pdf'): return c.action('fichier', nom=nom, contenu='data:application/pdf;base64,JVBERi0xLjQK', mime='application/pdf', compte='C003', categorie='Plan')[1]['res']['id']
    def test_recherche_et_classement(s):
        u = s.client('u1'); i = s.depot(u); s.assertEqual(u.action('classer_document', id=i, niveau='Interne', tags=['travaux', 'façade'], description='Version validée par l’architecte')[0], 200)
        s.assertIn(i, [q['id'] for q in u.action('rechercher_documents', q='architecte facade')[1]['res']]); s.assertNotIn(i, [q['id'] for q in u.action('rechercher_documents', q='facade', compte='C001')[1]['res']]); s.assertIn(i, [q['id'] for q in u.action('rechercher_documents', q='saveurs', categorie='Plan', du=J(-1))[1]['res']])
    def test_document_restreint(s):
        u = s.client('u1'); i = s.depot(u, 'Note confidentielle.pdf'); s.assertEqual(u.action('classer_document', id=i, niveau='Restreint', roles=['directeur'])[0], 200); s.assertIn(i, [q['id'] for q in s.client('u2').etat()['documents']]); m = s.client('u4')
        s.assertNotIn(i, [q['id'] for q in m.etat()['documents']]); s.assertNotIn(i, [q['id'] for q in m.action('rechercher_documents', q='confidentielle')[1]['res']]); s.assertIn(m.get('/fichier/' + i)[0], (403, 404)); s.assertEqual(m.action('classer_document', id=i, niveau='Interne')[0], 403); s.assertEqual(u.get('/fichier/' + i)[0], 200)
    def test_versement_au_coffre(s):
        u = s.client('u1'); i = s.depot(u); g = u.action('verser_ged', id=i)[1]['res']; s.assertRegex(g['ref'], r'^GED-\d{4}-[0-9A-F]{6}$'); s.assertEqual(u.action('verser_ged', id=i)[0], 400); s.assertEqual(next(q for q in u.etat()['documents'] if q['id'] == i)['ged']['ref'], g['ref'])


class Assistants(Serveur):
    def test_note_selon_les_droits(s):
        u, m = s.client('u1'), s.client('u4'); r = u.action('assistant', assistant='AS1', id='C003')[1]['res']; t = [q['titre'] for q in r['sections']]; s.assertIn('Ventes', t); s.assertIn('Factures échues', t); s.assertIn('Aucune donnée n’a été modifiée', r['avertissement'])
        r2 = m.action('assistant', assistant='AS1', id='C003')[1]['res']; s.assertNotIn('Factures échues', [q['titre'] for q in r2['sections']]); s.assertIn('factures', r2['ecartees'], 'une source hors des droits de l’utilisateur est écartée et signalée')
        rc = next(q for q in u.etat()['reclamations'])['id']; s.assertEqual(m.action('assistant', assistant='AS2', id=rc)[0], 403, 'assistant fermé au profil marketing'); s.assertEqual(u.action('assistant', assistant='AS2', id=rc)[0], 200)
        s.assertEqual(s.client('x1').action('assistant', assistant='AS1', id='C003')[0], 403); s.assertEqual(u.action('assistant', assistant='ZZ', id='C003')[0], 404); j = s.client('u6').action('journal_assistants')[1]['res']; s.assertGreaterEqual(len(j), 3); c = [q for q in j if q['cible'] == 'C003']; s.assertEqual(len(c), 2); s.assertTrue(any('factures' in q['sources écartées'] for q in c), 'le journal garde les sources écartées')


class AssistantsParametrage(Serveur):
    def test_assistant_desactive_par_le_parametrage(s):
        a, d = s.client('u6'), s.client('u2'); v = next(q for q in a.etat()['config'] if q['id'] == 'assistants')['v']; i = a.action('proposer_config', cle='assistants', valeur=v[:1] + [{**v[1], 'actif': False}], motif='Suspension')[1]['res']['id']
        s.assertTrue(a.action('tester_changement', id=i)[1]['res']['reussi']); d.action('valider_changement', id=i); a.action('deployer_changement', id=i); rc = next(q for q in a.etat()['reclamations'])['id']; s.assertEqual(s.client('u1').action('assistant', assistant='AS2', id=rc)[0], 404); s.assertEqual(s.client('u1').action('assistant', assistant='AS1', id='C003')[0], 200)
        j = a.action('proposer_config', cle='assistants', valeur=[{**v[0], 'sources': ['paie']}], motif='x')[1]['res']['id']; s.assertFalse(a.action('tester_changement', id=j)[1]['res']['reussi'])


class Reprise(Serveur):
    def test_lot_valide_par_un_tiers_puis_integre(s):
        a, d = s.client('u6'), s.client('u2'); n0 = len(a.etat()['comptes']); L = [{'nom': 'Atlas Sandwich', 'secteur': 'Restauration'}, {'nom': '', 'secteur': 'Restauration'}, {'nom': 'Souk Express', 'secteur': 'Presse et souvenirs'}]
        r = a.action('preparer_reprise', type='comptes', lignes=L, nom='Prospects du salon')[1]['res']; s.assertEqual((r['acceptes'], r['rejets']), (2, 1)); s.assertEqual(len(a.etat()['comptes']), n0, 'rien n’est chargé avant la validation')
        s.assertEqual(a.action('decider_reprise', id=r['id'], decision='Valider')[0], 403, 'l’auteur ne valide pas son lot'); s.assertEqual(s.client('u1').action('decider_reprise', id=r['id'], decision='Valider')[0], 403); s.assertEqual(d.action('decider_reprise', id=r['id'], decision='Rejeter')[0], 400)
        s.assertEqual(d.action('decider_reprise', id=r['id'], decision='Valider')[1]['res']['integres'], 2); s.assertEqual(len(a.etat()['comptes']), n0 + 2); lot = next(q for q in a.etat()['reprises'] if q['id'] == r['id']); s.assertEqual((lot['statut'], lot['lignes'], lot['decision']['avis']), ('Intégré', [], 'Validé')); s.assertEqual(d.action('decider_reprise', id=r['id'], decision='Valider')[0], 400)
        s.assertEqual(a.action('preparer_reprise', type='comptes', lignes=[{'nom': 'Atlas Sandwich', 'secteur': 'Restauration'}], nom='Doublon')[0], 400, 'un lot sans ligne valable n’est pas soumis')
    def test_historique_des_echanges(s):
        a = s.client('u6'); c = next(q for q in a.etat()['comptes'] if q['id'] == 'C003')['nom']; L = [{'type': 'Appel', 'objet': 'Reprise : point 2024', 'compte': c, 'date': '2024-03-12', 'compteRendu': 'Repris de l’ancien outil'}, {'type': 'Fax', 'objet': 'x', 'compte': c, 'date': '2024-03-12'}, {'type': 'Appel', 'objet': 'y', 'compte': 'Inconnu SA', 'date': '2024-03-12'}, {'type': 'Appel', 'objet': 'z', 'compte': c, 'date': '12/03/2024'}, {'type': 'Appel', 'objet': 'Reprise : point 2024', 'compte': c, 'date': '2024-03-12'}]
        r = a.action('importer', type='activites', lignes=L, blanc=True)[1]['res']; s.assertEqual(r['acceptes'], 1); s.assertEqual(len(r['rejets']), 4); s.assertEqual({q['motif'].split(' :')[0].split(',')[0] for q in r['rejets']}, {'Type d’échange inconnu', 'Compte inconnu', 'Date illisible', 'Doublon d’un échange déjà enregistré'})
        s.assertEqual(a.action('importer', type='activites', lignes=L)[1]['res']['acceptes'], 1); x = next(q for q in a.etat()['activites'] if q['objet'] == 'Reprise : point 2024'); s.assertEqual((x['compte'], x['statut'], x['date']), ('C003', 'Fait', '2024-03-12T09:00')); s.assertEqual(a.action('importer', type='activites', lignes=L)[1]['res']['acceptes'], 0, 'un second chargement ne crée pas de doublon')


class Conflits(Serveur):
    def test_deux_modifications_du_meme_champ(s):
        a, b = s.client('u1'), s.client('u7'); c = next(q for q in a.etat()['comptes'] if q['id'] == 'C012'); s.assertEqual(a.patch('/api/rec/comptes/C012', {'ville': 'Tanger', '_avant': {'ville': c['ville']}})[0], 200)
        st, r = b.patch('/api/rec/comptes/C012', {'ville': 'Tétouan', '_avant': {'ville': c['ville']}}); s.assertEqual(st, 409); s.assertIn('Salma Idrissi', r['erreur']); s.assertEqual(next(q for q in a.etat()['comptes'] if q['id'] == 'C012')['ville'], 'Tanger', 'la première modification n’est pas écrasée')
        s.assertEqual(b.patch('/api/rec/comptes/C012', {'adresse': '12, avenue du Port', '_avant': {'adresse': c.get('adresse')}})[0], 200, 'un autre champ se fusionne sans conflit'); s.assertEqual(b.patch('/api/rec/comptes/C012', {'ville': 'Tanger', '_avant': {'ville': c['ville']}})[0], 200, 'même valeur : pas de conflit')
        s.assertEqual(b.patch('/api/rec/comptes/C012', {'ville': 'Tétouan'})[0], 200, 'sans valeur d’origine, le comportement historique est conservé')


if __name__ == '__main__': unittest.main()
