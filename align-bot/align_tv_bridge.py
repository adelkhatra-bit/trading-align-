#!/usr/bin/env python3
"""Bridge local ALIGN : flux canonique TABLEAU et compatibilité MTF historique (stdlib only).

En production ALIGN_TABLEAU_CANONICAL_ONLY, seul TableauStore est alimenté et lu
pour les décisions. BridgeStore / ROBOT V12 reste une compatibilité hors mode canonique.
Le service écoute sur 127.0.0.1:4100 ; ne pas réutiliser l'ancien serveur port 4000.
"""
from __future__ import annotations

import hmac
import json
import math
import os
import re
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import align_micropulse  # source MICROPULSE_SIMPLE : boîte séparée, sans lien avec BridgeStore
import align_tableau_source  # source ALIGN_TABLEAU : plan de l'indicateur unique, boîte séparée

SOURCE = "ALIGN_MTF_PRO_V25"  # flux MTF historique uniquement ; pas source de signal en mode TABLEAU
ALLOWED_SYMBOLS = {"BTCUSD", "XAUUSD"}
# Le symbole exporté par Pine est déduit du ticker du graphique ; le bridge vérifie
# indépendamment syminfo.tickerid pour interdire tout mélange BTC / GOLD.
# Incident du 18/11 : des alertes NAS100/XAUUSD avaient publié dans la boîte BTC.
TICKER_MARKERS = {
    "BTCUSD": ("BTC", "XBT"),
    "XAUUSD": ("XAU", "GOLD"),
}


def tickerid_matches_symbol(symbol, tickerid):
    ticker = _text(tickerid, 64).upper().split(":")[-1]
    if not ticker:
        return False
    hits = [m for m, marks in TICKER_MARKERS.items() if any(k in ticker for k in marks)]
    return hits == [symbol]
# Contrat du BridgeStore historique uniquement. La production canonique n'attend pas 12 alertes MTF.
ACTIVE_TIMEFRAMES = {"M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1"}
REQUIRED_TIMEFRAMES = ("M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1")
TIMEFRAME_MS = {
    "M1": 60_000,
    "M3": 180_000,
    "M5": 300_000,
    "M10": 600_000,
    "M15": 900_000,
    "M30": 1_800_000,
    "M45": 2_700_000,
    "H1": 3_600_000,
    "H2": 7_200_000,
    "H4": 14_400_000,
    "D1": 86_400_000,
    "W1": 604_800_000,
}
# TradingView ne déclenche une alerte webhook qu'une fois par minute (journal des alertes du 19/11 :
# BTCUSD à 14:54:00, 14:55:00, 14:56:00…). Avec 30 s, chaque marché était périmé la moitié du temps
# (bot « mode sans signal » ~50 %). 150 s = 60 s d'alerte + 10 s de relais + marge. Passation du 3 déc. (remplace le 90 s du 19/11).
ACTIVE_MAX_AGE_MS = 150_000
# Pine publishes the last closed lower-timeframe candle when the chart is higher. TradingView webhooks can be throttled to ~60 s and the mailbox relay polls every 10 s; allow up to 150 s after that candle closes, without refreshing its bar timestamp.
MTF_BAR_GRACE_MS = 150_000
ENTRY_BAR_GRACE_MS = 30_000
MAX_FUTURE_SKEW_MS = 5_000
MAX_BODY_BYTES = 32_768
TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
FORBIDDEN_PORTS = {3000, 4000, 5001}

# Compteurs diagnostics locaux au processus bridge : remise à zéro à chaque run.
# Le fichier est partagé avec le bot dans le même runner GitHub Actions via RUNNER_TEMP.
DIAG_LOCK = threading.Lock()
DIAG_STARTED_AT_MS = int(time.time() * 1000)
DIAG_TRIGGER_COUNT = {symbol: 0 for symbol in ALLOWED_SYMBOLS}
DIAG_TRIGGER_LAST = {}


def _write_trigger_stale_diagnostic(symbol, now_ms, age_ms, threshold_ms, entry_tf_ms):
    """Compte un déclencheur Pine périmé et publie un JSON atomique sans payload ni secret."""
    symbol = _text(symbol, 16).upper()
    if symbol not in ALLOWED_SYMBOLS:
        return
    with DIAG_LOCK:
        DIAG_TRIGGER_COUNT[symbol] = DIAG_TRIGGER_COUNT.get(symbol, 0) + 1
        DIAG_TRIGGER_LAST[symbol] = {
            "atMs": int(now_ms),
            "ageMs": int(age_ms),
            "thresholdMs": int(threshold_ms),
            "entryTfMs": int(entry_tf_ms),
        }
        trigger_stale = {}
        for market in sorted(ALLOWED_SYMBOLS):
            last = DIAG_TRIGGER_LAST.get(market) or {}
            trigger_stale[market] = {
                "count": int(DIAG_TRIGGER_COUNT.get(market, 0)),
                "lastAtMs": last.get("atMs"),
                "lastAgeMs": last.get("ageMs"),
                "lastThresholdMs": last.get("thresholdMs"),
                "lastEntryTfMs": last.get("entryTfMs"),
            }
        diagnostic = {
            "version": 1,
            "startedAtMs": DIAG_STARTED_AT_MS,
            "updatedAtMs": int(now_ms),
            "triggerStale": trigger_stale,
        }
        runner_temp = os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()
        diagnostic_path = os.path.join(runner_temp, "align_diag.json")
        temporary_path = diagnostic_path + f".{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            os.makedirs(runner_temp, exist_ok=True)
            with open(temporary_path, "w", encoding="utf-8") as stream:
                json.dump(diagnostic, stream, ensure_ascii=False, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, diagnostic_path)
        except Exception as exc:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass
            # La télémétrie ne doit jamais interrompre la validation du snapshot.
            print(f"ALIGN_DIAG_WRITE_FAILED error={type(exc).__name__}", flush=True)




ZONE_WATCH_VERDICT_EXCLUS = ("INVALIDÉ", "TP1 ATTEINT", "RISQUE OU GAIN/RISQUE INSUFFISANT", "AUCUN PLAN")


def _zone_watch_plan(entry, sl, tp1, tp2, zone_low, zone_high, decision, price, verdict_text):
    """Zone M15 à surveiller (veille seule) ou None. Le sens est déduit de la géométrie du plan Pine.
    La sortie ne contient JAMAIS Entry/SL/TP : c'est une information « où attendre », pas un plan.
    Fail-closed : plan invalidé, TP1 atteint, risque/gain insuffisant, prix hors plan ou géométrie incohérente -> None."""
    values = (entry, sl, tp1, tp2, zone_low, zone_high, decision, price)
    if None in values or min(values) <= 0:
        return None
    if any(marker in str(verdict_text or "").upper() for marker in ZONE_WATCH_VERDICT_EXCLUS):
        return None
    if sl < entry < tp1 < tp2:
        direction = 1
    elif tp2 < tp1 < entry < sl:
        direction = -1
    else:
        return None
    risk = abs(entry - sl)
    tol = risk * 0.001
    if not (zone_low < decision < zone_high and zone_low <= entry <= zone_high):
        return None
    if direction == 1:
        if zone_low < sl + 0.25 * risk - tol or not sl < price < tp1:
            return None
    else:
        if zone_high > sl - 0.25 * risk + tol or not tp1 < price < sl:
            return None
    return {
        "direction": "LONG" if direction == 1 else "SHORT",
        "entryZoneLow": zone_low,
        "entryZoneHigh": zone_high,
        # Ligne blanche de l'indicateur (clôture au-delà = déclencheur) : déjà validée entre les bords de la zone.
        "entryDecision": decision,
        "planTimeframe": "M15",
        "confirmed": False,
    }


def _finite_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


ZONES_UT_ACCEPTEES = ("H1", "H4")
ZONES_UT_RATIO_MAX = 1.5


def _zones_ut_retracement(direction, zones_dir, zones_ut):
    """Zones de retracement 1h / 4h envoyées par le Pine (information seule, jamais Entry/SL/TP).
    Fail-closed : sens absent ou différent du plan, UT inconnue, valeur non finie, bornes inversées ou zone démesurée -> ignorée.
    Retourne {"H1": [bas, haut], "H4": [bas, haut]} (seulement les UT valides) ; {} si rien d'exploitable."""
    if direction not in {"LONG", "SHORT"} or str(zones_dir or "").upper() != direction:
        return {}
    if not isinstance(zones_ut, dict):
        return {}
    valid = {}
    for ut in ZONES_UT_ACCEPTEES:
        raw = zones_ut.get(ut)
        if not isinstance(raw, (list, tuple)) or len(raw) != 2:
            continue
        low, high = _finite_number(raw[0]), _finite_number(raw[1])
        if low is None or high is None or not 0 < low < high or high > low * ZONES_UT_RATIO_MAX:
            continue
        valid[ut] = [low, high]
    return valid


ZONES_STRUCT_UT_ACCEPTEES = ("H1", "H4")
ZONES_STRUCT_COTES = ("up", "dn", "in")
ZONES_STRUCT_TYPES = (1, 2, 3, 4)  # 1 FVG, 2 ORDER BLOCK, 3 RÉSISTANCE, 4 SUPPORT (même lecture que l'indicateur affiché)
ZONES_STRUCT_RATIO_MAX = 1.5


def _zones_struct(raw):
    """Zones structurelles 1h / 4h envoyées par le Pine (FVG, order block, résistance, support) : information seule,
    jamais Entry / SL / TP. Pour chaque UT : « up » (la plus proche au-dessus du prix), « dn » (la plus proche en dessous),
    « in » (celle que la bougie touche). Fail-closed : forme inconnue, valeur non finie, bornes inversées, zone démesurée,
    type inconnu ou « up » sous « dn » -> la zone (ou l'UT) est ignorée. Retourne {"H1": {"up": [bas, haut, type], ...}, ...} ;
    {} si rien d'exploitable. Aucun calcul de prix ici : on relaie ce que le Pine a vu."""
    if not isinstance(raw, dict):
        return {}
    result = {}
    for ut in ZONES_STRUCT_UT_ACCEPTEES:
        bloc = raw.get(ut)
        if not isinstance(bloc, dict):
            continue
        zones = {}
        for cote in ZONES_STRUCT_COTES:
            item = bloc.get(cote)
            if not isinstance(item, (list, tuple)) or len(item) != 3:
                continue
            low, high, kind = _finite_number(item[0]), _finite_number(item[1]), _finite_number(item[2])
            if low is None or high is None or kind is None or kind != int(kind) or int(kind) not in ZONES_STRUCT_TYPES:
                continue
            if not 0 < low < high or high > low * ZONES_STRUCT_RATIO_MAX:
                continue
            zones[cote] = [low, high, int(kind)]
        if "up" in zones and "dn" in zones and zones["up"][0] <= zones["dn"][1]:
            zones.pop("up")
            zones.pop("dn")
        if zones:
            result[ut] = zones
    return result


def _epoch_ms(value):
    number = _finite_number(value)
    if number is None or number <= 0:
        return None
    if number < 100_000_000_000:
        number *= 1000
    return int(number)


def _iso_utc(epoch_ms):
    return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _direction(value):
    if isinstance(value, bool):
        return None
    number = _finite_number(value)
    if number is None or number not in (-1, 0, 1):
        return None
    return int(number)


def _text(value, limit=120):
    if not isinstance(value, str):
        return ""
    return value.strip()[:limit]


def _bool(value):
    return value is True


def _safe_robot(payload, price, received_at_ms):
    """Normalize the active Pine plan. Invalid levels become WAIT, never orders."""
    signal = _text(payload.get("signal") or payload.get("verdict"), 24).upper()
    if signal not in {"LONG", "SHORT", "WAIT"}:
        signal = "WAIT"

    entry = _finite_number(payload.get("entry"))
    stop = _finite_number(payload.get("sl"))
    tp1 = _finite_number(payload.get("tp1", payload.get("tp")))
    # Adel, 25 decembre : « Ne recalcule jamais Entry, SL ou TP pendant le transport. »
    # Avant, un tp2 absent etait remplace par tp1 : quand le graphique n'affichait qu'un
    # seul objectif, Telegram montrait un « TP2 » au prix exact du TP1. Un chiffre invente.
    # Desormais un objectif absent reste absent, et le plan reste valide pour autant.
    tp2 = _finite_number(payload.get("tp2"))
    tp3 = _finite_number(payload.get("tp3"))

    plan_valid = signal in {"LONG", "SHORT"} and None not in (entry, stop, tp1)
    if plan_valid and signal == "LONG":
        plan_valid = stop < entry < tp1 and (tp2 is None or tp2 >= tp1)
    elif plan_valid and signal == "SHORT":
        plan_valid = tp1 < entry < stop and (tp2 is None or tp2 <= tp1)
    # Un 3e objectif hors d'ordre est ecarte, mais il n'invalide jamais le plan :
    # le graphique reste maitre, on refuse seulement de transporter un chiffre incoherent.
    if tp3 is not None and plan_valid:
        reference = tp2 if tp2 is not None else tp1
        if (signal == "LONG" and tp3 < reference) or (signal == "SHORT" and tp3 > reference):
            tp3 = None
    # Reject implausibly distant plans without discarding the fresh market snapshot.
    if plan_valid and abs(entry - price) / price > 0.10:
        plan_valid = False

    if not plan_valid:
        signal = "WAIT"
        entry = stop = tp1 = tp2 = tp3 = None

    lectures = {}
    for key in ("lecture_1m", "lecture_5m", "lecture_15m", "lecture_60m"):
        value = _text(payload.get(key), 16).upper()
        if value not in {"LONG", "SHORT", "NEUTRAL"}:
            value = ""
        lectures[key] = value

    rsi_fields = {}
    for key in ("rsi_1m", "rsi_5m", "rsi_15m", "rsi_60m"):
        value = _finite_number(payload.get(key))
        rsi_fields[key] = value if value is not None and 0 <= value <= 100 else None

    macro_bull = _finite_number(payload.get("macro_bull"))
    macro_bear = _finite_number(payload.get("macro_bear"))
    long_score = _finite_number(payload.get("long_score"))
    short_score = _finite_number(payload.get("short_score"))
    rr_ratio = _finite_number(payload.get("rrRatio"))

    robot = {
        "source": SOURCE,
        "signal": signal,
        "verdict": _text(payload.get("verdict") or signal, 120),
        "confirmed": _bool(payload.get("confirmed")) and plan_valid and not _bool(payload.get("scalp_inverse")),
        "candle_confirmed": _bool(payload.get("candle_confirmed")),
        "bar_confirmed": _bool(payload.get("bar_confirmed")),
        "scalp_inverse": _bool(payload.get("scalp_inverse")),
        "strategy": _text(payload.get("strategy"), 24),
        "entry": entry,
        "sl": stop,
        "tp": tp1,
        "tp1": tp1,
        "tp2": tp2,
        "tp3": tp3,
        # Les prix du contrat TopStep sont calcules par l'indicateur (f_topNum) et
        # transportes tels quels : le bridge n'en convertit ni n'en recalcule aucun.
        # Sans eux, ligne_topstep() du bot renvoyait toujours None et la ligne
        # « TopStep » demandee le 25 decembre ne pouvait jamais s'afficher.
        "top_entry": _finite_number(payload.get("top_entry")) if plan_valid else None,
        "top_sl": _finite_number(payload.get("top_sl")) if plan_valid else None,
        "top_tp1": _finite_number(payload.get("top_tp1")) if plan_valid else None,
        "top_tp2": _finite_number(payload.get("top_tp2")) if plan_valid else None,
        "top_tp3": _finite_number(payload.get("top_tp3")) if plan_valid else None,
        "rrRatio": rr_ratio,
        "macro_bull": int(macro_bull) if macro_bull is not None else None,
        "macro_bear": int(macro_bear) if macro_bear is not None else None,
        "long_score": long_score,
        "short_score": short_score,
        "anticipation": _text(payload.get("anticipation"), 32),
        "anticipation_force": _finite_number(payload.get("anticipation_force")),
        "zone_proche": _text(payload.get("zone_proche"), 40),
        "volume_etat": _text(payload.get("volume"), 24),
        "rsi_etat": _text(payload.get("rsi_etat"), 24),
        **lectures,
        **rsi_fields,
        "receivedAt": _iso_utc(received_at_ms),
        "ageMs": 0,
    }
    return robot


PULSE_HISTORY_MS = 360_000
PULSE_MAX_SAMPLES = 32
PULSE_FINE_MAX_GAP_MS = 30_000


def _pulse_window(samples, window_ms):
    result = {"ready": False, "windowMs": window_ms}
    if len(samples) < 2:
        return result
    end = samples[-1]
    target = int(end["timestamp"]) - window_ms
    start = None
    for sample in samples[:-1]:
        if int(sample["timestamp"]) <= target:
            start = sample
        else:
            break
    if start is None:
        return result
    elapsed_ms = int(end["timestamp"]) - int(start["timestamp"])
    if elapsed_ms < window_ms or elapsed_ms > window_ms + 60_000:
        return result
    start_price = float(start["price"])
    end_price = float(end["price"])
    if not all(math.isfinite(value) and value > 0 for value in (start_price, end_price)):
        return result
    delta = end_price - start_price
    delta_pct = delta / start_price * 100.0
    return {
        "ready": True,
        "windowMs": window_ms,
        "elapsedMs": elapsed_ms,
        "startTimestamp": int(start["timestamp"]),
        "endTimestamp": int(end["timestamp"]),
        "startPrice": start_price,
        "endPrice": end_price,
        "delta": delta,
        "deltaPct": delta_pct,
        "velocityPctPerMin": delta_pct / (elapsed_ms / 60_000.0),
        "direction": "UP" if delta_pct > 0 else "DOWN" if delta_pct < 0 else "FLAT",
    }


def _build_price_pulse(samples, now_ms, source_ticker_id=None):
    """Mesure les variations TradingView réelles ; aucun seuil de signal ni prédiction."""
    clean = [
        {"timestamp": int(item["timestamp"]), "price": float(item["price"])}
        for item in samples
        if isinstance(item, dict)
        and isinstance(item.get("timestamp"), (int, float))
        and isinstance(item.get("price"), (int, float))
        and math.isfinite(float(item["price"]))
        and float(item["price"]) > 0
    ]
    if not clean:
        return {
            "source": "TradingView",
            "sourceTickerId": source_ticker_id,
            "fresh": False,
            "sampleCount": 0,
            "ageMs": None,
            "medianSampleIntervalMs": None,
            "maxSampleGapMs": None,
            "finePulseReady": False,
            "m1": {"ready": False, "windowMs": 60_000},
            "m3": {"ready": False, "windowMs": 180_000},
        }

    end = clean[-1]
    age_ms = int(now_ms) - end["timestamp"]
    intervals = [
        clean[index]["timestamp"] - clean[index - 1]["timestamp"]
        for index in range(1, len(clean))
        if clean[index]["timestamp"] > clean[index - 1]["timestamp"]
    ]
    sorted_intervals = sorted(intervals)
    if sorted_intervals:
        middle = len(sorted_intervals) // 2
        median_interval = (
            sorted_intervals[middle]
            if len(sorted_intervals) % 2
            else (sorted_intervals[middle - 1] + sorted_intervals[middle]) / 2
        )
        max_gap = max(sorted_intervals)
    else:
        median_interval = max_gap = None

    recent = [item for item in clean if end["timestamp"] - item["timestamp"] <= 60_000]
    recent_gaps = [
        recent[index]["timestamp"] - recent[index - 1]["timestamp"]
        for index in range(1, len(recent))
    ]
    fine_pulse_ready = bool(
        age_ms >= 0
        and age_ms <= 30_000
        and len(recent) >= 3
        and recent_gaps
        and max(recent_gaps) <= PULSE_FINE_MAX_GAP_MS
    )
    m1 = _pulse_window(clean, 60_000)
    m3 = _pulse_window(clean, 180_000)
    spread = None
    if m1["ready"] and m3["ready"]:
        spread = m1["velocityPctPerMin"] - m3["velocityPctPerMin"]

    return {
        "source": "TradingView",
        "sourceTickerId": source_ticker_id,
        "fresh": 0 <= age_ms <= ACTIVE_MAX_AGE_MS,
        "currentPrice": end["price"],
        "sourceTimestamp": end["timestamp"],
        "ageMs": max(0, age_ms),
        "sampleCount": len(clean),
        "medianSampleIntervalMs": median_interval,
        "maxSampleGapMs": max_gap,
        "finePulseReady": fine_pulse_ready,
        "m1": m1,
        "m3": m3,
        "m1VsM3VelocityPctPerMin": spread,
    }


class BridgeStore:
    """Thread-safe in-memory snapshots; restarts intentionally clear stale state."""

    def __init__(self, ingest_token: str, read_token: str):
        self.ingest_token = ingest_token
        self.read_token = read_token
        self._lock = threading.RLock()
        self._symbols = {}
        self._rejections = {}

    def ingest(self, payload, path_token, now_ms=None):
        """Valide et range un snapshot. Mémorise le dernier refus par marché (diagnostic, sans secret)."""
        now_ms = int(now_ms if now_ms is not None else time.time() * 1000)
        status, body = self._ingest(payload, path_token, now_ms)
        symbol = _text(payload.get("symbol"), 16).upper() if isinstance(payload, dict) else ""
        diagnostic_rejection = body.get("diagnosticRejection") if isinstance(body, dict) else None
        if symbol in ALLOWED_SYMBOLS and status != 401:
            with self._lock:
                if status >= 400:
                    self._rejections[symbol] = {"error": _text(body.get("error"), 64), "atMs": now_ms}
                elif status == 200 and isinstance(diagnostic_rejection, dict):
                    self._rejections[symbol] = {
                        "error": _text(diagnostic_rejection.get("error"), 64),
                        "atMs": now_ms,
                    }
                elif status == 200:
                    self._rejections.pop(symbol, None)
        return status, body

    def _ingest(self, payload, path_token, now_ms):
        if not hmac.compare_digest(str(path_token).encode(), self.ingest_token.encode()):
            return 401, {"ok": False, "error": "unauthorized"}
        if not isinstance(payload, dict) or payload.get("source") != SOURCE:
            return 202, {"ok": True, "ignored": True, "reason": "not_an_align_snapshot"}

        symbol = _text(payload.get("symbol"), 16).upper()
        timeframe = _text(payload.get("timeframe"), 8).upper()
        if symbol not in ALLOWED_SYMBOLS:
            return 400, {"ok": False, "error": "unsupported_symbol"}
        if timeframe not in ACTIVE_TIMEFRAMES:
            return 400, {"ok": False, "error": "unsupported_active_timeframe"}
        tickerid = _text(payload.get("tickerid"), 64).upper()
        if not tickerid_matches_symbol(symbol, tickerid):
            return 400, {"ok": False, "error": "symbol_tickerid_mismatch", "symbol": symbol}

        price = _finite_number(payload.get("price"))
        source_timestamp = _epoch_ms(payload.get("timestamp"))
        if price is None or price <= 0 or source_timestamp is None:
            return 400, {"ok": False, "error": "invalid_price_or_timestamp"}
        source_age = now_ms - source_timestamp
        if source_age < -MAX_FUTURE_SKEW_MS or source_age > ACTIVE_MAX_AGE_MS:
            return 400, {"ok": False, "error": "stale_or_future_snapshot"}

        mtf = payload.get("mtf")
        if not isinstance(mtf, dict):
            return 400, {"ok": False, "error": "missing_mtf_snapshots"}
        required = list(REQUIRED_TIMEFRAMES) + ([timeframe] if timeframe not in REQUIRED_TIMEFRAMES else [])
        normalized_mtf = {}
        for tf in required:
            item = mtf.get(tf)
            if not isinstance(item, dict):
                return 400, {"ok": False, "error": "missing_mtf_timeframe", "timeframe": tf}
            direction = _direction(item.get("direction"))
            rsi = _finite_number(item.get("rsi"))
            bar_time = _epoch_ms(item.get("bar_time"))
            if direction is None or rsi is None or not 0 <= rsi <= 100 or bar_time is None:
                return 400, {"ok": False, "error": "invalid_mtf_snapshot", "timeframe": tf}
            bar_age = now_ms - bar_time
            if bar_age < -MAX_FUTURE_SKEW_MS:
                return 400, {"ok": False, "error": "future_mtf_bar", "timeframe": tf}
            max_bar_age = TIMEFRAME_MS[tf] + MTF_BAR_GRACE_MS
            # A valid but old MTF candle is stored with its real timestamp and marked stale
            # by read(). Rejecting it at ingest prevented the bridge from refreshing its
            # active snapshot and caused noisy repeated stale_mtf_bar relay errors.
            # Staleness still makes the aggregate bridge unhealthy and blocks all signals.
            normalized_mtf[tf] = {"direction": direction, "rsi": rsi, "barTime": bar_time}

        plan_timeframe = _text(payload.get("planTimeframe"), 8).upper()
        entry_timeframe = _text(payload.get("entryTimeframe"), 8).upper()
        strategy = _text(payload.get("strategy"), 24).upper()
        expected_entry_tf = {"SCALPING": "M1", "DAY": "M5", "SWING": "H1"}.get(strategy)
        entry_zone_low = _finite_number(payload.get("entryZoneLow"))
        entry_zone_high = _finite_number(payload.get("entryZoneHigh"))
        entry_decision = _finite_number(payload.get("entryDecision"))
        signal_text = _text(payload.get("signal"), 24).upper()
        signal_direction = 1 if signal_text == "LONG" else -1 if signal_text == "SHORT" else None

        # A preview remains a non-actionable observation. Pine exports its levels
        # while signal=WAIT and verdict explicitly says PLAN ANTICIPÉ. Keep those
        # values in a separate candidate object so the fast detector can announce
        # approach/setup without ever treating the preview as a confirmed signal.
        verdict_text = _text(payload.get("verdict"), 160).upper()
        long_score = _finite_number(payload.get("long_score"))
        short_score = _finite_number(payload.get("short_score"))
        candidate_direction = (
            1 if long_score is not None and long_score >= 60
                 and (short_score is None or long_score > short_score)
            else -1 if short_score is not None and short_score >= 60
                 and (long_score is None or short_score > long_score)
            else None
        )
        candidate_entry = _finite_number(payload.get("entry"))
        candidate_sl = _finite_number(payload.get("sl"))
        candidate_tp1 = _finite_number(payload.get("tp1", payload.get("tp")))
        candidate_tp2 = _finite_number(payload.get("tp2"))
        candidate_geometry_ok = False
        if (candidate_direction in (-1, 1)
                and None not in (candidate_entry, candidate_sl, candidate_tp1,
                                 entry_zone_low, entry_zone_high, entry_decision)
                and min(candidate_entry, candidate_sl, candidate_tp1,
                        entry_zone_low, entry_zone_high, entry_decision) > 0
                and candidate_tp2 is not None and candidate_tp2 > 0):
            if candidate_direction == 1:
                candidate_geometry_ok = (
                    candidate_sl < candidate_entry < candidate_tp1
                    and candidate_tp2 > candidate_tp1
                )
            else:
                candidate_geometry_ok = (
                    candidate_tp1 < candidate_entry < candidate_sl
                    and candidate_tp2 < candidate_tp1
                )
            risk = abs(candidate_entry - candidate_sl)
            tol = risk * 0.001
            if candidate_direction == 1:
                candidate_geometry_ok = candidate_geometry_ok and (
                    entry_zone_low < entry_decision < entry_zone_high
                    and entry_zone_low <= candidate_entry <= entry_zone_high
                    and entry_zone_low >= candidate_sl + 0.25 * risk - tol
                )
            else:
                candidate_geometry_ok = candidate_geometry_ok and (
                    entry_zone_low < entry_decision < entry_zone_high
                    and entry_zone_low <= candidate_entry <= entry_zone_high
                    and entry_zone_high <= candidate_sl - 0.25 * risk + tol
                )
        # Keep a geometrically valid Pine M15 plan available as a watch-only
        # candidate while its trigger candle is waiting, stale, or missing.
        # This preserves Entry/SL/TP for PREALERTE/SETUP without authorizing entry.
        candidate_wait_verdict = any(
            marker in verdict_text
            for marker in (
                "PLAN ANTICIPÉ",
                "PLAN VALIDÉ",
                "INTÉRESSANT",
                "À SURVEILLER",
                "WAIT — BOUGIE DE DÉCLENCHEMENT",
            )
        )
        candidate_preview = bool(
            signal_text == "WAIT"
            and candidate_wait_verdict
            and expected_entry_tf is not None
            and entry_timeframe == expected_entry_tf
            and plan_timeframe == "M15"
            and candidate_geometry_ok
        )
        candidate_plan = None
        if candidate_preview:
            candidate_plan = {
                "direction": "LONG" if candidate_direction == 1 else "SHORT",
                "score": max(long_score or 0.0, short_score or 0.0),
                "entry": candidate_entry,
                "sl": candidate_sl,
                "tp1": candidate_tp1,
                "tp2": candidate_tp2,
                "entryZoneLow": entry_zone_low,
                "entryZoneHigh": entry_zone_high,
                "entryDecision": entry_decision,
                "planTimeframe": "M15",
                "strategy": strategy,
                "entryTimeframe": entry_timeframe,
                "confirmed": False,
                "entryTriggered": False,
            }

        # Veille « zone seule » : un plan M15 valide mais sans score >= 60 (ex. retournement non confirmé) n'a pas
        # de candidatePlan. On publie alors UNIQUEMENT la zone et le sens (pas d'Entry/SL/TP) pour dire « où attendre ».
        zone_watch = None
        if expected_entry_tf is not None and entry_timeframe == expected_entry_tf and plan_timeframe == "M15":
            zone_watch = _zone_watch_plan(
                candidate_entry, candidate_sl, candidate_tp1, candidate_tp2,
                entry_zone_low, entry_zone_high, entry_decision, price, verdict_text,
            )
            if zone_watch is not None:
                zones_ut = _zones_ut_retracement(zone_watch["direction"], payload.get("zonesDir"), payload.get("zonesUt"))
                if zones_ut:
                    zone_watch["zonesUt"] = zones_ut

        if plan_timeframe != "M15":
            return 400, {"ok": False, "error": "unsupported_plan_timeframe"}
        # Sans stratégie alignée, le Pine envoie entryTimeframe « UNSUPPORTED » : ce n'est pas un plan.
        # Contrat : un plan non exploitable devient WAIT et la lecture MTF réelle reste publiée (jamais de rejet).
        has_plan = signal_direction in (-1, 1) and expected_entry_tf is not None
        entry_trigger_rejection = None
        if signal_direction in (-1, 1) and not has_plan:
            payload = {**payload, "signal": "WAIT"}
        if has_plan:
            if expected_entry_tf is None or entry_timeframe != expected_entry_tf:
                return 400, {"ok": False, "error": "entry_timeframe_strategy_mismatch"}
            if entry_zone_low is None or entry_zone_high is None or entry_decision is None:
                return 400, {"ok": False, "error": "missing_entry_zone"}
            if not entry_zone_low < entry_decision < entry_zone_high:
                return 400, {"ok": False, "error": "invalid_entry_zone_geometry"}
            plan_entry = _finite_number(payload.get("entry"))
            plan_sl = _finite_number(payload.get("sl"))
            if plan_entry is None or plan_sl is None:
                return 400, {"ok": False, "error": "missing_entry_or_stop"}
            # Tolérance d'arrondi : le Pine pose le bord de zone EXACTEMENT à 25 % du risque et
            # le JSON arrondit à 2 décimales (18/11 : 63803,65 refusé contre 63803,6475).
            tol = abs(plan_entry - plan_sl) * 0.001
            if signal_direction == 1 and not (
                plan_sl < plan_entry
                and plan_sl + 0.25 * (plan_entry - plan_sl) - tol <= entry_zone_low <= plan_entry <= entry_zone_high
                and entry_zone_low < entry_decision < entry_zone_high
            ):
                return 400, {"ok": False, "error": "long_entry_zone_vs_stop_mismatch"}
            if signal_direction == -1 and not (
                plan_entry < plan_sl
                and entry_zone_low <= plan_entry <= entry_zone_high <= plan_sl - 0.25 * (plan_sl - plan_entry) + tol
                and entry_zone_low < entry_decision < entry_zone_high
            ):
                return 400, {"ok": False, "error": "short_entry_zone_vs_stop_mismatch"}

            entry_bar_time = _epoch_ms(payload.get("entryBarTime"))
            entry_bar_open = _finite_number(payload.get("entryBarOpen"))
            entry_bar_high = _finite_number(payload.get("entryBarHigh"))
            entry_bar_low = _finite_number(payload.get("entryBarLow"))
            entry_bar_close = _finite_number(payload.get("entryBarClose"))
            entry_tf_ms = TIMEFRAME_MS[entry_timeframe]
            if entry_bar_time is None or None in (entry_bar_open, entry_bar_high, entry_bar_low, entry_bar_close):
                # Bougie de déclenchement manquante : invalider le déclencheur,
                # mais conserver le plan M15 géométriquement valide comme candidat non actionnable.
                if (candidate_geometry_ok and candidate_direction == signal_direction
                        and expected_entry_tf is not None and entry_timeframe == expected_entry_tf
                        and plan_timeframe == "M15"):
                    candidate_plan = {
                        "direction": "LONG" if signal_direction == 1 else "SHORT",
                        "score": max(long_score or 0.0, short_score or 0.0),
                        "entry": plan_entry,
                        "sl": plan_sl,
                        "tp1": _finite_number(payload.get("tp1", payload.get("tp"))),
                        "tp2": _finite_number(payload.get("tp2")),
                        "entryZoneLow": entry_zone_low,
                        "entryZoneHigh": entry_zone_high,
                        "entryDecision": entry_decision,
                        "planTimeframe": "M15",
                        "strategy": strategy,
                        "entryTimeframe": entry_timeframe,
                        "confirmed": False,
                        "entryTriggered": False,
                    }
                entry_trigger_rejection = {"error": "missing_entry_trigger_candle"}
                payload = {
                    **payload,
                    "signal": "WAIT",
                    "verdict": "WAIT — bougie de déclenchement absente",
                    "confirmed": False,
                    "entry": None,
                    "sl": None,
                    "tp": None,
                    "tp1": None,
                    "tp2": None,
                }
                signal_direction = None
                has_plan = False
            else:
                entry_bar_age = now_ms - entry_bar_time
                # Le Pine envoie l'heure de CLÔTURE de la dernière bougie validée (time_close[1]) :
                # la tolérance couvre une UT complète (18/11 : SWING H1 refusé à 1 h 35 alors que valide).
                if entry_bar_age < -MAX_FUTURE_SKEW_MS or entry_bar_age > entry_tf_ms + ENTRY_BAR_GRACE_MS:
                    threshold_ms = entry_tf_ms + ENTRY_BAR_GRACE_MS
                    print(
                        f"TRIGGER_STALE symbol={_text(payload.get('symbol'), 16).upper()} entry_tf_ms={entry_tf_ms} "
                        f"entry_bar_time_ms={entry_bar_time} now_ms={now_ms} "
                        f"age_ms={entry_bar_age} threshold_ms={threshold_ms} received_ms=absent",
                        flush=True,
                    )
                    # Le déclencheur périmé invalide l'entrée immédiate, pas le plan M15.
                    # Conserver les niveaux comme candidat non confirmé pour PREALERTE/SETUP.
                    if (candidate_geometry_ok and candidate_direction == signal_direction
                            and expected_entry_tf is not None and entry_timeframe == expected_entry_tf
                            and plan_timeframe == "M15"):
                        candidate_plan = {
                            "direction": "LONG" if signal_direction == 1 else "SHORT",
                            "score": max(long_score or 0.0, short_score or 0.0),
                            "entry": plan_entry,
                            "sl": plan_sl,
                            "tp1": _finite_number(payload.get("tp1", payload.get("tp"))),
                            "tp2": _finite_number(payload.get("tp2")),
                            "entryZoneLow": entry_zone_low,
                            "entryZoneHigh": entry_zone_high,
                            "entryDecision": entry_decision,
                            "planTimeframe": "M15",
                            "strategy": strategy,
                            "entryTimeframe": entry_timeframe,
                            "confirmed": False,
                            "entryTriggered": False,
                        }
                    entry_trigger_rejection = {"error": "stale_or_future_entry_trigger_candle"}
                    _write_trigger_stale_diagnostic(
                        symbol, now_ms, entry_bar_age, threshold_ms, entry_tf_ms
                    )
                    payload = {
                        **payload,
                        "signal": "WAIT",
                        "verdict": "WAIT — bougie de déclenchement périmée",
                        "confirmed": False,
                        "entry": None,
                        "sl": None,
                        "tp": None,
                        "tp1": None,
                        "tp2": None,
                    }
                    signal_direction = None
                    has_plan = False
                else:
                    if not (entry_bar_low <= min(entry_bar_open, entry_bar_close) <= max(entry_bar_open, entry_bar_close) <= entry_bar_high):
                        return 400, {"ok": False, "error": "invalid_entry_trigger_ohlc"}
                    retested_zone = entry_bar_high >= entry_zone_low and entry_bar_low <= entry_zone_high
                    trigger_closed = entry_bar_close > entry_decision if signal_direction == 1 else entry_bar_close < entry_decision
                    # A closed trigger candle is not enough: never publish an actionable entry
                    # after the live market has already left the planned retest zone.
                    current_price_in_zone = entry_zone_low <= price <= entry_zone_high
                    # Même convention inclusive que le robot : le contact exact ne bloque pas le retest.
                    current_price_confirmed = price >= entry_decision if signal_direction == 1 else price <= entry_decision
                    entry_triggered = bool(payload.get("confirmed") is True and signal_direction in (-1, 1)
                                           and retested_zone and trigger_closed
                                           and current_price_in_zone and current_price_confirmed
                                           and (entry_bar_close > plan_sl if signal_direction == 1 else entry_bar_close < plan_sl))

        if not has_plan:
            # WAIT conserve les niveaux uniquement dans candidatePlan ; aucune entrée canonique.
            entry_zone_low = entry_zone_high = entry_decision = None
            entry_bar_time = entry_bar_open = entry_bar_high = entry_bar_low = entry_bar_close = None
            entry_triggered = False
        robot = _safe_robot(payload, price, now_ms)
        robot.update({
            "planTimeframe": plan_timeframe,
            "entryTimeframe": entry_timeframe,
            "candidatePlan": candidate_plan,
            "entryZoneLow": entry_zone_low,
            "entryZoneHigh": entry_zone_high,
            "entryDecision": entry_decision,
            "entryBarTime": entry_bar_time,
            "entryBarOpen": entry_bar_open,
            "entryBarHigh": entry_bar_high,
            "entryBarLow": entry_bar_low,
            "entryBarClose": entry_bar_close,
            "entryTriggered": entry_triggered,
            "zoneWatch": zone_watch,
            "zonesStruct": _zones_struct(payload.get("zonesStruct")),
        })
        source_iso = _iso_utc(source_timestamp)
        # Keep one independent ROBOT V12 plan per chart timeframe. A payload from
        # M1 must not erase the last M15 plan (or vice versa): the bot consumes
        # the canonical M15 plan while all timeframe readings remain observable.
        with self._lock:
            previous_state = self._symbols.get(symbol) or {}
            previous_source_ticker = str(previous_state.get("sourceTickerId") or "")
            previous_source_timestamp = int(previous_state.get("sourceTimestamp") or 0)
            provider_changed = bool(previous_source_ticker and previous_source_ticker != tickerid)
            if provider_changed and source_timestamp <= previous_source_timestamp:
                return 202, {"ok": True, "ignored": True, "reason": "out_of_order_price_source"}
            previous_snapshots = {} if provider_changed else (previous_state.get("snapshots") or {})
            snapshots = {}
            for tf in REQUIRED_TIMEFRAMES:
                item = normalized_mtf[tf]
                previous = dict(previous_snapshots.get(tf) or {})
                previous_update = int(previous.get("updatedAt") or 0)
                # Order by alert source timestamp, not candle time: a recent alert
                # carrying an old H1/D1/W1 candle must be accepted as stale and block
                # signals; only an actually delayed alert may be ignored.
                incoming_is_newer = not previous or source_timestamp >= previous_update
                if incoming_is_newer:
                    snapshot = {
                        "fresh": True,
                        "updatedAt": source_timestamp,
                        "timestamp": source_iso,
                        "barTime": item["barTime"],
                        "direction": item["direction"],
                        "rsi": item["rsi"],
                    }
                else:
                    # An out-of-order alert may never roll a timeframe backwards.
                    snapshot = previous
                # Preserve the last plan/price emitted by this timeframe until
                # that same timeframe supplies a newer plan.
                for key in ("price", "confirmed", "robotV12", "robotUpdatedAt", "robotTimestamp"):
                    if key in previous:
                        snapshot[key] = previous[key]
                snapshots[tf] = snapshot

            active_snapshot = snapshots[timeframe]
            previous_robot_update = int(active_snapshot.get("robotUpdatedAt") or 0)
            if source_timestamp >= previous_robot_update:
                active_snapshot.update({
                    "price": price,
                    "confirmed": robot["confirmed"],
                    "robotV12": robot,
                    "robotUpdatedAt": source_timestamp,
                    "robotTimestamp": source_iso,
                })

            price_samples = [] if provider_changed else [
                dict(item) for item in (previous_state.get("priceSamples") or [])
            ]
            if source_timestamp > previous_source_timestamp:
                price_samples.append({"timestamp": source_timestamp, "price": price})
                cutoff = source_timestamp - PULSE_HISTORY_MS
                price_samples = [
                    item for item in price_samples
                    if int(item["timestamp"]) >= cutoff
                ][-PULSE_MAX_SAMPLES:]
            if source_timestamp >= previous_source_timestamp:
                active_timeframe = timeframe
                active_source_timestamp = source_timestamp
            else:
                active_timeframe = previous_state.get("activeTimeframe") or timeframe
                active_source_timestamp = previous_source_timestamp
            state = {
                "symbol": symbol,
                "activeTimeframe": active_timeframe,
                "receivedAtMs": max(now_ms, int(previous_state.get("receivedAtMs") or 0)),
                "sourceTimestamp": active_source_timestamp,
                "snapshots": snapshots,
                "priceSamples": price_samples,
                "sourceTickerId": tickerid,
            }
            self._symbols[symbol] = state
        result = {
            "ok": True,
            "accepted": True,
            "symbol": symbol,
            "activeTimeframe": active_timeframe,
            "receivedTimeframe": timeframe,
            "receivedTimeframes": list(snapshots.keys()),
        }
        if entry_trigger_rejection is not None:
            result["diagnosticRejection"] = entry_trigger_rejection
        return 200, result

    def read(self, symbol, now_ms=None):
        now_ms = int(now_ms if now_ms is not None else time.time() * 1000)
        symbol = _text(symbol, 16).upper()
        if symbol not in ALLOWED_SYMBOLS:
            return 400, {"ok": False, "error": "unsupported_symbol"}
        with self._lock:
            state = self._symbols.get(symbol)
            rejection = self._rejections.get(symbol)
            last_rejection = ({"error": rejection["error"], "ageMs": max(0, now_ms - rejection["atMs"])}
                              if rejection else None)
            if state is None:
                return 200, {
                    "ok": False,
                    "lastRejection": last_rejection,
                    "symbol": symbol,
                    "activeTimeframe": None,
                    "activeTimeframeFresh": False,
                    "activeTimeframeAgeMs": None,
                    "receivedTimeframes": [],
                    "snapshots": {},
                    "pricePulse": _build_price_pulse([], now_ms),
                }
            snapshots = {key: dict(value) for key, value in state["snapshots"].items()}
            price_samples = [dict(item) for item in (state.get("priceSamples") or [])]
            source_ticker_id = state.get("sourceTickerId")
            active_tf = state["activeTimeframe"]

        active_age = now_ms - int(state["sourceTimestamp"])
        active_fresh = 0 <= active_age <= ACTIVE_MAX_AGE_MS
        for tf, snap in snapshots.items():
            # Freshness follows the TradingView candle's own open time, not
            # the receipt time of a newer payload carrying the same candle.
            age = now_ms - int(snap.get("barTime", 0))
            max_age = TIMEFRAME_MS.get(tf, 60_000) + MTF_BAR_GRACE_MS
            snap["fresh"] = -MAX_FUTURE_SKEW_MS <= age <= max_age
            snap["ageMs"] = max(0, age)
            robot_updated_at = int(snap.get("robotUpdatedAt") or 0)
            robot_age = now_ms - robot_updated_at if robot_updated_at else None
            snap["robotFresh"] = robot_age is not None and 0 <= robot_age <= ACTIVE_MAX_AGE_MS
            snap["robotAgeMs"] = max(0, robot_age) if robot_age is not None else None
        active_snapshot_fresh = snapshots.get(active_tf, {}).get("fresh") is True
        canonical_snapshot = snapshots.get("M15") or {}
        canonical_plan_fresh = canonical_snapshot.get("fresh") is True and canonical_snapshot.get("robotFresh") is True
        fresh_timeframes = [tf for tf in REQUIRED_TIMEFRAMES if snapshots.get(tf, {}).get("fresh") is True]
        stale_timeframes = [tf for tf in REQUIRED_TIMEFRAMES if snapshots.get(tf, {}).get("fresh") is not True]
        # "ok" describes active transport freshness only. Canonical M15 freshness
        # remains a separate mandatory gate enforced by the bot and worker preflight.
        # Stale secondary timeframes are diagnostic, not a global kill switch.
        return 200, {
            "ok": active_fresh and active_snapshot_fresh,
            "freshTimeframes": fresh_timeframes,
            "staleTimeframes": stale_timeframes,
            "canonicalPlanTimeframe": "M15",
            "canonicalPlanFresh": canonical_plan_fresh,
            "lastRejection": last_rejection,
            "symbol": symbol,
            "activeTimeframe": active_tf,
            "activeTimeframeFresh": active_fresh,
            "activeTimeframeAgeMs": max(0, active_age),
            "receivedTimeframes": list(snapshots.keys()),
            "snapshots": snapshots,
            "pricePulse": _build_price_pulse(price_samples, now_ms, source_ticker_id),
        }

    def health(self, now_ms=None):
        now_ms = int(now_ms if now_ms is not None else time.time() * 1000)
        with self._lock:
            states = list(self._symbols.values())
        connected = any(0 <= now_ms - state["sourceTimestamp"] <= ACTIVE_MAX_AGE_MS for state in states)
        return {
            "ok": True,
            "service": "ALIGN TradingView ROBOT V12 bridge",
            "connected": connected,
            "symbols": len(states),
            "port": int(os.environ.get("ALIGN_TV_BRIDGE_PORT", "4100")),
        }


def make_handler(store: BridgeStore, micro=None):
    # Source MICROPULSE_SIMPLE : boîte séparée, jamais mélangée au plan canonique Pine v25 (BridgeStore).
    micro = micro if micro is not None else align_micropulse.MicropulseStore()
    tableau = align_tableau_source.TableauStore()
    canonical_only = os.environ.get("ALIGN_TABLEAU_CANONICAL_ONLY", "0") == "1"

    class Handler(BaseHTTPRequestHandler):
        server_version = "ALIGN-TV-Bridge/1.0"

        def _send(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            parsed = urlsplit(self.path)
            if parsed.path == "/health":
                if canonical_only:
                    health = {
                        "ok": True,
                        "service": "ALIGN TABLEAU bridge",
                        "canonicalSource": align_tableau_source.SOURCE,
                        "legacySourcesDisabled": True,
                        "port": int(os.environ.get("ALIGN_TV_BRIDGE_PORT", "4100")),
                    }
                else:
                    health = store.health()
                self._send(200, health)
                return
            if parsed.path == "/bridge/robot-v12/mtf":
                if canonical_only:
                    self._send(410, {"ok": False, "error": "source_unique_align_tableau"})
                    return
                auth = self.headers.get("Authorization", "")
                prefix = "Bearer "
                supplied = auth[len(prefix):].strip() if auth.startswith(prefix) else ""
                if not supplied or not hmac.compare_digest(supplied.encode(), store.read_token.encode()):
                    self._send(401, {"ok": False, "error": "unauthorized"})
                    return
                query = parse_qs(parsed.query)
                symbol = (query.get("symbol") or [""])[0]
                status, payload = store.read(symbol)
                self._send(status, payload)
                return
            if parsed.path == "/bridge/tableau":
                auth = self.headers.get("Authorization", "")
                supplied = auth[len("Bearer "):].strip() if auth.startswith("Bearer ") else ""
                if not supplied or not hmac.compare_digest(supplied.encode(), store.read_token.encode()):
                    self._send(401, {"ok": False, "error": "unauthorized"})
                    return
                symbol = (parse_qs(parsed.query).get("symbol") or [""])[0]
                status, payload = tableau.read(symbol)
                self._send(status, payload)
                return
            if parsed.path == "/bridge/micropulse":
                if canonical_only:
                    self._send(410, {"ok": False, "error": "source_unique_align_tableau"})
                    return
                auth = self.headers.get("Authorization", "")
                supplied = auth[len("Bearer "):].strip() if auth.startswith("Bearer ") else ""
                if not supplied or not hmac.compare_digest(supplied.encode(), store.read_token.encode()):
                    self._send(401, {"ok": False, "error": "unauthorized"})
                    return
                symbol = (parse_qs(parsed.query).get("symbol") or [""])[0]
                status, payload = micro.read(symbol)
                self._send(status, payload)
                return
            self._send(404, {"ok": False, "error": "not_found"})

        def do_POST(self):  # noqa: N802
            parsed = urlsplit(self.path)
            parts = parsed.path.strip("/").split("/")
            if len(parts) != 2 or parts[0] != "ingest":
                self._send(404, {"ok": False, "error": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send(400, {"ok": False, "error": "invalid_content_length"})
                return
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send(413, {"ok": False, "error": "invalid_body_size"})
                return
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                # Existing human-readable Pine alert() messages share the alert stream.
                # Ignore them without logging their contents; only the JSON marker is ingested.
                self._send(202, {"ok": True, "ignored": True, "reason": "non_json_alert"})
                return
            if canonical_only and not (
                isinstance(payload, dict) and payload.get("source") == align_tableau_source.SOURCE
            ):
                self._send(410, {"ok": False, "error": "source_unique_align_tableau"})
                return
            if isinstance(payload, dict) and payload.get("source") == align_tableau_source.SOURCE:
                if not hmac.compare_digest(parts[1].encode(), store.ingest_token.encode()):
                    self._send(401, {"ok": False, "error": "unauthorized"})
                    return
                status, result = tableau.ingest(payload)
                self._send(status, result)
                return
            if isinstance(payload, dict) and payload.get("source") == align_micropulse.SOURCE:
                if not hmac.compare_digest(parts[1].encode(), store.ingest_token.encode()):
                    self._send(401, {"ok": False, "error": "unauthorized"})
                    return
                status, result = micro.ingest(payload)
                self._send(status, result)
                return
            status, result = store.ingest(payload, parts[1])
            self._send(status, result)

        def log_message(self, fmt, *args):
            # Never log request paths: /ingest/<token> contains the private ingress token.
            method = getattr(self, "command", "?")
            sys.stderr.write(f"ALIGN_TV_BRIDGE request method={method} status={getattr(self, '_last_response_code', 'handled')}\n")

        def send_response(self, code, message=None):
            self._last_response_code = code
            return super().send_response(code, message)

    return Handler


def main():
    # En production, le bridge n'expose jamais les routes MTF/Micropulse historiques.
    os.environ["ALIGN_TABLEAU_CANONICAL_ONLY"] = "1"
    print("ALIGN_BRIDGE_SOURCE=ALIGN_TABLEAU", flush=True)
    ingest_token = os.environ.get("ALIGN_TV_INGEST_TOKEN", "").strip()
    read_token = os.environ.get("ALIGN_TV_READ_TOKEN", "").strip()
    if (
        not TOKEN_PATTERN.fullmatch(ingest_token)
        or not TOKEN_PATTERN.fullmatch(read_token)
        or hmac.compare_digest(ingest_token.encode(), read_token.encode())
    ):
        print("ALIGN_TV_BRIDGE_ERROR: configure two different random tokens (32-128 URL-safe characters).", file=sys.stderr)
        return 2
    host = "127.0.0.1"
    port = int(os.environ.get("ALIGN_TV_BRIDGE_PORT", "4100"))
    if port in FORBIDDEN_PORTS or not 1 <= port <= 65535:
        print("ALIGN_TV_BRIDGE_ERROR: port is reserved or invalid; use the dedicated ALIGN bridge port (default 4100).", file=sys.stderr)
        return 2
    store = BridgeStore(ingest_token, read_token)
    server = ThreadingHTTPServer((host, port), make_handler(store))
    print(f"ALIGN_TV_BRIDGE_READY host={host} port={port} secrets_configured=true", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
