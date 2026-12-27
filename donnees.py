"""Jeu de données fictif de la maquette. Tout est inventé : sociétés, personnes, montants, trafic."""
import random, math
from datetime import date, datetime, timedelta

ACT = {  # activité: (ca par passager, taux redevance, loyer annuel/m2, surface type, panier moyen)
 'Duty free': (21, .22, 9500, 260, 520), 'Restauration': (9, .14, 5200, 130, 95),
 'Presse et souvenirs': (4.2, .12, 4800, 70, 110), 'Artisanat et cosmétiques': (3.6, .13, 5000, 60, 260),
 'Location de voitures': (5.5, .10, 6800, 24, 1450), 'Change et services financiers': (2.1, .08, 9000, 18, 380),
 'Télécom': (1.8, .10, 7200, 16, 150)}
PROD = {
 'Duty free': [('Parfums', .36, 640), ('Tabac', .22, 380), ('Spiritueux', .17, 310), ('Confiserie', .15, 140), ('Accessoires', .10, 890)],
 'Restauration': [('Boissons chaudes', .27, 32), ('Sandwichs et salades', .30, 68), ('Boissons fraîches', .18, 27), ('Pâtisserie', .13, 35), ('Plats chauds', .12, 118)],
 'Presse et souvenirs': [('Souvenirs', .42, 95), ('Livres et presse', .24, 70), ('Accessoires de voyage', .20, 130), ('Friandises', .14, 28)],
 'Artisanat et cosmétiques': [('Huile d’argan', .38, 180), ('Maroquinerie', .27, 520), ('Céramique', .19, 210), ('Savons et soins', .16, 75)],
 'Location de voitures': [('Citadine', .48, 1050), ('SUV', .33, 2300), ('Options et assurances', .19, 420)],
 'Change et services financiers': [('Commissions de change', .78, 310), ('Cartes prépayées', .22, 200)],
 'Télécom': [('Cartes SIM touristes', .64, 120), ('Recharges data', .24, 80), ('Accessoires mobiles', .12, 190)]}
SAISON = [.82, .80, .92, 1.03, 1.0, 1.02, 1.28, 1.36, 1.04, 1.03, .88, .95]
AER = [('CMN', 'Casablanca Mohammed V', 'Casablanca-Settat', 33.367, -7.590, 890), ('RAK', 'Marrakech Ménara', 'Marrakech-Safi', 31.607, -8.036, 760),
 ('AGA', 'Agadir Al Massira', 'Souss-Massa', 30.325, -9.413, 270), ('TNG', 'Tanger Ibn Battouta', 'Tanger-Tétouan-Al Hoceïma', 35.727, -5.917, 215),
 ('FEZ', 'Fès Saïss', 'Fès-Meknès', 33.927, -4.978, 165), ('RBA', 'Rabat-Salé', 'Rabat-Salé-Kénitra', 34.051, -6.752, 150),
 ('NDR', 'Nador El Aroui', 'Oriental', 34.989, -3.028, 85), ('OUD', 'Oujda Angads', 'Oriental', 34.787, -1.924, 95),
 ('EUN', 'Laâyoune Hassan Ier', 'Laâyoune-Sakia El Hamra', 27.152, -13.219, 28), ('VIL', 'Dakhla', 'Dakhla-Oued Ed-Dahab', 23.718, -15.932, 32)]
COMPTES = [  # nom, secteur, enseigne, categorie, ice
 ('Zellige Travel Retail', 'Duty free', ['Zellige Duty Free'], 'Stratégique'), ('Méridien Boutiques', 'Duty free', ['Méridien Shop'], 'Stratégique'),
 ('Saveurs du Détroit', 'Restauration', ['Le Détroit Café', 'Pain du Port'], 'Stratégique'), ('Tajine Express SARL', 'Restauration', ['Tajine Express'], 'Standard'),
 ('Nuage Coffee Maroc', 'Restauration', ['Nuage Coffee'], 'Standard'), ('Presse Horizon', 'Presse et souvenirs', ['Horizon Presse'], 'Standard'),
 ('Kiosques du Sud', 'Presse et souvenirs', ['Kiosque Sud'], 'Standard'), ('Argane et Sens', 'Artisanat et cosmétiques', ['Argane et Sens'], 'Standard'),
 ('Coopérative Tissaliwine', 'Artisanat et cosmétiques', ['Tissaliwine'], 'Partenaire'), ('Route Bleue Location', 'Location de voitures', ['Route Bleue'], 'Stratégique'),
 ('Dromadaire Rent', 'Location de voitures', ['Dromadaire Rent'], 'Standard'), ('Rif Change', 'Change et services financiers', ['Rif Change'], 'Standard'),
 ('Oasis Change', 'Change et services financiers', ['Oasis Change'], 'Standard'), ('Fil Nomade Télécom', 'Télécom', ['Fil Nomade'], 'Standard'), ('Comptoir des Escales', 'Restauration', ['Comptoir des Escales'], 'Standard')]
def CID(i): return 'C020' if i == 14 else f'C{i+1:03d}'  # C015 à C019 : partenaire et prospects
PDV = {'CMN': [0, 1, 2, 2, 4, 5, 7, 9, 10, 11, 13, 3], 'RAK': [0, 1, 2, 4, 5, 8, 9, 10, 12, 13, 14], 'AGA': [0, 3, 6, 7, 9, 12, 14], 'TNG': [1, 2, 5, 10, 11], 'FEZ': [1, 4, 5, 9, 11, 14],
 'RBA': [0, 2, 5, 13], 'NDR': [3, 11], 'OUD': [4, 11, 10], 'EUN': [6], 'VIL': [6, 8]}
PRE = ['Yassine', 'Imane', 'Karim', 'Nadia', 'Othman', 'Hajar', 'Reda', 'Samira', 'Mehdi', 'Loubna', 'Anas', 'Ghita', 'Tarik', 'Sanae', 'Hamza', 'Asmae']
NOM = ['Bennis', 'El Fassi', 'Ouazzani', 'Chafik', 'Lahlou', 'Amrani', 'Sqalli', 'Berrada', 'Ziani', 'Tazi', 'Filali', 'Mernissi', 'Kabbaj', 'Skalli', 'Naciri', 'Rami']

def add_m(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, 28))

def generer(perms):
    R = random.Random(20); T = date.today(); D = lambda n: (T + timedelta(days=n)).isoformat()
    H = lambda n, h=10, mn=0: datetime.combine(T + timedelta(days=n), datetime.min.time()).replace(hour=h, minute=mn).isoformat(timespec='minutes')
    mois = [add_m(T.replace(day=1), -i).strftime('%Y-%m') for i in range(24, 0, -1)]
    db = {}
    def put(t, id, **k): k['id'] = id; db.setdefault(t, []).append(k); return k
    # utilisateurs et rôles
    for rid, (nom, desc, p) in perms.items(): put('roles', rid, nom=nom, description=desc, perms=p)
    U = [('u1', 'Salma Idrissi', 'expert', 'Gestionnaire de portefeuille', None), ('u2', 'Rachid Alaoui', 'directeur', 'Directeur commercial', None),
         ('u3', 'Hind Raji', 'portail', 'Gestionnaire du portail et des déclarations', None), ('u4', 'Youssef Mansouri', 'marketing', 'Responsable marketing', None),
         ('u5', 'Adil Benali', 'consultation', 'Contrôle de gestion', None), ('u6', 'Meryem Saadi', 'admin', 'Administratrice fonctionnelle', None),
         ('u7', 'Nabil Cherif', 'expert', 'Chargé de clientèle aéroports du Nord', None),
         ('x1', 'Imane Lahlou', 'concessionnaire', 'Saveurs du Détroit', 'C003'), ('x2', 'Karim Tazi', 'concessionnaire', 'Zellige Travel Retail', 'C001')]
    for i, n, r, f, c in U: put('users', i, nom=n, role=r, fonction=f, compte=c, actif=True, email=n.lower().replace(' ', '.').replace('é', 'e') + ('@onda.example' if not c else '@concessionnaire.example'))
    put('params', 'general', tolerance=3, seuilRemise=10, seuilMontant=2000000, delaiDeclaration=10,
        poids={'ca': 30, 'evolution': 20, 'declarations': 20, 'controles': 15, 'reclamations': 15}, objectifCroissance=8, sla={'Haute': [4, 48], 'Moyenne': [8, 120], 'Basse': [24, 240]},
        etapes=[['Identification', 10], ['Qualification', 25], ['Proposition', 50], ['Négociation', 75]], minAnonyme=3)
    for a, n, r, la, lo, px in AER:
        g = R.uniform(1.03, 1.10)
        pax = {}
        for i, m in enumerate(mois):
            s = SAISON[int(m[5:]) - 1]
            if a in ('AGA', 'VIL'): s = 1 + (1 - s) * .4 if s < 1 else 1 + (s - 1) * .5
            pax[m] = round(px * 1000 * s * (g if i >= 12 else 1) * R.uniform(.97, 1.03))
        put('aeroports', a, nom=n, region=r, lat=la, lon=lo, pax=pax)
    for i, (n, s, ens, cat) in enumerate(COMPTES):
        cid = CID(i)
        put('comptes', cid, nom=n, roles=['Concessionnaire', 'Client facturé'], statut='Actif', secteur=s, categorie=cat, ice=f'00{R.randrange(10**12, 10**13)}', rc=str(R.randrange(10000, 99999)),
            ville=R.choice(['Casablanca', 'Marrakech', 'Tanger', 'Rabat', 'Agadir']), adresse=f'{R.randrange(3,180)}, boulevard {R.choice(["Zerktouni","de la Marche Verte","Hassan II","des FAR"])}', tel=f'05 22 {R.randrange(10,99)} {R.randrange(10,99)} {R.randrange(10,99)}',
            email='contact@' + n.lower().split()[0].replace('é', 'e') + '.example', site='', enseignes=ens, taille=R.choice(['PME', 'PME', 'Grande entreprise']), resp='u7' if i % 3 == 2 else 'u1', numeroERP=f'10{4400+i}', parent=None,
            cree=D(-900 + i * 30), satisfaction=R.randrange(58, 93), engagement=R.randrange(45, 92))
    put('comptes', 'C015', nom='Groupe Al Boughaz', roles=['Partenaire'], statut='Actif', secteur='Restauration', categorie='Partenaire', ice='', rc='', ville='Tanger', adresse='', tel='', email='', enseignes=[], taille='Grande entreprise', resp='u7', numeroERP=None, parent=None, cree=D(-700), satisfaction=70, engagement=55)
    db['comptes'][2]['parent'] = 'C015'; db['comptes'][3]['parent'] = 'C015'
    for i, (n, s, v, st) in enumerate([('Jardin des Épices', 'Artisanat et cosmétiques', 'Fès', 'Prospect'), ('Bissara Kitchen', 'Restauration', 'Rabat', 'Prospect'), ('Volubilis Optique', 'Presse et souvenirs', 'Meknès', 'Prospect'), ('Sud Location', 'Location de voitures', 'Agadir', 'Ancien client')]):
        put('comptes', f'C{16+i:03d}', nom=n, roles=['Prospect'], statut=st, secteur=s, categorie='Standard', ice='' if i == 1 else f'00{R.randrange(10**12, 10**13)}', rc='', ville=v, adresse='', tel='', email=f'bonjour@prospect{i+1}.example', enseignes=[], taille='PME', resp='u1', numeroERP=None, parent=None, cree=D(-60 + i * 9), satisfaction=None, engagement=30)
    k = 0
    for c in db['comptes']:
        for j in range(3 if c['categorie'] == 'Stratégique' else 2):
            k += 1; p, n = PRE[(k * 5) % 16], NOM[(k * 7) % 16]
            if c['id'] == 'C003' and j == 0: p, n = 'Imane', 'Lahlou'
            if c['id'] == 'C001' and j == 0: p, n = 'Karim', 'Tazi'
            put('contacts', f'P{k:03d}', compte=c['id'], nom=f'{p} {n}', fonction=['Direction générale', 'Responsable d’exploitation', 'Responsable financier'][j], email=f'{p}.{n}@concessionnaire.example'.lower().replace(' ', ''), tel=f'06 61 {R.randrange(10,99)} {R.randrange(10,99)} {R.randrange(10,99)}',
                role=['Décision', 'Exploitation', 'Facturation'][j], influence=['Forte', 'Moyenne', 'Moyenne'][j], principal=j == 0, consent={'email': R.random() > .15, 'sms': R.random() > .5, 'portail': True}, themes=['Conventions', 'Événements'][:R.randrange(1, 3)], statut='Actif')
    # espaces, pdv, conventions, ventes
    ne = np = 0; ZONES = [('Hall public', 'T1'), ('Départs sous douane', 'T1'), ('Arrivées', 'T1'), ('Annexe', 'Annexe')]
    pref = {'Duty free': 1, 'Location de voitures': 2, 'Change et services financiers': 2, 'Télécom': 2}
    ga = {}
    for ci in range(15): ga[ci] = R.uniform(.92, 1.17)
    ga[3] = .84; ga[6] = .90
    for a, lst in PDV.items():
        ap = next(x for x in db['aeroports'] if x['id'] == a); cnt = {}
        libres = {'CMN': 5, 'RAK': 4}.get(a, 2)
        for idx, ci in enumerate(lst + [None] * libres):
            ne += 1; act = COMPTES[ci][1] if ci is not None else R.choice(list(ACT))
            z = pref.get(act, R.choice([0, 1, 1, 2])) if ci is not None else (3 if idx == len(lst) and a in ('CMN', 'RAK', 'AGA') else R.choice([0, 1, 2]))
            cnt[z] = cnt.get(z, 0) + 1
            surf = max(9, round(ACT[act][3] * (.55 + min(ap['pax'][mois[-1]], 900000) / 1100000) * R.uniform(.85, 1.15)))
            eid = f'E{ne:03d}'; st = 'Loué'
            if ci is None: st = ['Disponible', 'Réservé', 'Disponible', 'Disponible', 'Disponible'][(idx - len(lst)) % 5] if a != 'VIL' else 'Disponible'
            e = put('espaces', eid, ref=f'{a}-{["HP","DD","AR","AN"][z]}-{cnt[z]:02d}', aeroport=a, terminal=ZONES[z][1], zone=ZONES[z][0], surface=surf, activite=act, statut=st, potentiel=R.choice(['Fort', 'Moyen', 'Moyen', 'Faible']), contraintes=R.choice(['', '', 'Extraction limitée', 'Livraison avant 6 h', 'Hauteur utile 2,6 m']), pdv=None, compte=None, convention=None)
            if ci is None: continue
            np += 1; pid = f'V{np:03d}'; vid = f'CV{np:03d}'; cid = CID(ci)
            ens = COMPTES[ci][2]; en = ens[idx % len(ens)]
            debut = add_m(T, -R.randrange(14, 40)); duree = 60
            fin = add_m(debut, duree)
            if np in (4, 15, 27): fin = T + timedelta(days={4: 48, 15: 82, 27: 24}[np]); e['statut'] = 'À libérer'
            e.update(pdv=pid, compte=cid, convention=vid)
            put('pdvs', pid, compte=cid, enseigne=en, activite=act, aeroport=a, espace=eid, convention=vid, surface=surf, ouvert=debut.isoformat(), statut='Ouvert', horaires='05:00–23:00', effectif=R.randrange(3, 24))
            caps, taux, loy, _, pan = ACT[act]
            share = sum(1 for x in lst if COMPTES[x][1] == act); tot = 0
            for i, m in enumerate(mois):
                ca = ap['pax'][m] * caps / share * R.uniform(.93, 1.07) * (ga[ci] if i >= 12 else 1)
                if np == 8 and i >= 21: ca *= .68
                pm = pan * R.uniform(.95, 1.05) * (1.02 if i >= 12 else 1); tk = max(1, round(ca / pm)); ca = round(tk * pm)
                w = [x[1] * R.uniform(.88, 1.12) for x in PROD[act]]; s = sum(w)
                put('ventes', f'{pid}-{m}', pdv=pid, mois=m, ca=ca, tickets=tk, prod=[[p[0], max(1, round(ca * w[q] / s / p[2])), round(ca * w[q] / s)] for q, p in enumerate(PROD[act])])
                if i >= 12: tot += ca
            loyer = round(surf * loy / 1000) * 1000; mg = round(tot * taux * (1.12 if np in (12, 23, 38) else .97 if np in (31, 46) else .7) / 1000) * 1000  # v2 : quelques minimums garantis au-dessus des ventes réelles
            assur = [{'nature': 'Responsabilité civile', 'assureur': R.choice(['Assurance Rempart', 'Mutuelle du Large']), 'montant': 5000000, 'minimum': 4000000, 'fin': D(R.randrange(40, 330))},
                     {'nature': 'Multirisque des locaux', 'assureur': 'Assurance Rempart', 'montant': 2000000, 'minimum': 2000000, 'fin': D(-12 if np in (6, 19) else 21 if np in (11,) else R.randrange(40, 330))}]
            put('conventions', vid, ref=f'CONV-{debut.year}-{100+np}', compte=cid, objet=f'Exploitation d’un point de vente {act.lower()} à {ap["nom"]}', activite=act, aeroport=a, espace=eid, pdv=pid, debut=debut.isoformat(), fin=fin.isoformat(), statut='En vigueur', preavis=180,
                conditions=[{'effet': debut.isoformat(), 'loyer': loyer, 'taux': round(taux * 100, 1), 'mg': mg, 'indexation': 2, 'motif': 'Convention initiale'}], periodicite='Mensuelle', avenants=[],
                garanties=[{'nature': 'Caution bancaire', 'organisme': R.choice(['Banque du Littoral', 'Crédit Atlantique (fictif)']), 'montant': round(loyer / 4), 'fin': fin.isoformat(), 'statut': 'Constituée'}], assurances=assur,
                agrements=[{'nature': {'Restauration': 'Autorisation sanitaire', 'Change et services financiers': 'Agrément de change', 'Duty free': 'Agrément douanier'}.get(act, 'Autorisation d’exploiter'), 'organisme': 'Autorité compétente', 'fin': D(R.randrange(-5, 600))}],
                edl=[{'type': 'Entrée', 'date': debut.isoformat(), 'statut': 'Réalisé', 'constats': 'Local remis en bon état, compteurs relevés.', 'reserves': ''}], contratERP=f'RE{70000+np}', opp=None, derogations='', validations=[{'par': 'u2', 'date': add_m(debut, -1).isoformat(), 'avis': 'Approuvée', 'commentaire': ''}])
            # déclarations sur 6 mois
            for q, m in enumerate(mois[-6:]):
                cos = next(v for v in db['ventes'][::-1] if v['pdv'] == pid and v['mois'] == m)['ca']
                last = q == 5; stt = 'Facturée'; mt = round(cos * R.uniform(.985, 1.012))
                due = add_m(datetime.strptime(m, '%Y-%m').date(), 1).replace(day=10); rec = due - timedelta(days=R.randrange(1, 7))
                if last:
                    stt = 'Contrôlée'
                    if np in (3, 9, 14, 22, 31, 36): stt, mt = 'Attendue', None
                    elif np in (8, 17, 25): stt, mt = 'Reçue', round(cos * {8: .84, 17: .91, 25: 1.09}[np])
                    elif np % 3 == 0: stt = 'Facturée'
                if np in (14, 36) and q == 4: stt, mt = 'Attendue', None
                if last and due > T: rec = T - timedelta(days=1)
                d = put('declarations', f'D-{pid}-{m}', compte=cid, pdv=pid, convention=vid, mois=m, echeance=due.isoformat(), statut=stt, montant=mt, cosmos=cos, recueLe=rec.isoformat() if mt else None, declarant=ci == 2 and 'Imane Lahlou' or 'Portail', relances=[], historique=[], facture=None, justificatif='')
                if stt == 'Facturée':
                    red = max(mt * taux, mg / 12); ht = round(red + loyer / 12); fid = f'FA-{m.replace("-","")}-{np:03d}'; d['facture'] = fid
                    paye = q < 4 or (q == 4 and np % 4)
                    if ci == 3 and q >= 2: paye = False
                    put('factures', fid, compte=cid, convention=vid, pdv=pid, periode=m, emise=(due + timedelta(days=3)).isoformat(), echeance=(due + timedelta(days=33)).isoformat(), ht=ht, tva=round(ht * .2), ttc=round(ht * 1.2), paye=round(ht * 1.2) if paye else 0, type='Facture', variable=round(red), fixe=round(loyer / 12))
                elif mt and abs(mt - cos) / cos > .03:
                    put('ecarts', f'EC{len(db.get("ecarts",[]))+1:03d}', declaration=d['id'], compte=cid, pdv=pid, mois=m, montant=mt - cos, cause='À qualifier', statut='Ouvert', resp='u3', fil=[], ouvert=D(-8))
    # COSMOS : lots reçus
    for i, m in enumerate(mois[-3:]): put('flux', f'FX{900+i}', code='F08', objet=f'Ventes {m}', sens='COSMOS → CRM', statut='Intégré', date=H(-30 * (3 - i) + 4, 3), volume=np, message=f'{np} points de vente reçus', source='ventes', ref=m, essais=1)
    # activités
    A = 0
    def act_(t, objet, c, jour, h=10, **k):
        nonlocal A; A += 1
        base = dict(type=t, objet=objet, compte=c, date=H(jour, h), resp='u1', statut='Fait' if jour < 0 else 'Prévu', priorite='Moyenne', resultat='', compteRendu='', lien=None, canal={'Appel': 'Téléphone', 'E-mail': 'Messagerie'}.get(t, 'Sur place'))
        base.update(k); return put('activites', f'A{A:03d}', **base)
    obj = [('Appel', 'Point sur la fréquentation'), ('Réunion', 'Revue trimestrielle'), ('E-mail', 'Envoi des indicateurs du mois'), ('Visite', 'Passage sur le point de vente'), ('Appel', 'Suivi de la déclaration de CA')]
    for i in range(46):
        o = obj[i % 5]; c = db['comptes'][(i * 3) % 14]
        act_(o[0], o[1], c['id'], -4 - i * 3, 9 + i % 8, resp=c['resp'], resultat=R.choice(['Suite à donner', 'Sans suite', 'Satisfaisant']), compteRendu=R.choice(['Le concessionnaire demande plus de visibilité en zone départs.', 'Échange positif, prochaine étape fixée.', 'Difficultés d’approvisionnement signalées, à suivre.', 'Demande d’extension de surface évoquée.']))
    act_('Réunion', 'Préparation du renouvellement de convention', 'C003', 1, 10, participants='Imane Lahlou', lieu='Siège, salle Atlas')
    act_('Visite', 'Visite du corner départs', 'C001', 2, 14, participants='Karim Tazi', lieu='CMN, départs')
    act_('Appel', 'Relancer sur l’attestation d’assurance', 'C005', 0, 15, priorite='Haute')
    act_('Tâche', 'Compléter le plan de compte', 'C001', 4, 9); act_('Tâche', 'Transmettre le plan du local', 'C008', -2, 9, statut='Prévu', priorite='Haute')
    act_('Tâche', 'Arbitrer la demande de remise', 'C010', 1, 11, resp='u2', priorite='Haute'); act_('Réunion', 'Point sur les écarts de CA', 'C002', 3, 11, resp='u3')
    act_('Visite', 'Tournée aéroport de Tanger', 'C011', 6, 9, resp='u7', lieu='TNG')
    # leads
    L = [('Sanae Kabbaj', 'Dattes du Tafilalet', 'Artisanat et cosmétiques', 'Salon', 'RAK', 4, 'Nouveau', 'Fort', 3), ('Hamza Ziani', 'Burger Médina', 'Restauration', 'Site web', 'CMN', 12, 'En qualification', 'Fort', 6), ('Asmae Rami', 'Librairie des Voyageurs', 'Presse et souvenirs', 'Campagne', 'RBA', 18, 'Qualifié', 'Moyen', 2),
         ('Tarik Skalli', 'Électro Mobilité', 'Location de voitures', 'Site web', 'AGA', 9, 'Nouveau', 'Moyen', 0), ('Ghita Naciri', 'Spa Minute', 'Artisanat et cosmétiques', 'Appel entrant', 'CMN', 25, 'En qualification', 'Moyen', 3), ('Anas Filali', 'Bissara Kitchen', 'Restauration', 'Salon', 'RBA', 6, 'Nouveau', 'Fort', 1),
         ('Loubna Berrada', 'Tapis et Trames', 'Artisanat et cosmétiques', 'Campagne', 'FEZ', 40, 'Non retenu', 'Faible', 1), ('Reda Chafik', 'Jus Pressé', 'Restauration', 'Salon', 'TNG', 55, 'Converti', 'Fort', 5), ('Nadia Sqalli', 'Montres du Rif', 'Duty free', 'Site web', 'TNG', 3, 'Nouveau', 'Moyen', 2)]
    for i, (n, s, a, so, ap, j, st, po, it) in enumerate(L):
        put('leads', f'L{i+1:03d}', nom=n, societe=s, activite=a, source=so, aeroport=ap, recu=D(-j), statut=st, potentiel=po, interactions=it, besoin='Local de 20 à 60 m² en zone de passage', echeance=D(60 + i * 12), email=f'{n.split()[0].lower()}@{s.split()[0].lower().replace("é","e")}.example', tel='06 00 00 00 0' + str(i), resp='u7' if ap in ('TNG', 'FEZ') else 'u1', motif='Activité déjà couverte' if st == 'Non retenu' else '', campagne='K001' if so == 'Campagne' else None, compte=None, opp=None)
    O = [('Extension de surface restauration', 'C003', 'CMN', 'Restauration', 3200000, 'Négociation', 40, 'u1'), ('Corner cosmétique départs', 'C008', 'RAK', 'Artisanat et cosmétiques', 850000, 'Proposition', 55, 'u1'), ('Deuxième agence de location', 'C010', 'AGA', 'Location de voitures', 1100000, 'Qualification', 80, 'u1'),
         ('Kiosque presse arrivées', 'C006', 'TNG', 'Presse et souvenirs', 420000, 'Proposition', 30, 'u7'), ('Point de vente SIM touristes', 'C014', 'FEZ', 'Télécom', 260000, 'Identification', 95, 'u7'), ('Cuisine marocaine en libre-service', 'C017', 'RBA', 'Restauration', 1450000, 'Identification', 120, 'u7'),
         ('Renouvellement duty free', 'C001', 'CMN', 'Duty free', 14800000, 'Négociation', 65, 'u1'), ('Boutique épices', 'C016', 'FEZ', 'Artisanat et cosmétiques', 380000, 'Qualification', 70, 'u1'), ('Boutique duty free', 'C002', 'TNG', 'Duty free', 6200000, 'Gagnée', -50, 'u7'), ('Bureau de change', 'C012', 'OUD', 'Change et services financiers', 310000, 'Perdue', -35, 'u7'),
         ('Café parvis', 'C005', 'RAK', 'Restauration', 980000, 'Gagnée', -90, 'u1'), ('Location courte durée', 'C011', 'CMN', 'Location de voitures', 900000, 'Perdue', -70, 'u1')]
    pr = {'Identification': 10, 'Qualification': 25, 'Proposition': 50, 'Négociation': 75, 'Gagnée': 100, 'Perdue': 0}
    for i, (n, c, a, ac, m, e, j, u) in enumerate(O):
        put('opps', f'O{i+1:03d}', nom=n, compte=c, aeroport=a, activite=ac, montant=m, etape=e, proba=pr[e], cloture=D(j), resp=u, besoin='Augmenter la capacité aux heures de pointe', prochaine='Caler le rendez-vous de cadrage', motif={'O010': 'Prix', 'O012': 'Concurrent retenu'}.get(f'O{i+1:03d}', ''), cree=D(-140 + i * 8), historique=[{'date': D(-140 + i * 8), 'etape': 'Identification', 'par': u, 'montant': m}] + ([{'date': D(-60 + i * 2), 'etape': e, 'par': u, 'montant': m}] if e != 'Identification' else []), espace=None, equipe=['u1', 'u2'], convention=None)
    cat = [('Loyer d’espace commercial', 'Espaces', 'm²/an', 5200), ('Emplacement publicitaire', 'Publicité', 'face/mois', 18000), ('Animation temporaire', 'Événementiel', 'jour', 6500), ('Salon privatisé', 'Services', 'demi-journée', 9000), ('Place de stationnement dédiée', 'Services', 'mois', 1200)]
    for i, (n, f, u, p) in enumerate(cat): put('catalogue', f'PR{i+1}', nom=n, famille=f, unite=u, prix=p, actif=True, valable=D(300), version=f'Barème {T.year}')
    def lig(*l): return [{'produit': p, 'qte': q, 'prix': cat[int(p[2]) - 1][3]} for p, q in l]
    OF = [('O002', 'C008', 'Corner cosmétique départs Marrakech', lig(('PR1', 48), ('PR3', 10)), 5, 'Validée', 20, 'u1'), ('O001', 'C003', 'Extension Le Détroit Café', lig(('PR1', 210), ('PR5', 12)), 15, 'En validation', 35, 'u1'), ('O004', 'C006', 'Kiosque presse arrivées', lig(('PR1', 40),), 0, 'Envoyée', 6, 'u7'), ('O011', 'C005', 'Café parvis', lig(('PR1', 90),), 0, 'Acceptée', -40, 'u1'), (None, 'C013', 'Animation été', lig(('PR3', 12),), 0, 'Brouillon', 45, 'u1')]
    for i, (o, c, n, l, rm, st, j, u) in enumerate(OF):
        v = [{'v': 1, 'lignes': l, 'remise': rm if i != 1 else 5, 'date': D(-30 + i), 'auteur': u, 'motif': 'Version initiale'}]
        if i == 1: v.append({'v': 2, 'lignes': l, 'remise': 15, 'date': D(-6), 'auteur': u, 'motif': 'Remise demandée par le client'})
        put('offres', f'OF{i+1:03d}', ref=f'DEV-{T.year}-{i+31:03d}', objet=n, compte=c, opp=o, statut=st, validite=D(j), versions=v, validations=[], resp=u, envoyee=D(-9) if st == 'Envoyée' else None, relances=[], derogation='Remise liée à un engagement sur 5 ans' if i == 1 else '')
    # consultations
    dispo = [e for e in db['espaces'] if e['statut'] in ('Disponible', 'Réservé')]; rv = [e for e in dispo if e['statut'] == 'Réservé']
    crit = [{'nom': 'Offre financière', 'poids': 50}, {'nom': 'Qualité du concept', 'poids': 30}, {'nom': 'Références', 'poids': 20}]
    def cand(n, c, m, j, rec='Recevable', notes=None): return {'nom': n, 'compte': c, 'montant': m, 'recu': H(j, 11), 'recevable': rec, 'notes': notes or {}, 'avis': '', 'pieces': ['Statuts', 'Offre financière', 'Dossier technique']}
    put('consultations', 'K-01', ref=f'CONS-{T.year}-07', objet=f'Attribution de l’espace {rv[0]["ref"]} pour un point de restauration', aeroport='CMN', espace=rv[0]['id'], activite='Restauration', etape='Analyse', lancement=D(-60), limite=H(-15, 12), ouverture=H(-14, 10), ouverteLe=H(-14, 10, 5), ouvertePar='u2', criteres=crit, resp='u1', decision=None,
        candidats=[cand('Saveurs du Détroit', 'C003', 2150000, -16, notes={'Offre financière': 16, 'Qualité du concept': 15, 'Références': 18}), cand('Bissara Kitchen', 'C017', 1980000, -16, notes={'Offre financière': 14, 'Qualité du concept': 18, 'Références': 11}), cand('Burger Médina', None, 2300000, -15, 'Complément demandé', {'Offre financière': 18, 'Qualité du concept': 11, 'Références': 9})])
    put('consultations', 'K-02', ref=f'CONS-{T.year}-09', objet=f'Attribution de l’espace {rv[1]["ref"]} pour une boutique d’artisanat', aeroport='RAK', espace=rv[1]['id'], activite='Artisanat et cosmétiques', etape='Réception des plis', lancement=D(-20), limite=H(9, 12), ouverture=H(10, 10), ouverteLe=None, ouvertePar=None, criteres=crit, resp='u1', decision=None,
        candidats=[cand('Argane et Sens', 'C008', 640000, -3), cand('Jardin des Épices', 'C016', 590000, -1)])
    # contrôles
    G = [('G1', 'Restauration', ['Horaires d’ouverture respectés', 'Hygiène et propreté', 'Prix affichés', 'Enseigne conforme', 'Tenue du personnel'], [20, 35, 15, 15, 15]), ('G2', 'Commerce', ['Horaires d’ouverture respectés', 'Prix affichés', 'Enseigne conforme', 'Tenue du point de vente', 'Ticket remis au client'], [25, 20, 15, 20, 20])]
    for i, n, c, w in G: put('grilles', i, nom=f'Grille {n.lower()}', activite=n, criteres=[{'nom': x, 'poids': y} for x, y in zip(c, w)])
    for i in range(16):
        p = db['pdvs'][(i * 5 + 2) % np]; g = db['grilles'][0 if p['activite'] == 'Restauration' else 1]
        rep = {c['nom']: ('Non conforme' if R.random() < .16 else 'Conforme') for c in g['criteres']}
        if i == 0: rep[g['criteres'][1]['nom']] = 'Non conforme'
        note = sum(c['poids'] for c in g['criteres'] if rep[c['nom']] == 'Conforme')
        ec = [{'critere': k2, 'action': 'Mise en conformité', 'delai': D(-3 if i == 0 else 12), 'statut': 'Ouvert' if i < 5 else 'Levé'} for k2, v2 in rep.items() if v2 != 'Conforme']
        put('controles', f'CT{i+1:03d}', pdv=p['id'], compte=p['compte'], grille=g['id'], date=H(-3 - i * 9, 11), controleur='u7' if i % 2 else 'u1', reponses=rep, note=note, observations='', ecarts=ec, statut='Réalisé', signataire='Responsable du point de vente', photos=[])
    for i, (p, mo, m, s) in enumerate([(2, 'Fermeture avant l’heure prévue', 15000, 'Facturée'), (11, 'Déclaration de CA tardive', 8000, 'Facturée'), (19, 'Enseigne non conforme', 12000, 'Payée')]):
        q = db['pdvs'][p]; put('penalites', f'PE{i+1:03d}', compte=q['compte'], pdv=q['id'], convention=q['convention'], motif=mo, montant=m, periode=mois[-2], facture=f'PEN-{i+1:03d}', statut=s, controle='CT001' if i == 0 else None, reclamation=None, decision=None)
    # réclamations
    RC = [('C003', 2, 'Portail', 'Exploitation', 'Panne de climatisation dans le local', 'Haute', 'En instruction', -3), ('C001', 0, 'E-mail', 'Facturation', 'Écart sur la redevance variable', 'Moyenne', 'Ouverte', -1), ('C005', 4, 'Téléphone', 'Prestations', 'Retard d’intervention sur l’éclairage', 'Moyenne', 'En attente de réponse', -9), ('C010', 7, 'Portail', 'Convention', 'Demande de copie d’avenant', 'Basse', 'Résolue', -14),
          ('C002', 1, 'QR passager', 'Qualité de service', 'Prix affiché différent du prix payé', 'Moyenne', 'Ouverte', 0), ('C004', 11, 'QR passager', 'Qualité de service', 'Attente trop longue au comptoir', 'Basse', 'Clôturée', -30), ('C006', 5, 'Portail', 'Exploitation', 'Accès livraison bloqué le matin', 'Haute', 'Clôturée', -22), ('C004', 11, 'QR passager', 'Qualité de service', 'Plat servi froid', 'Moyenne', 'En instruction', -6), ('C013', 8, 'E-mail', 'Demande d’information', 'Horaires pendant les travaux', 'Basse', 'Clôturée', -40)]
    sla = db['params'][0]['sla']
    for i, (c, p, ca, ct, o, pri, st, j) in enumerate(RC):
        q = [x for x in db['pdvs'] if x['compte'] == c][0]; rcp = H(j, 9)
        put('reclamations', f'R{i+1:03d}', ref=f'REC-{T.year}-{210+i}', compte=c, pdv=q['id'], aeroport=q['aeroport'], canal=ca, categorie=ct, objet=o, description=o + '. Merci de nous tenir informés de la suite donnée.', priorite=pri, statut=st, recue=rcp, premiereReponse=H(j, 14) if st != 'Ouverte' else None, resolue=H(j + 2, 16) if st in ('Résolue', 'Clôturée') else None, delais=sla[pri], resp='u7' if i % 2 else 'u1', escalade=False,
            passager={'nom': 'Passager', 'email': 'passager@voyage.example', 'ticket': f'T{88120+i}'} if ca == 'QR passager' else None, fil=[{'date': rcp, 'par': 'Demandeur', 'texte': o, 'public': True}] + ([{'date': H(j, 14), 'par': 'u1', 'texte': 'Votre demande est prise en charge. Nous revenons vers vous rapidement.', 'public': True}] if st != 'Ouverte' else []), satisfaction={'note': [4, 5, 3][i % 3], 'commentaire': ''} if st == 'Clôturée' else None, penalite=None)
    # marketing
    put('segments', 'S1', nom='Concessionnaires stratégiques', regles=[['categorie', '=', 'Stratégique']], type='Dynamique', cree=D(-80)); put('segments', 'S2', nom='Restauration', regles=[['secteur', '=', 'Restauration'], ['statut', '=', 'Actif']], type='Dynamique', cree=D(-50)); put('segments', 'S3', nom='Prospects', regles=[['statut', '=', 'Prospect']], type='Dynamique', cree=D(-20))
    put('campagnes', 'K001', nom='Commercialisation des espaces d’été', type='Prospection', canal='E-mail', segment='S3', objectif='Obtenir 5 demandes de visite', debut=D(-45), fin=D(-15), budget=60000, resp='u4', statut='Terminée', objetMessage='Des espaces se libèrent dans nos terminaux', message='Bonjour {contact},\n\nDes espaces adaptés à votre activité se libèrent. Souhaitez-vous une visite ?', stats={'cibles': 124, 'envoyes': 120, 'delivres': 116, 'ouverts': 58, 'clics': 21, 'reponses': 9, 'desabonnes': 2}, envois=[])
    put('campagnes', 'K002', nom='Guide de la télédéclaration', type='Information', canal='E-mail', segment='S2', objectif='Réduire les déclarations tardives', debut=D(3), fin=D(20), budget=0, resp='u4', statut='Planifiée', objetMessage='Déclarer votre chiffre d’affaires en trois étapes', message='Bonjour {contact},\n\nLe portail permet désormais à {societe} de déclarer son chiffre d’affaires en ligne.', stats=None, envois=[])
    for i, (n, j, l, cp, st) in enumerate([('Rencontre annuelle des concessionnaires', 18, 'Casablanca', 80, 'Planifié'), ('Atelier affichage des prix', -25, 'Marrakech', 25, 'Terminé')]):
        put('evenements', f'EV{i+1}', nom=n, date=H(j, 9, 30), lieu=l, capacite=cp, objectif='Partager les résultats et les priorités', resp='u4', statut=st, invites=[{'contact': p['id'], 'reponse': R.choice(['Inscrit', 'Inscrit', 'En attente', 'Décliné']), 'present': (R.random() < .8) if j < 0 else None} for p in db['contacts'][i * 6:i * 6 + 16]])
    # objectifs
    def somme(f, a=12): 
        ok = {p['id'] for p in db['pdvs'] if f(p)}; return sum(v['ca'] for v in db['ventes'] if v['pdv'] in ok and v['mois'] in mois[:12])
    for i, (n, f, per) in enumerate([('Réseau', lambda p: 1, {}), ('Casablanca Mohammed V', lambda p: p['aeroport'] == 'CMN', {'aeroport': 'CMN'}), ('Marrakech Ménara', lambda p: p['aeroport'] == 'RAK', {'aeroport': 'RAK'}), ('Agadir Al Massira', lambda p: p['aeroport'] == 'AGA', {'aeroport': 'AGA'}), ('Tanger Ibn Battouta', lambda p: p['aeroport'] == 'TNG', {'aeroport': 'TNG'}), ('Restauration', lambda p: p['activite'] == 'Restauration', {'activite': 'Restauration'}), ('Duty free', lambda p: p['activite'] == 'Duty free', {'activite': 'Duty free'})]):
        put('objectifs', f'OB{i+1}', nom=f'CA des concessionnaires, {n}', indicateur='CA des ventes', perimetre=per, cible=round(somme(f) * 1.09 / 1e5) * 100000, unite='MAD', statut='Publié', resp='u2', versions=[], justification='')
    put('objectifs', 'OB8', nom='Affaires gagnées, équipe commerciale', indicateur='Opportunités gagnées', perimetre={}, cible=9000000, unite='MAD', statut='Publié', resp='u2', versions=[], justification='')
    # plans, revues, recommandations, risques
    put('plans', 'PL1', type='Plan de compte', compte='C001', titre='Développer le duty free de Casablanca', objectif='Augmenter le panier moyen de 6 %', resp='u1', debut=D(-60), fin=D(150), risques='Dépendance aux vols long-courriers', partage=True, actions=[{'nom': 'Former les vendeurs à la vente croisée', 'resp': 'Concessionnaire', 'fin': D(-10), 'statut': 'Fait', 'commentaire': ''}, {'nom': 'Repenser l’entrée du magasin', 'resp': 'ONDA', 'fin': D(20), 'statut': 'En cours', 'commentaire': ''}, {'nom': 'Tester une offre confiserie en caisse', 'resp': 'Concessionnaire', 'fin': D(45), 'statut': 'À faire', 'commentaire': ''}])
    put('plans', 'PL2', type='Amélioration des ventes', compte='C003', titre='Réduire l’attente en heure de pointe', objectif='Servir 15 % de clients en plus entre 6 h et 9 h', resp='u1', debut=D(-30), fin=D(90), risques='', partage=True, actions=[{'nom': 'Ajouter une caisse mobile', 'resp': 'Concessionnaire', 'fin': D(12), 'statut': 'En cours', 'commentaire': ''}, {'nom': 'Revoir la signalétique', 'resp': 'ONDA', 'fin': D(30), 'statut': 'À faire', 'commentaire': ''}])
    put('plans', 'PL3', type='Rétention', compte='C004', titre='Accompagner le redressement', objectif='Retrouver le niveau de ventes de l’an dernier', resp='u7', debut=D(-20), fin=D(100), risques='Retards de paiement', partage=False, actions=[{'nom': 'Rencontrer la direction', 'resp': 'ONDA', 'fin': D(-4), 'statut': 'À faire', 'commentaire': ''}])
    put('revues', 'RV1', compte='C003', date=D(-75), participants='Imane Lahlou, Salma Idrissi', decisions='Tester une caisse mobile pendant deux mois.', vigilance='Attente aux heures de pointe', engagements='Bilan à la prochaine revue', kpi=None, partage=True)
    for i, (t, c, p, f, d) in enumerate([('Mettre la confiserie en caisse', 'C001', 'Fort', 'Facile', 'La confiserie accompagne 31 % des paniers parfum.'), ('Ouvrir dès 4 h 30 en été', 'C003', 'Moyen', 'Moyenne', 'Le premier pic de ventes précède l’ouverture en juillet et août.'), ('Élargir l’offre d’huile d’argan en petit format', 'C008', 'Moyen', 'Facile', 'Les formats cabine tirent les ventes en zone départs.')]):
        put('recos', f'RE{i+1}', titre=t, compte=c, potentiel=p, faisabilite=f, justification=d, statut='Partagée' if i < 2 else 'Proposée', date=D(-20 + i * 4))
    # référentiels d'analyse
    put('params', 'profils', heures={a: [round(100 * (math.exp(-((h - p1) ** 2) / 6) + b * math.exp(-((h - p2) ** 2) / 9) + .12)) if 4 <= h <= 23 else 4 for h in range(24)] for a, p1, p2, b in [('Duty free', 9, 18, .9), ('Restauration', 7, 13, .95), ('Presse et souvenirs', 8, 17, .7), ('Artisanat et cosmétiques', 11, 18, 1), ('Location de voitures', 12, 19, .8), ('Change et services financiers', 11, 20, .75), ('Télécom', 11, 21, .9)]},
        jours=[.94, .9, .92, .98, 1.12, 1.1, 1.04], nationalites=[['France', 31], ['Maroc', 24], ['Espagne', 14], ['Royaume-Uni', 10], ['Allemagne', 7], ['Italie', 6], ['Autres', 8]], paniers=[['Parfums', 'Confiserie', 31, 1.8], ['Boissons chaudes', 'Pâtisserie', 44, 2.3], ['Souvenirs', 'Friandises', 18, 1.4], ['Huile d’argan', 'Savons et soins', 36, 2.1], ['Tabac', 'Spiritueux', 22, 1.5], ['Cartes SIM touristes', 'Accessoires mobiles', 12, 1.3]],
        frequentation={a[0]: {'Hall public': round(R.uniform(.45, .62), 2), 'Départs sous douane': round(R.uniform(.46, .52), 2), 'Arrivées': round(R.uniform(.38, .5), 2), 'Annexe': round(R.uniform(.03, .08), 2)} for a in AER})
    RG = [('RG1', 'Convention proche de l’échéance', 'Créer une tâche de renouvellement', 90, 'jours avant la fin'), ('RG2', 'Assurance expirée ou bientôt expirée', 'Relancer le concessionnaire et créer une tâche', 30, 'jours avant la fin'), ('RG3', 'Déclaration de CA non reçue', 'Envoyer une relance par e-mail', 0, 'jours après l’échéance'), ('RG4', 'Délai de réclamation dépassé', 'Escalader au directeur commercial', 0, 'heures après le délai'),
          ('RG5', 'Lead sans prise en charge', 'Alerter le responsable', 5, 'jours après la réception'), ('RG6', 'Offre bientôt expirée', 'Créer une tâche de relance', 10, 'jours avant la fin'), ('RG7', 'Baisse du chiffre d’affaires', 'Alerter le responsable du compte', 15, '% de baisse sur 3 mois'), ('RG8', 'Facture échue non payée', 'Alerter le responsable du compte', 15, 'jours après l’échéance')]
    for i, n, a, s, u in RG: put('regles', i, nom=n, action=a, seuil=s, unite=u, actif=True)
    MO = [('M1', 'Relance de déclaration', 'E-mail', 'Déclaration de CA attendue pour {periode}', 'Bonjour,\n\nNous n’avons pas reçu la déclaration de chiffre d’affaires de {societe} pour {periode} ({pdv}). Merci de la déposer sur le portail.'), ('M2', 'Accusé de réception', 'E-mail', 'Votre demande {reference}', 'Bonjour,\n\nVotre demande « {objet} » est enregistrée sous la référence {reference}.'), ('M3', 'Relance d’assurance', 'E-mail', 'Attestation d’assurance à renouveler', 'Bonjour,\n\nL’attestation « {objet} » de {societe} arrive à échéance ou a expiré. Merci de déposer la nouvelle attestation sur le portail.'), ('M4', 'Enquête de satisfaction', 'E-mail', 'Votre avis sur la demande {reference}', 'Bonjour,\n\nVotre demande est clôturée. Pouvez-vous évaluer son traitement sur le portail ?'), ('M5', 'Relance de paiement', 'E-mail', 'Facture {reference} échue', 'Bonjour,\n\nLa facture {reference} de {societe} est arrivée à échéance. Si le règlement est parti, merci d’ignorer ce message.')]
    for i, n, c, o, x in MO: put('modeles', i, nom=n, canal=c, objet=o, texte=x, version=1, statut='Publié')
    put('flux', 'FX001', code='F01', objet='Compte Bissara Kitchen', sens='CRM → ERP', statut='Rejeté', date=H(-2, 16), volume=1, message='Identifiant fiscal (ICE) manquant', source='comptes', ref='C017', essais=1)
    for i, (c, o, s, st) in enumerate([('F02', 'Conventions signées', 'CRM → ERP', 'conventions'), ('F03', 'Contrats et tarifs actifs', 'ERP → CRM', 'conventions'), ('F05', 'Identifiants clients', 'ERP → CRM', 'comptes'), ('F06', 'Factures et encaissements', 'ERP → CRM', 'factures'), ('F07', 'Garanties et pénalités', 'ERP → CRM', 'penalites'), ('F04', 'CA validés', 'CRM → ERP', 'declarations')]):
        put('flux', f'FX01{i}', code=c, objet=o, sens=s, statut='Intégré', date=H(-1, 6, i * 7), volume=[3, np, 14, len(db['factures']), 3, 12][i], message='Traitement terminé', source=st, ref=None, essais=1)
    for t in ('messages', 'notifications', 'documents', 'previsions', 'rapports', 'majs'): db.setdefault(t, [])
    put('previsions', 'PV1', date=D(-31), total=9100000, pondere=5200000, commentaire='Première projection', par='u2', gele=True)
    put('rapports', 'RP1', nom='Conventions à échéance dans l’année', source='conventions', champs=['ref', 'compte', 'aeroport', 'activite', 'fin', 'statut'], filtres=[], groupe='aeroport', par='u1'); put('rapports', 'RP2', nom='Réclamations par catégorie', source='reclamations', champs=['ref', 'compte', 'categorie', 'priorite', 'statut'], filtres=[], groupe='categorie', par='u1')
    # v2 : trois défauts de remontée COSMOS, pour illustrer le contrôle de qualité des ventes
    libres = [p for p in db['pdvs'] if p['statut'] == 'Ouvert' and p['compte'] not in ('C001', 'C003', 'C004', 'C010') and p['ouvert'][:7] < mois[0]]
    if len(libres) >= 9:
        a, b, c = libres[-2], libres[-5], libres[-8]; V = {v['id']: v for v in db['ventes']}
        db['ventes'] = [v for v in db['ventes'] if v['id'] != f"{a['id']}-{mois[-4]}"]              # un mois non remonté
        if f"{b['id']}-{mois[-3]}" in V: V[f"{b['id']}-{mois[-3]}"]['tickets'] = max(3, V[f"{b['id']}-{mois[-3]}"]['tickets'] // 9)  # tickets très en dessous du réel
        v = V.get(f"{c['id']}-{mois[-2]}")
        if v:                                                                                      # ventes décrochées du trafic
            v['ca'] = round(v['ca'] * .52); v['tickets'] = round(v['tickets'] * .52); v['prod'] = [[l[0], round(l[1] * .52), round(l[2] * .52)] for l in v['prod']]
            for d in db['declarations']:
                if d['pdv'] == c['id'] and d['mois'] == mois[-2] and d.get('cosmos') is not None: d['cosmos'] = v['ca']
    return db
