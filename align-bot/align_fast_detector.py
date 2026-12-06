"""
align_fast_detector.py — Couche rapide ALIGN (étude / branche isolée)
======================================================================
Détecteur pré-entrée indépendant :
  • ticks BTCUSDT via Binance WebSocket public
  • ticks XAUUSDT via Bybit WebSocket public
  • niveaux et zone d'entrée exclusivement issus du plan Pine v25 transmis par le bridge
  • états PRÉALERTE → SETUP → ENTRY READY

GARDE-FOUS :
  - Pine v25 et ROBOT V12 restent inchangés.
  - Aucun ordre broker réel.
  - Aucune alerte TradingView supplémentaire.
  - Telegram reste désactivé tant que FAST_LAYER_TELEGRAM_ENABLED=0.
  - FAST_LAYER_ENABLED=0 arrête le détecteur immédiatement.
  - ENTRY READY exige bridge globalement sain, canonicalPlanFresh, entryTriggered,
    zone Pine valide, sens LONG/SHORT cohérent, R/R minimum et confirmation 3 s.
  - Un plan M15 périmé peut uniquement produire une pré-information SETUP_PLAN_STALE.
  - Une erreur de lecture invalide le plan en cache ; aucun ancien niveau ne reste frais.

SOURCES :
  - BTC : Binance BTCUSDT ; symbole interne bridge BTCUSD.
  - GOLD : Bybit XAUUSDT ; symbole interne bridge XAUUSD.
  - Le prix externe est explicitement identifié comme tel dans chaque alerte.
  - Entry, SL, TP1, TP2, entryZoneLow et entryZoneHigh viennent du bridge Pine v25.

LIMITES :
  - Aucun filtre volume/accélération dans cette version.
  - Ce module reste isolé et n'est pas activé dans le workflow de production.
  - Telegram ne peut être activé qu'après autorisation écrite du propriétaire.
"""
 
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
import math
from typing import Optional

import websockets  # pip install websockets

# ---------------------------------------------------------------------------
# Configuration par variables d'environnement
# ---------------------------------------------------------------------------
ALIGN_TV_API_URL: str = os.environ.get("ALIGN_TV_API_URL", "http://127.0.0.1:4100")
ALIGN_TV_READ_TOKEN: str = os.environ.get("ALIGN_TV_READ_TOKEN", "")

# Feature flag : Telegram désactivé par défaut (OK écrit requis)
FAST_LAYER_ENABLED: bool = os.environ.get("FAST_LAYER_ENABLED", "0") == "1"
FAST_LAYER_TELEGRAM_ENABLED: bool = os.environ.get("FAST_LAYER_TELEGRAM_ENABLED", "0") == "1"
TELEGRAM_BOT_TOKEN: str = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID: str = os.environ.get("TELEGRAM_CHAT_ID", "")

# Seuils de détection (configurables sans toucher au code)
PREALERTE_PCT: float = float(os.environ.get("FAST_PREALERTE_PCT", "0.8"))   # 0.8% de la zone
SETUP_PCT: float = float(os.environ.get("FAST_SETUP_PCT", "0.3"))            # 0.3% de la zone
CONFIRM_DELAY_S: float = float(os.environ.get("FAST_CONFIRM_DELAY_S", "3")) # secondes dans la zone avant ENTRY READY

# Intervalle de rafraîchissement du plan bridge (toutes les N secondes)
BRIDGE_POLL_INTERVAL_S: float = float(os.environ.get("FAST_BRIDGE_POLL_S", "10"))

# Anti-flood : pas deux alertes du même type pour le même marché en moins de N secondes
ALERT_COOLDOWN_S: float = float(os.environ.get("FAST_ALERT_COOLDOWN_S", "60"))
ENTRY_READY_MIN_RR: float = float(os.environ.get("ENTRY_READY_MIN_RR", "1.5"))
PLAN_FRESH_MAX_AGE_S: float = float(os.environ.get("FAST_PLAN_MAX_AGE_S", "150"))

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("align_fast_detector")

# ---------------------------------------------------------------------------
# Structures de données
# ---------------------------------------------------------------------------
@dataclass
class Plan:
    """Plan Pine v25 lu depuis le bridge (Entry, SL, TP1, TP2)."""
    symbol: str
    fresh: bool                    # canonicalPlanFresh du bridge
    entry: Optional[float] = None
    sl: Optional[float] = None
    tp1: Optional[float] = None
    tp2: Optional[float] = None
    entry_low: Optional[float] = None
    entry_high: Optional[float] = None
    direction: Optional[str] = None  # LONG/SHORT issus de robotV12.signal
    entry_triggered: bool = False
    fetched_at: float = field(default_factory=time.time)

    @property
    def age_s(self) -> float:
        # fetched_at est reconstruit depuis robotAgeMs, pas depuis le dernier poll HTTP.
        return max(0.0, time.time() - self.fetched_at) if self.fetched_at > 0 else float("inf")

    @property
    def fresh_now(self) -> bool:
        return self.fresh and self.age_s <= PLAN_FRESH_MAX_AGE_S

    @property
    def has_levels(self) -> bool:
        if None in (self.entry, self.entry_low, self.entry_high) or self.direction not in {"LONG", "SHORT"}:
            return False
        if not (0 < self.entry_low < self.entry_high and self.entry_low <= self.entry <= self.entry_high):
            return False
        if self.direction == "LONG":
            return self.sl is not None and self.sl < self.entry
        return self.sl is not None and self.sl > self.entry

    @property
    def risk_reward(self) -> Optional[float]:
        if None in (self.entry, self.sl, self.tp1) or self.entry == self.sl:
            return None
        risk = abs(self.entry - self.sl)
        reward = abs(self.tp1 - self.entry)
        if risk <= 0 or reward <= 0:
            return None
        if self.direction == "LONG" and not (self.sl < self.entry < self.tp1):
            return None
        if self.direction == "SHORT" and not (self.tp1 < self.entry < self.sl):
            return None
        return reward / risk

    @property
    def rr_valid(self) -> bool:
        rr = self.risk_reward
        return rr is not None and rr >= ENTRY_READY_MIN_RR

    def zone_low(self) -> Optional[float]:
        return self.entry_low

    def zone_high(self) -> Optional[float]:
        return self.entry_high

    def distance_pct(self, price: float) -> Optional[float]:
        """Distance en % entre le prix actuel et la zone d'entrée (0 = dans la zone)."""
        low = self.zone_low()
        high = self.zone_high()
        if low is None or high is None:
            return None
        if low <= price <= high:
            return 0.0
        if price < low:
            return (low - price) / low * 100
        return (price - high) / high * 100


@dataclass
class MarketState:
    """État interne pour un marché (BTC ou GOLD)."""
    symbol: str           # "BTCUSD" | "XAUUSD"
    label: str            # "BTC" | "GOLD"
    plan: Optional[Plan] = None
    last_price: Optional[float] = None
    last_tick_at: float = 0.0
    # Suivi de confirmation ENTRY READY
    in_zone_since: Optional[float] = None
    # Anti-flood par état
    last_alert_at: dict = field(default_factory=dict)
    current_state: str = "IDLE"   # IDLE | PREALERTE | SETUP | SETUP_PLAN_STALE | ENTRY_READY
    feed_source: str = "flux externe"

    def alert_allowed(self, state: str) -> bool:
        last = self.last_alert_at.get(state, 0.0)
        return time.time() - last > ALERT_COOLDOWN_S

    def record_alert(self, state: str) -> None:
        self.last_alert_at[state] = time.time()


# ---------------------------------------------------------------------------
# Lecture du plan depuis le bridge local
# ---------------------------------------------------------------------------
def _fetch_plan(symbol: str) -> Plan:
    """Interroge le bridge local (align_tv_bridge.py) pour récupérer le plan M15."""
    if not ALIGN_TV_API_URL or not ALIGN_TV_READ_TOKEN:
        return Plan(symbol=symbol, fresh=False)
    url = ALIGN_TV_API_URL + "/bridge/robot-v12/mtf?symbol=" + urllib.parse.quote(symbol)
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + ALIGN_TV_READ_TOKEN,
            "User-Agent": "ALIGN-FastDetector/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode())
    except Exception as exc:
        log.warning("bridge inaccessible [%s]: %s", symbol, exc)
        return Plan(symbol=symbol, fresh=False)

    if not isinstance(payload, dict) or payload.get("symbol") != symbol or not isinstance(payload.get("snapshots"), dict):
        return Plan(symbol=symbol, fresh=False)
    snaps = payload["snapshots"]
    m15 = snaps.get("M15") or {}
    if not isinstance(m15, dict):
        return Plan(symbol=symbol, fresh=False)
    robot = m15.get("robotV12") or {}
    if not isinstance(robot, dict):
        return Plan(symbol=symbol, fresh=False)

    # Le bridge doit être globalement sain ET le plan M15 canonique doit être frais.
    canon_fresh = (
        payload.get("ok") is True
        and payload.get("canonicalPlanFresh") is True
        and m15.get("fresh") is True
        and m15.get("robotFresh") is True
    )
    entry = _float(robot.get("entry"))
    sl = _float(robot.get("sl"))
    tp1 = _float(robot.get("tp1"))
    tp2 = _float(robot.get("tp2"))
    entry_low = _float(robot.get("entryZoneLow"))
    entry_high = _float(robot.get("entryZoneHigh"))
    direction = str(robot.get("signal") or "").upper() or None
    if direction not in {"LONG", "SHORT"}:
        direction = None

    robot_age_ms = _float(m15.get("robotAgeMs"))
    if robot_age_ms is None:
        updated_at = _float(m15.get("robotUpdatedAt"))
        robot_age_ms = max(0.0, time.time() * 1000 - updated_at) if updated_at else None
    fetched_at = time.time() - robot_age_ms / 1000 if robot_age_ms is not None else 0.0

    return Plan(
        symbol=symbol,
        fresh=canon_fresh,
        entry=entry,
        sl=sl,
        tp1=tp1,
        tp2=tp2,
        entry_low=entry_low,
        entry_high=entry_high,
        direction=direction,
        entry_triggered=robot.get("entryTriggered") is True,
        fetched_at=fetched_at,
    )


def _float(v) -> Optional[float]:
    try:
        number = float(v) if v is not None else None
        return number if number is not None and math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


# ---------------------------------------------------------------------------
# Envoi Telegram (désactivé par défaut)
# ---------------------------------------------------------------------------
def _send_telegram(text: str) -> None:
    """Envoie un message Telegram uniquement si FAST_LAYER_TELEGRAM_ENABLED=1."""
    if not FAST_LAYER_ENABLED or not FAST_LAYER_TELEGRAM_ENABLED:
        return
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        log.warning("Telegram non configuré")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            if r.status != 200:
                log.warning("Telegram erreur %s", r.status)
    except Exception as exc:
        # L'URL Telegram contient le token : ne jamais journaliser le message d'exception.
        log.warning("Telegram inaccessible (%s)", type(exc).__name__)


# ---------------------------------------------------------------------------
# Logique de détection
# ---------------------------------------------------------------------------
def _evaluate(state: MarketState, price: float) -> None:
    """Évalue le prix et émet l'état approprié."""
    plan = state.plan
    if plan is None or not plan.has_levels:
        return

    dist = plan.distance_pct(price)
    if dist is None:
        return

    now = time.time()
    new_state = state.current_state

    if dist == 0.0:
        # Prix dans la zone d'entrée
        if state.in_zone_since is None:
            state.in_zone_since = now
        time_in_zone = now - state.in_zone_since

        if plan.fresh_now and plan.entry_triggered and plan.rr_valid and time_in_zone >= CONFIRM_DELAY_S:
            new_state = "ENTRY_READY"
        elif not plan.fresh_now:
            new_state = "SETUP_PLAN_STALE"
        else:
            new_state = "SETUP"  # dans la zone mais délai de confirmation pas encore atteint
    else:
        state.in_zone_since = None
        if dist <= SETUP_PCT:
            new_state = "SETUP"
        elif dist <= PREALERTE_PCT:
            new_state = "PREALERTE"
        else:
            new_state = "IDLE"

    # Émission de l'alerte si changement ou cooldown expiré
    if new_state != "IDLE" and state.alert_allowed(new_state):
        _emit(state, new_state, price, dist, plan)
        state.record_alert(new_state)

    state.current_state = new_state


def _emit(state: MarketState, alert_state: str, price: float, dist_pct: float, plan: Plan) -> None:
    """Formate et émet l'alerte vers les logs (et Telegram si autorisé)."""
    emoji = {
        "PREALERTE": "🟡",
        "SETUP": "🟠",
        "ENTRY_READY": "🟢",
        "SETUP_PLAN_STALE": "⏳",
    }.get(alert_state, "⚪")

    label = state.label
    direction = plan.direction or "?"
    plan_status = "✅ plan frais" if plan.fresh_now else f"⚠️ plan périmé ({plan.age_s:.0f}s)"
    rr = plan.risk_reward
    feed = state.feed_source
    tp2_label = f"{plan.tp2:,.2f}" if plan.tp2 is not None else "—"

    if alert_state == "ENTRY_READY":
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} {alert_state}</b>\n"
            f"💵 Prix {feed} : {price:,.2f}\n"
            f"📍 Sens : {direction} | R/R TP1 : {rr:.2f}\n"
            f"🎯 Entry : {plan.entry:,.2f}\n"
            f"🛡 SL : {plan.sl:,.2f}  |  TP1 : {plan.tp1:,.2f}  |  TP2 : {tp2_label}\n"
            f"📡 {plan_status}"
        )
    elif alert_state == "SETUP_PLAN_STALE":
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} DANS LA ZONE (plan périmé)</b>\n"
            f"💵 Prix {feed} : {price:,.2f}\n"
            f"📍 Sens attendu : {direction}\n"
            f"⏳ Attente prochaine clôture M15 pour plan frais\n"
            f"🎯 Derniers niveaux : Entry {plan.entry:,.2f} | SL {plan.sl:,.2f}"
        )
    else:
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} {alert_state}</b>\n"
            f"💵 Prix {feed} : {price:,.2f}  (à {dist_pct:.2f}% de la zone)\n"
            f"📍 Sens : {direction}  |  Entry cible : {plan.entry:,.2f}\n"
            f"📡 {plan_status}"
        )

    log.info("[%s] %s dist=%.3f%% plan_fresh=%s", label, alert_state, dist_pct, plan.fresh_now)
    _send_telegram(msg)


# ---------------------------------------------------------------------------
# Polling du bridge (tâche asyncio périodique)
# ---------------------------------------------------------------------------
async def _poll_bridge_loop(states: dict[str, MarketState]) -> None:
    """Met à jour les plans Pine v25 depuis le bridge toutes les BRIDGE_POLL_INTERVAL_S secondes."""
    while True:
        for symbol, state in states.items():
            try:
                plan = await asyncio.to_thread(_fetch_plan, symbol)
                old_fresh = state.plan.fresh_now if state.plan else False
                state.plan = plan
                if plan.fresh_now != old_fresh:
                    # La confirmation de 3 s doit commencer avec le plan canonique frais.
                    state.in_zone_since = None
                    log.info(
                        "[%s] plan M15 %s entry=%.2f sl=%.2f",
                        state.label,
                        "FRAIS ✅" if plan.fresh else "PÉRIMÉ ⚠️",
                        plan.entry or 0,
                        plan.sl or 0,
                    )
            except Exception as exc:
                # Une erreur de lecture invalide immédiatement le cache.
                state.plan = Plan(symbol=symbol, fresh=False)
                state.in_zone_since = None
                log.warning("poll_bridge [%s]: %s", symbol, type(exc).__name__)
        await asyncio.sleep(BRIDGE_POLL_INTERVAL_S)


# ---------------------------------------------------------------------------
# WebSocket Binance — BTC tick
# ---------------------------------------------------------------------------
async def _binance_btc(states: dict[str, MarketState]) -> None:
    """Écoute les trades BTC/USDT en temps réel depuis Binance WebSocket public."""
    state = states["BTCUSD"]
    state.feed_source = "Binance BTCUSDT"
    uri = "wss://stream.binance.com:9443/ws/btcusdt@aggTrade"

    while True:
        try:
            log.info("[BTC] Connexion Binance WebSocket...")
            async with websockets.connect(uri, ping_interval=20, ping_timeout=10) as ws:
                log.info("[BTC] Binance WebSocket connecté")
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                        price = float(msg["p"])
                        if not math.isfinite(price) or price <= 0:
                            continue
                        if not math.isfinite(price) or price <= 0:
                            continue
                        state.last_price = price
                        state.last_tick_at = time.time()
                        _evaluate(state, price)
                    except (KeyError, ValueError, json.JSONDecodeError):
                        pass
        except Exception as exc:
            log.warning("[BTC] WebSocket déconnecté: %s — reconnexion dans 5s", exc)
            await asyncio.sleep(5)


# ---------------------------------------------------------------------------
# WebSocket Bybit — GOLD tick
# ---------------------------------------------------------------------------
async def _bybit_gold(states: dict[str, MarketState]) -> None:
    """Écoute les trades XAUUSDT en temps réel depuis Bybit WebSocket public."""
    state = states["XAUUSD"]
    state.feed_source = "Bybit XAUUSDT"
    uri = "wss://stream.bybit.com/v5/public/linear"
    subscribe_msg = json.dumps({
        "op": "subscribe",
        "args": ["publicTrade.XAUUSDT"],
    })

    while True:
        try:
            log.info("[GOLD] Connexion Bybit WebSocket...")
            async with websockets.connect(uri, ping_interval=20, ping_timeout=10) as ws:
                await ws.send(subscribe_msg)
                log.info("[GOLD] Bybit WebSocket connecté")
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                        # Format Bybit v5 : {"topic":"publicTrade.XAUUSDT","data":[{"p":"..."},...]}
                        trades = msg.get("data") or []
                        if not trades:
                            continue
                        price = float(trades[-1]["p"])
                        if not math.isfinite(price) or price <= 0:
                            continue
                        if not math.isfinite(price) or price <= 0:
                            continue
                        state.last_price = price
                        state.last_tick_at = time.time()
                        _evaluate(state, price)
                    except (KeyError, IndexError, ValueError, json.JSONDecodeError):
                        pass
        except Exception as exc:
            log.warning("[GOLD] WebSocket déconnecté: %s — reconnexion dans 5s", exc)
            await asyncio.sleep(5)


# ---------------------------------------------------------------------------
# Point d'entrée principal
# ---------------------------------------------------------------------------
async def _main() -> None:
    if not FAST_LAYER_ENABLED:
        log.info("FAST_LAYER_ENABLED=0 — arrêt immédiat, détecteur inactif.")
        return

    log.info("=== ALIGN Fast Detector démarrage ===")
    log.info("Bridge URL : %s", ALIGN_TV_API_URL)
    log.info("Telegram   : %s", "ACTIVÉ" if FAST_LAYER_TELEGRAM_ENABLED else "DÉSACTIVÉ")
    log.info("Seuils     : PRÉALERTE %.1f%% / SETUP %.1f%%", PREALERTE_PCT, SETUP_PCT)
    log.info("Confirm    : %.0fs dans la zone avant ENTRY READY", CONFIRM_DELAY_S)

    states: dict[str, MarketState] = {
        "BTCUSD": MarketState(symbol="BTCUSD", label="BTC"),
        "XAUUSD": MarketState(symbol="XAUUSD", label="GOLD"),
    }

    # Chargement initial des plans
    for symbol, state in states.items():
        state.plan = await asyncio.to_thread(_fetch_plan, symbol)
        log.info(
            "[%s] plan initial: fresh=%s entry=%s sl=%s",
            state.label, state.plan.fresh_now, state.plan.entry, state.plan.sl,
        )

    await asyncio.gather(
        _poll_bridge_loop(states),
        _binance_btc(states),
        _bybit_gold(states),
    )


if __name__ == "__main__":
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        log.info("Arrêt sur demande.")
        sys.exit(0)
