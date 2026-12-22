"""Zones de stops ESTIMÉES à partir des bougies. Observation seule : rien ici ne décide, ne bloque ni n'affiche.

Aucun carnet d'ordres global n'existe pour ces marchés : on repère les niveaux où des stops
s'accumulent souvent (haut/bas de la veille, sommets et creux pas encore repris, chiffres ronds).
"""
from __future__ import annotations

import json
import math
import tempfile
import os
import time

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


CASSURE_NETTE = {"GOLD": 5.0}   # 50 pips sur l'or ; BTC : un ATR


def zones_historiques(series, prix, atr, market=None, maximum=3, g=5, maintenant=None):
    """Zones de support / résistance du passé, selon la méthode du propriétaire. Observation seule.

    - une zone réunit les retournements de prix proches, à au moins deux dates différentes ;
    - elle n'est cassée que par une clôture 1h nette (50 pips sur l'or) au-delà du bord ;
    - une zone cassée change de rôle (résistance devenue support et inversement) ;
    - idée d'entrée : au milieu de la zone, stop de l'autre côté, juste à l'extérieur.
    """
    atr = float(atr or 0.0)
    if not prix or atr <= 0:
        return {"au_dessus": [], "touchee": [], "en_dessous": []}
    series = series or {}
    maintenant = time.time() if maintenant is None else maintenant
    pivots = []
    for unite, bougies in series.items():
        bougies = bougies or []
        for i in range(g, len(bougies) - g):
            fenetre = bougies[i - g:i + g + 1]
            b = bougies[i]
            if b["h"] >= max(x["h"] for x in fenetre):
                pivots.append((float(b["h"]), int(b["t"]) // 86400, unite))
            if b["l"] <= min(x["l"] for x in fenetre):
                pivots.append((float(b["l"]), int(b["t"]) // 86400, unite))
    groupes = []
    for pivot in sorted(pivots):
        if groupes and pivot[0] - groupes[-1][0][0] <= atr:
            groupes[-1].append(pivot)
        else:
            groupes.append([pivot])
    seuil = CASSURE_NETTE.get(market, atr)
    closes_h1 = [b for b in series.get("h1") or [] if b["t"] + 3600 <= maintenant]
    closes = [b["c"] for b in closes_h1]
    derniere = closes_h1[-1] if closes_h1 else None
    marge = 0.25 * atr
    zones = []
    for groupe in groupes:
        jours = {p[1] for p in groupe}
        if len(jours) < 2:
            continue
        bas, haut = groupe[0][0], groupe[-1][0]
        if haut - bas < marge:
            bas, haut = bas - marge / 2, haut + marge / 2
        role = None
        for c in closes:
            if c >= haut + seuil:
                role = "support"
            elif c <= bas - seuil:
                role = "resistance"
        if role is None:
            role = "support" if prix > haut else "resistance" if prix < bas else None
        milieu = (bas + haut) / 2
        idee = None
        if role:
            sens = "LONG" if role == "support" else "SHORT"
            stop = bas - marge if role == "support" else haut + marge
            idee = {"sens": sens, "entree": round(milieu, 3), "stop": round(stop, 3)}
        # Manipulation : la mèche de la dernière bougie 1h dépasse la zone mais la clôture revient dedans ou avant.
        manipulation = bool(derniere) and (
            (role == "resistance" and derniere["h"] > haut and derniere["c"] <= haut) or
            (role == "support" and derniere["l"] < bas and derniere["c"] >= bas))
        zones.append({"bas": round(bas, 3), "haut": round(haut, 3), "role": role, "touches": len(jours),
                      "unites": sorted({p[2] for p in groupe}), "idee": idee, "manipulation": manipulation})
    return {
        "au_dessus": sorted((z for z in zones if z["bas"] > prix), key=lambda z: z["bas"])[:maximum],
        "touchee": [z for z in zones if z["bas"] <= prix <= z["haut"]],
        "en_dessous": sorted((z for z in zones if z["haut"] < prix), key=lambda z: -z["haut"])[:maximum],
    }


def zone_a_signaler(historique, prix, deja, maintenant, market=None, atr=0.0, repos=4 * 3600):
    """Zone du passé sur laquelle le prix vient d'arriver et pas encore signalée. Renvoie (zone, mémoire à garder)."""
    deja = [d for d in (deja or []) if maintenant - d.get("t", 0) < repos]
    for z in (historique or {}).get("touchee") or []:
        if z.get("role") and not any(z["bas"] <= d["haut"] and z["haut"] >= d["bas"] for d in deja):
            return z, deja + [{"bas": z["bas"], "haut": z["haut"], "t": maintenant}]
    return None, deja


CHEMIN_GRAPHIQUE = os.path.join(tempfile.gettempdir(), "align_zones_graphique_{}.json")
FRAICHEUR_GRAPHIQUE = 15 * 60
MARCHES_GRAPHIQUE = {"XAUUSD": "GOLD", "BTCUSD": "BTC"}


def enregistrer_graphique(payload, maintenant=None, chemin=CHEMIN_GRAPHIQUE):
    """Range les zones envoyées par le graphique TradingView. Renvoie True si elles sont lisibles."""
    marche = MARCHES_GRAPHIQUE.get(str((payload or {}).get("symbol") or "").upper())
    zones = []
    for z in (payload or {}).get("zones") or []:
        try:
            bas, haut, touches, role = float(z[0]), float(z[1]), int(z[2]), int(z[3])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if 0 < bas <= haut:
            zones.append({"bas": bas, "haut": haut, "touches": touches,
                          "role": "support" if role > 0 else "resistance" if role < 0 else None})
    if not marche or not zones:
        return False
    ecart = payload.get("ecart_topstep")
    donnees = {"recu": time.time() if maintenant is None else maintenant, "zones": zones[:12],
               "ecart_topstep": float(ecart) if isinstance(ecart, (int, float)) else None}
    try:
        sens, entree, stop = payload.get("signal")
        if int(sens) in (-1, 1) and float(entree) > 0 and float(stop) > 0 and (float(entree) - float(stop)) * int(sens) > 0:
            donnees["signal"] = {"sens": int(sens), "entree": float(entree), "stop": float(stop)}
    except (TypeError, ValueError):
        pass
    cible = chemin.format(marche)
    with open(cible + ".tmp", "w", encoding="utf-8") as f:
        json.dump(donnees, f)
    os.replace(cible + ".tmp", cible)
    return True


def historique_graphique(marche, prix, maintenant=None, chemin=CHEMIN_GRAPHIQUE):
    """Zones du graphique, si elles sont récentes. Sinon None (le bot garde ses propres zones)."""
    try:
        with open(chemin.format(marche), encoding="utf-8") as f:
            d = json.load(f)
        if (time.time() if maintenant is None else maintenant) - d["recu"] > FRAICHEUR_GRAPHIQUE:
            return None
        zones = [dict(z, ecart_topstep=d.get("ecart_topstep")) for z in d["zones"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return {"au_dessus": [z for z in zones if z["bas"] > prix],
            "touchee": [z for z in zones if z["bas"] <= prix <= z["haut"]],
            "en_dessous": [z for z in zones if z["haut"] < prix]}


def signal_graphique(marche, maintenant=None, chemin=CHEMIN_GRAPHIQUE):
    """LONG / SHORT affiché sur le graphique, s'il vient d'arriver (6 minutes au plus). Sinon None."""
    try:
        with open(chemin.format(marche), encoding="utf-8") as f:
            d = json.load(f)
        if (time.time() if maintenant is None else maintenant) - d["recu"] > 6 * 60:
            return None
        return dict(d["signal"], ecart_topstep=d.get("ecart_topstep"))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def texte_signal(marche, signal):
    """Essai tiré du graphique : entrée, stop, objectifs, avec le niveau TopStep à côté."""
    sens, entree, stop = signal["sens"], signal["entree"], signal["stop"]
    risque = abs(entree - stop)
    top = signal.get("ecart_topstep")

    def niveau(v):
        return "{:.2f}".format(v) + ("" if top is None else "  |  TopStep {:.2f}".format(v + top))

    return "\n".join([
        "🧪 {} ESSAI DE ZONE — {}".format(marche, "LONG 🟢" if sens == 1 else "SHORT 🔴"),
        "Entrée : " + niveau(entree),
        "Stop : " + niveau(stop),
        "Objectif 1 : " + niveau(entree + sens * risque),
        "Objectif 2 : " + niveau(entree + sens * 2 * risque),
        "Non prouvé : observation, sans argent",
    ])


def texte_zone(marche, zone, prix, atr, du_graphique=None):
    """Message court en français : information, jamais un ordre d'entrée.

    du_graphique dit d'ou viennent les bornes. Le 22 decembre, le message BTC annoncait
    48674 - 49074 pendant que le graphique affichait 48689 - 48965 : deux zones differentes,
    parce que le graphique n'avait rien envoye et que le bot avait calcule les siennes sur
    les bougies Bybit, qui ne cotent pas au meme prix. Les deux chiffres etaient justes, mais
    rien ne le disait. Le message nomme donc sa source.
    """
    support = zone["role"] == "support"
    seuil = CASSURE_NETTE.get(marche, float(atr or 0.0))
    limite = zone["bas"] - seuil if support else zone["haut"] + seuil
    if prix > zone["haut"]:
        ecart = "Zone {:.2f} $ sous le prix".format(prix - zone["haut"])
    elif prix < zone["bas"]:
        ecart = "Zone {:.2f} $ au-dessus du prix".format(zone["bas"] - prix)
    else:
        ecart = "Le prix est dans la zone"
    lignes = [
        "📍 {} {} du passé".format(marche, "SUPPORT 🟩" if support else "RÉSISTANCE 🟥"),
        "Zone : {:.2f} – {:.2f}".format(zone["bas"], zone["haut"]),
        "{} rebonds (jours différents)".format(zone["touches"]),
        "Prix : {:.2f}".format(prix),
        ecart,
        "Si ça tient : {}".format("hausse" if support else "baisse"),
        "Cassée si 1 h ferme {} {:.2f}".format("sous" if support else "au-dessus", limite),
    ]
    top = zone.get("ecart_topstep")
    if top is not None:
        lignes.insert(2, "TopStep ≈ {:.2f} – {:.2f}".format(zone["bas"] + top, zone["haut"] + top))
    if du_graphique is True:
        lignes.append("Source : zones de ton graphique")
    elif du_graphique is False:
        lignes.append("Source : calcul du bot — le graphique n'a rien envoyé")
        lignes.append("(prix du bot et du graphique peuvent différer)")
    return "\n".join(lignes)
