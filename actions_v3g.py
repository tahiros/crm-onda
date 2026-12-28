"""Version 3, carte du réseau : occupation et chiffre d'affaires par aéroport, détail par concession et par concessionnaire.

Ce module ne fait que lire : il réunit les listes que le profil a le droit de voir et les confie à `cartographie.py`,
qui calcule. Une liste que le profil ne peut pas lire est remplacée par None, et l'écran affiche « Réservé ».
"""
import cartographie
from extensions import action, E
from actions_v3 import interne
from actions_v3e import controler_export


def _lu(x, t):
    return x.liste(t) if x.peut(t, 'l') else None


def _suivi(x):
    return {t: _lu(x, t) for t in cartographie.SUIVIS}


def _acces(x):
    interne(x)
    x.exige('espaces', 'l')
    x.exige('ventes', 'l')


def _aeroport(x, d):
    if not d.get('aeroport'):
        raise E('Indiquez l’aéroport.')
    a = x.get('aeroports', str(d['aeroport']), False)
    if not a:
        raise E('Aéroport inconnu.', 404)
    return a


def _reseau(x, d):
    return cartographie.carte_reseau(x.liste('aeroports'), x.liste('espaces'), x.liste('pdvs'), x.liste('ventes'),
                                     activite=str(d.get('activite') or '') or None, region=str(d.get('region') or '') or None)


@action
def carte_reseau(x, d):
    """Un point par aéroport : occupation, chiffre d'affaires du mois et de l'année face à l'an passé, dépense par passager."""
    _acces(x)
    return _reseau(x, d)


@action
def carte_aeroport(x, d):
    """Détail d'un aéroport : ses concessions, une ligne par espace, et ses concessionnaires avec leur activité."""
    _acces(x)
    a = _aeroport(x, d)
    return cartographie.fiche_aeroport(a, x.liste('espaces'), x.liste('pdvs'), x.liste('ventes'), x.liste('comptes') if x.peut('comptes', 'l') else [],
                                       _lu(x, 'conventions'), _suivi(x))


@action
def carte_concessionnaire(x, d):
    """Un concessionnaire dans un aéroport : performance, concessions, journal d'activité, autres aéroports où il est présent."""
    _acces(x)
    x.exige('comptes', 'l')
    a = _aeroport(x, d)
    c = x.get('comptes', str(d.get('compte') or ''), False)
    if not c:
        raise E('Compte inconnu.', 404)
    r = cartographie.fiche_concessionnaire(a, c, x.liste('aeroports'), x.liste('espaces'), x.liste('pdvs'), x.liste('ventes'), _lu(x, 'conventions'), _suivi(x))
    if r is None:
        raise E('Ce compte n’exploite aucun point de vente dans cet aéroport.', 404)
    return r


@action
def couche_carte(x, d):
    """La carte du réseau au format GeoJSON, pour la charger dans un SIG. Soumise au droit d'export et tracée au journal."""
    _acces(x)
    carte = _reseau(x, d)
    refus = controler_export(x, 'espaces', len(carte['aeroports']), 'Carte du réseau', 'GeoJSON')
    if refus:
        raise E(*refus)
    return cartographie.couche_geojson(carte)
