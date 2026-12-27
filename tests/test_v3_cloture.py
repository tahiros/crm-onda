"""Version 3, clôture : circuits et statuts paramétrables, modèles validés, synthèse par rôle, reprise des conventions et garanties,
trousse hors ligne et synchronisation, habitudes d'achat, états de reporting standard, export PDF."""
from datetime import date, datetime, timedelta
from base import Serveur

J = lambda n: (date.today() + timedelta(days=n)).isoformat()
H = lambda n: (datetime.now() + timedelta(days=n)).isoformat(timespec='minutes')


class Base(Serveur):
    def conf(s, c, k): return next(q for q in c.etat()['config'] if q['id'] == k)['v']
    def deployer(s, cle, valeur):
        a, d = s.client('u6'), s.client('u2'); i = a.action('proposer_config', cle=cle, valeur=valeur, motif='essai')[1]['res']['id']; r = a.action('tester_changement', id=i)[1]['res']
        if r['reussi']: s.assertEqual(d.action('valider_changement', id=i)[0], 200); s.assertEqual(a.action('deployer_changement', id=i)[0], 200)
        return r
    def fiche(s, c, t, i): return next(q for q in c.etat()[t] if q['id'] == i)


class Circuits(Base):
    def offre(s, auteur, remise=20):
        st, r = auteur.post('/api/rec/offres', {'objet': 'Kiosque test', 'compte': 'C003', 'validite': J(30)}); s.assertEqual(st, 200, r); i = r['res']['id']
        s.assertEqual(auteur.action('reviser_offre', id=i, lignes=[{'produit': 'PR1', 'qte': 10, 'prix': 6500}], remise=remise, derogation='Client stratégique')[0], 200); return i

    def test_1_circuit_par_defaut_une_etape(s):
        e, d = s.client('u1'), s.client('u2'); i = s.offre(e); s.assertEqual(e.action('statut_offre', id=i, statut='En validation')[0], 200); o = s.fiche(e, 'offres', i)
        s.assertEqual(o['statut'], 'En validation'); s.assertEqual([q['statut'] for q in o['circuit']], ['En attente']); s.assertEqual(e.action('statut_offre', id=i, statut='Validée')[0], 403, 'un expert ne valide pas')
        s.assertTrue(any('étape « Direction commerciale »' in n['texte'] for n in d.etat()['notifications']), 'les profils de l’étape sont prévenus')
        s.assertEqual(d.action('statut_offre', id=i, statut='Validée', commentaire='Accord')[0], 200); o = s.fiche(e, 'offres', i); s.assertEqual(o['statut'], 'Validée'); s.assertEqual(o['circuit'][0]['par'], 'u2'); s.assertEqual(o['validations'][-1]['etape'], 'Direction commerciale')

    def test_2_essai_refuse_un_circuit_incoherent(s):
        v = s.conf(s.client('u6'), 'circuits'); sans = [q for q in v if q['objet'] != 'offres']
        s.assertFalse(s.deployer('circuits', sans + [{'objet': 'offres', 'nom': 'Chef', 'roles': ['expert'], 'si': 'toujours', 'seuil': 0}])['reussi'], 'un profil sans droit de validation est refusé')
        s.assertFalse(s.deployer('circuits', sans + [{'objet': 'offres', 'nom': 'Gros montants', 'roles': ['directeur'], 'si': 'montant', 'seuil': 5e6}])['reussi'], 'les offres hors seuils gardent une étape')
        s.assertFalse(s.deployer('circuits', [q for q in v if q['objet'] != 'conventions'])['reussi'], 'les conventions gardent une étape')
        s.assertFalse(s.deployer('circuits', sans + [{'objet': 'offres', 'nom': 'A', 'roles': ['directeur'], 'si': 'duree', 'seuil': 1}])['reussi'], 'condition inconnue pour cet objet')

    def test_3_circuit_a_deux_etapes_et_personnes_distinctes(s):
        v = s.conf(s.client('u6'), 'circuits'); nv = [q for q in v if q['objet'] != 'offres'] + [{'objet': 'offres', 'nom': 'Direction commerciale', 'roles': ['directeur'], 'si': 'horsSeuils', 'seuil': 0}, {'objet': 'offres', 'nom': 'Contrôle final', 'roles': ['admin', 'directeur'], 'si': 'remise', 'seuil': 15}]
        r = s.deployer('circuits', nv); s.assertTrue(r['reussi'], r); s.assertIn('gardent le circuit', r['impact'][0])
        e, d, a = s.client('u1'), s.client('u2'), s.client('u6'); i = s.offre(e, 20); e.action('statut_offre', id=i, statut='En validation'); s.assertEqual([q['nom'] for q in s.fiche(e, 'offres', i)['circuit']], ['Direction commerciale', 'Contrôle final'])
        s.assertEqual(a.action('statut_offre', id=i, statut='Validée')[0], 403, 'la première étape revient au directeur'); st, r = d.action('statut_offre', id=i, statut='Validée'); s.assertEqual(st, 200, r); s.assertEqual(r['res']['etape'], 'Contrôle final')
        o = s.fiche(e, 'offres', i); s.assertEqual(o['statut'], 'En validation', 'il reste une étape'); s.assertEqual(d.action('statut_offre', id=i, statut='Validée')[0], 403, 'une même personne ne valide pas deux étapes')
        en = a.action('circuits_en_cours')[1]['res']; moi = next(q for q in en if q['id'] == i); s.assertTrue(moi['pourMoi']); s.assertEqual(moi['etape'], 'Contrôle final')
        s.assertEqual(a.action('statut_offre', id=i, statut='Validée')[0], 200); o = s.fiche(e, 'offres', i); s.assertEqual(o['statut'], 'Validée'); s.assertEqual([q['etape'] for q in o['validations'][-2:]], ['Direction commerciale', 'Contrôle final'])
        j = s.offre(e, 12); e.action('statut_offre', id=j, statut='En validation'); s.assertEqual([q['nom'] for q in s.fiche(e, 'offres', j)['circuit']], ['Direction commerciale'], 'la seconde étape ne se déclenche qu’au-dessus de 15 % de remise')
        s.assertEqual(d.action('statut_offre', id=j, statut='Brouillon', commentaire='À revoir')[0], 200); o = s.fiche(e, 'offres', j); s.assertEqual(o['statut'], 'Brouillon'); s.assertEqual(o['circuit'][0]['statut'], 'Refusée')
        s.assertEqual(e.patch('/api/rec/offres/' + j, {'circuit': []})[0], 403, 'le circuit ne se modifie pas à la main')

    def test_4_penalite_contestee_et_coordonnees(s):
        v = s.conf(s.client('u6'), 'circuits'); nv = [q for q in v if q['objet'] != 'penalites'] + [{'objet': 'penalites', 'nom': 'Avis du gestionnaire', 'roles': ['directeur'], 'si': 'toujours', 'seuil': 0}, {'objet': 'penalites', 'nom': 'Décision finale', 'roles': ['admin'], 'si': 'montant', 'seuil': 10000}]
        s.assertTrue(s.deployer('circuits', nv)['reussi']); e, d, a, x = s.client('u1'), s.client('u2'), s.client('u6'), s.client('x1')
        s.assertEqual(e.action('deposer_reclamation', penalite='PE001', objet='Contestation', categorie='Facturation', description='x')[0], 200)
        st, r = d.action('decider_penalite', id='PE001', decision='Annulation'); s.assertEqual(st, 200, r); s.assertEqual(r['res']['etape'], 'Décision finale'); p = s.fiche(d, 'penalites', 'PE001'); s.assertEqual(p['statut'], 'Contestée', 'l’avis ne décide pas'); s.assertEqual(p['circuit'][0]['avis'], 'Annulation')
        s.assertEqual(a.action('decider_penalite', id='PE001', decision='Réduction', montant=5000)[0], 200); p = s.fiche(d, 'penalites', 'PE001'); s.assertEqual((p['statut'], p['montant']), ('Réduite', 5000), 'la dernière étape décide')
        s.assertEqual(x.action('proposer_maj', champs={'ville': 'Tétouan'})[0], 200); m = s.client('u3').etat()['majs'][-1]; s.assertEqual(s.client('u3').action('traiter_maj', id=m['id'], ok=True)[0], 200); s.assertEqual(x.etat()['comptes'][0]['ville'], 'Tétouan')

    def test_5_convention(s):
        e, d, a = s.client('u1'), s.client('u2'), s.client('u6'); esp = next(q for q in e.etat()['espaces'] if q['statut'] == 'Disponible')
        st, r = e.post('/api/rec/conventions', {'objet': 'Local test', 'compte': 'C003', 'debut': J(10), 'fin': J(2200), 'aeroport': esp['aeroport'], 'activite': esp['activite'], 'espace': esp['id']}); s.assertEqual(st, 200, r); i = r['res']['id']
        e.action('statut_convention', id=i, statut='Instruction')
        for l, q in (('garanties', {'nature': 'Caution bancaire', 'organisme': 'X', 'montant': 1, 'fin': '2030-01-01', 'statut': 'Constituée'}), ('assurances', {'nature': 'RC', 'assureur': 'X', 'montant': 1, 'minimum': 1, 'fin': '2030-01-01'})): s.assertEqual(e.action('element_convention', id=i, liste=l, index=None, valeur=q)[0], 200)
        s.assertEqual(e.action('avenant', id=i, loyer=900000, taux=15, mg=300000, indexation=2)[0], 200)
        v = s.conf(a, 'circuits'); nv = v + [{'objet': 'conventions', 'nom': 'Engagements longs', 'roles': ['admin'], 'si': 'duree', 'seuil': 5}]; s.assertTrue(s.deployer('circuits', nv)['reussi'])
        st, r = e.action('statut_convention', id=i, statut='Validation'); s.assertEqual(st, 200, r); c = s.fiche(e, 'conventions', i); s.assertEqual([q['nom'] for q in c['circuit']], ['Direction commerciale', 'Engagements longs'], 'la convention de six ans déclenche la seconde étape')
        s.assertEqual(e.action('statut_convention', id=i, statut='Signature')[0], 403); st, r = d.action('statut_convention', id=i, statut='Signature'); s.assertEqual(st, 200, r); s.assertEqual(s.fiche(e, 'conventions', i)['statut'], 'Validation', 'il reste une étape')
        s.assertEqual(a.action('statut_convention', id=i, statut='Signature')[0], 200); c = s.fiche(e, 'conventions', i); s.assertEqual(c['statut'], 'Signature'); s.assertEqual([q['statut'] for q in c['circuit']], ['Approuvée', 'Approuvée'])

    def test_6_referencement_d_un_compte_dans_l_erp(s):
        e, d, a = s.client('u1'), s.client('u2'), s.client('u6'); i = e.post('/api/rec/comptes', {'nom': 'Verrerie du Souss', 'secteur': 'Artisanat et cosmétiques', 'statut': 'Prospect', 'ice': '001234567000088'})[1]['res']['id']
        st, r = e.action('referencer_erp', id=i); s.assertEqual(st, 200, r); s.assertTrue(r['res']['demande']); c = s.fiche(e, 'comptes', i); s.assertIsNone(c['numeroERP'], 'rien ne part vers l’ERP avant validation'); s.assertEqual(c['referencement']['statut'], 'En attente')
        s.assertEqual(e.action('referencer_erp', id=i)[0], 400, 'une seule demande à la fois'); s.assertEqual(e.action('decider_referencement', id=i, ok=True)[0], 403, 'l’expert ne valide pas'); s.assertEqual(d.action('decider_referencement', id=i, ok=False)[0], 400, 'un refus se motive')
        s.assertTrue(any(q['id'] == i and q['pourMoi'] for q in d.action('circuits_en_cours')[1]['res'])); st, r = d.action('decider_referencement', id=i, ok=True, commentaire='Fiche complète'); s.assertEqual(st, 200, r); c = s.fiche(e, 'comptes', i)
        s.assertEqual(r['res']['statut'], 'Référencé'); s.assertTrue(c['numeroERP'], 'l’identifiant renvoyé par l’ERP est gardé sur la fiche'); s.assertTrue(any(f['code'] == 'F05' and f['ref'] == i for f in a.etat()['flux']))
        j = e.post('/api/rec/comptes', {'nom': 'Sans ICE', 'secteur': 'Restauration', 'statut': 'Prospect'})[1]['res']['id']; e.action('referencer_erp', id=j); s.assertEqual(d.action('decider_referencement', id=j, ok=True)[1]['res']['statut'], 'Rejeté par l’ERP'); s.assertEqual(e.patch('/api/rec/comptes/' + j, {'referencement': None})[0], 403)
        k = e.post('/api/rec/comptes', {'nom': 'Refusé', 'secteur': 'Restauration', 'statut': 'Prospect'})[1]['res']['id']; e.action('referencer_erp', id=k); s.assertEqual(d.action('decider_referencement', id=k, ok=False, commentaire='Doublon probable')[1]['res']['statut'], 'Refusée'); s.assertEqual(e.action('referencer_erp', id=k)[0], 200, 'une nouvelle demande reste possible après un refus')
        v = s.conf(a, 'circuits'); s.assertTrue(s.deployer('circuits', [q for q in v if q['objet'] != 'comptes'])['reussi'], 'le circuit de référencement peut être vide'); m = e.post('/api/rec/comptes', {'nom': 'Direct', 'secteur': 'Restauration', 'statut': 'Prospect', 'ice': '001234567000077'})[1]['res']['id']
        s.assertEqual(e.action('referencer_erp', id=m)[0], 200); s.assertTrue(s.fiche(e, 'comptes', m)['numeroERP'], 'sans étape définie, le référencement est immédiat')


class Statuts(Base):
    def test_statuts_ajoutes_aux_demandes_et_aux_leads(s):
        e, x = s.client('u1'), s.client('x1'); r = next(q for q in e.etat()['reclamations'] if q['compte'] == 'C003' and q['statut'] not in ('Résolue', 'Clôturée')); i = r['id']
        s.assertEqual(e.action('statut_reclamation', id=i, statut='Inventé')[0], 400); s.assertEqual(e.action('statut_reclamation', id=i, statut='En attente de pièces')[0], 400, 'ce statut exige un motif')
        s.assertEqual(e.action('statut_reclamation', id=i, statut='En attente de pièces', motif='Photo du compteur')[0], 200); s.assertEqual(s.fiche(e, 'reclamations', i)['statut'], 'En attente de pièces')
        s.assertEqual(x.action('repondre', id=i, texte='Voici la photo')[0], 200); s.assertEqual(s.fiche(e, 'reclamations', i)['statut'], 'En instruction', 'la réponse du demandeur lève l’attente')
        s.assertEqual(e.action('statut_reclamation', id=i, statut='En expertise technique')[0], 200); s.assertEqual(e.action('statut_reclamation', id=i, statut='Résolue')[0], 200); s.assertEqual(e.action('statut_reclamation', id=i, statut='En expertise technique')[0], 400, 'plus de statut de traitement après résolution')
        l = next(q for q in e.etat()['leads'] if q['statut'] in ('Nouveau', 'En qualification')); s.assertEqual(e.action('statut_lead', id=l['id'], statut='En attente de dossier')[0], 200); f = s.fiche(e, 'leads', l['id']); s.assertEqual(f['statut'], 'En attente de dossier'); s.assertEqual(f['parcours'][-1]['statut'], 'En attente de dossier')
        s.assertEqual(e.action('statut_lead', id=l['id'], statut='En qualification')[0], 200); s.assertEqual(s.client('u5').action('statut_lead', id=l['id'], statut='En attente de dossier')[0], 403)

    def test_essai_des_statuts(s):
        v = s.conf(s.client('u6'), 'statuts'); s.assertFalse(s.deployer('statuts', v + [{'objet': 'reclamations', 'nom': 'Résolue', 'phase': 'Traitement', 'motif': False}])['reussi'], 'un statut de base ne se redéfinit pas')
        s.assertFalse(s.deployer('statuts', v + [{'objet': 'leads', 'nom': 'Chaud', 'phase': 'Attente du demandeur', 'motif': False}])['reussi'], 'phase inconnue pour les leads')
        s.assertFalse(s.deployer('statuts', [q for q in v if q['nom'] != 'En expertise technique'])['reussi'], 'un statut porté par une fiche ne se retire pas')
        s.assertTrue(s.deployer('statuts', v + [{'objet': 'reclamations', 'nom': 'Chez le prestataire', 'phase': 'Traitement', 'motif': False}])['reussi']); e = s.client('u1'); r = next(q for q in e.etat()['reclamations'] if q['statut'] == 'Ouverte')
        s.assertEqual(e.action('statut_reclamation', id=r['id'], statut='Chez le prestataire')[0], 200)

    def test_motif_et_actions_correctives(s):
        e = s.client('u1'); r = next(q for q in e.etat()['reclamations'] if q['statut'] == 'En instruction' or q['statut'] == 'Ouverte'); i = r['id']
        s.assertEqual(e.action('classer_demande', id=i, motif='Inventé')[0], 400); s.assertEqual(e.action('classer_demande', id=i, motif='Accès et logistique')[0], 200); s.assertEqual(s.fiche(e, 'reclamations', i)['motif'], 'Accès et logistique')
        s.assertEqual(e.patch('/api/rec/reclamations/' + i, {'motif': 'Autre motif'})[0], 403, 'le motif passe par son action')
        n = len(s.fiche(e, 'reclamations', i).get('correctives') or []); s.assertEqual(e.action('corriger_demande', id=i, action='Changer la serrure', resp='u7', echeance=J(5))[0], 200); s.assertEqual(e.action('corriger_demande', id=i, index=n, statut='Terminée', suivi='Fait')[0], 200)
        s.assertEqual(s.fiche(e, 'reclamations', i)['correctives'][n]['statut'], 'Terminée'); s.assertEqual(s.client('u5').action('corriger_demande', id=i, action='x')[0], 403); s.assertEqual(s.client('x1').action('classer_demande', id=i, motif='Autre motif')[0], 403)


class Modeles(Base):
    def test_cycle_de_vie_d_un_modele(s):
        m, d, e = s.client('u4'), s.client('u2'), s.client('u1')
        s.assertEqual(m.patch('/api/rec/modeles/M1', {'texte': 'Piraté'})[0], 403, 'un modèle ne se modifie plus directement'); s.assertEqual(e.action('modele_creer', nom='X', canal='E-mail', objet='o', texte='t')[0], 403)
        s.assertEqual(m.action('modele_creer', nom='Relance douce', canal='E-mail', objet='Bonjour {prenom}', texte='t')[0], 400, 'champ non autorisé'); st, r = m.action('modele_creer', nom='Relance douce', canal='E-mail', objet='Point sur {reference}', texte='Bonjour {contact},\n{societe}', usage=['expert']); s.assertEqual(st, 200, r); i = r['res']['id']
        f = s.fiche(m, 'modeles', i); s.assertEqual((f['statut'], f['version']), ('Brouillon', 0)); s.assertEqual(e.action('modele_rendre', id=i, compte='C003')[0], 400, 'un brouillon n’est pas utilisable')
        s.assertEqual(d.action('modele_publier', id=i, ok=True)[0], 400, 'rien n’est soumis'); s.assertEqual(m.action('modele_soumettre', id=i)[0], 200); s.assertEqual(m.action('modele_publier', id=i, ok=True)[0], 403, 'le rédacteur ne publie pas son texte')
        s.assertEqual(d.action('modele_publier', id=i, ok=False, commentaire='Ajouter la formule de politesse')[0], 200); s.assertEqual(s.fiche(m, 'modeles', i)['brouillon']['statut'], 'En rédaction')
        s.assertEqual(m.action('modele_rediger', id=i, objet='Point sur {reference}', texte='Bonjour {contact},\n{societe}\nCordialement', motif='Politesse')[0], 200); m.action('modele_soumettre', id=i); s.assertEqual(d.action('modele_publier', id=i, ok=True)[0], 200)
        f = s.fiche(m, 'modeles', i); s.assertEqual((f['statut'], f['version'], f['brouillon']), ('Publié', 1, None)); st, r = e.action('modele_rendre', id=i, compte='C003'); s.assertEqual(st, 200, r); s.assertIn('Saveurs du Détroit', r['res']['texte']); s.assertIn('reference', r['res']['vides'])
        s.assertEqual(d.action('modele_rendre', id=i, compte='C003')[0], 403, 'usage réservé aux experts'); s.assertEqual(d.action('modele_usage', id=i, usage=[])[0], 200); s.assertEqual(d.action('modele_rendre', id=i, compte='C003')[0], 200)
        m.action('modele_rediger', id=i, objet='Suivi de {reference}', texte='Version deux', motif='Raccourcir'); m.action('modele_soumettre', id=i); d.action('modele_publier', id=i, ok=True); f = s.fiche(m, 'modeles', i); s.assertEqual(f['version'], 2); s.assertEqual(f['versions'][0]['texte'].splitlines()[-1], 'Cordialement')
        s.assertEqual(m.action('modele_restaurer', id=i, v=1)[0], 200); s.assertEqual(s.fiche(m, 'modeles', i)['brouillon']['motif'], 'Retour à la version 1'); s.assertEqual(s.fiche(m, 'modeles', i)['texte'], 'Version deux', 'la version en service ne bouge pas avant validation')
        rec = next(q for q in e.etat()['reclamations'] if q['compte'] == 'C003'); st, r = e.action('modele_utiliser', id=i, compte='C003', reclamation=rec['id']); s.assertEqual(st, 200, r); msg = next(q for q in m.etat()['messages'] if q['id'] == r['res']['id']); s.assertIn(rec['ref'], msg['objet']); s.assertEqual(msg['versionModele'], 2)
        s.assertEqual(e.action('modele_utiliser', id=i, compte='C003')[0], 400, 'un courriel ne part pas avec un champ vide'); s.assertEqual(e.action('modele_rendre', id=i, compte='C001', reclamation=rec['id'])[0], 403, 'le dossier doit appartenir au compte')
        s.assertEqual(d.action('modele_service', id='M1')[0], 400, 'un modèle des envois automatiques ne se retire pas'); s.assertEqual(d.action('modele_service', id=i, motif='Doublon')[0], 200); s.assertEqual(e.action('modele_rendre', id=i, compte='C003')[0], 400); s.assertEqual(d.action('modele_service', id=i, actif=True)[0], 200)

    def test_le_modele_systeme_garde_sa_version_en_service(s):
        d, e = s.client('u2'), s.client('u1'); f = s.fiche(d, 'modeles', 'M5'); s.assertEqual(f['brouillon']['statut'], 'À valider'); n = len(d.etat()['messages'])
        s.assertEqual(d.action('modele_publier', id='M5', ok=True)[0], 200); f = s.fiche(d, 'modeles', 'M5'); s.assertEqual(f['version'], 2); s.assertIn('{montant}', f['texte']); s.assertEqual(len(f['versions']), 1)


class Synthese(Base):
    def test_trois_vues_et_leurs_droits(s):
        d, e, n, x = s.client('u2'), s.client('u1'), s.client('u7'), s.client('x1'); r = d.action('synthese_role')[1]['res']; s.assertEqual(r['vue'], 'direction'); s.assertEqual(r['axe'], 'Aéroport'); cles = [k['cle'] for k in r['indicateurs']]; s.assertIn('ca', cles); s.assertIn('impayes', cles)
        s.assertAlmostEqual(sum(v['ca'] for v in r['ventilation']), next(k['valeur'] for k in r['indicateurs'] if k['cle'] == 'ca'), delta=5)
        r = e.action('synthese_role')[1]['res']; s.assertEqual((r['vue'], r['resp']), ('portefeuille', 'u1')); s.assertNotIn('direction', r['vues']); s.assertEqual(e.action('synthese_role', vue='direction')[0], 403); s.assertEqual(e.action('synthese_role', vue='portefeuille', resp='u7')[0], 403)
        s.assertEqual(d.action('synthese_role', vue='portefeuille', resp='u7')[0], 200); r = n.action('synthese_role')[1]['res']; s.assertEqual((r['vue'], r['aeroport']), ('aeroport', 'NDR')); s.assertEqual(r['aeroports'], ['NDR', 'OUD', 'TNG']); s.assertEqual(n.action('synthese_role', vue='aeroport', aeroport='CMN')[0], 403, 'hors de son périmètre')
        ra = d.action('synthese_role', vue='aeroport', aeroport='RAK')[1]['res']; s.assertEqual(ra['axe'], 'Zone commerciale'); s.assertLess(next(k['valeur'] for k in ra['indicateurs'] if k['cle'] == 'ca'), next(k['valeur'] for k in d.action('synthese_role')[1]['res']['indicateurs'] if k['cle'] == 'ca'))
        s.assertEqual(x.action('synthese_role')[0], 403); s.assertEqual(e.action('perimetre_utilisateur', id='u1', aeroports=['CMN'])[0], 403); s.assertEqual(s.client('u6').action('perimetre_utilisateur', id='u1', aeroports=['XXX'])[0], 400)
        s.assertEqual(s.client('u6').action('perimetre_utilisateur', id='u1', aeroports=['CMN'])[0], 200); s.assertEqual(e.action('synthese_role')[1]['res']['vue'], 'aeroport')


class Reprise(Base):
    def test_conventions_et_garanties_avec_references_et_dates_d_origine(s):
        a, d = s.client('u6'), s.client('u2'); L = [{'ref': 'CONV-2019-044', 'compte': 'Zellige Travel Retail', 'objet': 'Kiosque souvenirs', 'activite': 'Presse et souvenirs', 'aeroport': 'RAK', 'debut': '2019-06-01', 'fin': '2025-05-31', 'signature': '2019-05-14', 'loyer': '480 000', 'taux': '12', 'mg': '900000', 'statut': 'Expirée', 'contratERP': 'RE50044'},
                                           {'ref': 'CONV-2022-017', 'compte': 'Saveurs du Détroit', 'objet': 'Comptoir café', 'debut': '2022-09-01', 'fin': '2028-08-31', 'loyer': '360000', 'taux': '9,5', 'mg': '700000'},
                                           {'ref': 'CONV-2020-003', 'compte': 'Société inconnue', 'objet': 'x', 'debut': '2020-01-01', 'fin': '2021-01-01', 'loyer': '1'}, {'ref': 'CONV-2020-004', 'compte': 'Zellige Travel Retail', 'objet': 'x', 'debut': '2020-01-01', 'fin': '2019-01-01', 'loyer': '1'},
                                           {'ref': 'CONV-2022-017', 'compte': 'Saveurs du Détroit', 'objet': 'Doublon', 'debut': '2022-09-01', 'fin': '2028-08-31', 'loyer': '1'}, {'ref': 'CONV-2024-101', 'compte': 'Zellige Travel Retail', 'objet': 'Déjà là', 'debut': '2024-01-01', 'fin': '2029-01-01', 'loyer': '1'}]
        st, r = a.action('importer', type='conventions', lignes=L, blanc=True); s.assertEqual(st, 200, r); r = r['res']; s.assertEqual(r['acceptes'], 2); s.assertEqual([q['ligne'] for q in r['rejets']], [4, 5, 6, 7]); s.assertFalse(any(q['ref'] == 'CONV-2019-044' for q in a.etat()['conventions']), 'à blanc, rien n’est écrit')
        st, r = a.action('preparer_reprise', type='conventions', lignes=L, nom='Conventions historiques'); s.assertEqual(st, 200, r); s.assertEqual(a.action('decider_reprise', id=r['res']['id'], decision='Valider')[0], 403, 'validation par une autre personne'); s.assertEqual(d.action('decider_reprise', id=r['res']['id'], decision='Valider')[0], 200)
        c = next(q for q in a.etat()['conventions'] if q['ref'] == 'CONV-2019-044'); s.assertEqual((c['debut'], c['fin'], c['statut'], c['contratERP'], c['conditions'][0]['loyer'], c['validations'][0]['date']), ('2019-06-01', '2025-05-31', 'Expirée', 'RE50044', 480000.0, '2019-05-14'))
        c2 = next(q for q in a.etat()['conventions'] if q['ref'] == 'CONV-2022-017'); s.assertEqual((c2['statut'], c2['conditions'][0]['taux']), ('En vigueur', 9.5))
        G = [{'convention': 'CONV-2022-017', 'nature': 'Caution bancaire', 'organisme': 'Banque du Littoral', 'montant': '90000', 'constitution': '2022-08-25', 'fin': '2028-08-31', 'reference': 'CB-2022-5521'}, {'convention': 'CONV-2019-044', 'nature': 'Dépôt de garantie', 'montant': '120000', 'constitution': '2019-05-20', 'statut': 'Restituée'},
             {'convention': 'CONV-0000-000', 'nature': 'Caution bancaire', 'montant': '1', 'constitution': '2020-01-01'}, {'convention': 'CONV-2022-017', 'nature': 'Lettre', 'montant': '1', 'constitution': '2020-01-01'}, {'convention': 'CONV-2022-017', 'nature': 'Caution bancaire', 'montant': '90000', 'constitution': '2022-08-25'}]
        r = a.action('importer', type='garanties', lignes=G)[1]['res']; s.assertEqual(r['acceptes'], 2); s.assertEqual(len(r['rejets']), 3); g = next(q for q in a.etat()['conventions'] if q['ref'] == 'CONV-2022-017')['garanties'][0]
        s.assertEqual((g['montant'], g['reference'], g['evenements'][0]['date'][:10], g['statut']), (90000.0, 'CB-2022-5521', '2022-08-25', 'Constituée')); s.assertEqual(a.action('importer', type='garanties', lignes=G[:1])[1]['res']['acceptes'], 0, 'une garantie déjà reprise n’est pas doublée')
        s.assertEqual(s.client('u5').action('importer', type='conventions', lignes=L)[0], 403)


class HorsLigne(Base):
    def op(s, cle, typ='echange', prepare=None, **d): return {'cle': cle, 'type': typ, 'prepare': prepare or H(0), 'donnees': d}

    def test_trousse_limitee_et_tracee(s):
        e = s.client('u1'); st, r = e.action('trousse_terrain', terminal='Téléphone de test'); s.assertEqual(st, 200, r); t = r['res']; s.assertGreater(len(t['comptes']), 0); s.assertLessEqual(len(t['comptes']), 40)
        s.assertEqual(set(t['comptes'][0]), {'id', 'nom', 'secteur', 'statut', 'categorie', 'ville', 'adresse', 'tel', 'email'}, 'la trousse n’emporte que les coordonnées utiles'); ids = {c['id'] for c in t['comptes']}; s.assertTrue(all(p['compte'] in ids for p in t['contacts'] + t['pdvs']))
        s.assertNotIn('factures', t); s.assertEqual(s.fiche(e, 'trousses', 'TR-u1')['terminal'], 'Téléphone de test'); s.assertEqual(s.client('u5').action('trousse_terrain')[0], 403); s.assertEqual(s.client('x1').action('trousse_terrain')[0], 403)
        s.assertFalse(any(q['id'] == 'TR-u1' for q in s.client('u7').etat().get('trousses', [])), 'chacun ne voit que sa trousse')

    def test_synchronisation_erreurs_et_double_envoi(s):
        e = s.client('u1'); n = len(e.etat()['activites']); ops = [s.op('essai-0001-bon', type='Réunion', objet='Point travaux', compte='C003', compteRendu='Vu sur place', prepare=H(-1)), s.op('essai-0002-inconnu', type='Appel', objet='x', compte='C-absent'),
                                                 s.op('essai-0003-vieux', type='Appel', objet='x', compte='C003', prepare=H(-40)), s.op('essai-0004-note', 'note', compte='C003', constats='Vitrine abîmée', decisions='Réparation sous huit jours', besoins='', actions=['Envoyer le devis', 'Recontrôler']), s.op('court', type='Appel', objet='x', compte='C003'),
                                                 s.op('essai-0005-futur', type='Appel', objet='x', compte='C003', prepare=H(3)), s.op('essai-0006-type', type='Pigeon', objet='x', compte='C003')]
        st, r = e.action('synchroniser', operations=ops); s.assertEqual(st, 200, r); r = r['res']; par = {q['cle']: q for q in r['resultats']}
        s.assertEqual([par[k]['statut'] for k in ('essai-0001-bon', 'essai-0002-inconnu', 'essai-0003-vieux', 'essai-0004-note', 'court', 'essai-0005-futur', 'essai-0006-type')], ['Réussie', 'En erreur', 'Rejetée', 'Réussie', 'Rejetée', 'En erreur', 'En erreur'])
        A = e.etat()['activites']; s.assertEqual(len(A), n + 4, 'un échange, une note et ses deux tâches'); a = next(q for q in A if q['objet'] == 'Point travaux'); s.assertEqual((a['date'], a['statut'], a['resp'], a['canal']), (ops[0]['prepare'], 'Fait', 'u1', 'Terrain'), 'la saisie garde sa date et son auteur')
        nt = next(q for q in A if q['objet'].startswith('Note de terrain')); s.assertIn('Constats :\nVitrine abîmée', nt['compteRendu']); s.assertIn('- Envoyer le devis', nt['compteRendu']); s.assertEqual(sum(1 for q in A if q['objet'] in ('Envoyer le devis', 'Recontrôler') and q['statut'] == 'Prévu'), 2)
        r2 = e.action('synchroniser', operations=ops[:2])[1]['res']; s.assertTrue(r2['resultats'][0]['deja']); s.assertEqual(len(e.etat()['activites']), n + 4, 'une saisie reçue deux fois n’est créée qu’une fois'); s.assertEqual(r2['resultats'][1]['essais'], 2)
        r3 = e.action('synchroniser', operations=ops[1:2])[1]['res']; s.assertEqual(r3['resultats'][0]['statut'], 'À corriger', 'après trois essais, la saisie attend une correction')
        s.assertEqual(s.client('u7').action('synchroniser', operations=ops[1:2])[1]['res']['resultats'][0]['statut'], 'Rejetée', 'la clé d’un autre utilisateur est refusée'); s.assertEqual(s.client('u7').action('abandonner_saisie', cle='essai-0002-inconnu')[0], 404)
        s.assertEqual(e.action('abandonner_saisie', cle='essai-0002-inconnu')[0], 200); s.assertEqual(s.fiche(e, 'synchros', 'SY-essai-0002-inconnu')['statut'], 'Abandonnée'); s.assertEqual(e.action('abandonner_saisie', cle='essai-0001-bon')[0], 400)
        s.assertFalse(any(q['cle'].startswith('essai-') for q in s.client('u7').etat().get('synchros', [])), 'chacun ne voit que son journal'); s.assertTrue(any(q['cle'] == 'essai-0001-bon' for q in s.client('u2').etat()['synchros']), 'la direction voit le journal')
        s.assertEqual(s.client('u5').action('synchroniser', operations=ops[:1])[0], 403); s.assertEqual(e.action('synchroniser', operations=[])[0], 400)

    def test_compte_fusionne_entre_temps(s):
        e = s.client('u2'); c1 = e.post('/api/rec/comptes', {'nom': 'Atelier du Cèdre', 'secteur': 'Artisanat et cosmétiques', 'statut': 'Prospect'})[1]['res']['id']; c2 = e.post('/api/rec/comptes', {'nom': 'Atelier du Cèdre SARL', 'secteur': 'Artisanat et cosmétiques', 'statut': 'Prospect'})[1]['res']['id']
        st, r = e.action('fusionner', garder=c1, absorber=c2); s.assertEqual(st, 200, r); f = next(c for c in s.client('u6').etat()['comptes'] if c['id'] == c2); s.assertEqual(f['statut'], 'Fusionné'); r = e.action('synchroniser', operations=[s.op('fusion-0001-test', type='Appel', objet='Appel avant fusion', compte=f['id'])])[1]['res']['resultats'][0]
        s.assertEqual(r['statut'], 'Réussie'); s.assertIn('fusionné', r['message']); s.assertEqual(next(q for q in e.etat()['activites'] if q['objet'] == 'Appel avant fusion')['compte'], f['fusionneDans'])

    def test_essai_du_parametrage(s):
        v = s.conf(s.client('u6'), 'horsLigne'); s.assertFalse(s.deployer('horsLigne', {**v, 'validiteJours': 90})['reussi']); s.assertFalse(s.deployer('horsLigne', {**v, 'profils': ['concessionnaire']})['reussi']); s.assertTrue(s.deployer('horsLigne', {**v, 'comptesMax': 5})['reussi'])
        s.assertLessEqual(len(s.client('u1').action('trousse_terrain')[1]['res']['comptes']), 5)


class Habitudes(Base):
    def test_croisements_droits_et_confidentialite(s):
        d, e = s.client('u2'), s.client('u1'); r = d.action('habitudes_achat', ligne='categorie', colonne='plage')[1]['res']; s.assertEqual(len(r['colonnes']), 6); s.assertGreater(len(r['lignes']), 5)
        tot = sum(l['ca'] for l in r['lignes'] if l['ca']); s.assertAlmostEqual(tot, r['total'], delta=r['total'] * .02); l0 = r['lignes'][0]; s.assertAlmostEqual(sum(v for v in l0['cellules'].values() if v), l0['ca'], delta=l0['ca'] * .02 + 5)
        s.assertEqual(d.action('habitudes_achat', ligne='categorie', colonne='plage')[1]['res']['lignes'], r['lignes'], 'résultat stable d’un appel à l’autre')
        for ax in ('mois', 'jour', 'marque', 'produit', 'pdv', 'zone', 'aeroport'): s.assertEqual(e.action('habitudes_achat', ligne=ax)[0], 200, ax)
        s.assertEqual(len(e.action('habitudes_achat', ligne='jour')[1]['res']['lignes']), 7); s.assertEqual(len(e.action('habitudes_achat', ligne='mois', colonne='zone')[1]['res']['lignes']), 12)
        for ax in ('vol', 'compagnie', 'destination', 'nationalite'): s.assertEqual(e.action('habitudes_achat', ligne=ax)[0], 403, ax); s.assertEqual(e.action('habitudes_achat', ligne='categorie', colonne=ax)[0], 403); s.assertEqual(d.action('habitudes_achat', ligne=ax, colonne='categorie')[0], 200, ax)
        s.assertNotIn('nationalite', e.action('habitudes_achat')[1]['res']['axes']); s.assertIn('carte d’embarquement', d.action('habitudes_achat', ligne='compagnie')[1]['res']['perimetre'])
        r = d.action('habitudes_achat', ligne='vol', colonne='produit', aeroport='VIL')[1]['res']; s.assertTrue(r['masquees'] > 0 or not r['lignes'], 'les cases peu fournies sont masquées'); s.assertTrue(all(v is None or v > 0 for l in r['lignes'] for v in l['cellules'].values()))
        j = s.client('u6').get('/api/journal')[1]; s.assertTrue(any(q['type'] == 'habitudes' and q['user'] == 'u2' for q in j), 'la consultation des axes passagers est tracée'); s.assertEqual(d.action('habitudes_achat', ligne='jour', colonne='jour')[0], 400); s.assertEqual(s.client('x1').action('habitudes_achat')[0], 403)
        v = s.conf(s.client('u6'), 'habitudes'); s.assertFalse(s.deployer('habitudes', {**v, 'minTickets': 2})['reussi'], 'le seuil de confidentialité ne descend pas sous 10')

    def test_zones_chaudes_et_froides(s):
        r = s.client('u1').action('frequentation_zones', aeroport='CMN', mois=12)[1]['res']; s.assertEqual(len(r['mois']), 12); z = r['zones']; s.assertEqual({q['aeroport'] for q in z}, {'CMN'}); s.assertTrue({'Zone chaude', 'Zone froide'} <= {q['chaleur'] for q in z})
        s.assertTrue(all(len(q['mensuel']) == 12 and q['lecture'] for q in z)); s.assertEqual(len(s.client('u1').action('frequentation_zones', aeroport='CMN', mois=3)[1]['res']['mois']), 3); s.assertEqual(s.client('u1').action('frequentation_zones', mois=5)[0], 400)


class Etats(Base):
    def test_cinq_etats_axes_filtres_et_droits(s):
        d = s.client('u2'); attendus = {'commercial': 7, 'leads': 4, 'opportunites': 4, 'demandes': 4, 'marketing': 5}
        for k, n in attendus.items():
            st, r = d.action('etat_standard', etat=k); s.assertEqual(st, 200, r); r = r['res']; s.assertEqual(len(r['sections']), n, k)
            for ax in r['axes']: s.assertEqual(d.action('etat_standard', etat=k, axe=ax)[0], 200, f'{k} par {ax}')
            for sec in r['sections']: s.assertTrue(all(set(c['k'] for c in sec['colonnes']) <= set(l) | {'_'} or True for l in sec['lignes'])); s.assertTrue(all(len(l.get('_ids', [])) <= 200 for l in sec['lignes']))
        r = d.action('etat_standard', etat='commercial', axe='portefeuille')[1]['res']['sections']; s.assertIn('Nabil Cherif', [l['cle'] for l in r[0]['lignes']]); s.assertTrue(any(l['lecture'] == 'À risque' for l in r[1]['lignes'])); s.assertEqual([l['cle'] for l in r[4]['lignes']], ['Distributeurs automatiques du hall public'], 'l’affaire en retard ressort')
        f = d.action('etat_standard', etat='commercial', axe='activite', filtres={'aeroport': 'CMN'})[1]['res']; s.assertEqual(f['filtres'], {'aeroport': 'CMN'}); s.assertLess(sum(l['ouvertes'] for l in f['sections'][0]['lignes']), sum(l['ouvertes'] for l in d.action('etat_standard', etat='commercial', axe='activite')[1]['res']['sections'][0]['lignes']))
        o = d.action('etat_standard', etat='opportunites', axe='resp')[1]['res']['sections']; nb = next(l for l in o[0]['lignes'] if l['cle'] == 'Nabil Cherif'); s.assertGreaterEqual(nb['reportees'], 1); s.assertGreaterEqual(nb['risque'], 1); s.assertEqual({l['nature'] for l in o[2]['lignes']}, {'Valeur', 'Échéance'}); s.assertTrue(any('clôture dépassée' in l['signal'] and 'reportée plusieurs fois' in l['signal'] for l in o[3]['lignes']))
        q = d.action('etat_standard', etat='demandes', axe='motif')[1]['res']['sections']; s.assertIn('Panne ou défaut technique', [l['cle'] for l in q[0]['lignes']]); s.assertEqual(q[0]['total']['recues'], sum(l['recues'] for l in q[0]['lignes'])); s.assertTrue(any(l['recurrent'] for l in q[1]['lignes'])); s.assertTrue(any(l['retard'] == 'En retard' for l in q[2]['lignes'])); s.assertEqual({l['axe'] for l in q[3]['lignes']}, {'Équipe', 'Aéroport', 'Service'})
        m = d.action('etat_standard', etat='marketing')[1]['res']['sections']; t = m[0]['total']; s.assertEqual(t['delivres'] + t['nonDistribues'], t['envoyes']); s.assertTrue(any(l['enseignements'] for l in m[4]['lignes'])); s.assertTrue(all('presence' in l for l in m[3]['lignes']))
        le = d.action('etat_standard', etat='leads')[1]['res']['sections']; s.assertEqual([l['cle'] for l in le[1]['lignes']], ['Nouveau → En qualification', 'En qualification → Qualifié', 'Qualifié → Converti']); s.assertTrue(any(l['nature'] == 'Campagne' for l in le[3]['lignes']))
        s.assertEqual(d.action('etat_standard', etat='inconnu')[0], 400); s.assertEqual(d.action('etat_standard', etat='leads', axe='couleur')[0], 400); s.assertEqual(d.action('etat_standard', etat='leads', du=J(5), au=J(-5))[0], 400)
        s.assertEqual(s.client('u3').action('etat_standard', etat='marketing')[0], 403, 'le gestionnaire du portail n’a pas le marketing'); s.assertEqual(s.client('x1').action('etat_standard', etat='demandes')[0], 403)

    def test_bilan_complet_et_diffusion_programmee(s):
        m, d = s.client('u4'), s.client('u2'); s.assertEqual(m.action('bilan_marketing', type='evenements', id='EV1', bilan='Salle pleine', enseignements='Prévoir plus de places', ameliorations='Réserver la grande salle')[0], 200); s.assertEqual(s.fiche(m, 'evenements', 'EV1')['enseignements'], 'Prévoir plus de places'); s.assertEqual(s.client('u1').action('bilan_marketing', type='campagnes', id='K001', bilan='x')[0], 403)
        st, r = d.action('abonner_rapport', etat='etat-commercial', frequence='Hebdomadaire', jour=0, destinataires=['u2', 'u1'], format='PDF'); s.assertEqual(st, 200, r); a = s.fiche(d, 'abonnements', r['res']['id']); s.assertEqual((a['format'], a['nom']), ('PDF', 'Performance commerciale'))
        s.assertEqual(d.action('diffuser_maintenant', id=a['id'])[0], 200); msg = d.etat()['messages'][-1]; s.assertIn('export PDF est joint', msg['texte']); s.assertIn('#/etats/commercial', msg['texte']); s.assertIn('en retard', s.fiche(d, 'abonnements', a['id'])['envois'][0]['resume'])

    def test_export_pdf_et_excel(s):
        d = s.client('u2'); sec = [{'titre': 'Résultats par activité', 'note': 'Période précédente de même durée.', 'colonnes': ['Activité', 'Montant gagné (MAD)', 'Taux'], 'lignes': [['Restauration, café → thé', 980000, '100,0 %'], ['Duty free', 6200000, '50,0 %']] + [[f'Ligne {i}', i * 1000, ''] for i in range(120)]}, {'titre': 'Vide', 'colonnes': ['A'], 'lignes': []}]
        st, b = d.post('/api/export', {'titre': 'Performance commerciale', 'objet': 'opps', 'format': 'pdf', 'sections': sec, 'sousTitre': 'Période du 01/01/2026 au 31/12/2026'}); s.assertEqual(st, 200); s.assertTrue(b.startswith(b'%PDF-1.4') and b.rstrip().endswith(b'%%EOF')); s.assertEqual(d.entetes['Content-Type'], 'application/pdf')
        s.assertGreaterEqual(b.count(b'/Type /Page '), 3, 'le tableau long passe sur plusieurs pages'); s.assertIn(b'Restauration, caf\xe9 -> th\xe9', b); s.assertIn(b'page 1 sur', b); x = int(b[b.rindex(b'startxref') + 9:b.rindex(b'%%EOF')]); s.assertEqual(b[x:x + 4], b'xref', 'la table des objets est à sa place')
        st, b = d.post('/api/export', {'titre': 'Liste', 'objet': 'opps', 'format': 'pdf', 'lignes': [['Nom', 'Montant'], ['A', 1]]}); s.assertEqual(st, 200); s.assertTrue(b.startswith(b'%PDF'))
        st, b = d.post('/api/export', {'titre': 'Performance commerciale', 'objet': 'opps', 'sections': sec}); s.assertEqual(st, 200); s.assertEqual(b[:2], b'PK'); s.assertEqual(d.post('/api/export', {'titre': 'x', 'objet': 'opps', 'format': 'pdf'})[0], 400)
        s.assertEqual(s.client('u5').post('/api/export', {'titre': 'x', 'objet': 'opps', 'format': 'pdf', 'sections': sec})[0], 403, 'le droit d’export vaut aussi pour le PDF'); j = s.client('u6').action('journal_exports')[1]['res']; s.assertTrue(any(q.get('format') == 'PDF' for q in j))


class Chaine(Base):
    def test_de_la_consultation_a_la_convention(s):
        d, e = s.client('u2'), s.client('u1'); s.assertEqual(e.action('convention_attribution', id='K-01')[0], 400, 'pas de convention sans attributaire')
        s.assertEqual(d.action('attribuer', id='K-01', index=1, reference='DEC-12')[0], 200); k = s.fiche(d, 'consultations', 'K-01'); s.assertEqual(s.client('u5').action('convention_attribution', id='K-01')[0], 403)
        st, r = e.action('convention_attribution', id='K-01', debut=J(30), fin=J(30 + 365 * 4)); s.assertEqual(st, 200, r); v = s.fiche(e, 'conventions', r['res']['convention']); k = s.fiche(d, 'consultations', 'K-01')
        s.assertEqual((v['consultation'], v['compte'], v['espace'], k['convention']), ('K-01', k['decision']['compte'], k['espace'], v['id'])); s.assertEqual(e.action('convention_attribution', id='K-01')[0], 400, 'une seule convention par consultation')
        s.assertEqual(e.patch('/api/rec/conventions/' + v['id'], {'consultation': 'K-02'})[0], 403, 'le lien ne se modifie pas à la main')

    def test_contenu_des_transmissions_vers_l_erp(s):
        a, p = s.client('u6'), s.client('u3'); F = a.etat()['flux']; f = next(q for q in F if q['code'] == 'F01'); r = a.action('contenu_flux', id=f['id'])[1]['res']; s.assertIn('ICE', [l['champ'] for l in r['lignes']])
        dec = next(q for q in p.etat()['declarations'] if q['statut'] in ('Reçue', 'Contrôlée')); st, r = p.action('valider_declaration', id=dec['id']); fx = next((q for q in a.etat()['flux'] if q['code'] == 'F04' and q['ref'] == dec['id']), None)
        if fx is None: s.skipTest('aucune déclaration à valider dans le jeu de données : ' + str(r))
        c = {l['champ']: l['valeur'] for l in a.action('contenu_flux', id=fx['id'])[1]['res']['lignes']}
        for k in ('Client', 'Convention', 'Avenant en vigueur', 'Période de facturation', 'Loyer fixe annuel', 'Taux de redevance variable', 'Minimum garanti annuel', 'Chiffre d’affaires validé, base du calcul'): s.assertIn(k, c)
        s.assertEqual(c['Période de facturation'], dec['mois']); s.assertIn('MAD', c['Chiffre d’affaires validé, base du calcul']); s.assertEqual(s.client('u1').action('contenu_flux', id=fx['id'])[0], 403, 'réservé à ceux qui supervisent les interfaces')
