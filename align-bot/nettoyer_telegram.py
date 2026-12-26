#!/usr/bin/env python3
"""Nettoyage des canaux ALIGN, lancé à la main (demande d'Adel, 26 déc. 2026).

Efface les messages 1..MAX d'un canal, sauf ceux à garder (épinglés). Définitif. Sans « effacer », le script ne fait
que vérifier les droits. Les destinations viennent de la mémoire du robot : aucun identifiant n'est écrit ni affiché."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

NOMS = ("BTC", "GOLD", "VIP", "RESULTATS")


def destinations(etat):
    marches = etat.get("canaux_marche") or {}
    return {"BTC": marches.get("BTC"), "GOLD": marches.get("GOLD"), "VIP": etat.get("canal"), "RESULTATS": etat.get("canal_preuves")}


def lire_plan(texte):
    """« BTC:11900:5,8;GOLD:5230:3 » → {nom: (max, {ids à garder})}. Toute ligne douteuse arrête tout."""
    plan = {}
    for bloc in filter(None, (b.strip() for b in texte.split(";"))):
        nom, maxi, garder = (bloc.split(":") + ["", ""])[:3]
        if nom not in NOMS or nom in plan or not maxi.isdecimal() or not 0 < int(maxi) <= 200_000:
            raise ValueError("plan de nettoyage invalide")
        plan[nom] = (int(maxi), {int(x) for x in garder.split(",") if x})
    if not plan:
        raise ValueError("plan de nettoyage vide")
    return plan


def lots(maxi, garder, taille=100):
    ids = [i for i in range(1, maxi + 1) if i not in garder]
    return [ids[k:k + taille] for k in range(0, len(ids), taille)]


def appeler(jeton, methode, essais=6, **params):
    req = urllib.request.Request(f"https://api.telegram.org/bot{jeton}/{methode}", data=json.dumps(params).encode(),
                                 headers={"Content-Type": "application/json"})
    for _ in range(essais):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as ex:
            corps = json.loads(ex.read() or b"{}")
            if ex.code == 429:
                time.sleep(int((corps.get("parameters") or {}).get("retry_after") or 5) + 1)
                continue
            return {"ok": False, "description": str(corps.get("description") or ex.code)[:120]}
        except (urllib.error.URLError, TimeoutError):
            time.sleep(3)
    return {"ok": False, "description": "sans reponse"}


def nettoyer(etat, plan, effacer, appel, pause=time.sleep):
    echecs = 0
    moi = (appel("getMe").get("result") or {}).get("id")
    dest = destinations(etat)
    for nom, (maxi, garder) in plan.items():
        cid = dest.get(nom)
        if not cid:
            print(f"{nom} : canal absent de la memoire"); echecs += 1; continue
        droits = appel("getChatMember", chat_id=cid, user_id=moi).get("result") or {}
        epingle = (((appel("getChat", chat_id=cid).get("result") or {}).get("pinned_message")) or {}).get("message_id")
        if epingle:
            garder = garder | {int(epingle)}
        print(f"{nom} : role={droits.get('status')} peut_effacer={droits.get('can_delete_messages')} max={maxi} gardes={len(garder)}", flush=True)
        if not effacer:
            continue
        if droits.get("status") != "administrator" or droits.get("can_delete_messages") is not True:
            print(f"{nom} : droit d'effacer absent, rien n'est tente"); echecs += 1; continue
        bons, refus = 0, {}
        for lot in lots(maxi, garder):
            r = appel("deleteMessages", chat_id=cid, message_ids=lot)
            if r.get("ok"):
                bons += 1
            else:
                refus[r.get("description")] = refus.get(r.get("description"), 0) + 1
            pause(0.4)
        print(f"{nom} : lots acceptes={bons} refus={refus or 0}", flush=True)
        echecs += bool(refus)
    return echecs


if __name__ == "__main__":
    with open(os.environ.get("STATE_FILE", "state.json"), encoding="utf-8") as f:
        memoire = json.load(f)
    jeton_ = os.environ["TELEGRAM_TOKEN"]
    sys.exit(1 if nettoyer(memoire, lire_plan(os.environ["PLAN"]), os.environ.get("EFFACER") == "effacer",
                           lambda m, **p: appeler(jeton_, m, **p)) else 0)
