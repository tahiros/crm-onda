"""Met à jour le statut de couverture des exigences du lot 2 (static/exigences.json) après la version 2.
Statuts : Fonctionnel, Simulé (système externe simulé), Partiel, Non couvert. Le classement reste une auto-évaluation à relire."""
import collections, json, os
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'exigences.json')
V2 = {  # exigence : (statut, écran, note)
    '11.03.001': ('Partiel', 'A5', 'Périodes attendues et cohérence des montants ; pas de contrôle de format ni de référentiel'),
    '11.03.002': ('Partiel', 'A5', 'Données manquantes, décrochage par rapport au trafic, panier atypique ; pas d’annulations ni de retours'),
    '11.03.003': ('Fonctionnel', 'A5', ''),
    '14.07.002': ('Partiel', 'A5', 'Par aéroport et pour le réseau, à 3 mois, méthode et erreur affichées ; pas par produit ni par point de vente'),
    '16.07.002': ('Partiel', 'F4', 'Révocation des sessions et remise de mot de passe tracées ; sans délégation ni revue périodique'),
    '17.10.001': ('Partiel', 'F4', 'Mode sécurisé : mot de passe, verrouillage, expiration de session ; sans double facteur ni annuaire d’entreprise'),
    '17.10.003': ('Partiel', 'F4', 'Sessions par appareil et fermeture à distance ; pas de contrôle de conformité des terminaux'),
}
R = json.load(open(F, encoding='utf-8')); vus = set()
for x in R:
    if x['r'] in V2: x['s'], x['e'], x['n'] = V2[x['r']]; x['v'] = 2; vus.add(x['r'])
assert vus == set(V2), set(V2) - vus
json.dump(R, open(F, 'w', encoding='utf-8'), ensure_ascii=False)
print(len(R), dict(collections.Counter(x['s'] for x in R)))
