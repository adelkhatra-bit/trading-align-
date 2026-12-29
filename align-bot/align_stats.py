#!/usr/bin/env python3
"""ALIGN — statistiques des positions annoncées par le TABLEAU.

Demande d'Adel (24 déc. 2026) : les TP, les stops et les stops suiveurs alimentent les statistiques tout seuls, et un
stop suiveur touché en positif n'est pas une perte. Les anciennes statistiques (ancien système) sont mises de côté.

Règles :
- une position est comptée UNE fois, à sa sortie, sur sa sortie réelle moins son entrée (hors frais) ;
- seules les positions réellement annoncées sur Telegram sont comptées, gagnantes comme perdantes ;
- une sortie jamais reçue est affichée comme telle : aucun résultat n'est inventé ;
- or et BTC ne sont jamais additionnés ;
- une position ouverte avant le nouveau réglage est affichée mais n'entre dans aucun total.
"""
from __future__ import annotations

import datetime
import re
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
# Premier instant du nouveau réglage : DEBUT_ACCORD dans ALIGN_TABLEAU.pine (même date, contrôlée par un test).
DEPUIS = int(datetime.datetime(2026, 12, 24, 12, 35, tzinfo=PARIS).timestamp())
# Décision d'Adel (24 déc. 2026, 13:48) : statistiques visibles par tous les utilisateurs. False = propriétaire seul.
PUBLIC = True
GARDER = 2000
# Sortie « à l'entrée » : à moins de ces points, le résultat couvre à peine les frais. Ni gagnée, ni perdue.
NEUTRE = {"GOLD": 0.5, "BTC": 30.0}
ICONES = {"GOLD": "🥇", "BTC": "🟠"}
MARCHES = ("GOLD", "BTC")
TRAIT = "━━━━━━━━━━━━━━━"

_SORTIE = re.compile(r"Sortie\s+(-?\d+(?:\.\d+)?)")
_MOTIFS = (("STOP TOUCHE", "stop"), ("DERNIER TP ATTEINT", "tp"), ("FERMETURE TOPSTEP", "fermeture"))


def nouveau():
    return {"ouvertes": {}, "fermees": [], "vus": []}


def nombre_objectifs(pos):
    """Compte les niveaux TP conservés, avec repli sur un total explicitement stocké seulement."""
    if not isinstance(pos, dict):
        return 0
    presents = sum(pos.get(c) is not None for c in ("tp1", "tp2", "tp3"))
    if presents:
        return presents
    try:
        declare = pos.get("tp_total")
        if isinstance(declare, bool):
            return 0
        return max(0, min(3, int(declare or 0)))
    except (TypeError, ValueError, OverflowError):
        return 0


def _barre(evt):
    """Heure de la bougie (secondes) ; à défaut, l'heure de réception."""
    brut = (str(evt.get("id") or "").split("~")[0].split("|") + [""] * 3)[2]
    if brut.isdigit() and len(brut) >= 12:
        return int(brut) // 1000
    return int(evt.get("recu_ms") or 0) // 1000


def reprendre(positions_agenda):
    """Positions déjà suivies par l'agenda au moment de la mise en service : reprises telles quelles."""
    stats = nouveau()
    for marche, fiche in (positions_agenda or {}).items():
        pos = (fiche or {}).get("pos") if isinstance(fiche, dict) else None
        if marche not in MARCHES or not isinstance(pos, dict) or pos.get("entry") is None:
            continue
        barre = int(pos.get("barre") or 0)
        barre = barre // 1000 if barre > 10 ** 11 else barre
        stats["ouvertes"][marche] = {
            "m": marche, "sens": pos.get("sens"), "entry": float(pos["entry"]), "tp": int(pos.get("tp") or 0),
            "tp1": pos.get("tp1"), "tp2": pos.get("tp2"), "tp3": pos.get("tp3"),
            "tp_total": nombre_objectifs(pos),
            "sl": pos.get("sl"), "stop": pos.get("stop", pos.get("sl")),
            "position": pos.get("position"), "tickerid": pos.get("tickerid"), "moteur": pos.get("moteur"),
            "suiveur": bool(pos.get("suiveur")) or (pos.get("sl") is not None and pos.get("stop") is not None
                and abs(float(pos.get("stop")) - float(pos.get("sl"))) >= 0.015), "t": barre or None}
    return stats


def _identite_concorde(pos, evt):
    """Le suivi statistique doit concerner le même graphique et le même trade que le PLAN.

    Le bot filtre en amont les moteurs historiques : ils peuvent suivre un trade existant,
    jamais ouvrir un nouveau plan.
    """
    for cle in ("position", "tickerid"):
        attendu = pos.get(cle)
        if attendu and evt.get(cle) != attendu:
            return False
    if evt.get("sens") is not None and evt.get("sens") != pos.get("sens"):
        return False
    entry = evt.get("entry")
    if entry is not None and abs(float(entry) - float(pos["entry"])) >= 0.015:
        return False
    ev = evt.get("evenement")
    total_tp = nombre_objectifs(pos)
    if ev in ("TP1", "TP2", "TP3"):
        numero = int(ev[2])
        if numero > total_tp:
            return False
        cle = ev.lower()
        niveau, reference = evt.get(cle), pos.get(cle)
        if niveau is not None and reference is not None and abs(float(niveau) - float(reference)) >= 0.015:
            return False
    if ev == "OBJECTIF_DEPLACE":
        if evt.get("tp2") is not None and total_tp < 2:
            return False
        if evt.get("tp3") is not None and total_tp < 3:
            return False
    solde = evt.get("solde")
    if solde:
        sens, entree = solde
        if sens != pos.get("sens") or abs(float(entree) - float(pos["entry"])) >= 0.015:
            return False
    return True


def _fermer(stats, marche, sortie, motif, t):
    pos = stats["ouvertes"].pop(marche, None)
    if pos is None:
        return None
    pos.update({"sortie": sortie, "motif": motif, "fin": t})
    total_tp = nombre_objectifs(pos)
    pos["tp_total"] = total_tp
    if motif == "tp":
        pos["tp"] = max(pos["tp"], total_tp)
    stats["fermees"].append(pos)
    del stats["fermees"][:-GARDER]
    return pos


def suivre(stats, evt):
    """Fait avancer les statistiques avec un évènement du TABLEAU. Un PLAN n'est transmis ici qu'une fois annoncé."""
    marche, nom, ident = evt.get("marche"), evt.get("evenement"), evt.get("id")
    if marche not in MARCHES or ident in stats["vus"]:
        return None
    if nom not in ("PLAN", "PLAN_EFFACE", "STOP_DEPLACE", "TP1", "TP2", "TP3", "OBJECTIF_DEPLACE"):
        return None
    stats["vus"].append(ident)
    del stats["vus"][:-600]      # plus que ce que le relais peut resservir en 24 h
    t = _barre(evt)
    pos = stats["ouvertes"].get(marche)
    if nom == "PLAN":
        if pos is not None:                       # la sortie précédente n'est jamais arrivée : on le dit, on ne l'invente pas
            _fermer(stats, marche, None, "inconnu", t)
        stats["ouvertes"][marche] = {"m": marche, "sens": evt["sens"], "entry": float(evt["entry"]), "tp": 0,
                                     "tp1": evt.get("tp1"), "tp2": evt.get("tp2"), "tp3": evt.get("tp3"),
                                     "tp_total": sum(evt.get(c) is not None for c in ("tp1", "tp2", "tp3")),
                                     "sl": evt.get("sl"), "stop": evt.get("sl"),
                                     "position": evt.get("position"), "tickerid": evt.get("tickerid"), "moteur": evt.get("moteur"),
                                     "suiveur": False, "t": t}
        return None
    if pos is None and nom in ("TP1", "TP2", "TP3"):      # un TP tardif n'est recevable qu'après une clôture par TP final
        derniere = next((p for p in reversed(stats["fermees"]) if p["m"] == marche), None)
        if derniere and derniere.get("motif") == "tp" and derniere.get("fin") == t and _identite_concorde(derniere, evt):
            derniere["tp"] = max(derniere["tp"], int(nom[2]))
        return None
    if pos is None or (pos.get("t") and t < pos["t"]):
        return None
    if not _identite_concorde(pos, evt):
        return None
    if nom == "PLAN_EFFACE":
        texte = str(evt.get("texte") or "")
        motif = next((m for cle, m in _MOTIFS if cle in texte), None)
        prix = _SORTIE.search(texte)
        if motif is None or prix is None:
            return _fermer(stats, marche, None, "inconnu", t)
        return _fermer(stats, marche, float(prix.group(1)), motif, t)
    if evt.get("sens") != pos["sens"]:
        return None
    if nom == "OBJECTIF_DEPLACE":
        for cle in ("tp2", "tp3"):
            if evt.get(cle) is not None:
                pos[cle] = float(evt[cle])
    elif nom == "STOP_DEPLACE":
        nouveau_stop = evt.get("stop_suiveur")
        stop_initial = pos.get("sl")
        direction = 1 if pos.get("sens") == "LONG" else -1
        if nouveau_stop is None or stop_initial is None:
            return None
        nouveau_stop = float(nouveau_stop)
        # Un STOP_DEPLACE ne prouve un SL suiveur que si le niveau est réellement
        # rapproché de l'entrée par rapport au SL initial. Le PnL de sortie n'intervient pas.
        if (nouveau_stop - float(stop_initial)) * direction >= 0.015:
            precedent = pos.get("stop", stop_initial)
            if (nouveau_stop - float(precedent)) * direction > 0.014:
                pos["stop"] = nouveau_stop
                pos["suiveur"] = True
    else:
        pos["tp"] = max(pos["tp"], int(nom[2]))
    return None


def points(pos):
    if pos.get("sortie") is None:
        return None
    return round((pos["sortie"] - pos["entry"]) * (1 if pos["sens"] == "LONG" else -1), 2)


def classer(pos):
    """gagnante, neutre, perdante ou inconnue : la sortie réelle décide, jamais le mot « stop »."""
    pts = points(pos)
    if pts is None:
        return "inconnue"
    if abs(pts) < NEUTRE[pos["m"]]:
        return "neutre"
    return "gagnante" if pts > 0 else "perdante"


MOTS = {
    "fr": {"inconnue": "❔ sortie non reçue, non comptée", "neutre": "⚪ sortie à l'entrée", "tp": "🎯 dernier TP atteint", "tp_sans_total": "🎯 sortie sur TP final · nombre d'objectifs non documenté",
           "fermeture": "🌙 fermeture du soir", "suiveur+": "🟢 SL suiveur gagnant : gain protégé",
           "suiveur-": "🟠 SL suiveur perdant : perte réduite", "stop": "🛑 SL initial touché",
           "LONG": "🟢 ACHAT", "SHORT": "🔴 VENTE", "touche": "touché",
           "bilan": "🏆 STATISTIQUES ALIGN", "depuis": "📅 Depuis le", "vide": "📭 Aucune position terminée pour l'instant",
           "g": "✅ Gagnantes", "n": "⚪ Neutres", "p": "❌ Perdantes", "taux": "📈 Réussite",
           "protegees": "dont {} SL suiveur gagnant(s)", "reduites": "dont {} SL suiveur perdant(s)",
           "suiveurs": "🟠 SL SUIVEURS", "suiveur0": "⚪ SL suiveur neutre",
           "initiaux": "🛑 SL INITIAUX", "initiaux_detail": "gagnants {} · perdants {} · neutres {}",
           "atteints": "🎯 TP touchés", "recues": "❔ Sorties non reçues", "jour": "Aujourd'hui", "semaine": "Cette semaine", "mois": "Ce mois",
           "cours": "⏳ Position en cours", "avant": "🗂 Avant le nouveau réglage (non comptée)",
           "gagnantes": "🏆 POSITIONS GAGNANTES", "perdantes": "❌ POSITIONS PERDANTES", "aucune": "📭 Aucune pour l'instant",
           "autres": "⚪ NEUTRES OU NON REÇUES",
           "pied": ["ℹ️ Comptée une fois, à la sortie, hors frais",
                    "🟢 Stop suiveur touché en positif = gain, pas perte",
                    "⚠️ Les résultats passés ne garantissent rien"]},
    "en": {"inconnue": "❔ exit not received, not counted", "neutre": "⚪ closed at entry", "tp": "🎯 final TP reached", "tp_sans_total": "🎯 final TP exit · target count not recorded",
           "fermeture": "🌙 evening close", "suiveur+": "🟢 winning trailing stop: profit protected",
           "suiveur-": "🟠 losing trailing stop: smaller loss", "stop": "🛑 initial SL hit",
           "LONG": "🟢 BUY", "SHORT": "🔴 SELL", "touche": "hit",
           "bilan": "🏆 ALIGN STATISTICS", "depuis": "📅 Since", "vide": "📭 No closed position yet",
           "g": "✅ Winners", "n": "⚪ Neutral", "p": "❌ Losers", "taux": "📈 Win rate",
           "protegees": "{} winning trailing stop(s)", "reduites": "{} losing trailing stop(s)",
           "suiveurs": "🟠 TRAILING STOPS", "suiveur0": "⚪ neutral trailing stop",
           "initiaux": "🛑 INITIAL SLs", "initiaux_detail": "winners {} · losers {} · neutral {}",
           "atteints": "🎯 TPs hit", "recues": "❔ Exits not received", "jour": "Today", "semaine": "This week", "mois": "This month",
           "cours": "⏳ Open position", "avant": "🗂 Before the new settings (not counted)",
           "gagnantes": "🏆 WINNING POSITIONS", "perdantes": "❌ LOSING POSITIONS", "aucune": "📭 None yet",
           "autres": "⚪ NEUTRAL OR NOT RECEIVED",
           "pied": ["ℹ️ Counted once, at the exit, before fees",
                    "🟢 Trailing stop hit in profit = a win, not a loss",
                    "⚠️ Past results guarantee nothing"]},
}


def _mots(anglais):
    return MOTS["en" if anglais else "fr"]


def nature(pos, anglais=False):
    w, classe = _mots(anglais), classer(pos)
    motif = pos.get("motif")
    if motif == "stop" and pos.get("suiveur"):
        if classe == "gagnante":
            return w["suiveur+"]
        if classe == "perdante":
            return w["suiveur-"]
        return w["suiveur0"]
    if motif == "tp" and nombre_objectifs(pos) == 0:
        return w["tp_sans_total"]
    if motif in ("tp", "fermeture"):
        return w[motif]
    if classe == "inconnue":
        return w["inconnue"]
    if classe == "neutre":
        return w["neutre"]
    return w["stop"]


def comptee(pos):
    return bool(pos.get("t")) and pos["t"] >= DEPUIS


def _prix(v):
    return f"{v:,.2f}".replace(",", " ").rstrip("0").rstrip(".")


def _pts(v):
    return f"{v:+,.1f} pts".replace(",", " ")


def _resume(liste):
    n = {c: sum(1 for p in liste if classer(p) == c) for c in ("gagnante", "neutre", "perdante")}
    return n, sum(points(p) or 0.0 for p in liste)


def _periodes(now):
    jour = datetime.datetime.fromtimestamp(now, PARIS).replace(hour=0, minute=0, second=0, microsecond=0)
    return (("jour", jour), ("semaine", jour - datetime.timedelta(days=jour.weekday())), ("mois", jour.replace(day=1)))


def _ligne(pos, anglais=False):
    w, pts = _mots(anglais), points(pos)
    heure = datetime.datetime.fromtimestamp(pos["fin"], PARIS).strftime("%d/%m %H:%M")
    n_tp = max(0, min(3, int(pos.get("tp") or 0)))
    motif = pos.get("motif")
    if motif == "tp" and nombre_objectifs(pos) == 0:
        tp = ""      # le motif de sortie est connu, mais aucun niveau n'est conservé pour établir un ratio
    elif motif in ("stop", "tp"):
        total_tp = nombre_objectifs(pos)
        noms_tp = ", ".join(f"TP{k}" for k in range(1, n_tp + 1))
        if anglais:
            tp = f" · after {n_tp}/{total_tp} TPs ({noms_tp})" if n_tp else f" · before any TP (0/{total_tp})"
        else:
            tp = f" · après {n_tp}/{total_tp} TP atteints ({noms_tp})" if n_tp else f" · avant tout TP (0/{total_tp})"
    else:
        tp = f" · TP{n_tp} {w['touche']}" if n_tp else ""
    return (f"{ICONES[pos['m']]} {w[pos['sens']]} {_prix(pos['entry'])}" + (f" → {_prix(pos['sortie'])}" if pts is not None else "")
            + (f"  {_pts(pts)}" if pts is not None else "") + f"\n   {nature(pos, anglais)}{tp} · {heure}")


def _avant(stats, anglais):
    avant = [p for p in stats["fermees"] if not comptee(p)]
    return ["", _mots(anglais)["avant"], _ligne(avant[-1], anglais)] if avant else []


def texte_bilan(stats, now, anglais=False):
    w = _mots(anglais)
    toutes = [p for p in stats["fermees"] if comptee(p)]
    date = datetime.datetime.fromtimestamp(DEPUIS, PARIS)
    lignes = [w["bilan"], f"{w['depuis']} " + (date.strftime("%d %B %Y") if anglais else date.strftime("%d/%m/%Y"))]
    if not toutes:
        lignes.append(w["vide"])
    for marche in MARCHES:
        siennes = [p for p in toutes if p["m"] == marche]
        if not siennes:
            continue
        n, total = _resume(siennes)
        protegees = sum(1 for p in siennes if classer(p) == "gagnante" and p["motif"] == "stop" and p.get("suiveur"))
        reduites = sum(1 for p in siennes if classer(p) == "perdante" and p["motif"] == "stop" and p.get("suiveur"))
        suiveurs = [p for p in siennes if p.get("motif") == "stop" and p.get("suiveur")]
        suiveurs_neutres = sum(1 for p in suiveurs if classer(p) == "neutre")
        initiaux = [p for p in siennes if p.get("motif") == "stop" and not p.get("suiveur")]
        initiaux_gagnants = sum(1 for p in initiaux if classer(p) == "gagnante")
        initiaux_perdants = sum(1 for p in initiaux if classer(p) == "perdante")
        initiaux_neutres = sum(1 for p in initiaux if classer(p) == "neutre")
        inconnues = sum(1 for p in siennes if classer(p) == "inconnue")
        comptes = sum(n.values())
        lignes += [f"{ICONES[marche]} {marche}   {_pts(total)}",
                   f"{w['g']}   {n['gagnante']}" + (f"   ({w['protegees'].format(protegees)})" if protegees else ""),
                   f"{w['n']}   {n['neutre']}",
                   f"{w['p']}   {n['perdante']}" + (f"   ({w['reduites'].format(reduites)})" if reduites else "")]
        if initiaux:
            lignes.append(f"{w['initiaux']}   {len(initiaux)} · {w['initiaux_detail'].format(initiaux_gagnants, initiaux_perdants, initiaux_neutres)}")
        if suiveurs:
            lignes.append(f"{w['suiveurs']}   {len(suiveurs)} · {w['protegees'].format(protegees)} · {w['reduites'].format(reduites)} · {w['suiveur0']} : {suiveurs_neutres}")
        if comptes:
            lignes.append(f"{w['taux']}   {round(100 * n['gagnante'] / comptes)}" + ("%" if anglais else " %") + f"   ({n['gagnante']}/{comptes})")
        lignes.append(w["atteints"] + "   " + " · ".join(f"TP{k} : {sum(1 for p in siennes if p['tp'] >= k)}" for k in (1, 2, 3)))
        if inconnues:
            lignes.append(f"{w['recues']}   {inconnues}")
        for nom, debut in _periodes(now):
            k, tot = _resume([p for p in siennes if p["fin"] >= debut.timestamp()])
            lignes.append(f"• {w[nom]} : ✅ {k['gagnante']} ⚪ {k['neutre']} ❌ {k['perdante']}   {_pts(tot)}")
        lignes.append("")
    if lignes[-1] == "":
        lignes.pop()
    en_cours = [f"{w['cours']} : {ICONES[p['m']]} {p['m']}" for p in stats["ouvertes"].values()]
    if anglais:
        lignes, en_cours = ([l.replace(" : ", ": ") for l in x] for x in (lignes, en_cours))
    return "\n".join(lignes + ([""] + en_cours if en_cours else []) + _avant(stats, anglais) + [TRAIT] + w["pied"])


def texte_liste(stats, gagnantes, now, n=10, anglais=False):
    w = _mots(anglais)
    toutes = [p for p in stats["fermees"] if comptee(p)]
    choix = [p for p in toutes if classer(p) == ("gagnante" if gagnantes else "perdante")][-n:]
    lignes = [w["gagnantes" if gagnantes else "perdantes"], TRAIT] + ([_ligne(p, anglais) for p in reversed(choix)] or [w["aucune"]])
    neutres = [p for p in toutes if classer(p) in ("neutre", "inconnue")][-n:]
    if neutres and not gagnantes:
        lignes += ["", w["autres"]] + [_ligne(p, anglais) for p in reversed(neutres)]
    return "\n".join(lignes + ["", texte_bilan(stats, now, anglais)])


TEXTE_ATTENTE = "📊 Nouvelles statistiques en préparation\nOn repart sur du propre depuis le 24/12/2026."
ANCIENNES = ("journal_trades", "bilan", "bilan_jour", "stats")
ARCHIVE = "archive_stats_avant_20261224"


def migrer(etat):
    """Une seule fois : les statistiques de l'ancien système sont mises de côté (jamais détruites), le nouveau compteur démarre."""
    if isinstance(etat.get("stats_tableau"), dict):
        return False
    etat[ARCHIVE] = {cle: etat.pop(cle) for cle in ANCIENNES if cle in etat}
    etat["stats_tableau"] = reprendre(etat.get("agenda_positions"))
    return True
