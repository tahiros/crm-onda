"""Pilotage des concessions : calculs (fonctions pures) et parcours de traitement des anomalies de ventes."""
import sys, unittest
from datetime import date
from base import Serveur, RACINE
sys.path.insert(0, RACINE)
import pilotage as P

MOIS = [f'{a}-{m:02d}' for a in (2025, 2026) for m in range(1, 13)]


def conv(mg=1_200_000, taux=10.0, loyer=120_000, fin='2027-03-31', **k):
    return {'id': 'CV1', 'ref': 'CONV-1', 'compte': 'C1', 'pdv': 'V1', 'espace': 'E1', 'aeroport': 'AAA', 'activite': 'Restauration', 'objet': 'Point de vente', 'debut': '2024-01-01', 'fin': fin, 'statut': 'En vigueur', 'preavis': 180,
            'conditions': [{'effet': '2024-01-01', 'loyer': loyer, 'taux': taux, 'mg': mg}], **k}
def pdv(i='V1', **k): return {'id': i, 'compte': 'C1', 'enseigne': 'Enseigne ' + i, 'aeroport': 'AAA', 'surface': 100, 'statut': 'Ouvert', 'ouvert': '2024-01-01', **k}
def vente(m, ca=1_000_000, tk=5000, p='V1', prod=None): return {'id': f'{p}-{m}', 'pdv': p, 'mois': m, 'ca': ca, 'tickets': tk, 'prod': prod if prod is not None else [['A', tk, ca]]}
def aero(pax=100_000): return [{'id': 'AAA', 'nom': 'Aéroport A', 'pax': {m: pax for m in MOIS}}]
COMPTES = [{'id': 'C1', 'nom': 'Concession Un'}]


class Redevance(unittest.TestCase):
    def test_le_plus_eleve_des_deux(s):
        r = P.redevance(conv(), '2026-06', 2_000_000); s.assertEqual(r['variable'], 200_000); s.assertEqual(r['minimum'], 100_000); s.assertEqual(r['retenu'], 200_000); s.assertFalse(r['au_minimum'])
        r = P.redevance(conv(), '2026-06', 500_000); s.assertEqual(r['retenu'], 100_000); s.assertTrue(r['au_minimum']); s.assertEqual(r['fixe'], 10_000)
    def test_condition_applicable_a_la_periode(s):
        c = conv(); c['conditions'].append({'effet': '2026-07-01', 'loyer': 120_000, 'taux': 12.0, 'mg': 2_400_000})
        s.assertEqual(P.redevance(c, '2026-06', 1_000_000)['taux'], 10.0); s.assertEqual(P.redevance(c, '2026-07', 1_000_000)['taux'], 12.0)


class MinimumGaranti(unittest.TestCase):
    def test_convention_au_minimum(s):
        r = P.minimum_garanti([conv()], [pdv()], [vente(m, 800_000) for m in MOIS], COMPTES); o = r['conventions'][0]
        s.assertTrue(o['au_minimum']); s.assertEqual(o['mois_au_minimum'], 12); s.assertEqual(o['couverture'], 80.0); s.assertEqual(o['seuil_ca'], 12_000_000); s.assertEqual(o['ecart_seuil'], -20.0)
        s.assertEqual(o['retenu'], 1_200_000); s.assertEqual(r['synthese']['au_minimum'], 1); s.assertEqual(r['synthese']['manque'], 240_000); s.assertEqual(o['taux_effort'], round((1_200_000 + 120_000) / 9_600_000 * 100, 1))
    def test_convention_au_dessus(s):
        o = P.minimum_garanti([conv()], [pdv()], [vente(m, 2_000_000) for m in MOIS], COMPTES)['conventions'][0]; s.assertFalse(o['au_minimum']); s.assertEqual(o['couverture'], 200.0); s.assertEqual(o['mois_au_minimum'], 0)
    def test_ignore_les_conventions_hors_vigueur(s):
        s.assertEqual(P.minimum_garanti([conv(statut='Résiliée')], [pdv()], [vente(m) for m in MOIS], COMPTES)['conventions'], [])


class Echeancier(unittest.TestCase):
    T = date(2026, 12, 27)
    def ech(s, fin, cons=()): return P.echeancier([conv(fin=fin)], COMPTES, list(cons), s.T, [{'id': 'E1', 'ref': 'AAA-01'}])
    def test_tranches_et_actions(s):
        for fin, tranche, mot in (('2026-12-01', 'Échue', 'Régulariser'), ('2027-03-01', 'Moins de 6 mois', 'Urgent'), ('2027-10-01', '6 à 12 mois', 'Lancer la consultation'), ('2028-04-01', '12 à 18 mois', 'cahier des charges')):
            o = s.ech(fin)['conventions'][0]; s.assertEqual(o['tranche'], tranche); s.assertIn(mot, o['action']); s.assertEqual(o['espace_ref'], 'AAA-01')
        s.assertEqual(s.ech('2029-01-01')['conventions'], [], 'au-delà de 18 mois, la convention ne figure pas')
    def test_preavis_et_consultation_en_cours(s):
        s.assertTrue(s.ech('2027-03-01')['conventions'][0]['preavis_depasse']); s.assertFalse(s.ech('2027-10-01')['conventions'][0]['preavis_depasse'])
        r = s.ech('2027-03-01', [{'id': 'K1', 'ref': 'CONS-1', 'espace': 'E1', 'etape': 'Réception des plis'}]); o = r['conventions'][0]
        s.assertEqual(o['consultation'], 'K1'); s.assertIn('CONS-1', o['action']); s.assertFalse(o['preavis_depasse']); s.assertEqual(r['sans_consultation'], 0)
        s.assertIsNone(s.ech('2027-03-01', [{'id': 'K1', 'ref': 'CONS-1', 'espace': 'E1', 'etape': 'Attribuée'}])['conventions'][0]['consultation'])


class QualiteVentes(unittest.TestCase):
    def regles(s, ventes, pax=None): return sorted({a['regle'] for a in P.qualite_ventes([pdv()], ventes, pax or aero())})
    def test_donnees_propres_sans_anomalie(s): s.assertEqual(s.regles([vente(m) for m in MOIS]), [])
    def test_remontee_manquante(s):
        a = P.qualite_ventes([pdv()], [vente(m) for m in MOIS if m != '2026-08'], aero()); s.assertEqual([x['id'] for x in a], ['AN-V1-2026-08-manquante']); s.assertEqual(a[0]['gravite'], 'Haute')
    def test_point_de_vente_ferme_ou_pas_encore_ouvert(s):
        s.assertEqual(P.qualite_ventes([pdv(statut='Fermé')], [], aero()), [])
        s.assertEqual(P.qualite_ventes([pdv(ouvert='2026-06-15')], [vente(m) for m in MOIS if m >= '2026-06'], aero()), [])
    def test_montants_incoherents(s):
        base = lambda **k: [vente(m, **(k if m == '2026-10' else {})) for m in MOIS]
        s.assertEqual(s.regles(base(ca=0, tk=0)), ['nul']); s.assertEqual(s.regles(base(ca=-5)), ['negatif']); s.assertEqual(s.regles(base(ca=1_000_000, tk=0)), ['tickets'])
        s.assertEqual(s.regles(base(prod=[['A', 10, 700_000]])), ['produits'])
    def test_panier_atypique(s): s.assertEqual(s.regles([vente(m, tk=400 if m == '2026-09' else 5000) for m in MOIS]), ['panier'])
    def test_baisse_non_expliquee_par_le_trafic(s):
        v = [vente(m, 600_000 if m == '2026-11' else 1_000_000, 3000 if m == '2026-11' else 5000) for m in MOIS]; a = P.qualite_ventes([pdv()], v, aero())
        s.assertEqual([x['regle'] for x in a], ['decrochage']); s.assertEqual(a[0]['gravite'], 'Haute'); s.assertEqual(a[0]['attendu'], 1_000_000)
    def test_baisse_expliquee_par_le_trafic(s):
        pax = aero(); pax[0]['pax']['2026-11'] = 60_000
        s.assertEqual(s.regles([vente(m, 600_000 if m == '2026-11' else 1_000_000, 3000 if m == '2026-11' else 5000) for m in MOIS], pax), [])


class PlanAudit(unittest.TestCase):
    def test_classement_et_niveaux(s):
        cs = [{'id': 'C1', 'nom': 'Sûr'}, {'id': 'C2', 'nom': 'Risqué'}, {'id': 'C3', 'nom': 'Sans point de vente'}]; ps = [pdv('V1'), pdv('V2', compte='C2')]; T = date(2026, 12, 27)
        ds = [{'compte': 'C1', 'echeance': '2026-11-10', 'recueLe': '2026-11-05'}] + [{'compte': 'C2', 'echeance': f'2026-{m:02d}-10', 'recueLe': f'2026-{m:02d}-20'} for m in range(6, 12)]
        ec = [{'compte': 'C2', 'montant': -100_000}] * 3; an = [{'compte': 'C2', 'regle': 'decrochage', 'gravite': 'Haute', 'ecart': 50, 'statut': 'Ouverte'}, {'compte': 'C2', 'regle': 'manquante', 'gravite': 'Haute', 'statut': 'Ouverte'}]
        r = P.plan_audit(cs, ps, ds, ec, an, [{'compte': 'C1', 'date': '2026-12-01'}], T); a, b = r['concessionnaires']
        s.assertEqual([a['nom'], b['nom']], ['Risqué', 'Sûr']); s.assertEqual(a['score'], 100); s.assertEqual(a['niveau'], 'Élevé'); s.assertEqual(a['manque'], 300_000); s.assertIn('site', a['action'])
        s.assertEqual(b['niveau'], 'Faible'); s.assertLess(b['score'], 10); s.assertEqual(sum(P.POIDS_AUDIT.values()), 100)
    def test_anomalie_traitee_ne_compte_plus(s):
        k = dict(comptes=[{'id': 'C1', 'nom': 'A'}], pdvs=[pdv()], declarations=[], ecarts=[], controles=[{'compte': 'C1', 'date': '2026-12-01'}], aujourd_hui=date(2026, 12, 27)); an = {'compte': 'C1', 'regle': 'manquante', 'gravite': 'Haute'}
        s.assertGreater(P.plan_audit(anomalies=[{**an, 'statut': 'Ouverte'}], **k)['concessionnaires'][0]['score'], P.plan_audit(anomalies=[{**an, 'statut': 'Justifiée'}], **k)['concessionnaires'][0]['score'])


class Previsions(unittest.TestCase):
    def test_saison_et_croissance(s):
        saison = [1, .9, 1, 1.1, 1.2, 1.3, 1.6, 1.7, 1.2, 1.1, .9, 1.1]; pax = {m: round(100_000 * saison[int(m[5:]) - 1] * (1.1 if m >= '2026' else 1)) for m in MOIS}
        ventes = [vente(m, pax[m] * 40, pax[m] // 5) for m in MOIS]; r = P.previsions([{'id': 'AAA', 'nom': 'A', 'pax': pax}], [pdv()], ventes)
        s.assertEqual(r['mois'], ['2027-01', '2027-02', '2027-03']); p = r['aeroports'][0]['previsions'][0]
        s.assertAlmostEqual(p['depense_pax'], 40, delta=.5); s.assertAlmostEqual(p['pax'], 100_000 * 1.1 * 1.1, delta=2500); s.assertLess(r['erreur'], 3); s.assertLessEqual(p['bas'], p['ca']); s.assertLessEqual(p['ca'], p['haut'])
    def test_historique_trop_court(s): s.assertEqual(P.previsions(aero(), [pdv()], [vente(m) for m in MOIS[:10]])['mois'], [])


class Indicateurs(unittest.TestCase):
    def test_ratios_et_quartiles(s):
        ae = [{'id': f'A{i}', 'nom': f'A{i}', 'pax': {m: 100_000 for m in MOIS}} for i in range(4)]; ps = [pdv(f'V{i}', aeroport=f'A{i}') for i in range(4)]
        ve = [vente(m, 1_000_000 * (i + 1), 5000, f'V{i}') for i in range(4) for m in MOIS]; r = P.indicateurs(ae, ps, ve); o = {x['aeroport']: x for x in r['aeroports']}
        s.assertEqual(o['A0']['depense_pax'], 10.0); s.assertEqual(o['A3']['depense_pax'], 40.0); s.assertEqual(o['A0']['penetration'], 5.0); s.assertEqual(o['A0']['panier'], 200.0); s.assertEqual(o['A0']['ca_m2'], 120_000)
        s.assertEqual([o[f'A{i}']['q_depense_pax'] for i in range(4)], [1, 2, 3, 4]); s.assertEqual(r['reseau']['depense_pax'], 25.0); s.assertEqual(r['aeroports'][0]['aeroport'], 'A3')


class Parcours(Serveur):
    def test_1_tableau_reserve_aux_equipes_internes(s):
        st, d = s.client('u6').get('/api/pilotage'); s.assertEqual(st, 200)
        for k in ('reperes', 'minimum', 'echeances', 'audit', 'previsions', 'pratiques'): s.assertTrue(d[k], k)
        s.assertEqual(d['minimum']['synthese']['au_minimum'], 3); s.assertEqual(len(d['previsions']['mois']), 3); s.assertGreaterEqual(len(d['echeances']['conventions']), 3)
        x = s.client('x1'); s.assertEqual(x.get('/api/pilotage')[0], 403); s.assertNotIn('anomalies', {k for k, v in x.etat().items() if v})
    def test_2_anomalies_detectees_au_demarrage(s):
        an = s.client('u3').etat()['anomalies']; s.assertTrue({'manquante', 'panier', 'decrochage'} <= {a['regle'] for a in an}); s.assertTrue(all(a['statut'] == 'Ouverte' for a in an))
        ad = s.client('u6'); n = len(an); s.assertEqual(ad.action('lancer_regles')[0], 200); s.assertEqual(len(ad.etat()['anomalies']), n, 'une anomalie connue n’est pas rouverte')
    def test_3_droits_et_motif(s):
        a = next(x for x in s.client('u3').etat()['anomalies'] if x['regle'] == 'panier')
        s.assertEqual(s.client('u5').action('traiter_anomalie', id=a['id'], decision='justifier', motif='x')[0], 403)
        po = s.client('u3'); s.assertEqual(po.action('traiter_anomalie', id=a['id'], decision='justifier', motif=' ')[0], 400); s.assertEqual(po.action('traiter_anomalie', id=a['id'], decision='supprimer', motif='x')[0], 400)
        s.assertEqual(po.post('/api/rec/anomalies', {'pdv': 'V001'})[0], 403); s.assertEqual(po.patch('/api/rec/anomalies/' + a['id'], {'statut': 'Corrigée'})[0], 403)
    def test_4_corriger_une_vente(s):
        po = s.client('u3'); a = next(x for x in po.etat()['anomalies'] if x['regle'] == 'panier'); vid = f"{a['pdv']}-{a['mois']}"; avant = next(v for v in po.etat()['ventes'] if v['id'] == vid)
        s.assertEqual(po.action('traiter_anomalie', id=a['id'], decision='corriger', motif='Relevé de caisse', ca='abc', tickets=10)[0], 400)
        st, r = po.action('traiter_anomalie', id=a['id'], decision='corriger', motif='Relevé de caisse confirmé', ca=avant['ca'], tickets=4200); s.assertEqual(st, 200, r); s.assertEqual(r['res']['statut'], 'Corrigée')
        e = po.etat(); v = next(v for v in e['ventes'] if v['id'] == vid); s.assertEqual(v['tickets'], 4200); s.assertEqual(v['correction']['avant']['tickets'], avant['tickets']); s.assertEqual(v['correction']['par'], 'u3')
        s.assertTrue(any(f['code'] == 'F08' and 'Correction' in f['objet'] for f in s.client('u6').etat()['flux'])); s.assertEqual(po.action('traiter_anomalie', id=a['id'], decision='justifier', motif='encore')[0], 400)
        s.assertTrue(any(l['op'] == 'Correction' and l['rid'] == vid for l in s.client('u6').get('/api/journal')[1]))
    def test_5_rejeter_puis_reintegrer(s):
        po, ad = s.client('u3'), s.client('u6'); a = next(x for x in po.etat()['anomalies'] if x['regle'] == 'decrochage' and x['statut'] == 'Ouverte'); vid = f"{a['pdv']}-{a['mois']}"
        st, r = po.action('traiter_anomalie', id=a['id'], decision='rejeter', motif='Caisse en panne déclarée, relevé demandé'); s.assertEqual(st, 200, r); s.assertTrue(r['res']['recharger'])
        e = ad.etat(); s.assertFalse(any(v['id'] == vid for v in e['ventes']), 'la donnée rejetée est mise à l’écart'); fx = next(f for f in e['flux'] if f['code'] == 'F08' and f['statut'] == 'Rejeté')
        st, r = ad.action('rejouer_flux', id=fx['id']); s.assertEqual(st, 400); s.assertIn('Qualité des ventes', r['erreur'])
        n = len(e['anomalies']); ad.action('lancer_regles'); s.assertEqual(len(ad.etat()['anomalies']), n, 'le mois écarté ne rouvre pas une anomalie « manquante »')
        s.assertEqual(po.action('traiter_anomalie', id=a['id'], decision='rejeter', motif='bis')[0], 400)
        st, r = po.action('traiter_anomalie', id=a['id'], decision='corriger', motif='Nouvel envoi reçu', ca=a['attendu'], tickets=3000); s.assertEqual(st, 200, r)
        v = next(v for v in ad.etat()['ventes'] if v['id'] == vid); s.assertEqual(v['ca'], a['attendu']); s.assertAlmostEqual(sum(l[2] for l in v['prod']), v['ca'], delta=v['ca'] * .01)
        s.assertEqual(next(x for x in ad.etat()['anomalies'] if x['id'] == a['id'])['statut'], 'Corrigée')
    def test_6_justifier(s):
        po = s.client('u3'); a = next(x for x in po.etat()['anomalies'] if x['regle'] == 'manquante'); st, r = po.action('traiter_anomalie', id=a['id'], decision='justifier', motif='Fermeture pour travaux, constatée sur site')
        s.assertEqual(st, 200); b = next(x for x in po.etat()['anomalies'] if x['id'] == a['id']); s.assertEqual(b['statut'], 'Justifiée'); s.assertEqual(b['decision']['par'], 'u3'); s.assertEqual(len(b['fil']), 1)


if __name__ == '__main__': unittest.main()
