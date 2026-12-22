"""
align_fast_detector.py — Couche rapide ALIGN (étude / branche isolée)
======================================================================
Détecteur pré-entrée indépendant :
  • ticks BTCUSDT via Bybit WebSocket public
  • ticks XAUUSDT via Bybit WebSocket public
  • niveaux et zone d'entrée exclusivement issus du plan Pine v25 transmis par le bridge
  • veille indicateurs M1/M3/M5/M15 et retournement Pine avant plan complet
  • états INDICATOR_WATCH / REVERSAL_WATCH → PRÉALERTE → SETUP → ENTRY READY

GARDE-FOUS :
  - Pine v25 et ROBOT V12 restent inchangés.
  - Aucun ordre broker réel.
  - Aucune alerte TradingView supplémentaire.
  - Telegram reste désactivé tant que FAST_LAYER_TELEGRAM_ENABLED=0.
  - FAST_LAYER_ENABLED=0 arrête le détecteur immédiatement.
  - ENTRY READY exige bridge globalement sain, canonicalPlanFresh, entryTriggered,
    zone Pine valide, sens LONG/SHORT cohérent, R/R minimum et confirmation 3 s.
  - Les veilles indicateurs sont non actionnables et exigent des snapshots MTF frais.
  - Un plan M15 périmé peut uniquement produire une pré-information SETUP_PLAN_STALE.
  - Une erreur de lecture invalide le plan en cache ; aucun ancien niveau ne reste frais.

SOURCES :
  - BTC : Bybit BTCUSDT ; symbole interne bridge BTCUSD.
  - GOLD : Bybit XAUUSDT ; symbole interne bridge XAUUSD.
  - Le prix externe est explicitement identifié comme tel dans chaque alerte.
  - Entry, SL, TP1, TP2, entryZoneLow et entryZoneHigh viennent du bridge Pine v25.

INTÉGRATION :
  - Le worker principal démarre ce détecteur dans un thread dédié.
  - Les événements sont remis au routeur Telegram principal via on_event.
  - Aucun jeton Telegram ni envoi direct n'est utilisé par la production.
  - ENTRY READY conserve les contrôles canoniques Pine M15 et le R/R minimal.
"""
 
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone
import urllib.parse
import urllib.request

import align_zones_stops
from collections import deque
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
# Journal JSONL de chaque alerte (une ligne par événement). Désactivé si la variable est vide.
ALIGN_JOURNAL_PATH: str = os.environ.get("ALIGN_JOURNAL_PATH", "")
FAST_LAYER_TELEGRAM_ENABLED: bool = os.environ.get("FAST_LAYER_TELEGRAM_ENABLED", "0") == "1"
TELEGRAM_BOT_TOKEN: str = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID: str = os.environ.get("TELEGRAM_CHAT_ID", "")

# Seuils de détection (configurables sans toucher au code)
# Seuils adaptatifs à la largeur de la zone Pine ; planchers en % du prix pour les zones très étroites.
PREALERTE_ZONE_MULT: float = float(os.environ.get("FAST_PREALERTE_ZONE_MULT", "2.5"))
SETUP_ZONE_MULT: float = float(os.environ.get("FAST_SETUP_ZONE_MULT", "0.75"))
PREALERTE_MIN_PCT: float = float(os.environ.get("FAST_PREALERTE_MIN_PCT", "0.025"))
SETUP_MIN_PCT: float = float(os.environ.get("FAST_SETUP_MIN_PCT", "0.008"))
CONFIRM_DELAY_S: float = float(os.environ.get("FAST_CONFIRM_DELAY_S", "3")) # secondes dans la zone avant ENTRY READY

# Intervalle de rafraîchissement du plan bridge (toutes les N secondes)
BRIDGE_POLL_INTERVAL_S: float = float(os.environ.get("FAST_BRIDGE_POLL_S", "10"))

# Anti-flood : pas deux alertes du même type pour le même marché en moins de N secondes
ALERT_COOLDOWN_S: float = float(os.environ.get("FAST_ALERT_COOLDOWN_S", "60"))
INDICATOR_WATCH_COOLDOWN_S: float = float(os.environ.get("FAST_INDICATOR_WATCH_COOLDOWN_S", "900"))
# Préalerte « ça monte / ça baisse » : muette quand le prix repart déjà dans l'autre sens.
INDICATOR_WATCH_REBOND_FENETRE_S: float = 600.0
INDICATOR_WATCH_REBOND_PCT = {"BTCUSD": 0.15, "XAUUSD": 0.12}
ENTRY_READY_COOLDOWN_S: float = float(os.environ.get("FAST_ENTRY_READY_COOLDOWN_S", "1800"))
ENTRY_READY_MIN_RR: float = float(os.environ.get("ENTRY_READY_MIN_RR", "2.0"))
PLAN_FRESH_MAX_AGE_S: float = float(os.environ.get("FAST_PLAN_MAX_AGE_S", "150"))
RETRACEMENT_MAX_AGE_S: float = float(os.environ.get("FAST_RETRACEMENT_MAX_AGE_S", "600"))

# Surveillance indépendante de la géométrie Pine : mouvements rapides observés sur les ticks,
# même lorsqu'aucun plan Entry/SL/TP n'est encore disponible.
MARKET_ACTIVITY_WINDOW_S: float = float(os.environ.get("FAST_MARKET_ACTIVITY_WINDOW_S", "60"))
MARKET_ACTIVITY_MIN_TICKS: int = int(os.environ.get("FAST_MARKET_ACTIVITY_MIN_TICKS", "6"))
MARKET_ACTIVITY_MIN_COVERAGE_S: float = float(os.environ.get("FAST_MARKET_ACTIVITY_MIN_COVERAGE_S", "8"))
MARKET_ACTIVITY_COOLDOWN_S: float = float(os.environ.get("FAST_MARKET_ACTIVITY_COOLDOWN_S", "180"))
MARKET_ACTIVITY_RESET_RATIO: float = float(os.environ.get("FAST_MARKET_ACTIVITY_RESET_RATIO", "0.55"))
# Marché agité qui ne revient jamais au calme : le verrou d'épisode ne doit pas masquer un choc bien plus fort.
# Un nouveau choc est annoncé s'il atteint ESCALATION_RATIO × le seuil ET dépasse d'au moins ESCALATION_STEP
# l'amplitude déjà annoncée (le même choc n'est jamais répété) ; le cooldown reste appliqué.
MARKET_ACTIVITY_ESCALATION_RATIO: float = float(os.environ.get("FAST_MARKET_ACTIVITY_ESCALATION_RATIO", "2.0"))
MARKET_ACTIVITY_ESCALATION_STEP: float = float(os.environ.get("FAST_MARKET_ACTIVITY_ESCALATION_STEP", "1.25"))
# Un sens (haussier / baissier) n'est annoncé que si le mouvement est surtout à sens unique : la variation nette doit
# représenter au moins cette part de l'amplitude. Sinon « forte agitation, sens non confirmé » (plus de va-et-vient).
MARKET_ACTIVITY_DIRECTION_MIN_SHARE: float = float(os.environ.get("FAST_MARKET_ACTIVITY_DIRECTION_SHARE", "0.5"))
MARKET_ACTIVITY_THRESHOLDS_PCT = {
    "BTCUSD": float(os.environ.get("FAST_MARKET_ACTIVITY_BTC_RANGE_PCT", "0.25")),
    "XAUUSD": float(os.environ.get("FAST_MARKET_ACTIVITY_GOLD_RANGE_PCT", "0.20")),
}
MARKET_ACTIVITY_DIRECTION_MIN_PCT = {
    "BTCUSD": float(os.environ.get("FAST_MARKET_ACTIVITY_BTC_DIRECTION_PCT", "0.03")),
    "XAUUSD": float(os.environ.get("FAST_MARKET_ACTIVITY_GOLD_DIRECTION_PCT", "0.05")),
}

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
    entry_mtf_confluence: bool = False  # M1/M3/M5 clôturées fraîches dans le sens du plan M15
    m1_direction: Optional[float] = None
    m3_direction: Optional[float] = None
    m5_direction: Optional[float] = None
    m1_fresh: bool = False
    m3_fresh: bool = False
    m5_fresh: bool = False
    confirmed: bool = False
    price_on_decision_side: bool = False
    strategy: str = ""
    entry_timeframe: str = ""
    active_timeframe: str = ""
    tv_price: Optional[float] = None
    active_feed_fresh: bool = False
    candidate_only: bool = False
    candidate_score: Optional[float] = None
    source_signal: str = "WAIT"
    pine_verdict: str = ""
    long_score: Optional[float] = None
    short_score: Optional[float] = None
    bridge_snapshot_fresh: bool = False
    strategy_valid: bool = False
    geometry_valid: bool = False
    m15_direction: Optional[float] = None
    m15_fresh: bool = False
    h1_direction: Optional[float] = None
    h4_direction: Optional[float] = None
    h1_fresh: bool = False
    h4_fresh: bool = False
    anticipation: str = "AUCUNE"
    rsi_state: str = "NORMAL"
    volume_state: str = "INDISPONIBLE"
    rsi_1m: Optional[float] = None
    rsi_3m: Optional[float] = None
    rsi_5m: Optional[float] = None
    rsi_15m: Optional[float] = None
    # Zone M15 « veille » (information seule, jamais Entry/SL/TP) : publiée par le bridge quand le plan Pine
    # est valide mais non confirmé et sans candidat. Absente de la signature des événements (anti-doublon).
    watch_zone_low: Optional[float] = None
    watch_zone_high: Optional[float] = None
    watch_direction: Optional[str] = None
    # Ligne blanche de l'indicateur (clôture au-delà de ce niveau = déclencheur) pour la veille : information seule.
    watch_decision: Optional[float] = None
    # Zones de retracement 1h / 4h du Pine (information seule) : ((« H1 », bas, haut), (« H4 », bas, haut)). Vide hors veille.
    watch_zones_ut: tuple = ()
    # Zones structurelles 1h / 4h du Pine (FVG, order block, résistance, support ; information seule, jamais Entry/SL/TP) :
    # ((« H1 », « up|dn|in », bas, haut, type 1..4), ...). Publiées avec un snapshot frais ; absentes de la signature des événements.
    zones_struct: tuple = ()
    # Ligne blanche du plan Pine (entryDecision), seulement si elle est strictement dans la zone d'entrée ; sinon None.
    decision: Optional[float] = None
    macro_bull: Optional[float] = None
    macro_bear: Optional[float] = None
    fetched_at: float = field(default_factory=time.time)

    @property
    def retracement_pullback(self) -> bool:
        """M1 et M3 clôturées corrigent ensemble contre le plan SCALPING canonique M15."""
        plan_direction = 1 if self.direction == "LONG" else -1 if self.direction == "SHORT" else None
        return bool(
            plan_direction is not None
            and self.strategy == "SCALPING"
            and self.entry_timeframe == "M1"
            and self.m1_fresh and self.m3_fresh
            and self.m1_direction == -plan_direction
            and self.m3_direction == -plan_direction
        )

    @property
    def retracement_resume_confirmed(self) -> bool:
        """M1 + M3 ont repris le sens M15 ; un M5 frais opposé interdit le signal."""
        plan_direction = 1 if self.direction == "LONG" else -1 if self.direction == "SHORT" else None
        m5_supports = (
            not self.m5_fresh
            or self.m5_direction in (0, plan_direction)
        )
        return bool(
            plan_direction is not None
            and self.strategy == "SCALPING"
            and self.entry_timeframe == "M1"
            and self.m1_fresh and self.m3_fresh
            and self.m1_direction == plan_direction
            and self.m3_direction == plan_direction
            and m5_supports
        )

    @property
    def age_s(self) -> float:
        # fetched_at est reconstruit depuis robotAgeMs, pas depuis le dernier poll HTTP.
        return max(0.0, time.time() - self.fetched_at) if self.fetched_at > 0 else float("inf")

    @property
    def fresh_now(self) -> bool:
        return self.fresh and self.age_s <= PLAN_FRESH_MAX_AGE_S

    @property
    def watch_zone_now(self) -> bool:
        """Zone M15 de veille exploitable maintenant : snapshot frais, âge borné, sens et bornes valides.
        Information « où attendre » uniquement : n'ouvre aucune entrée et n'expose ni Entry, ni SL, ni TP."""
        return bool(
            self.bridge_snapshot_fresh
            and self.age_s <= PLAN_FRESH_MAX_AGE_S
            and self.watch_direction in {"LONG", "SHORT"}
            and self.watch_zone_low is not None and self.watch_zone_high is not None
            and 0 < self.watch_zone_low < self.watch_zone_high
        )

    @property
    def has_levels(self) -> bool:
        if (None in (self.entry, self.sl, self.tp1, self.entry_low, self.entry_high)
                or self.direction not in {"LONG", "SHORT"}):
            return False
        if (min(self.entry, self.sl, self.tp1, self.entry_low, self.entry_high) <= 0
                or (self.tp2 is not None and self.tp2 <= 0)
                or not (0 < self.entry_low < self.entry_high and self.entry_low <= self.entry <= self.entry_high)):
            return False
        if self.direction == "LONG":
            return self.sl < self.entry < self.tp1 and (self.tp2 is None or self.tp2 > self.tp1)
        return self.tp1 < self.entry < self.sl and (self.tp2 is None or self.tp2 < self.tp1)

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

    def distance_abs(self, price: float) -> Optional[float]:
        """Distance absolue au bord le plus proche de la zone Pine."""
        low, high = self.zone_low(), self.zone_high()
        if low is None or high is None:
            return None
        return max(low - price, price - high, 0.0)

    def proximity_thresholds(self, price: float) -> tuple[float, float]:
        """Seuils SETUP/PRÉALERTE proportionnels à la zone, avec un plancher anti-zone minuscule."""
        width = max((self.entry_high or 0) - (self.entry_low or 0), abs(self.entry or price) * 0.00005)
        setup = max(width * SETUP_ZONE_MULT, abs(price) * SETUP_MIN_PCT / 100)
        prealert = max(width * PREALERTE_ZONE_MULT, abs(price) * PREALERTE_MIN_PCT / 100)
        setup = min(setup, abs(price) * 0.002)
        prealert = min(max(setup, prealert), abs(price) * 0.005)
        return setup, max(setup, prealert)

    def distance_pct(self, price: float) -> Optional[float]:
        """Distance en % du prix au bord le plus proche de la zone d'entrée (0 = dans la zone)."""
        distance = self.distance_abs(price)
        if distance is None or price <= 0:
            return None
        return distance / price * 100


@dataclass
class MarketState:
    """État interne pour un marché (BTC ou GOLD)."""
    symbol: str           # "BTCUSD" | "XAUUSD"
    label: str            # "BTC" | "GOLD"
    plan: Optional[Plan] = None
    last_price: Optional[float] = None
    last_tick_at: float = 0.0
    # Historique borné des ticks pour détecter les impulsions sans dépendre d'un plan Pine.
    recent_ticks: deque = field(default_factory=deque)
    market_activity_active: bool = False
    last_market_activity_at: float = 0.0
    market_activity_announced_range_pct: float = 0.0
    # Suivi de confirmation ENTRY READY
    in_zone_since: Optional[float] = None
    # Mémoire d'un retracement propre à un plan M15, distincte du déclencheur Pine.
    retracement_plan_key: Optional[tuple] = None
    retracement_seen_at: Optional[float] = None
    retracement_alerted: bool = False
    entry_trigger_source: str = "PINE"
    watch_prices: deque = field(default_factory=deque)   # (heure, prix) des 10 dernières minutes
    # Anti-flood par état
    last_alert_at: dict = field(default_factory=dict)
    current_state: str = "IDLE"   # IDLE | INDICATOR_WATCH | REVERSAL_WATCH | RETRACEMENT_WATCH | PREALERTE | SETUP | LINE_TOUCH | MTF_TOUCH | SETUP_PLAN_STALE | ENTRY_READY
    feed_source: str = "flux externe"
    on_event: object = None

    def _alert_key(self, state: str) -> str:
        plan = self.plan
        if plan is None:
            return state
        if state == "INDICATOR_WATCH":
            # Une seule préalerte par sens : les niveaux et l'unité active bougent sans rien changer au message.
            return state + ":" + str(plan.m15_direction)
        signature = (
            plan.candidate_only, plan.direction, plan.entry, plan.sl, plan.tp1, plan.tp2,
            plan.entry_low, plan.entry_high, plan.entry_timeframe,
            plan.anticipation, plan.m15_direction, plan.h1_direction, plan.h4_direction,
            plan.m1_direction, plan.m3_direction, plan.m5_direction,
            None if state == "RETRACEMENT" else plan.active_timeframe,
        )
        return state + ":" + ":".join(str(value) for value in signature)

    def alert_allowed(self, state: str) -> bool:
        key = self._alert_key(state)
        # Compatibilité avec les cooldowns créés avant l'introduction de la clé par plan.
        last = self.last_alert_at.get(key, self.last_alert_at.get(state, 0.0))
        cooldown = (
            ENTRY_READY_COOLDOWN_S if state == "ENTRY_READY"
            else INDICATOR_WATCH_COOLDOWN_S if state in {"INDICATOR_WATCH", "REVERSAL_WATCH", "RETRACEMENT_WATCH"}
            else ALERT_COOLDOWN_S
        )
        return time.time() - last > cooldown

    def record_alert(self, state: str) -> None:
        self.last_alert_at[self._alert_key(state)] = time.time()


# ---------------------------------------------------------------------------
# Lecture du plan depuis le bridge local
# ---------------------------------------------------------------------------
def _fetch_plan(symbol: str) -> Plan:
    """Lit le plan canonique M15 et valide le contrat bridge avant toute alerte."""
    if symbol not in {"BTCUSD", "XAUUSD"} or not ALIGN_TV_API_URL or not ALIGN_TV_READ_TOKEN:
        return Plan(symbol=symbol, fresh=False)
    url = ALIGN_TV_API_URL + "/bridge/robot-v12/mtf?symbol=" + urllib.parse.quote(symbol)
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + ALIGN_TV_READ_TOKEN,
            "User-Agent": "ALIGN-FastDetector/1.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode())
    except Exception as exc:
        log.warning("bridge inaccessible [%s] (%s)", symbol, type(exc).__name__)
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

    active_tf = str(payload.get("activeTimeframe") or "").upper()
    active_snap = snaps.get(active_tf) if active_tf else None
    raw_signal = str(robot.get("signal") or "").upper()
    source_signal = raw_signal if raw_signal in {"LONG", "SHORT"} else "WAIT"
    pine_verdict = " ".join(str(robot.get("verdict") or "").split())[:120]
    long_score = _float(robot.get("long_score"))
    short_score = _float(robot.get("short_score"))
    candidate = robot.get("candidatePlan")
    candidate_only = raw_signal not in {"LONG", "SHORT"} and isinstance(candidate, dict)
    plan_data = candidate if candidate_only else robot
    strategy = str(plan_data.get("strategy") or robot.get("strategy") or "").upper()
    entry_tf = str(plan_data.get("entryTimeframe") or robot.get("entryTimeframe") or "").upper()
    expected_tf = {"SCALPING": "M1", "DAY": "M5", "SWING": "H1"}.get(strategy)
    direction = (
        str(plan_data.get("direction") or "").upper()
        if candidate_only else raw_signal
    )
    if direction not in {"LONG", "SHORT"}:
        direction = None
    direction_value = 1 if direction == "LONG" else -1 if direction == "SHORT" else None
    micro_snapshots = {
        tf: snaps.get(tf) if isinstance(snaps.get(tf), dict) else {}
        for tf in ("M1", "M3", "M5")
    }
    m15_direction = _float(m15.get("direction"))
    m15_fresh = m15.get("fresh") is True
    higher_snapshots = {
        tf: snaps.get(tf) if isinstance(snaps.get(tf), dict) else {}
        for tf in ("H1", "H4")
    }
    higher_fresh = {tf: higher_snapshots[tf].get("fresh") is True for tf in ("H1", "H4")}
    higher_directions = {
        tf: _float(higher_snapshots[tf].get("direction")) if higher_fresh[tf] else None
        for tf in ("H1", "H4")
    }
    micro_fresh = {
        tf: micro_snapshots[tf].get("fresh") is True
        for tf in ("M1", "M3", "M5")
    }
    micro_directions = {
        tf: _float(micro_snapshots[tf].get("direction")) if micro_fresh[tf] else None
        for tf in ("M1", "M3", "M5")
    }
    mtf_directions = [
        micro_directions[tf]
        for tf in ("M1", "M3", "M5")
        if micro_fresh[tf]
    ]
    aligned_mtf_count = sum(value == direction_value for value in mtf_directions) if direction_value is not None else 0
    opposed_mtf_count = sum(value == -direction_value for value in mtf_directions) if direction_value is not None else 0
    # A non-actionable watch may use 2/3 closed aligned frames when the third
    # is neutral or stale; a fresh opposing frame still cancels confluence.
    entry_mtf_confluence = bool(direction_value is not None and aligned_mtf_count >= 2 and opposed_mtf_count == 0)

    entry = _float(plan_data.get("entry"))
    sl = _float(plan_data.get("sl"))
    tp1 = _float(plan_data.get("tp1") if plan_data.get("tp1") not in (None, "") else plan_data.get("tp"))
    tp2 = _float(plan_data.get("tp2"))
    entry_low = _float(plan_data.get("entryZoneLow"))
    entry_high = _float(plan_data.get("entryZoneHigh"))
    decision = _float(plan_data.get("entryDecision"))
    tv_price = _float(active_snap.get("price")) if isinstance(active_snap, dict) else None

    confirmed = (
        not candidate_only
        and m15.get("confirmed") is True
        and robot.get("confirmed") is True
        and plan_data.get("confirmed") is True
    )
    price_on_decision_side = (
        decision is not None and tv_price is not None
        and entry_low is not None and entry_high is not None
        and entry_low <= tv_price <= entry_high and direction in {"LONG", "SHORT"}
        and (tv_price >= decision if direction == "LONG" else tv_price <= decision)
    )
    geometry_ok = False
    if (None not in (entry, sl, tp1, entry_low, entry_high, decision)
            and min(entry, sl, tp1, entry_low, entry_high, decision) > 0
            and (tp2 is None or tp2 > 0) and direction in {"LONG", "SHORT"}):
        if direction == "LONG":
            geometry_ok = sl < entry < tp1 and (tp2 is None or tp2 > tp1) and sl < decision
        else:
            geometry_ok = tp1 < entry < sl and (tp2 is None or tp2 < tp1) and sl > decision
        geometry_ok = geometry_ok and 0 < entry_low < entry_high and entry_low <= entry <= entry_high
        geometry_ok = geometry_ok and entry_low < decision < entry_high

    bar = {
        key: _float(robot.get(source))
        for key, source in (
            ("open", "entryBarOpen"), ("high", "entryBarHigh"),
            ("low", "entryBarLow"), ("close", "entryBarClose"),
        )
    }
    bar_time = _float(robot.get("entryBarTime"))
    bar_ok = (
        all(value is not None and value > 0 for value in bar.values()) and bar_time is not None and bar_time > 0
        and bar["low"] <= min(bar["open"], bar["close"])
        and max(bar["open"], bar["close"]) <= bar["high"]
    )
    retested = bool(
        bar_ok and entry_low is not None and entry_high is not None
        and bar["high"] >= entry_low and bar["low"] <= entry_high
    )
    candle_trigger = bool(
        bar_ok and decision is not None and direction in {"LONG", "SHORT"}
        and (bar["close"] > decision if direction == "LONG" else bar["close"] < decision)
    )
    candle_before_stop = bool(
        bar_ok and sl is not None and direction in {"LONG", "SHORT"}
        and (bar["close"] > sl if direction == "LONG" else bar["close"] < sl)
    )
    active_feed_fresh = payload.get("activeTimeframeFresh") is True
    entry_triggered = bool(
        not candidate_only and robot.get("entryTriggered") is True and confirmed and geometry_ok
        and retested and candle_trigger and candle_before_stop
        and price_on_decision_side and active_feed_fresh
    )

    robot_age_ms = _float(m15.get("robotAgeMs"))
    if robot_age_ms is None:
        updated_at = _float(m15.get("robotUpdatedAt"))
        robot_age_ms = max(0.0, time.time() * 1000 - updated_at) if updated_at else None
    if robot_age_ms is not None and robot_age_ms < 0:
        robot_age_ms = None
    fetched_at = time.time() - robot_age_ms / 1000 if robot_age_ms is not None else 0.0

    active_ok = (
        active_tf in {"M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1"}
        and isinstance(active_snap, dict) and active_snap.get("fresh") is True
        and tv_price is not None and tv_price > 0
    )
    strategy_ok = (
        str(plan_data.get("planTimeframe") or robot.get("planTimeframe") or "").upper() == "M15"
        and expected_tf is not None and entry_tf == expected_tf
    )
    # Séparer la fraîcheur du transport/snapshot de l'existence d'un vrai plan.
    # WAIT sans niveaux n'est pas un snapshot périmé : il reste non exploitable pour les alertes.
    snapshot_fresh = (
        payload.get("canonicalPlanFresh") is True
        and m15.get("fresh") is True and m15.get("robotFresh") is True
        and active_ok
    )
    # Ne pas exiger les 12 snapshots MTF frais pour un préavis basé sur le plan M15.
    # L'entrée finale exige en plus un flux actif TradingView frais (active_feed_fresh).
    canon_fresh = snapshot_fresh and strategy_ok and geometry_ok

    # Zone M15 « veille » : seulement si le snapshot est frais et la stratégie cohérente (fail-closed).
    watch_low = watch_high = None
    watch_direction = None
    watch_zones_ut = ()
    watch_decision = None
    zone_watch = robot.get("zoneWatch")
    if isinstance(zone_watch, dict) and snapshot_fresh and strategy_ok:
        w_low, w_high = _float(zone_watch.get("entryZoneLow")), _float(zone_watch.get("entryZoneHigh"))
        w_dir = str(zone_watch.get("direction") or "").upper()
        if (w_low is not None and w_high is not None and 0 < w_low < w_high
                and w_dir in {"LONG", "SHORT"}
                and str(zone_watch.get("planTimeframe") or "").upper() == "M15"
                and zone_watch.get("confirmed") is False):
            watch_low, watch_high, watch_direction = w_low, w_high, w_dir
            w_decision = _float(zone_watch.get("entryDecision"))
            if w_decision is not None and w_low < w_decision < w_high:
                watch_decision = w_decision
            raw_zones = zone_watch.get("zonesUt")
            if isinstance(raw_zones, dict):
                for ut in ("H1", "H4"):
                    pair = raw_zones.get(ut)
                    if isinstance(pair, (list, tuple)) and len(pair) == 2:
                        z_low, z_high = _float(pair[0]), _float(pair[1])
                        if z_low is not None and z_high is not None and 0 < z_low < z_high:
                            watch_zones_ut += ((ut, z_low, z_high),)

    zones_struct = ()
    raw_struct = robot.get("zonesStruct")
    if isinstance(raw_struct, dict) and snapshot_fresh and strategy_ok:
        for ut in ("H1", "H4"):
            bloc = raw_struct.get(ut)
            if not isinstance(bloc, dict):
                continue
            for cote in ("up", "dn", "in"):
                item = bloc.get(cote)
                if isinstance(item, (list, tuple)) and len(item) == 3:
                    z_low, z_high, z_kind = _float(item[0]), _float(item[1]), _float(item[2])
                    if (z_low is not None and z_high is not None and z_kind in (1, 2, 3, 4)
                            and 0 < z_low < z_high):
                        zones_struct += ((ut, cote, z_low, z_high, int(z_kind)),)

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
        entry_triggered=entry_triggered,
        entry_mtf_confluence=entry_mtf_confluence,
        m1_direction=micro_directions["M1"],
        m3_direction=micro_directions["M3"],
        m5_direction=micro_directions["M5"],
        m1_fresh=micro_fresh["M1"],
        m3_fresh=micro_fresh["M3"],
        m5_fresh=micro_fresh["M5"],
        confirmed=confirmed and geometry_ok,
        price_on_decision_side=price_on_decision_side,
        strategy=strategy,
        entry_timeframe=entry_tf,
        active_timeframe=active_tf,
        tv_price=tv_price,
        active_feed_fresh=active_feed_fresh,
        candidate_only=candidate_only,
        candidate_score=_float(candidate.get("score")) if candidate_only else None,
        source_signal=source_signal,
        pine_verdict=pine_verdict,
        long_score=long_score,
        short_score=short_score,
        bridge_snapshot_fresh=snapshot_fresh,
        strategy_valid=strategy_ok,
        geometry_valid=geometry_ok,
        m15_direction=m15_direction,
        m15_fresh=m15_fresh,
        h1_direction=higher_directions["H1"],
        h4_direction=higher_directions["H4"],
        h1_fresh=higher_fresh["H1"],
        h4_fresh=higher_fresh["H4"],
        anticipation=str(robot.get("anticipation") or "AUCUNE").upper(),
        rsi_state=str(robot.get("rsi_etat") or "NORMAL").upper(),
        volume_state=str(robot.get("volume_etat") or "INDISPONIBLE").upper(),
        rsi_1m=_float(robot.get("rsi_1m")),
        rsi_3m=_float(micro_snapshots["M3"].get("rsi")),
        rsi_5m=_float(robot.get("rsi_5m")),
        rsi_15m=_float(robot.get("rsi_15m")),
        watch_zone_low=watch_low,
        watch_zone_high=watch_high,
        watch_direction=watch_direction,
        watch_zones_ut=watch_zones_ut,
        watch_decision=watch_decision,
        zones_struct=zones_struct,
        decision=decision if (decision is not None and entry_low is not None and entry_high is not None
                              and 0 < entry_low < decision < entry_high) else None,
        macro_bull=_float(robot.get("macro_bull")),
        macro_bear=_float(robot.get("macro_bear")),
        fetched_at=fetched_at,
    )


def _float(v) -> Optional[float]:
    try:
        number = float(v) if v is not None else None
        return number if number is not None and math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _heure_paris(ts: Optional[float] = None) -> str:
    """Heure locale Paris HH:MM:SS d'un horodatage Unix (repli UTC+1 si tzdata absent)."""
    moment = time.time() if ts is None else ts
    try:
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(moment, ZoneInfo("Europe/Paris")).strftime("%H:%M:%S")
    except Exception:
        return datetime.fromtimestamp(moment, timezone(timedelta(hours=1))).strftime("%H:%M:%S")


def _record_market_activity(state: MarketState, price: float, now: Optional[float] = None) -> bool:
    """Annonce une impulsion réellement observée sur les ticks, même sans plan Pine exploitable."""
    value = _float(price)
    if value is None or value <= 0:
        return False

    now = time.time() if now is None else _float(now)
    if now is None:
        return False

    ticks = state.recent_ticks
    if ticks and now < ticks[-1][0]:
        return False  # Ignore les ticks hors ordre plutôt que de fausser le calcul.
    ticks.append((now, value))

    cutoff = now - MARKET_ACTIVITY_WINDOW_S
    while ticks and ticks[0][0] < cutoff:
        ticks.popleft()

    if len(ticks) < MARKET_ACTIVITY_MIN_TICKS:
        return False
    coverage_s = ticks[-1][0] - ticks[0][0]
    if coverage_s < MARKET_ACTIVITY_MIN_COVERAGE_S:
        return False

    reference = ticks[0][1]
    if reference <= 0:
        return False
    prices = [item[1] for item in ticks]
    range_pct = (max(prices) - min(prices)) / reference * 100.0
    threshold = MARKET_ACTIVITY_THRESHOLDS_PCT.get(state.symbol)
    if threshold is None or threshold <= 0:
        return False

    # Réarme seulement après un vrai retour au calme dans la fenêtre glissante.
    if range_pct < threshold * MARKET_ACTIVITY_RESET_RATIO:
        state.market_activity_active = False
        state.market_activity_announced_range_pct = 0.0
        return False
    if range_pct < threshold:
        return False
    if state.market_activity_active:
        # Épisode déjà verrouillé (marché agité, jamais revenu au calme) : seul un choc nettement plus fort passe.
        escalation = max(
            threshold * MARKET_ACTIVITY_ESCALATION_RATIO,
            state.market_activity_announced_range_pct * MARKET_ACTIVITY_ESCALATION_STEP,
        )
        if range_pct < escalation:
            return False

    # Verrouiller l'épisode avant le cooldown évite de répéter le même choc à chaque tick.
    state.market_activity_active = True
    if now - state.last_market_activity_at < MARKET_ACTIVITY_COOLDOWN_S:
        return False

    net_change_pct = (ticks[-1][1] - reference) / reference * 100.0
    direction_threshold = MARKET_ACTIVITY_DIRECTION_MIN_PCT.get(state.symbol, 0.0)
    sens_unique = abs(net_change_pct) >= range_pct * MARKET_ACTIVITY_DIRECTION_MIN_SHARE
    if net_change_pct >= direction_threshold and sens_unique:
        direction = "HAUSSIER"
    elif net_change_pct <= -direction_threshold and sens_unique:
        direction = "BAISSIER"
    else:
        direction = "INDECIS"

    state.last_market_activity_at = now
    state.market_activity_announced_range_pct = range_pct
    event = {
        "market": state.label,
        "symbol": state.symbol,
        "state": "MARKET_ACTIVE",
        "price": value,
        "feed_source": state.feed_source,
        "activity_window_s": MARKET_ACTIVITY_WINDOW_S,
        "activity_range_pct": range_pct,
        "net_change_pct": net_change_pct,
        "impulse_direction": direction,
        "sample_count": len(ticks),
        "plan": state.plan,
    }
    log.info(
        "[%s] MARKET_ACTIVE range=%.3f%% net=%.3f%% direction=%s ticks=%d",
        state.label, range_pct, net_change_pct, direction, len(ticks),
    )
    if callable(state.on_event):
        try:
            state.on_event(event)
        except Exception as exc:
            log.warning("market activity callback failed [%s] (%s)", state.label, type(exc).__name__)
    else:
        impulse = {
            "HAUSSIER": "impulsion haussière",
            "BAISSIER": "impulsion baissière",
            "INDECIS": "direction non confirmée",
        }[direction]
        _send_telegram(
            f"⚡ ALIGN FAST — {state.label} MARCHÉ EN FORTE AGITATION\n"
            f"Prix {state.feed_source} : {value:,.2f}\n"
            f"Amplitude {MARKET_ACTIVITY_WINDOW_S:.0f} s : {range_pct:.3f}% • {impulse}\n"
            "Pré-alerte de volatilité uniquement : aucun point d'entrée ni ordre broker n'est annoncé."
        )
    return True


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
def _contre_le_prix(state: MarketState, direction: int, prix_direct: float, prix_zone: float,
                    now: Optional[float] = None) -> str:
    """Raison de taire une préalerte : rebond déjà en cours, ou prix sur une zone qui s'y oppose. Vide sinon."""
    now = time.time() if now is None else now
    seuil = INDICATOR_WATCH_REBOND_PCT.get(state.symbol, 0.0) / 100.0
    recents = [p for t, p in state.watch_prices if now - t <= INDICATOR_WATCH_REBOND_FENETRE_S]
    if recents and seuil > 0:
        if direction == -1 and prix_direct >= min(recents) * (1 + seuil):
            return "REBOND_EN_COURS"
        if direction == 1 and prix_direct <= max(recents) * (1 - seuil):
            return "REPLI_EN_COURS"
    zones = align_zones_stops.historique_graphique(state.label, prix_zone, now)
    role = "support" if direction == -1 else "resistance"
    if zones and any(z.get("role") == role for z in zones["touchee"]):
        return "ZONE_" + role.upper()
    return ""


def _evaluate_indicator_watch(state: MarketState, price: float) -> bool:
    """Alerte d'observation anticipée fondée sur les clôtures MTF et les voyants Pine, sans niveaux de trade."""
    plan = state.plan
    if plan is None:
        state.current_state = "IDLE"
        return False
    prix_direct = price
    if math.isfinite(prix_direct) and prix_direct > 0:
        maintenant = time.time()
        state.watch_prices.append((maintenant, prix_direct))
        while state.watch_prices and maintenant - state.watch_prices[0][0] > INDICATOR_WATCH_REBOND_FENETRE_S:
            state.watch_prices.popleft()
    blockers = []
    if not plan.bridge_snapshot_fresh:
        blockers.append("BRIDGE_OR_M15_ROBOT_STALE")
    if not plan.active_feed_fresh:
        blockers.append("ACTIVE_TRADINGVIEW_FEED_STALE")
    if not plan.m15_fresh:
        blockers.append("M15_CANDLE_STALE")
    if not plan.m1_fresh:
        blockers.append("M1_CANDLE_STALE")
    if not plan.m3_fresh:
        blockers.append("M3_CANDLE_STALE")
    if not math.isfinite(price) or price <= 0:
        blockers.append("INVALID_PRICE")
    if blockers:
        now = time.time()
        if now - float(state.last_alert_at.get("WATCH_BLOCKED", 0.0) or 0.0) >= 60:
            log.info(
                "[%s] INDICATOR_WATCH_BLOCKED reasons=%s fresh(M1=%s,M3=%s,M5=%s,M15=%s,active=%s,bridge=%s)",
                state.label, ",".join(blockers), plan.m1_fresh, plan.m3_fresh,
                plan.m5_fresh, plan.m15_fresh, plan.active_feed_fresh, plan.bridge_snapshot_fresh,
            )
            state.last_alert_at["WATCH_BLOCKED"] = now
        state.current_state = "IDLE"
        return False

    tv_price_is_authoritative = (
        plan.tv_price is not None and math.isfinite(plan.tv_price) and plan.tv_price > 0
    )
    if tv_price_is_authoritative:
        price = plan.tv_price

    micro = {
        "M1": plan.m1_direction if plan.m1_fresh else None,
        "M3": plan.m3_direction if plan.m3_fresh else None,
        "M5": plan.m5_direction if plan.m5_fresh else None,
    }
    anticipation = str(plan.anticipation or "AUCUNE").upper()
    reversal_direction = 1 if anticipation == "HAUSSIER" else -1 if anticipation == "BAISSIER" else None
    aligned_reversal = sum(value == reversal_direction for value in micro.values()) if reversal_direction else 0

    alert_state = None
    direction = None
    reason = ""
    reason_en = ""
    higher_bias = (
        int(plan.h1_direction)
        if plan.h1_fresh and plan.h4_fresh
        and plan.h1_direction in (1, -1) and plan.h1_direction == plan.h4_direction
        else None
    )
    if higher_bias is not None and plan.m15_fresh and plan.m15_direction == -higher_bias:
        alert_state = "RETRACEMENT_WATCH"
        direction = higher_bias
        reason = (
            f"H4 et H1 clôturées restent {'haussières' if higher_bias == 1 else 'baissières'} ; "
            f"M15 clôturée corrige en sens opposé. Surveiller la reprise M5 dans le sens H1/H4 ; "
            "ce contexte peut aussi évoluer en retournement et ne valide aucune entrée."
        )
        reason_en = (
            f"Closed H4 and H1 candles remain {'bullish' if higher_bias == 1 else 'bearish'}; "
            "closed M15 is correcting against them. Watch for M5 to close back with H1/H4; "
            "this may also develop into a reversal and does not authorize an entry."
        )
    elif (reversal_direction is not None and plan.m1_direction == reversal_direction
            and aligned_reversal >= 2):
        alert_state = "REVERSAL_WATCH"
        direction = reversal_direction
        reason = "Voyant de retournement Pine : M1 et au moins 2/3 micro-UT clôturées vont dans le nouveau sens."
    elif (plan.m15_direction in (1, -1) and plan.m1_direction == plan.m15_direction
          and plan.m3_direction == plan.m15_direction):
        alert_state = "INDICATOR_WATCH"
        direction = int(plan.m15_direction)
        reason = "M1 et M3 clôturées rejoignent le biais M15 ; M5 reste un filtre de confirmation."
    else:
        if reversal_direction is not None and plan.m1_direction == reversal_direction:
            no_signal_reason = "REVERSAL_NEEDS_TWO_OF_THREE_MICRO"
        elif plan.m15_direction not in (1, -1):
            no_signal_reason = "M15_NEUTRAL"
        else:
            no_signal_reason = "M1_M3_NOT_ALIGNED_WITH_M15"
        now = time.time()
        if now - float(state.last_alert_at.get("WATCH_NO_CONFLUENCE", 0.0) or 0.0) >= 60:
            log.info(
                "[%s] INDICATOR_WATCH_NO_CONFLUENCE reason=%s M15=%s M1=%s M3=%s M5=%s anticipation=%s",
                state.label, no_signal_reason, plan.m15_direction, plan.m1_direction,
                plan.m3_direction, plan.m5_direction, anticipation,
            )
            state.last_alert_at["WATCH_NO_CONFLUENCE"] = now
        state.current_state = "IDLE"
        return False

    if alert_state == "INDICATOR_WATCH":
        raison = _contre_le_prix(state, direction, prix_direct, price)
        if raison:
            state.current_state = "IDLE"
            return False

    if not state.alert_allowed(alert_state):
        state.current_state = alert_state
        return False

    direction_text = "HAUSSIER" if direction == 1 else "BAISSIER"
    event = {
        "market": state.label,
        "symbol": state.symbol,
        "state": alert_state,
        "price": price,
        "feed_source": (
            f"TradingView {plan.active_timeframe}"
            if tv_price_is_authoritative else state.feed_source
        ),
        "indicator_direction": direction_text,
        "indicator_reason": reason,
        "indicator_reason_en": reason_en,
        "anticipation": anticipation,
        "m1_direction": micro["M1"],
        "m3_direction": micro["M3"],
        "m5_direction": micro["M5"],
        "m15_direction": plan.m15_direction,
        "h1_direction": plan.h1_direction,
        "h4_direction": plan.h4_direction,
        "rsi_1m": plan.rsi_1m,
        "rsi_3m": plan.rsi_3m,
        "rsi_5m": plan.rsi_5m,
        "rsi_15m": plan.rsi_15m,
        "rsi_state": plan.rsi_state,
        "volume_state": plan.volume_state,
        "macro_bull": plan.macro_bull,
        "macro_bear": plan.macro_bear,
        "plan": plan,
    }
    log.info(
        "[%s] %s direction=%s M1=%s M3=%s M5=%s M15=%s anticipation=%s",
        state.label, alert_state, direction_text,
        micro["M1"], micro["M3"], micro["M5"], plan.m15_direction, anticipation,
    )
    if callable(state.on_event):
        try:
            state.on_event(event)
        except Exception as exc:
            log.warning("indicator watch callback failed [%s] (%s)", state.label, type(exc).__name__)
    state.record_alert(alert_state)
    state.current_state = alert_state
    return True


def _evaluate(state: MarketState, price: float) -> None:
    """Détecte les voyants MTF anticipés, puis l'approche/retracement et la reprise Pine M15."""
    plan = state.plan
    if plan is None or not math.isfinite(price) or price <= 0:
        return

    # Le prix TradingView actif reste la référence pour toucher la zone Pine.
    tv_price_is_authoritative = (
        plan.active_feed_fresh and plan.tv_price is not None
        and math.isfinite(plan.tv_price) and plan.tv_price > 0
    )
    if tv_price_is_authoritative:
        price = plan.tv_price

    if not plan.has_levels:
        _evaluate_indicator_watch(state, price)
        return

    dist_pct = plan.distance_pct(price)
    dist_abs = plan.distance_abs(price)
    if dist_pct is None or dist_abs is None:
        return

    # Ne pas réserver la veille MTF aux seuls plans incomplets :
    # un plan Pine peut déjà avoir ses niveaux alors que le prix est encore loin
    # de la zone. Dans ce cas, prévenir sur M1/M3 avant l'approche du setup.
    _, prealert_distance = plan.proximity_thresholds(price)
    if dist_abs > prealert_distance:
        _evaluate_indicator_watch(state, price)

    now = time.time()
    plan_key = (
        plan.symbol, plan.direction, plan.entry, plan.sl, plan.tp1, plan.tp2,
        plan.entry_low, plan.entry_high, plan.strategy, plan.entry_timeframe,
    )
    if state.retracement_plan_key is None:
        # Premier relevé : ne pas effacer un éventuel chronomètre de zone déjà suivi.
        state.retracement_plan_key = plan_key
    elif state.retracement_plan_key != plan_key:
        state.retracement_plan_key = plan_key
        state.retracement_seen_at = None
        state.retracement_alerted = False
        state.in_zone_since = None
        state.entry_trigger_source = "PINE"

    if not plan.fresh_now or not plan.confirmed or plan.candidate_only:
        state.retracement_seen_at = None
        state.retracement_alerted = False
    elif plan.retracement_pullback and state.retracement_seen_at is None:
        # On mémorise uniquement un retracement M1+M3 clôturé contre un plan SCALPING M15 confirmé.
        state.retracement_seen_at = now
        state.retracement_alerted = False
    elif (state.retracement_seen_at is not None
          and (now < state.retracement_seen_at
               or now - state.retracement_seen_at > RETRACEMENT_MAX_AGE_S)):
        state.retracement_seen_at = None
        state.retracement_alerted = False

    retracement_recent = (
        state.retracement_seen_at is not None
        and 0 <= now - state.retracement_seen_at <= RETRACEMENT_MAX_AGE_S
    )
    micro_resume = retracement_recent and plan.retracement_resume_confirmed
    setup_distance, prealert_distance = plan.proximity_thresholds(price)
    new_state = state.current_state

    if dist_abs == 0.0:
        if state.in_zone_since is None:
            state.in_zone_since = now
        time_in_zone = now - state.in_zone_since

        # Aucune preview candidate ne devient une position. Une reprise M1/M3
        # ne peut compléter qu'un vrai plan Pine M15 confirmé et géométriquement valide.
        if plan.candidate_only:
            new_state = "SETUP"
        elif (plan.fresh_now and (plan.entry_triggered or micro_resume) and plan.rr_valid
              and plan.price_on_decision_side and plan.active_feed_fresh
              and time_in_zone >= CONFIRM_DELAY_S):
            new_state = "ENTRY_READY"
            state.entry_trigger_source = (
                "PINE" if plan.entry_triggered else "RETRACEMENT_M1_M3"
            )
        elif (plan.fresh_now and plan.confirmed and plan.active_feed_fresh
              and plan.retracement_pullback):
            new_state = "RETRACEMENT"
        elif (plan.fresh_now and plan.confirmed and plan.active_feed_fresh
              and plan.entry_mtf_confluence):
            new_state = "MTF_TOUCH"
        elif (plan.fresh_now and plan.confirmed and plan.active_feed_fresh
              and plan.active_timeframe in {"M1", "M3", "M5"}):
            new_state = "LINE_TOUCH"
        elif not plan.fresh_now:
            new_state = "SETUP_PLAN_STALE"
        else:
            new_state = "SETUP"
    elif not plan.fresh_now:
        # Un ancien plan ne sert jamais à annoncer une approche hors de sa zone.
        state.in_zone_since = None
        new_state = "IDLE"
    else:
        state.in_zone_since = None
        if (plan.confirmed and plan.retracement_pullback
                and dist_abs <= prealert_distance):
            new_state = "RETRACEMENT"
        elif dist_abs <= setup_distance:
            new_state = "SETUP"
        elif dist_abs <= prealert_distance:
            new_state = "PREALERTE"
        else:
            new_state = "IDLE"

    # Le retracement n'est annoncé qu'une fois par plan : les changements
    # d'unité active TradingView ne doivent pas multiplier les notifications.
    should_emit = new_state != "IDLE" and state.alert_allowed(new_state)
    if new_state == "RETRACEMENT" and state.retracement_alerted:
        should_emit = False
    if should_emit:
        _emit(state, new_state, price, dist_pct, plan)
        state.record_alert(new_state)
        if new_state == "RETRACEMENT":
            state.retracement_alerted = True

    state.current_state = new_state

def _journaliser_alerte(event: dict) -> None:
    """Ajoute une ligne JSON au journal ALIGN_JOURNAL_PATH. Ne lève jamais d'exception."""
    if not ALIGN_JOURNAL_PATH:
        return
    try:
        ligne = json.dumps(event, ensure_ascii=False, sort_keys=True, default=str)
        with open(ALIGN_JOURNAL_PATH, "a", encoding="utf-8") as fichier:
            fichier.write(ligne + "\n")
    except Exception as exc:
        log.warning("journal alerte indisponible (%s)", type(exc).__name__)


def _emit(state: MarketState, alert_state: str, price: float, dist_pct: float, plan: Plan) -> None:
    """Formate un événement ; la production le remet au routeur Telegram principal."""
    emoji = {
        "PREALERTE": "🟡",
        "SETUP": "🟠",
        "ENTRY_READY": "🟢",
        "MTF_TOUCH": "🟣",
        "LINE_TOUCH": "🔵",
        "SETUP_PLAN_STALE": "⏳",
    }.get(alert_state, "⚪")

    label = state.label
    direction = plan.direction or "?"
    plan_status = "✅ plan frais" if plan.fresh_now else "⚠️ plan M15 périmé"
    rr = plan.risk_reward
    feed = (
        f"TradingView {plan.active_timeframe}"
        if plan.active_feed_fresh and plan.tv_price is not None and price == plan.tv_price
        else state.feed_source
    )
    if alert_state == "ENTRY_READY":
        tp2_label = f"{plan.tp2:,.2f}" if plan.tp2 is not None else "—"
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} {alert_state}</b>\n"
            f"💵 Prix {feed} : {price:,.2f}\n"
            f"📍 Sens : {direction} | R/R TP1 : {rr:.2f}\n"
            f"🎯 Entry : {plan.entry:,.2f}\n"
            f"🛡 SL : {plan.sl:,.2f}  |  TP1 : {plan.tp1:,.2f}  |  TP2 : {tp2_label}\n"
            f"📡 {plan_status}"
        )
    elif alert_state == "MTF_TOUCH":
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} CONFLUENCE M1/M3/M5</b>\n"
            f"💵 Prix {feed} : {price:,.2f}\n"
            f"📍 Zone Pine M15 touchée • au moins 2/3 UT M1/M3/M5 alignées, sans contradiction fraîche\n"
            f"🧭 Sens surveillé : {direction}\n"
            "⏳ Plan M15 confirmé ; attendre le déclencheur final Pine. Aucune entrée autorisée à ce stade."
        )
    elif alert_state == "LINE_TOUCH":
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} CONTACT {plan.active_timeframe}</b>\n"
            f"💵 Prix {feed} : {price:,.2f}\n"
            f"📍 Contact de la zone d’entrée Pine M15 confirmé sur {plan.active_timeframe}\n"
            f"🧭 Sens surveillé : {direction}\n"
            "⏳ Pré-alerte uniquement : attendre le déclencheur Pine. Aucune entrée autorisée."
        )
    elif alert_state == "SETUP_PLAN_STALE":
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} DANS LA ZONE</b>\n"
            f"💵 Prix {feed} : {price:,.2f}\n"
            f"📍 Sens attendu : {direction}\n"
            "⏳ Plan M15 périmé : niveaux masqués, attente d'une nouvelle confirmation TradingView"
        )
    else:
        msg = (
            f"{emoji} <b>ALIGN FAST — {label} {alert_state}</b>\n"
            f"💵 Prix {feed} : {price:,.2f}  (à {dist_pct:.3f}% de la zone)\n"
            f"📍 Sens surveillé : {direction}\n"
            f"📡 Plan M15 disponible • {plan_status}"
        )

    heure = _heure_paris()
    lignes = msg.split("\n")
    lignes.insert(1, f"🕐 Heure Paris : {heure}")
    msg = "\n".join(lignes)
    log.info("[%s] %s dist=%.3f%% plan_fresh=%s heure=%s", label, alert_state, dist_pct, plan.fresh_now, heure)
    event = {
        "market": label,
        "symbol": state.symbol,
        "state": alert_state,
        "price": price,
        "distance_pct": dist_pct,
        "feed_source": feed,
        "message": msg,
        "plan": plan,
        "trigger_source": state.entry_trigger_source if alert_state == "ENTRY_READY" else None,
    }
    _journaliser_alerte({
        "horodatage_unix": time.time(),
        "heure_paris": heure,
        "marche": label,
        "symbole": state.symbol,
        "etat": alert_state,
        "prix": price,
        "sens": plan.direction,
        "entree": plan.entry,
        "stop": plan.sl,
        "tp1": plan.tp1,
        "tp2": plan.tp2,
        "rr_tp1": plan.risk_reward,
        "plan_frais": plan.fresh_now,
    })
    if callable(state.on_event):
        try:
            state.on_event(event)
        except Exception as exc:
            log.warning("event callback failed [%s] (%s)", label, type(exc).__name__)
    else:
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
                old_plan = state.plan
                old_fresh = old_plan.fresh_now if old_plan else False
                old_plan_signature = (
                    old_plan.direction, old_plan.entry, old_plan.sl, old_plan.tp1,
                    old_plan.entry_low, old_plan.entry_high, old_plan.entry_timeframe,
                    old_plan.confirmed, old_plan.entry_triggered, old_plan.entry_mtf_confluence, old_plan.price_on_decision_side,
                    old_plan.m1_direction, old_plan.m3_direction, old_plan.m5_direction,
                    old_plan.m1_fresh, old_plan.m3_fresh, old_plan.m5_fresh,
                    old_plan.candidate_only, old_plan.candidate_score,
                ) if old_plan else None
                new_plan_signature = (
                    plan.direction, plan.entry, plan.sl, plan.tp1,
                    plan.entry_low, plan.entry_high, plan.entry_timeframe,
                    plan.confirmed, plan.entry_triggered, plan.entry_mtf_confluence, plan.price_on_decision_side,
                    plan.m1_direction, plan.m3_direction, plan.m5_direction,
                    plan.m1_fresh, plan.m3_fresh, plan.m5_fresh,
                    plan.candidate_only, plan.candidate_score,
                )
                old_diagnostic_signature = (
                    old_plan.source_signal, old_plan.pine_verdict, old_plan.long_score, old_plan.short_score,
                    old_plan.bridge_snapshot_fresh, old_plan.strategy_valid, old_plan.geometry_valid,
                    old_plan.m1_fresh, old_plan.m3_fresh, old_plan.m5_fresh, old_plan.m15_fresh,
                    old_plan.active_feed_fresh, old_plan.m1_direction, old_plan.m3_direction,
                    old_plan.m5_direction, old_plan.m15_direction, old_plan.anticipation,
                    old_plan.rsi_1m, old_plan.rsi_3m, old_plan.rsi_5m, old_plan.rsi_15m,
                    old_plan.rsi_state, old_plan.volume_state,
                ) if old_plan else None
                new_diagnostic_signature = (
                    plan.source_signal, plan.pine_verdict, plan.long_score, plan.short_score,
                    plan.bridge_snapshot_fresh, plan.strategy_valid, plan.geometry_valid,
                    plan.m1_fresh, plan.m3_fresh, plan.m5_fresh, plan.m15_fresh,
                    plan.active_feed_fresh, plan.m1_direction, plan.m3_direction,
                    plan.m5_direction, plan.m15_direction, plan.anticipation,
                    plan.rsi_1m, plan.rsi_3m, plan.rsi_5m, plan.rsi_15m,
                    plan.rsi_state, plan.volume_state,
                )
                plan_changed = plan.fresh_now != old_fresh or new_plan_signature != old_plan_signature
                diagnostic_changed = new_diagnostic_signature != old_diagnostic_signature
                state.plan = plan
                if plan_changed:
                    # Seul un changement réel du plan réinitialise la confirmation de présence en zone.
                    state.in_zone_since = None
                if plan_changed or diagnostic_changed:
                    if plan.candidate_only:
                        status = (
                            "CANDIDAT NON CONFIRMÉ • veille uniquement"
                            if plan.bridge_snapshot_fresh and plan.strategy_valid and plan.geometry_valid
                            else "CANDIDAT REÇU • bridge/plan incomplet"
                        )
                    elif not plan.bridge_snapshot_fresh:
                        status = "BRIDGE M15 PÉRIMÉ / INDISPONIBLE ⚠️"
                    elif plan.source_signal == "WAIT":
                        status = "PINE WAIT • aucun plan candidat exploitable"
                    elif not plan.strategy_valid:
                        status = "STRATÉGIE M15 ABSENTE / INCOMPATIBLE"
                    elif not plan.geometry_valid:
                        status = "NIVEAUX / GÉOMÉTRIE PINE INVALIDES"
                    else:
                        status = "FRAIS ✅"
                    score_long = f"L{plan.long_score:.0f}" if plan.long_score is not None else "L—"
                    score_short = f"S{plan.short_score:.0f}" if plan.short_score is not None else "S—"
                    score_text = score_long + "/" + score_short
                    candidate_text = (
                        f" • candidat={plan.direction} {plan.candidate_score:.0f}/100"
                        if plan.candidate_only and plan.candidate_score is not None else
                        " • candidat=aucun"
                    )
                    log.info(
                        "[%s] plan M15 %s | snapshot_frais=%s stratégie_ok=%s géométrie_ok=%s"
                        " | MTF frais M1=%s M3=%s M5=%s M15=%s flux_actif=%s"
                        " | MTF sens M1=%s M3=%s M5=%s M15=%s anticipation=%s"
                        " | RSI M1=%s M3=%s M5=%s M15=%s état=%s volume=%s"
                        " | Pine=%s | stratégie=%s/%s | scores=%s | confirmé=%s déclencheur=%s"
                        " | Entry=%.2f SL=%.2f%s | verdict=%s",
                        state.label, status, plan.bridge_snapshot_fresh, plan.strategy_valid,
                        plan.geometry_valid, plan.m1_fresh, plan.m3_fresh, plan.m5_fresh,
                        plan.m15_fresh, plan.active_feed_fresh,
                        plan.m1_direction, plan.m3_direction, plan.m5_direction,
                        plan.m15_direction, plan.anticipation,
                        plan.rsi_1m, plan.rsi_3m, plan.rsi_5m, plan.rsi_15m,
                        plan.rsi_state, plan.volume_state, plan.source_signal, plan.strategy or "—",
                        plan.entry_timeframe or "—", score_text, plan.confirmed,
                        plan.entry_triggered, plan.entry or 0, plan.sl or 0,
                        candidate_text, plan.pine_verdict or "aucun verdict",
                    )
                # Le bridge TradingView est la source de prix de décision.
                # Réévaluer à chaque lecture permet de conserver la détection BTC/GOLD
                # même si un WebSocket externe (ex. Binance HTTP 451) est inaccessible.
                # ENTRY_READY exige toujours un plan M15 Pine confirmé, un prix TradingView frais
                # dans la zone et un R/R minimal. Le déclencheur peut être Pine ou la reprise M1/M3
                # après un retracement observé sur les bougies clôturées.
                if plan.active_feed_fresh and plan.tv_price is not None:
                    _evaluate(state, plan.tv_price)
            except Exception as exc:
                # Une erreur de lecture invalide immédiatement le cache.
                state.plan = Plan(symbol=symbol, fresh=False)
                state.in_zone_since = None
                log.warning("poll_bridge [%s]: %s", symbol, type(exc).__name__)
        await asyncio.sleep(BRIDGE_POLL_INTERVAL_S)


# ---------------------------------------------------------------------------
# WebSocket Bybit — BTC tick
# ---------------------------------------------------------------------------
async def _bybit_btc(states: dict[str, MarketState]) -> None:
    """Écoute les trades BTC/USDT en temps réel depuis Bybit WebSocket public."""
    state = states["BTCUSD"]
    state.feed_source = "Bybit BTCUSDT"
    uri = "wss://stream.bybit.com/v5/public/linear"
    subscribe_msg = json.dumps({
        "op": "subscribe",
        "args": ["publicTrade.BTCUSDT"],
    })

    while True:
        try:
            log.info("[BTC] Connexion Bybit WebSocket...")
            async with websockets.connect(uri, ping_interval=20, ping_timeout=10) as ws:
                await ws.send(subscribe_msg)
                log.info("[BTC] Bybit WebSocket connecté")
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                        trades = msg.get("data") or []
                        if not trades:
                            continue
                        price = float(trades[-1]["p"])
                        if not math.isfinite(price) or price <= 0:
                            continue
                        state.last_price = price
                        state.last_tick_at = time.time()
                        _record_market_activity(state, price, state.last_tick_at)
                        _evaluate(state, price)
                    except (KeyError, IndexError, ValueError, json.JSONDecodeError):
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
                        state.last_price = price
                        state.last_tick_at = time.time()
                        _record_market_activity(state, price, state.last_tick_at)
                        _evaluate(state, price)
                    except (KeyError, IndexError, ValueError, json.JSONDecodeError):
                        pass
        except Exception as exc:
            log.warning("[GOLD] WebSocket déconnecté: %s — reconnexion dans 5s", exc)
            await asyncio.sleep(5)


# ---------------------------------------------------------------------------
# Point d'entrée principal
# ---------------------------------------------------------------------------
async def _main(on_event=None, enabled=None, stop_event=None) -> None:
    active = FAST_LAYER_ENABLED if enabled is None else bool(enabled)
    if not active:
        log.info("FAST_LAYER_ENABLED=0 — arrêt immédiat, détecteur inactif.")
        return

    log.info("=== ALIGN Fast Detector démarrage ===")
    log.info("Bridge : %s", "configuré" if ALIGN_TV_API_URL and ALIGN_TV_READ_TOKEN else "non configuré")
    log.info("Telegram   : %s", "routeur principal (scopé)" if callable(on_event) else ("ACTIVÉ" if FAST_LAYER_TELEGRAM_ENABLED else "DÉSACTIVÉ"))
    log.info("Seuils     : PRÉALERTE x%.2f zone / SETUP x%.2f zone", PREALERTE_ZONE_MULT, SETUP_ZONE_MULT)
    log.info("Confirm    : %.0fs dans la zone avant ENTRY READY", CONFIRM_DELAY_S)

    states: dict[str, MarketState] = {
        "BTCUSD": MarketState(symbol="BTCUSD", label="BTC", on_event=on_event),
        "XAUUSD": MarketState(symbol="XAUUSD", label="GOLD", on_event=on_event),
    }

    # Chargement initial des plans
    for symbol, state in states.items():
        state.plan = await asyncio.to_thread(_fetch_plan, symbol)
        log.info(
            "[%s] plan initial: fresh=%s entry=%s sl=%s",
            state.label, state.plan.fresh_now, state.plan.entry, state.plan.sl,
        )

    tasks = [
        asyncio.create_task(_poll_bridge_loop(states), name="align-fast-bridge"),
        asyncio.create_task(_bybit_btc(states), name="align-fast-btc"),
        asyncio.create_task(_bybit_gold(states), name="align-fast-gold"),
    ]
    if stop_event is None:
        await asyncio.gather(*tasks)
        return
    try:
        while not stop_event.is_set():
            await asyncio.sleep(0.25)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        log.info("Arrêt sur demande.")
        sys.exit(0)
