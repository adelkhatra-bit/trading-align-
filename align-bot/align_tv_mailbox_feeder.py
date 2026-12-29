#!/usr/bin/env python3
"""ALIGN — relais boîte aux lettres Cloudflare → bridge Python local.

La boîte aux lettres Worker transporte plusieurs boîtes séparées. En mode canonique,
le relais ne transmet que les événements ALIGN_TABLEAU vers TableauStore ; les relais
MTF V25 et Micropulse sont désactivés. Le prix et les niveaux ne sont jamais recalculés.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import sys
import tempfile
import time
import urllib.request

import align_tv_bridge as bridge  # même horloge et même conversion d'horodatage que le bridge
import align_zones_stops

SYMBOLS = ("BTCUSD", "XAUUSD")
# Au-delà de ce délai, le bridge refuserait le message (stale_or_future_snapshot) : on ne le renvoie pas.
MAX_RELAY_AGE_MS = bridge.ACTIVE_MAX_AGE_MS
DEFAULT_MAILBOX_URL = "https://align-tv-mailbox.adel-khatra.workers.dev"
_LABEL_LECTURE = b"align-tv-mailbox-read-v1"


def jeton_lecture(env=None):
    """Jeton de lecture de la boîte aux lettres.

    Priorité au secret ALIGN_TV_MAILBOX_TOKEN ; sinon il est DÉRIVÉ (HMAC-SHA256) du secret
    CLOUDFLARE_API_TOKEN, exactement comme le fait le workflow qui le pose dans le Worker.
    Personne n'a donc à copier ce jeton ; il n'est jamais affiché.
    """
    env = os.environ if env is None else env
    direct = str(env.get("ALIGN_TV_MAILBOX_TOKEN") or "").strip()
    if direct:
        return direct
    racine = str(env.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if not racine:
        return ""
    return hmac.new(racine.encode(), _LABEL_LECTURE, hashlib.sha256).hexdigest()


def fetch_mailbox_with_retry(fetch_mailbox, symbol, attempts=3, delay=0.5, sleeper=time.sleep):
    """Retry bounded transient mailbox transport/HTTP failures; never retry auth/4xx."""
    attempts = max(1, int(attempts))
    last_error = None
    for attempt in range(attempts):
        try:
            result = fetch_mailbox(symbol)
            status = result.get("_http_status", 200) if isinstance(result, dict) else None
            if status == 429 or (isinstance(status, int) and 500 <= status <= 599):
                last_error = RuntimeError("mailbox transient HTTP " + str(status))
                if attempt + 1 < attempts:
                    sleeper(max(0.0, float(delay)))
                    continue
            return result
        except Exception as exc:
            last_error = exc
            if attempt + 1 < attempts:
                sleeper(max(0.0, float(delay)))
    if last_error is not None and isinstance(last_error, Exception):
        raise last_error
    return {}

def payloads_a_relayer(box):
    """Messages d'une boîte : un par timeframe (forme actuelle) ou le seul « payload » (forme ancienne)."""
    if not isinstance(box, dict) or not box.get("ok"):
        return []
    multiples = box.get("payloads")
    if isinstance(multiples, list):
        return [p for p in multiples if isinstance(p, dict)]
    unique = box.get("payload")
    return [unique] if isinstance(unique, dict) else []


def _relayer_un(payload, ingest, now_ms):
    """Transmet UN message au bridge et retourne son statut. Jamais de donnée inventée."""
    # Message déjà trop vieux pour le bridge : il serait refusé à chaque cycle. Non relayé, sans fausse alerte.
    horodatage = bridge._epoch_ms(payload.get("timestamp"))
    if horodatage is not None and now_ms - horodatage > MAX_RELAY_AGE_MS:
        return "stale_skipped"
    try:
        status, body = ingest(payload)
    except Exception as exc:  # bridge local momentanément indisponible : on réessaiera au cycle suivant
        return "ingest_error:" + type(exc).__name__
    if status == 200:
        return "ok"
    error = str(body.get("error", status))
    # Expose only the rejected timeframe (never the payload) for MTF diagnosis.
    missing_tf = str(body.get("timeframe") or "").strip().upper()
    detail = f":tf={missing_tf}" if error == "missing_mtf_timeframe" and missing_tf.isalnum() and len(missing_tf) <= 8 else ""
    return "rejected:" + error + detail


def _statut_marche(statuts):
    """Statut d'un marché = son pire message : un rejet ou une panne n'est jamais masqué par un « ok » voisin."""
    if not statuts:
        return "empty"
    for statut in statuts:
        if statut.startswith(("ingest_error:", "rejected:")):
            return statut
    return "ok" if "ok" in statuts else "stale_skipped"


def relay_once(fetch_mailbox, ingest, symbols=SYMBOLS, now_ms=None):
    """Transmet, pour chaque marché, le dernier message de CHAQUE timeframe. Retourne {symbole: statut}."""
    now = int(now_ms if now_ms is not None else time.time() * 1000)
    results = {}
    for symbol in symbols:
        try:
            box = fetch_mailbox_with_retry(fetch_mailbox, symbol)
        except Exception as exc:  # réseau : on le signale, on ne fabrique rien
            results[symbol] = "mailbox_error:" + type(exc).__name__
            continue
        http_status = box.get("_http_status", 200) if isinstance(box, dict) else None
        if http_status != 200:
            # 401 (mauvais jeton), 5xx… : on le dit, on ne le confond pas avec « vide ».
            results[symbol] = "mailbox_http_" + str(http_status)
            continue
        plans = []
        for p in payloads_a_relayer(box):
            if p.get("timeframe") == "ZONES":        # zones du graphique : pour le bot, jamais pour le bridge
                try:
                    align_zones_stops.enregistrer_graphique(p)
                except OSError as exc:
                    print("ALIGN_ZONES_GRAPHIQUE_NON_RANGEES error=" + type(exc).__name__, flush=True)
            else:
                plans.append(p)
        results[symbol] = _statut_marche([_relayer_un(p, ingest, now) for p in plans])
    return results


def relay_micropulse_once(fetch_micro, ingest, symbols=SYMBOLS):
    """Relaie les événements MICROPULSE_SIMPLE (source séparée du plan ALIGN) vers la boîte locale du bridge.

    N'influence JAMAIS le relais ALIGN ni son verdict : une panne Micropulse ne marque pas le relais en échec.
    Le bridge dédoublonne (même id = ignoré), donc renvoyer un événement encore frais à chaque cycle est sans effet.
    Retourne {symbole: statut}.
    """
    results = {}
    for symbol in symbols:
        try:
            box = fetch_micro(symbol)
        except Exception as exc:
            results[symbol] = "mailbox_error:" + type(exc).__name__
            continue
        if not isinstance(box, dict) or box.get("_http_status", 200) != 200 or not box.get("ok"):
            results[symbol] = "mailbox_http_" + str((box or {}).get("_http_status")) if isinstance(box, dict) else "invalid"
            continue
        statuts = []
        for item in box.get("events") or []:
            payload = item.get("payload") if isinstance(item, dict) else None
            if not isinstance(payload, dict):
                continue
            message = dict(payload)
            message["_received_ms"] = item.get("receivedAt")
            try:
                status, body = ingest(message)
            except Exception as exc:
                statuts.append("ingest_error:" + type(exc).__name__)
                continue
            statuts.append("ok" if status == 200 else "rejected:" + str((body or {}).get("error", status)))
        results[symbol] = "empty" if not statuts else next((x for x in statuts if x != "ok"), "ok")
    return results


# « empty » = boîte vide ; « stale_skipped » = messages trop anciens pour le bridge. Ni l'un ni l'autre n'est une panne du relais.
STATUTS_SANS_PANNE = ("ok", "empty", "stale_skipped")


def relay_failed(results):
    """Vrai si un marché a échoué (réseau, HTTP, bridge, rejet)."""
    return any(v not in STATUTS_SANS_PANNE for v in results.values())


# Cloudflare refuse l'agent par défaut « Python-urllib » (HTTP 403) : on s'identifie clairement.
USER_AGENT = "ALIGN-relais/1.0 (+github.com/adelkhatra-bit/trading-align-)"


def _http_json(url, method="GET", data=None, headers=None, timeout=8):
    h = {"User-Agent": USER_AGENT}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def noter_etat(tableau, webhook, dossier=None):
    """Etat du relais ALIGN TABLEAU pour le controle de la chaine : statuts et heures, jamais de donnees ni de jeton."""
    chemin = os.path.join(dossier or os.environ.get("RUNNER_TEMP") or tempfile.gettempdir(), "align_relais_etat.json")
    try:
        with open(chemin + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"t": time.time(), "relais": tableau, "webhook": webhook}, f)
        os.replace(chemin + ".tmp", chemin)
    except OSError as exc:      # le controle ne doit jamais arreter le relais
        print("ALIGN_RELAIS_ETAT_ECHEC", type(exc).__name__, flush=True)


def verifier_etat_relais_tableau(etat, now=None, max_age_s=30):
    """Valide le dernier battement réel du feeder avant d'autoriser le worker de production.

    « empty » signifie qu'aucun événement récent n'attend dans la boîte : ce n'est pas une panne.
    En revanche, les deux marchés doivent avoir été interrogés et chaque résultat doit être
    l'un des statuts de transport explicitement non bloquants. Aucun payload ni secret n'est lu.
    """
    maintenant = time.time() if now is None else float(now)
    if not isinstance(etat, dict):
        return False, "etat_absent_ou_invalide"
    try:
        valeur_horodatage = etat.get("t")
        if isinstance(valeur_horodatage, bool):
            raise ValueError("horodatage booléen")
        horodatage = float(valeur_horodatage)
    except (TypeError, ValueError, OverflowError):
        return False, "horodatage_absent_ou_invalide"
    if not math.isfinite(horodatage):
        return False, "horodatage_non_fini"
    age = maintenant - horodatage
    if age < -5:
        return False, "horodatage_futur"
    if age > float(max_age_s):
        return False, "etat_relais_perime"
    relais = etat.get("relais")
    if not isinstance(relais, dict):
        return False, "statuts_relais_absents"
    manquants = [symbole for symbole in SYMBOLS if symbole not in relais]
    if manquants:
        return False, "marches_absents:" + ",".join(manquants)
    erreurs = [
        f"{symbole}:{str(relais.get(symbole) or 'absent')[:60]}"
        for symbole in SYMBOLS
        if relais.get(symbole) not in STATUTS_SANS_PANNE
    ]
    if erreurs:
        return False, "relais_en_echec:" + ",".join(erreurs)
    return True, "ok"


def legacy_relays_enabled(environ=None):
    """Les relais MTF/Micropulse sont historiques ; seul TABLEAU tourne en mode canonique."""
    env = os.environ if environ is None else environ
    return str(env.get("ALIGN_TABLEAU_CANONICAL_ONLY", "0")) != "1"


def main():
    # Le relais lancé en production ne consulte que la boîte d'événements TABLEAU.
    os.environ["ALIGN_TABLEAU_CANONICAL_ONLY"] = "1"
    print("ALIGN_RELAIS_SOURCE=ALIGN_TABLEAU", flush=True)
    mailbox_url = (os.environ.get("ALIGN_TV_MAILBOX_URL") or DEFAULT_MAILBOX_URL).rstrip("/")
    mailbox_token = jeton_lecture()
    if "--print-derived-token-to-github-mask" in sys.argv:
        # Utilisé par le workflow : masque la valeur dans les journaux puis l'écrit dans un fichier temporaire.
        print("::add-mask::" + mailbox_token)
        with open(os.environ["ALIGN_TOKEN_FILE"], "w", encoding="utf-8") as f:
            f.write(mailbox_token)
        return 0 if mailbox_token else 1
    local_url = os.environ.get("ALIGN_TV_LOCAL_URL", "http://127.0.0.1:4100").rstrip("/")
    local_ingest = os.environ.get("ALIGN_TV_INGEST_TOKEN", "")
    if not (mailbox_url and mailbox_token and local_ingest):
        print("ÉCHEC: ALIGN_TV_MAILBOX_URL / ALIGN_TV_MAILBOX_TOKEN / ALIGN_TV_INGEST_TOKEN manquants.")
        return 1

    def fetch(symbol):
        status, body = _http_json(mailbox_url + "/mailbox?symbol=" + symbol,
                                  headers={"Authorization": "Bearer " + mailbox_token})
        body = body if isinstance(body, dict) else {}
        body["_http_status"] = status
        return body

    def ingest(payload):
        return _http_json(local_url + "/ingest/" + local_ingest, method="POST",
                          data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})

    def fetch_micro(symbol):
        status, body = _http_json(mailbox_url + "/micropulse?symbol=" + symbol,
                                  headers={"Authorization": "Bearer " + mailbox_token})
        body = body if isinstance(body, dict) else {}
        body["_http_status"] = status
        return body

    webhook = {}      # derniere alerte TradingView vue dans la boite, par marche

    def fetch_tableau(symbol):
        status, body = _http_json(mailbox_url + "/tableau?symbol=" + symbol,
                                  headers={"Authorization": "Bearer " + mailbox_token})
        body = body if isinstance(body, dict) else {}
        body["_http_status"] = status
        for e in body.get("events") or []:
            webhook[symbol] = max(webhook.get(symbol, 0), int((e or {}).get("receivedAt") or 0))
        return body

    interval = float(os.environ.get("ALIGN_TV_RELAY_INTERVAL", "10"))
    once = "--once" in sys.argv
    while True:
        legacy = legacy_relays_enabled()
        if legacy:
            results = relay_once(fetch, ingest)
            try:
                micro = relay_micropulse_once(fetch_micro, ingest)
            except Exception as exc:  # jamais d'impact sur le relais ALIGN
                micro = {"error": type(exc).__name__}
        else:
            results = {"disabled": "canonical_tableau_only"}
            micro = {"disabled": "canonical_tableau_only"}
        try:      # ALIGN TABLEAU : seul flux relayé en mode canonique
            tableau = relay_micropulse_once(fetch_tableau, ingest)
        except Exception as exc:
            tableau = {"error": type(exc).__name__}
        noter_etat(tableau, webhook)
        print(json.dumps({"relay": results, "micropulse": micro, "tableau": tableau}), flush=True)
        if once:
            legacy_failed = legacy and (relay_failed(results) or relay_failed(micro))
            return 1 if legacy_failed or relay_failed(tableau) else 0
        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
