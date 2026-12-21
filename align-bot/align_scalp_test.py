"""ALIGN SCALP TEST — scanner séparé, non exécutable et sans dépendance au plan Pine M15.

Utilise exclusivement des bougies OHLC réelles et clôturées M1/M3/M5
fournies par les sources de marché ALIGN. Ne crée aucun trade ALIGN.
"""
from __future__ import annotations

import math
import time
from typing import Any


TIMEFRAME_SECONDS = {"M1": 60, "M3": 180, "M5": 300, "M15": 900}
MAX_BAR_AGE_SECONDS = {"M1": 120, "M3": 240, "M5": 360, "M15": 1080}
MAX_HISTORY_SECONDS = 3 * 24 * 3600


def _number(value: Any):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _closed_bars(bars, timeframe: str, now: float):
    """Ne conserve que des OHLC complets, ordonnés et clôturés dans la fenêtre de fraîcheur."""
    seconds = TIMEFRAME_SECONDS[timeframe]
    maximum_age = MAX_BAR_AGE_SECONDS[timeframe]
    cleaned = []
    seen = set()
    for bar in bars or []:
        if not isinstance(bar, dict) or bar.get("forming") is True:
            continue
        try:
            opened = int(bar["t"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if opened in seen:
            continue
        values = {key: _number(bar.get(key)) for key in ("o", "h", "l", "c")}
        if any(value is None or value <= 0 for value in values.values()):
            continue
        if values["h"] < max(values["o"], values["c"], values["l"]):
            continue
        if values["l"] > min(values["o"], values["c"], values["h"]):
            continue
        age = now - (opened + seconds)
        # L'historique sert aux EMA/ATR : on conserve les clôtures passées,
        # mais jamais une bougie future ni un historique excessivement ancien.
        if age < -2 or age > MAX_HISTORY_SECONDS:
            continue
        seen.add(opened)
        cleaned.append({
            "t": opened, **values,
            "age_seconds": max(0.0, age),
            "volume_source": str(bar.get("volume_source") or ""),
        })
    cleaned.sort(key=lambda item: item["t"])
    return cleaned


def _ema(values, period: int):
    if len(values) < period:
        return []
    alpha = 2.0 / (period + 1.0)
    current = sum(values[:period]) / period
    result = [None] * (period - 1) + [current]
    for value in values[period:]:
        current = alpha * value + (1.0 - alpha) * current
        result.append(current)
    return result


def _atr(bars, period: int = 14):
    if len(bars) < period + 1:
        return None
    true_ranges = []
    for index in range(1, len(bars)):
        high = bars[index]["h"]
        low = bars[index]["l"]
        previous_close = bars[index - 1]["c"]
        true_ranges.append(max(high - low, abs(high - previous_close), abs(low - previous_close)))
    recent = true_ranges[-period:]
    value = sum(recent) / len(recent)
    return value if math.isfinite(value) and value > 0 else None


def _trend(bars):
    closes = [bar["c"] for bar in bars]
    fast = _ema(closes, 9)
    slow = _ema(closes, 21)
    if not fast or not slow or fast[-1] is None or slow[-1] is None or fast[-2] is None:
        return 0
    if fast[-1] > slow[-1] and closes[-1] > slow[-1] and fast[-1] >= fast[-2]:
        return 1
    if fast[-1] < slow[-1] and closes[-1] < slow[-1] and fast[-1] <= fast[-2]:
        return -1
    return 0


def _result(valid: bool, reason: str, market: str, **fields):
    return {
        "valid": valid,
        "reason": reason,
        "market": market,
        "mode": "SCALP_TEST_ONLY",
        "executable": False,
        **fields,
    }


ZONE_RESISTANCE = 3
ZONE_SUPPORT = 4


def _zone_contraire_proche(direction, price, zones, proche):
    """Vrai si une résistance (type 3) est sur le chemin d'un LONG, ou un support (type 4) sur celui d'un SHORT.
    « Proche » = touchée ou à moins de `proche` du prix. Zones 1 h / 4 h du Pine, information relayée ; jamais de niveau calculé ici."""
    for item in tuple(zones or ()):
        try:
            _ut, _cote, bas, haut, kind = item
            bas, haut, kind = float(bas), float(haut), int(kind)
        except (TypeError, ValueError):
            continue
        if direction == 1 and kind == ZONE_RESISTANCE:
            if bas <= price <= haut or 0 < bas - price <= proche:
                return True
        if direction == -1 and kind == ZONE_SUPPORT:
            if bas <= price <= haut or 0 < price - haut <= proche:
                return True
    return False


def scan_scalping_setup(market: str, m1, m3, m5, current_price, now=None, m15=None, zones=None):
    """Recherche un retest M1 dans une tendance M3/M5 alignée.

    Les prix d'entrée/SL/TP sont des niveaux de simulation pour validation manuelle,
    jamais un ordre et jamais un signal Pine v25 officiel.
    """
    market = str(market or "").upper()
    if market not in {"BTC", "GOLD"}:
        return _result(False, "Marché hors périmètre : BTC/GOLD uniquement.", market)
    now = time.time() if now is None else float(now)
    price = _number(current_price)
    if price is None or price <= 0:
        return _result(False, "Prix spot actuel indisponible ou invalide.", market)

    bars = {
        "M1": _closed_bars(m1, "M1", now),
        "M3": _closed_bars(m3, "M3", now),
        "M5": _closed_bars(m5, "M5", now),
    }
    minimums = {"M1": 25, "M3": 25, "M5": 25}
    for timeframe, minimum in minimums.items():
        if len(bars[timeframe]) < minimum:
            return _result(
                False,
                f"Données {timeframe} insuffisantes ({len(bars[timeframe])}/{minimum} bougies clôturées exploitables).",
                market, timeframe=timeframe,
            )
        # La fraîcheur concerne la clôture la plus récente, pas toutes les
        # bougies historiques requises pour calculer les EMA/ATR.
        latest_age = bars[timeframe][-1]["age_seconds"]
        if latest_age > MAX_BAR_AGE_SECONDS[timeframe]:
            return _result(
                False,
                f"Données {timeframe} périmées : dernière clôture âgée de {latest_age:.0f} s.",
                market, timeframe=timeframe,
            )

    m1_bars, m3_bars, m5_bars = bars["M1"], bars["M3"], bars["M5"]
    directions = {tf: _trend(bars[tf]) for tf in ("M1", "M3", "M5")}
    if directions["M3"] == 0 or directions["M5"] == 0 or directions["M3"] != directions["M5"]:
        return _result(
            False, "M3/M5 non alignées : pas de setup scalping.", market,
            timeframe_directions=directions,
        )
    direction = directions["M3"]
    if directions["M1"] != direction:
        return _result(
            False, "M1 ne confirme pas encore la direction M3/M5.", market,
            timeframe_directions=directions,
        )

    atr1, atr3 = _atr(m1_bars), _atr(m3_bars)
    if atr1 is None or atr3 is None:
        return _result(False, "ATR M1/M3 non calculable sur les bougies clôturées.", market)

    closes1 = [bar["c"] for bar in m1_bars]
    ema9_1 = _ema(closes1, 9)
    if not ema9_1:
        return _result(False, "EMA9 M1 indisponible.", market)

    # Cherche le dernier retest confirmé parmi les trois dernières clôtures M1.
    trigger = None
    for index in range(len(m1_bars) - 1, max(0, len(m1_bars) - 4), -1):
        bar = m1_bars[index]
        ema_value = ema9_1[index]
        if ema_value is None:
            continue
        tolerance = max(0.12 * atr1, price * 0.00002)
        touched = bar["l"] <= ema_value + tolerance and bar["h"] >= ema_value - tolerance
        if direction == 1:
            confirmed = bar["c"] > bar["o"] and bar["c"] > ema_value
        else:
            confirmed = bar["c"] < bar["o"] and bar["c"] < ema_value
        if touched and confirmed:
            trigger = bar
            break
    if trigger is None:
        return _result(
            False, "Aucun retest M1 clôturé avec rejet confirmé de l'EMA9.", market,
            timeframe_directions=directions,
        )

    # Refuse de courir après le prix si le spot a déjà trop quitté la bougie déclencheuse.
    drift = price - trigger["c"]
    if direction == 1 and not (-0.10 * atr1 <= drift <= 0.35 * atr1):
        return _result(False, "Prix trop éloigné du déclencheur M1 : ne pas poursuivre le mouvement.", market,
                       timeframe_directions=directions)
    if direction == -1 and not (-0.35 * atr1 <= drift <= 0.10 * atr1):
        return _result(False, "Prix trop éloigné du déclencheur M1 : ne pas poursuivre le mouvement.", market,
                       timeframe_directions=directions)

    recent_lows = [bar["l"] for bar in m1_bars[-5:]] + [bar["l"] for bar in m3_bars[-3:]]
    recent_highs = [bar["h"] for bar in m1_bars[-5:]] + [bar["h"] for bar in m3_bars[-3:]]
    buffer = max(0.10 * atr1, price * 0.00005)
    if direction == 1:
        stop = min(recent_lows) - buffer
        risk = price - stop
    else:
        stop = max(recent_highs) + buffer
        risk = stop - price
    if not math.isfinite(risk) or risk <= 0:
        return _result(False, "Géométrie Entry/SL invalide.", market)
    # Stop structurel M15 (swing des 5 dernières bougies M15 clôturées) quand l'historique M15 est disponible.
    # Sinon repli sur le stop M1 historique, uniquement pour les données M15 absentes.
    stop_basis = "M1"
    m15_bars = _closed_bars(m15, "M15", now) if m15 else []
    atr15 = _atr(m15_bars) if len(m15_bars) >= 15 else None
    if atr15 is not None:
        buffer15 = max(0.10 * atr15, price * 0.00005)
        if direction == 1:
            stop = min(bar["l"] for bar in m15_bars[-5:]) - buffer15
            risk = price - stop
        else:
            stop = max(bar["h"] for bar in m15_bars[-5:]) + buffer15
            risk = stop - price
        if not math.isfinite(risk) or risk <= 0:
            return _result(False, "Géométrie Entry/SL M15 invalide.", market)
        if risk < 0.5 * atr15:
            return _result(False, "Stop M15 trop serré par rapport à la volatilité M15.", market)
        if risk > 3.0 * atr15:
            return _result(False, "Stop M15 trop large : pas de trade propre à ce niveau.", market)
        stop_basis = "M15"
    else:
        if risk < 0.25 * atr1:
            return _result(False, "Stop trop serré par rapport à la volatilité M1.", market)
        if risk > 2.5 * atr3:
            return _result(False, "Risque trop large pour un test scalping M3.", market)

    # Filtre structurel (1 h / 4 h du Pine) : pas de LONG sous une résistance, pas de SHORT sur un support proche.
    proche = (atr15 if atr15 is not None else atr3)
    if _zone_contraire_proche(direction, price, zones, proche):
        return _result(False, "Zone structurelle contraire proche (résistance pour un LONG, support pour un SHORT) : setup refusé.", market,
                       timeframe_directions=directions)

    tp1 = price + direction * 2.0 * risk
    tp2 = price + direction * 3.0 * risk
    trigger_time = int(trigger["t"] + TIMEFRAME_SECONDS["M1"])
    return _result(
        True, "Retest M1 confirmé avec tendance M3/M5 alignée.", market,
        direction=direction,
        direction_label="LONG" if direction == 1 else "SHORT",
        entry=price, sl=stop, tp1=tp1, tp2=tp2,
        risk=risk, rr_tp1=2.0, rr_tp2=3.0, stop_basis=stop_basis,
        trigger_time=trigger_time,
        detected_at=int(now),
        timeframe_directions=directions,
        freshness_seconds={tf: round(bars[tf][-1]["age_seconds"], 1) for tf in bars},
        source_labels={
            "BTC": "Kraken XBTUSD OHLC + ticker spot",
            "GOLD": "Kraken PAXGUSD recalé sur le spot XAU/USD Swissquote (secours COMEX/Yahoo si nécessaire)",
        },
        disclaimer="TEST UNIQUEMENT — hors signal officiel Pine v25/ROBOT V12 ; aucun ordre broker, aucun trade ALIGN créé.",
    )
