"""Version 3, lot relation : paramétrage maîtrisé, comptes, contacts, collaboration, portefeuille, messagerie."""
import os, sqlite3, unittest
from datetime import date, timedelta
from base import Serveur

J = lambda n: (date.today() + timedelta(days=n)).isoformat()


class Parametrage(Serveur):
    def test_circuit_complet_et_retour_arriere(s):
        a, d = s.client('u6'), s.client('u2'); v = next(c for c in a.etat()['config'] if c['id'] == 'risque')['v']
        st, r = a.action('proposer_config', cle='risque', valeur={**v, 'baisseCA': 12}, motif='Moins d’alertes'); s.assertEqual(st, 200); i = r['res']['id']
        s.assertEqual(next(c for c in a.etat()['config'] if c['id'] == 'risque')['v']['baisseCA'], v['baisseCA'], 'rien ne change avant le déploiement')
        s.assertEqual(d.action('valider_changement', id=i)[0], 400, 'pas de validation sans essai')
        st, r = a.action('tester_changement', id=i); s.assertTrue(r['res']['reussi']); s.assertTrue(r['res']['impact'])
        s.assertEqual(a.action('valider_changement', id=i)[0], 403, 'l’auteur ne valide pas son changement')
        s.assertEqual(a.action('deployer_changement', id=i)[0], 400)
        s.assertEqual(d.action('valider_changement', id=i, commentaire='ok')[0], 200); s.assertEqual(d.action('deployer_changement', id=i)[0], 403, 'le directeur ne déploie pas')
        s.assertEqual(a.action('deployer_changement', id=i)[0], 200); s.assertEqual(next(c for c in a.etat()['config'] if c['id'] == 'risque')['v']['baisseCA'], 12)
        s.assertEqual(a.action('annuler_changement', id=i, motif='Trop peu d’alertes')[0], 200); s.assertEqual(next(c for c in a.etat()['config'] if c['id'] == 'risque')['v']['baisseCA'], v['baisseCA'])
    def test_essai_en_echec_bloque(s):
        a = s.client('u6'); v = next(c for c in a.etat()['config'] if c['id'] == 'scoring')['v']
        i = a.action('proposer_config', cle='scoring', valeur={**v, 'seuilHaut': 10}, motif='essai')[1]['res']['id']; s.assertFalse(a.action('tester_changement', id=i)[1]['res']['reussi'])
        s.assertEqual(s.client('u2').action('valider_changement', id=i)[0], 400)
    def test_reserve_aux_administrateurs(s):
        s.assertEqual(s.client('u1').action('proposer_config', cle='risque', valeur={}, motif='x')[0], 403); s.assertEqual(s.client('x1').action('proposer_config', cle='risque', valeur={}, motif='x')[0], 403)
    def test_portail_ne_voit_que_les_listes_utiles(s):
        e = s.client('x1').etat(); s.assertEqual([c['id'] for c in e.get('config', [])], ['listes']); s.assertEqual(set(e['config'][0]['v']), {'categoriesDemande', 'themes'})
        for t in ('changements', 'automatismes', 'commentaires', 'risques', 'engagements', 'courriels', 'qualite'): s.assertFalse(e.get(t), t)


class Comptes(Serveur):
    def test_roles_dates(s):
        c = s.client('u1'); st, _ = c.patch('/api/rec/comptes/C005', {'rolesDates': [{'role': 'Concessionnaire', 'debut': J(-100), 'fin': ''}, {'role': 'Payeur', 'debut': J(-100), 'fin': J(-1)}, {'role': 'Partenaire', 'debut': J(10), 'fin': ''}]}); s.assertEqual(st, 200)
        s.assertEqual(next(x for x in c.etat()['comptes'] if x['id'] == 'C005')['roles'], ['Concessionnaire'])
        s.assertEqual(c.patch('/api/rec/comptes/C005', {'rolesDates': [{'role': 'Inconnu'}]})[0], 400); s.assertEqual(c.patch('/api/rec/comptes/C005', {'rolesDates': [{'role': 'Payeur', 'debut': J(5), 'fin': J(1)}]})[0], 400)
    def test_evolutions_tracees_et_non_modifiables(s):
        c = s.client('u1'); s.assertEqual(c.patch('/api/rec/comptes/C006', {'nom': 'Nouvelle Raison Sociale', '_motif': 'Rachat'})[0], 200)
        x = next(x for x in c.etat()['comptes'] if x['id'] == 'C006'); s.assertEqual(x['evolutions'][-1]['champ'], 'Dénomination'); s.assertEqual(x['evolutions'][-1]['motif'], 'Rachat'); s.assertTrue(x['anciensNoms']); s.assertNotIn('_motif', x)
        s.assertEqual(c.patch('/api/rec/comptes/C006', {'evolutions': []})[0], 403)
    def test_boucle_de_hierarchie_refusee(s):
        c = s.client('u1'); s.assertEqual(c.patch('/api/rec/comptes/C015', {'parent': 'C003'})[0], 400); s.assertEqual(c.patch('/api/rec/comptes/C007', {'parent': 'C007'})[0], 400)
    def test_classification_hors_referentiel(s):
        c = s.client('u1'); s.assertEqual(c.patch('/api/rec/comptes/C007', {'classes': {'importances': ['Clé']}})[0], 200); s.assertEqual(c.patch('/api/rec/comptes/C007', {'classes': {'importances': ['Inventé']}})[0], 400)
    def test_champ_supplementaire_controle(s):
        c = s.client('u1'); s.assertEqual(c.patch('/api/rec/comptes/C007', {'perso': {'segmentVoyageur': 'Affaires'}})[0], 200); s.assertEqual(c.patch('/api/rec/comptes/C007', {'perso': {'segmentVoyageur': 'Lune'}})[0], 400)
    def test_transfert_de_portefeuille(s):
        d = s.client('u2'); e = d.etat(); ids = [c['id'] for c in e['comptes'] if c.get('resp') == 'u7'][:2]; s.assertTrue(ids)
        avant = sum(1 for a in e['activites'] if a.get('compte') in ids and a['statut'] == 'Prévu' and a.get('resp') == 'u7')
        s.assertEqual(s.client('u1').action('transferer_portefeuille', vers='u1', comptes=ids, motif='x')[0], 403)
        st, r = d.action('transferer_portefeuille', vers='u1', comptes=ids, motif='Congé long'); s.assertEqual(st, 200); s.assertEqual(r['res']['comptes'], len(ids)); s.assertEqual(r['res']['activites'], avant)
        x = next(c for c in d.etat()['comptes'] if c['id'] == ids[0]); s.assertEqual(x['resp'], 'u1'); s.assertIn('Congé long', x['evolutions'][-1]['motif'])
    def test_affectation_par_regles(s):
        d = s.client('u2'); pl = d.action('appliquer_affectation', objet='comptes', simuler=True)[1]['res']['plan']
        for p in pl: s.assertNotEqual(p['actuel'], p['prevu'])
        s.assertEqual(d.action('appliquer_affectation', objet='comptes')[1]['res']['modifies'], len(pl)); s.assertEqual(d.action('appliquer_affectation', objet='comptes', simuler=True)[1]['res']['plan'], [])
    def test_comptes_strategiques(s):
        l = s.client('u2').action('comptes_strategiques')[1]['res']; s.assertTrue(any(q['propose'] for q in l)); s.assertTrue(all(len(q['motifs']) >= 2 for q in l if q['propose']))


class Contacts(Serveur):
    def test_rattachements_multiples(s):
        c = s.client('u1'); p = next(p for p in c.etat()['contacts'] if p['compte'] == 'C003')
        s.assertEqual(c.patch('/api/rec/contacts/' + p['id'], {'rattachements': [{'compte': 'C005', 'fonction': 'Conseil', 'roles': ['Facturation'], 'debut': J(-10), 'fin': ''}]})[0], 200)
        s.assertEqual(c.patch('/api/rec/contacts/' + p['id'], {'rattachements': [{'compte': 'C003'}]})[0], 400); s.assertEqual(c.patch('/api/rec/contacts/' + p['id'], {'rattachements': [{'compte': 'ZZZ'}]})[0], 400)
    def test_doublons_et_fusion(s):
        c = s.client('u1'); p = next(p for p in c.etat()['contacts'] if p['compte'] == 'C004'); st, r = c.post('/api/rec/contacts', {'nom': 'Copie', 'compte': 'C006', 'email': p['email'].upper(), 'tel': ''}); s.assertEqual(st, 200); autre = r['res']['id']
        paires = c.action('doublons_contacts')[1]['res']; s.assertTrue(any({x['a'], x['b']} == {p['id'], autre} and 'email' in x['criteres'] for x in paires))
        s.assertEqual(c.action('fusionner_contacts', a=p['id'], b=autre)[0], 200); e = c.etat()['contacts']
        s.assertEqual(next(x for x in e if x['id'] == autre)['statut'], 'Fusionné'); s.assertIn('C006', [r['compte'] for r in next(x for x in e if x['id'] == p['id'])['rattachements']])
        s.assertFalse([x for x in c.action('doublons_contacts')[1]['res'] if autre in (x['a'], x['b'])])


class Qualite(Serveur):
    def test_registre_ouvre_puis_corrige(s):
        c = s.client('u1'); q = next(x for x in c.etat()['qualite'] if x['regle'] == 'Champ manquant' and x['type'] == 'comptes' and x['champ'] == 'adresse'); s.assertEqual(q['statut'], 'Ouvert')
        s.assertEqual(c.patch('/api/rec/comptes/' + q['rid'], {'adresse': '1, rue de l’Aéroport'})[0], 200); s.assertEqual(c.action('controler_donnees')[0], 200)
        s.assertEqual(next(x for x in c.etat()['qualite'] if x['id'] == q['id'])['statut'], 'Corrigé')
    def test_ecarter_demande_un_motif(s):
        c = s.client('u1'); q = next(x for x in c.etat()['qualite'] if x['statut'] == 'Ouvert'); s.assertEqual(c.action('traiter_defaut', id=q['id'], statut='Ignoré')[0], 400)
        s.assertEqual(c.action('traiter_defaut', id=q['id'], statut='Ignoré', motif='Partenaire institutionnel')[0], 200); c.action('controler_donnees'); s.assertEqual(next(x for x in c.etat()['qualite'] if x['id'] == q['id'])['statut'], 'Ignoré')


class Collaboration(Serveur):
    def test_commentaire_et_citation(s):
        c = s.client('u1'); st, _ = c.action('commenter', type='comptes', rid='C001', texte='@Rachid peux-tu valider la remise ?', nature='Question'); s.assertEqual(st, 200)
        s.assertTrue(any('vous cite' in n['texte'] for n in s.client('u2').etat()['notifications'])); s.assertEqual(s.client('x2').action('commenter', type='comptes', rid='C001', texte='x')[0], 403)
        s.assertEqual(c.action('commenter', type='users', rid='u1', texte='x')[0], 400)
    def test_commentaire_invisible_sans_droit_sur_l_objet(s):
        o = s.client('u1').etat()['opps'][0]; s.client('u1').action('commenter', type='opps', rid=o['id'], texte='Point confidentiel')
        s.assertTrue(any(k['rid'] == o['id'] for k in s.client('u2').etat()['commentaires']))
    def test_dependance_entre_taches(s):
        c = s.client('u1'); a = c.post('/api/rec/activites', {'type': 'Tâche', 'objet': 'Préparer', 'date': J(2) + 'T10:00', 'statut': 'Prévu'})[1]['res']['id']; b = c.post('/api/rec/activites', {'type': 'Tâche', 'objet': 'Signer', 'date': J(3) + 'T10:00', 'statut': 'Prévu', 'dependDe': [a], 'intervenants': ['u3']})[1]['res']['id']
        s.assertEqual(c.patch('/api/rec/activites/' + b, {'statut': 'Fait'})[0], 400); s.assertEqual(c.patch('/api/rec/activites/' + a, {'dependDe': [b]})[0], 400)
        s.assertEqual(c.patch('/api/rec/activites/' + a, {'statut': 'Fait'})[0], 200); s.assertEqual(c.patch('/api/rec/activites/' + b, {'statut': 'Fait'})[0], 200)
        s.assertEqual(s.client('u3').action('contribuer', id=b, texte='Pièces réunies')[0], 200); s.assertEqual(s.client('u4').action('contribuer', id=b, texte='x')[0], 403)
    def test_report_avec_motif_et_versions(s):
        c = s.client('u1'); a = c.post('/api/rec/activites', {'type': 'Visite', 'objet': 'Visite', 'date': J(2) + 'T10:00', 'statut': 'Prévu', 'compteRendu': 'v1'})[1]['res']['id']
        s.assertEqual(c.action('reporter_activite', id=a, date=J(5) + 'T10:00', motif='Envie')[0], 400); s.assertEqual(c.action('reporter_activite', id=a, date=J(5) + 'T10:00', motif='Dossier incomplet')[0], 200)
        c.patch('/api/rec/activites/' + a, {'compteRendu': 'v2'}); x = next(q for q in c.etat()['activites'] if q['id'] == a); s.assertEqual(x['reports'][0]['motif'], 'Dossier incomplet'); s.assertEqual(x['versions'][0]['compteRendu'], 'v1')
        s.assertEqual(c.patch('/api/rec/activites/' + a, {'versions': []})[0], 403)
    def test_agenda_ics_et_disponibilites(s):
        c = s.client('u1'); st, b = c.get('/api/ics'); s.assertEqual(st, 200); s.assertIn(b'BEGIN:VCALENDAR', b); s.assertEqual(s.client('x1').get('/api/ics')[0], 403)
        l = c.action('disponibilites', users=['u1', 'u2'], duree=60)[1]['res']; s.assertTrue(l and l[0]['creneaux'])
    def test_versions_de_plan(s):
        c = s.client('u1'); p = c.etat()['plans'][0]; s.assertEqual(c.patch('/api/rec/plans/' + p['id'], {'objectif': 'Nouvel objectif', '_motif': 'Recadrage'})[0], 200)
        x = next(q for q in c.etat()['plans'] if q['id'] == p['id']); s.assertEqual(x['versions'][-1]['objectif'], p['objectif']); s.assertEqual(x['versions'][-1]['motif'], 'Recadrage'); s.assertNotIn('_motif', x)


class Engagement(Serveur):
    def test_releves_et_registre_des_risques(s):
        c = s.client('u1'); e = c.etat(); s.assertTrue(len({q['mois'] for q in e['engagements']}) >= 6); r = e['risques'][0]; s.assertEqual(r['statut'], 'Détecté'); s.assertTrue(r['signaux'] and r['evolution'])
        s.assertEqual(c.action('traiter_risque', id=r['id'], statut='En analyse')[0], 400); s.assertEqual(c.action('traiter_risque', id=r['id'], statut='En analyse', commentaire='Appel prévu')[0], 200)
        s.assertEqual(c.action('traiter_risque', id=r['id'], statut='Plan engagé', commentaire='x')[0], 400)
        n = len(c.etat()['risques']); c.action('evaluer_risques'); s.assertEqual(len(c.etat()['risques']), n, 'un risque déjà suivi n’est pas rouvert')
    def test_bilan_de_plan(s):
        c = s.client('u1'); p = c.etat()['plans'][0]; st, r = c.action('bilan_action', id=p['id']); s.assertEqual(st, 200); b = r['res']; s.assertAlmostEqual(b['effet'], b['evolution'] - b['temoin']); s.assertTrue(b['temoins'] > 0)
        s.assertEqual(c.action('bilan_action', id=p['id'], conclure=True, conclusion='Effet net positif', suite='Poursuivre')[0], 200); s.assertEqual(next(q for q in c.etat()['plans'] if q['id'] == p['id'])['bilans'][0]['suite'], 'Poursuivre')


class Messagerie(Serveur):
    def test_releve_rattachement_et_transformation(s):
        c = s.client('u1'); e = c.etat()['courriels']; s.assertEqual({m['statut'] for m in e}, {'Rattaché', 'À rattacher'})
        st, r = c.action('relever_messagerie'); s.assertEqual(r['res']['recus'], 3); s.assertEqual(c.action('relever_messagerie')[1]['res']['recus'], 2); s.assertEqual(c.action('relever_messagerie')[1]['res']['recus'], 0)
        inc = next(m for m in c.etat()['courriels'] if m['id'] == 'ML-003'); s.assertEqual(c.action('transformer_courriel', id=inc['id'], en='activite')[0], 400)
        st, r = c.action('transformer_courriel', id=inc['id'], en='lead', societe='Atlas Saveurs', aeroport='TNG'); s.assertEqual(st, 200); l = next(x for x in c.etat()['leads'] if '#/leads/' + x['id'] == r['res']['lien']); s.assertEqual(l['resp'], 'u7', 'affecté par la règle de l’aéroport')
        s.assertEqual(c.action('transformer_courriel', id=inc['id'], en='lead')[0], 400)
        m = next(x for x in c.etat()['courriels'] if x['statut'] == 'Rattaché'); st, r = c.action('transformer_courriel', id=m['id'], en='reclamation', categorie='Facturation'); s.assertEqual(st, 200)
        q = next(x for x in c.etat()['reclamations'] if '#/reclamations/' + x['id'] == r['res']['lien']); s.assertEqual((q['canal'], q['resp']), ('E-mail', 'u3'))
        s.assertEqual(c.action('repondre_courriel', id=m['id'], texte='Bien reçu')[0], 200)
    def test_delais_selon_la_matrice(s):
        c = s.client('u1'); p = next(p for p in c.etat()['pdvs'] if p['aeroport'] == 'CMN'); c.action('deposer_reclamation', objet='Facture', categorie='Facturation', priorite='Haute', pdv=p['id'])
        s.assertEqual(next(r for r in c.etat()['reclamations'] if r['objet'] == 'Facture')['delais'], [2, 24])


class Automatismes(Serveur):
    def test_regle_sur_changement_de_statut(s):
        a = s.client('u6'); st, r = a.action('enregistrer_automatisme', nom='Lead qualifié', objet='leads', quand='statut', champ='statut', vers='Qualifié', action='notification', dest='role:directeur', texte='Lead qualifié : {societe}'); s.assertEqual(st, 200)
        c = s.client('u1'); l = next(x for x in c.etat()['leads'] if x['statut'] == 'Nouveau'); c.patch('/api/rec/leads/' + l['id'], {'statut': 'Qualifié'})
        s.assertTrue(any(n['texte'] == 'Lead qualifié : ' + l['societe'] for n in s.client('u2').etat()['notifications'])); s.assertEqual(next(x for x in a.etat()['automatismes'] if x['id'] == r['res']['id'])['declenchements'], 1)
        a.action('basculer_automatisme', id=r['res']['id'], actif=False); l2 = next(x for x in c.etat()['leads'] if x['statut'] == 'Nouveau'); c.patch('/api/rec/leads/' + l2['id'], {'statut': 'Qualifié'})
        s.assertEqual(next(x for x in a.etat()['automatismes'] if x['id'] == r['res']['id'])['declenchements'], 1)
    def test_regle_refusee_si_incoherente(s):
        a = s.client('u6'); s.assertEqual(a.action('enregistrer_automatisme', nom='x', objet='users', quand='statut', action='notification', texte='x')[0], 400); s.assertEqual(a.action('enregistrer_automatisme', nom='x', objet='leads', quand='echeance', champ='inconnu', action='notification', texte='x')[0], 400)
        s.assertEqual(s.client('u1').action('enregistrer_automatisme', nom='x', objet='leads', quand='creation', action='notification', texte='x')[0], 403)
    def test_regle_semee_a_la_creation(s):
        c = s.client('u1'); c.action('deposer_reclamation', objet='Panne électrique', categorie='Exploitation', priorite='Haute', compte='C001'); s.assertTrue(any(n['texte'].startswith('Demande prioritaire') for n in s.client('u2').etat()['notifications']))


class Securite(Serveur):
    def test_journal_scelle_et_alteration_detectee(s):
        a = s.client('u6'); a.patch('/api/rec/comptes/C008', {'ville': 'Rabat'}); r = a.action('integrite_journal')[1]['res']; s.assertTrue(r['intact']); s.assertGreater(r['lignes'], 5)
        b = sqlite3.connect(os.path.join(s.dossier, 'crm.db')); b.execute("UPDATE audit SET detail='{}' WHERE id=(SELECT MAX(id)-1 FROM audit)"); b.commit(); b.close()
        r = a.action('integrite_journal')[1]['res']; s.assertFalse(r['intact']); s.assertTrue(r['rupture']['id'])
    def test_conservation_a_blanc_par_defaut(s):
        a = s.client('u6'); r = a.action('appliquer_conservation')[1]['res']; s.assertTrue(all('ids' not in q for q in r)); s.assertEqual(s.client('u2').action('appliquer_conservation')[0], 200, 'le directeur lit l’administration : il voit ce qui serait purgé'); s.assertEqual(s.client('u2').action('appliquer_conservation', simuler=False)[0], 403, 'mais il ne purge pas'); s.assertEqual(s.client('u1').action('appliquer_conservation')[0], 403)
    def test_preferences_et_vues(s):
        c = s.client('u1'); s.assertEqual(c.action('preferences', canaux={'alerte': ['email']})[0], 400); s.assertEqual(c.action('preferences', canaux={'info': []}, discret=True, frequence='quotidienne')[0], 200)
        s.assertEqual(c.action('consulter', type='comptes', id='C001')[0], 200); p = next(x for x in c.etat()['prefs'] if x['user'] == 'u1'); s.assertEqual(p['recents'][0]['nom'], next(x for x in c.etat()['comptes'] if x['id'] == 'C001')['nom']); s.assertEqual(p['frequence'], 'quotidienne')
        s.assertFalse([x for x in s.client('u2').etat().get('prefs', []) if x['user'] == 'u1'], 'les préférences sont personnelles')
        i = c.action('enregistrer_vue', liste='comptes', nom='Mes stratégiques', etat={'q': ''}, partage=True)[1]['res']['id']; s.assertTrue(any(v['id'] == i for v in s.client('u2').etat()['vues'])); s.assertEqual(s.client('u2').action('supprimer_vue', id=i)[0], 403)
        s.assertEqual(s.client('x1').action('consulter', type='comptes', id='C001')[0], 403)


class DoublonsComptes(Serveur):
    def test_le_compte_erp_est_propose_a_conserver(s):
        d = s.client('u2'); c = next(q for q in d.etat()['comptes'] if q['id'] == 'C010'); s.assertTrue(c.get('numeroERP')); n = d.post('/api/rec/comptes', {'nom': c['nom'], 'secteur': c['secteur'], 'statut': 'Prospect'})[1]['res']['id']
        p = next(q for q in d.action('doublons_comptes')[1]['res'] if {q['a'], q['b']} == {'C010', n}); s.assertEqual((p['a'], p['b'], p['bloque']), ('C010', n, False)); s.assertEqual(d.action('fusionner', garder=p['b'], absorber=p['a'])[0], 400, 'on ne fait pas disparaître un compte de l’ERP')
        s.assertEqual(d.action('fusionner', garder=p['a'], absorber=p['b'])[0], 200); s.assertFalse(d.action('doublons_comptes')[1]['res'])


if __name__ == '__main__': unittest.main()
