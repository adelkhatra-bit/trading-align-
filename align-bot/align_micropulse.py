#!/usr/bin/env python3
"""ALIGN — source MICROPULSE (scalp M1), SÉPARÉE du plan canonique Pine v25.

Micropulse Simple est un indicateur TradingView indépendant (ligne blanche = entrée, rouge = SL, verte = TP).
Décision d'Adel (13 déc. 2026) : ses signaux arrivent sur la chaîne Telegram de LEUR marché, avec leurs
propres niveaux, étiquetés « Micropulse » (le « pas ALIGN » est derrière le bouton « Savoir plus »). Ce module ne touche JAMAIS :
  - BridgeStore (plan canonique Pine v25 / ROBOT V12) ;
  - le coach, « Je prends cette position », les positions virtuelles ALIGN ;
  - les décisions d'entrée ALIGN.
Il valide un message TradingView (source MICROPULSE_SIMPLE), garde les derniers événements par marché
(BTC ≠ GOLD, jamais mélangés) et décide s'il faut les annoncer (anti-doublon, anti-rafale, sortie seulement
après une entrée annoncée). Fail-closed : un champ manquant, un niveau incohérent ou un message trop vieux
n'est jamais annoncé, et aucun niveau n'est jamais fabriqué ici.
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque

SOURCE = "MICROPULSE_SIMPLE"
EVENEMENTS = ("ENTRY_LONG", "ENTRY_SHORT", "SORTIE_LONG", "SORTIE_SHORT")

# Au-delà, un scalp M1 est périmé : le prix a déjà bougé, on n'annonce rien.
MAX_AGE_MS = 180_000
# Écart maximal toléré entre le niveau d'entrée et le dernier cours reçu dans le même message.
ECART_MAX_ENTREE_COURS = 0.01
GARDER_PAR_MARCHE = 20

# Anti-rafale (secondes) : même marché + même sens.
INTERVALLE_MIN_S = 300
# Une position scalp annoncée sans sortie reçue est oubliée au bout de ce délai (aucun message).
POSITION_MAX_S = 3600
FLIP_APRES_SORTIE_S = 1800   # anti-flip-flop : pas d'entrée dans le sens opposé moins de 30 min après une sortie
VUS_MAX = 200

# Même règle que le Worker et le bridge : le marché vient du graphique réel (tickerid), jamais d'un libellé libre.
MARQUEURS_MARCHE = {"BTC": ("BTC", "XBT"), "GOLD": ("XAU", "GOLD")}
SYMBOLE_MARCHE = {"BTC": "BTCUSD", "GOLD": "XAUUSD"}


def marche_depuis_ticker(tickerid):
    """« BINANCE:BTCUSDT » → BTC ; « FOREXCOM:XAUUSD » → GOLD ; ambigu ou inconnu → None."""
    ticker = str(tickerid or "").strip()[:64].upper().split(":")[-1]
    if not ticker:
        return None
    trouves = [m for m, marqueurs in MARQUEURS_MARCHE.items() if any(k in ticker for k in marqueurs)]
    return trouves[0] if len(trouves) == 1 else None


def _nombre(valeur):
    """Nombre fini strictement positif, sinon None (« NaN », texte, booléen : refusés)."""
    if isinstance(valeur, bool):
        return None
    try:
        x = float(valeur)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and x > 0 else None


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
    interval = payload.get("interval")
    if isinstance(interval, bool) or str(interval if interval is not None else "").strip() != "1":
        return None, "unite_de_temps_non_m1"      # Micropulse = scalp M1 uniquement
    type_, sens = evenement.split("_", 1)
    bar = str(payload.get("bar_time") or "").strip()[:40]
    evt = {
        "id": "|".join((marche, evenement, bar or str(int(recu_ms // 60000)))),
        "marche": marche,
        "symbole": SYMBOLE_MARCHE[marche],
        "type": "ENTRY" if type_ == "ENTRY" else "SORTIE",
        "sens": sens,
        "recu_ms": int(recu_ms),
    }
    if evt["type"] == "ENTRY":
        entry, sl, tp = (_nombre(payload.get(k)) for k in ("entry", "sl", "tp"))
        if entry is None or sl is None or tp is None:
            return None, "niveaux_absents"
        bonne_geometrie = (sl < entry < tp) if sens == "LONG" else (tp < entry < sl)
        if not bonne_geometrie:
            return None, "geometrie_invalide"
        cours = _nombre(payload.get("close"))
        if cours is None:                      # sans cotation, impossible de vérifier que l'entrée est encore près du marché
            return None, "cours_absent"
        if abs(entry - cours) / cours > ECART_MAX_ENTREE_COURS:
            return None, "entree_loin_du_cours"
        if not ((sl < cours < tp) if sens == "LONG" else (tp < cours < sl)):
            return None, "cours_hors_sl_tp"    # le cours a déjà franchi le SL ou l'objectif : scalp périmé, rien n'est annoncé
        evt.update({"entry": entry, "sl": sl, "tp": tp})
    return evt, None


def _recu_ms(payload, maintenant_ms):
    """Heure de réception côté Worker (ajoutée par le relais) ; à défaut, maintenant."""
    valeur = payload.get("_received_ms") if isinstance(payload, dict) else None
    if isinstance(valeur, (int, float)) and not isinstance(valeur, bool) and 0 < valeur <= maintenant_ms + 5000:
        return int(valeur)
    return int(maintenant_ms)


class MicropulseStore:
    """Derniers événements Micropulse par marché, en mémoire du runner (aucun mélange BTC/GOLD)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._evenements = {m: deque(maxlen=GARDER_PAR_MARCHE) for m in MARQUEURS_MARCHE}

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


def decider(memoire, evt, now_ms):
    """Faut-il annoncer cet événement ? Retourne (envoyer, raison) et met la mémoire à jour.

    Mémoire (dans l'état du bot, donc conservée d'un run à l'autre) :
      vus : ids déjà traités (jamais renvoyés) ; derniers : « MARCHE|SENS » → dernière annonce (s) ;
      positions : « MARCHE|SENS » → scalp annoncé (livré) et pas encore clôturé.
    Un événement est marqué « vu » AVANT l'envoi : zéro doublon, même si l'envoi échoue (priorité d'Adel).
    """
    vus = memoire.setdefault("vus", [])
    if evt["id"] in vus:
        return False, "doublon"
    vus.append(evt["id"])
    del vus[:-VUS_MAX]
    if now_ms - evt["recu_ms"] > MAX_AGE_MS:
        return False, "trop_ancien"
    positions = memoire.setdefault("positions", {})
    derniers = memoire.setdefault("derniers", {})
    marche, sens, maintenant_s = evt["marche"], evt["sens"], now_ms / 1000.0
    cle = marche + "|" + sens          # un scalp LONG et un scalp SHORT ne s'écrasent jamais : chaque sortie retrouve SON entrée
    position = positions.get(cle)
    if isinstance(position, dict) and maintenant_s - float(position.get("t", 0)) > POSITION_MAX_S:
        positions.pop(cle, None)
        position = None
    if evt["type"] == "SORTIE":
        if not isinstance(position, dict):
            return False, "sortie_sans_entree"
        positions.pop(cle, None)
        return True, "sortie"
    if isinstance(position, dict):
        return False, "deja_en_position"
    sortie_opposee = float(memoire.get("sorties", {}).get(marche + "|" + ("SHORT" if sens == "LONG" else "LONG"), 0))
    if maintenant_s - sortie_opposee < FLIP_APRES_SORTIE_S:
        return False, "flip_apres_sortie"
    if maintenant_s - float(derniers.get(cle, 0)) < INTERVALLE_MIN_S:
        return False, "trop_proche"
    return True, "entree"


def valider_envoi(memoire, evt, now_ms):
    """À appeler APRÈS la livraison Telegram d'une ENTRÉE : seulement alors le scalp devient « ouvert » (sa sortie sera annoncée)
    et l'anti-rafale démarre. Une entrée jamais livrée n'ouvre rien : pas de sortie orpheline."""
    if evt.get("type") == "SORTIE":
        memoire.setdefault("sorties", {})[evt["marche"] + "|" + evt["sens"]] = now_ms / 1000.0
        return
    if evt.get("type") != "ENTRY":
        return
    cle = evt["marche"] + "|" + evt["sens"]
    maintenant_s = now_ms / 1000.0
    memoire.setdefault("derniers", {})[cle] = maintenant_s
    memoire.setdefault("positions", {})[cle] = {"entry": evt["entry"], "sl": evt["sl"], "tp": evt["tp"], "t": maintenant_s}


def _prix(x):
    return f"{x:,.2f}"


# Étiquette COURTE visible dans le message (« Micropulse » = le nom de l'indicateur). L'explication « ce n'est pas le plan ALIGN »
# n'encombre plus le message : elle est derrière le bouton « 🧠 Savoir plus » (demande d'Adel, 13 déc. : épuré, simple, efficace).
# La garde d'envoi (`_telegram_sortant_autorise`) exige cette étiquette : un message sans elle n'est jamais publié.
ETIQUETTE_FR = "Micropulse"
ETIQUETTE_EN = "Micropulse"


def _titre_et_source(evt, anglais):
    """Deux premières lignes : couleur + action (ENTRÉE / SORTIE + sens), puis « SCALP · marché »."""
    marche, sens = evt["marche"], evt["sens"]
    if evt["type"] == "SORTIE":
        titre = f"🏁 {'EXIT' if anglais else 'SORTIE'} {sens}"
    else:
        titre = f"{'🟢' if sens == 'LONG' else '🔴'} {'ENTRY' if anglais else 'ENTRÉE'} {sens}"
    return titre, f"⚡ SCALP · {marche}"


def _risque_gain_rr(evt):
    risque = abs(evt["entry"] - evt["sl"])
    gain = abs(evt["tp"] - evt["entry"])
    return risque, gain, (gain / risque if risque > 0 else 0.0)


def _ligne_zone(evt, anglais):
    """UNE ligne d'avertissement quand l'ENTRY est dans une zone FVG (contexte indicatif calculé par le bot ; jamais bloquant)."""
    fvg = (evt.get("contexte") or {}).get("fvg") if evt["type"] == "ENTRY" else None
    if not fvg:
        return None
    return f"⚠️ Inside an {fvg['ut']} FVG" if anglais else f"⚠️ Dans une FVG {fvg['ut']}"


RANGE_BAS_PCT = 33.0     # en dessous : bas du range ; au-dessus de RANGE_HAUT_PCT : haut du range ; entre les deux : milieu
RANGE_HAUT_PCT = 67.0


def _position_range(evt):
    """(lieu, favorable, pct, room, rng) pour une ENTRY dont le contexte porte le range M15, sinon None.
    lieu = "bas" / "milieu" / "haut" ; favorable = True (LONG en bas / SHORT en haut), False (LONG en haut / SHORT en bas), None (milieu).
    room = distance de l'ENTRY jusqu'au bord du range dans le sens du scalp. Information seulement : jamais bloquant."""
    if evt.get("type") != "ENTRY":
        return None
    rng = (evt.get("contexte") or {}).get("range")
    try:
        pct = float(rng["pct"])
        bas, haut = float(rng["bas"]), float(rng["haut"])
        entry = float(evt["entry"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (0.0 <= pct <= 100.0 and 0 < bas < haut):
        return None
    lieu = "bas" if pct <= RANGE_BAS_PCT else "haut" if pct >= RANGE_HAUT_PCT else "milieu"
    long = evt.get("sens") == "LONG"
    favorable = None if lieu == "milieu" else ((lieu == "bas") == long)
    room = (haut - entry) if long else (entry - bas)
    return lieu, favorable, pct, max(room, 0.0), rng


def _ligne_range(evt, anglais):
    """UNE ligne : où l'ENTRY se situe dans le range M15 (✅ bords favorables, ⚠️ bords défavorables, ➖ milieu)."""
    pos = _position_range(evt)
    if pos is None:
        return None
    lieu, favorable, pct, _room, _rng = pos
    icone = "➖" if favorable is None else "✅" if favorable else "⚠️"
    nom = {"bas": ("Bas du range", "Bottom of range"), "haut": ("Haut du range", "Top of range"),
           "milieu": ("Milieu du range", "Mid range")}[lieu][1 if anglais else 0]
    return f"{icone} {nom} ({pct:.0f} %)"


def _lignes_contexte_detail(evt, anglais):
    """Lignes de contexte ajoutées dans « Savoir plus » (FVG contenant l'ENTRY, obstacle avant le TP). Vide sans contexte."""
    ctx = evt.get("contexte") or {}
    lignes = []
    fvg, obstacle = ctx.get("fvg"), ctx.get("obstacle")
    if fvg:
        bornes = f"{_prix(fvg['bas'])} – {_prix(fvg['haut'])}"
        lignes.append(
            f"📦 The ENTRY is inside the {fvg['ut']} FVG ({bornes}): a range zone, price often comes back and bounces there. "
            "A 1-minute scalp has little edge in it." if anglais else
            f"📦 L'ENTRY est dans la FVG {fvg['ut']} ({bornes}) : zone de range, le prix y revient souvent et y rebondit. "
            "Un scalp M1 y a peu d'avantage.")
    if obstacle:
        cote_en, cote_fr = ("high", "plus haut") if evt["sens"] == "LONG" else ("low", "plus bas")
        lignes.append(
            f"🚧 Obstacle before your TP: {obstacle['ut']} swing {cote_en} at {_prix(obstacle['niveau'])}." if anglais else
            f"🚧 Obstacle avant ton TP : {cote_fr} {obstacle['ut']} à {_prix(obstacle['niveau'])}.")
    pos = _position_range(evt)
    if pos is not None:
        lieu, favorable, pct, room, rng = pos
        bornes = f"{_prix(rng['bas'])} – {_prix(rng['haut'])}"
        bord_en, bord_fr = ("high", "haut") if evt["sens"] == "LONG" else ("low", "bas")
        place = f"{_prix(room)} pts"
        if favorable is None:
            lignes.append(
                f"📏 M15 range {bornes}: the ENTRY is in the middle ({pct:.0f} %), an indecision zone. Scalps are better at the edges." if anglais else
                f"📏 Range M15 {bornes} : l'ENTRY est au milieu ({pct:.0f} %), zone d'indécision. Les scalps sont meilleurs sur les bords.")
        elif favorable:
            lignes.append(
                f"📏 M15 range {bornes}: the {evt['sens']} is taken from the {'bottom' if lieu == 'bas' else 'top'} ({pct:.0f} %): "
                f"{place} of room to the range {bord_en}, a wider move is possible." if anglais else
                f"📏 Range M15 {bornes} : le {evt['sens']} part du {lieu} du range ({pct:.0f} %) : {place} de place jusqu'au {bord_fr} du range, "
                "un mouvement plus large est possible.")
        else:
            lignes.append(
                f"📏 M15 range {bornes}: the {evt['sens']} is taken from the {'bottom' if lieu == 'bas' else 'top'} ({pct:.0f} %), "
                f"against the edge: only {place} to the range {bord_en}, so a short scalp is often crumbs." if anglais else
                f"📏 Range M15 {bornes} : le {evt['sens']} part du {lieu} du range ({pct:.0f} %), contre le bord : seulement {place} "
                f"jusqu'au {bord_fr} du range, un scalp court donne souvent des miettes.")
    if lignes:
        lignes.append("ℹ️ Context estimated by the bot: it is neither a signal nor an entry level." if anglais else
                      "ℹ️ Contexte estimé par le bot : ce n'est ni un signal ni un niveau d'entrée.")
    return lignes


def lignes_message(evt, anglais=False):
    """Message ÉPURÉ : titre en couleur (ENTRÉE/SORTIE + sens), « SCALP · marché », puis ENTRY / SL / TP en
    majuscules, le R:R et l'étiquette courte « Micropulse » (la source, jamais « ALIGN »). Tout le reste (« pas le plan ALIGN », risque, explications) est dans `detail_message`
    (bouton « Savoir plus »). Jamais présenté comme un plan ALIGN."""
    titre, source = _titre_et_source(evt, anglais)
    etiquette = ETIQUETTE_EN if anglais else ETIQUETTE_FR
    if evt["type"] == "SORTIE":
        return [titre, source, "Close the scalp." if anglais else "Clôture ton scalp.", f"📡 {etiquette}"]
    _, _, rr = _risque_gain_rr(evt)
    zone = _ligne_zone(evt, anglais)
    place = _ligne_range(evt, anglais)
    return [
        titre,
        source,
        *([zone] if zone else []),
        *([place] if place else []),
        f"🎯 ENTRY : {_prix(evt['entry'])}",
        f"🛑 SL : {_prix(evt['sl'])}",
        f"💰 TP : {_prix(evt['tp'])}",
        f"⚖️ R:R 1:{rr:.1f}",
        f"📡 {etiquette}",
    ]


def detail_message(evt, anglais=False):
    """Texte du bouton « 🧠 Savoir plus » : ce qui n'a pas sa place dans le message épuré. Aucun niveau ajouté ici
    (ceux du message restent la seule référence) ; rien n'est fabriqué : seules les valeurs reçues servent aux calculs."""
    marche = evt["marche"]
    source = f"SCALP · {marche} · {ETIQUETTE_EN if anglais else ETIQUETTE_FR}"
    if evt["type"] == "SORTIE":
        if anglais:
            return "\n".join([
                f"🧠 {source}", "━━━━━━━━━━━━━━━",
                f"🏁 Micropulse says the {evt['sens']} scalp on {marche} is over.",
                "⚠️ This is not the ALIGN plan: it is the M1 signal of the Micropulse indicator.",
                "✋ Nothing is closed for you: you close your own trade."])
        return "\n".join([
            f"🧠 {source}", "━━━━━━━━━━━━━━━",
            f"🏁 Micropulse dit que le scalp {evt['sens']} sur {marche} est terminé.",
            "⚠️ Ce n'est pas le plan ALIGN : c'est le signal M1 de l'indicateur Micropulse.",
            "✋ Rien n'est fermé à ta place : tu clôtures toi-même ta position."])
    risque, gain, rr = _risque_gain_rr(evt)
    if anglais:
        return "\n".join([
            f"🧠 {source}", "━━━━━━━━━━━━━━━",
            "⚠️ Not the ALIGN plan: this is the M1 (1-minute) signal of the Micropulse indicator.",
            *_lignes_contexte_detail(evt, True),
            "🔥 High risk: a very short trade, the price moves fast.",
            f"⚖️ Risk {risque:,.2f} pts for {gain:,.2f} pts targeted (R:R 1:{rr:.1f}).",
            "✋ Nothing is executed for you: you place the order yourself.",
            "⏱ If the price has already moved far from ENTRY, do not chase it.",
            "🏁 An EXIT message tells you when Micropulse says to close the scalp."])
    return "\n".join([
        f"🧠 {source}", "━━━━━━━━━━━━━━━",
        "⚠️ Pas le plan ALIGN : c'est le signal M1 (bougie 1 minute) de l'indicateur Micropulse.",
        *_lignes_contexte_detail(evt, False),
        "🔥 Risque élevé : trade très court, le prix bouge vite.",
        f"⚖️ Risque {risque:,.2f} pts pour {gain:,.2f} pts visés (R:R 1:{rr:.1f}).",
        "✋ Rien n'est exécuté à ta place : tu places l'ordre toi-même.",
        "⏱ Si le prix est déjà loin de l'ENTRY, ne cours pas après.",
        "🏁 Un message SORTIE te prévient quand Micropulse dit de clôturer le scalp."])
