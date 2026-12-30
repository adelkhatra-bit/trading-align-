"""ALIGN — historique complet, jamais effacé : chaque alerte reçue du TABLEAU et chaque position terminée.

Adel, 27 décembre 2026 : « assure-toi de garder un historique de tout, les bougies, les SL, les TP, afin de comprendre le marché ».
Avant : 200 alertes gardées, sans leurs prix. Ici, une ligne JSON par fait, ajoutée à la fin du fichier, jamais réécrite.
Les prix sont ceux d'ALIGN TABLEAU, recopiés tels quels. Le fichier contient les niveaux : il ne doit JAMAIS être publié
(le dépôt est public), il voyage seulement avec la mémoire privée du robot. Les bougies sont dans bougies/ (align_bot.py).

Copie durable : la mémoire du robot peut être effacée par GitHub. À chaque arrêt, « copier » envoie tout au coffre privé du
relais Cloudflare (ajout seul, un renvoi ne crée pas de doublon) ; au démarrage, « restaurer » le relit si la mémoire est vide.
"""
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request

CHEMIN = os.environ.get("ALIGN_HISTORIQUE", "")      # vide = rien n'est écrit (tests) ; le robot le règle dans align-bot.yml
CHAMPS = ("id", "marche", "evenement", "sens", "ob", "scenario", "position", "tickerid", "moteur", "entry", "sl", "tp1", "tp2", "tp3", "zone_low", "zone_high",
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


# ───────────────────────────── copie durable ─────────────────────────────
LOT_LIGNES, LOT_CARACTERES = 50, 400_000


def cle_ligne(ligne):
    """Heure puis empreinte du contenu : même ligne, même clé."""
    try:
        fiche = json.loads(ligne)
        t = int(fiche.get("t") if fiche.get("type") == "alerte" else fiche.get("note_le") or 0)
    except (ValueError, TypeError, AttributeError):
        return None
    return f"h:{t:012d}-{hashlib.sha256(ligne.encode()).hexdigest()[:20]}"


def lignes_historique(chemin):
    if not chemin or not os.path.exists(chemin):
        return []
    with open(chemin, encoding="utf-8") as f:
        brutes = [x.rstrip("\n") for x in f if x.strip()]
    return [{"cle": c, "ligne": x} for x in brutes for c in [cle_ligne(x)] if c]


def lignes_bougies(dossier, maintenant):
    """Une fiche par marché, unité et journée UTC TERMINÉE : le coffre ne remplace jamais une fiche."""
    aujourdhui = datetime.datetime.fromtimestamp(maintenant, datetime.timezone.utc).strftime("%Y-%m-%d")
    fiches = []
    for chemin in sorted(glob.glob(os.path.join(dossier, "*.jsonl"))):
        jours = {}
        with open(chemin, encoding="utf-8") as f:
            for x in f:
                try:
                    b = json.loads(x)
                    jour = datetime.datetime.fromtimestamp(int(b[0]), datetime.timezone.utc).strftime("%Y-%m-%d")
                except (ValueError, TypeError, IndexError, KeyError, OverflowError, OSError):
                    continue
                if jour < aujourdhui:
                    jours.setdefault(jour, []).append(b)
        nom = os.path.basename(chemin)[:-len(".jsonl")]
        fiches += [{"cle": f"b:{nom}-{j}", "ligne": json.dumps(v, separators=(",", ":"))} for j, v in sorted(jours.items())]
    return fiches


def lots(fiches):
    lot, taille = [], 0
    for f in fiches:
        if lot and (len(lot) >= LOT_LIGNES or taille + len(f["ligne"]) > LOT_CARACTERES):
            yield lot
            lot, taille = [], 0
        lot.append(f)
        taille += len(f["ligne"])
    if lot:
        yield lot


def _appel(url, jeton, corps=None):
    from align_tv_mailbox_feeder import USER_AGENT
    req = urllib.request.Request(url, data=None if corps is None else json.dumps(corps).encode(),
                                 headers={"Authorization": "Bearer " + jeton, "User-Agent": USER_AGENT, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def _envoyees(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return set(f.read().split())
    except OSError:
        return set()


def copier(base, jeton, chemin, dossier_bougies, maintenant, appel=_appel):
    """Envoie ce qui ne l'a pas encore été. (fiches confirmées, total au coffre). Une panne laisse tout à renvoyer."""
    memoire = os.path.join(os.path.dirname(chemin) or ".", "envoyees.txt")
    deja, faites, total = _envoyees(memoire), 0, None
    for lot in lots([f for f in lignes_historique(chemin) + lignes_bougies(dossier_bougies, maintenant) if f["cle"] not in deja]):
        rep = appel(base + "/historique", jeton, {"lignes": lot})
        if not rep.get("ok"):
            raise RuntimeError("coffre refuse")
        total = rep.get("total")
        os.makedirs(os.path.dirname(memoire), exist_ok=True)
        with open(memoire, "a", encoding="utf-8") as f:      # noté seulement après confirmation du coffre
            f.write("".join(x["cle"] + "\n" for x in lot))
        faites += len(lot)
    return faites, total


def restaurer(base, jeton, chemin, appel=_appel):
    """Relit alertes et positions depuis le coffre, seulement si le robot n'a plus rien."""
    if os.path.exists(chemin):
        return 0
    lignes, apres = [], ""
    while True:
        page = appel(base + "/historique?limite=100&apres=" + urllib.parse.quote(apres), jeton).get("lignes") or []
        lignes += [x["ligne"] for x in page]
        if len(page) < 100:
            break
        apres = page[-1]["cle"]
    if lignes:
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
    return len(lignes)


def main(argv):
    """copier | restaurer. Une panne du coffre doit avoir un code de sortie non nul."""
    import time
    import align_tv_mailbox_feeder as relais
    base = (os.environ.get("ALIGN_TV_MAILBOX_URL") or relais.DEFAULT_MAILBOX_URL).rstrip("/")
    action = argv[1] if len(argv) > 1 else ""
    if action not in ("copier", "restaurer"):
        print("ALIGN_COFFRE_ECHEC action_inconnue", flush=True)
        return 2
    if not CHEMIN:
        print("ALIGN_COFFRE_ECHEC chemin_absent", action, flush=True)
        return 2
    # Le cache local est déjà le premier niveau de secours : ne pas exiger un appel réseau
    # si le fichier historique existe et que la restauration est donc inutile.
    if action == "restaurer" and os.path.exists(CHEMIN):
        print("ALIGN_COFFRE_RESTAURE lignes=0 source=cache_local", flush=True)
        return 0
    jeton = relais.jeton_lecture()
    if not jeton:
        print("ALIGN_COFFRE_ECHEC jeton_absent", action, flush=True)
        return 2
    try:
        if action == "copier":
            print("ALIGN_COFFRE_COPIE fiches=%s total=%s" % copier(base, jeton, CHEMIN, os.environ.get("ALIGN_BOUGIES_DIR", "bougies"), time.time()))
        else:
            print("ALIGN_COFFRE_RESTAURE lignes=%s source=coffre" % restaurer(base, jeton, CHEMIN))
    except Exception as ex:      # le caller doit recevoir un code non nul : rien n'est marqué comme copié
        print("ALIGN_COFFRE_ECHEC", action, type(ex).__name__, flush=True)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
