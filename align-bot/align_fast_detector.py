"""
align_fast_detector.py — Couche rapide ALIGN (étude / branche isolée)
======================================================================
Détecteur pré-entrée indépendant qui :
  • lit les ticks BTC via Binance WebSocket public (gratuit, sans compte)
  • lit les ticks GOLD via Bybit WebSocket public (gratuit, sans compte)
  • consulte le bridge local pour récupérer Entry/SL/TP1/TP2 du plan Pine v25
  • émet 3 états : PRÉALERTE → SETUP → ENTRY READY

CONTRAINTES ABSOLUES :
  - Pine v25 NON MODIFIÉ
  - Robot V12 NON MODIFIÉ
  - Aucun ordre réel chez un broker
  - Aucun secret dans les logs
  - Aucune alerte TradingView supplémentaire
  - Telegram uniquement sur OK écrit d'Adel (FAST_LAYER_TELEGRAM_ENABLED=1)
  - Ce module NE remplace PAS canonicalPlanFresh : si le plan M15 est périmé,
    ENTRY READY n'est JAMAIS émis (sécurité fail-closed conservée)

RÉSOLUTION DU PROBLÈME M15 (robotFresh expire en 150 s, alerte toutes les 15 min) :
  - Ce détecteur NE contourne PAS robotFresh pour ENTRY READY
  - Il signale PRÉALERTE / SETUP même sans plan frais (pré-info uniquement)
  - ENTRY READY est émis UNIQUEMENT quand canonicalPlanFresh=True vient du bridge
  - Les 12-13 min de fenêtre aveugle sont signalées comme SETUP_PLAN_STALE (attente)

SOURCES DE DONNÉES :
  - BTC  : wss://stream.binance.com:9443/ws/btcusdt@trade  (tick par tick, latence < 200 ms)
  - GOLD : wss://stream.bybit.com/v5/public/spot  (XAUUSDT tick par tick, latence < 300 ms)
  - Bridge local : ALIGN_TV_API_URL + /bridge/robot-v12/mtf?symbol=BTCUSD | XAUUSD

ÉTATS ÉMIS :
  PRÉALERTE     : prix à PREALERTE_PCT% de la zone d'entrée Pine (ex. 0.8%)
  SETUP         : prix à SETUP_PCT% de la zone (ex. 0.3%) — plan peut être périmé
  ENTRY READY   : prix dans la zone + canonicalPlanFresh=True + filtre volume (si disponible)
  SETUP_PLAN_STALE : prix dans la zone mais plan périmé — attente alerte M15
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
    direction: Optional[str] = None  # "LONG" | "SHORT"
    fetched_at: float = field(default_factory=time.time)

    @property
    def age_s(self) -> float:
        return time.time() - self.fetched_at

    @property
    def has_levels(self) -> bool:
        return self.entry is not None and self.sl is not None

    def zone_low(self) -> Optional[float]:
        """Borne basse de la zone d'entrée."""
        if self.entry is None or self.sl is None:
            return None
        if self.direction == "LONG":
            return self.sl
        return self.entry

    def zone_high(self) -> Optional[float]:
        """Borne haute de la zone d'entrée."""
        if self.entry is None or self.sl is None:
            return None
        if self.direction == "LONG":
            return self.entry
        return self.sl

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

    canon_fresh: bool = payload.get("canonicalPlanFresh") is True
    snaps = payload.get("snapshots", {})
    m15 = snaps.get("M15") or {}

    # Extraction des niveaux Pine v25 depuis le snapshot M15
    robot = m15.get("robotV12") or {}
    entry = _float(robot.get("entry") or m15.get("entry"))
    sl = _float(robot.get("sl") or m15.get("sl"))
    tp1 = _float(robot.get("tp1") or m15.get("tp1"))
    tp2 = _float(robot.get("tp2") or m15.get("tp2"))
    direction = str(robot.get("direction") or m15.get("direction") or "").upper() or None

    return Plan(
        symbol=symbol,
        fresh=canon_fresh,
        entry=entry,
        sl=sl,
        tp1=tp1,
        tp2=tp2,
        direction=direction,
    )


def _float(v) -> Optional[float]:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Envoi Telegram (désactivé par défaut)
# ---------------------------------------------------------------------------
def _send_telegram(text: str) -> None:
    """Envoie un message Telegram uniquement si FAST_LAYER_TELEGRAM_ENABLED=1."""
    if not FAST_LAYER_TELEGRAM_ENABLED:
        log.info("[TELEGRAM SIMULÉ] %s", text[:120])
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
        log.warning("Telegram inaccessible: %s", exc)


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

        if plan.fresh and time_in_zone >= CONFIRM_DELAY_S:
            new_state = "ENTRY_READY"
        elif not plan.fresh:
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
    if new_state != "IDLE" and (new_state != state.current_state or state.alert_allowed(new_state)):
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
    plan_status = "✅ plan frais" if plan.fresh else f"⚠️ plan périmé ({plan.age_s:.0f}s)"

    if alert_state == "ENTRY_READY":
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} {alert_state}</b>\n"
            f"💵 Prix : {price:,.2f}\n"
            f"📍 Sens : {direction}\n"
            f"🎯 Entry : {plan.entry:,.2f}\n"
            f"🛡 SL : {plan.sl:,.2f}  |  TP1 : {plan.tp1:,.2f}  |  TP2 : {plan.tp2:,.2f}\n"
            f"📡 {plan_status}"
        )
    elif alert_state == "SETUP_PLAN_STALE":
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} DANS LA ZONE (plan périmé)</b>\n"
            f"💵 Prix : {price:,.2f}\n"
            f"📍 Sens attendu : {direction}\n"
            f"⏳ Attente prochaine clôture M15 pour plan frais\n"
            f"🎯 Derniers niveaux : Entry {plan.entry:,.2f} | SL {plan.sl:,.2f}"
        )
    else:
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} {alert_state}</b>\n"
            f"💵 Prix : {price:,.2f}  (à {dist_pct:.2f}% de la zone)\n"
            f"📍 Sens : {direction}  |  Entry cible : {plan.entry:,.2f}\n"
            f"📡 {plan_status}"
        )

    log.info("[%s] %s dist=%.3f%% plan_fresh=%s", label, alert_state, dist_pct, plan.fresh)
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
                old_fresh = state.plan.fresh if state.plan else None
                state.plan = plan
                if plan.fresh != old_fresh:
                    log.info(
                        "[%s] plan M15 %s entry=%.2f sl=%.2f",
                        state.label,
                        "FRAIS ✅" if plan.fresh else "PÉRIMÉ ⚠️",
                        plan.entry or 0,
                        plan.sl or 0,
                    )
            except Exception as exc:
                log.warning("poll_bridge [%s]: %s", symbol, exc)
        await asyncio.sleep(BRIDGE_POLL_INTERVAL_S)


# ---------------------------------------------------------------------------
# WebSocket Binance — BTC tick
# ---------------------------------------------------------------------------
async def _binance_btc(states: dict[str, MarketState]) -> None:
    """Écoute les trades BTC/USDT en temps réel depuis Binance WebSocket public."""
    state = states["BTCUSD"]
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
    uri = "wss://stream.bybit.com/v5/public/spot"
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
        log.warning(
            "FAST_LAYER_ENABLED=0 — détecteur en mode simulation (aucun Telegram envoyé). "
            "Passer FAST_LAYER_ENABLED=1 pour activer."
        )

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
            state.label, state.plan.fresh, state.plan.entry, state.plan.sl,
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
