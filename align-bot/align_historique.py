"""ALIGN — historique complet, jamais effacé : chaque alerte reçue du TABLEAU et chaque position terminée.

Adel, 27 décembre 2026 : « assure-toi de garder un historique de tout, les bougies, les SL, les TP, afin de comprendre le marché ».
Avant : 200 alertes gardées, sans leurs prix. Ici, une ligne JSON par fait, ajoutée à la fin du fichier, jamais réécrite.
Les prix sont ceux d'ALIGN TABLEAU, recopiés tels quels. Le fichier contient les niveaux : il ne doit JAMAIS être publié
(le dépôt est public), il voyage seulement avec la mémoire privée du robot. Les bougies sont dans bougies/ (align_bot.py).
"""
import json
import os
import re

CHEMIN = os.environ.get("ALIGN_HISTORIQUE", "")      # vide = rien n'est écrit (tests) ; le robot le règle dans align-bot.yml
CHAMPS = ("id", "marche", "evenement", "sens", "scenario", "position", "moteur", "entry", "sl", "tp1", "tp2", "tp3", "zone_low", "zone_high",
          "niveau", "stop_suiveur", "jour", "h1", "atr15", "recu_ms")
# Nom dans le texte du graphique -> nom dans l'historique. Lus, jamais recalculés.
_TEXTE = {"entree_visee": r"Entree visee\s+([\d.]+)", "sl_prevu": r"(?:SL|Stop) prevu\s+([\d.]+)", "tp1_prevu": r"TP 1 prevu\s+([\d.]+)",
          "tp2_prevu": r"TP 2 prevu\s+([\d.]+)", "tp3_prevu": r"TP 3 prevu\s+([\d.]+)", "entree_prevue": r"Entree prevue\s+([\d.]+)",
          "valide": r"valide si cloture 1 min \S+(?: de)?\s+([\d.]+)", "prix": r"Prix\s+([\d.]+)", "sortie": r"Sortie\s+(-?[\d.]+)",
          "rsi5": r"RSI\s+5 min ([\d.]+)", "rsi15": r"RSI\s+5 min [\d.]+, 15 min ([\d.]+)"}


def _nombre(texte):
    try:
        return float(str(texte).rstrip("."))
    except ValueError:
        return None


def ligne_alerte(evt, statut, maintenant):
    fiche = {"type": "alerte", "t": int(maintenant), "statut": statut}
    fiche.update({c: evt[c] for c in CHAMPS if evt.get(c) is not None})
    texte = str(evt.get("texte") or "")
    for nom, motif in _TEXTE.items():
        trouve = re.search(motif, texte)
        valeur = _nombre(trouve.group(1)) if trouve else None
        if valeur is not None:
            fiche[nom] = valeur
    fiche["texte"] = texte
    return fiche


def ecrire(fiche, chemin=None):
    """Ajoute une ligne. Ne lève jamais : l'historique ne doit pas empêcher une annonce."""
    chemin = CHEMIN if chemin is None else chemin
    if not chemin:
        return False
    try:
        dossier = os.path.dirname(chemin)
        if dossier:
            os.makedirs(dossier, exist_ok=True)
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(json.dumps(fiche, ensure_ascii=False, separators=(",", ":"), default=str) + "\n")
        return True
    except (OSError, TypeError, ValueError) as ex:
        print("ALIGN_HISTORIQUE_ECHEC", type(ex).__name__, flush=True)
        return False


def noter_alerte(evt, statut, maintenant, chemin=None):
    return ecrire(ligne_alerte(evt, statut, maintenant), chemin)


def noter_positions(stats, maintenant, chemin=None):
    """Chaque position terminée, une seule fois : entrée, sortie, motif, TP touchés, points."""
    neuves = 0
    for pos in (stats or {}).get("fermees") or []:
        if pos.get("archivee"):
            continue
        points = None if pos.get("sortie") is None else round((pos["sortie"] - pos["entry"]) * (1 if pos["sens"] == "LONG" else -1), 2)
        if ecrire(dict({k: v for k, v in pos.items() if k != "archivee"}, type="position", note_le=int(maintenant), points=points), chemin):
            pos["archivee"] = True
            neuves += 1
    return neuves
