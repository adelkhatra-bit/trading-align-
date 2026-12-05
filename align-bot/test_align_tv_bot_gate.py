from datetime import datetime, timezone
import pathlib
import textwrap
import unittest

import align_bot as ab


BOT_SOURCE = pathlib.Path(__file__).with_name("align_bot.py").read_text(encoding="utf-8")
WORKFLOW_SOURCE = pathlib.Path(__file__).resolve().parents[1].joinpath(".github", "workflows", "align-bot.yml").read_text(encoding="utf-8")


class TradingViewBridgeGateTests(unittest.TestCase):
    def test_bridge_failure_keeps_telegram_worker_alive_but_signals_fail_closed(self):
        duration_line = next(line for line in WORKFLOW_SOURCE.splitlines() if line.lstrip().startswith("DUREE_SEC:"))
        self.assertIn("github.event_name == 'workflow_dispatch' && '300'", duration_line)
        self.assertNotIn("steps.bridge.outputs.ALIGN_TV_BRIDGE_PRET != '1' && '120'", duration_line)
        self.assertIn("|| '21000'", duration_line)

        self.assertIn('ALIGN_TV_BRIDGE_PRET: ${{ steps.bridge.outputs.ALIGN_TV_BRIDGE_PRET == \'1\' && \'1\' || \'0\' }}', WORKFLOW_SOURCE)
        self.assertIn('ALIGN_REQUIRE_TV_BRIDGE: "1"', WORKFLOW_SOURCE)
        self.assertRegex(
            WORKFLOW_SOURCE,
            r"if:\s*\$\{\{\s*always\(\)\s*&&\s*\(steps\.bridge\.outputs\.ALIGN_TV_BRIDGE_PRET\s*!=\s*'1'\s*\|\|\s*steps\.bridge_final\.outcome\s*!=\s*'success'\)\s*\}\}",
        )
        self.assertIn("Bridge TradingView obligatoire — échec signalé", WORKFLOW_SOURCE)
        self.assertIn("exit 1", WORKFLOW_SOURCE)

    def test_bridge_preflight_embedded_python_compiles(self):
        section = WORKFLOW_SOURCE.split("name: Vérifier le bridge TradingView ROBOT V12", 1)[1]
        start = section.index("if python3 - <<'PY'\n") + len("if python3 - <<'PY'\n")
        end = section.index("\n          PY\n          then", start)
        source = textwrap.dedent(section[start:end])
        compile(source, "<align-tv-bridge-preflight>", "exec")

    def test_postrun_bridge_gate_rechecks_all_twelve_snapshots_and_compiles(self):
        section = WORKFLOW_SOURCE.split("name: Vérifier le bridge TradingView après le worker", 1)[1]
        marker = "python3 - <<'PY'\n"
        start = section.index(marker) + len(marker)
        end = section.index("\n          PY", start)
        source = textwrap.dedent(section[start:end])
        compile(source, "<align-tv-bridge-postrun>", "exec")

        self.assertIn('required = ("M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1")', section)
        self.assertIn('payload.get("ok") is not True or stale', section)
        self.assertIn("price_age_ms <= 150000", section)
        self.assertIn("BRIDGE_FINAL_CONFIRMED", section)
        self.assertLess(
            WORKFLOW_SOURCE.index("name: Vérifier le bridge TradingView après le worker"),
            WORKFLOW_SOURCE.index("name: Bridge TradingView obligatoire — échec signalé"),
        )

    def test_preflight_waits_for_fresh_snapshots_without_relaxing_bridge_guards(self):
        self.assertIn("deadline = time.monotonic() + 120", WORKFLOW_SOURCE)
        self.assertIn("while True:", WORKFLOW_SOURCE)
        self.assertIn("BRIDGE_WAIT symbol=", WORKFLOW_SOURCE)
        self.assertIn("time.sleep(min(10.0, remaining))", WORKFLOW_SOURCE)
        self.assertIn("last_rejection=", WORKFLOW_SOURCE)
        self.assertIn("price_age_ms > 150000", WORKFLOW_SOURCE)
        self.assertIn("snapshots TradingView absents/périmés pour", WORKFLOW_SOURCE)
        self.assertIn("ALIGN_TV_BRIDGE_PRET=0", WORKFLOW_SOURCE)

    def test_preflight_requires_btc_always_and_gold_only_during_cme_session(self):
        saturday_closed = datetime(2026, 11, 21, 12, 48, tzinfo=timezone.utc).timestamp()
        sunday_open = datetime(2026, 11, 22, 23, 30, tzinfo=timezone.utc).timestamp()
        maintenance = datetime(2026, 11, 24, 22, 30, tzinfo=timezone.utc).timestamp()

        self.assertEqual(ab.symboles_bridge_obligatoires(saturday_closed), ("BTCUSD",))
        self.assertEqual(ab.symboles_bridge_obligatoires(sunday_open), ("BTCUSD", "XAUUSD"))
        self.assertEqual(ab.symboles_bridge_obligatoires(maintenance), ("BTCUSD",))

    def test_workflow_uses_same_cme_session_rule_and_keeps_gold_fail_closed(self):
        self.assertIn("required_symbols = align_bot.symboles_bridge_obligatoires(time.time())", WORKFLOW_SOURCE)
        self.assertIn("for symbol in required_symbols:", WORKFLOW_SOURCE)
        self.assertIn("BRIDGE_SESSION_CLOSED symbol=XAUUSD", WORKFLOW_SOURCE)
        self.assertIn('ALIGN_REQUIRE_TV_BRIDGE: "1"', WORKFLOW_SOURCE)
        self.assertIn('"; active_age_ms=" + str(active_age)', WORKFLOW_SOURCE)
        self.assertIn('"; UT_périmées="', WORKFLOW_SOURCE)
        self.assertIn('required = ("M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1")', WORKFLOW_SOURCE)
        self.assertIn('"; last_rejection=" + rejection_text', WORKFLOW_SOURCE)
        self.assertIn("réponse bridge JSON non-objet pour", WORKFLOW_SOURCE)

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


if __name__ == "__main__":
    unittest.main()
