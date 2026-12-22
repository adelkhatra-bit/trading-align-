"""Zones de stops ESTIMÉES à partir des bougies. Observation seule : rien ici ne décide, ne bloque ni n'affiche.

Aucun carnet d'ordres global n'existe pour ces marchés : on repère les niveaux où des stops
s'accumulent souvent (haut/bas de la veille, sommets et creux pas encore repris, chiffres ronds).
"""
from __future__ import annotations

import math

PAS_ROND = {"GOLD": 10.0, "BTC": 500.0}


def _pivots(bougies, cle, signe, g=3):
    """Sommets (signe=1) ou creux (signe=-1) jamais dépassés depuis leur formation."""
    trouves = []
    for i in range(g, len(bougies) - g):
        v = bougies[i][cle]
        voisins = bougies[i - g:i] + bougies[i + 1:i + g + 1]
        if all(signe * v >= signe * b[cle] for b in voisins) and all(signe * v >= signe * b[cle] for b in bougies[i + 1:]):
            trouves.append(v)
    return trouves


def zones_stops(r, marche, prix, maximum=3):
    """Zones au-dessus et au-dessous du prix, de la plus proche à la plus lointaine.

    Chaque zone : niveau, sources, poids (nombre de repères regroupés à moins de 0,25 ATR).
    """
    atr = float((r or {}).get("atr") or 0.0)
    if not prix or atr <= 0:
        return {"au_dessus": [], "en_dessous": []}
    resultat = {}
    for nom, signe, cle in (("au_dessus", 1, "h"), ("en_dessous", -1, "l")):
        reperes = []
        jours = r.get("bd") or []
        if len(jours) >= 2:
            reperes.append((jours[-2][cle], "veille"))
        for serie, source in (("b15_long", "15m"), ("b1h_long", "1h")):
            reperes += [(v, source) for v in _pivots(r.get(serie) or [], cle, signe)]
        pas = PAS_ROND.get(marche)
        if pas:
            rond = (math.floor(prix / pas) + 1) * pas if signe == 1 else (math.ceil(prix / pas) - 1) * pas
            reperes.append((rond, "rond"))
        devant = sorted((x for x in reperes if signe * (x[0] - prix) > 0), key=lambda x: signe * x[0])
        zones = []
        for niveau, source in devant:
            if zones and abs(niveau - zones[-1]["niveau"]) <= 0.25 * atr:
                zones[-1]["poids"] += 1
                if source not in zones[-1]["sources"]:
                    zones[-1]["sources"].append(source)
            else:
                zones.append({"niveau": round(float(niveau), 2), "sources": [source], "poids": 1})
        resultat[nom] = zones[:maximum]
    return resultat
