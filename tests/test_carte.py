"""Carte du réseau : calculs (sans serveur), puis actions, droits et cohérence avec les données servies."""
import sys, unittest
from base import Serveur, RACINE
sys.path.insert(0, RACINE)
import cartographie as K


def mois(debut, n):
    """n mois consécutifs à partir de « AAAA-MM »."""
    a, m = int(debut[:4]), int(debut[5:7])
    out = []
    for _ in range(n):
        out.append(f'{a}-{m:02d}')
        a, m = a + (m == 12), m % 12 + 1
    return out


def jeu():
    """Deux aéroports, quatre espaces, trois points de vente, 24 mois de ventes à montant constant."""
    aeroports = [{'id': 'AAA', 'nom': 'Alpha', 'region': 'Nord', 'lat': 34.0, 'lon': -6.0, 'pax': {m: 1000 for m in mois('2025-01', 23)}},
                 {'id': 'BBB', 'nom': 'Bêta', 'region': 'Sud', 'lat': 30.0, 'lon': -9.0, 'pax': {m: 500 for m in mois('2025-01', 23)}}]
    espaces = [{'id': 'E1', 'ref': 'AAA-01', 'aeroport': 'AAA', 'zone': 'Hall public', 'terminal': 'T1', 'surface': 100, 'activite': 'Restauration', 'statut': 'Loué', 'pdv': 'V1', 'compte': 'C1'},
               {'id': 'E2', 'ref': 'AAA-02', 'aeroport': 'AAA', 'zone': 'Arrivées', 'terminal': 'T1', 'surface': 300, 'activite': 'Duty free', 'statut': 'À libérer', 'pdv': 'V2', 'compte': 'C2'},
               {'id': 'E3', 'ref': 'AAA-03', 'aeroport': 'AAA', 'zone': 'Arrivées', 'terminal': 'T1', 'surface': 100, 'activite': 'Restauration', 'statut': 'Disponible', 'pdv': None, 'compte': None},
               {'id': 'E4', 'ref': 'BBB-01', 'aeroport': 'BBB', 'zone': 'Hall public', 'terminal': 'T1', 'surface': 50, 'activite': 'Restauration', 'statut': 'Loué', 'pdv': 'V3', 'compte': 'C1'}]
    pdvs = [{'id': 'V1', 'compte': 'C1', 'enseigne': 'Café Un', 'activite': 'Restauration', 'aeroport': 'AAA', 'espace': 'E1', 'convention': 'CV1', 'surface': 100, 'statut': 'Ouvert'},
            {'id': 'V2', 'compte': 'C2', 'enseigne': 'Hors Taxes', 'activite': 'Duty free', 'aeroport': 'AAA', 'espace': 'E2', 'convention': 'CV2', 'surface': 300, 'statut': 'Ouvert'},
            {'id': 'V3', 'compte': 'C1', 'enseigne': 'Café Deux', 'activite': 'Restauration', 'aeroport': 'BBB', 'espace': 'E4', 'convention': 'CV3', 'surface': 50, 'statut': 'Ouvert'}]
    ventes = []
    for m in mois('2025-01', 23):                                   # janvier 2025 à novembre 2026
        an2 = m.startswith('2026')
        ventes.append({'pdv': 'V1', 'mois': m, 'ca': 120 if an2 else 100})    # +20 %
        ventes.append({'pdv': 'V3', 'mois': m, 'ca': 45 if an2 else 50})      # -10 %
        if an2:
            ventes.append({'pdv': 'V2', 'mois': m, 'ca': 1000})              # ouvert en 2026 : aucune vente un an avant
    comptes = [{'id': 'C1', 'nom': 'Société Un', 'categorie': 'Standard', 'secteur': 'Restauration', 'statut': 'Actif', 'resp': 'u1'},
               {'id': 'C2', 'nom': 'Société Deux', 'categorie': 'Stratégique', 'secteur': 'Duty free', 'statut': 'Actif', 'resp': 'u1'}]
    conventions = [{'id': 'CV1', 'ref': 'CONV-1', 'fin': '2028-06-30', 'statut': 'En vigueur'}, {'id': 'CV2', 'ref': 'CONV-2', 'fin': '2027-01-31', 'statut': 'En vigueur'},
                   {'id': 'CV3', 'ref': 'CONV-3', 'fin': '2029-01-01', 'statut': 'En vigueur'}]
    suivi = {'activites': [{'id': 'A1', 'type': 'Visite', 'objet': 'Visite du site', 'compte': 'C1', 'date': '2026-12-01T10:00', 'statut': 'Fait'},
                           {'id': 'A2', 'type': 'Appel', 'objet': 'Ancien appel', 'compte': 'C1', 'date': '2026-03-01T10:00', 'statut': 'Fait'},
                           {'id': 'A3', 'type': 'Réunion', 'objet': 'Revue', 'compte': 'C1', 'date': '2027-01-10T10:00', 'statut': 'Prévu'},
                           {'id': 'A4', 'type': 'Tâche', 'objet': 'Relancer', 'compte': 'C1', 'date': '2026-12-20T09:00', 'statut': 'Prévu'},
                           {'id': 'A5', 'type': 'Appel', 'objet': 'Autre compte', 'compte': 'C2', 'date': '2026-12-05T10:00', 'statut': 'Fait'}],
             'reclamations': [{'id': 'R1', 'ref': 'REC-1', 'objet': 'Fuite', 'compte': 'C1', 'pdv': 'V1', 'aeroport': 'AAA', 'statut': 'Ouverte', 'recue': '2026-12-10T09:00'},
                              {'id': 'R2', 'ref': 'REC-2', 'objet': 'Close', 'compte': 'C1', 'pdv': 'V1', 'aeroport': 'AAA', 'statut': 'Clôturée', 'recue': '2026-11-10T09:00'},
                              {'id': 'R3', 'ref': 'REC-3', 'objet': 'Ailleurs', 'compte': 'C1', 'pdv': 'V3', 'aeroport': 'BBB', 'statut': 'Ouverte', 'recue': '2026-12-11T09:00'}],
             'declarations': [{'id': 'D1', 'pdv': 'V1', 'mois': '2026-11', 'echeance': '2026-12-10', 'statut': 'Attendue', 'recueLe': None},
                              {'id': 'D2', 'pdv': 'V1', 'mois': '2026-10', 'echeance': '2026-11-10', 'statut': 'Facturée', 'recueLe': '2026-11-05'},
                              {'id': 'D3', 'pdv': 'V3', 'mois': '2026-11', 'echeance': '2026-12-10', 'statut': 'Attendue', 'recueLe': None}],
             'controles': [{'id': 'K1', 'pdv': 'V1', 'date': '2026-10-01T11:00', 'note': 80, 'statut': 'Réalisé'}, {'id': 'K2', 'pdv': 'V1', 'date': '2026-12-02T11:00', 'note': 55, 'statut': 'Réalisé'}]}
    return aeroports, espaces, pdvs, ventes, comptes, conventions, suivi


JOUR = '2026-12-28'


class Periodes(unittest.TestCase):
    def test_calage_sur_le_dernier_mois_recu(s):
        P = K.periodes([{'pdv': 'V', 'mois': m, 'ca': 1} for m in mois('2025-01', 23)])
        s.assertEqual((P['mois'], P['mois_n1']), ('2026-11', '2025-11'))
        s.assertEqual((P['annee'][0], P['annee'][-1], len(P['annee'])), ('2026-01', '2026-11', 11))
        s.assertEqual(P['annee_n1'], mois('2025-01', 11))
        s.assertEqual(P['glissant'], mois('2025-12', 12))

    def test_un_mois_manquant_ne_decale_pas_les_douze_mois(s):
        P = K.periodes([{'pdv': 'V', 'mois': m, 'ca': 1} for m in mois('2025-01', 23) if m != '2026-06'])
        s.assertEqual(P['glissant'], mois('2025-12', 12))

    def test_janvier_compare_un_seul_mois(s):
        P = K.periodes([{'pdv': 'V', 'mois': m, 'ca': 1} for m in mois('2025-01', 13)])
        s.assertEqual((P['annee'], P['annee_n1']), (['2026-01'], ['2025-01']))

    def test_sans_vente(s):
        P = K.periodes([])
        s.assertIsNone(P['mois'])
        r = K.carte_reseau(*jeu()[:3], [])
        s.assertEqual((r['reseau']['ca_mois'], r['reseau']['evo_mois'], r['reseau']['ca_annee']), (0, None, 0))


class Reseau(unittest.TestCase):
    def setUp(s):
        s.ae, s.es, s.pd, s.ve, s.cp, s.cv, s.su = jeu()
        s.r = K.carte_reseau(s.ae, s.es, s.pd, s.ve)
        s.A = {a['id']: a for a in s.r['aeroports']}

    def test_occupation_en_surface_et_en_nombre(s):
        a = s.A['AAA']
        s.assertEqual((a['espaces'], a['occupes'], a['disponibles'], a['a_liberer']), (3, 2, 1, 1))
        s.assertEqual((a['surface'], a['surface_occupee'], a['occupation']), (500, 400, 80.0))
        s.assertEqual(a['occupation_nombre'], 66.7)
        s.assertEqual(s.A['BBB']['occupation'], 100.0)

    def test_ca_du_mois_et_de_l_annee_face_a_l_an_passe(s):
        a, b = s.A['AAA'], s.A['BBB']
        s.assertEqual((a['ca_mois'], a['ca_mois_n1'], a['evo_mois']), (1120, 100, 1020.0))
        s.assertEqual((a['ca_annee'], a['ca_annee_n1']), (11 * 1120, 11 * 100))
        s.assertEqual((b['ca_mois'], b['ca_mois_n1'], b['evo_mois'], b['evo_annee']), (45, 50, -10.0, -10.0))
        s.assertEqual(a['ca_glissant'], 100 + 11 * 1120)             # décembre 2025 puis janvier à novembre 2026

    def test_perimetre_comparable_ecarte_le_point_de_vente_ouvert_dans_l_annee(s):
        s.assertEqual(s.A['AAA']['evo_annee_comparable'], 20.0)       # seul le café compte : 120 contre 100

    def test_depense_par_passager_et_concessionnaires(s):
        a = s.A['AAA']
        s.assertEqual((a['pax_annee'], a['depense_pax']), (11000, round(11 * 1120 / 11000, 2)))
        s.assertEqual((a['concessions'], a['concessionnaires']), (2, 2))

    def test_le_reseau_est_la_somme_des_aeroports(s):
        for k in ('espaces', 'occupes', 'surface', 'surface_occupee', 'ca_mois', 'ca_mois_n1', 'ca_annee', 'ca_annee_n1', 'ca_glissant', 'pax_annee'):
            s.assertEqual(s.r['reseau'][k], sum(a[k] for a in s.r['aeroports']), k)
        s.assertEqual(s.r['reseau']['concessionnaires'], 2)            # un concessionnaire présent sur deux aéroports ne compte qu'une fois
        s.assertEqual([a['id'] for a in s.r['aeroports']], ['AAA', 'BBB'])  # du plus fort chiffre d'affaires au plus faible

    def test_filtres_par_activite_et_par_region(s):
        r = K.carte_reseau(s.ae, s.es, s.pd, s.ve, activite='Restauration')
        a = next(q for q in r['aeroports'] if q['id'] == 'AAA')
        s.assertEqual((a['espaces'], a['ca_mois'], a['occupation']), (2, 120, 50.0))
        s.assertEqual(r['activites'], ['Duty free', 'Restauration'])   # la liste de choix reste complète
        r = K.carte_reseau(s.ae, s.es, s.pd, s.ve, region='Sud')
        s.assertEqual(([q['id'] for q in r['aeroports']], r['reseau']['ca_mois'], r['regions']), (['BBB'], 45, ['Nord', 'Sud']))

    def test_couche_geojson(s):
        g = K.couche_geojson(s.r)
        s.assertEqual((g['type'], len(g['features'])), ('FeatureCollection', 2))
        f = g['features'][0]
        s.assertEqual((f['geometry'], f['properties']['code'], f['properties']['occupation']), ({'type': 'Point', 'coordinates': [-6.0, 34.0]}, 'AAA', 80.0))
        s.assertEqual(g['periode']['mois'], '2026-11')


class Aeroport(unittest.TestCase):
    def setUp(s):
        s.ae, s.es, s.pd, s.ve, s.cp, s.cv, s.su = jeu()
        s.f = K.fiche_aeroport(s.ae[0], s.es, s.pd, s.ve, s.cp, s.cv, s.su, JOUR)

    def test_une_ligne_par_espace_y_compris_les_vacants(s):
        l = s.f['concessions']
        s.assertEqual([q['ref'] for q in l], ['AAA-02', 'AAA-01', 'AAA-03'])   # par chiffre d'affaires, les vacants à la fin
        s.assertEqual((l[0]['concessionnaire'], l[0]['enseigne'], l[0]['convention_ref'], l[0]['fin']), ('Société Deux', 'Hors Taxes', 'CONV-2', '2027-01-31'))
        s.assertEqual((l[1]['ca_mois'], l[1]['evo_mois'], l[1]['ca_annee'], l[1]['evo_annee']), (120, 20.0, 1320, 20.0))
        s.assertEqual((l[2]['statut'], l[2]['ca_annee'], l[2]['compte']), ('Disponible', None, None))
        s.assertAlmostEqual(sum(q['part'] for q in l if q['part'] is not None), 100, delta=.2)

    def test_la_synthese_reprend_le_point_de_la_carte(s):
        p = next(a for a in K.carte_reseau(s.ae, s.es, s.pd, s.ve)['aeroports'] if a['id'] == 'AAA')
        for k, v in s.f['synthese'].items(): s.assertEqual(v, p[k], k)

    def test_concessionnaires_et_leur_activite(s):
        c = {q['compte']: q for q in s.f['concessionnaires']}
        s.assertEqual([q['compte'] for q in s.f['concessionnaires']], ['C2', 'C1'])
        s.assertEqual((c['C1']['concessions'], c['C1']['surface'], c['C1']['ca_m2'], c['C1']['fin_convention']), (1, 100, round((100 + 11 * 120) / 100), '2028-06-30'))
        s.assertEqual(c['C1']['suivi'], {'derniere_interaction': '2026-12-01', 'interactions': 1, 'prochaine': '2027-01-10', 'demandes_ouvertes': 1, 'declarations_retard': 1, 'dernier_controle': {'date': '2026-12-02', 'note': 55}})
        s.assertEqual((c['C2']['suivi']['demandes_ouvertes'], c['C2']['suivi']['dernier_controle'], c['C2']['suivi']['prochaine']), (0, None, None))

    def test_serie_mensuelle_et_repartitions(s):
        s.assertEqual(len(s.f['serie']), 12)
        s.assertEqual(s.f['serie'][-1], {'mois': '2026-11', 'ca': 1120, 'ca_n1': 100, 'pax': 1000})
        z = {q['cle']: q for q in s.f['zones']}
        s.assertEqual((z['Arrivées']['espaces'], z['Arrivées']['occupation'], z['Arrivées']['ca_annee']), (2, 75.0, 11000))
        s.assertEqual([q['cle'] for q in s.f['activites']], ['Duty free', 'Restauration'])

    def test_donnees_reservees_quand_le_profil_ne_peut_pas_les_lire(s):
        f = K.fiche_aeroport(s.ae[0], s.es, s.pd, s.ve, s.cp, None, {'activites': s.su['activites'], 'reclamations': None, 'declarations': None, 'controles': None}, JOUR)
        s.assertEqual(f['acces'], {'activites': True, 'reclamations': False, 'declarations': False, 'controles': False, 'conventions': False})
        c = next(q for q in f['concessionnaires'] if q['compte'] == 'C1')
        s.assertEqual((c['suivi']['demandes_ouvertes'], c['suivi']['declarations_retard'], c['suivi']['interactions'], c['fin_convention']), (None, None, 1, None))
        s.assertTrue(all(q['fin'] is None and q['convention'] is None for q in f['concessions']))

    def test_point_de_vente_sans_espace_rattache(s):
        pd = s.pd + [{'id': 'V9', 'compte': 'C2', 'enseigne': 'Kiosque', 'activite': 'Presse', 'aeroport': 'AAA', 'espace': None, 'surface': 10, 'statut': 'Ouvert'}]
        f = K.fiche_aeroport(s.ae[0], s.es, pd, s.ve + [{'pdv': 'V9', 'mois': '2026-11', 'ca': 7}], s.cp, s.cv, s.su, JOUR)
        s.assertEqual(next(q for q in f['concessions'] if q['pdv'] == 'V9')['ca_mois'], 7)


class Concessionnaire(unittest.TestCase):
    def setUp(s):
        s.ae, s.es, s.pd, s.ve, s.cp, s.cv, s.su = jeu()
        s.f = K.fiche_concessionnaire(s.ae[0], s.cp[0], s.ae, s.es, s.pd, s.ve, s.cv, s.su, JOUR)

    def test_performance_dans_l_aeroport_et_ailleurs(s):
        p = s.f['performance']
        s.assertEqual((p['ca_mois'], p['evo_mois'], p['ca_annee'], p['occupation']), (120, 20.0, 1320, 100.0))
        s.assertEqual(p['part'], round(100 * 1320 / (11 * 1120), 1))
        s.assertEqual(s.f['ailleurs'], [{'aeroport': 'BBB', 'nom': 'Bêta', 'concessions': 1, 'ca_annee': 495, 'evo_annee': -10.0}])
        s.assertEqual([q['ref'] for q in s.f['concessions']], ['AAA-01'])

    def test_journal_du_plus_recent_au_plus_ancien_limite_a_l_aeroport(s):
        j = s.f['journal']
        s.assertEqual([q['date'] for q in j], sorted((q['date'] for q in j), reverse=True))
        s.assertEqual({q['nature'] for q in j}, {'Visite', 'Appel', 'Réunion', 'Demande', 'Déclaration de CA', 'Contrôle'})
        s.assertNotIn('Tâche', {q['nature'] for q in j})
        s.assertFalse([q for q in j if 'Ailleurs' in q['libelle'] or 'Café Deux' in q['libelle']], 'les demandes et déclarations des autres aéroports restent dehors')
        d = next(q for q in j if q['nature'] == 'Déclaration de CA' and 'novembre' in q['libelle'])
        s.assertEqual((d['statut'], d['libelle']), ('En retard', 'Café Un, novembre 2026'))

    def test_compte_absent_de_l_aeroport(s):
        s.assertIsNone(K.fiche_concessionnaire(s.ae[1], s.cp[1], s.ae, s.es, s.pd, s.ve, s.cv, s.su, JOUR))


class Actions(Serveur):
    def test_reseau_coherent_avec_les_ventes_servies(s):
        u = s.client('u2'); e = u.etat(); st, r = u.action('carte_reseau'); s.assertEqual(st, 200); r = r['res']
        m = max(v['mois'] for v in e['ventes'])
        s.assertEqual(r['periodes']['mois'], m)
        s.assertEqual(r['reseau']['ca_mois'], sum(v['ca'] for v in e['ventes'] if v['mois'] == m))
        s.assertEqual(r['reseau']['ca_annee'], sum(v['ca'] for v in e['ventes'] if v['mois'][:4] == m[:4]))
        s.assertEqual(len(r['aeroports']), len(e['aeroports']))
        s.assertEqual(r['reseau']['espaces'], len(e['espaces']))
        for a in r['aeroports']: s.assertTrue(0 <= a['occupation'] <= 100 and a['lat'] and a['lon'], a['id'])

    def test_aeroport_puis_concessionnaire(s):
        u = s.client('u1'); r = u.action('carte_reseau')[1]['res']; a = r['aeroports'][0]
        st, f = u.action('carte_aeroport', aeroport=a['id']); s.assertEqual(st, 200); f = f['res']
        s.assertEqual((f['synthese']['ca_annee'], f['synthese']['occupation']), (a['ca_annee'], a['occupation']))
        s.assertEqual(len(f['concessions']), a['espaces'])
        s.assertEqual(sum(q['ca_annee'] for q in f['concessionnaires']), a['ca_annee'])
        s.assertEqual(len(f['concessionnaires']), a['concessionnaires'])
        c = f['concessionnaires'][0]
        st, g = u.action('carte_concessionnaire', aeroport=a['id'], compte=c['compte']); s.assertEqual(st, 200); g = g['res']
        s.assertEqual((g['performance']['ca_annee'], g['performance']['part'], g['compte']['nom']), (c['ca_annee'], c['part'], c['nom']))
        s.assertEqual(g['suivi'], c['suivi'])
        s.assertTrue(all(q['lien'].startswith('#/') for q in g['journal']))

    def test_filtres(s):
        u = s.client('u1'); tout = u.action('carte_reseau')[1]['res']; act = tout['activites'][0]; reg = tout['regions'][0]
        r = u.action('carte_reseau', activite=act)[1]['res']; s.assertLess(r['reseau']['ca_annee'], tout['reseau']['ca_annee']); s.assertEqual(r['filtres']['activite'], act)
        r = u.action('carte_reseau', region=reg)[1]['res']; s.assertTrue(r['aeroports'] and all(a['region'] == reg for a in r['aeroports']))

    def test_refus(s):
        u = s.client('u1')
        s.assertEqual(u.action('carte_aeroport')[0], 400)
        s.assertEqual(u.action('carte_aeroport', aeroport='ZZZ')[0], 404)
        s.assertEqual(u.action('carte_concessionnaire', aeroport='CMN', compte='ZZZ')[0], 404)
        pd = u.etat()['pdvs']; absent = next(c['id'] for c in u.etat()['comptes'] if not any(p['compte'] == c['id'] and p['aeroport'] == 'EUN' for p in pd))
        s.assertEqual(u.action('carte_concessionnaire', aeroport='EUN', compte=absent)[0], 404)
        x = s.client('x1')
        for a in ('carte_reseau', 'carte_aeroport', 'carte_concessionnaire', 'couche_carte'): s.assertEqual(x.action(a, aeroport='CMN', compte='C003')[0], 403, a)

    def test_export_de_la_couche_soumis_au_droit_d_export(s):
        st, g = s.client('u1').action('couche_carte'); s.assertEqual(st, 200); g = g['res']
        s.assertEqual((g['type'], len(g['features'])), ('FeatureCollection', 10))
        lon, lat = g['features'][0]['geometry']['coordinates']; s.assertTrue(-18 < lon < 0 and 20 < lat < 37, 'longitude puis latitude')
        s.assertEqual(s.client('u5').action('couche_carte')[0], 403, 'le profil de consultation lit la carte mais ne l’exporte pas')
        s.assertEqual(s.client('u5').action('carte_reseau')[0], 200)
        j = s.client('u6').get('/api/journal')[1]
        s.assertTrue(any(q['op'] == 'Export' and q['user'] == 'u1' and 'GeoJSON' in q['detail'] for q in j), 'l’export est tracé')


class Referentiel(unittest.TestCase):
    """Les pratiques du secteur sur la lecture cartographique figurent au référentiel, avec un statut honnête."""

    def test_pratiques_de_cartographie(s):
        import pilotage
        carto = [p for p in pilotage.PRATIQUES if p['theme'] == 'Cartographie et lecture par site']
        s.assertGreaterEqual(len(carto), 5)
        for p in pilotage.PRATIQUES:
            s.assertTrue(all(p.get(k) for k in ('theme', 'pratique', 'pourquoi', 'source', 'ecran', 'statut')), p.get('pratique'))
            s.assertIn(p['statut'], ('En place', 'Nouveau', 'À prévoir'))
        s.assertTrue(any(p['ecran'] == 'carte' and p['statut'] == 'Nouveau' for p in carto), 'la carte du réseau met en œuvre une pratique')
        plans = next(p for p in carto if 'géoréférencés' in p['pratique'])
        s.assertEqual(plans['statut'], 'À prévoir', 'les plans réels des terminaux ne sont pas dans la maquette')
        s.assertEqual(len({p['pratique'] for p in pilotage.PRATIQUES}), len(pilotage.PRATIQUES), 'pas de pratique en double')
        s.assertTrue(all(p.get('controle') for p in carto), 'chaque pratique ajoutée dit si sa source a été lue ou reste à confirmer')


if __name__ == '__main__': unittest.main()
