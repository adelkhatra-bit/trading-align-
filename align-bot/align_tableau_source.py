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

import os
import re
import threading
import time
from collections import deque

# Les règles de marché et de validation numérique sont déjà écrites une fois : on les réutilise.
from align_micropulse import SYMBOLE_MARCHE, _nombre, _recu_ms, marche_depuis_ticker

SOURCE = "ALIGN_TABLEAU"

# Un plan tracé reste exploitable plus longtemps qu'un scalp M1, mais pas indéfiniment :
# au-delà, le prix est sorti de la zone et le plan affiché n'est plus celui du graphique.
MAX_AGE_MS = 900_000
# Une entrée ne se recopie que tout de suite ; un TP, un stop ou une sortie restent utiles plus longtemps.
MAX_AGE_PLAN_MS = 180_000
GARDER_PAR_MARCHE = 20

PLAN = "PLAN"
PLAN_EFFACE = "PLAN_EFFACE"
TP_ATTEINTS = ("TP1", "TP2", "TP3")
STOP_DEPLACE = "STOP_DEPLACE"
CASSURES = ("CASSURE_HAUT", "CASSURE_BAS")
PREPARATION = "PREPARATION"        # pre-alerte : aucun niveau, jamais une entree
OBJECTIF_DEPLACE = "OBJECTIF_DEPLACE"      # la tendance continue : TP 2 / TP 3 repousses
RETOURNEMENT = "RETOURNEMENT"      # avertissement : la M1 se retourne contre la position, sans sortie
INFOS = ("TENDANCE", "ZONE", "CASSURE_ZONE")      # la 4 h change de sens, zone touchee, zone / order block / FVG casse : jamais une entree
EVENEMENTS = (PLAN, PLAN_EFFACE) + TP_ATTEINTS + (STOP_DEPLACE, RETOURNEMENT, PREPARATION, OBJECTIF_DEPLACE) + CASSURES + INFOS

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
        "texte": str(payload.get("texte") or "").strip()[:600],
        "moteur": str(payload.get("moteur") or "").strip()[:40],
    }
    # Contexte du graphique, pour le contrôle avant annonce (`_nombre` n'accepte que des prix positifs).
    if str(payload.get("jour")) in ("-1", "0", "1"):
        evt["jour"] = int(payload["jour"])
    if str(payload.get("h1")) in ("-1", "0", "1"):
        evt["h1"] = int(payload["h1"])
    if _nombre(payload.get("atr15")) is not None:
        evt["atr15"] = _nombre(payload.get("atr15"))
    if evenement == PLAN_EFFACE:
        return evt, None

    sens = str(payload.get("sens") or "").strip().upper()
    if sens not in SENS:
        return None, "sens_inconnu"
    evt["sens"] = sens
    if evenement in TP_ATTEINTS + (STOP_DEPLACE, RETOURNEMENT):      # rappel facultatif de la position en cours, pour la protection
        for cle in ("entry", "sl"):
            if _nombre(payload.get(cle)) is not None:
                evt[cle] = _nombre(payload.get(cle))
    if evenement in (RETOURNEMENT, PREPARATION) + INFOS:
        return evt, None
    if evenement == OBJECTIF_DEPLACE:
        tp3 = _nombre(payload.get("tp3"))
        if tp3 is None:
            return None, "niveau_objectif_absent"
        evt.update({"tp2": _nombre(payload.get("tp2")), "tp3": tp3})
        return evt, None

    if evenement in CASSURES:
        niveau = _nombre(payload.get("niveau"))
        if niveau is None:
            return None, "niveau_cassure_absent"
        if (sens == "LONG") != (evenement == "CASSURE_HAUT"):
            return None, "sens_incoherent"
        evt["niveau"] = niveau
        return evt, None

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


# ───────────────────────────── annonce Telegram ─────────────────────────────
# Memoire par marche, conservee dans l'etat du bot : {marche: {"dernier_id": ..., "dernier_ms": ...}}
INTERVALLE_MIN_S = 60          # deux plans du meme marche a moins d'une minute : le second attend
VUS_MAX = 60


def decider(memoire, evt, now_ms):
    """Faut-il annoncer cet evenement ? Retourne (envoyer, raison). Ne modifie pas la memoire."""
    if not isinstance(evt, dict) or evt.get("marche") not in SYMBOLE_MARCHE:
        return False, "evenement_invalide"
    marche = memoire.setdefault(evt["marche"], {})
    if evt["id"] in (marche.get("vus") or []):
        return False, "doublon"
    if now_ms - int(evt.get("recu_ms") or 0) > (MAX_AGE_PLAN_MS if evt.get("evenement") in (PLAN, PREPARATION) else MAX_AGE_MS):
        return False, "perime"
    if evt.get("evenement") != PLAN:      # sortie, TP et stop : jamais retardés
        return True, "ok"
    dernier = int(marche.get("dernier_ms") or 0)
    if dernier and (now_ms - dernier) < INTERVALLE_MIN_S * 1000:
        return False, "trop_rapproche"
    return True, "ok"


def valider_envoi(memoire, evt, now_ms):
    """A appeler UNIQUEMENT apres une livraison Telegram reussie."""
    marche = memoire.setdefault(evt["marche"], {})
    vus = marche.setdefault("vus", [])
    vus.append(evt["id"])
    del vus[:-VUS_MAX]
    if evt.get("evenement") == PLAN:
        marche["dernier_ms"] = int(now_ms)


ICONES = {"GOLD": "🥇", "BTC": "🟠"}


PINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_TABLEAU.pine")
_VERSION = {}


def version_attendue(chemin=PINE):
    """Version du tableau dans le dépôt, ou None si illisible (dans le doute, on n'accuse pas l'alerte)."""
    if chemin not in _VERSION:
        try:
            with open(chemin, encoding="utf-8") as f:
                trouve = re.search(r'^VERSION_MOTEUR = "([^"]+)"', f.read(), re.M)
            _VERSION[chemin] = trouve.group(1) if trouve else None
        except OSError:
            _VERSION[chemin] = None
    return _VERSION[chemin]


def controler(evt, attendue=None):
    """(refus, avertissements) avant d'annoncer une entrée. Deuxième verrou, indépendant du graphique.

    refus : l'entrée viole une règle mesurée de l'or (contre le jour sans la 1 h, stop trop serré). Rien n'est recalculé :
    on relit les valeurs envoyées par le graphique. Valeur absente = règle non jugée."""
    if evt.get("evenement") not in (PLAN, PREPARATION):
        return [], []
    refus, avis = [], []
    attendue = attendue or version_attendue()
    if attendue and evt.get("moteur") != attendue:
        avis.append("Alerte TradingView pas à jour : dis-le à Claude")
    if evt["marche"] == "GOLD":
        sens = 1 if evt.get("sens") == "LONG" else -1
        if evt.get("jour") == -sens and evt.get("h1") != sens:      # même règle que f_contreJour ; 1 h absente = refus
            refus.append("contre la tendance du jour")
        if evt["evenement"] == PLAN and evt.get("atr15") and abs(evt["entry"] - evt["sl"]) < 0.99 * evt["atr15"]:
            refus.append("stop trop serré")
    return refus, avis


def _px(x):
    return "—" if x is None else ("%.5f" % x).rstrip("0").rstrip(".")


def lignes_message(evt):
    """Le message Telegram, avec EXACTEMENT les niveaux affiches sur le graphique, après contrôle."""
    refus, avis = controler(evt)
    if refus:
        return [f"{ICONES.get(evt['marche'], '')} {evt['marche']} — ALIGN TABLEAU".strip(), "⛔ SIGNAL REFUSÉ — n'entre pas",
                "Raison : " + " et ".join(refus)] + ["⚠️ " + a for a in avis]
    return _lignes_message(evt) + ["⚠️ " + a for a in avis]


# Le graphique écrit sans accents : ils sont remis ici, à l'affichage seulement (aucun prix ni aucun mot de décision ne change).
_PHRASES = (("STOP TOUCHE", "STOP TOUCHÉ"), ("SUPPORT casse,", "SUPPORT cassé,"), ("deja touche ", "déjà touché "), ("a touche l'", "a touché l'"), ("Prepare-toi", "Prépare-toi"),
            ("casse a la", "cassé à la"), ("retourne a la", "retourne à la"), (" a l'", " à l'"), ("cassee a ", "cassée à "), ("reduite a ", "réduite à "),
            ("Stop a respecter", "Stop à respecter"), (" refuse : ", " refusé : "), ("place un ordre", "placé un ordre"), ("trop serre", "trop serré"),
            ("ont tourne", "ont tourné"))
_MOTS = {a: b for a, b in (x.split(">") for x in (
    "annoncee>annoncée annulee>annulée baissiere>baissière cassee>cassée comblee>comblée confirmee>confirmée CONFIRMEE>CONFIRMÉE "
    "deja>déjà Deja>Déjà DEPLACE>DÉPLACÉ derniere>dernière derriere>derrière disparait>disparaît EFFACE>EFFACÉ entree>entrée Entree>Entrée "
    "ENTREE>ENTRÉE ferie>férié haussiere>haussière meme>même memes>mêmes prevu>prévu prevue>prévue PREPARATION>PRÉPARATION protege>protège "
    "reduite>réduite reelle>réelle REPOUSSE>REPOUSSÉ resistance>résistance Resistance>Résistance RESISTANCE>RÉSISTANCE systeme>système "
    "estimee>estimée estime>estimé estimes>estimés TOUCHEE>TOUCHÉE touchee>touchée unites>unités mesuree>mesurée regle>règle prete>prête cote>côté").split())}
_MOT = re.compile(r"\b(" + "|".join(_MOTS) + r")\b")
_ECART = re.compile(r"Ecart avec l'entree\s+([+-]?\d+(?:\.\d+)?) pts")
_QUATRE_NEUTRE = re.compile(r"(4h neutre[^\n]*?) \(dans le sens de la 4h\)")


def clarifier(texte):
    """Français correct, et une sortie dit tout de suite si c'est un gain ou une perte (demande d'Adel, 24/12/2026)."""
    ecart = _ECART.search(texte)
    if ecart:
        pts = float(ecart.group(1))
        if pts > 0:
            texte = texte.replace("🛑 STOP TOUCHE, SORS", "🟢 STOP SUIVEUR TOUCHE, SORS EN GAIN")
        resultat = "✅ Gain" if pts > 0 else "❌ Perte" if pts < 0 else "⚪ Sortie à l'entrée"
        texte = texte.replace(ecart.group(0), f"{resultat} : {pts:+.2f} pts")
    texte = _QUATRE_NEUTRE.sub(r"\1", texte)
    texte = texte.replace("STOP SUIVEUR TOUCHE,", "STOP SUIVEUR TOUCHÉ,")
    for brut, juste in _PHRASES:
        texte = texte.replace(brut, juste)
    texte = _MOT.sub(lambda m: _MOTS[m.group(1)], texte)
    return re.sub(r"(?i)pre-alerte", lambda m: "PRÉ-ALERTE" if m.group(0).isupper() else "pré-alerte", texte)


def _lignes_message(evt):
    ev = evt.get("evenement")
    marche = evt.get("marche")
    # Le texte vient du graphique lui-même : mêmes prix, prix TopStep compris.
    texte = [x.strip() for x in clarifier(str(evt.get("texte") or "")).replace("\n", " · ").split(" · ") if x.strip()]
    titre = f"{ICONES.get(marche, '')} {marche} — ALIGN TABLEAU".strip()
    if ev == PLAN:
        if any(x.startswith("TP 1") for x in texte):
            return [titre, "✅ ENTRY READY — entrée confirmée", "🟩 ACHAT" if evt.get("sens") == "LONG" else "🟥 VENTE"] + [("🧭 " + x if x.startswith("Grosses") else x) for x in texte[1:] if not x.startswith("📈")] + ["⚠️ Exécution manuelle. En test : pas encore validé."]
    elif len(texte) > 1:
        return [titre] + texte
    if ev == PREPARATION:
        return [f"👀 {marche} — PRÉ-ALERTE {'ACHAT' if evt.get('sens') == 'LONG' else 'VENTE'}", "N'entre pas encore : attends le message d'entrée."]
    if ev == OBJECTIF_DEPLACE:
        return [f"🚀 {marche} — OBJECTIF REPOUSSÉ", f"TP 3 : {_px(evt.get('tp3'))}"]
    if ev in INFOS:
        return [f"🧭 {marche} — {'LA 4 H CHANGE DE SENS' if ev == 'TENDANCE' else 'ZONE CASSÉE' if ev == 'CASSURE_ZONE' else 'ZONE DE RETOURNEMENT TOUCHÉE'}", "Information seulement : attends ENTRY READY."]
    if ev == RETOURNEMENT:
        return [f"🔄 {marche} — RETOURNEMENT CONTRE TA POSITION", "Avertissement : le système reste en position."]
    if ev == PLAN_EFFACE:
        return [f"🧹 {marche} — PLAN EFFACÉ", "Le plan n'est plus tracé sur le graphique."]
    if ev == STOP_DEPLACE:
        return [f"🟠 {marche} — STOP DÉPLACÉ",
                f"Nouveau stop : {_px(evt.get('stop_suiveur'))}"]
    if ev in CASSURES:
        return [f"{'🔼' if ev == 'CASSURE_HAUT' else '🔽'} {marche} — RETOURNEMENT {'HAUSSIER' if ev == 'CASSURE_HAUT' else 'BAISSIER'}",
                f"Ligne cassée : {_px(evt.get('niveau'))}"]
    if ev in TP_ATTEINTS:
        niveau = evt.get(ev.lower())
        return [f"🎯 {marche} — {ev[:2]} {ev[2:]} ATTEINT", f"Niveau : {_px(niveau)}"]
    sens = "🟩 ACHAT" if evt.get("sens") == "LONG" else "🟥 VENTE"
    lignes = ["✅ ENTRY READY — entrée confirmée", f"{sens}  {marche}", f"Entrée : {_px(evt.get('entry'))}", f"Stop : {_px(evt.get('sl'))}"]
    for cle, nom in (("tp1", "TP 1"), ("tp2", "TP 2"), ("tp3", "TP 3")):
        if evt.get(cle) is not None:
            lignes.append(f"{nom} : {_px(evt[cle])}")
    if evt.get("zone_low") is not None and evt.get("zone_high") is not None:
        lignes.append(f"Zone : {_px(evt['zone_low'])} - {_px(evt['zone_high'])}")
    lignes.append("Niveaux du graphique ALIGN TABLEAU. Exécution manuelle.")
    return lignes
