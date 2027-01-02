#!/usr/bin/env python3
"""ALIGN — agenda des marchés et protection de la position suivie par ALIGN TABLEAU.

Mission d'Adel, 23 déc. 2026 : connaître les vraies ouvertures (fuseaux, heure d'été, jours fériés,
demi-journées), les annonces économiques, et prévenir quand une position ouverte y est exposée.

Une seule source pour la position : les évènements du TABLEAU (mêmes niveaux que le graphique et que
les bips). Ce module ne calcule aucun niveau, ne déplace aucun stop et n'envoie aucun ordre.
"""
from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
JOUR = dt.timedelta(days=1)

# ───────────────────────────── jours fériés, calculés par règle ─────────────────────────────


def paques(annee):
    """Dimanche de Pâques (calendrier grégorien)."""
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mois, jour = divmod(h + m - 7 * n + 114, 31)
    return dt.date(annee, mois, jour + 1)


def _nieme(annee, mois, jour_semaine, n):
    """n-ième jour de semaine du mois (n = -1 : le dernier)."""
    if n > 0:
        d = dt.date(annee, mois, 1)
        return d + dt.timedelta(days=(jour_semaine - d.weekday()) % 7 + 7 * (n - 1))
    d = dt.date(annee + mois // 12, mois % 12 + 1, 1) - JOUR
    return d - dt.timedelta(days=(d.weekday() - jour_semaine) % 7)


def _observe_us(d):
    return d - JOUR if d.weekday() == 5 else d + JOUR if d.weekday() == 6 else d


def _reporte_uk(jours):
    """Royaume-Uni : un férié du week-end passe au premier jour ouvré libre."""
    out = set()
    for d in jours:
        while d.weekday() >= 5 or d in out:
            d += JOUR
        out.add(d)
    return out


def feries_us(annee):
    nouvel_an = dt.date(annee, 1, 1)
    out = {_nieme(annee, 1, 0, 3), _nieme(annee, 2, 0, 3), paques(annee) - 2 * JOUR, _nieme(annee, 5, 0, -1),
           _observe_us(dt.date(annee, 6, 19)), _observe_us(dt.date(annee, 7, 4)), _nieme(annee, 9, 0, 1),
           _nieme(annee, 11, 3, 4), _observe_us(dt.date(annee, 12, 25))}
    if nouvel_an.weekday() != 5:             # un 1er janvier samedi n'est pas rattrapé par Wall Street
        out.add(_observe_us(nouvel_an))
    return out


def demi_journees_us(annee):
    out = {_nieme(annee, 11, 3, 4) + JOUR}
    for d in (dt.date(annee, 12, 24), dt.date(annee, 7, 3)):
        if d.weekday() < 5 and d not in feries_us(annee):
            out.add(d)
    return out


def feries_uk(annee):
    p = paques(annee)
    return ({p - 2 * JOUR, p + JOUR, _nieme(annee, 5, 0, 1), _nieme(annee, 5, 0, -1), _nieme(annee, 8, 0, -1)}
            | _reporte_uk([dt.date(annee, 1, 1)]) | _reporte_uk([dt.date(annee, 12, 25), dt.date(annee, 12, 26)]))


def feries_europe(annee):
    p = paques(annee)
    return {dt.date(annee, 1, 1), p - 2 * JOUR, p + JOUR, dt.date(annee, 5, 1), dt.date(annee, 12, 25), dt.date(annee, 12, 26)}


def feries_tokyo(annee):
    """Fermetures fixes de fin d'année. Les autres fériés japonais ne sont pas calculés (voir FIABILITE)."""
    return {dt.date(annee, 1, 1), dt.date(annee, 1, 2), dt.date(annee, 1, 3), dt.date(annee, 12, 31)}


def feries_chine(annee):
    return {dt.date(annee, 1, 1), dt.date(annee, 5, 1), dt.date(annee, 10, 1)}


# Tokyo et Chine : fériés mobiles (équinoxes, Nouvel An chinois) non calculés → « horaire habituel ».
FIABILITE = {"tokyo": "horaire habituel", "chine": "horaire habituel"}

_FERIES_SESSION = {"tokyo": feries_tokyo, "londres": feries_uk, "wall": feries_us}


def seance_fermee(code, jour):
    """Vrai si ce marché n'ouvre pas ce jour-là (jour férié connu)."""
    regle = _FERIES_SESSION.get(code)
    if code == "gold":
        return jour in feries_or(jour.year)
    return bool(regle and jour in regle(jour.year))


def fermeture_avancee(code, jour):
    """(heure, minute) locale de fermeture avancée, sinon None."""
    if code == "wall" and jour in demi_journees_us(jour.year):
        return (13, 0)
    if code == "londres" and (jour.month, jour.day) in ((12, 24), (12, 31)) and jour.weekday() < 5:
        return (12, 30)
    if code == "gold":
        return fermeture_or_avancee(jour)
    return None


# ───────────────────────────── or (CME, heure de Chicago) ─────────────────────────────


def feries_or(annee):
    """Jours sans séance d'or : Vendredi saint, Noël, Nouvel An."""
    nouvel_an = dt.date(annee, 1, 1)
    out = {paques(annee) - 2 * JOUR, _observe_us(dt.date(annee, 12, 25))}
    if nouvel_an.weekday() != 5:
        out.add(_observe_us(nouvel_an))
    return out


def fermeture_or_avancee(jour):
    """Fermeture avancée de l'or, d'après les horaires habituels du CME ; None un jour normal."""
    if jour in feries_or(jour.year):
        return None
    if jour in demi_journees_us(jour.year):
        return (12, 45)
    if jour in feries_us(jour.year):
        return (13, 30)
    return None


def or_ferme_exceptionnel(ts):
    """Vrai si l'or est fermé à cet instant à cause d'un jour férié ou d'une demi-journée."""
    ct = dt.datetime.fromtimestamp(ts, ZoneInfo("America/Chicago"))
    seance = ct.date() + JOUR if ct.hour >= 17 else ct.date()      # la séance du soir compte pour le lendemain
    if seance in feries_or(seance.year):
        return True
    avance = fermeture_or_avancee(ct.date())
    return bool(avance and (ct.hour, ct.minute) >= avance and ct.hour < 17)


OUVERTURES = (   # code, nom, fuseau, heure locale, fériés
    ("tokyo", "Tokyo (Asie)", "Asia/Tokyo", (9, 0), feries_tokyo),
    ("chine", "Chine et Hong Kong (Asie)", "Asia/Shanghai", (9, 30), feries_chine),
    ("londres", "Londres", "Europe/London", (8, 0), feries_uk),
    ("europe", "Europe (Paris, Francfort)", "Europe/Paris", (9, 0), feries_europe),
    ("comex", "New York, séance de l'or (COMEX)", "America/New_York", (8, 20), feries_us),
    ("wall", "Wall Street (US)", "America/New_York", (9, 30), feries_us),
    ("gold", "Gold (CME)", "America/Chicago", (17, 0), feries_or),      # réouverture du soir, dimanche compris
)

# ───────────────────────────── position suivie par le TABLEAU ─────────────────────────────

PEREMPTION_S = 72 * 3600


def _barre(evt):
    try:
        return int(str(evt.get("id") or "").split("~")[0].split("|")[2])
    except (IndexError, ValueError):
        return 0


def suivre(positions, evt):
    """Met à jour la position d'un marché à partir d'un évènement du TABLEAU. Même niveaux, rien d'inventé."""
    marche, nom, barre = evt["marche"], evt.get("evenement"), _barre(evt)
    fiche = positions.setdefault(marche, {})
    vus = fiche.setdefault("vus", [])
    if evt.get("id") in vus:
        return fiche.get("pos")
    position = _avancer(fiche, evt, nom, barre)      # la position a laquelle il appartient VRAIMENT, sinon None
    if position is None and nom in SUITES:      # orphelin : isole, relu si son entree arrive apres lui, sans aucun effet d'ici la
        orphelins = fiche.setdefault("orphelins", {})
        if evt.get("id") not in orphelins:
            orphelins[str(evt.get("id"))] = {"nom": nom, "barre": barre, "position": evt.get("position"),
                                             "tickerid": evt.get("tickerid"), "moteur": evt.get("moteur"),
                                             "sens": evt.get("sens"), "entry": evt.get("entry"), "solde": evt.get("solde"),
                                             "recu": int(evt.get("recu_ms") or 0) // 1000}
            print("ALIGN_ORPHELIN marche=%s evenement=%s bougie=%s identite=%s" % (marche, nom, barre, evt.get("position") or evt.get("solde") or "absente"), flush=True)
        for vieux in list(orphelins)[:-60]:
            del orphelins[vieux]
        return None
    (fiche.get("orphelins") or {}).pop(str(evt.get("id")), None)
    vus.append(evt.get("id"))
    del vus[:-400]
    # Rattachement decide UNE fois, a la premiere lecture : une sortie efface la position, et si
    # Telegram echoue l'evenement est relu alors que la position n'existe plus.
    lies = fiche.setdefault("lies", {})
    if position:
        lies[str(evt.get("id"))] = position
    for vieux in list(lies)[:-120]:
        del lies[vieux]
    # Retourne la position réellement rattachée à l'événement. Pour une sortie/TP tardif,
    # il peut s'agir de fiche["derniere"] alors que fiche["pos"] est déjà vide.
    return position if position is not None else (fiche.get("pos") if nom not in SUITES else None)


SILENCE_SUIVI_S = 12 * 60      # en position, le graphique commente toutes les 5 minutes : au-delà, l'alerte qui la suivait n'existe plus
_PRIX_EVT = re.compile(r"(?:BTCUSD|XAUUSD)\s+(?:ACHAT \(long\)\s+|VENTE \(short\)\s+|ACHAT\s+|VENTE\s+)?(\d+(?:\.\d+)?)")
# Clôtures constatées sur les bougies 1 min TradingView, quand l'alerte avait été remplacée avant la sortie : (marché, entrée, SL) → bougie.
SORTIES_CONSTATEES = {("BTC", 47997.76, 47267.70): 1798843320000}      # 1er janvier 2027, 23 h 42 : plus bas 47257, clôture 47258.28


def sortie_manquee(positions, marche, evts, now):
    """La sortie au SL que le graphique n'a jamais envoyée, ou None. Jamais un TP, jamais un prix estimé : le SL connu, franchi en clôture.

    Nuit du 1er au 2 janvier 2027 : alerte BTC remplacée à 23 h 17 pendant un LONG ; son SL, touché à 23 h 42, n'a été annoncé à personne."""
    pos = (positions.get(marche) or {}).get("pos")
    if not pos or pos.get("refusee") or not pos.get("annoncee") or now - int(pos.get("maj") or 0) < SILENCE_SUIVI_S:
        return None
    if any(e.get("evenement") == "PLAN_EFFACE" and int(e.get("recu_ms") or 0) // 1000 > int(pos.get("maj") or 0) for e in evts):
        return None      # la vraie sortie est là : elle seule compte
    d, stop = (1 if pos["sens"] == "LONG" else -1), float(pos["stop"])
    barre = SORTIES_CONSTATEES.get((marche, round(float(pos["entry"]), 2), round(stop, 2)), 0)
    for e in sorted(evts, key=_barre):
        m = _PRIX_EVT.search(str(e.get("texte") or "")) if not barre else None
        if m and _barre(e) // 1000 > int(pos.get("maj") or 0) and (float(m.group(1)) - stop) * d < 0:
            barre = _barre(e)
    if not barre or barre <= int(pos.get("barre") or 0):
        return None
    ecart = (stop - float(pos["entry"])) * d
    symbole = "BTCUSD" if marche == "BTC" else "XAUUSD"
    print("ALIGN_SORTIE_MANQUEE marche=%s bougie=%s" % (marche, barre), flush=True)
    return {"id": "%s|PLAN_EFFACE|%d" % (marche, barre), "marche": marche, "symbole": symbole, "evenement": "PLAN_EFFACE", "recu_ms": int(now * 1000),
            "texte": "🛑 STOP TOUCHE, SORS — %s  %s\nSortie  %.2f\nEcart avec l'entree  %+.2f pts\nℹ️ Annonce en retard : SL touché à %s, heure de Paris." % (
                symbole, "ACHAT (long)" if d == 1 else "VENTE (short)", stop, ecart,
                dt.datetime.fromtimestamp(barre / 1000, PARIS).strftime("%H:%M")),
            "moteur": pos.get("moteur"), "tickerid": pos.get("tickerid"), "position": pos.get("position"), "scenario": pos.get("scenario"),
            "solde": [pos["sens"], float(pos["entry"])], "sl": float(pos["sl"])}


def terminee(positions, evt):
    """Cette entree a-t-elle deja sa sortie (recue avant elle), ou est-elle plus ancienne que ce qui est suivi ?"""
    return str(evt.get("id")) not in ((positions.get(evt.get("marche")) or {}).get("lies") or {})


def position_de(positions, evt):
    """La position reelle a laquelle appartient cet evenement, ou None s'il est orphelin."""
    pos = ((positions.get(evt.get("marche")) or {}).get("lies") or {}).get(str(evt.get("id")))
    return None if not pos or pos.get("refusee") else pos


def marquer(positions, evt, cle):
    """Note « annoncee » ou « refusee » sur la position de cet evenement, y compris apres un
    redemarrage : relue depuis la memoire, la position en cours est alors une copie distincte."""
    fiche = positions.get(evt.get("marche")) or {}
    liee, pos = (fiche.get("lies") or {}).get(str(evt.get("id"))), fiche.get("pos")
    if liee:
        liee[cle] = True
        if pos and (pos["entry"], pos["barre"]) == (liee["entry"], liee["barre"]):
            pos[cle] = True


def stop_depasse(positions, pos, evt, suivants):
    """Pourquoi ce déplacement de SL n'est plus à dire, ou None. Sa position est finie, ou un SL plus avancé de la même position attend déjà.

    Un SL peut patienter cinq minutes avant d'être annoncé : seul le dernier compte, et jamais après la sortie."""
    courante = (positions.get(evt["marche"]) or {}).get("pos")
    if not courante or (courante["entry"], courante["barre"]) != (pos["entry"], pos["barre"]):
        return "position_terminee"
    d = 1 if pos["sens"] == "LONG" else -1
    return "stop_remplace" if any(e.get("evenement") == "STOP_DEPLACE" and e.get("marche") == evt["marche"] and e.get("stop_suiveur") is not None
                                  and (e["stop_suiveur"] - evt["stop_suiveur"]) * d > 0 and _appartient(pos, e, _barre(e)) for e in suivants) else None


SUITES = ("STOP_DEPLACE", "TP1", "TP2", "TP3", "RETOURNEMENT", "OBJECTIF_DEPLACE", "PROGRESSION", "PLAN_EFFACE")


def _meme(pos, sens, entry):
    return sens == pos["sens"] and entry is not None and abs(entry - pos["entry"]) < 0.015      # un centime, arrondi compris


def nombre_objectifs(pos):
    """Nombre d'objectifs réellement présents dans une position, y compris les états antérieurs à tp_total.

    Les versions précédentes n'enregistraient pas tp_total. On recompte donc les niveaux conservés ;
    si aucun niveau n'est disponible, seul un total explicitement stocké peut être utilisé.
    """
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


def _meme_origine(pos, evt):
    """Une position du même marché n'est pas forcément celle du même graphique."""
    attendu = pos.get("tickerid")
    if attendu and evt.get("tickerid") != attendu:
        return False
    return True


def _details_coherents(pos, evt):
    sens = evt.get("sens")
    if sens is not None and sens != pos.get("sens"):
        return False
    entry = evt.get("entry")
    if entry is not None and (abs(float(entry) - float(pos["entry"])) >= 0.015):
        return False
    solde = evt.get("solde")
    if solde and not _meme(pos, *(solde or (None, None))):
        return False
    ev = evt.get("evenement")
    total_tp = nombre_objectifs(pos)
    if ev in ("TP1", "TP2", "TP3"):
        numero = int(ev[2])
        if numero > total_tp:
            return False     # le TABLEAU ne compte jamais une cible absente du PLAN initial
        cle = ev.lower()
        niveau = evt.get(cle)
        reference = pos.get(cle)
        if niveau is not None and reference is not None and abs(float(niveau) - float(reference)) >= 0.015:
            return False
    if ev == "OBJECTIF_DEPLACE":
        if evt.get("tp2") is not None and total_tp < 2:
            return False
        if evt.get("tp3") is not None and total_tp < 3:
            return False
    return True


def _appartient(pos, evt, barre):
    """Cet événement concerne-t-il CETTE position ? Origine, identité et niveaux doivent concorder.

    Les anciennes versions explicitement autorisées peuvent terminer le suivi d'un trade existant ;
    tickerid reste obligatoire dès que l'origine du graphique est connue.
    """
    if not _meme_origine(pos, evt) or not _details_coherents(pos, evt):
        return False
    if evt.get("position") and pos.get("position"):
        return evt["position"] == pos["position"]
    if barre and barre < int(pos.get("barre") or 0):
        return False
    if evt.get("evenement") == "PLAN_EFFACE":
        return _meme(pos, *(evt.get("solde") or (None, None)))
    return _meme(pos, evt.get("sens"), evt.get("entry"))


def _avancer(fiche, evt, nom, barre):
    """Applique l'evenement a SA position et la rend ; None s'il n'en a pas. Seul un PLAN ouvre une position."""
    pos, fin = fiche.get("pos"), int(fiche.get("fin") or 0)
    recu_s = int(evt.get("recu_ms") or 0) // 1000
    if nom == "PLAN":
        if barre and (barre <= fin or (pos and barre <= int(pos.get("barre") or 0))):
            return None      # plus ancienne que ce qui est deja suivi ou termine
        neuve = {"sens": evt["sens"], "entry": evt["entry"], "sl": evt["sl"], "stop": evt["sl"], "tp1": evt.get("tp1"),
                 "tp2": evt.get("tp2"), "tp3": evt.get("tp3"), "scenario": evt.get("scenario"), "annoncee": False,
                 "position": evt.get("position"), "tickerid": evt.get("tickerid"), "moteur": evt.get("moteur"),
                 "tp": 0, "tp_total": sum(evt.get(c) is not None for c in ("tp1", "tp2", "tp3")),
                 "suiveur": False, "barre": barre, "maj": recu_s, "contre": False}
        for o in (fiche.get("orphelins") or {}).values():      # sa sortie est arrivee avant elle
            if o["nom"] == "PLAN_EFFACE" and _appartient(neuve, {"evenement": "PLAN_EFFACE", **o}, o["barre"]):
                fiche["fin"] = max(o["barre"], fin)
                return None
        if pos:
            print("ALIGN_POSITION_REMPLACEE bougie=%s" % barre, flush=True)      # le graphique a confirme une nouvelle entree
        fiche["pos"] = neuve
        return neuve
    derniere = fiche.get("derniere")      # Le webhook TP peut arriver apres la sortie sur la meme bougie.
    # Ce rattrapage n'est legitime que si le graphique a ferme par le TP final :
    # un STOP prioritaire ne peut pas etre suivi d'un TP du meme moteur/position sur cette bougie.
    if (nom in ("TP1", "TP2", "TP3") and not pos and derniere and derniere.get("fin_motif") == "tp"
            and barre == fin and _appartient(derniere, evt, barre)):
        derniere["tp"] = max(int(derniere.get("tp") or 0), int(nom[2]))
        return derniere
    if nom not in SUITES or not pos:
        return None
    if not _appartient(pos, evt, barre):
        if nom == "OBJECTIF_DEPLACE" and not evt.get("position"):      # version -16 : objectifs sans identite, donc jamais appliques
            pos["objectifs_incertains"] = True
        return None
    if nom == "PLAN_EFFACE":
        texte_fin = str(evt.get("texte") or "")
        pos["fin_motif"] = ("tp" if "DERNIER TP ATTEINT" in texte_fin else
                            "stop" if "STOP TOUCHE" in texte_fin else
                            "fermeture" if "FERMETURE TOPSTEP" in texte_fin else "inconnu")
        total_tp = nombre_objectifs(pos)
        pos["tp_total"] = total_tp      # migration en mémoire, quelle que soit la raison de clôture
        if pos["fin_motif"] == "tp":
            pos["tp"] = max(int(pos.get("tp") or 0), total_tp)
        fiche["fin"] = max(barre, fin)
        fiche["pos"], fiche["derniere"] = None, pos
        return pos
    pos["maj"], pos["pause"] = max(recu_s, int(pos.get("maj") or 0)), 0
    if nom == "OBJECTIF_DEPLACE":      # le graphique a repousse ses objectifs
        pos.update({c: evt[c] for c in ("tp2", "tp3") if evt.get(c) is not None})
        pos.pop("objectifs_incertains", None)
    elif nom == "STOP_DEPLACE":
        d = 1 if pos["sens"] == "LONG" else -1
        if (evt["stop_suiveur"] - pos["stop"]) * d > 0:         # le stop n'avance que dans le sens du gain
            pos["stop"] = evt["stop_suiveur"]
            pos["suiveur"] = True
    elif nom == "RETOURNEMENT":
        pos["contre"] = True
    elif nom != "PROGRESSION":
        pos["tp"] = max(int(pos.get("tp") or 0), int(nom[2]))
    return pos


def contexte(pos):
    """Ou en est la position, avec les SEULS niveaux du graphique. Aucun prix courant : le robot n'en recoit pas de
    TradingView entre deux evenements, et n'en utilise donc aucun autre. La progression vient de PROGRESSION."""
    suivant = int(pos.get("tp") or 0) + 1
    total = nombre_objectifs(pos)
    cible = pos.get("tp%d" % suivant) if 0 < suivant <= total and not (suivant > 1 and pos.get("objectifs_incertains")) else None
    lignes = ["🎙 Position : %s  %s  •  Stop : %s" % ("ACHAT" if pos["sens"] == "LONG" else "VENTE", _px(pos["entry"]), _px(pos["stop"]))]
    if cible is not None:
        lignes.append("Prochain objectif : TP %d  %s" % (suivant, _px(cible)))
    elif total > 0 and suivant > total:
        lignes.append("Dernier objectif atteint")
    return lignes


def purger(positions, now, or_ouvert=True):
    """Oublie une position dont le graphique ne donne plus AUCUNE nouvelle depuis 72 h de marche ouvert.

    Une fermeture de seance n'est pas une sortie : la position survit a la nuit, au week-end et aux jours feries. Seul
    PLAN_EFFACE la termine. Le temps ferme ne compte pas dans les 72 h."""
    for marche, fiche in positions.items():
        ferme = marche == "GOLD" and not or_ouvert
        depuis = fiche.pop("ferme_t", None)
        if ferme:
            fiche["ferme_t"] = now
        pos = fiche.get("pos")
        if not pos:
            continue
        if depuis is not None:
            pos["pause"] = int(pos.get("pause") or 0) + max(0, int(now - max(depuis, int(pos.get("maj") or 0))))
        if not ferme and now - int(pos.get("maj") or 0) - int(pos.get("pause") or 0) > PEREMPTION_S:
            print("ALIGN_POSITION_SANS_NOUVELLES marche=%s" % marche, flush=True)
            fiche["pos"] = None


def securite(pos):
    """(sécurisée, points) : points déjà à l'abri si sécurisée, sinon points encore en risque."""
    d = 1 if pos["sens"] == "LONG" else -1
    acquis = (pos["stop"] - pos["entry"]) * d
    return acquis >= 0, abs(acquis)


# ───────────────────────────── évènements à venir ─────────────────────────────


OUVERT_MAX_S = 600


def ouvertures(now):
    """Ouvertures réelles des prochaines 24 h ; deux marchés à la même minute = un seul évènement."""
    par_heure = {}
    for code, nom, fuseau, (h, m), feries in OUVERTURES:
        tz = ZoneInfo(fuseau)
        base = dt.datetime.fromtimestamp(now, tz).date()
        for jour in (base - JOUR, base, base + JOUR):
            seance = jour + JOUR if code == "gold" else jour      # l'or rouvre le soir, pour la séance du lendemain
            if seance.weekday() >= 5 or seance in feries(seance.year):
                continue
            t = int(dt.datetime(jour.year, jour.month, jour.day, h, m, tzinfo=tz).timestamp())
            if -OUVERT_MAX_S <= t - now <= 86400:      # gardé un peu après l'heure : le message « ouvert » survit à un redémarrage
                par_heure.setdefault(t, []).append((code, nom))
    return [{"id": "ouv:%d:%s" % (t, "+".join(c for c, _ in l)), "t": t, "type": "ouverture",
             "nom": " + ".join(n for _, n in l), "codes": [c for c, _ in l], "note": next((FIABILITE[c] for c, _ in l if c in FIABILITE), "")}
            for t, l in sorted(par_heure.items())]


def annonces(evenements, now):
    """Annonces USD High / Medium à venir ; plusieurs à la même minute = un seul évènement."""
    par_heure = {}
    for e in evenements or []:
        t = int(e.get("t") or 0)
        if e.get("impact") in ("High", "Medium") and 0 < t - now <= 86400:
            par_heure.setdefault(t, []).append(e)
    return [{"id": "eco:%d" % t, "t": t, "type": "annonce", "nom": " + ".join(dict.fromkeys(str(e.get("titre")) for e in l)),
             "forte": any(e.get("impact") == "High" for e in l), "note": ""} for t, l in sorted(par_heure.items())]


def palier(evenement, now):
    reste = evenement["t"] - now
    if evenement["type"] == "ouverture":      # Adel, 28 décembre : « 10 minutes avant, et quand les ouvertures sont ouvertes »
        return 10 if 0 < reste <= 600 else 0 if -OUVERT_MAX_S <= reste <= 0 else None
    if 0 < reste <= 300:
        return 5
    if 300 < reste <= 900:
        return 15
    if evenement["type"] == "annonce" and evenement.get("forte") and 2700 < reste <= 3600:
        return 60
    return None


# ───────────────────────────── messages ─────────────────────────────

ICONES = {"GOLD": "🥇", "BTC": "🟠"}


def _px(x):
    return ("%.2f" % x).rstrip("0").rstrip(".")


def heure(t):
    return dt.datetime.fromtimestamp(t, PARIS).strftime("%H:%M")


def ligne_position(marche, pos):
    ok, pts = securite(pos)
    sens = "ACHAT" if pos["sens"] == "LONG" else "VENTE"
    lignes = [f"{ICONES.get(marche, '')} {marche} {sens} — " + ("🟢 SÉCURISÉE" if ok else "🔴 NON SÉCURISÉE"),
              f"Entrée {_px(pos['entry'])} • stop {_px(pos['stop'])}",
              (f"🔒 {_px(pts)} points déjà à l'abri" if ok else f"⚠️ {_px(pts)} points encore en risque")
              + (f" • TP {pos['tp']} atteint" if pos.get("tp") else " • TP 1 pas encore atteint")]
    if pos.get("contre"):
        lignes.append("🔄 Un retournement contre la position a déjà été signalé")
    return lignes


def textes_publics(e, p, delai):
    """(marchés, français, anglais) d'une ouverture pour les chaînes et les abonnés. Aucun niveau, aucune position."""
    or_seul = set(e.get("codes") or ()) <= {"gold", "comex"} and bool(e.get("codes"))
    mk = ("GOLD",) if or_seul else ("BTC", "GOLD")
    noms, h = "Gold" if or_seul else "BTC et Gold", heure(e["t"])
    note = f" ({e['note']})" if e.get("note") else ""
    fr = ["🟢 MARCHÉ OUVERT" if p == 0 else f"🔔 OUVERTURE {delai}", f"{e['nom']} — {h}, heure de Paris{note}",
          f"💥 {noms} {'peut' if or_seul else 'peuvent'} bouger fort", "🛡 Pas d'entrée précipitée : attends le message d'entrée."]
    en = ["🟢 MARKET OPEN" if p == 0 else "🔔 OPENING " + delai.replace("DANS", "IN"),
          f"{e['nom'].replace('Londres', 'London')} — {h}, Paris time" + (" (usual hours)" if note else ""),
          f"💥 {noms.replace(' et ', ' and ')} can move fast", "🛡 No rushed entry: wait for the entry message."]
    return mk, "\n".join(fr), "\n".join(en)


def alertes(memoire, positions, evenements, now):
    """[(texte, bips)] à envoyer maintenant. Ne marque rien : appeler `valider` après livraison."""
    ouvertes = {m: f["pos"] for m, f in positions.items() if f.get("pos")}
    out = []
    for e in evenements:
        p = palier(e, now)
        if p is None:
            continue
        cles = ["%s:%d:%s:%s" % (e["id"], p, m, pos.get("barre")) for m, pos in sorted(ouvertes.items())]
        if e["type"] == "ouverture":
            cles.append("%s:%d" % (e["id"], p))
        neuves = [c for c in cles if c not in memoire]
        if not neuves:
            continue
        mn = max(1, round((e["t"] - now) / 60))
        delai = f"DANS {mn} MIN" if mn < 55 else "DANS 1 H"
        titre = f"📰 ANNONCE ÉCONOMIQUE {delai}" if e["type"] != "ouverture" else "🟢 MARCHÉ OUVERT" if p == 0 else f"🔔 OUVERTURE {delai}"
        lignes = [titre, f"{e['nom']} — {heure(e['t'])}, heure de Paris" + (f" ({e['note']})" if e.get("note") else "")]
        exposees = [m for m, pos in sorted(ouvertes.items()) if not securite(pos)[0]]
        for m, pos in sorted(ouvertes.items()):
            lignes += [""] + ligne_position(m, pos)
        if exposees:
            lignes += ["", "👉 Vérifie ton stop maintenant. Le système ne le déplace pas pour toi."]
        elif ouvertes:
            lignes += ["", "👉 Ton stop protège déjà l'entrée. Un saut de prix reste possible."]
        else:
            lignes += ["", "📍 Aucune position suivie. Pas d'entrée précipitée."]
        bips = [f"🚨 {m} NON SÉCURISÉ — {e['nom']} à {heure(e['t'])}" for m in exposees] * 2
        public = textes_publics(e, p, delai) if e["type"] == "ouverture" and "%s:%d" % (e["id"], p) in neuves else None
        out.append(("\n".join(lignes), bips, neuves, public))
    return out


def valider(memoire, cles, now):
    for c in cles:
        memoire[c] = int(now)
    for c in [c for c, t in memoire.items() if now - t > 2 * 86400]:
        memoire.pop(c)
