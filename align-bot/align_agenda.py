#!/usr/bin/env python3
"""ALIGN — agenda des marchés et protection de la position suivie par ALIGN TABLEAU.

Mission d'Adel, 23 déc. 2026 : connaître les vraies ouvertures (fuseaux, heure d'été, jours fériés,
demi-journées), les annonces économiques, et prévenir quand une position ouverte y est exposée.

Une seule source pour la position : les évènements du TABLEAU (mêmes niveaux que le graphique et que
les bips). Ce module ne calcule aucun niveau, ne déplace aucun stop et n'envoie aucun ordre.
"""
from __future__ import annotations

import datetime as dt
import math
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

OUVERTURES = (   # code, nom, fuseau, heure locale, fériés
    ("tokyo", "Tokyo (Asie)", "Asia/Tokyo", (9, 0), feries_tokyo),
    ("chine", "Chine et Hong Kong (Asie)", "Asia/Shanghai", (9, 30), feries_chine),
    ("londres", "Londres", "Europe/London", (8, 0), feries_uk),
    ("europe", "Europe (Paris, Francfort)", "Europe/Paris", (9, 0), feries_europe),
    ("wall", "Wall Street", "America/New_York", (9, 30), feries_us),
)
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


# ───────────────────────────── position suivie par le TABLEAU ─────────────────────────────

PEREMPTION_S = 72 * 3600


def _barre(evt):
    try:
        return int(str(evt.get("id") or "").split("|")[2])
    except (IndexError, ValueError):
        return 0


def suivre(positions, evt):
    """Met à jour la position d'un marché à partir d'un évènement du TABLEAU. Même niveaux, rien d'inventé."""
    marche, nom, barre = evt["marche"], evt.get("evenement"), _barre(evt)
    fiche = positions.setdefault(marche, {})
    vus = fiche.setdefault("vus", [])
    if evt.get("id") in vus:
        return fiche.get("pos")
    vus.append(evt.get("id"))
    del vus[:-60]
    avant = fiche.get("pos")
    apres = _avancer(fiche, evt, nom, barre)
    # Rattachement decide UNE fois, a la premiere lecture : une sortie efface la position, et si
    # Telegram echoue l'evenement est relu alors que la position n'existe plus.
    lies = fiche.setdefault("lies", {})
    position = apres if nom == "PLAN" else avant or apres      # une nouvelle entree n'est jamais l'ancienne position
    if position:
        lies[str(evt.get("id"))] = position
    for vieux in list(lies)[:-60]:
        del lies[vieux]
    return apres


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


def _avancer(fiche, evt, nom, barre):
    pos = fiche.get("pos")
    recu_s = int(evt.get("recu_ms") or 0) // 1000
    if nom == "PLAN":
        if barre and barre <= int(fiche.get("fin") or 0):
            return pos
        fiche["pos"] = {"sens": evt["sens"], "entry": evt["entry"], "sl": evt["sl"], "stop": evt["sl"], "tp1": evt.get("tp1"),
                        "tp2": evt.get("tp2"), "tp3": evt.get("tp3"), "scenario": evt.get("scenario"), "annoncee": False,
                        "tp": 0, "barre": barre, "maj": recu_s, "contre": False}
        return fiche["pos"]
    if nom == "PLAN_EFFACE":
        fiche["fin"] = max(barre, int(fiche.get("fin") or 0))
        if pos and (not barre or barre >= int(pos.get("barre") or 0)):
            fiche["pos"] = None
        return fiche.get("pos")
    if nom in ("STOP_DEPLACE", "TP1", "TP2", "TP3", "RETOURNEMENT"):
        if pos is None:
            # Position ouverte avant le démarrage du robot : reprise seulement si le TABLEAU redonne l'entrée.
            stop = evt.get("stop_suiveur") if evt.get("stop_suiveur") is not None else evt.get("sl")
            if evt.get("entry") is None or stop is None or (barre and barre <= int(fiche.get("fin") or 0)):
                return None
            pos = fiche["pos"] = {"sens": evt["sens"], "entry": evt["entry"], "sl": evt.get("sl"), "stop": stop,
                                  "scenario": evt.get("scenario"), "annoncee": False,
                                  "tp1": None, "tp": 0, "barre": barre, "maj": recu_s, "contre": False}
        if evt.get("sens") != pos["sens"]:
            return pos
        pos["maj"] = max(recu_s, int(pos.get("maj") or 0))
        if nom == "STOP_DEPLACE":
            d = 1 if pos["sens"] == "LONG" else -1
            if (evt["stop_suiveur"] - pos["stop"]) * d > 0:         # le stop n'avance que dans le sens du gain
                pos["stop"] = evt["stop_suiveur"]
        elif nom == "RETOURNEMENT":
            pos["contre"] = True
        else:
            pos["tp"] = max(int(pos.get("tp") or 0), int(nom[2]))
    return pos


def commentaire(pos, prix):
    """Ce que le commentateur doit dire maintenant : (etape, lignes), ou None. Chaque etape une seule fois.

    Moitie du chemin et 80 % vers le prochain objectif, puis avertissement a 60 % du chemin vers le stop
    d'origine. Un stop deja passe du bon cote de l'entree ne declenche plus d'avertissement."""
    if prix is None or not math.isfinite(prix) or prix <= 0:
        return None
    d, tp = (1 if pos["sens"] == "LONG" else -1), int(pos.get("tp") or 0)
    dits, fin = pos.get("dits") or [], "Estimation : les ordres de sortie viennent du graphique."
    cible = pos.get("tp%d" % (tp + 1)) if tp < 3 else None
    if cible is not None and (cible - pos["entry"]) * d > 0:
        part = (prix - pos["entry"]) * d / ((cible - pos["entry"]) * d)
        for seuil in (0.8, 0.5):
            etape = "tp%d-%d" % (tp + 1, seuil * 100)
            if seuil <= part < 1 and not {etape, "tp%d-80" % (tp + 1)} & set(dits):
                return etape, ["Le prix avance vers TP %d : %s" % (tp + 1, _px(cible)), "≈ %d %% du chemin" % (part * 100), "Rien à faire : le stop reste en place.", fin]
    risque = (pos["entry"] - pos["stop"]) * d
    if risque > 0 and "danger" not in dits and 0.6 <= (pos["entry"] - prix) * d / risque < 1:
        return "danger", ["Le prix revient vers ton stop", "Stop : %s" % _px(pos["stop"]), "Ne déplace pas ton stop.", fin]
    return None


def purger(positions, now, or_ouvert=True):
    """Oublie une position que le TABLEAU ne peut plus suivre (or fermé, ou aucune nouvelle depuis 72 h)."""
    for marche, fiche in positions.items():
        pos = fiche.get("pos")
        if pos and ((marche == "GOLD" and not or_ouvert) or now - int(pos.get("maj") or 0) > PEREMPTION_S):
            fiche["pos"] = None


def securite(pos):
    """(sécurisée, points) : points déjà à l'abri si sécurisée, sinon points encore en risque."""
    d = 1 if pos["sens"] == "LONG" else -1
    acquis = (pos["stop"] - pos["entry"]) * d
    return acquis >= 0, abs(acquis)


# ───────────────────────────── évènements à venir ─────────────────────────────


def ouvertures(now):
    """Ouvertures réelles des prochaines 24 h ; deux marchés à la même minute = un seul évènement."""
    par_heure = {}
    for code, nom, fuseau, (h, m), feries in OUVERTURES:
        tz = ZoneInfo(fuseau)
        base = dt.datetime.fromtimestamp(now, tz).date()
        for jour in (base, base + JOUR):
            if jour.weekday() >= 5 or jour in feries(jour.year):
                continue
            t = int(dt.datetime(jour.year, jour.month, jour.day, h, m, tzinfo=tz).timestamp())
            if 0 < t - now <= 86400:
                par_heure.setdefault(t, []).append((code, nom))
    return [{"id": "ouv:%d:%s" % (t, "+".join(c for c, _ in l)), "t": t, "type": "ouverture",
             "nom": " + ".join(n for _, n in l), "note": next((FIABILITE[c] for c, _ in l if c in FIABILITE), "")}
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
        titre = f"🔔 OUVERTURE {delai}" if e["type"] == "ouverture" else f"📰 ANNONCE ÉCONOMIQUE {delai}"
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
        out.append(("\n".join(lignes), bips, neuves))
    return out


def valider(memoire, cles, now):
    for c in cles:
        memoire[c] = int(now)
    for c in [c for c, t in memoire.items() if now - t > 2 * 86400]:
        memoire.pop(c)
