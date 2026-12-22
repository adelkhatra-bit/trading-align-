"""Vérificateur automatique : le bot note ce qu'il annonce, puis va voir ce que le prix a fait.

Adel, 22 déc. 2026 : « à chaque fois qu'il y a un message sur Telegram, tu vérifies ».
Personne ne peut relire chaque message à la main, et moi je ne suis pas là en permanence.
Le bot le fait donc lui-même : il enregistre chaque annonce de direction avec son prix et son heure,
puis, une demi-heure plus tard, il regarde les vraies bougies et dit s'il avait raison.

Au bout de quelques jours on a enfin un chiffre : sur 100 annonces, combien étaient justes.
C'est ce chiffre, et lui seul, qui dira si les points d'entrée valent quelque chose.

Aucun appel réseau, aucune dépendance : ce module se teste seul.
Fail-closed : une annonce qu'on ne sait pas lire n'est pas enregistrée, donc jamais comptée.
"""
import re

JUSTE = "juste"
FAUX = "faux"
NEUTRE = "neutre"
EN_ATTENTE = "en attente"

DELAI_S = 1800.0          # une demi-heure : assez pour qu'un mouvement annoncé se voie
JOURNAL_MAX = 2000        # on garde de quoi juger plusieurs jours, pas l'éternité

# Les mots qui annoncent une direction, du plus précis au plus général.
# L'ordre compte : « PAS DE SHORT » ne doit jamais être lu comme un SHORT.
_NEUTRE = ("PAS DE SHORT", "PAS DE LONG", "ATTENDS", "ATTENDRE", "ATTENTE", "AUCUNE STRATÉGIE",
           "TROP TARD", "PAS ENCORE", "RIEN À FAIRE", "ZONE TOUCHÉE")
_HAUSSE = ("ÇA MONTE", "HAUSSIER", "HAUSSIÈRE", "RETOURNEMENT ↑", "LONG", "SUPPORT ATTEINT")
_BAISSE = ("ÇA BAISSE", "BAISSIER", "BAISSIÈRE", "RETOURNEMENT ↓", "SHORT", "RÉSISTANCE ATTEINTE")

# Un prix, avec ou sans séparateur de milliers : « 3,591.84 », « 3 591,84 », « 3574.43 ».
# Le regard arrière refuse une lettre devant : sinon le « 3 » de « M3 » passerait pour un prix.
_PRIX = re.compile(r"(?<![\w.,])((?:\d{1,3}(?:[\s,]\d{3})+|\d+)(?:[.,]\d{1,2})?)(?![\d])")


def sens_annonce(texte):
    """+1 si le message annonce une hausse, -1 une baisse, 0 s'il dit d'attendre ou qu'on ne sait pas.

    Le neutre est testé en premier : « PAS DE SHORT » ou « attends la zone » n'est pas une annonce."""
    if not isinstance(texte, str) or not texte.strip():
        return 0
    haut = texte.upper()
    tete = haut.split("\n")[0] if "\n" in haut else haut
    for mot in _NEUTRE:
        if mot in tete:
            return 0
    for mot in _HAUSSE:
        if mot in tete:
            return 1
    for mot in _BAISSE:
        if mot in tete:
            return -1
    return 0


def prix_annonce(texte):
    """Le prix cité dans le message, ou None. On prend le premier nombre qui ressemble à un prix."""
    if not isinstance(texte, str):
        return None
    for ligne in texte.split("\n"):
        if "PRIX" not in ligne.upper():
            continue
        for brut in _PRIX.findall(ligne):
            net = brut.replace(" ", "").replace("\u202f", "")
            net = net.replace(",", "") if "." in net else net.replace(",", ".")
            try:
                v = float(net)
            except ValueError:
                continue
            # Un prix de marché n'est jamais un petit entier nu : ça vient d'une unité de temps.
            if v >= 10 or ("." in net):
                return v
    return None


def enregistrer(journal, texte, marche, horodatage):
    """Ajoute l'annonce au journal si elle est exploitable. Renvoie l'entrée ajoutée, ou None.

    Une annonce sans direction claire ou sans prix n'est pas enregistrée : on ne juge que ce qu'on
    peut juger, sinon le score ne veut rien dire."""
    if not isinstance(journal, list):
        return None
    sens = sens_annonce(texte)
    prix = prix_annonce(texte)
    try:
        t = float(horodatage)
    except (TypeError, ValueError):
        return None
    if sens == 0 or prix is None or not marche:
        return None
    entree = {"t": t, "marche": str(marche), "sens": sens, "prix": prix}
    journal.append(entree)
    del journal[:-JOURNAL_MAX]
    return entree


def verifier(entree, bougies, maintenant, delai=DELAI_S, seuil=0.0):
    """Ce que le prix a fait après l'annonce. Renvoie (verdict, variation en points).

    `bougies` : la liste du bot, triée par temps, chaque élément ayant au moins t et c.
    Avant la fin du délai : EN ATTENTE. Un mouvement plus petit que le seuil : NEUTRE."""
    try:
        t0, sens, prix = float(entree["t"]), int(entree["sens"]), float(entree["prix"])
        maintenant = float(maintenant)
    except (TypeError, ValueError, KeyError):
        return (EN_ATTENTE, None)
    if sens not in (1, -1) or maintenant < t0 + delai:
        return (EN_ATTENTE, None)
    apres = None
    for b in bougies or ():
        try:
            # Seulement les bougies DE la fenêtre : une bougie d'avant l'annonce ne prouve rien.
            if t0 <= float(b["t"]) <= t0 + delai:
                apres = float(b["c"])
        except (TypeError, ValueError, KeyError):
            continue
    if apres is None:
        return (EN_ATTENTE, None)
    variation = (apres - prix) * sens
    try:
        seuil = abs(float(seuil))
    except (TypeError, ValueError):
        seuil = 0.0
    if variation > seuil:
        return (JUSTE, variation)
    if variation < -seuil:
        return (FAUX, variation)
    return (NEUTRE, variation)


def bilan(journal, bougies_par_marche, maintenant, delai=DELAI_S, seuil=0.0):
    """Compte les verdicts du journal. Renvoie un dict par marché : justes, faux, neutres, en attente."""
    compte = {}
    for e in journal or ():
        m = str(e.get("marche") or "")
        c = compte.setdefault(m, {JUSTE: 0, FAUX: 0, NEUTRE: 0, EN_ATTENTE: 0, "points": 0.0})
        verdict, variation = verifier(e, (bougies_par_marche or {}).get(m), maintenant, delai, seuil)
        c[verdict] += 1
        if variation is not None:
            c["points"] += variation
    return compte


def rapport(compte):
    """Le bilan en français simple, une ligne par marché. Liste vide si rien n'est encore jugeable."""
    lignes = []
    for marche in sorted(compte or {}):
        c = compte[marche]
        juges = c[JUSTE] + c[FAUX] + c[NEUTRE]
        if juges <= 0:
            continue
        part = round(100.0 * c[JUSTE] / juges)
        lignes.append(f"🎯 {marche} : {c[JUSTE]} justes / {c[FAUX]} fausses / {c[NEUTRE]} sans effet "
                      f"sur {juges} annonces ({part} %) • {c['points']:+.1f} points cumulés")
    return lignes
