#!/usr/bin/env python3
"""ATTENTION : le dépôt est PUBLIC, les journaux Actions sont lisibles par tous. Les textes de messages (VIP) ne s'affichent qu'avec AUDIT_TEXTE_OK=oui.
Audit des messages RÉELLEMENT envoyés par le bot (journal_telegram de state.json). Lecture seule, rien n'est envoyé.
Affiche : volume par conversation, titres les plus répétés (même titre à quelques minutes d'écart) et ce que l'anti-répétition aurait supprimé.
Seuls les messages sortants du bot sont lus (titre tronqué) : jamais les messages des utilisateurs."""
import collections
import os
import datetime
import json
import re
import sys

import align_bot as ab

etat = json.load(open("state.json", encoding="utf-8"))
sortants = [x for x in etat.get("journal_telegram", []) if x.get("direction") == "sortant" and x.get("text") and x.get("type", "sendMessage") != "editMessageText"]
print(f"AUDIT journal={len(etat.get('journal_telegram', []))} sortants={len(sortants)}")
if not sortants:
    sys.exit(0)
ts = [float(x["timestamp"]) for x in sortants if x.get("timestamp")]
print(f"AUDIT période {(max(ts) - min(ts)) / 3600:.1f} h")
chats = {}
for x in sortants:
    chats.setdefault(str(x.get("chat_id")), []).append(x)
fin_journal_ts = max(float(x.get("timestamp", 0) or 0) for x in sortants)
fin_journal_dt = datetime.datetime.fromtimestamp(fin_journal_ts, ab.PARIS)
for i, (cid, lst) in enumerate(sorted(chats.items(), key=lambda z: -len(z[1]))[:6], 1):
    print(f"AUDIT chat#{i} messages={len(lst)}")

def titre(t):
    ligne = next((l for l in t.splitlines() if l.strip()), "")
    return re.sub(r"\s+", " ", ab._NOMBRE_RE.sub("#", ligne)).strip()[:90]

# Le plus grand chat sert d'échantillon : c'est celui qui reçoit tout.
cid, lst = max(chats.items(), key=lambda z: len(z[1]))
lst = sorted(lst, key=lambda x: float(x.get("timestamp", 0)))
principal = list(lst)                                   # plus gros chat (la boucle de routage réutilise « lst »)
exact, memes, parttl = 0, 0, collections.Counter()
etat_sim, supprimes = {}, collections.Counter()
derniere = {}
for x in lst:
    t, texte = float(x.get("timestamp", 0)), x["text"]
    parttl[titre(texte)] += 1
    ex = ab.doublon_message(etat_sim, texte, t)
    if ex:
        supprimes[titre(texte)] += 1
    k = titre(texte)
    if k in derniere and t - derniere[k] <= 3600:
        memes += 1                                      # même titre moins d'1 h après le précédent
    derniere[k] = t
print(f"AUDIT plus gros chat : {len(lst)} messages • même titre <1 h après : {memes} • supprimés par le filet : {sum(supprimes.values())}")
for k, n in parttl.most_common(18):
    print(f"TITRE {n:3d} x (supprimés {supprimes.get(k, 0):3d}) {k}")

# ── Inventaire exhaustif et anonymisé des destinations ──
print("DESTINATIONS (toutes les conversations du journal ; aucun identifiant Telegram affiché)")
choix = etat.get("marches_par_chat", {})
canal_vip = str(etat.get("canal") or "")
canaux_marche = etat.get("canaux_marche") or {}
destinations_marche = {}
for marche, destination in canaux_marche.items():
    if destination:
        destinations_marche.setdefault(str(destination), []).append(str(marche).upper())


def nom_destination(cid, index):
    if cid == canal_vip:
        return "CANAL VIP"
    marches = sorted(destinations_marche.get(str(cid), []))
    if marches:
        return "CANAL MARCHÉ " + "/".join(marches)
    return f"DISCUSSION PRIVÉE #{index}"


hors_choix_total = 0
nasdaq_total = 0
nasdaq_latest = None
hors_choix_latest = None

for i, (cid, messages_chat) in enumerate(sorted(chats.items(), key=lambda z: -len(z[1])), 1):
    brut = choix.get(cid)
    coches = sorted(ab._vers_ensemble(brut)) if brut is not None else None
    par_marche = collections.Counter()
    hors, sans = 0, 0
    titres_hors, titres_sans = collections.Counter(), collections.Counter()
    derniers_hors = {}
    fin_t = max(float(y.get("timestamp", 0) or 0) for y in messages_chat)
    titres = collections.Counter()
    derniere_par_titre = {}
    memoire_dedup = {}
    repetitions_moins_1h = 0
    supprimables = 0

    for item in sorted(messages_chat, key=lambda x: float(x.get("timestamp", 0) or 0)):
        texte = item["text"]
        timestamp = float(item.get("timestamp", 0) or 0)
        nom_titre = titre(texte)
        titres[nom_titre] += 1
        if nom_titre in derniere_par_titre and 0 <= timestamp - derniere_par_titre[nom_titre] <= 3600:
            repetitions_moins_1h += 1
        derniere_par_titre[nom_titre] = timestamp
        if ab.doublon_message(memoire_dedup, texte, timestamp):
            supprimables += 1

        ens = ab.marches_du_message(texte)
        if not ens:
            sans += 1
            titres_sans[nom_titre] += 1
            continue
        for marche in ens:
            par_marche[marche] += 1
        if "NASDAQ" in ens:
            nasdaq_total += 1
            if nasdaq_latest is None or timestamp > nasdaq_latest:
                nasdaq_latest = timestamp
        if coches is not None and not (ens & set(coches)):
            hors += 1
            hors_choix_total += 1
            titres_hors[nom_titre] += 1
            derniers_hors[nom_titre] = max(timestamp, derniers_hors.get(nom_titre, 0))
            if hors_choix_latest is None or timestamp > hors_choix_latest:
                hors_choix_latest = timestamp

    destination = nom_destination(cid, i)
    preference = coches if coches is not None else "non renseigné / tout"
    print(
        f"DESTINATION {destination} messages={len(messages_chat)} "
        f"marchés={dict(par_marche)} préférences={preference} sans_marché={sans} "
        f"HORS_CHOIX={hors} même_titre_<1h={repetitions_moins_1h} "
        f"anti_répétition_simule={supprimables}"
    )
    for nom_titre, nombre in titres.most_common(6):
        print(f"DESTINATION   TITRE {nombre:3d} x {nom_titre}")
    for nom_titre, nombre in titres_hors.most_common(4):
        vu = datetime.datetime.fromtimestamp(derniers_hors[nom_titre], ab.PARIS).strftime("%d/%m %H:%M")
        age_h = max(0.0, (fin_journal_ts - derniers_hors[nom_titre]) / 3600)
        print(f"DESTINATION   HORS_CHOIX {nombre:3d} x dernier={vu} Paris âge={age_h:.1f} h {nom_titre}")
    for nom_titre, nombre in titres_sans.most_common(4):
        print(f"DESTINATION   SANS_MARCHÉ {nombre:3d} x {nom_titre}")

print(f"DESTINATIONS_TOTAL={len(chats)}")
print(f"DESTINATIONS_MESSAGES={sum(len(x) for x in chats.values())}")
print(f"HORS_CHOIX_TOTAL={hors_choix_total}")
print(f"NASDAQ_TAGGED_TOTAL={nasdaq_total}")
print(f"JOURNAL_DERNIER_MESSAGE={fin_journal_dt.strftime('%d/%m/%Y %H:%M')} Paris")
if nasdaq_latest is not None:
    nasdaq_dt = datetime.datetime.fromtimestamp(nasdaq_latest, ab.PARIS)
    nasdaq_age_h = max(0.0, (fin_journal_ts - nasdaq_latest) / 3600)
    print(f"NASDAQ_DERNIER_MESSAGE={nasdaq_dt.strftime('%d/%m/%Y %H:%M')} Paris âge={nasdaq_age_h:.1f} h")
if hors_choix_latest is not None:
    hors_dt = datetime.datetime.fromtimestamp(hors_choix_latest, ab.PARIS)
    hors_age_h = max(0.0, (fin_journal_ts - hors_choix_latest) / 3600)
    print(f"HORS_CHOIX_DERNIER_MESSAGE={hors_dt.strftime('%d/%m/%Y %H:%M')} Paris âge={hors_age_h:.1f} h")

# ── Exemples réels (un par type de titre, messages du bot uniquement) pour relire la forme ──
if "--exemples" in sys.argv and os.environ.get("AUDIT_TEXTE_OK") == "oui":
    vus_t, n = set(), 0
    for x in reversed(principal):
        k = titre(x["text"])
        if k in vus_t or n >= 26:
            continue
        vus_t.add(k); n += 1
        corps = [l for l in re.sub(r"</?[bi]>|</?code>", "", x["text"]).splitlines()]
        print(f"EXEMPLE ── {k}  (x{parttl.get(k, 1)}, {len(corps)} lignes)")
        for l in corps[:14]:
            print("EX|" + l[:130])

# ── Recherche ciblée : python3 audit_messages.py --cherche "baissier|mouvement" [--heures 6] ──
if "--cherche" in sys.argv and os.environ.get("AUDIT_TEXTE_OK") == "oui":
    motif = re.compile(sys.argv[sys.argv.index("--cherche") + 1], re.I)
    h = float(sys.argv[sys.argv.index("--heures") + 1]) if "--heures" in sys.argv else 6.0
    fin_t = max(float(x.get("timestamp", 0)) for x in sortants)
    trouves = [x for x in sortants if motif.search(re.sub(r"<[^>]+>", "", x["text"])) and fin_t - float(x.get("timestamp", 0)) <= h * 3600]
    print(f"CHERCHE {len(trouves)} message(s) sortants correspondant sur les {h:g} dernières heures (dernier message du journal = {datetime.datetime.fromtimestamp(fin_t, ab.PARIS).strftime('%d/%m %H:%M')} Paris)")
    vus_c = set()
    for x in sorted(trouves, key=lambda y: float(y.get("timestamp", 0)))[-14:]:
        corps = re.sub(r"</?[bi]>|</?code>", "", x["text"]).splitlines()
        cle_c = (str(x.get("chat_id")), tuple(corps[:3]))
        if cle_c in vus_c:
            continue
        vus_c.add(cle_c)
        quand = datetime.datetime.fromtimestamp(float(x.get("timestamp", 0)), ab.PARIS).strftime("%d/%m %H:%M")
        print(f"TROUVE {quand} chat#{[k for k in chats].index(str(x.get('chat_id'))) + 1}")
        for l in corps[:9]:
            print("TR|" + l[:140])
