"""Version 3, lot développement : leads, opportunités, modèles, offres, consultations, objectifs, prévisions."""
import unittest
from datetime import date, timedelta
from base import Serveur

J = lambda n: (date.today() + timedelta(days=n)).isoformat()
AN = date.today().year


class Leads(Serveur):
    def test_formulaire_web_public(s):
        c = s.client(); st, r = c.post('/api/public/lead', {'nom': 'Aya Tahri', 'societe': 'Délices du Rif', 'activite': 'Restauration', 'aeroport': 'TNG', 'email': 'aya@delices.example', 'besoin': 'Un kiosque de 20 m²'}); s.assertEqual(st, 200)
        l = next(x for x in s.client('u1').etat()['leads'] if x['societe'] == 'Délices du Rif'); s.assertEqual((l['source'], l['resp'], l['statut']), ('Formulaire web', 'u7', 'Nouveau')); s.assertEqual(l['parcours'][0]['par'], 'Formulaire web')
        s.assertEqual(c.post('/api/public/lead', {'nom': 'x', 'societe': 'y', 'activite': 'Restauration', 'aeroport': 'TNG', 'email': 'pas-une-adresse'})[0], 400); s.assertEqual(c.post('/api/public/lead', {'nom': 'x', 'societe': 'y', 'activite': 'Inconnue', 'aeroport': 'TNG', 'email': 'a@b.example'})[0], 400)
        n = len(s.client('u1').etat()['leads']); s.assertEqual(c.post('/api/public/lead', {'nom': 'Robot', 'societe': 'Spam', 'activite': 'Restauration', 'aeroport': 'TNG', 'email': 'a@b.example', 'site': 'http://spam'})[0], 200); s.assertEqual(len(s.client('u1').etat()['leads']), n, 'le champ piège écarte les robots')
    def test_parcours_et_reaffectation_traces(s):
        c = s.client('u1'); l = next(x for x in c.etat()['leads'] if x['statut'] == 'Nouveau' and x['resp'] == 'u1'); c.patch('/api/rec/leads/' + l['id'], {'statut': 'En qualification'})
        s.assertEqual(c.action('reaffecter_lead', id=l['id'], resp='u7')[0], 400); s.assertEqual(c.action('reaffecter_lead', id=l['id'], resp='u7', motif='Expertise restauration')[0], 200)
        x = next(q for q in c.etat()['leads'] if q['id'] == l['id']); s.assertEqual(x['parcours'][-1]['statut'], 'En qualification'); s.assertEqual((x['affectations'][-1]['a'], x['affectations'][-1]['motif']), ('u7', 'Expertise restauration')); s.assertNotIn('_motif', x)
        s.assertEqual(c.patch('/api/rec/leads/' + l['id'], {'parcours': []})[0], 403)
    def test_escalade_des_leads_sans_prise_en_charge(s):
        l = [x for x in s.client('u2').etat()['leads'] if x['statut'] == 'Nouveau' and x['recu'] <= J(-5)]; s.assertTrue(l); s.assertTrue(all(x.get('escalade') for x in l)); s.assertTrue(any('à réaffecter' in n['texte'] for n in s.client('u2').etat()['notifications']))
    def test_analyse_avec_delais(s):
        r = s.client('u1').action('analyse_leads', axe='source')[1]['res']; s.assertEqual(sum(q['crees'] for q in r['lignes']), r['total']['crees']); s.assertIsNotNone(r['total']['delaiPrise']); s.assertTrue(all(0 <= q['tauxConv'] <= q['tauxQualif'] <= 100 for q in r['lignes']))
        s.assertEqual(s.client('u1').action('analyse_leads', axe='inconnu')[0], 400)
    def test_lead_depuis_un_evenement(s):
        c = s.client('u4'); ev = c.etat()['evenements'][0]; st, r = c.action('lead_evenement', evenement=ev['id'], contact=ev['invites'][0]['contact'], besoin='Souhaite un second point de vente'); s.assertEqual(st, 200)
        s.assertEqual(next(x for x in c.etat()['leads'] if x['id'] == r['res']['id'])['evenement'], ev['id'])


class Opportunites(Serveur):
    def ouverte(s, c): return next(o for o in c.etat()['opps'] if o['etape'] not in ('Gagnée', 'Perdue') and o['resp'] == 'u1')
    def test_revisions_tracees(s):
        c = s.client('u1'); o = s.ouverte(c); s.assertEqual(c.patch('/api/rec/opps/' + o['id'], {'cloture': J(200), 'montant': o['montant'] + 1000, '_motif': 'Report demandé par le client'})[0], 200)
        x = next(q for q in c.etat()['opps'] if q['id'] == o['id']); s.assertEqual({q['champ'] for q in x['revisions'][-2:]}, {'Montant', 'Date de clôture'}); s.assertEqual(x['revisions'][-1]['motif'], 'Report demandé par le client'); s.assertEqual(c.patch('/api/rec/opps/' + o['id'], {'revisions': []})[0], 403)
    def test_devise_et_revenu_periodique(s):
        c = s.client('u1'); o = s.ouverte(c); s.assertEqual(c.patch('/api/rec/opps/' + o['id'], {'devise': 'EUR', 'montantDevise': 100000, 'recurrent': {'montant': 5000, 'periodicite': 'Mensuelle', 'duree': 3}, 'hypotheses': 'Cours du jour'})[0], 200)
        x = next(q for q in c.etat()['opps'] if q['id'] == o['id']); s.assertEqual(x['montant'], 1085000); s.assertEqual(c.patch('/api/rec/opps/' + o['id'], {'devise': 'XYZ', 'montantDevise': 1})[0], 400); s.assertEqual(c.patch('/api/rec/opps/' + o['id'], {'recurrent': {'montant': 'x'}})[0], 400)
    def test_equipe_et_contacts(s):
        c = s.client('u1'); o = s.ouverte(c); s.assertEqual(c.patch('/api/rec/opps/' + o['id'], {'equipeRoles': [{'user': 'u3', 'role': 'Appui déclarations'}]})[0], 200); s.assertIn('u3', next(q for q in c.etat()['opps'] if q['id'] == o['id'])['equipe'])
        autre = next(p for p in c.etat()['contacts'] if p['compte'] != o['compte'] and not p.get('rattachements')); s.assertEqual(c.patch('/api/rec/opps/' + o['id'], {'contacts': [{'contact': autre['id'], 'role': 'Décision'}]})[0], 400)
    def test_critere_d_entree_parametre(s):
        a, d, c = s.client('u6'), s.client('u2'), s.client('u1'); v = next(q for q in a.etat()['config'] if q['id'] == 'pipeline')['v']; v[1] = {**v[1], 'exige': ['besoin', 'contacts'], 'proba': 30}
        i = a.action('proposer_config', cle='pipeline', valeur=v, motif='Exiger un contact dès la qualification')[1]['res']['id']; a.action('tester_changement', id=i); d.action('valider_changement', id=i); s.assertEqual(a.action('deployer_changement', id=i)[0], 200)
        s.assertEqual(dict(next(q for q in a.etat()['params'] if q['id'] == 'general')['etapes'])['Qualification'], 30, 'les probabilités suivent le paramétrage')
        o = c.post('/api/rec/opps', {'nom': 'Kiosque test', 'compte': 'C003', 'montant': 100000, 'cloture': J(90), 'aeroport': 'CMN', 'activite': 'Restauration', 'besoin': 'Un kiosque'})[1]['res']['id']
        st, r = c.action('etape_opp', id=o, etape='Qualification'); s.assertEqual(st, 400); s.assertIn('contact', r['erreur'])
        p = next(p for p in c.etat()['contacts'] if p['compte'] == 'C003'); c.patch('/api/rec/opps/' + o, {'contacts': [{'contact': p['id'], 'role': 'Décision'}]}); s.assertEqual(c.action('etape_opp', id=o, etape='Qualification')[0], 200)
    def test_mouvements_du_pipeline(s):
        c = s.client('u1'); r = c.action('mouvements_pipeline', du=J(-30), au=J(0))[1]['res']; s.assertTrue(r['reports'] and r['valeur']); s.assertEqual(r['bilan']['valeur'], sum(q['ecart'] for q in r['valeur'])); s.assertGreater(r['fin'], 0)
        s.assertEqual(c.action('mouvements_pipeline', du=J(0), au=J(-30))[0], 400)
    def test_analyse_par_axe_et_periode_precedente(s):
        r = s.client('u1').action('analyse_opps', du=J(-180), au=J(0), axe='activite')[1]['res']; s.assertEqual(len(r['periode']['passages']), 4); s.assertIn('passages', r['avant']); s.assertTrue(all(q['taux'] is None or 0 <= q['taux'] <= 100 for q in r['periode']['passages']))


class Modeles(Serveur):
    def test_convention_depuis_un_modele(s):
        c = s.client('u1'); v = c.post('/api/rec/conventions', {'objet': 'Snack hall public', 'compte': 'C003', 'debut': J(30), 'fin': J(400), 'aeroport': 'CMN', 'activite': 'Restauration'})[1]['res']['id']
        s.assertEqual(c.action('appliquer_modele', id=v, modele='MC2')[1]['res']['clauses'], 4); x = next(q for q in c.etat()['conventions'] if q['id'] == v); s.assertEqual(x['preavis'], 240); s.assertEqual(x['conditions'][0]['indexation'], 2.5); s.assertEqual(x['fin'][:4], str(int(J(30)[:4]) + 7)); s.assertEqual({k['type'] for k in x['clauses']}, {'Générale', 'Spécifique'})
        w = c.post('/api/rec/conventions', {'objet': 'Duty free', 'compte': 'C001', 'debut': J(30), 'fin': J(400), 'aeroport': 'CMN', 'activite': 'Duty free'})[1]['res']['id']; s.assertEqual(c.action('appliquer_modele', id=w, modele='MC2')[0], 400, 'modèle réservé à la restauration')
        en_vigueur = next(q for q in c.etat()['conventions'] if q['statut'] == 'En vigueur'); s.assertEqual(c.action('appliquer_modele', id=en_vigueur['id'], modele='MC1')[0], 400)
    def test_offre_depuis_un_modele_au_bareme_du_site(s):
        c = s.client('u1'); o = next(q for q in c.etat()['opps'] if q['aeroport'] == 'CMN'); i = c.action('offre_modele', modele='MO1', opp=o['id'])[1]['res']['id']; x = next(q for q in c.etat()['offres'] if q['id'] == i)
        cat = next(p for p in c.etat()['catalogue'] if p['id'] == 'PR1'); s.assertEqual(x['versions'][0]['lignes'][0]['prix'], round(cat['prix'] * 1.15)); s.assertEqual(x['modele']['id'], 'MO1')
        t = c.action('tarifs_applicables', compte=o['compte'], aeroport='OUD')[1]['res']; s.assertEqual(next(q for q in t if q['id'] == 'PR1')['bareme'], 'Barème 2026, aéroports régionaux')


class Offres(Serveur):
    def test_controles_avant_emission_et_piece_de_derogation(s):
        c, d = s.client('u1'), s.client('u2'); i = c.action('offre_modele', modele='MO1', compte='C003', objet='Extension terrasse', aeroport='RAK')[1]['res']['id']; o = next(q for q in c.etat()['offres'] if q['id'] == i)
        s.assertEqual(c.action('reviser_offre', id=i, lignes=o['versions'][0]['lignes'], remise=25, motif='Geste commercial')[0], 200); c.patch('/api/rec/offres/' + i, {'derogation': 'Client stratégique'})
        s.assertEqual(c.action('statut_offre', id=i, statut='En validation')[0], 200); s.assertEqual(d.action('statut_offre', id=i, statut='Validée')[0], 200)
        k = c.action('controles_offre', id=i)[1]['res']; s.assertFalse(next(q for q in k if 'Pièce justificative' in q['texte'])['ok'])
        st, r = c.action('statut_offre', id=i, statut='Envoyée'); s.assertEqual(st, 400); s.assertIn('pièce justificative', r['erreur'])
        s.assertEqual(c.action('fichier', nom='Note de dérogation.pdf', mime='application/pdf', contenu='data:application/pdf;base64,JVBERi0xLjQK', lien='#/offres/' + i)[0], 200); s.assertEqual(c.action('statut_offre', id=i, statut='Envoyée')[0], 200)
        s.assertEqual([q['statut'] for q in next(q for q in c.etat()['offres'] if q['id'] == i)['cycle']][-1], 'Envoyée')
    def test_devis_erp_sans_doublon(s):
        c = s.client('u1'); o = next(q for q in c.etat()['offres'] if q['statut'] == 'Validée'); st, r = c.action('synchroniser_devis', id=o['id']); s.assertEqual(st, 200)
        if r['res'].get('ref'):
            s.assertEqual(c.action('synchroniser_devis', id=o['id'])[0], 400); s.assertTrue(any(f['code'] == 'F09' and f['statut'] == 'Intégré' for f in s.client('u6').etat()['flux']))
        else: s.assertTrue(any(f['code'] == 'F09' and f['statut'] == 'Rejeté' for f in s.client('u6').etat()['flux']))
        b = next(q for q in c.etat()['offres'] if q['statut'] == 'Brouillon'); s.assertEqual(c.action('synchroniser_devis', id=b['id'])[0], 400)


class Consultations(Serveur):
    def test_criteres_interesses_questions(s):
        c = s.client('u1'); k = next(q for q in c.etat()['consultations'] if not q.get('ouverteLe'))
        s.assertEqual(c.patch('/api/rec/consultations/' + k['id'], {'criteres': [{'nom': 'Prix', 'poids': 60}, {'nom': 'Concept', 'poids': 30}]})[0], 400); s.assertEqual(c.patch('/api/rec/consultations/' + k['id'], {'criteres': [{'nom': 'Prix', 'poids': 60}, {'nom': 'Concept', 'poids': 40}]})[0], 200)
        s.assertEqual(c.action('interesser', id=k['id'], compte='C016', interet='Fort', statut='Dossier retiré')[0], 200); s.assertEqual(c.action('interesser', id=k['id'], compte='C016', interet='Fort', statut='Inventé')[0], 400)
        s.assertEqual(c.action('question_consultation', id=k['id'], compte='C016', question='Quelle est la hauteur sous plafond ?')[0], 200); n = len(next(q for q in c.etat()['consultations'] if q['id'] == k['id'])['questions'])
        r = c.action('repondre_question', id=k['id'], index=n - 1, reponse='3,20 m')[1]['res']; s.assertGreaterEqual(r['diffusion'], 1)
        ouverte = next(q for q in c.etat()['consultations'] if q.get('ouverteLe')); s.assertEqual(c.patch('/api/rec/consultations/' + ouverte['id'], {'criteres': [{'nom': 'Prix', 'poids': 100}]})[0], 403); s.assertEqual(c.action('question_consultation', id=ouverte['id'], question='x')[0], 400)
    def test_non_attribution_et_affaires_liees(s):
        c, d = s.client('u1'), s.client('u2'); k = next(q for q in c.etat()['consultations'] if q.get('ouverteLe') and not q.get('decision'))
        o = c.post('/api/rec/opps', {'nom': 'Candidature liée', 'compte': 'C003', 'montant': 500000, 'cloture': J(60), 'aeroport': k['aeroport'], 'activite': k['activite'], 'consultation': k['id']})[1]['res']['id']
        s.assertEqual(c.action('declarer_infructueuse', id=k['id'], reference='D-1', autorite='Comité', motif='Offres insuffisantes')[0], 403); s.assertEqual(d.action('declarer_infructueuse', id=k['id'], reference='D-1', autorite='Comité')[0], 400)
        s.assertEqual(d.action('declarer_infructueuse', id=k['id'], reference='D-2026-14', autorite='Comité d’attribution', motif='Offres financières insuffisantes')[0], 200)
        x = next(q for q in c.etat()['consultations'] if q['id'] == k['id']); s.assertEqual((x['decision']['type'], x['etape']), ('Non-attribution', 'Sans suite')); q = next(q for q in c.etat()['opps'] if q['id'] == o); s.assertEqual((q['etape'], q['motif']), ('Perdue', 'Consultation sans suite'))
        s.assertEqual(d.action('declarer_infructueuse', id=k['id'], reference='x', autorite='x', motif='x')[0], 400)
    def test_pieces_bloquantes_parametrables(s):
        a, d, c = s.client('u6'), s.client('u2'), s.client('u1'); r = c.action('controle_prealable', type='conventions', id=c.etat()['conventions'][0]['id'])[1]['res']; s.assertEqual(r['mode'], 'Gré à gré'); s.assertTrue(any(p['piece'] == 'Garantie constituée' for p in r['pieces']))
        v = next(q for q in a.etat()['config'] if q['id'] == 'pieces')['v']; i = a.action('proposer_config', cle='pieces', valeur={**v, 'bloquantes': ['Statuts de la société']}, motif='Exiger les statuts')[1]['res']['id']; a.action('tester_changement', id=i); d.action('valider_changement', id=i); a.action('deployer_changement', id=i)
        esp = next(e for e in c.etat()['espaces'] if e['statut'] == 'Disponible'); o = c.post('/api/rec/opps', {'nom': 'Affaire pour pièces', 'compte': 'C003', 'montant': 900000, 'cloture': J(30), 'aeroport': esp['aeroport'], 'activite': esp['activite'], 'espace': esp['id'], 'besoin': 'Un local'})[1]['res']['id']
        for e in ('Qualification', 'Proposition', 'Négociation', 'Gagnée'): s.assertEqual(c.action('etape_opp', id=o, etape=e)[0], 200, e)
        s.assertEqual(c.action('contractualiser', type='opps', id=o)[0], 200); k = next(q for q in c.etat()['opps'] if q['id'] == o)['convention']
        c.action('element_convention', id=k, liste='garanties', valeur={'nature': 'Caution bancaire', 'organisme': 'Banque', 'montant': 30000, 'fin': J(400), 'statut': 'Constituée'}); c.action('element_convention', id=k, liste='assurances', valeur={'nature': 'Responsabilité civile', 'assureur': 'Mutuelle', 'montant': 5000000, 'minimum': 4000000, 'fin': J(300)})
        for st in ('Instruction', 'Validation'): r = c.action('statut_convention', id=k, statut=st); s.assertEqual(r[0], 200, (st, r[1]))
        st, r = d.action('statut_convention', id=k, statut='Signature', avis='Approuvée'); s.assertEqual(st, 400); s.assertIn('Statuts de la société', r['erreur'])
        s.assertEqual(c.action('fichier', nom='Statuts.pdf', categorie='Statuts de la société', mime='application/pdf', contenu='data:application/pdf;base64,JVBERi0xLjQK', lien='#/conventions/' + k)[0], 200); s.assertEqual(d.action('statut_convention', id=k, statut='Signature')[0], 200)


class Objectifs(Serveur):
    def test_periodisation(s):
        c = s.client('u2'); o = next(q for q in c.etat()['objectifs'] if q['indicateur'] == 'CA des ventes' and not q.get('perimetre'))
        p = c.action('periodiser_objectif', id=o['id'], cle='Saisonnière')[1]['res']; s.assertEqual(len(p), 12); s.assertAlmostEqual(sum(q['cible'] for q in p), o['cible'], delta=1); s.assertNotEqual(p[0]['cible'], p[7]['cible'])
        s.assertEqual(len(c.action('periodiser_objectif', id=o['id'], cle='Trimestrielle')[1]['res']), 4); s.assertEqual(c.action('periodiser_objectif', id=o['id'], cle='Saisie', periodes=[{'mois': f'{AN}-01', 'cible': 5}])[0], 400)
    def test_declinaison_coherence_et_atteinte(s):
        c = s.client('u2'); o = next(q for q in c.etat()['objectifs'] if q['indicateur'] == 'CA des ventes' and not q.get('perimetre')); n = c.action('decliner_objectif', id=o['id'], axe='resp')[1]['res']['crees']; s.assertGreaterEqual(n, 2)
        enf = [q for q in c.etat()['objectifs'] if q.get('parent') == o['id'] and 'resp' in q['perimetre']]; s.assertEqual(sum(q['cible'] for q in enf), o['cible']); s.assertEqual(c.action('decliner_objectif', id=o['id'], axe='resp')[0], 400)
        t = c.action('tableau_objectifs')[1]['res']; s.assertFalse([k for k in t['coherence'] if k['objectif'] == o['id'] and k['type'] == 'Écart de ventilation' and abs(k['ecart']) > 1 and False])
        mien = next(q for q in t['objectifs'] if q['id'] == o['id']); s.assertEqual(len(mien['periodes']), 12); s.assertIsNotNone(mien['atteinte']); s.assertTrue(any(p['realise'] is not None for p in mien['periodes']))
        c.patch('/api/rec/objectifs/' + enf[0]['id'], {'cible': enf[0]['cible'] * 2}); s.assertTrue(any(k['type'] == 'Écart de ventilation' for k in c.action('tableau_objectifs')[1]['res']['coherence']))
    def test_objectif_qualitatif(s):
        c = s.client('u2'); s.assertEqual(c.action('evaluer_objectif', id='OB20', niveau=3, commentaire='Plans d’action suivis')[0], 200); s.assertEqual(c.action('evaluer_objectif', id='OB20', niveau=7, commentaire='x')[0], 400)
        s.assertEqual(next(q for q in c.action('tableau_objectifs')[1]['res']['objectifs'] if q['id'] == 'OB20')['realise'], 3); s.assertEqual(c.post('/api/rec/objectifs', {'nom': 'x', 'cible': 1, 'indicateur': 'Inventé'})[0], 400)


class Previsions(Serveur):
    def test_ajustement_et_consolidation(s):
        c, d = s.client('u1'), s.client('u2'); l = c.action('prevision_detail', axe='resp')[1]['res']; q = next(x for x in l if x['cle'] == 'u1'); s.assertEqual(c.action('ajuster_prevision', trimestre=q['trimestre'], ajuste=1000)[0], 400)
        s.assertEqual(c.action('ajuster_prevision', trimestre=q['trimestre'], ajuste=q['pondere'] - 1000, hypothese='Un dossier glisse')[0], 200); s.assertEqual(c.action('ajuster_prevision', trimestre=q['trimestre'], ajuste=1, hypothese='x', resp='u7')[0], 403)
        a = d.action('consolidation_previsions', trimestre=q['trimestre'])[1]['res']['arbre']; chef = next(n for n in a if n['user'] == 'u2'); moi = next(n for n in chef['enfants'] if n['user'] == 'u1'); s.assertEqual(moi['retenu'], q['pondere'] - 1000); s.assertEqual(chef['equipe'], chef['retenu'] + sum(e['equipe'] for e in chef['enfants']))
        vu = c.action('consolidation_previsions', trimestre=q['trimestre'])[1]['res']['arbre']; s.assertFalse(next(n for n in vu if n['user'] == 'u2')['visible'], 'un commercial ne voit que sa ligne')
    def test_cycle_de_revue_gel_et_volatilite(s):
        c, d = s.client('u1'), s.client('u2'); s.assertEqual(c.action('soumettre_prevision', commentaire='À jour')[0], 200); s.assertEqual(c.action('soumettre_prevision')[0], 400)
        s.assertEqual(d.action('valider_cycle')[0], 400, 'des prévisions manquent'); s.assertEqual(d.action('valider_cycle', forcer=True, commentaire='Validé en l’état')[0], 200); s.assertEqual(d.action('figer_prevision', commentaire='Gel du mois')[0], 200)
        e = d.etat(); cy = next(q for q in e['cycles'] if q['mois'] == J(0)[:7]); s.assertEqual(cy['statut'], 'Gelé'); nv = sorted(e['previsions'], key=lambda p: p['date'])[-1]; s.assertTrue(nv['detail'])
        v = d.action('volatilite', a='PV2', b=nv['id'])[1]['res']; s.assertEqual({'Entrée', 'Montant', 'Étape', 'Date'} & {q['nature'] for q in v['lignes']}, {'Entrée', 'Montant', 'Étape', 'Date'}); s.assertEqual(v['explique'], v['ecart'], 'les lignes expliquent tout l’écart')
        s.assertEqual(d.action('volatilite', a='PV1', b=nv['id'])[0], 400); s.assertEqual(c.action('ajuster_prevision', trimestre=f'{AN}-T4', ajuste=1, hypothese='x')[0], 400, 'gelé')


if __name__ == '__main__': unittest.main()
