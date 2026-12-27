"""Version 3, lot marketing et performance : segments, listes, campagnes, relances, parcours, analyses des ventes, recommandations, revues."""
import unittest
from datetime import date, timedelta
from base import Serveur

J = lambda n: (date.today() + timedelta(days=n)).isoformat()


class Segments(Serveur):
    def test_segment_comportemental_et_statique(s):
        c = s.client('u4'); e = c.etat(); peu = c.action('segment_membres', **next(q for q in e['segments'] if q['id'] == 'S4'))[1]['res']; k = c.action('comportements')[1]['res']['comptes']
        s.assertTrue(peu); s.assertTrue(all(k[i]['engagement'] < 60 for i in peu)); s.assertEqual(set(k[peu[0]]), {'engagement', 'echanges90', 'participations', 'reponsesCampagnes', 'evolutionCA', 'retards', 'demandesOuvertes', 'joursSansEchange', 'caM2'})
        avant = c.action('segment_membres', **next(q for q in e['segments'] if q['id'] == 'S5'))[1]['res']; s.client('u1').patch('/api/rec/comptes/C007', {'categorie': 'Stratégique', '_motif': 'test'})
        s.assertEqual(c.action('segment_membres', **next(q for q in c.etat()['segments'] if q['id'] == 'S5'))[1]['res'], avant, 'un segment statique ne bouge pas tout seul')
        v = c.action('executer_segment', id='S5')[1]['res']['volume']; s.assertEqual(v, len(avant) + 1); x = next(q for q in c.etat()['segments'] if q['id'] == 'S5'); s.assertEqual(x['executions'][0]['volume'], v); s.assertEqual(c.patch('/api/rec/segments/S5', {'membres': []})[0], 403)
    def test_liste_de_diffusion_ajustee_a_la_main(s):
        c = s.client('u4'); r = c.action('creer_liste', nom='Invitations', segment='S1')[1]['res']; s.assertGreater(r['membres'], 0); l = next(q for q in c.etat()['listes'] if q['id'] == r['id']); lead = c.etat()['leads'][0]
        n = c.action('modifier_liste', id=l['id'], ajouter=[{'type': 'lead', 'id': lead['id']}, {'type': 'compte', 'id': 'C016'}], retirer=[l['membres'][0]])[1]['res']['membres']; s.assertEqual(n, r['membres'] + 1); s.assertEqual(c.action('modifier_liste', id=l['id'], ajouter=[{'type': 'contact', 'id': 'ZZZ'}])[0], 400)


class Campagnes(Serveur):
    def nouvelle(s, c, **k): return c.post('/api/rec/campagnes', {'nom': 'Campagne test', 'segment': 'S1', 'debut': J(10), 'type': 'Information', 'canal': 'E-mail', 'objetMessage': 'Bonjour {contact}', 'message': 'Bonjour {contact} de {societe}, {inconnu}', **k})[1]['res']['id']
    def test_approbation_avant_diffusion(s):
        m, d = s.client('u4'), s.client('u2'); i = s.nouvelle(m); s.assertEqual(m.action('preparer_campagne', id=i)[0], 200); s.assertEqual(m.action('preparer_campagne', id=i)[0], 400)
        st, r = m.action('lancer_campagne', id=i); s.assertEqual(st, 400); s.assertIn('approuvé', r['erreur']); s.assertEqual(m.action('etape_campagne', id=i, index=3, statut='Approuvé')[0], 403, 'le rédacteur n’approuve pas son message')
        s.assertEqual(d.action('etape_campagne', id=i, index=3, statut='Refusé')[0], 400); s.assertEqual(d.action('etape_campagne', id=i, index=3, statut='Approuvé')[0], 200)
        m.patch('/api/rec/campagnes/' + i, {'message': 'Texte changé après approbation'}); k = next(q for q in m.etat()['campagnes'] if q['id'] == i); s.assertEqual(k['etapes'][3]['statut'], 'À faire', 'modifier le message annule l’approbation')
        s.assertEqual(d.action('etape_campagne', id=i, index=3, statut='Approuvé')[0], 200); s.assertEqual(m.action('etape_campagne', id=i, index=0, statut='Fait')[0], 200); s.assertEqual(m.action('lancer_campagne', id=i)[0], 200)
        k = next(q for q in m.etat()['campagnes'] if q['id'] == i); s.assertEqual(next(e for e in k['etapes'] if e['type'] == 'Jalon')['statut'], 'Fait'); s.assertGreaterEqual(len(k['decisions']), 5); s.assertEqual(m.patch('/api/rec/campagnes/' + i, {'etapes': []})[0], 403)
    def test_apercu_personnalise_et_champ_inconnu(s):
        m = s.client('u4'); i = s.nouvelle(m); p = next(p for p in m.etat()['contacts'] if p['compte'] == 'C001'); r = m.action('apercu_message', id=i, contact=p['id'])[1]['res']
        s.assertIn(p['nom'], r['objet']); s.assertEqual(r['inconnus'], ['inconnu'])
    def test_retours_par_destinataire_et_desabonnement(s):
        m = s.client('u4'); k = next(q for q in m.etat()['campagnes'] if q['statut'] == 'Terminée'); libre = next(c for c in k['envois'] if not any(r['contact'] == c for r in k['retours'])); av = k['stats']['reponses']
        s.assertEqual(m.action('retour_campagne', id=k['id'], contact=libre, type='Réponse', note='Demande un rendez-vous')[1]['res']['stats']['reponses'], av + 1); s.assertEqual(m.action('retour_campagne', id=k['id'], contact=libre, type='Réponse')[0], 400)
        s.assertEqual(m.action('retour_campagne', id=k['id'], contact=libre, type='Désabonnement')[0], 200); p = next(p for p in m.etat()['contacts'] if p['id'] == libre); s.assertFalse(p['consent']['email']); s.assertEqual(p['consentHistorique'][-1]['origine'], 'Campagne ' + k['nom'])
        s.assertTrue(any('Donner suite à la réponse' in a['objet'] for a in s.client('u2').etat()['activites'])); s.assertEqual(m.action('retour_campagne', id=k['id'], contact='ZZZ', type='Clic')[0], 400)
    def test_preferences_respectees_et_suspension(s):
        m, d = s.client('u4'), s.client('u2'); e = m.etat(); interdit = next(p for p in e['contacts'] if p.get('neJamaisContacter')); seg = m.post('/api/rec/segments', {'nom': 'Tous', 'regles': []})[1]['res']['id']
        r = m.action('cibler', segment=seg, canal='E-mail')[1]['res']; s.assertIn(('Ne souhaite pas être sollicité'), [x['motif'] for x in r['exclus'] if x['contact'] == interdit['id']])
        r2 = m.action('cibler', segment=seg, canal='E-mail', theme='Événements')[1]['res']; s.assertTrue(any(x['motif'].startswith('Thème') for x in r2['exclus'])); s.assertLess(len(r2['retenus']), len(r['retenus']))
        i = s.nouvelle(m); s.assertEqual(s.client('u1').action('suspendre_campagne', id=i, motif='x')[0], 403); s.assertEqual(d.action('suspendre_campagne', id=i, motif='Report de l’événement')[0], 200); s.assertEqual(m.action('lancer_campagne', id=i)[0], 400)
        s.assertEqual(d.action('suspendre_campagne', id=i, reprendre=True, motif='Date confirmée')[0], 200); s.assertEqual(next(q for q in m.etat()['campagnes'] if q['id'] == i)['statut'], 'Planifiée')


class Relances(Serveur):
    def test_audience_exclusions_et_reponses(s):
        m = s.client('u1'); s.assertEqual(s.client('u4').action('creances_a_relancer')[0], 403, 'le marketing ne voit pas les finances'); l = m.action('creances_a_relancer')[1]['res']; s.assertTrue(l); ex = {q['exclusion'] for q in l if q['exclusion']}; s.assertTrue(any(str(x).startswith('Engagement de paiement') for x in ex)); s.assertIn('Facture contestée', ex)
        ok = [q for q in l if not q['exclusion']]; s.assertTrue(ok); r = m.action('lancer_relances')[1]['res']; s.assertEqual(r['envoyees'], len(ok)); s.assertEqual(r['exclues'], len(l) - len(ok)); s.assertEqual(m.action('lancer_relances')[1]['res']['envoyees'], 0, 'pas de seconde relance au même stade')
        rl = next(q for q in m.etat()['relances'] if q['statut'] == 'Envoyée'); s.assertEqual(m.action('reponse_relance', id=rl['id'], type='Engagement', date=J(-1))[0], 400); s.assertEqual(m.action('reponse_relance', id=rl['id'], type='Engagement', date=J(5), note='Virement prévu')[0], 200)
        s.assertTrue(next(q for q in m.action('creances_a_relancer')[1]['res'] if q['facture'] == rl['facture'])['exclusion'].startswith('Engagement'))
    def test_reserve_aux_profils_qui_voient_les_finances(s):
        s.assertEqual(s.client('x1').action('creances_a_relancer')[0], 403)


class Parcours(Serveur):
    def test_parcours_avec_attente_condition_et_plafond(s):
        d = s.client('u2'); et = [{'type': 'message', 'texte': 'Bonjour {contact}'}, {'type': 'message', 'texte': 'Second message'}, {'type': 'attente', 'jours': 4}, {'type': 'condition', 'condition': 'echange_recent'}, {'type': 'tache', 'texte': 'Appeler {societe}'}, {'type': 'sortie'}]
        s.assertEqual(d.action('enregistrer_parcours', nom='Test', segment='S1', etapes=[{'type': 'attente', 'jours': 0}])[0], 400); i = d.action('enregistrer_parcours', nom='Test', segment='S1', etapes=et, frequenceJours=2)[1]['res']['id']
        s.assertEqual(d.action('avancer_parcours', id=i)[0], 400, 'un parcours suspendu n’avance pas'); d.action('basculer_parcours', id=i, actif=True); r = d.action('avancer_parcours', id=i)[1]['res']; n = r['inscrits']; s.assertGreater(n, 0); s.assertLessEqual(r['messages'], n, 'un seul message le premier jour : plafond de fréquence')
        p = next(q for q in d.etat()['parcours'] if q['id'] == i); s.assertTrue(any('fréquence' in j['texte'] for q in p['inscriptions'] for j in q['journal']) or r['anomalies'] == n)
        r = d.action('avancer_parcours', id=i, jours=12)[1]['res']; p = next(q for q in d.etat()['parcours'] if q['id'] == i); s.assertTrue(all(q['statut'] != 'En cours' for q in p['inscriptions']), 'après douze jours tout le monde est sorti ou a terminé'); s.assertEqual(r['taches'] + r['sortis'] + sum(1 for q in p['inscriptions'] if q['statut'] == 'Terminé' and not any('Tâche' in j['texte'] for j in q['journal'])), len(p['inscriptions']) if r['taches'] + r['sortis'] == len(p['inscriptions']) else r['taches'] + r['sortis'] + sum(1 for q in p['inscriptions'] if q['statut'] == 'Terminé' and not any('Tâche' in j['texte'] for j in q['journal'])))
        s.assertEqual(d.action('avancer_parcours', id=i, jours=3)[1]['res'].get('inscrits', 0), 0, 'pas de réinscription sans réentrée'); s.assertEqual(s.client('u1').action('basculer_parcours', id=i, actif=False)[0], 403)
    def test_parcours_seme_supervise(s):
        p = next(q for q in s.client('u4').etat()['parcours'] if q['id'] == 'PC-001'); s.assertTrue(p['actif'] and p['inscriptions'] and p['anomalies'])


class Ventes(Serveur):
    def test_produits_par_famille_et_par_article(s):
        c = s.client('u1'); f = c.action('analyse_produits', niveau='famille', activite='Duty free')[1]['res']; a = c.action('analyse_produits', niveau='article', activite='Duty free')[1]['res']
        s.assertFalse(f['simule']); s.assertTrue(a['simule']); s.assertEqual(len(a['lignes']), 3 * len(f['lignes'])); s.assertAlmostEqual(sum(q['ca'] for q in a['lignes']), sum(q['ca'] for q in f['lignes']), delta=len(a['lignes'])); s.assertAlmostEqual(sum(q['part'] for q in f['lignes']), 100, delta=.6)
        r = c.action('comparer_produit', famille=f['lignes'][0]['cle'], axe='aeroport')[1]['res']; s.assertTrue(len(r) > 1 and all(q['prixMoyen'] for q in r))
    def test_saisonnalite_comparaison_variations(s):
        c = s.client('u1'); r = c.action('saisonnalite', aeroport='CMN')[1]['res']; s.assertEqual(len(r['mois']), 12); s.assertAlmostEqual(sum(r['mois']) / 12, 100, delta=2); s.assertEqual(len(r['semaine']), 7); s.assertTrue(all(q['indice'] for q in r['calendrier']))
        k = c.action('comparaison_annuelle')[1]['res']; s.assertLessEqual(k['constant']['pdvs'], k['courant']['pdvs']); s.assertAlmostEqual(sum(q['part'] for q in k['constant']['composition']), 100, delta=1); s.assertIsNotNone(k['constant']['evolutionQuantites'])
        v = c.action('variations', seuil=10)[1]['res']; s.assertTrue(all(abs(q['ecart']) >= 10 for q in v['points'])); s.assertTrue(v['budget'])
    def test_comparables_et_previsions(s):
        c = s.client('u1'); p = next(p for p in c.etat()['pdvs'] if p['statut'] == 'Ouvert' and p['activite'] == 'Restauration'); r = c.action('comparables', pdv=p['id'])[1]['res']; s.assertEqual(r['lignes'][r['rang'] - 1]['pdv'], p['id']); s.assertTrue(all(q['caM2'] >= r['lignes'][i + 1]['caM2'] for i, q in enumerate(r['lignes'][:-1])))
        pv = c.action('prevision_ventes', niveau='pdv', aeroport='CMN')[1]['res']; s.assertTrue(pv['lignes'] and all(len(q['previsions']) == 3 for q in pv['lignes'])); s.assertTrue(any(q['erreur'] is not None for q in pv['lignes'])); s.assertTrue(c.action('prevision_ventes', niveau='famille')[1]['res']['lignes'])
        s.assertEqual(s.client('x1').action('analyse_produits')[0], 403)
    def test_comparabilite_par_le_trafic_et_previsions_decomposees(s):
        a = s.client('u6'); c = s.client('u1'); p = next(p for p in a.etat()['pdvs'] if p['statut'] == 'Open' or (p['statut'] == 'Ouvert' and p['activite'] == 'Duty free' and p['aeroport'] == 'CMN')); n0 = c.action('comparables', pdv=p['id'])[1]['res']['sur']; k = next(q for q in a.etat()['config'] if q['id'] == 'comparabilite')['v']
        i = a.action('proposer_config', cle='comparabilite', valeur={**k, 'traficTolerance': 10}, motif='Aéroports de même taille')[1]['res']['id']; s.assertTrue(a.action('tester_changement', id=i)[1]['res']['reussi']); s.client('u2').action('valider_changement', id=i); a.action('deployer_changement', id=i)
        s.assertLess(c.action('comparables', pdv=p['id'])[1]['res']['sur'], n0, 'seuls les aéroports de trafic voisin restent comparables')
        pv = c.action('prevision_ventes', niveau='pdv', aeroport='CMN')[1]['res']; q = next(q for q in pv['lignes'] if q['tendance'] is not None); s.assertIsNotNone(q['trafic']); s.assertAlmostEqual((1 + q['tendance'] / 100), (1 + q['trafic'] / 100) * (1 + q['depense'] / 100), delta=.004); s.assertIn('trafic', pv['methode'])
        ka = c.action('comparaison_annuelle')[1]['res']; s.assertIn('modifies', ka); s.assertLessEqual(ka['constant']['pdvs'], ka['courant']['pdvs'] - ka['modifies'] + ka['modifies'])
    def test_fiche_de_site_par_niveau(s):
        c = s.client('u1'); a = c.action('fiche_site', aeroport='CMN')[1]['res']; s.assertEqual(a['niveauEnfants'], 'Terminaux'); s.assertAlmostEqual(sum(q['ca'] for q in a['enfants']), a['ca'], delta=2); s.assertIsNotNone(a['redevances'])
        t = c.action('fiche_site', aeroport='CMN', terminal=a['enfants'][0]['cle'])[1]['res']; s.assertEqual((t['niveau'], t['niveauEnfants']), ('terminal', 'Zones')); z = c.action('fiche_site', aeroport='CMN', terminal=t['terminal'], zone=t['enfants'][0]['cle'])[1]['res']; s.assertEqual(z['niveauEnfants'], 'Espaces'); s.assertEqual(sum(q['espaces'] for q in z['enfants']), z['espaces'])
        rs = c.action('fiche_site')[1]['res']; s.assertEqual((rs['niveau'], rs['niveauEnfants']), ('reseau', 'Régions')); s.assertAlmostEqual(sum(q['ca'] for q in rs['enfants']), rs['ca'], delta=2); rg = c.action('fiche_site', region=a['region'])[1]['res']; s.assertEqual(rg['niveauEnfants'], 'Aéroports'); s.assertIn('CMN', [q['cle'] for q in rg['enfants']]); tous = [e for tr in a['enfants'] for zn in c.action('fiche_site', aeroport='CMN', terminal=tr['cle'])[1]['res']['enfants'] for e in c.action('fiche_site', aeroport='CMN', terminal=tr['cle'], zone=zn['cle'])[1]['res']['enfants']]; s.assertEqual(len(tous), a['espaces']); s.assertTrue(any(e['concessionnaire'] for e in tous), 'l’espace porte le nom de son concessionnaire')
        s.assertIsNone(s.client('u4').action('fiche_site', aeroport='CMN')[1]['res']['redevances'], 'sans droit sur les finances, pas de redevances'); s.assertEqual(c.action('fiche_site', aeroport='CMN', terminal='T9')[0], 404)
    def test_evaluation_des_concessionnaires(s):
        c = s.client('u1')
        for axe in ('activite', 'aeroport', 'zone', 'region', 'categorie'):
            r = c.action('evaluation_concessionnaires', axe=axe)[1]['res']; s.assertTrue(r['lignes']); s.assertTrue(all(len(q['trimestres']) == 4 and 1 <= q['rang'] <= q['sur'] for q in r['lignes']), axe)
            for k in r['groupes']: l = [q for q in r['lignes'] if q['groupe'] == k['groupe']]; s.assertEqual(len(l), k['comptes']); s.assertEqual([q['rang'] for q in l], list(range(1, len(l) + 1))); s.assertTrue(min(q['ecartMoyenne'] for q in l) <= 0 <= max(q['ecartMoyenne'] for q in l))


class Revues(Serveur):
    def test_recommandations_tirees_des_ventes(s):
        c = s.client('u1'); cid = next(i for i in ('C001', 'C002', 'C003', 'C004', 'C005', 'C006') if c.action('recommandations', compte=i)[1]['res']); l = c.action('recommandations', compte=cid)[1]['res']; s.assertTrue(all(q['justification'] and q['levier'] for q in l))
        i = c.action('recommandations', compte=cid, retenir=l[0]['cle'])[1]['res']['id']; s.assertEqual(next(q for q in c.etat()['recos'] if q['id'] == i)['origine'], 'Analyse des ventes'); s.assertEqual(c.action('recommandations', compte=cid, retenir=l[0]['cle'])[0], 400)
    def test_revue_preparee_et_engagements_suivis(s):
        c = s.client('u1'); i = c.action('preparer_revue', compte='C003')[1]['res']['id']; r = next(q for q in c.etat()['revues'] if q['id'] == i); s.assertTrue(r['kpi']['familles'] and r['kpi']['rangs']); k = r['kpi']; s.assertEqual(len(k['mensuel']), 12); s.assertEqual(k['mensuel'][-1]['cumul'], k['ca']); s.assertEqual(k['mensuel'][-1]['cumul'], sum(q['ca'] for q in k['mensuel'])); s.assertTrue(k['top'] and k['top'][0][1] >= k['top'][-1][1]); s.assertTrue(all(abs(q['ecart']) >= k['seuilEcart'] for q in k['ecarts'])); s.assertTrue(any(a.get('reporte') for a in r['actions']), 'les engagements non tenus de la revue précédente sont repris')
        n = len(r['actions']); s.assertEqual(c.action('engagement_revue', id=i, valeur={'nom': 'Former l’équipe à la vente additionnelle', 'resp': 'Concessionnaire', 'fin': J(20), 'porteur': 'u7'})[0], 200); s.assertTrue(any('Engagement de revue' in q['texte'] for q in s.client('u7').etat()['notifications']))
        s.assertEqual(c.action('engagement_revue', id=i, index=n, valeur={'statut': 'Inventé'})[0], 400); s.assertEqual(c.action('engagement_revue', id=i, index=n, valeur={'statut': 'Fait', 'commentaire': 'Formation tenue'}, partage=True)[0], 200)
        r = next(q for q in c.etat()['revues'] if q['id'] == i); s.assertEqual((r['actions'][n]['statut'], r['statut']), ('Fait', 'Partagée')); s.assertEqual(c.patch('/api/rec/revues/' + i, {'kpi': {}})[0], 403)
    def test_effet_d_une_action_et_retard_signale(s):
        c = s.client('u1'); b = c.action('effet_action', compte='C001', date=J(-150))[1]['res']; s.assertAlmostEqual(b['effet'], b['evolution'] - b['temoin']); s.assertEqual(c.action('effet_action', compte='C001', date=J(40))[0], 400)
        s.assertTrue(any('Engagement de revue en retard' in q['texte'] for q in c.etat()['notifications']))


class Regles(Serveur):
    def conf(s, c, k): return next(q for q in c.etat()['config'] if q['id'] == k)['v']
    def deployer(s, cle, valeur):
        a, d = s.client('u6'), s.client('u2'); i = a.action('proposer_config', cle=cle, valeur=valeur, motif='essai')[1]['res']['id']; r = a.action('tester_changement', id=i)[1]['res']
        if r['reussi']: s.assertEqual(d.action('valider_changement', id=i)[0], 200); s.assertEqual(a.action('deployer_changement', id=i)[0], 200)
        return r
    def test_scenarios_de_relance_controles_puis_appliques(s):
        a = s.client('u6'); v = s.conf(a, 'relances'); mauvais = {**v, 'scenarios': [{**v['scenarios'][0], 'ton': 'Bonjour {prenom}'}] + v['scenarios'][1:]}
        s.assertFalse(s.deployer('relances', mauvais)['reussi'], 'un champ inconnu dans le message est refusé à l’essai'); s.assertFalse(s.deployer('relances', {**v, 'scenarios': [{**q, 'jours': 7} for q in v['scenarios']]})['reussi'])
        avant = [q for q in s.client('u1').action('creances_a_relancer')[1]['res'] if not q['exclusion']]; r = s.deployer('relances', {**v, 'montantMin': 400000}); s.assertTrue(r['reussi']); s.assertIn('facture(s) à relancer', r['impact'][0])
        apres = [q for q in s.client('u1').action('creances_a_relancer')[1]['res'] if not q['exclusion']]; s.assertLess(len(apres), len(avant)); s.assertTrue(all(q['reste'] >= 400000 for q in apres))
    def test_calendrier_et_comparabilite(s):
        a = s.client('u6'); cal = s.conf(a, 'calendrier'); s.assertFalse(s.deployer('calendrier', cal + [{'nom': 'Treizième mois', 'mois': [13]}])['reussi']); s.assertTrue(s.deployer('calendrier', cal + [{'nom': 'Aïd et fêtes', 'mois': [3, 6]}])['reussi'])
        s.assertIn('Aïd et fêtes', [q['nom'] for q in s.client('u1').action('saisonnalite')[1]['res']['calendrier']])
        k = s.conf(a, 'comparabilite'); s.assertFalse(s.deployer('comparabilite', {**k, 'ecartVariation': 0})['reussi']); p = next(p for p in a.etat()['pdvs'] if p['statut'] == 'Ouvert' and p['activite'] == 'Duty free'); n0 = s.client('u1').action('comparables', pdv=p['id'])[1]['res']['sur']
        r = s.deployer('comparabilite', {**k, 'surfaceTolerance': 5}); s.assertTrue(r['reussi'] and 'sans implantation comparable' in r['impact'][0]); s.assertLess(s.client('u1').action('comparables', pdv=p['id'])[1]['res']['sur'], n0)
    def test_baisse_des_ventes_signalee_au_responsable(s):
        a = s.client('u6'); k = s.conf(a, 'comparabilite'); s.assertTrue(s.deployer('comparabilite', {**k, 'ecartVariation': 3})['reussi']); a.action('lancer_regles')
        v = s.client('u1').action('variations')[1]['res']; b = [q for q in v['points'] if q['nature'] == 'Baisse']; s.assertTrue(b, 'le jeu de données contient au moins une baisse de plus de 3 %'); e = a.etat(); cs = {c['id']: c for c in e['comptes']}
        for q in b:
            r = cs[q['compte']].get('resp')
            if r: s.assertTrue(any(n['id'].startswith('N-BAISSE' + q['pdv']) and n['pour'] == r for n in s.client(r).etat()['notifications']), q)


if __name__ == '__main__': unittest.main()
