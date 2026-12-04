"""Scénario du duo de commentateurs live : Thomas (voix masculine) et Leïla (voix féminine).

Module pur (sans réseau ni Telegram) : il reçoit un état déjà calculé et renvoie
4 répliques FR + EN, dans l'ordre du scénario. Il ne publie rien lui-même.

Règles fixes :
- Aucune entrée n'est annoncée sans signal publié (signal_publie=True).
- Pas de promesse de gain, pas d'appel à l'action financier.
- Thomas reste masculin et Leïla féminine, dans les deux langues.
"""
from __future__ import annotations

PHASES = ("ouverture", "attente", "zone", "entree", "tp", "sl", "cloture")
THOMAS = "thomas"
LEILA = "leila"
MOTS_INTERDITS = ("garanti", "sans risque", "gagnez", "certain", "guaranteed", "risk-free", "lien dans la bio")
_NOMS_UT = {"M1": "1 min", "M5": "5 min", "M15": "15 min", "H1": "1 h", "H4": "4 h", "D1": "daily"}


def _ut_manquantes(etat):
    return ", ".join(_NOMS_UT.get(u, u) for u in etat.get("unites_manquantes", [])) or "aucune"


def _phase_effective(etat):
    """Une phase « entrée » sans signal publié redevient « attente »."""
    phase = etat.get("phase", "attente")
    if phase not in PHASES:
        return "attente"
    if phase in ("entree", "tp", "sl") and not etat.get("signal_publie", False):
        return "attente"
    return phase


def repliques_duo(etat):
    """Renvoie 4 répliques : [{speaker, fr, en}, ...] selon la phase effective."""
    phase = _phase_effective(etat)
    tend = etat.get("tendance_grosse", "mixte")
    tend_fr = {"hausse": "haussière", "baisse": "baissière"}.get(tend, "mixte")
    tend_en = {"hausse": "rising", "baisse": "falling"}.get(tend, "mixed")
    manq_fr, manq_en = _ut_manquantes(etat), (", ".join(_NOMS_UT.get(u, u) for u in etat.get("unites_manquantes", [])) or "none")
    marche = etat.get("marche", "le marché")

    if phase == "ouverture":
        return [
            {"speaker": THOMAS, "fr": f"Bonsoir, on suit {marche}. Les grosses unités sont {tend_fr}.",
             "en": f"Evening, we're following {marche}. The higher timeframes are {tend_en}."},
            {"speaker": LEILA, "fr": "Et à l'échelle de la minute, on regarde le déclencheur.",
             "en": "And at the one-minute level, we're watching the trigger."},
            {"speaker": THOMAS, "fr": "Rien n'est acté tant que le plan n'est pas confirmé.",
             "en": "Nothing is decided until the plan is confirmed."},
            {"speaker": LEILA, "fr": "On attend la confirmation, pas l'impatience.",
             "en": "We wait for confirmation, not impatience."},
        ]
    if phase == "attente":
        return [
            {"speaker": THOMAS, "fr": f"Pourquoi ça bloque ? Il manque encore : {manq_fr}.",
             "en": f"Why is it stalling? Still missing: {manq_en}."},
            {"speaker": LEILA, "fr": "Une unité seule ne suffit pas : il faut qu'elles s'alignent.",
             "en": "One timeframe alone is not enough; they need to line up."},
            {"speaker": THOMAS, "fr": "On reste en observation, sans entrer.",
             "en": "We stay in observation, no entry."},
            {"speaker": LEILA, "fr": "Dès qu'une clôture confirme le sens, on le dit.",
             "en": "As soon as a close confirms the direction, we'll say so."},
        ]
    if phase == "zone":
        bas, haut = etat.get("zone", (None, None))
        zone_fr = f"entre {bas} et {haut}" if bas is not None else "la zone prévue"
        zone_en = f"between {bas} and {haut}" if bas is not None else "the planned zone"
        return [
            {"speaker": THOMAS, "fr": f"Le prix approche {zone_fr}.",
             "en": f"Price is approaching {zone_en}."},
            {"speaker": LEILA, "fr": "On surveille la clôture de la bougie 1 min dans le sens du plan.",
             "en": "We're watching the one-minute close in the plan's direction."},
            {"speaker": THOMAS, "fr": "Toujours pas d'entrée : la zone seule ne suffit pas.",
             "en": "Still no entry: the zone alone is not enough."},
            {"speaker": LEILA, "fr": "Si la clôture confirme, le signal sera publié.",
             "en": "If the close confirms, the signal will be published."},
        ]
    if phase == "entree":
        return [
            {"speaker": THOMAS, "fr": f"Signal publié : entrée {etat.get('entree')}, stop {etat.get('sl')}.",
             "en": f"Signal published: entry {etat.get('entree')}, stop {etat.get('sl')}."},
            {"speaker": LEILA, "fr": f"Objectifs : TP1 {etat.get('tp1')}, TP2 {etat.get('tp2')}.",
             "en": f"Targets: TP1 {etat.get('tp1')}, TP2 {etat.get('tp2')}."},
            {"speaker": THOMAS, "fr": "Le stop reste la limite : on le respecte.",
             "en": "The stop is the limit: we respect it."},
            {"speaker": LEILA, "fr": "Ce n'est pas un conseil financier : chacun décide pour lui.",
             "en": "This is not financial advice: everyone decides for themselves."},
        ]
    if phase == "tp":
        return [
            {"speaker": THOMAS, "fr": f"TP1 atteint à {etat.get('tp1')}. Bien joué au plan.",
             "en": f"TP1 reached at {etat.get('tp1')}. Well played to the plan."},
            {"speaker": LEILA, "fr": "On garde la discipline : le reste du plan se gère au stop.",
             "en": "We keep discipline: the rest of the plan is managed at the stop."},
            {"speaker": THOMAS, "fr": "Pas de précipitation, on suit la suite.",
             "en": "No rush, we follow what comes next."},
            {"speaker": LEILA, "fr": "Rappel : ce n'est pas un conseil financier.",
             "en": "Reminder: this is not financial advice."},
        ]
    if phase == "sl":
        return [
            {"speaker": THOMAS, "fr": f"Stop touché à {etat.get('sl')}. Le plan est clos.",
             "en": f"Stop hit at {etat.get('sl')}. The plan is closed."},
            {"speaker": LEILA, "fr": "C'est le fonctionnement prévu : on analyse, on ne s'acharne pas.",
             "en": "This is the planned behaviour: we analyse, we don't chase."},
            {"speaker": THOMAS, "fr": "On attend un nouveau plan confirmé.",
             "en": "We wait for a new confirmed plan."},
            {"speaker": LEILA, "fr": "Ce n'est pas un conseil financier.",
             "en": "This is not financial advice."},
        ]
    # cloture
    return [
        {"speaker": THOMAS, "fr": "On fait le point : pas de nouveau signal pour l'instant.",
         "en": "Quick wrap-up: no new signal for now."},
        {"speaker": LEILA, "fr": "On reste à l'écoute des unités.",
         "en": "We keep listening to the timeframes."},
        {"speaker": THOMAS, "fr": "Merci de nous suivre.",
         "en": "Thanks for following along."},
        {"speaker": LEILA, "fr": "Ce n'est pas un conseil financier.",
         "en": "This is not financial advice."},
    ]


def verifier_repliques(repliques):
    """Renvoie la liste des problèmes détectés (vide si tout est conforme)."""
    problemes = []
    if len(repliques) != 4:
        problemes.append("il faut exactement 4 répliques")
    for i, r in enumerate(repliques):
        if r.get("speaker") not in (THOMAS, LEILA):
            problemes.append(f"réplique {i}: intervenant inconnu")
        if r.get("speaker") != (THOMAS if i % 2 == 0 else LEILA):
            problemes.append(f"réplique {i}: intervenant non alterné")
        for langue in ("fr", "en"):
            texte = (r.get(langue) or "").lower()
            if not texte:
                problemes.append(f"réplique {i}: {langue} vide")
            for mot in MOTS_INTERDITS:
                if mot in texte:
                    problemes.append(f"réplique {i}: formule interdite « {mot} »")
    return problemes
