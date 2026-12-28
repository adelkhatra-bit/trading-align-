from datetime import datetime, timezone
import contextlib
import io
import json
import os
import pathlib
import textwrap
from types import SimpleNamespace
import unittest
import urllib.error
from unittest import mock

import align_bot as ab


BOT_SOURCE = pathlib.Path(__file__).with_name("align_bot.py").read_text(encoding="utf-8")
WORKFLOW_SOURCE = pathlib.Path(__file__).resolve().parents[1].joinpath(".github", "workflows", "align-bot.yml").read_text(encoding="utf-8")


class TradingViewBridgeGateTests(unittest.TestCase):
    def test_swing_entry_message_explicitly_labels_long_term_h1_and_h4_context(self):
        plan = SimpleNamespace(
            fresh_now=True, confirmed=True, entry_triggered=True,
            price_on_decision_side=True, active_feed_fresh=True, rr_valid=True,
            direction="LONG", entry=100.0, sl=95.0, tp1=110.0, tp2=120.0,
            strategy="SWING", entry_timeframe="H1", entry_low=99.0, entry_high=101.0,
        )
        routed = ab._evenement_fast_vers_telegram({}, {
            "market": "BTC", "state": "ENTRY_READY", "plan": plan,
        })
        self.assertIsNotNone(routed)
        french = "\\n".join(routed[1])
        english = "\\n".join(routed[2])
        self.assertIn("LONG TERME / SWING", french)
        self.assertIn("déclencheur H1", french)
        self.assertIn("structure H4/D1 à maintenir", french)
        self.assertIn("LONGER-TERM / SWING", english)
        self.assertIn("H1 trigger", english)
        self.assertIn("H4/D1 structure must remain valid", english)
        self.assertIn("structure H4/D1 à maintenir", french)

    def test_bridge_failure_keeps_telegram_worker_alive_but_signals_fail_closed(self):
        duration_line = next(line for line in WORKFLOW_SOURCE.splitlines() if line.lstrip().startswith("DUREE_SEC:"))
        self.assertIn("github.event_name == 'workflow_dispatch' && '300'", duration_line)
        self.assertNotIn("steps.bridge.outputs.ALIGN_TV_BRIDGE_PRET != '1' && '120'", duration_line)
        self.assertIn("|| '21000'", duration_line)

        self.assertIn('ALIGN_TV_BRIDGE_PRET: ${{ steps.bridge.outputs.ALIGN_TV_BRIDGE_PRET == \'1\' && \'1\' || \'0\' }}', WORKFLOW_SOURCE)
        self.assertIn('ALIGN_REQUIRE_TV_BRIDGE: "1"', WORKFLOW_SOURCE)
        self.assertRegex(
            WORKFLOW_SOURCE,
            r"if:\s*\$\{\{\s*always\(\)\s*&&\s*\(\(steps\.bridge\.outputs\.ALIGN_TV_BRIDGE_PRET\s*!=\s*'1'\s*&&\s*steps\.bridge\.outputs\.ALIGN_V25_RETIRE\s*!=\s*'1'\)\s*\|\|\s*steps\.bridge_final\.outcome\s*!=\s*'success'\)\s*\}\}",
        )
        self.assertIn("Bridge TradingView obligatoire — échec signalé", WORKFLOW_SOURCE)
        self.assertIn("exit 1", WORKFLOW_SOURCE)

    def test_tableau_preflight_est_la_source_unique_et_fail_closed(self):
        section = WORKFLOW_SOURCE.split("name: Vérifier le bridge TradingView ROBOT V12", 1)[1]
        section = section.split("      - name: Restaurer le journal des alertes rapides", 1)[0]
        self.assertIn("align_bot.V25_RETIRE", section)
        self.assertIn("/bridge/tableau?symbol=", section)
        self.assertIn('payload.get("market") != market', section)
        self.assertIn('payload.get("ok") is not True', section)
        self.assertIn('event.get("marche") != market', section)
        self.assertIn('ALIGN_TV_BRIDGE_PRET=1', section)
        self.assertIn('ALIGN_V25_RETIRE=1', section)
        self.assertIn('ALIGN_TV_BRIDGE_PRET=0', section)
        self.assertIn("exit 1", section)
        self.assertIn("SOURCE UNIQUE : ALIGN TABLEAU", section)

    def test_run_manuel_long_est_active_par_defaut(self):
        # Le lancement manuel garde le poller et les boutons Telegram actifs jusqu'au prochain run planifié.
        self.assertRegex(WORKFLOW_SOURCE, r"(?m)^      duree_longue:\n(?:        .*\n)*?        default: true")
        duration_line = next(line for line in WORKFLOW_SOURCE.splitlines() if line.lstrip().startswith("DUREE_SEC:"))
        self.assertIn("inputs.duree_longue && '21000'", duration_line)

    def test_bridge_preflight_embedded_python_compiles(self):
        source = preflight_bridge_script()
        compile(source, "<align-tableau-preflight>", "exec")

    def test_postrun_bridge_revalide_le_contrat_tableau_et_compile(self):
        section = WORKFLOW_SOURCE.split("name: Vérifier ALIGN TABLEAU après le worker", 1)[1]
        marker = "python3 - <<'PY'\\n"
        start = section.index(marker) + len(marker)
        end = section.index("\\n          PY", start)
        source = textwrap.dedent(section[start:end])
        compile(source, "<align-tableau-postrun>", "exec")
        self.assertIn("if not align_bot.V25_RETIRE:", section)
        self.assertIn("/bridge/tableau?symbol=", section)
        self.assertIn('payload.get("market") != market', section)
        self.assertIn('event.get("marche") != market', section)
        self.assertIn('event.get("symbole") != symbol', section)
        self.assertIn("align_tableau_source.MAX_AGE_MS", section)
        self.assertIn("TABLEAU_POSTRUN_OK", section)
        self.assertNotIn("/bridge/robot-v12/mtf", section)
        self.assertLess(
            WORKFLOW_SOURCE.index("name: Vérifier ALIGN TABLEAU après le worker"),
            WORKFLOW_SOURCE.index("name: Bridge TradingView obligatoire — échec signalé"),
        )

    def test_preflight_est_entierement_fonde_sur_align_tableau(self):
        section = WORKFLOW_SOURCE.split("name: Vérifier le bridge TradingView ROBOT V12", 1)[1]
        section = section.split("      - name: Restaurer le journal des alertes rapides", 1)[0]
        self.assertIn("/bridge/tableau?symbol=", section)
        self.assertIn('payload.get("market") != market', section)
        self.assertIn('event.get("marche") != market', section)
        self.assertIn("ALIGN_TABLEAU_BRIDGE_OK", section)
        self.assertIn("ALIGN_TV_BRIDGE_PRET=0", section)
        self.assertNotIn("/bridge/robot-v12/mtf", section)
        self.assertNotIn("canonicalPlanFresh", section)
        self.assertNotIn("BRIDGE_WAIT symbol=", section)

    def test_preflight_allows_stale_secondary_frames_but_keeps_m15_and_active_guards(self):
        self.assertIn("deadline = time.monotonic() + 120", WORKFLOW_SOURCE)
        self.assertIn("while True:", WORKFLOW_SOURCE)
        self.assertIn("BRIDGE_WAIT symbol=", WORKFLOW_SOURCE)
        self.assertIn("time.sleep(min(10.0, remaining))", WORKFLOW_SOURCE)
        self.assertIn("last_rejection=", WORKFLOW_SOURCE)
        self.assertIn("price_age_ms > 150000", WORKFLOW_SOURCE)
        self.assertIn("snapshots TradingView absents pour", WORKFLOW_SOURCE)
        self.assertIn("canonicalPlanFresh", WORKFLOW_SOURCE)
        self.assertIn("stale_secondary=", WORKFLOW_SOURCE)
        self.assertNotIn("if stale:", WORKFLOW_SOURCE)
        self.assertIn("ALIGN_TV_BRIDGE_PRET=0", WORKFLOW_SOURCE)

    def test_preflight_requires_btc_always_and_gold_only_during_cme_session(self):
        saturday_closed = datetime(2026, 11, 21, 12, 48, tzinfo=timezone.utc).timestamp()
        sunday_open = datetime(2026, 11, 22, 23, 30, tzinfo=timezone.utc).timestamp()
        maintenance = datetime(2026, 11, 24, 22, 30, tzinfo=timezone.utc).timestamp()

        self.assertEqual(ab.symboles_bridge_obligatoires(saturday_closed), ("BTCUSD",))
        self.assertEqual(ab.symboles_bridge_obligatoires(sunday_open), ("BTCUSD", "XAUUSD"))
        self.assertEqual(ab.symboles_bridge_obligatoires(maintenance), ("BTCUSD",))

    def test_workflow_verifie_btc_et_gold_dans_la_source_tableau(self):
        preflight = WORKFLOW_SOURCE.split("name: Vérifier le bridge TradingView ROBOT V12", 1)[1]
        preflight = preflight.split("      - name: Restaurer le journal des alertes rapides", 1)[0]
        postrun = WORKFLOW_SOURCE.split("name: Vérifier ALIGN TABLEAU après le worker", 1)[1]
        postrun = postrun.split("      - name: Bridge TradingView obligatoire — échec signalé", 1)[0]
        for section in (preflight, postrun):
            self.assertIn('("BTCUSD", "BTC")', section)
            self.assertIn('("XAUUSD", "GOLD")', section)
            self.assertIn("/bridge/tableau?symbol=", section)
            self.assertNotIn("/bridge/robot-v12/mtf", section)
        self.assertIn('ALIGN_REQUIRE_TV_BRIDGE: "1"', WORKFLOW_SOURCE)
        self.assertIn("symboles_bridge_obligatoires", WORKFLOW_SOURCE)

    def test_bridge_failure_detail_reports_age_of_each_stale_timeframe(self):
        detail = ab.detail_bridge_invalide({
            "activeTimeframe": "M5",
            "activeTimeframeFresh": True,
            "activeTimeframeAgeMs": 59000,
            "snapshots": {
                "M5": {"fresh": False, "ageMs": 421000},
                "M15": {"fresh": True, "ageMs": 210000},
                "H1": {"fresh": True, "ageMs": 1200000},
                "H4": {"fresh": True, "ageMs": 7200000},
                "D1": {"fresh": True, "ageMs": 30000000},
                "W1": {"fresh": True, "ageMs": 100000000},
            },
            "lastRejection": {"error": "stale_or_future_entry_trigger_candle", "ageMs": 1000},
        })
        self.assertIn("UT active M5 fraîche (59 s)", detail)
        self.assertIn("UT périmées M5 (421 s)", detail)
        self.assertIn("dernier envoi refusé : stale_or_future_entry_trigger_candle", detail)

    def test_signal_paths_require_tradingview_bridge_by_default(self):
        gate = 'os.environ.get("ALIGN_REQUIRE_TV_BRIDGE", "1") == "1"'
        self.assertEqual(BOT_SOURCE.count(gate), 2)
        self.assertNotIn('os.environ.get("ALIGN_REQUIRE_TV_BRIDGE", "0") == "1"', BOT_SOURCE)

    def test_relay_log_is_sanitized_without_a_post_job_artifact(self):
        marker = "name: Sanitiser le journal du relais TradingView"
        self.assertIn(marker, WORKFLOW_SOURCE)
        sanitize = WORKFLOW_SOURCE[WORKFLOW_SOURCE.index(marker):]
        self.assertIn("align_relais.safe.log", sanitize)
        self.assertIn(r"(/ingest/)[A-Za-z0-9_-]{32,128}", sanitize)
        self.assertIn("Bearer", sanitize)
        self.assertIn("token", sanitize)
        self.assertIn("Journal relais absent pour ce run.", sanitize)
        self.assertNotIn("Archiver le journal du relais TradingView", WORKFLOW_SOURCE)
        self.assertNotIn("align-tv-relay-log-", WORKFLOW_SOURCE)
        self.assertNotIn("actions/upload-artifact@v4", sanitize)
        self.assertNotIn("path: ${{ runner.temp }}/align_relais.log", sanitize)

    def test_telegram_preflight_tolerates_short_outages_and_stays_fail_closed(self):
        section = WORKFLOW_SOURCE.split("name: Vérifier la connexion à Telegram sans envoyer de message", 1)[1]
        section = section.split("      - name: Vérifier une connexion IA réelle", 1)[0]
        self.assertIn("ESSAIS, DELAI = 5, 60", section)
        self.assertIn("PAUSES = (15, 30, 45, 60)", section)
        self.assertIn("time.sleep(PAUSES[n - 1])", section)
        self.assertIn("getMe sans réponse après 5 essais", section)
        self.assertIn("raise SystemExit(1)", section)
        self.assertNotIn("ESSAIS, PAUSE, DELAI = 3, 15, 60", section)
        marker = "python3 - <<'PY'\n"
        start = section.index(marker) + len(marker)
        end = section.index("\n          PY\n", start)
        compile(textwrap.dedent(section[start:end]), "<align-telegram-preflight>", "exec")

    def test_bridge_gate_names_the_real_cause_when_the_bridge_check_was_skipped(self):
        final = WORKFLOW_SOURCE.split("name: Bridge TradingView obligatoire — échec signalé", 1)[1]
        final = final.split("      - name: Sanitiser le journal du relais TradingView", 1)[0]
        self.assertIn("BRIDGE_OUTCOME: ${{ steps.bridge.outcome }}", final)
        self.assertIn('if [ "$BRIDGE_OUTCOME" = "skipped" ]; then', final)
        self.assertIn("une étape précédente du run a échoué", final)
        self.assertNotIn("connexion Telegram ou IA", final)  # message neutre : le bridge peut être sauté par n'importe quelle étape
        self.assertIn("secrets ALIGN_TV_* absents ou données invalides", final)
        self.assertIn("exit 1", final)


REQUIRED_TIMEFRAMES = ("M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1")


def postrun_gate_script():
    """Extrait le script Python exécuté par l'étape « Vérifier le bridge TradingView après le worker »."""
    section = WORKFLOW_SOURCE.split("name: Vérifier le bridge TradingView après le worker", 1)[1]
    section = section.split("      - name: Bridge TradingView obligatoire — échec signalé", 1)[0]
    marker = "python3 - <<'PY'\n"
    start = section.index(marker) + len(marker)
    end = section.index("\n          PY", start)
    return textwrap.dedent(section[start:end])


def preflight_bridge_script():
    """Extrait le script Python du contrôle ALIGN TABLEAU (pré-run)."""
    section = WORKFLOW_SOURCE.split("name: Vérifier le bridge TradingView ROBOT V12", 1)[1]
    section = section.split("          if python3 - <<'PY'", 1)[0]
    marker = "            python3 - <<'PY'\n"
    start = section.index(marker) + len(marker)
    end = section.index("\n          PY", start)
    return textwrap.dedent(section[start:end])


def patch_required_symbols(symbols):
    """Liste requise fixe, ou fonction (ts) -> liste : simule l'ouverture de la session CME pendant l'attente."""
    if callable(symbols):
        return mock.patch.object(ab, "symboles_bridge_obligatoires", side_effect=symbols)
    return mock.patch.object(ab, "symboles_bridge_obligatoires", return_value=symbols)


class FakeClock:
    """Horloge simulée : sleep() avance le temps sans attendre réellement."""

    def __init__(self, start=1_800_000_000.0):
        self.now = start
        self.sleeps = []

    def time(self):
        return self.now

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class FakeBridgeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def read(self):
        return self._body


class FakeBridge:
    """Réponses scriptées par symbole ; la dernière réponse d'une file est répétée quand la file est épuisée."""

    def __init__(self, clock, outcomes_by_symbol):
        self.clock = clock
        self.queues = {symbol: list(outcomes) for symbol, outcomes in outcomes_by_symbol.items()}
        self.calls = []

    def __call__(self, request, timeout=None):
        symbol = next(s for s in self.queues if "symbol=" + s in request.full_url)
        self.calls.append((self.clock.now, symbol))
        queue = self.queues[symbol]
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if callable(outcome):  # réponse fabriquée à l'appel : la fraîcheur se mesure sur l'horloge simulée
            outcome = outcome(self.clock.now)
        if isinstance(outcome, BaseException):
            raise outcome
        return FakeBridgeResponse(outcome)


def bridge_payload(now_s, stale_timeframes=()):
    """Réponse ROBOT V12 conforme au contrat du contrôle final ; les UT listées sont périmées."""
    updated_ms = int((now_s - 5) * 1000)
    snapshots = {}
    for tf in REQUIRED_TIMEFRAMES:
        stale = tf in stale_timeframes
        snapshots[tf] = {
            "fresh": not stale,
            "ageMs": 421000 if stale else 5000,
            "price": 65000.5,
            "updatedAt": updated_ms,
            "robotFresh": True,
            "robotUpdatedAt": updated_ms,
            "robotV12": {"lecture_15m": "HAUSSIER"},
        }
    return {
        "ok": not stale_timeframes,
        "activeTimeframe": "M5",
        "activeTimeframeFresh": True,
        "canonicalPlanTimeframe": "M15",
        "canonicalPlanFresh": True,
        "lastRejection": {"error": "stale_or_future_entry_trigger_candle"} if stale_timeframes else None,
        "snapshots": snapshots,
    }


def stale_at(now_s):
    """Réponse ROBOT V12 dont l'UT M5 est périmée, produite à l'instant de l'appel."""
    return bridge_payload(now_s, ("M5",))


def fresh_at(now_s):
    """Réponse ROBOT V12 entièrement fraîche, produite à l'instant de l'appel."""
    return bridge_payload(now_s)


class PostRunBridgeRetryTests(unittest.TestCase):
    """Exécute le vrai script du contrôle final contre un bridge simulé (aucun réseau, aucune attente réelle)."""
    def setUp(self):      # l'ancien contrôle strict reste testé tel quel
        p = mock.patch.object(ab, "V25_RETIRE", False)
        p.start()
        self.addCleanup(p.stop)


    ENV = {"ALIGN_TV_API_URL": "https://bridge.test", "ALIGN_TV_READ_TOKEN": "jeton-de-test"}

    def run_gate(self, clock, bridge, symbols, out):
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(os.environ, self.ENV))
            stack.enter_context(patch_required_symbols(symbols))
            stack.enter_context(mock.patch("urllib.request.urlopen", new=bridge))
            stack.enter_context(mock.patch("time.time", new=clock.time))
            stack.enter_context(mock.patch("time.monotonic", new=clock.monotonic))
            stack.enter_context(mock.patch("time.sleep", new=clock.sleep))
            stack.enter_context(contextlib.redirect_stdout(out))
            code = compile(postrun_gate_script(), "<align-tv-bridge-postrun>", "exec")
            exec(code, {"__name__": "align_postrun_gate"})

    def test_transient_stale_snapshot_is_retried_then_confirmed(self):
        clock = FakeClock()
        bridge = FakeBridge(clock, {"BTCUSD": [bridge_payload(clock.now, ("M5",)), bridge_payload(clock.now)]})
        out = io.StringIO()

        self.run_gate(clock, bridge, ("BTCUSD",), out)

        text = out.getvalue()
        self.assertIn("BRIDGE_FINAL_WAIT symbol=BTCUSD remaining_sec=120", text)
        self.assertIn("BRIDGE_FINAL_CONFIRMED symbol=BTCUSD", text)
        self.assertEqual(len(bridge.calls), 2)
        self.assertEqual(clock.sleeps, [10.0])

    def test_persistently_stale_bridge_fails_closed_after_120_seconds(self):
        clock = FakeClock()
        start = clock.now
        bridge = FakeBridge(clock, {"BTCUSD": [bridge_payload(clock.now, ("M5",))]})
        out = io.StringIO()

        with self.assertRaises(SystemExit) as raised:
            self.run_gate(clock, bridge, ("BTCUSD",), out)

        message = str(raised.exception.code)
        self.assertIn("ÉCHEC FINAL: bridge TradingView non frais après 120 s pour BTCUSD", message)
        self.assertIn("stale_or_future_entry_trigger_candle", message)
        self.assertEqual(len(bridge.calls), 13)  # tentatives à 0, 10, … 120 s
        self.assertEqual(clock.now - start, 120)
        self.assertEqual(out.getvalue().count("BRIDGE_FINAL_WAIT symbol=BTCUSD"), 12)
        self.assertNotIn("BRIDGE_FINAL_CONFIRMED", out.getvalue())

    def test_final_gate_rechecks_gold_when_cme_opens_during_btc_retry(self):
        clock = FakeClock()
        cme_opens_at = clock.now + 5  # la session CME s'ouvre pendant l'attente de BTC
        bridge = FakeBridge(clock, {
            "BTCUSD": [stale_at, fresh_at],
            "XAUUSD": [fresh_at],
        })
        out = io.StringIO()

        def requis(ts=None):
            return ("BTCUSD", "XAUUSD") if clock.now >= cme_opens_at else ("BTCUSD",)

        self.run_gate(clock, bridge, requis, out)

        text = out.getvalue()
        self.assertIn("BRIDGE_FINAL_CONFIRMED symbol=BTCUSD", text)
        self.assertIn("BRIDGE_FINAL_CONFIRMED symbol=XAUUSD", text)
        self.assertEqual(sum(1 for _, symbol in bridge.calls if symbol == "XAUUSD"), 1)

    def test_refused_bridge_access_fails_immediately_without_waiting(self):
        clock = FakeClock()
        refused = urllib.error.HTTPError("https://bridge.test", 401, "Unauthorized", None, io.BytesIO(b""))
        bridge = FakeBridge(clock, {"BTCUSD": [refused]})

        with self.assertRaises(SystemExit) as raised:
            self.run_gate(clock, bridge, ("BTCUSD",), io.StringIO())

        self.assertIn("ÉCHEC FINAL: accès bridge refusé (HTTP 401)", str(raised.exception.code))
        self.assertEqual(len(bridge.calls), 1)
        self.assertEqual(clock.sleeps, [])

    def test_each_symbol_gets_its_own_120_second_window(self):
        clock = FakeClock()
        start = clock.now
        bridge = FakeBridge(clock, {
            "BTCUSD": [bridge_payload(clock.now, ("M5",)), bridge_payload(clock.now)],
            "XAUUSD": [bridge_payload(clock.now, ("M5",))],
        })
        out = io.StringIO()

        with self.assertRaises(SystemExit) as raised:
            self.run_gate(clock, bridge, ("BTCUSD", "XAUUSD"), out)

        self.assertIn("BRIDGE_FINAL_CONFIRMED symbol=BTCUSD", out.getvalue())
        self.assertIn("pour XAUUSD", str(raised.exception.code))
        # BTC est confirmé à 10 s : GOLD garde sa fenêtre complète de 120 s, donc l'échec tombe à 130 s.
        self.assertEqual(clock.now - start, 130)
        self.assertEqual(len(bridge.calls), 15)

    def test_postrun_gate_declares_its_120_second_retry_budget(self):
        script = postrun_gate_script()
        self.assertIn("deadline = time.monotonic() + 120", script)
        self.assertIn("BRIDGE_FINAL_WAIT symbol=", script)
        self.assertIn("time.sleep(min(10.0, remaining))", script)
        self.assertIn("ÉCHEC FINAL: bridge TradingView non frais après 120 s pour", script)


class TableauPreflightContractTests(unittest.TestCase):
    """Le préflight vérifie le contrat HTTP ALIGN TABLEAU, pas les anciens snapshots ROBOT V12."""

    ENV = {"ALIGN_TV_API_URL": "https://bridge.test", "ALIGN_TV_READ_TOKEN": "jeton-de-test"}

    def run_preflight(self, bridge):
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(os.environ, self.ENV))
            stack.enter_context(mock.patch("urllib.request.urlopen", new=bridge))
            out = io.StringIO()
            stack.enter_context(contextlib.redirect_stdout(out))
            code = compile(preflight_bridge_script(), "<align-tableau-preflight>", "exec")
            exec(code, {"__name__": "align_preflight_gate"})
            return out.getvalue()

    def test_btc_and_gold_tableau_endpoints_accept_empty_event_lists(self):
        clock = FakeClock()
        bridge = FakeBridge(clock, {
            "BTCUSD": [{"ok": True, "market": "BTC", "events": []}],
            "XAUUSD": [{"ok": True, "market": "GOLD", "events": []}],
        })
        output = self.run_preflight(bridge)
        self.assertIn("ALIGN_TABLEAU_BRIDGE_OK market=BTC events=0", output)
        self.assertIn("ALIGN_TABLEAU_BRIDGE_OK market=GOLD events=0", output)
        self.assertEqual([symbol for _, symbol in bridge.calls], ["BTCUSD", "XAUUSD"])

    def test_tableau_preflight_fails_closed_on_wrong_market(self):
        clock = FakeClock()
        bridge = FakeBridge(clock, {
            "BTCUSD": [{"ok": True, "market": "GOLD", "events": []}],
            "XAUUSD": [{"ok": True, "market": "GOLD", "events": []}],
        })
        with self.assertRaises(SystemExit) as raised:
            self.run_preflight(bridge)
        self.assertIn("reponse ALIGN TABLEAU invalide pour BTC", str(raised.exception.code))
        self.assertEqual(len(bridge.calls), 1)

    def test_tableau_preflight_fails_closed_on_cross_market_event(self):
        clock = FakeClock()
        bridge = FakeBridge(clock, {
            "BTCUSD": [{"ok": True, "market": "BTC", "events": [{"marche": "GOLD"}]}],
            "XAUUSD": [{"ok": True, "market": "GOLD", "events": []}],
        })
        with self.assertRaises(SystemExit) as raised:
            self.run_preflight(bridge)
        self.assertIn("evenement ou separation de marche invalide pour BTC", str(raised.exception.code))
        self.assertEqual(len(bridge.calls), 1)

    def test_tableau_preflight_fails_closed_when_endpoint_is_unavailable(self):
        clock = FakeClock()
        unavailable = urllib.error.URLError("bridge unavailable")
        bridge = FakeBridge(clock, {"BTCUSD": [unavailable], "XAUUSD": [{"ok": True, "market": "GOLD", "events": []}]})
        with self.assertRaises(SystemExit) as raised:
            self.run_preflight(bridge)
        self.assertIn("endpoint ALIGN TABLEAU inaccessible pour BTC", str(raised.exception.code))
        self.assertEqual(len(bridge.calls), 1)


if __name__ == "__main__":
    unittest.main()
