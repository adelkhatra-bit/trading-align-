"""Arbitre unique ALIGN : quatre modules parlaient, personne ne tranchait.

Adel, 22 déc. 2026 : « il n'y en a pas un qui donne la même source de vérité ».
Les unités de temps, les zones, Micropulse et la bande live donnaient chacun une direction.
Quand ils se contredisaient, le bandeau finissait sur « AUCUNE STRATÉGIE » et aucune entrée
n'était proposée — pendant que le gold faisait 56 points.

Ce module lit tout et sort UNE seule réponse : un état, une raison en français simple,
et le prix à surveiller. Il ne prouve rien : il dit ce qu'on attend et ce qui bloque.

Il ne fait aucun appel réseau et ne dépend d'aucun autre module : il se teste seul.
Fail-closed : dès qu'une donnée manque ou qu'un doute existe, la réponse est ATTENDRE.
"""

ATTENDRE = "ATTENDRE"
LONG = "LONG"
SHORT = "SHORT"


def _sens(v):
    """Normalise une direction en +1, -1 ou 0. Tout ce qui n'est pas clair vaut 0."""
    try:
        v = int(v)
    except (TypeError, ValueError):
        return 0
    return 1 if v > 0 else -1 if v < 0 else 0


def _fr(v):
    """Un prix écrit à la française : virgule décimale, deux décimales. Comme le reste du bot."""
    return f"{v:.2f}".replace(".", ",")


def _nombre(v):
    """Renvoie un float fini, ou None. Jamais d'exception : une donnée douteuse vaut None."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v and v not in (float("inf"), float("-inf")) else None


def groupe(*valeurs):
    """+1 si toutes les unités du groupe montent, -1 si toutes baissent, 0 sinon.

    Une seule unité neutre ou manquante suffit à rendre le groupe neutre : on ne décide
    jamais sur un groupe à moitié d'accord."""
    sens = [_sens(v) for v in valeurs]
    if not sens or 0 in sens:
        return 0
    return sens[0] if all(s == sens[0] for s in sens) else 0


def mur_devant(prix, sens, risque, zones):
    """La zone la plus proche DEVANT le prix, à moins d'un risque de distance, ou None.

    `zones` est une suite de (bas, haut). Un mur à moins d'un risque veut dire qu'on
    taperait l'obstacle avant d'avoir gagné ce qu'on risque : ça ne vaut pas le coup."""
    prix, risque = _nombre(prix), _nombre(risque)
    if prix is None or risque is None or risque <= 0 or sens not in (1, -1):
        return None
    proche = None
    for z in zones or ():
        try:
            bas, haut = _nombre(z[0]), _nombre(z[1])
        except (TypeError, IndexError):
            continue
        if bas is None or haut is None or bas > haut:
            continue
        bord = bas if sens == 1 else haut          # le bord qu'on rencontre en premier
        avance = (bord - prix) * sens
        if 0 < avance <= risque and (proche is None or avance < proche[0]):
            proche = (avance, bas, haut)
    return None if proche is None else (proche[1], proche[2], proche[0])


def arbitrer(m1=None, m3=None, m5=None, m15=None, h1=None, h4=None, d1=None,
             prix=None, zone_bas=None, zone_haut=None, sens_zone=None,
             risque=None, zones=()):
    """LA décision. Renvoie un dict : etat, titre, raison, declencheur, blocages.

    etat        : ATTENDRE, LONG ou SHORT — rien d'autre.
    titre       : une ligne courte pour la notification.
    raison      : une phrase en français simple, sans jargon.
    declencheur : le prix à surveiller, ou None s'il n'y en a pas.
    blocages    : la liste de ce qui empêche d'entrer, en clair. Vide si rien ne bloque.
    """
    rapides = groupe(m1, m3, m5)
    lentes = groupe(h1, h4, d1)
    prix = _nombre(prix)
    bas, haut = _nombre(zone_bas), _nombre(zone_haut)
    sens_zone = _sens(sens_zone)
    blocages = []

    if prix is None:
        return {"etat": ATTENDRE, "titre": "⏳ ATTENDRE", "declencheur": None, "blocages": [],
                "raison": "Je n'ai pas le prix : je ne décide rien."}

    # 1. Le prix est DANS une zone : on n'entre jamais dedans, on attend qu'il en sorte.
    if bas is not None and haut is not None and bas <= haut and bas <= prix <= haut:
        sortie = bas if sens_zone == -1 else haut if sens_zone == 1 else None
        cote = "sous" if sens_zone == -1 else "au-dessus de" if sens_zone == 1 else None
        return {"etat": ATTENDRE, "titre": "⏳ ATTENDRE",
                "raison": "Le prix est dans la zone. J'attends qu'une bougie 5 min ferme "
                          + (f"{cote} {_fr(sortie)}." if sortie is not None else "en dehors."),
                "declencheur": sortie, "blocages": []}

    # 2. Hors zone : sans unités rapides alignées, il n'y a pas de sens à suivre.
    if rapides == 0:
        return {"etat": ATTENDRE, "titre": "⏳ ATTENDRE",
                "raison": "Les unités 1, 3 et 5 min ne vont pas toutes dans le même sens.",
                "declencheur": None, "blocages": ["unités rapides pas alignées"]}

    sens = rapides

    # 3. La zone du plan propose l'inverse des unités rapides : c'est le défaut signalé le 22 déc.
    if sens_zone in (1, -1) and sens_zone != sens:
        blocages.append("la zone du plan propose l'inverse")

    # 4. Les grandes unités contre les petites : on le dit, sans interdire.
    conflit = lentes in (1, -1) and lentes != sens

    # 5. Un mur trop près devant : pas la place de placer un stop correct.
    mur = mur_devant(prix, sens, risque, zones)
    if mur is not None:
        blocages.append(f"un mur à {_fr(mur[2])} points ({_fr(mur[0])} → {_fr(mur[1])})")

    if blocages:
        verbe = "montent" if sens == 1 else "baissent"
        return {"etat": ATTENDRE, "titre": "⏳ ATTENDRE",
                "raison": f"Les unités 1, 3 et 5 min {verbe}, mais " + " et ".join(blocages) + ".",
                "declencheur": None, "blocages": blocages}

    # 6. Qui d'autre est d'accord ? Les unités rapides toutes seules ne font pas une confluence.
    #    Le graphique applique déjà cette règle : un seul avis n'est jamais annoncé en vert.
    #    Un plan faible n'est PAS une entrée : son état reste ATTENDRE.
    verbe = "montent" if sens == 1 else "baissent"
    if conflit:
        return {"etat": ATTENDRE, "titre": "🟡 PLAN FAIBLE",
                "raison": f"Les unités 1, 3 et 5 min {verbe}, mais les grandes unités vont "
                          "dans l'autre sens. Ce n'est pas une confluence.",
                "declencheur": None, "blocages": ["les grandes unités vont dans l'autre sens"]}
    if lentes == 0 and sens_zone == 0:
        return {"etat": ATTENDRE, "titre": "🟡 PLAN FAIBLE",
                "raison": f"Seules les unités 1, 3 et 5 min {verbe}. Ni les grandes unités ni "
                          "la zone ne disent quoi que ce soit. Ce n'est pas une confluence.",
                "declencheur": None, "blocages": ["seules les unités rapides ont un avis"]}

    # Vert des deux côtés : le rouge ne veut dire « n'entre pas » nulle part ailleurs,
    # il ne doit pas vouloir dire « vends » ici.
    titre = "🟢 LONG à essayer" if sens == 1 else "🟢 SHORT à essayer"
    appuis = []
    if lentes == sens:
        appuis.append("les grandes unités")
    if sens_zone == sens:
        appuis.append("la zone")
    raison = (f"Les unités 1, 3 et 5 min {verbe}, le prix est hors zone et rien ne bloque devant. "
              + " et ".join(appuis).capitalize() + " vont dans le même sens.")
    return {"etat": LONG if sens == 1 else SHORT, "titre": titre, "raison": raison,
            "declencheur": prix, "blocages": []}


def ligne_arbitre(verdict, anglais=False):
    """UNE ligne pour Telegram : l'état, puis la raison. None si le verdict est inexploitable."""
    if not isinstance(verdict, dict) or verdict.get("etat") not in (ATTENDRE, LONG, SHORT):
        return None
    titre, raison = verdict.get("titre") or "", verdict.get("raison") or ""
    if anglais:
        etats = {ATTENDRE: "⏳ WAIT", LONG: "🟢 LONG to try", SHORT: "🔴 SHORT to try"}
        return f"🧭 {etats[verdict['etat']]}"
    return f"🧭 {titre} • {raison}".rstrip(" •")
