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
import hashlib
import json
import re
import threading
import time
from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo

# Les règles de marché et de validation numérique sont déjà écrites une fois : on les réutilise.
from align_micropulse import SYMBOLE_MARCHE, _nombre, _recu_ms, marche_depuis_ticker

SOURCE = "ALIGN_TABLEAU"

# Un plan tracé reste exploitable plus longtemps qu'un scalp M1, mais pas indéfiniment :
# au-delà, le prix est sorti de la zone et le plan affiché n'est plus celui du graphique.
MAX_AGE_MS = 900_000
# Une entrée ne se recopie que tout de suite ; un TP, un stop ou une sortie restent utiles plus longtemps.
MAX_AGE_PLAN_MS = 180_000
GARDER_PAR_MARCHE = 400
CONSERVATION_MS = 86_400_000   # evenements de position : repris pendant 24 h apres une coupure (meme duree dans worker.js)

PLAN = "PLAN"
PLAN_EFFACE = "PLAN_EFFACE"
TP_ATTEINTS = ("TP1", "TP2", "TP3")
STOP_DEPLACE = "STOP_DEPLACE"
CASSURES = ("CASSURE_HAUT", "CASSURE_BAS")
PREPARATION = "PREPARATION"        # pre-alerte : aucun niveau, jamais une entree
OBJECTIF_DEPLACE = "OBJECTIF_DEPLACE"      # la tendance continue : TP 2 / TP 3 repousses
PROGRESSION = "PROGRESSION"      # commentaire de position : prix et pourcentage calcules par le graphique
RETOURNEMENT = "RETOURNEMENT"      # avertissement : la M1 se retourne contre la position, sans sortie
INFOS = ("TENDANCE", "ZONE", "CASSURE_ZONE", "ZONE_APPROCHEE", "REFUS")      # la 4 h change de sens, zone touchee, zone / order block / FVG casse,
# et ZONE_APPROCHEE : le prix se dirige vers une zone encore intacte. Adel, 25 decembre : « il faut qu'on arrive a anticiper ».
# Comme les autres INFOS, il ne porte AUCUN niveau et n'est JAMAIS une entree.
EVENEMENTS = (PLAN, PLAN_EFFACE) + TP_ATTEINTS + (STOP_DEPLACE, RETOURNEMENT, PREPARATION, OBJECTIF_DEPLACE, PROGRESSION) + CASSURES + INFOS

# ───────────────── diffusion vers les abonnes ─────────────────
# Adel, 25 decembre, journal reel de ses alertes : 50 declenchements, dont 42 ZONE_APPROCHEE
# (84 %) pour UNE SEULE vraie entree. « J'arrete pas de recevoir des notifications. »
# Le moteur, l'agenda et les statistiques continuent de recevoir TOUS les evenements :
# ce classement ne concerne QUE ce qui part sur Telegram.
ZONE_APPROCHEE = "ZONE_APPROCHEE"
# Meme evenement que la zone approchee (le relais n'en connait pas d'autre) : c'est le texte du graphique qui le dit.
ARRIVEE = ("ARRIVEE SUR ZONE", "ZONE PROCHE", "ZONE TOUCHEE")      # le premier : versions jusqu'a -41
PRE_ENTREE = (PREPARATION, ZONE_APPROCHEE)            # « prepare-toi », jamais un ordre
ENTREE_CONFIRMEE = (PLAN,)                            # le seul evenement qui annonce une entree
# Simple information de marche : utile au moteur, bruit pour un abonne.
INTERNE_NON_DIFFUSE = ("TENDANCE", "ZONE", "CASSURE_ZONE", "REFUS") + CASSURES
# Messages qui n'ont de sens que pendant une position reelle.
SUIVI_POSITION = TP_ATTEINTS + (STOP_DEPLACE, RETOURNEMENT, OBJECTIF_DEPLACE, PROGRESSION, PLAN_EFFACE)
# Memes evenements que TABLEAU_DURABLES dans worker.js (controle par un test).
DURABLES = (PLAN, PLAN_EFFACE, STOP_DEPLACE, RETOURNEMENT, OBJECTIF_DEPLACE) + TP_ATTEINTS
# Le stop suiveur se recalait a chaque tick : jusqu'a 60 messages par heure pendant une position.
# Un SL refusé par ce délai n'est pas perdu : diffuser_tableau le garde et envoie le dernier à la fin du délai (audit du 2 janvier 2027).
STOP_INTERVALLE_MIN_S = 300
SETUPS_MAX = 40

# Entre deux pre-alertes d'un meme marche : 10 min, comme sur le graphique, et 30 min quand la
# seconde annonce le sens CONTRAIRE. Le graphique n'espace que les messages, pas les demi-tours.
PRE_ALERTE_ECART_MS = 600_000
DEMI_TOUR_ECART_MS = 1_800_000
# Sans limite, une zone annoncee restait muette jusqu'a la prochaine sortie de position : parfois des jours.
ZONE_MEMOIRE_MS = 4 * 3_600_000
# Arrivee sur zone (Adel, 27 decembre) : rappel au bout d'1 h. C'est le graphique qui verifie que le prix s'est eloigne puis
# est revenu ; 5 min de marge ici, car on compare des heures de RECEPTION.
ARRIVEE_MEMOIRE_MS = 25 * 60_000      # le graphique decide (30 min et prix reparti) ; ici, seulement contre un doublon

SENS = ("LONG", "SHORT")
SCENARIO_VALIDE = re.compile(r"[A-Z]{2,8}-[0-9]{6}-[0-9]{4}")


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


_SORS = re.compile(r"SORS\b.*?\b(ACHAT|VENTE)\b", re.S)
_SORTIE = re.compile(r"Sortie\s+([0-9]+(?:\.[0-9]+)?)")
_ECART_ENTREE = re.compile(r"Ecart avec l'entree\s+([+-]?[0-9]+(?:\.[0-9]+)?) pts")


def _position_soldee(payload):
    """[sens, Entry] de la position que cette sortie ferme, ou None si le graphique ne le dit pas.

    Version -16 : le JSON ne porte ni l'un ni l'autre, mais le texte donne le sens, le prix de sortie et l'ecart exact
    avec l'entree. Entry = sortie - ecart (achat) ou sortie + ecart (vente) : un calcul, pas une supposition."""
    sens, entry = str(payload.get("sens") or "").strip().upper(), _nombre(payload.get("entry"))
    if sens in SENS and entry is not None:
        return [sens, entry]
    texte = str(payload.get("texte") or "")
    s, prix, ecart = _SORS.search(texte), _SORTIE.search(texte), _ECART_ENTREE.search(texte)
    if not (s and prix and ecart):
        return None
    d = 1 if s.group(1) == "ACHAT" else -1
    return ["LONG" if d == 1 else "SHORT", round(float(prix.group(1)) - d * float(ecart.group(1)), 5)]


def _empreinte(evt):
    """Contenu d'un evenement, sans son heure de reception : deux contenus differents sur la meme bougie sont deux evenements."""
    corps = {k: v for k, v in evt.items() if k not in ("id", "recu_ms")}
    return hashlib.sha1(json.dumps(corps, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:8]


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
        "texte": str(payload.get("texte") or "").strip()[:900],      # meme limite que le relais (worker.js)
        "moteur": str(payload.get("moteur") or "").strip()[:40],
        # Origine exacte du graphique. Le Worker la vérifie et la conserve ; ne pas
        # l'effacer ici : deux fournisseurs XAUUSD partagent la même boîte GOLD.
        "tickerid": str(payload.get("tickerid") or "").strip()[:64],
    }
    # Reference du scenario, fabriquee par le graphique et lui seul. Absente (alerte
    # TradingView plus ancienne) ou mal formee : rien n'est invente ici.
    scenario = str(payload.get("scenario") or "").strip()
    if SCENARIO_VALIDE.fullmatch(scenario):
        evt["scenario"] = scenario
    # Identite de la position : heure d'ouverture donnee par le graphique. Une reference de scenario peut couvrir une
    # pre-alerte sans entree ; celle-ci ne designe qu'UNE position.
    if re.fullmatch(r"[0-9]{12,14}", str(payload.get("position") or "")):
        evt["position"] = str(payload["position"])
    # Contexte du graphique, pour le contrôle avant annonce (`_nombre` n'accepte que des prix positifs).
    if str(payload.get("jour")) in ("-1", "0", "1"):
        evt["jour"] = int(payload["jour"])
    if str(payload.get("h1")) in ("-1", "0", "1"):
        evt["h1"] = int(payload["h1"])
    if _nombre(payload.get("atr15")) is not None:
        evt["atr15"] = _nombre(payload.get("atr15"))
    # Equivalents Topstep calculés par Pine : les conserver tels quels, sans conversion locale.
    for cle in ("top_entry", "top_sl", "top_tp1", "top_tp2", "top_tp3"):
        valeur = _nombre(payload.get(cle))
        if valeur is not None:
            evt[cle] = valeur
    if evenement == PLAN_EFFACE:
        solde = _position_soldee(payload)
        if solde:
            evt["solde"] = solde
        # Le graphique transmet les faits de clôture : TP validés et nature du stop.
        for cle in ("tp_atteints", "tp_total"):
            valeur = payload.get(cle)
            if isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
                evt[cle] = max(0, min(3, int(valeur)))
        if isinstance(payload.get("stop_est_suiveur"), bool):
            evt["stop_est_suiveur"] = payload["stop_est_suiveur"]
        for cle in ("stop_suiveur", "sl"):
            valeur = _nombre(payload.get(cle))
            if valeur is not None:
                evt[cle] = valeur
        return evt, None

    sens = str(payload.get("sens") or "").strip().upper()
    if sens in SENS:
        evt["sens"] = sens
    elif evenement not in INFOS:
        return None, "sens_inconnu"
    if isinstance(payload.get("ob"), bool):
        evt["ob"] = payload["ob"]
    # Une zone approchee SANS sens est un marche indecis, pas un message invalide : le
    # graphique envoie NEUTRE et le Worker omet le champ. La refuser la faisait disparaitre.
    if evenement in TP_ATTEINTS + (STOP_DEPLACE, RETOURNEMENT, PROGRESSION):      # rappel facultatif de la position en cours, pour la protection
        for cle in ("entry", "sl"):
            if _nombre(payload.get(cle)) is not None:
                evt[cle] = _nombre(payload.get(cle))
    if evenement in (RETOURNEMENT, PREPARATION, PROGRESSION) + INFOS:
        # La zone sert a reconnaitre un setup deja annonce. Ce sont des reperes,
        # jamais des niveaux d'entree : _lignes_message ne les presente pas comme tels.
        for cle in ("zone_low", "zone_high"):
            if _nombre(payload.get(cle)) is not None:
                evt[cle] = _nombre(payload.get(cle))
        return evt, None
    if evenement == OBJECTIF_DEPLACE:
        tp2 = _nombre(payload.get("tp2"))
        tp3 = _nombre(payload.get("tp3"))
        if tp2 is None and tp3 is None:
            return None, "niveau_objectif_absent"
        if tp2 is not None:
            evt["tp2"] = tp2
        if tp3 is not None:
            evt["tp3"] = tp3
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
        if not isinstance(payload, dict) or str(payload.get("interval") or "").strip() != "1":
            return 422, {"ok": False, "error": "intervalle_non_m1"}
        maintenant = int(now_ms if now_ms is not None else time.time() * 1000)
        evt, erreur = normaliser(payload, _recu_ms(payload, maintenant))
        if erreur:
            return 422, {"ok": False, "error": erreur}
        with self._lock:
            file = self._evenements[evt["marche"]]
            marque, base = _empreinte(evt), evt["id"]
            for e in file:
                if e["id"].split("~")[0] == base and _empreinte(e) == marque:
                    return 200, {"ok": True, "duplicate": True, "id": e["id"]}
            if any(e["id"] == base for e in file):      # meme type, meme bougie, contenu different : les deux comptent
                evt["id"] = base + "~" + marque
            file.append(evt)
        return 200, {"ok": True, "duplicate": False, "id": evt["id"]}

    def read(self, symbole, now_ms=None):
        """Événements encore frais d'UN marché, du plus ancien au plus récent."""
        maintenant = int(now_ms if now_ms is not None else time.time() * 1000)
        marche = marche_depuis_ticker(symbole)
        if marche is None:
            return 400, {"ok": False, "error": "unsupported_symbol"}
        with self._lock:
            frais = [dict(e) for e in self._evenements[marche] if 0 <= maintenant - e["recu_ms"] <= (CONSERVATION_MS if e["evenement"] in DURABLES else MAX_AGE_MS)]
        return 200, {"ok": True, "market": marche, "events": frais}


# ───────────────────────────── annonce Telegram ─────────────────────────────
# Memoire par marche, conservee dans l'etat du bot : {marche: {"dernier_id": ..., "dernier_ms": ...}}
INTERVALLE_MIN_S = 60          # deux plans du meme marche a moins d'une minute : le second attend
VUS_MAX = 400      # plus que ce que le pont peut resservir : un evenement traite ne revient jamais


def sans_entree_possible(memoire, evt):
    """Adel, 28 décembre 14 h 46 : « s'il n'y a pas d'entrée, pourquoi il y a besoin d'avoir un message ? ». Une pré-alerte ne part que si rien ne
    bloque l'entrée (son « Avis » vient du graphique) ; les simples informations restent dans le journal TradingView. Une annulation ne part
    que si la pré-alerte de CETTE zone est partie. Entrées, stops, TP et sorties ne passent jamais par ici."""
    texte = str(evt.get("texte") or "")
    if est_arrivee(evt):
        avis = re.search(r"Avis\s+(.+)", texte)
        return bool(avis) and not any(phrase in avis.group(1).lower() for phrase in ("rien ne bloque", "filtre valide"))
    if evt.get("evenement") != PREPARATION:
        return False
    if "ZONE CASSEE" in texte:
        return evt.get("scenario") not in (memoire.get(evt["marche"]) or {}).get("pre_envoyees", [])
    return "RETOUR SUR LE DERNIER" in texte or "TRAIT CASSE" in texte


def decider(memoire, evt, now_ms, position=None, termine=False):
    """Faut-il annoncer cet evenement ? Retourne (envoyer, raison). Ne modifie pas la memoire.

    position : la position REELLE a laquelle il appartient (align_agenda.position_de), pas
    l'historique des messages : un envoi Telegram rate ne fait jamais perdre le suivi."""
    if not isinstance(evt, dict) or evt.get("marche") not in SYMBOLE_MARCHE:
        return False, "evenement_invalide"
    marche = memoire.setdefault(evt["marche"], {})
    if evt["id"] in (marche.get("vus") or []):
        return False, "doublon"
    # Une sortie ne se perime pas : si l'entree a ete annoncee, la sortie doit l'etre, meme apres une coupure.
    due = evt.get("evenement") == PLAN_EFFACE and bool(position) and position.get("annoncee") is True
    if not due and now_ms - int(evt.get("recu_ms") or 0) > (MAX_AGE_PLAN_MS if evt.get("evenement") in (PLAN, PREPARATION, PROGRESSION) else MAX_AGE_MS):
        return False, "perime"
    ev = evt.get("evenement")
    cle = cle_unique(evt)
    if cle is not None and cle in (marche.get("uniques") or []):
        return False, "deja_annonce_pour_ce_plan"
    # Information de marche : le moteur l'a deja recue plus haut, l'abonne n'en veut pas.
    if ev in INTERNE_NON_DIFFUSE:
        return False, "information_interne"
    if sans_entree_possible(memoire, evt):
        return False, "sans_entree_possible"
    # Un suivi n'a de sens que pour une position qui existe vraiment sur le graphique.
    if ev in SUIVI_POSITION and not position:
        return False, "suivi_sans_position"
    if ev == PLAN and termine:      # sa sortie est deja connue : annoncer cette entree serait faux
        return False, "entree_deja_terminee"
    if ev == STOP_DEPLACE:
        dit = marche.get("stop_dit") or []
        if len(dit) == 2 and dit[0] == _cle_position(evt) and (evt["stop_suiveur"] - dit[1]) * (1 if evt.get("sens") == "LONG" else -1) < 0.005:
            return False, "stop_deja_annonce"      # le même SL redit, ou un SL plus ancien arrivé en retard : il n'avance que dans le sens du gain
        dernier = int(marche.get("stop_ms") or 0)
        if dernier and (now_ms - dernier) < STOP_INTERVALLE_MIN_S * 1000:
            return False, "stop_trop_rapproche"
        return True, "ok"
    if est_arrivee(evt):       # le prix est au bord : ni l'ecart de 10 min ni la zone deja « approchee » ne la retiennent
        cle = cle_setup(evt)
        if cle is not None and meme_zone(cle, marche.get("setups_touche" if est_touchee(evt) else "setups_arrivee") or [], int(evt.get("recu_ms") or 0), ARRIVEE_MEMOIRE_MS):
            return False, "arrivee_deja_annoncee"
        return True, "ok"
    if ev in PRE_ENTREE:
        cle = cle_setup(evt)
        if cle is not None and meme_zone(cle, marche.get("setups_pre") or [], int(evt.get("recu_ms") or 0)):
            return False, "setup_deja_annonce"
        if ev == ZONE_APPROCHEE and marche.get("pre_ms"):
            # Mesure sur l'heure de RECEPTION, pas sur l'heure courante : un message ecarte
            # reste ecarte, il ne repart pas en retard une fois le delai ecoule.
            ecart = int(evt.get("recu_ms") or 0) - int(marche["pre_ms"])
            if ecart < PRE_ALERTE_ECART_MS:
                return False, "pre_alerte_trop_rapprochee"
            if evt.get("sens") and marche.get("pre_sens") and evt["sens"] != marche["pre_sens"] and ecart < DEMI_TOUR_ECART_MS:
                return False, "demi_tour_trop_rapproche"
        return True, "ok"
    if ev != PLAN:                       # sortie, TP et retournement : jamais retardés
        return True, "ok"
    # Une vraie entree n'est bloquee que si l'entree ET le stop sont identiques au centime.
    cle = cle_setup(evt)
    if cle is not None and list(cle) in (marche.get("setups_entree") or []):
        return False, "entree_deja_annoncee"
    dernier = int(marche.get("dernier_ms") or 0)
    if dernier and (now_ms - dernier) < INTERVALLE_MIN_S * 1000:
        return False, "trop_rapproche"
    return True, "ok"


_PREVUE = re.compile(r"Entree prevue\s+([0-9]+(?:\.[0-9]+)?)")
_NOM_REF = {"BTC": "BTC", "GOLD": "OR"}


def completer_scenario(memoire, evt):
    """Reference d'un evenement dont l'alerte est plus ancienne que la reference (version -16).

    Rien n'est devine :
    - pre-alerte et preparation : marche + heure de LEUR bougie, exactement la formule du graphique ;
    - entree : celle de la preparation, seulement si le sens est le meme ET si l'Entry est, au centime, l'entree prevue
      qu'elle annoncait. Sinon l'entree ouvre sa propre reference ;
    - suivi : celle de la position (align_agenda). Une pre-alerte n'est jamais rattachee a une entree : la version -16
      n'envoie pas la zone d'origine du plan, le lien serait une supposition."""
    ev = evt.get("evenement")
    if evt.get("scenario") or evt.get("moteur") not in VERSIONS_LISIBLES or ev not in (ZONE_APPROCHEE, PREPARATION, PLAN):
        return evt
    try:
        barre = datetime.fromtimestamp(int(evt["id"].split("|")[2]) / 1000, ZoneInfo("Europe/Paris"))
    except (IndexError, ValueError, OverflowError, OSError):
        return evt
    if barre.year < 2026:
        return evt
    ref = _NOM_REF[evt["marche"]] + "-" + barre.strftime("%y%m%d-%H%M")
    marche = memoire.setdefault(evt["marche"], {})
    prep = marche.get("prep") or {}
    if ev == PREPARATION:
        prevue = _PREVUE.search(evt.get("texte") or "")
        if prevue is None:      # refus : aucune entree a rattacher
            return evt
        memes = prep.get("sens") == evt.get("sens") and prep.get("entree") == float(prevue.group(1))
        if memes:      # « toujours en preparation » : meme plan
            ref = prep["ref"]
        else:
            marche["prep"] = {"ref": ref, "sens": evt.get("sens"), "entree": float(prevue.group(1))}
    elif ev == PLAN and prep.get("sens") == evt.get("sens") and prep.get("entree") == evt.get("entry"):
        ref = prep["ref"]
    return dict(evt, scenario=ref)


def _cle_position(evt):
    return str(evt.get("position") or evt.get("entry") or evt.get("scenario") or "")


def cle_unique(evt):
    """Un fait qui n'arrive qu'une fois par plan, ou None. Le 29/12 à 2 h 08, deux alertes sur le même or ont annoncé deux fois le
    même TP 1, la même préparation et le même objectif repoussé : même plan, autre bougie ou autre flux, donc autre identifiant.

    Un TP se reconnaît à son plan seul ; préparation et objectif repoussé, aussi à leurs prix. Rien n'est deviné sans référence."""
    ev, ref = evt.get("evenement"), evt.get("position") or evt.get("scenario")
    if not ref:
        return None
    if ev in TP_ATTEINTS:
        return f"{ev}|{ref}"
    if ev == OBJECTIF_DEPLACE:
        return f"{ev}|{ref}|{evt.get('tp2')}|{evt.get('tp3')}"
    if ev == PREPARATION:
        prevue = _PREVUE.search(str(evt.get("texte") or ""))
        return f"{ev}|{ref}|{evt.get('sens')}|{str(evt['texte'])[:30]}|{prevue.group(1)}" if prevue else None
    return None


def est_arrivee(evt):
    """Le prix arrive au bord de la zone, au lieu de seulement s'en approcher."""
    return evt.get("evenement") == ZONE_APPROCHEE and any(x in str(evt.get("texte") or "")[:60] for x in ARRIVEE)


def est_touchee(evt):
    """Le prix a touche la zone : un message a part, que la pre-alerte de la meme zone ne doit jamais faire taire."""
    return est_arrivee(evt) and re.search(r"\bEtat\s+zone touchee", str(evt.get("texte") or "")) is not None


def cle_setup(evt):
    """Ce qui distingue deux setups. None quand il n'y a rien de fiable a comparer.

    Une entree est identifiee par ses PRIX EXACTS : deux entrees ne sont « la meme »
    que si l'entree et le stop sont identiques au centime. Une pre-entree est identifiee
    par un SEAU autour de sa zone : les zones sont rebaties toutes les 5 minutes et leurs
    bords derivent, un seau reste stable la ou une comparaison de proximite ne l'est pas.
    """
    ev = evt.get("evenement")
    if ev in ENTREE_CONFIRMEE:
        return (evt.get("marche"), evt.get("sens"), evt.get("entry"), evt.get("sl"))
    bas, haut = evt.get("zone_low"), evt.get("zone_high")
    if bas is None or haut is None:
        return None          # rien de fiable : on ne bloque jamais au hasard
    # Adel, 25 decembre 22 h, ses 4 dernieres alertes : la MEME zone 49329.65-49473.57
    # annoncee en SHORT puis en LONG, prix 49437 DEJA dedans. « Je comprends plus rien. »
    # ZONE_APPROCHEE nomme la zone par sa POSITION par rapport au prix : quand le prix
    # passe dessous puis dedans, la meme bande change de sens et repart. Le sens ne fait
    # donc PAS partie de l'identite d'une zone : une bande de prix est une bande de prix.
    # (Une vraie entree, elle, garde son sens : sa cle est faite de ses prix exacts.)
    return (evt.get("marche"), bas, haut)


def meme_zone(cle, deja, recu_ms, memoire_ms=ZONE_MEMOIRE_MS):
    """La meme bande de prix : elles se recouvrent sur au moins la moitie de la plus etroite.

    Rejeu du 25 decembre avec le vrai ATR (148 a 243 points) : « a moins d'un ATR » confondait
    49385-49530 et 49522-49646, deux zones voisines, et la seconde n'etait jamais annoncee.
    Au bout de ZONE_MEMOIRE_MS la zone redevient annoncable : c'est un nouveau scenario.
    """
    bas, haut = float(cle[1]), float(cle[2])
    for vu in deja:
        if len(vu) != 4 or vu[0] != cle[0] or recu_ms - int(vu[3]) >= memoire_ms:
            continue
        commun = min(haut, float(vu[2])) - max(bas, float(vu[1]))
        if commun >= 0.5 * min(haut - bas, float(vu[2]) - float(vu[1])):
            return True
    return False


def ranger(memoire, evt):
    """Traite sans etre annonce (information interne, trop vieux) : note une fois, jamais reexamine."""
    vus = memoire.setdefault(evt["marche"], {}).setdefault("vus", [])
    if evt["id"] not in vus:
        vus.append(evt["id"])
        del vus[:-VUS_MAX]


def valider_envoi(memoire, evt, now_ms):
    """A appeler UNIQUEMENT apres une livraison Telegram reussie."""
    marche = memoire.setdefault(evt["marche"], {})
    vus = marche.setdefault("vus", [])
    vus.append(evt["id"])
    del vus[:-VUS_MAX]
    unique = cle_unique(evt)
    if unique is not None:
        marche["uniques"] = [x for x in marche.get("uniques") or [] if x != unique][-99:] + [unique]
    ev = evt.get("evenement")
    if est_arrivee(evt) and evt.get("scenario"):      # la seule qui donnera droit à un message « zone cassée »
        marche["pre_envoyees"] = ([x for x in marche.get("pre_envoyees") or [] if x != evt["scenario"]] + [evt["scenario"]])[-20:]
    if ev == PLAN:
        marche["dernier_ms"] = int(now_ms)
    if ev == STOP_DEPLACE:
        marche["stop_ms"] = int(now_ms)
        marche["stop_dit"] = [_cle_position(evt), evt["stop_suiveur"]] if _cle_position(evt) else []
    if ev == ZONE_APPROCHEE and not est_arrivee(evt):
        marche["pre_ms"] = int(evt.get("recu_ms") or now_ms)
        marche["pre_sens"] = evt.get("sens")
    # Position terminee : le prochain setup repart neuf, rien ne peut rester bloque.
    if ev == PLAN_EFFACE:
        marche["setups_pre"] = []
        marche["setups_arrivee"] = []
        marche["setups_touche"] = []
        marche["setups_entree"] = []
        return
    cle = cle_setup(evt)
    if cle is None:
        return
    boite = "setups_touche" if est_touchee(evt) else "setups_arrivee" if est_arrivee(evt) else "setups_entree" if ev in ENTREE_CONFIRMEE else "setups_pre" if ev in PRE_ENTREE else None
    if boite is None:
        return
    liste = marche.setdefault(boite, [])
    fiche = list(cle) + ([int(evt.get("recu_ms") or now_ms)] if boite in ("setups_pre", "setups_arrivee", "setups_touche") and len(cle) == 3 else [])
    if fiche not in liste:
        liste.append(fiche)
    del liste[:-SETUPS_MAX]


ICONES = {"GOLD": "🥇", "BTC": "🟠"}


PINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_TABLEAU.pine")
INSTALLEE = os.path.join(os.path.dirname(PINE), "VERSION_INSTALLEE")
_VERSION = {}
# Versions historiques lisibles pour reprendre le suivi des positions deja ouvertes.
# Elles ne sont jamais autorisees a creer un nouveau PLAN ou une PREPARATION.
VERSIONS_LISIBLES = {"M1-20261231-73": "meme format ; annulation du moteur au meme niveau que le trait affiche",
                     "M1-20261231-72": "zone au bord favorable ; OB au milieu exact ; M1/M3/M5 autorisent ; annulation au SL avant retest ; visuel et Telegram unifies",
                     "M1-20261230-71": "moteur M1 rapide ; OB M1 source commune entree et stop",
                     "M1-20261230-70": "suivi des positions ouvertes avant le rattachement des OB M1",
                     "M1-20261230-69": "suivi des positions ouvertes avant la correction de base MGC",
                     "M1-20261229-68": "suivi des positions deja ouvertes avant le stop suiveur OB confirme",
                     "M1-20261226-16": "sans reference de scenario, sans zone d'origine du plan, sans progression",
                     "M1-20261226-17": "meme format ; entree a la cloture au lieu du bord de la zone",
                     "M1-20261226-18": "meme format ; sans message d'arrivee sur zone",
                     "M1-20261226-19": "meme format ; BTC entre encore depuis les petites zones",
                     "M1-20261227-20": "meme format ; pre-alerte BTC a 1/4 d'ATR, sans SL ni TP prevus",
                     "M1-20261227-21": "meme format ; entree BTC sur rebond en 5 min",
                     "M1-20261227-22": "meme format ; pre-alerte a 150 points, sans niveau de validation",
                     "M1-20261227-23": "meme format ; sans la zone 4 h precedente encore non cassee",
                     "M1-20261227-24": "meme format ; rappel d'une zone au bout de 4 h au lieu d'1 h",
                     "M1-20261227-25": "meme format ; suiveur plus serre, pre-alerte sans prix TopStep",
                     "M1-20261227-26": "meme format ; sans l'entree apres deux meches",
                     "M1-20261227-27": "meme format ; une cloture 1 min peut entrer avec un RSI en surcharge",
                     "M1-20261227-28": "meme format ; entre et previent aussi depuis les zones 15 min",
                     "M1-20261227-29": "meme format ; entree au retour sur le bord de la zone",
                     "M1-20261227-30": "meme format ; ni entree ni pre-alerte depuis les zones 15 min",
                     "M1-20261227-31": "meme format ; pre-alerte a 100 points, muette quand la 4 h est contre",
                     "M1-20261227-32": "meme format ; rappel d'une zone au bout d'1 h, sans message quand le trait casse sans entree",
                     "M1-20261227-33": "meme format ; sans message quand le trait casse apres des approches sans contact",
                     "M1-20261227-34": "meme format ; une cassure dans la zone attend encore la sortie de la zone",
                     "M1-20261227-35": "meme format ; sans message quand la zone deja annoncee est touchee",
                     "M1-20261227-36": "meme format ; zone touchee muette dans les 30 min apres la pre-alerte",
                     "M1-20261227-37": "meme format ; une zone 15 min cassee peut etre reproposee",
                     "M1-20261228-38": "jamais mise en service : script trop long pour TradingView",
                     "M1-20261228-39": "meme format ; la largeur d'une zone 15 min change a chaque bougie",
                     "M1-20261228-40": "meme format ; sans heure des zones ni message de retour sur le dernier sommet",
                     "M1-20261228-41": "meme format ; une zone proche y est titree ARRIVEE SUR ZONE",
                     "M1-20261228-42": "meme format, memes calculs ; calcul des zones refait toutes les 5 min",
                     "M1-20261228-43": "meme format, memes calculs ; retiree le 28/12, plus gourmande en memoire",
                     "M1-20261228-44": "memes calculs ; graphique seulement, plus gourmande en memoire que la -42",
                     "M1-20261228-45": "meme format, memes calculs ; seul le dessin des deux traits change",
                     "M1-20261228-46": "meme format, memes calculs ; sans les trous de prix 5 min",
                     "M1-20261228-47": "meme format, memes calculs d'entree ; oublie une zone touchee au rechargement",
                     "M1-20261228-48": "meme format ; trait de confirmation fige au contact",
                     "M1-20261228-49": "meme format, memes calculs ; seule la place d'une etiquette change",
                     "M1-20261228-50": "meme format ; annulation au bord de la zone, stop suiveur sans l'order block 1 h, nouvelle touche muette",
                     "M1-20261228-51": "meme format et memes regles ; dessin seul different (SL prevu en rouge, etiquettes allegees)",
                     "M1-20261228-52": "meme format et memes regles ; etiquettes de prix a gauche des bougies",
                     "M1-20261228-53": "meme format et memes regles ; etiquettes de prix sur les dernieres bougies",
                     "M1-20261228-54": "meme format et memes regles ; nom des zones loin du bloc",
                     "M1-20261228-55": "meme format et memes regles ; prix du plan pres du prix, pas a l'entree du bloc",
                     "M1-20261228-56": "meme format ; zone contre la 4 h annoncee avec les prix de l'entree interdite",
                     "M1-20261228-57": "meme format ; plan prevu affiche meme loin du prix",
                     "M1-20261228-58": "meme format ; la zone 15 min attend toujours une surcharge, meme dans le sens de la 1 h et du jour",
                     "M1-20261228-59": "meme moteur ; seules les couleurs du tableau changent",
                     "M1-20261228-60": "meme moteur ; seul le nom des zones contre la 4 h change",
                     "M1-20261228-61": "meme moteur ; seule la couleur des zones change",
                     "M1-20261228-63": "meme format ; sans l'entree sur l'order block 5 min",
                     "M1-20261228-64": "meme format ; avec les messages d'information et la pre-alerte a 150 points",
                     "M1-20261228-65": "suivi des positions deja ouvertes uniquement ; nouveaux plans et pre-alertes refuses",
                     "M1-20261229-66": "ancienne version de production ; suivi des positions deja ouvertes uniquement"}

# v64 et v68 émettent encore ZONE_APPROCHEE ; cet événement reste informatif et ne crée pas de position.
# v65/v66 ne portaient plus ce contrat : ils restent réservés au suivi des positions déjà ouvertes.
VERSIONS_PREALERTES = frozenset({"M1-20261231-73", "M1-20261231-72", "M1-20261228-64", "M1-20261229-68"})


def version_depot(chemin=PINE):
    """Version de l'indicateur écrite dans le dépôt (elle peut être en test, pas encore installée sur TradingView)."""
    return _lire_version(chemin, r'^VERSION_MOTEUR = "([^"]+)"')


def version_attendue(chemin=INSTALLEE):
    """Version réellement installée sur TradingView, celle qu'envoient les alertes, ou None si illisible.

    Elle est déclarée dans pine/VERSION_INSTALLEE, jamais déduite du Pine du dépôt : du 29/12 14 h au 01/01, chaque
    nouvelle version écrite dans le dépôt sans être installée a fait refuser toutes les vraies entrées du graphique.
    Ce fichier ne change qu'au moment où l'indicateur ET ses alertes sont mis à jour sur TradingView."""
    return _lire_version(chemin, r"^(M1-\d{8}-\d+)\s*$")


def _lire_version(chemin, motif):
    if chemin not in _VERSION:
        try:
            with open(chemin, encoding="utf-8") as f:
                trouve = re.search(motif, f.read(), re.M)
            _VERSION[chemin] = trouve.group(1) if trouve else None
        except OSError:
            _VERSION[chemin] = None
    return _VERSION[chemin]


def _or_comme_btc(moteur):
    m = re.fullmatch(r"M1-(\d{8})-(\d+)", str(moteur or ""))
    return bool(m) and int(m.group(2)) >= 22


def controler(evt, attendue=None):
    """(refus, avertissements) avant d'annoncer une entrée. Deuxième verrou, indépendant du graphique.

    Seule la version exacte installée sur TradingView (pine/VERSION_INSTALLEE) peut créer un PLAN ou une PREPARATION.
    Les anciennes versions lisibles servent au suivi historique d'une position déjà ouverte,
    jamais à créer une nouvelle entrée. Les filtres GOLD relisent les valeurs du graphique."""
    if evt.get("evenement") not in (PLAN, PREPARATION):
        return [], []
    refus, avis = [], []
    attendue = attendue or version_attendue()
    if attendue and evt.get("moteur") != attendue:
        avis.append("Alerte TradingView pas à jour : dis-le à Claude et vérifie la version ALIGN TABLEAU")
        refus.append("version moteur périmée")
    if evt["marche"] == "GOLD":
        sens = 1 if evt.get("sens") == "LONG" else -1
        # Depuis -22 l'or suit les règles du BTC (Adel, 27 décembre) : le graphique n'a plus ce refus, le robot non plus.
        if not _or_comme_btc(evt.get("moteur")) and evt.get("jour") == -sens and evt.get("h1") != sens:      # ancien f_contreJour
            refus.append("contre la tendance du jour")
        if evt["evenement"] == PLAN and evt.get("atr15"):
            risque = abs(evt["entry"] - evt["sl"])
            if evt.get("ob") is True:
                if risque < 0.10 * evt["atr15"] or risque > 0.75 * evt["atr15"]:
                    refus.append("stop OB hors gabarit (0,10 à 0,75 ATR15)")
            elif risque < 1.0 * evt["atr15"]:
                refus.append("stop trop serré")
    return refus, avis


def _px(x):
    return "—" if x is None else ("%.5f" % x).rstrip("0").rstrip(".")


RISQUE = "⚠️ Information, pas un conseil en investissement : tu peux perdre. En test, pas encore validé."


def lignes_message(evt, public=False):
    """Le message Telegram, avec EXACTEMENT les niveaux affiches sur le graphique, après contrôle.

    public : version des abonnés, mêmes prix, sans les notes techniques destinées à Adel."""
    refus, avis = controler(evt)
    if public:
        avis = []
    if refus:
        return [f"{ICONES.get(evt['marche'], '')} {evt['marche']} — ALIGN TABLEAU".strip(), "⛔ SIGNAL REFUSÉ — n'entre pas",
                "Raison : " + " et ".join(refus)] + ["⚠️ " + a for a in avis]
    lignes = _lignes_message(evt)
    if evt.get("evenement") == PLAN_EFFACE and "STOP TOUCHE" in str(evt.get("texte") or "") and evt.get("tp_atteints") is not None:
        atteints = max(0, min(3, int(evt.get("tp_atteints") or 0)))
        total = max(0, min(3, int(evt.get("tp_total") or 0)))
        noms_tp = " + ".join(f"TP{k}" for k in range(1, atteints + 1))
        if total:
            detail = (f"🧭 TP atteints avant le SL : {atteints}/{total}"
                      + (f" ({noms_tp})" if noms_tp else " (aucun TP confirmé)"))
        else:
            confirmes = noms_tp if noms_tp else "aucun"
            detail = f"🧭 TP confirmés avant le SL : {confirmes} ; total d'objectifs non documenté"
        lignes.insert(2 if len(lignes) >= 2 else len(lignes), detail)
        if total and atteints >= total:
            lignes.insert(3 if len(lignes) >= 3 else len(lignes),
                          "⚠️ INCOHÉRENCE : le dernier TP est déjà confirmé, mais l'événement de clôture indique un SL. Vérification nécessaire.")
    rappel = evt.get("rappel")
    if rappel:      # l'entree n'a jamais pu etre livree : on le dit, avec les niveaux exacts du graphique
        lignes = lignes[:1] + ["⚠️ Entrée non reçue sur Telegram, position ouverte sur le graphique",
                               f"{'🟩 ACHAT' if rappel.get('sens') == 'LONG' else '🟥 VENTE'}  Entrée : {_px(rappel.get('entry'))}",
                               f"Stop : {_px(rappel.get('stop'))}"] + lignes[1:]
    if evt.get("retard_min"):
        lignes = lignes[:1] + [f"⏱ Reçu avec {evt['retard_min']} min de retard (coupure de la liaison)"] + lignes[1:]
    if evt.get("contexte"):
        lignes = lignes + list(evt["contexte"])
    if evt.get("news_proche"):
        lignes = lignes + [f"📰 News USA : {evt['news_proche']}. Le prix peut sauter ton stop."]
    if evt.get("scenario") and evt.get("evenement") in PRE_ENTREE + ENTREE_CONFIRMEE + SUIVI_POSITION:
        lignes = lignes + [f"Réf. {evt['scenario']}"]
    if public and evt.get("evenement") == PLAN:
        lignes = [x for x in lignes if not x.startswith("⚠️")] + [RISQUE]
    return lignes + ["⚠️ " + a for a in avis]


# Le graphique écrit sans accents : ils sont remis ici, à l'affichage seulement (aucun prix ni aucun mot de décision ne change).
_PHRASES = ((" touche, confirme en 1 min", " touché, confirmé en 1 min"), ("STOP TOUCHE", "STOP TOUCHÉ"), ("SUPPORT casse,", "SUPPORT cassé,"), ("deja touche ", "déjà touché "), ("a touche l'", "a touché l'"),
            ("casse a la", "cassé à la"), ("retourne a la", "retourne à la"), (" a l'", " à l'"), ("cassee a ", "cassée à "), ("reduite a ", "réduite à "),
            ("Stop a respecter", "Stop à respecter"), (" refuse : ", " refusé : "), ("place un ordre", "placé un ordre"), ("trop serre", "trop serré"),
            ("ont tourne", "ont tourné"), ("TRAIT CASSE,", "TRAIT CASSÉ,"), ("ZONE CASSEE, ACHAT ANNULE", "ZONE CASSÉE, ACHAT ANNULÉ"), ("ZONE CASSEE, VENTE ANNULEE", "ZONE CASSÉE, VENTE ANNULÉE"), ("La zone a ete touchee", "La zone a été touchée"), ("1 min a ferme ", "1 min a fermé "),
            ("Le prix s'est approche ", "Le prix s'est approché "), ("la zone n'a pas ete touchee", "la zone n'a pas été touchée"))
_MOTS = {a: b for a, b in (x.split(">") for x in (
    "annoncee>annoncée annulee>annulée baissiere>baissière cassee>cassée comblee>comblée COMBLE>COMBLÉ confirmee>confirmée CONFIRMEE>CONFIRMÉE "
    "deja>déjà Deja>Déjà DEPLACE>DÉPLACÉ derniere>dernière derriere>derrière disparait>disparaît EFFACE>EFFACÉ entree>entrée Entree>Entrée "
    "ENTREE>ENTRÉE ferie>férié haussiere>haussière meme>même memes>mêmes prevu>prévu prevue>prévue PREPARATION>PRÉPARATION protege>protège "
    "reduite>réduite reelle>réelle REPOUSSE>REPOUSSÉ resistance>résistance Resistance>Résistance RESISTANCE>RÉSISTANCE systeme>système "
    "TOUCHEE>TOUCHÉE touchee>touchée unites>unités mesuree>mesurée regle>règle Prepare>Prépare prete>prête cote>côté").split())}
_MOT = re.compile(r"\b(" + "|".join(_MOTS) + r")\b")
_ECART = re.compile(r"Ecart avec l'entree\s+([+-]?\d+(?:\.\d+)?) pts")
_QUATRE_NEUTRE = re.compile(r"(4h neutre[^\n]*?) \(dans le sens de la 4h\)")


_CASSURE = re.compile(r"🧨 CASSURE — (\S+)")


def sens_cassure(texte):
    """Le titre dit tout de suite dans quel sens ça casse (demande d'Adel, 24/12/2026), d'après les zones citées.

    Une FVG comblée n'est pas une cassure : le prix est seulement revenu dans un vide laissé derrière lui."""
    haut, bas = "🟩" in texte, "🟥" in texte
    titre = ("↕️ CASSURES DANS LES DEUX SENS" if haut and bas else "🟢⬆️ CASSURE VERS LE HAUT" if haut
             else "🔴⬇️ CASSURE VERS LE BAS" if bas else "🧲 VIDE DE PRIX COMBLÉ")
    return _CASSURE.sub(lambda m: f"{titre} — {m.group(1)}", texte)


_ZONE_TOUCHEE = re.compile(r"(Support|Resistance) ([\d.]+ - [\d.]+), deja touche (\d+) jours")
_CASSEE_JOURS = re.compile(r"(🟩|🟥)([^\n·]*?) \((\d+) jours\)")


def expliquer_zone(texte):
    """« déjà touché 5 jours » n'était pas compris (Adel, 24/12/2026) : on dit ce que la zone peut faire et ce que vaut ce chiffre."""
    def touchee(m):
        haut = m.group(1) == "Support"
        return (f"{'🟩 Support' if haut else '🟥 Résistance'} : {m.group(2)}\n"
                f"{'↗️ Le prix peut rebondir vers le haut ici' if haut else '↘️ Le prix peut repartir vers le bas ici'}\n"
                f"💪 Il s'est déjà retourné dans cette zone {m.group(3)} jours différents")
    texte = _ZONE_TOUCHEE.sub(touchee, texte)
    return _CASSEE_JOURS.sub(lambda m: f"{m.group(1)}{m.group(2)}\n💪 Le prix s'y était déjà retourné {m.group(3)} jours différents", texte)


def clarifier(texte, stop_est_suiveur=False):
    """Le motif SL et le résultat sont deux faits distincts : ne jamais déduire un trailing stop du seul PnL."""
    ecart = _ECART.search(texte)
    pts = float(ecart.group(1)) if ecart else None
    if "STOP TOUCHE" in texte:
        if stop_est_suiveur:
            icone = "🟢" if pts is not None and pts > 0 else "🔴" if pts is not None and pts < 0 else "⚪"
            resultat = "GAIN SÉCURISÉ" if pts is not None and pts > 0 else "PERTE LIMITÉE" if pts is not None and pts < 0 else "SORTIE À BE"
            titre = f"{icone} SL SUIVEUR TOUCHÉ, SORS — {resultat}"
        else:
            titre = "🛑 SL INITIAL TOUCHÉ, SORS"
        texte = texte.replace("🛑 STOP TOUCHE, SORS", titre)
    if ecart:
        resultat = "✅ Gain" if pts > 0 else "❌ Perte" if pts < 0 else "⚪ Sortie à l'entrée"
        texte = texte.replace(ecart.group(0), f"{resultat} : {pts:+.2f} pts")
    texte = _QUATRE_NEUTRE.sub(r"\1", texte)
    texte = expliquer_zone(sens_cassure(texte))
    texte = texte.replace("STOP SUIVEUR TOUCHE,", "STOP SUIVEUR TOUCHÉ,")
    for brut, juste in _PHRASES:
        texte = texte.replace(brut, juste)
    texte = _MOT.sub(lambda m: _MOTS[m.group(1)], texte)
    return re.sub(r"(?i)pre-alerte", lambda m: "PRÉ-ALERTE" if m.group(0).isupper() else "pré-alerte", texte)


_RSI_UT = re.compile(r"(\d+ (?:min|h)) (\d+)(?: (%))?")


def lignes_rsi(rsi, retour):
    """Une ligne par durée : couleur, RSI, flèche, surcharge et pourcentage de retournement. Mêmes couleurs que le tableau du
    graphique ; le RSI et le retournement sont ceux qu'il a envoyés, la surcharge est le même RSI lu de 0 à 100 %."""
    pct = {ut: int(v) for ut, v, _ in _RSI_UT.findall(retour)}
    lignes = []
    for ut, v, _ in _RSI_UT.findall(rsi):
        v, p = int(v), pct.get(ut)
        rond = "🟠" if 45 <= v <= 55 or (p or 0) >= 80 else "🟢" if v > 50 else "🔴"
        fleche = "▲" if v > 50 else "▼" if v < 50 else "—"
        part = min(100, abs(v - 50) * 5)      # même échelle que le tableau : 0 % à 50, 100 % à 70 ou 30
        etat = " ⚠️ surcharge ACHAT 100 %" if v > 70 else " ⚠️ surcharge VENTE 100 %" if v < 30 else f" · surcharge {part} %"
        lignes.append(f"{rond} RSI {ut} : {v} {fleche}{etat}" + (f" · retournement {p} %" if p is not None else ""))
    return lignes


# Version anglaise des messages du TABLEAU, du plus long au plus court. Un test refuse tout mot français restant.
_EN = tuple(sorted((x.split("|") for x in """\
RETEST EN COURS, |RETEST IN PROGRESS, 
SCENARIO INVALIDE, |SCENARIO NO LONGER VALID, 
REBOND A LA HAUSSE POSSIBLE|UPWARD REBOUND POSSIBLE
REBOND A LA HAUSSE EN COURS|UPWARD REBOUND IN PROGRESS
REPLI A LA BAISSE POSSIBLE|DOWNWARD PULLBACK POSSIBLE
REPLI A LA BAISSE EN COURS|DOWNWARD PULLBACK IN PROGRESS
 si une bougie 1 min ferme au-dessus de | if a 1 min candle closes above 
 si une bougie 1 min ferme sous | if a 1 min candle closes below 
Fini si une bougie 1 min ferme au-dessus de |Over if a 1 min candle closes above 
Fini si une bougie 1 min ferme sous |Over if a 1 min candle closes below 
 pts depuis l'entrée| pts from the entry
 depuis | from 
Arret probable |Likely turning point 
, surcharge|, overextended
Attendre que le prix touche |Wait for price to touch 
, puis le declencheur.|, then the trigger.
Attendre la cloture 1 min au-dessus de |Wait for the 1 min close above 
Attendre la cloture 1 min sous |Wait for the 1 min close below 
Attendre que 1, 3, 5 et 15 min choisissent un sens.|Wait for 1, 3, 5 and 15 min to choose a direction.
Le marche se retourne à la HAUSSE.|The market is turning UP.
Le marche se retourne à la BAISSE.|The market is turning DOWN.
 attendu plus loin, a | expected further away, at 
ALIGN n'entre que si son message d'entrée arrive.|ALIGN only enters if its entry message arrives.
ALIGN n'entre pas : |ALIGN does not enter: 
MACD 1 min contre|1 min MACD against
prix déjà trop loin du niveau|price already too far from the level
3 ou 5 min contre|3 or 5 min against
aucune confirmation en 30 min|no confirmation within 30 min
aucune surcharge RSI|no RSI overload
 Zone suivante attendue.| Waiting for the next zone.
Zone repere : ALIGN n'entre pas seul|Reference zone: ALIGN does not enter on its own
Dollar : information pour l'or|Dollar: information for gold
Il manque : |Still missing: 
declencheur, |trigger, 
surcharge RSI, |RSI overload, 
3 et 5 min |3 and 5 min 
RSI 5 et 15 min a 30 ou moins|5 and 15 min RSI at 30 or lower
RSI 5 et 15 min a 70 ou plus|5 and 15 min RSI at 70 or higher
signal du moteur|engine signal
cloture 1 min au-dessus de |1 min close above 
cloture 1 min sous |1 min close below 
INDECIS|UNDECIDED
Au contact : surcharge 1, 3, 5 min |On contact: 1, 3, 5 min overload 
 sur 3, MACD 1 min | out of 3, 1 min MACD 
Declencheur : |Trigger: 
bloc 15 min|15 min block
bloc 5 min|5 min block
résistance cassée|broken resistance
support casse)|broken support)
résistance |resistance 
SURVENDU|OVERSOLD
SURACHETE|OVERBOUGHT
Si ca pousse : |If it pushes: 
 en haut, | above, 
 en bas| below
 % en 1 h, confirme| % in 1 h, confirms
 % en 1 h, contre| % in 1 h, against
 % en 1 h| % in 1 h
EN DIRECT|LIVE
En gain de |In profit by 
En perte de |In loss by 
Le mouvement continue dans ton sens.|The move continues in your direction.
Le marche va contre toi : respecte le stop.|The market is going against you: respect the stop.
Le marche hesite.|The market is hesitating.
Simple repli : garde ta position tant que le stop n'est pas touche.|Simple pullback: keep your position as long as the stop is not hit.
Surcharge 5 et 15 min : un repli est possible.|5 and 15 min overload: a pullback is possible.
Prochain TP |Next TP 
TopStep : entrée |TopStep : entry 
cloture au-dela du SL|close beyond the SL
le prix n'est pas revenu en |price did not come back within 
RSI en surcharge (trop achete)|RSI overextended (overbought)
RSI en surcharge (trop vendu)|RSI overextended (oversold)
Prix  |Price  
ℹ️ Annonce en retard : SL touché à |ℹ️ Late notice: SL hit at 
, heure de Paris.|, Paris time.
🟢 ACHETE MAINTENANT|🟢 BUY NOW
🔴 VENDS MAINTENANT|🔴 SELL NOW
⚠️ Exécution manuelle. En test : pas encore validé.|⚠️ Manual execution. In test: not validated yet.
🔎 Pourquoi : |🔎 Why: 
 touché, confirmé en 1 min| touched, confirmed on 1 min
ENTRY READY — entrée confirmée|ENTRY READY — entry confirmed
👉 ENTRE TOUT DE SUITE, le prix a touché l'entrée annoncée|👉 ENTER NOW, price has reached the announced entry
👉 ENTRE TOUT DE SUITE, au prix du marche|👉 ENTER NOW, at market price
Le message ENTRE TOUT DE SUITE arrive.|The ENTER NOW message is coming.
N'entre pas encore : attends que le prix revienne à l'entrée.|Do not enter yet: wait for price to come back to the entry.
N'entre pas encore : attends que le prix revienne a l'entrée.|Do not enter yet: wait for price to come back to the entry.
N'entre pas encore : attends ENTRE TOUT DE SUITE.|Do not enter yet: wait for ENTER NOW.
N'entre pas encore : attends ENTRY READY.|Do not enter yet: wait for ENTRY READY.
⚠️ Entrée possible seulement si le prix touche |⚠️ Entry possible only if price touches 
, ou s'il laisse 2 mèches juste avant.|, or leaves 2 wicks just before it.
retournement|reversal
surcharge ACHAT|overbought
surcharge VENTE|oversold
· surcharge |· stretch 
RSI en surcharge, pas d'entrée tant qu'il n'est pas revenu|RSI overextended, no entry until it comes back
Valide par  2 meches sur la zone, RSI ok|Validated by 2 wicks on the zone, RSI ok
N'entre pas encore : attends le message d'entrée.|Do not enter yet: wait for the entry message.
N'entre pas encore : attends le retest de la ligne.|Do not enter yet: wait for the line to be retested.
N'entre pas. Si tu as placé un ordre, retire-le.|Do not enter. If you placed an order, remove it.
Ce n'est pas une entrée : attends ENTRY READY.|This is not an entry: wait for ENTRY READY.
Information seulement : attends ENTRY READY.|Information only: wait for ENTRY READY.
⛔ SIGNAL REFUSÉ — n'entre pas|⛔ SIGNAL REJECTED — do not enter
Raison : |Reason: 
 et stop trop serré| and stop too tight
PAS D'ENTRÉE|NO ENTRY
pré-alerte annulée|pre-alert cancelled
PRÉ-ENTRÉE : le prix approche une zone|PRE-ENTRY: price is approaching a zone
Sens envisagé : 🟩 ACHAT (long) — indicatif|Possible direction: 🟩 BUY (long) — indicative
Sens envisagé : 🟥 VENTE (short) — indicatif|Possible direction: 🟥 SELL (short) — indicative
Sens : pas encore établi|Direction: not established yet
Zone au-dessus : |Zone above: 
Zone en dessous : |Zone below: 
Le prix est entre les deux : attends le message d'entrée.|Price is between the two: wait for the entry message.
Distance : |Distance: 
Rebonds déjà vus sur cette zone : |Bounces already seen on this zone: 
Réf. |Ref. 
⚠️ Entrée non reçue sur Telegram, position ouverte sur le graphique|⚠️ Entry not received on Telegram, position open on the chart
SUIVI DE POSITION|POSITION FOLLOW-UP
Le prix revient vers ton stop|Price is coming back towards your stop
Ne deplace pas ton stop.|Do not move your stop.
Stop en place|Stop in place
 du chemin vers | of the way to 
⏱ Reçu avec |⏱ Received 
 min de retard (coupure de la liaison)| min late (connection outage)
Prochain objectif : |Next target: 
Dernier objectif atteint|Last target reached
Position : |Position: 
Zone : |Zone: 
Repère indicatif, aucun niveau officiel. Attends le message d'entrée.|Indicative only, no official level. Wait for the entry message.
le marche ferme|the market is closing
TP 1 atteint sans revenir sur l'entrée|TP 1 reached without coming back to the entry
le prix n'est pas revenu en 15 min|price did not come back within 15 min
TOUJOURS EN PRÉPARATION|STILL PREPARING
PRÉ-ALERTE|PRE-ALERT
tout est d'accord|everything agrees
Entrée prévue|Planned entry
Stop prévu|Planned stop
le prix se rapproche d’une zone d’achat|price is approaching a buy zone
le prix se rapproche d’une zone de vente|price is approaching a sell zone
le prix a touché une zone d’achat|price has touched a buy zone
le prix a touché une zone de vente|price has touched a sell zone
trait de validation|validation line
le prix arrive sur une zone d’achat|price is reaching a buy zone
le prix arrive sur une zone de vente|price is reaching a sell zone
Entrée visée|Target entry
bord de la zone|edge of the zone
Déclencheur|Trigger
rebond confirme en 5 min, parti de cette zone|confirmed 5 min rebound from this zone
cassure en 1 min, puis retour au bord de la zone|1 min break, then return to the edge of the zone
valide si cloture 1 min au-dessus de|valid if 1 min close above
valide si cloture 1 min sous|valid if 1 min close below
puis retour au bord de la zone|then return to the edge of the zone
📰 News USA : |📰 US news: 
Le prix peut sauter ton stop.|Price can jump over your stop.
TRAIT CASSÉ, SANS ENTRÉE|LINE BROKEN, NO ENTRY
La zone a été touchée, puis une bougie 1 min a fermé au-dessus de|The zone was touched, then a 1 min candle closed above
La zone a été touchée, puis une bougie 1 min a fermé sous|The zone was touched, then a 1 min candle closed below
Le prix s'est approché |Price came close 
 fois sans toucher la zone, puis une bougie 1 min a fermé au-dessus de| times without touching the zone, then a 1 min candle closed above
 fois sans toucher la zone, puis une bougie 1 min a fermé sous| times without touching the zone, then a 1 min candle closed below
N'entre pas : la zone n'a pas été touchée|Do not enter: the zone was not touched
 et la 4 h est CONTRE| and the 4h is AGAINST
N'entre pas : la 4 h est CONTRE|Do not enter: the 4h is AGAINST
N'entre pas : zone 15 min sans surcharge 5 et 15 min avant|Do not enter: 15 min zone without a 5 and 15 min overload before
Information seulement, attends ENTRY READY.|Information only, wait for ENTRY READY.
⛔ Pas d'entrée pour l'instant : la 4 h est contre. Surveille seulement.|⛔ No entry for now: the 4h is against. Just watch.
RETOUR SUR LE DERNIER SOMMET|BACK TO THE LAST HIGH
RETOUR SUR LE DERNIER CREUX|BACK TO THE LAST LOW
Retournement possible, aucune zone ici|Possible reversal, no zone here
ZONE CASSÉE, ACHAT ANNULÉ|ZONE BROKEN, BUY CANCELLED
ZONE CASSÉE, VENTE ANNULÉE|ZONE BROKEN, SELL CANCELLED
Une bougie 1 min a fermé au-dessus de|A 1 min candle closed above
Une bougie 1 min a fermé sous|A 1 min candle closed below
Prochaine zone d'achat|Next buy zone
Prochaine zone de vente|Next sell zone
⏳ Pour l'instant, il manque la surcharge RSI 5 et 15 min : pas d'entrée sans elle.|⏳ For now, the 5 and 15 min RSI overload is missing: no entry without it.
👉 J'attends d'abord : RSI 5 min et 15 min à |👉 First I wait for: 5 and 15 min RSI at 
30 ou moins en même temps|30 or lower together
70 ou plus en même temps|70 or higher together
(maintenant |(now 
👉 Puis : une clôture 1 min au-dessus de |👉 Then: a 1 min close above 
👉 Puis : une clôture 1 min sous |👉 Then: a 1 min close below 
ZONE TOUCHÉE|ZONE TOUCHED
⏳ Pas encore validée : il faut une clôture 1 min au-dessus de|⏳ Not validated yet: it needs a 1 min close above
⏳ Pas encore validée : il faut une clôture 1 min sous|⏳ Not validated yet: it needs a 1 min close below
⚠️ Trait de validation |⚠️ Validation line 
 : au-delà du TP | : beyond TP 
Si l'entrée vient de ce trait, le SL et les TP seront recalculés.|If the entry comes from this line, SL and TPs will be recalculated.
zone 15 min a surveiller, entree seulement apres une surcharge 5 et 15 min|15 min zone to watch, entry only after a 5 and 15 min overload
entree a la cloture de cette bougie|entry at the close of that candle
puis entree au retour sur la ligne|then entry when price returns to the line
puis entrée au retour sur la ligne|then entry when price returns to the line
de la zone|from the zone
Le prix est parti sans passer par l'entrée.|Price left without reaching the entry.
Le prix est parti sans passer par l'entree.|Price left without reaching the entry.
Zone cassée, ou aucun retournement.|Zone broken, or no reversal.
Zone cassee, ou aucun retournement.|Zone broken, or no reversal.
Nouveau scénario dans 1 minute.|New scenario in 1 minute.
Nouveau scenario dans 1 minute.|New scenario in 1 minute.
rien ne bloque, j'attends le rebond confirme|nothing blocks, waiting for the confirmed rebound
 prévu | planned 
RETOURNEMENT CONTRE TA POSITION|REVERSAL AGAINST YOUR POSITION
Avertissement : le système reste en position.|Warning: the system stays in the position.
Le système reste en position.|The system stays in the position.
La 1 min se retourne|The 1 min is turning
La 5 min se retourne|The 5 min is turning
 à la HAUSSE.| UP.
 à la BAISSE.| DOWN.
Stop à respecter|Stop to respect
🟢 SL SUIVEUR TOUCHÉ, SORS|🟢 TRAILING STOP HIT, EXIT IN PROFIT
🔴 SL SUIVEUR TOUCHÉ, SORS|🔴 TRAILING STOP HIT, EXIT
⚪ SL SUIVEUR TOUCHÉ, SORS|⚪ TRAILING STOP HIT, EXIT AT BREAKEVEN
🛑 SL INITIAL TOUCHÉ, SORS|🛑 INITIAL SL HIT, EXIT
🧭 TP atteints avant le SL : |🧭 TPs reached before SL: 
⚠️ INCOHÉRENCE : le dernier TP est déjà confirmé, mais l'événement de clôture indique un SL. Vérification nécessaire.|⚠️ INCONSISTENCY: the final TP is already confirmed, but the exit event says SL. Review required.
STOP TOUCHÉ, SORS|STOP HIT, EXIT
DERNIER TP ATTEINT, SORS|LAST TP HIT, EXIT
FERMETURE TOPSTEP, SORS|TOPSTEP CLOSE, EXIT
Sortie à l'entrée|Exit at entry
Gain : |Profit: 
Perte : |Loss: 
Sortie |Exit 
Ecart avec l'entrée|Distance from entry
Sa barre disparaît du graphique ; le stop suiveur protège le reste.|Its bar leaves the chart; the trailing stop protects the rest.
Tous les objectifs sont pris.|All targets are hit.
 ATTEINT| HIT
OBJECTIF REPOUSSÉ|TARGET MOVED FURTHER
STOP SUIVEUR DÉPLACÉ|TRAILING STOP MOVED
STOP DÉPLACÉ|STOP MOVED
Nouveau stop|New stop
Il est au-dessus de ton entrée : tu ne peux plus perdre.|It is above your entry: you can no longer lose.
Il est en dessous de ton entrée : tu ne peux plus perdre.|It is below your entry: you can no longer lose.
Il est sous la dernière structure.|It is below the last structure.
Il est au-dessus de la dernière structure.|It is above the last structure.
Déjà à l'abri : |Already secured: 
Perte possible réduite à : |Possible loss reduced to: 
$/contrat|$/contract
PLAN EFFACÉ|PLAN CLEARED
Le plan n'est plus tracé sur le graphique.|The plan is no longer drawn on the chart.
LA 4 H CHANGE DE SENS|THE 4H CHANGES DIRECTION
LA 4 H PASSE EN HAUSSE|THE 4H TURNS UP
LA 4 H PASSE EN BAISSE|THE 4H TURNS DOWN
ZONE DE RETOURNEMENT TOUCHÉE|REVERSAL ZONE TOUCHED
ZONE CASSÉE|ZONE BROKEN
🟩 Support : |🟩 Support: 
🟥 Résistance : |🟥 Resistance: 
↗️ Le prix peut rebondir vers le haut ici|↗️ Price may bounce up here
↘️ Le prix peut repartir vers le bas ici|↘️ Price may turn back down here
💪 Il s'est déjà retourné dans cette zone |💪 It has already reversed in this zone on 
💪 Le prix s'y était déjà retourné |💪 Price had already reversed there on 
 jours différents| different days
CASSURES DANS LES DEUX SENS|BREAKOUTS IN BOTH DIRECTIONS
CASSURE VERS LE HAUT|UPWARD BREAKOUT
CASSURE VERS LE BAS|DOWNWARD BREAKOUT
VIDE DE PRIX COMBLÉ|PRICE GAP FILLED
RÉSISTANCE cassée, elle devient support|RESISTANCE broken, now support
SUPPORT cassé, il devient résistance|SUPPORT broken, now resistance
Order block ACHAT 1 h cassé à la baisse|1h BUY order block broken downwards
Order block ACHAT 4 h cassé à la baisse|4h BUY order block broken downwards
Order block ACHAT jour cassé à la baisse|daily BUY order block broken downwards
Order block VENTE 1 h cassé à la hausse|1h SELL order block broken upwards
Order block VENTE 4 h cassé à la hausse|4h SELL order block broken upwards
Order block VENTE jour cassé à la hausse|daily SELL order block broken upwards
FVG haussière 1 h comblée|1h bullish FVG filled
FVG haussière 4 h comblée|4h bullish FVG filled
FVG baissière 1 h comblée|1h bearish FVG filled
FVG baissière 4 h comblée|4h bearish FVG filled
Grosses unités|Higher timeframes
(dans le sens de la 4h)|(with the 4h)
(CONTRE la 4h)|(AGAINST the 4h)
, jour |, day 
, semaine |, week 
 jours)| days)
 jours| days
RETOURNEMENT HAUSSIER|BULLISH REVERSAL
RETOURNEMENT BAISSIER|BEARISH REVERSAL
Ligne cassée|Broken line
Niveau : |Level: 
Résistance |Resistance 
Entrée|Entry
ACHAT|BUY
VENTE|SELL
HAUSSE|UP
BAISSE|DOWN
neutre|neutral
Retournement confirmé en M1, confiance |M1 reversal confirmed, confidence 
Retournement confirme en M1, confiance |M1 reversal confirmed, confidence 
le stop est du mauvais côté|the stop is on the wrong side
stop trop serré|stop too tight
contre la tendance du jour|against the daily trend
la 4 h est contre|the 4h is against it
la 1 h est contre|the 1h is against it
la 15 min ne confirme pas|the 15 min does not confirm
pas de retournement confirmé en 5 min|no confirmed 5 min reversal
pas de retournement confirme en 5 min|no confirmed 5 min reversal
le stop tombe au milieu d'une zone|the stop falls in the middle of a zone
une résistance est juste devant|a resistance is right ahead
un support est juste devant|a support is right ahead
 refusé : | rejected: 
Niveaux du graphique ALIGN TABLEAU. Exécution manuelle.|Levels from the ALIGN TABLEAU chart. Manual execution.
⚠️ Information, pas un conseil en investissement : tu peux perdre. En test, pas encore validé.|⚠️ Information, not investment advice: you can lose money. In testing, not validated yet.
""".splitlines()), key=lambda x: -len(x[0])))


def en_anglais(texte):
    """Le même message, mêmes prix, en anglais."""
    for fr, en in _EN:
        texte = texte.replace(fr, en)
    return texte


_NB = r"-?\d+(?:[.,]\d+)?"
_NIVEAU = re.compile(r"^(?:📍 |🛑 |🎯 )?(Entrée visée|Entrée alignée|Entrée prévue|Entrée|Target entry|Aligned entry|Planned entry|Entry|SL prévu|SL planned|Stop prévu|Planned stop"
                     rf"|Nouveau stop|New stop|Stop|Sortie|Exit|TP [123](?: prévu| planned)?)(?: : |: | {{2,}}| (?=\d))\s*({_NB})\s*(?:\(TopStep ({_NB})\)|(\([^()]*\)))?$")
_TOPSTEP = re.compile(rf"^🏦 TopStep : (?:entrée|entree|entry) ({_NB}), SL ({_NB}), TP ({_NB}) / ({_NB}) / ({_NB})$", re.I)
# Écart lu par TradingView à cette bougie. Adel, 2 janvier 2027, 21 h 21 : « il manque le VT Market, rajoute ça » (annule le retrait de 0 h 15).
_VT = re.compile(r"^🔎 (?:Ecart|Écart|Gap) VT Markets\s+([+-]?\d+(?:\.\d+)?)$", re.I)
_LIGNE_VT = re.compile(r"^\s*🔎 (?:Ecart|Écart|Gap) VT Markets\b", re.I)      # jamais montrée, même illisible
_MARCHE_LU = re.compile(r"\b(?:(BTC(?:USD)?)|(GOLD|XAUUSD)|DOLLAR)\b")
# Messages dont le prix est écrit hors des blocs : « TP 1 ATTEINT — BTCUSD  49700.00 », ou le message court sans texte du graphique.
_TP_TITRE = re.compile(rf"^🎯 (TP [123]) (?:ATTEINT|HIT) — \S+\s+({_NB})(?:\s|$)")
_TITRE_COURT = re.compile(r"^(?:🎯|🟠) (?:BTC|GOLD) — (?:(TP [123]) (?:ATTEINT|HIT)|(STOP) (?:DÉPLACÉ|MOVED))$")
_TV_COURT = re.compile(rf"^(?:(TP [23]) )?TradingView : ({_NB})$")
_ANGLAIS = re.compile(r"\b(?:BUY|SELL|Ref\.|HIT|Next target|Entry|New stop|EXIT)")
NOTE_VT = ("ℹ️ VT Markets : prix indicatif, hors spread. Vérifie-le avant d'entrer, un SL serré peut être touché plus tôt.",
           "ℹ️ VT Markets : price indicative, spread not included. Check it before entering, a tight SL can be hit sooner.")
_RECIT = re.compile(r"^(?:Zone ?:|Grosses unités|Higher timeframes|Prix ?:|Price ?:|🧭|🕯|🔎|🎙 Position|(?:🟠|🟢|🔴) RSI |RSI|Réf\. |Ref\. |Valide par|Validated by|Prochain objectif|Next target|Dernier objectif|Last target"
                    r"|⚠️ Entrée possible seulement|⚠️ Entry possible only|⚠️ Exécution manuelle|⚠️ Manual|Il est |It is |Déjà à l'abri|Already secured|Perte possible|Possible loss|Sa barre|Its bar|Tous les objectifs|All targets)")


def _nom_court(label):
    mots = {"visée": "", "alignée": "", "prévue": "", "prévu": "", "Target entry": "Entry", "Aligned entry": "Entry", "Planned entry": "Entry",
            "Planned stop": "Stop", "planned": "", "Nouveau stop": "Stop", "New stop": "Stop"}
    for a, b in mots.items():
        label = label.replace(a, b)
    return label.strip().replace("Stop", "SL")


_ICONE_NIVEAU = {"SL": "🛑", "Stop": "🛑", "Entrée": "📍", "Entry": "📍", "Sortie": "🏁", "Exit": "🏁"}


def _ligne_niveau(label, prix, note=""):
    icone = _ICONE_NIVEAU.get(_nom_court(label), "🎯")
    return f"{icone} {label.replace('Stop', 'SL').replace('stop', 'SL')} : <b>{prix}</b>{' ' + note if note else ''}"


def sans_ecart(texte):
    """Le message sans la ligne d'écart VT Markets, quand il part en texte simple."""
    return "\n".join(x for x in str(texte).split("\n") if not _LIGNE_VT.match(x))


def _ecart_vt(lignes):
    """Ce qu'il faut ajouter au prix TradingView pour lire VT Markets, ou None : aucun bloc plutôt qu'un prix inventé.

    BTC : l'écart écrit par le graphique, sinon rien. Or : VT Markets cote comme le graphique (0). Tout autre message : rien."""
    m = next((m for m in map(_MARCHE_LU.search, lignes[:2]) if m), None)
    if m and m.group(2):
        return 0.0
    return next((float(v.group(1)) for v in map(_VT.match, lignes) if v), None) if m and m.group(1) else None


def _niveaux_hors_blocs(lignes):
    """(nom, prix, note) des TP et SL que le message écrit dans une phrase et non dans le bloc TradingView."""
    trouves, court = [], ""
    for x in lignes:
        tp, titre, tv = _TP_TITRE.match(x), _TITRE_COURT.match(x), _TV_COURT.match(x)
        if tp:
            trouves.append((tp.group(1), tp.group(2), ""))
        elif titre:
            court = titre.group(1) or "Stop"
        elif tv and (tv.group(1) or court):
            trouves.append((tv.group(1) or court, tv.group(2), ""))
    return trouves


def rendu_telegram(texte):
    """Adel, 27 décembre, 17 h 16 : les niveaux TradingView comme avant, « en dessous la même chose pour TopStep, de la même
    présentation », et le reste (RSI, surcharge...) dans « En savoir plus », comme WhatsApp.

    Mise en page seulement : chaque prix est recopié tel quel. Une ligne non reconnue reste visible, jamais cachée ni perdue."""
    esc = lambda x: x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    lignes = [x for x in str(texte).split("\n") if x.strip()]
    top = next((m.groups() for m in map(_TOPSTEP.match, lignes) if m), None)
    vt = _ecart_vt(lignes)
    lignes = [x for x in lignes if not _LIGNE_VT.match(x)]
    niveaux, haut, bas, place = [], [], [], None
    for x in lignes:
        m = _NIVEAU.match(x)
        if m:
            place = len(haut) if place is None else place
            niveaux.append([m.group(1), m.group(2), m.group(3) or "", esc(m.group(4) or "")])
        elif not _TOPSTEP.match(x):
            (bas if _RECIT.match(x) else haut).append(x)
    if top:
        rang = {"Entrée": 0, "Entry": 0, "SL": 1, "TP 1": 2, "TP 2": 3, "TP 3": 4}
        if [rang.get(_nom_court(n[0])) for n in niveaux] != [0, 1, 2, 3, 4]:      # niveaux incomplets : la ligne TopStep reste écrite telle quelle
            place = len(haut) if place is None else place
            haut.insert(place, next(x for x in lignes if _TOPSTEP.match(x)))
            place = place if niveaux else None
        else:
            for n, prix in zip(niveaux, top):
                n[2] = prix
    if len(haut) > 1 and haut[0].endswith(" — ALIGN TABLEAU"):
        haut[:2] = [haut[0][:-len(" — ALIGN TABLEAU")] + " · " + haut[1]]
        place = None if place is None else max(1, place - 1)
    sortie = [f"<b>{esc(haut[0])}</b>"] + [esc(x) for x in haut[1:]] if haut else []
    cotes = [] if vt is None else _niveaux_hors_blocs(lignes) + [(n[0], n[1], n[3]) for n in niveaux]
    bloc_vt = ["", "🏦 <b>VT Markets</b>"] + [_ligne_niveau(n, f"{float(p.replace(',', '.')) + vt:.2f}" if vt else p, note) for n, p, note in cotes] if cotes else []
    if niveaux:
        bloc = ["", "📈 <b>TradingView</b>"] + [_ligne_niveau(n[0], n[1], n[3]) for n in niveaux]
        if any(n[2] for n in niveaux):
            bloc += ["", "🏦 <b>TopStep</b>"] + [_ligne_niveau(n[0], n[2], n[3]) for n in niveaux if n[2]]
        place = len(sortie) if place is None else place
        if bloc_vt and place < len(sortie) and sortie[place].startswith("🏦 TopStep :"):      # TopStep écrit sur une ligne : VT Markets passe dessous
            bloc += ["", sortie.pop(place)]
        bloc += bloc_vt
        sortie[place:place] = bloc + ([""] if place < len(sortie) else [])
    else:
        sortie += bloc_vt
    anglais = bool(_ANGLAIS.search(texte))
    if len(bas) == 1 and bas[0].startswith(("Réf. ", "Ref. ")):      # une référence seule ne vaut pas un volet
        sortie.append(f"<i>{esc(bas.pop())}</i>")
    if bloc_vt:
        bas.append(NOTE_VT[anglais])
    if bas:
        titre = "🧠 Learn more" if anglais else "🧠 En savoir plus"
        sortie += ["", "<blockquote expandable><b>" + titre + "</b>\n" + "\n".join(esc(x) for x in bas) + "</blockquote>"]
    return "\n".join(sortie)


def _trait_trop_loin(texte, achat):
    """Adel, 27 décembre 22 h 24 : entrée visée 49 363, TP 1 49 583, mais trait à 49 827 après une chute rapide.

    Rend (trait, dernier TP déjà dépassé) tels qu'écrits par le graphique, ou None. Lecture seule : aucun prix n'est calculé."""
    lire = lambda motif: next((m.group(1) for m in (re.search(motif, x, re.I) for x in texte) if m), None)
    trait = lire(r"valide si cloture 1 min (?:au-dessus de|sous)\s+(\d+(?:\.\d+)?)")
    passes = [n for n in (1, 2, 3) for tp in [lire(rf"^TP {n} prévu\s+(\d+(?:\.\d+)?)")]
              if trait and tp and (float(tp) <= float(trait) if achat else float(tp) >= float(trait))]
    return (trait, f"TP {passes[-1]}") if passes else None


_POSSIBLE = re.compile(r"^(?:🟩 ACHAT \(long\)|🟥 VENTE \(short\)) possible$")
TEXTE_PLEIN = 895      # le relais coupe à 900 caractères, comptés comme lui : un écart en toute fin de texte plein peut avoir perdu des chiffres


def _lignes_message(evt):
    # Le texte vient du graphique lui-même : mêmes prix, prix TopStep compris.
    brut = str(evt.get("texte") or "")
    texte = [x.strip() for x in clarifier(brut, stop_est_suiveur=evt.get("stop_est_suiveur") is True).replace("\n", " · ").split(" · ") if x.strip()]
    # L'écart VT Markets voyage à part jusqu'à rendu_telegram, qui le retire : sa présence ne change rien au reste du message.
    coupe = bool(texte) and _LIGNE_VT.match(texte[-1]) and len(brut.encode("utf-16-le")) // 2 >= TEXTE_PLEIN
    ecart = [x for x in (texte[:-1] if coupe else texte) if _VT.match(x)][:1]
    return _corps_message(evt, [x for x in texte if not _LIGNE_VT.match(x)]) + ecart


def _corps_message(evt, texte):
    ev = evt.get("evenement")
    marche = evt.get("marche")
    titre = f"{ICONES.get(marche, '')} {marche} — ALIGN TABLEAU".strip()
    # Adel, 25 decembre : le texte du graphique d'une zone approchee contient
    # « PREVU · Entree / Stop / TP ». Ce sont des reperes que le moteur n'a PAS valides.
    # Recopie tel quel, ce texte ressemblait a un plan confirme. On le remplace par un
    # message court qui dit ce que c'est : une zone, et rien d'autre.
    if est_arrivee(evt):
        achat = evt.get("sens") == "LONG"
        prevu = any(x.lower().startswith("sl prévu") for x in texte)      # BTC : annoncee 250 points avant, avec le plan prevu
        touchee = any(x.lower().startswith("etat ") and "zone touch" in x.lower() for x in texte)
        lignes = [f"{'👆' if touchee else '🎯'} {marche} — {'ZONE TOUCHÉE' if touchee else 'PRÉ-ALERTE'} : le prix {'a touché ' if touchee else 'se rapproche d’' if prevu else 'arrive sur '}une zone {'d’achat' if achat else 'de vente'}",
                  "🟩 ACHAT (long) possible" if achat else "🟥 VENTE (short) possible"]
        noms = {"Zone": "Zone", "Entrée alignee": "📍 Entrée alignée", "Entrée visee": "📍 Entrée visée", "SL prévu": "🛑 SL prévu", "TP 1 prévu": "🎯 TP 1 prévu", "TP 2 prévu": "🎯 TP 2 prévu", "TP 3 prévu": "🎯 TP 3 prévu",
                "TopStep": "🏦 TopStep", "Declencheur": "🕯️ Déclencheur", "Prix": "Prix", "Unites": "🧭 Unités", "RSI": "RSI", "Avis": "🔎 Avis"}
        retour = next((x for x in texte if x.startswith("Retournement RSI ")), None)
        for x in texte[1:]:
            if x.startswith("Retournement RSI "):
                continue
            if retour and x.startswith("RSI "):
                lignes += lignes_rsi(x[4:], retour[17:])
                continue
            for debut, nom in noms.items():
                if x.startswith(debut + " "):
                    lignes.append(f"{nom} : {re.sub(r'  +', ' ', x[len(debut):].strip())}")
                    break
        if prevu:      # 27 decembre : prix reparti a 55 points de la zone, Adel attendait l'entree
            bord = evt.get("zone_high") if achat else evt.get("zone_low")
            if any("4 h est contre" in x.lower() for x in texte):
                lignes.append("⛔ Pas d'entrée pour l'instant : la 4 h est contre. Surveille seulement.")
            elif any("seulement apres une surcharge" in x.lower() for x in texte):
                lignes.append("⏳ Pour l'instant, il manque la surcharge RSI 5 et 15 min : pas d'entrée sans elle.")
                # 28 décembre 12 h 17 : « il faut que ça soit mieux expliqué, qu'est-ce qu'on attend exactement, les unités de temps ».
                rsi = next((m.groups() for m in (re.search(r"^RSI\s+5 min (\d+), 15 min (\d+)", x) for x in texte) if m), None)
                trait = next((m.group(1) for m in (re.search(r"valide si cloture 1 min (?:au-dessus de|sous)\s+(\d+(?:\.\d+)?)", x, re.I) for x in texte) if m), "")
                lignes.append(f"👉 J'attends d'abord : RSI 5 min et 15 min à {'30 ou moins' if achat else '70 ou plus'} en même temps" + (f" (maintenant {rsi[0]} et {rsi[1]})." if rsi else "."))
                if trait:
                    lignes.append(f"👉 Puis : une clôture 1 min {'au-dessus de' if achat else 'sous'} {trait}.")
            if bord is not None and not touchee and not any(x.startswith("⛔") for x in lignes):
                lignes.append(f"⚠️ Entrée possible seulement si le prix touche {_px(bord)}, ou s'il laisse 2 mèches juste avant.")
            if touchee and any("rien ne bloque" in x.lower() for x in texte):
                trait = next((m.group(1) for m in (re.search(r"valide si cloture 1 min (?:au-dessus de|sous)\s+(\d+(?:\.\d+)?)", x, re.I) for x in texte) if m), "")
                lignes.append(f"⏳ Pas encore validée : il faut une clôture 1 min {'au-dessus de' if achat else 'sous'} {trait}.".replace(" .", "."))
            loin = _trait_trop_loin(texte, achat)
            if loin and not any(x.startswith("⛔") for x in lignes):
                lignes.append(f"⚠️ Trait de validation {loin[0]} : au-delà du {loin[1]}. Si l'entrée vient de ce trait, le SL et les TP seront recalculés.")
        return lignes + ["N'entre pas encore : attends le message d'entrée."]
    if ev == ZONE_APPROCHEE:
        lignes = [f"🔭 {marche} — PRÉ-ENTRÉE : le prix approche une zone"]
        # Adel, 26 decembre : « restaure les informations utiles dans les pre-alertes,
        # notamment le sens indicatif et la distance, sans les presenter comme des niveaux
        # d'entree officiels ». Le sens n'apparait que lorsqu'il est ETABLI : le Worker ne
        # transmet « sens » que pour LONG ou SHORT, jamais pour NEUTRE.
        # Distance et rebonds sont lus dans le texte : le Worker ne transmet pas « touches ».
        sens = evt.get("sens")
        if sens == "LONG":
            lignes.append("Sens envisagé : 🟩 ACHAT (long) — indicatif")
        elif sens == "SHORT":
            lignes.append("Sens envisagé : 🟥 VENTE (short) — indicatif")
        else:
            lignes.append("Sens : pas encore établi")
            deux = re.search(r"Au-dessus\s+([0-9.]+ - [0-9.]+).*?En dessous\s+([0-9.]+ - [0-9.]+)", str(evt.get("texte") or ""))
            if deux:
                return lignes + [f"Zone au-dessus : {deux.group(1)}", f"Zone en dessous : {deux.group(2)}", "Le prix est entre les deux : attends le message d'entrée."]
        if evt.get("zone_low") is not None and evt.get("zone_high") is not None:
            lignes.append(f"Zone : {_px(evt['zone_low'])} - {_px(evt['zone_high'])}")
        # La distance est LUE dans le texte du graphique : aucune valeur recalculee ici.
        # Source unique de verite : le chiffre affiche est celui de TradingView.
        mesure = re.search(r"Distance\s+([0-9][0-9 .,]*)", str(evt.get("texte") or ""))
        if mesure:
            lignes.append(f"Distance : {mesure.group(1).strip()}")
        rebonds = re.search(r"Le prix se dirige vers [^(]*\(([0-9]+) rebonds\)", str(evt.get("texte") or ""))
        if rebonds:
            lignes.append(f"Rebonds déjà vus sur cette zone : {rebonds.group(1)}")
        lignes.append("Repère indicatif, aucun niveau officiel. Attends le message d'entrée.")
        return lignes
    if ev == PLAN:
        if any(x.startswith("TP 1") for x in texte):
            return [titre, "✅ ENTRY READY — entrée confirmée", "🟩 ACHAT" if evt.get("sens") == "LONG" else "🟥 VENTE"] + [("🧭 " + x if x.startswith("Grosses") else x) for x in texte[1:] if not x.startswith("📈")] + ["⚠️ Exécution manuelle. En test : pas encore validé."]
    elif len(texte) > 1:
        # Audit du 2 janvier 2027 : « SCENARIO INVALIDE » puis « ACHAT (long) possible », « PAS D'ENTRÉE » puis « N'entre pas encore » se contredisaient.
        if "SCENARIO INVALIDE" in texte[0]:
            texte = [x for x in texte if not _POSSIBLE.match(x)]
        lignes = [titre] + texte
        # Une pre-entree recopiee telle quelle perdait sa phrase de securite : le texte du
        # graphique devenait indiscernable d'une entree confirmee. On la garantit ici.
        if ev in PRE_ENTREE and "PAS D'ENTRÉE" not in texte[0] and not any("attends" in x.lower() for x in lignes):
            lignes.append("N'entre pas encore : attends le message d'entrée.")
        return lignes
    if ev == PREPARATION:
        return [f"👀 {marche} — PRÉ-ALERTE {'ACHAT' if evt.get('sens') == 'LONG' else 'VENTE'}", "N'entre pas encore : attends le message d'entrée."]
    if ev == OBJECTIF_DEPLACE:
        lignes = [f"🚀 {marche} — OBJECTIF REPOUSSÉ"]
        for cle, nom in (("tp2", "TP 2"), ("tp3", "TP 3")):
            if evt.get(cle) is not None:
                lignes.append(f"{nom} TradingView : {_px(evt[cle])}")
                if evt.get("top_" + cle) is not None:
                    lignes.append(f"{nom} Topstep : {_px(evt['top_' + cle])}")
        return lignes
    if ev in INFOS:
        return [f"🧭 {marche} — {'LA 4 H CHANGE DE SENS' if ev == 'TENDANCE' else 'ZONE CASSÉE' if ev == 'CASSURE_ZONE' else 'ZONE DE RETOURNEMENT TOUCHÉE'}", "Information seulement : attends ENTRY READY."]
    if ev == RETOURNEMENT:
        return [f"🔄 {marche} — RETOURNEMENT CONTRE TA POSITION", "Avertissement : le système reste en position."]
    if ev == PLAN_EFFACE:
        return [f"🧹 {marche} — PLAN EFFACÉ", "Le plan n'est plus tracé sur le graphique."]
    if ev == STOP_DEPLACE:
        top = evt.get("top_sl")
        lignes = [f"🟠 {marche} — STOP DÉPLACÉ", f"TradingView : {_px(evt.get('stop_suiveur'))}"]
        if top is not None:
            lignes.append(f"Topstep : {_px(top)}")
        return lignes
    if ev in CASSURES:
        return [f"{'🔼' if ev == 'CASSURE_HAUT' else '🔽'} {marche} — RETOURNEMENT {'HAUSSIER' if ev == 'CASSURE_HAUT' else 'BAISSIER'}",
                f"Ligne cassée : {_px(evt.get('niveau'))}"]
    if ev in TP_ATTEINTS:
        niveau = evt.get(ev.lower())
        top = evt.get("top_" + ev.lower())
        lignes = [f"🎯 {marche} — {ev[:2]} {ev[2:]} ATTEINT", f"TradingView : {_px(niveau)}"]
        if top is not None:
            lignes.append(f"Topstep : {_px(top)}")
        return lignes
    sens = "🟩 ACHAT" if evt.get("sens") == "LONG" else "🟥 VENTE"
    lignes = ["✅ ENTRY READY — entrée confirmée", f"{sens}  {marche}", f"Entrée : {_px(evt.get('entry'))}", f"Stop : {_px(evt.get('sl'))}"]
    for cle, nom in (("tp1", "TP 1"), ("tp2", "TP 2"), ("tp3", "TP 3")):
        if evt.get(cle) is not None:
            lignes.append(f"{nom} : {_px(evt[cle])}")
    if evt.get("zone_low") is not None and evt.get("zone_high") is not None:
        lignes.append(f"Zone : {_px(evt['zone_low'])} - {_px(evt['zone_high'])}")
    lignes.append("Niveaux du graphique ALIGN TABLEAU. Exécution manuelle.")
    return lignes
