#!/usr/bin/env python3
"""ALIGN — source ALIGN_TABLEAU : le plan tracé par l'indicateur unique du graphique.

Décision d'Adel (23 déc. 2026) : le v25 est retiré, « ALIGN TABLEAU » devient la source unique
de vérité. L'indicateur `align-bot/pine/ALIGN_TABLEAU.pine` trace le plan sur le graphique
(entrée, stop, TP 1/2/3, stop suiveur) ; ce module reçoit ce même plan en JSON pour que le BOT
puisse l'annoncer sur Telegram, avec EXACTEMENT les niveaux affichés à l'écran.

Ce module est une boîte séparée, sur le modèle de `align_micropulse` : il ne touche ni BridgeStore
(plan canonique historique), ni ROBOT V12, ni les positions virtuelles ALIGN. Il ne fabrique
aucun niveau : un champ manquant, une géométrie incohérente ou un message périmé n'est jamais
annoncé (fail-closed).
"""
from __future__ import annotations

import threading
import time
from collections import deque

# Les règles de marché et de validation numérique sont déjà écrites une fois : on les réutilise.
from align_micropulse import SYMBOLE_MARCHE, _nombre, _recu_ms, marche_depuis_ticker

SOURCE = "ALIGN_TABLEAU"

# Un plan tracé reste exploitable plus longtemps qu'un scalp M1, mais pas indéfiniment :
# au-delà, le prix est sorti de la zone et le plan affiché n'est plus celui du graphique.
MAX_AGE_MS = 900_000
GARDER_PAR_MARCHE = 20

PLAN = "PLAN"
PLAN_EFFACE = "PLAN_EFFACE"
TP_ATTEINTS = ("TP1", "TP2", "TP3")
STOP_DEPLACE = "STOP_DEPLACE"
EVENEMENTS = (PLAN, PLAN_EFFACE) + TP_ATTEINTS + (STOP_DEPLACE,)

SENS = ("LONG", "SHORT")


def _niveaux_coherents(sens, entry, sl, objectifs):
    """Le stop d'un côté de l'entrée, les objectifs de l'autre, et dans l'ordre."""
    if sens == "LONG":
        if not sl < entry:
            return False
        ordonnes = [o for o in objectifs if o is not None]
        return all(o > entry for o in ordonnes) and ordonnes == sorted(ordonnes)
    if not entry < sl:
        return False
    ordonnes = [o for o in objectifs if o is not None]
    return all(o < entry for o in ordonnes) and ordonnes == sorted(ordonnes, reverse=True)


def normaliser(payload, recu_ms):
    """Message TradingView → événement propre, ou (None, raison). Jamais de niveau inventé."""
    if not isinstance(payload, dict) or payload.get("source") != SOURCE:
        return None, "source_inconnue"
    evenement = str(payload.get("event") or "").strip().upper()
    if evenement not in EVENEMENTS:
        return None, "evenement_inconnu"
    marche = marche_depuis_ticker(payload.get("tickerid"))
    if marche is None:
        return None, "marche_inconnu"
    bar = str(payload.get("bar_time") or "").strip()[:40]
    evt = {
        "id": "|".join((marche, evenement, bar or str(int(recu_ms // 60000)))),
        "marche": marche,
        "symbole": SYMBOLE_MARCHE[marche],
        "evenement": evenement,
        "recu_ms": int(recu_ms),
        "texte": str(payload.get("texte") or "").strip()[:400],
    }
    if evenement == PLAN_EFFACE:
        return evt, None

    sens = str(payload.get("sens") or "").strip().upper()
    if sens not in SENS:
        return None, "sens_inconnu"
    evt["sens"] = sens

    if evenement == STOP_DEPLACE:
        stop_suiveur = _nombre(payload.get("stop_suiveur"))
        if stop_suiveur is None:
            return None, "stop_suiveur_absent"
        evt["stop_suiveur"] = stop_suiveur
        return evt, None

    if evenement in TP_ATTEINTS:
        niveau = _nombre(payload.get(evenement.lower()))
        if niveau is None:
            return None, "niveau_objectif_absent"
        evt[evenement.lower()] = niveau
        return evt, None

    entry = _nombre(payload.get("entry"))
    sl = _nombre(payload.get("sl"))
    tp1 = _nombre(payload.get("tp1"))
    if entry is None or sl is None or tp1 is None:
        return None, "niveaux_absents"
    tp2 = _nombre(payload.get("tp2"))
    tp3 = _nombre(payload.get("tp3"))
    if not _niveaux_coherents(sens, entry, sl, [tp1, tp2, tp3]):
        return None, "geometrie_invalide"
    evt.update({"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3})

    zone_basse = _nombre(payload.get("zone_low"))
    zone_haute = _nombre(payload.get("zone_high"))
    if zone_basse is not None and zone_haute is not None and zone_basse <= zone_haute:
        evt.update({"zone_low": zone_basse, "zone_high": zone_haute})
    return evt, None


class TableauStore:
    """Derniers plans ALIGN TABLEAU par marché, en mémoire du runner (BTC et GOLD jamais mélangés)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._evenements = {m: deque(maxlen=GARDER_PAR_MARCHE) for m in SYMBOLE_MARCHE}

    def ingest(self, payload, now_ms=None):
        maintenant = int(now_ms if now_ms is not None else time.time() * 1000)
        evt, erreur = normaliser(payload, _recu_ms(payload, maintenant))
        if erreur:
            return 422, {"ok": False, "error": erreur}
        with self._lock:
            file = self._evenements[evt["marche"]]
            if any(e["id"] == evt["id"] for e in file):
                return 200, {"ok": True, "duplicate": True, "id": evt["id"]}
            file.append(evt)
        return 200, {"ok": True, "duplicate": False, "id": evt["id"]}

    def read(self, symbole, now_ms=None):
        """Événements encore frais d'UN marché, du plus ancien au plus récent."""
        maintenant = int(now_ms if now_ms is not None else time.time() * 1000)
        marche = marche_depuis_ticker(symbole)
        if marche is None:
            return 400, {"ok": False, "error": "unsupported_symbol"}
        with self._lock:
            frais = [dict(e) for e in self._evenements[marche] if 0 <= maintenant - e["recu_ms"] <= MAX_AGE_MS]
        return 200, {"ok": True, "market": marche, "events": frais}
