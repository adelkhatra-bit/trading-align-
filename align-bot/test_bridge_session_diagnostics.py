import os
import tempfile
import unittest
from unittest.mock import patch

import align_bot as ab


class GoldClosedSessionDiagnostics(unittest.TestCase):
    NOW = 1_800_000_000

    def test_status_reports_gold_closed_even_before_first_analysis(self):
        state = {
            "ia_dernier_statut": "CONNECTED",
            "ia_dernier_fournisseur": "Groq",
            "sauve_t": self.NOW - 30,
            "cal": {"ev": [{"t": self.NOW + 3600, "titre": "Test"}]},
        }
        with patch.object(ab, "cme_ouvert", return_value=False),              patch.object(ab, "prochaine_ouverture_cme", return_value=self.NOW + 3600):
            report = ab.texte_statut(state, {}, self.NOW)

        self.assertIn("GOLD : march", report)
        self.assertIn("BTC : pas encore d'analyse", report)
        self.assertNotIn("GOLD : pas encore d'analyse", report)
        self.assertIn("1 point(s)", report)  # BTC has no first snapshot; GOLD closure is not an alert

    def test_bridge_diagnostic_checks_tableau_even_when_gold_market_is_closed(self):
        state = {"lu": {"BTC": self.NOW, "GOLD": self.NOW}, "recu": {}}
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.object(ab, "CHAINE", state), patch.object(ab.time, "time", return_value=self.NOW), \
             patch.object(ab, "cme_ouvert", return_value=False), \
             patch.object(ab, "prochaine_ouverture_cme", return_value=self.NOW + 3600), \
             patch.object(ab, "lire_tableau", side_effect=[[], []]) as read, patch.object(ab, "FAST_LAYER_THREAD", None):
            report = ab.texte_diag()
        self.assertEqual([call.args[0] for call in read.call_args_list], ["BTC", "GOLD"])
        self.assertIn("GOLD : MARCHÉ CME FERMÉ", report)
        self.assertIn("GOLD : TABLEAU BRIDGE CONNECTÉ", report)

    def test_bridge_detail_reports_missing_and_stale_mtf_timeframes(self):
        frames = ("M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1")
        snapshots = {tf: {"fresh": True, "ageMs": 1000} for tf in frames}
        for tf, age in (("M3", 181000), ("M10", 601000), ("M45", 2701000)):
            snapshots[tf] = {"fresh": False, "ageMs": age}
        detail = ab.detail_bridge_invalide({
            "activeTimeframe": "M5", "activeTimeframeFresh": True,
            "activeTimeframeAgeMs": 1000, "snapshots": snapshots,
        })
        self.assertIn("UT périmées M3 (181 s),M10 (601 s),M45 (2701 s)", detail)

    def test_bridge_diagnostic_reports_tableau_unconfigured_for_both_markets(self):
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.object(ab, "CHAINE", {"lu": {}, "recu": {}}), \
             patch.object(ab.time, "time", return_value=self.NOW), \
             patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "lire_tableau", side_effect=[[], []]) as read, patch.object(ab, "FAST_LAYER_THREAD", None):
            report = ab.texte_diag()
        self.assertEqual([call.args[0] for call in read.call_args_list], ["BTC", "GOLD"])
        self.assertIn("BTC : TABLEAU BRIDGE NON CONFIGURÉ", report)
        self.assertIn("GOLD : TABLEAU BRIDGE NON CONFIGURÉ", report)


if __name__ == "__main__":
    unittest.main()
