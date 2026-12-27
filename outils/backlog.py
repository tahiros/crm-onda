"""Génère BACKLOG.md à partir de la couverture des exigences (static/exigences.json) et du référentiel des pratiques."""
import collections, json, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R)
import pilotage
X = json.load(open(os.path.join(R, 'static', 'exigences.json'), encoding='utf-8')); c = collections.Counter(x['s'] for x in X)
L = ['# Reste à faire', '', 'Document généré par `python3 outils/backlog.py`. Le classement des exigences est une auto-évaluation, à relire avant toute présentation.', '',
     '## Couverture des 399 exigences du lot 2', '', '| Fonctionnel | Simulé | Partiel | Non couvert |', '|---|---|---|---|', f"| {c['Fonctionnel']} | {c['Simulé']} | {c['Partiel']} | {c['Non couvert']} |", '',
     '## Exigences non couvertes', '', '| Exigence | Intitulé | Écran concerné | Remarque |', '|---|---|---|---|']
L += [f"| CRM-{x['r']} | {x['t']} | {x['e']} | {x['n']} |" for x in X if x['s'] == 'Non couvert']
L += ['', '## Exigences partielles, par domaine', '', '| Domaine | Partielles | Détail |', '|---|---|---|']
for d, l in collections.OrderedDict((x['dn'], [y for y in X if y['dn'] == x['dn'] and y['s'] == 'Partiel']) for x in X).items():
    if l: L.append(f"| {l[0]['d']} {d} | {len(l)} | " + ' ; '.join(f"{y['r']} : {y['n'] or y['t']}" for y in l) + ' |')
L += ['', '## Pratiques de référence non couvertes', ''] + [f"- **{p['pratique']}** ({p['theme']}). {p['pourquoi']}" for p in pilotage.PRATIQUES if p['statut'] == 'À prévoir']
L += ['', '## Socle technique', '',
      '- **Authentification d’entreprise :** brancher l’annuaire (SSO) et un second facteur ; le mode sécurisé actuel repose sur un mot de passe local.',
      '- **Verrouillage :** cinq échecs suspendent le compte quinze minutes ; un tiers qui connaît un identifiant peut donc bloquer son titulaire. À compléter par une limite par adresse et une alerte à l’administrateur.',
      '- **Chiffrement du transport :** le serveur parle HTTP. Hors de l’ordinateur local, le placer derrière un frontal HTTPS et définir `CRM_HTTPS=1`.',
      '- **Base de données :** SQLite en mode document (une ligne JSON par enregistrement), lue en entier à chaque requête. Suffisant pour une maquette ; à remplacer par un schéma relationnel pour des volumes réels.',
      '- **Interfaces :** l’ERP, COSMOS et la messagerie sont simulés. Les contrats d’interface F01 à F08 restent à écrire avec les éditeurs retenus.',
      '- **Tests d’interface :** `tests/ui` demande Node, Playwright et Chrome ; ils ne tournent pas avec `unittest`.',
      '- **Rejets de ventes :** la donnée rejetée est écartée des analyses ; il n’y a pas encore d’import réel de fichier COSMOS, donc pas de contrôle de format ni de référentiel.', '']
open(os.path.join(R, 'BACKLOG.md'), 'w', encoding='utf-8').write('\n'.join(L)); print(len(L), 'lignes')
