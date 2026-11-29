from pathlib import Path
import unittest

PINE_DIR = Path(__file__).parent / "pine"
INDICATORS = (
    PINE_DIR / "ALIGN_MTF_PRO_v25.pine",
    PINE_DIR / "ALIGN_BTC_MTF_PRO_v25.pine",
)


class PinePlanLifecycleContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = {path.name: path.read_text(encoding="utf-8") for path in INDICATORS}

    def test_plan_availability_uses_the_same_live_m1_price_on_every_chart(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                self.assertIn(
                    '[planPriceM1, tp1ReachedOnM1] = request.security(syminfo.tickerid, "1", [close, f_tp1_reached_m1(dirPlan, ent, sl, tp1, tp2, strat)]',
                    source,
                )
                self.assertIn("planTargetReachedUi", source)
                self.assertIn("planEntryPassedUi", source)
                plan_gate = next(line for line in source.splitlines() if line.startswith("planConfirmedUi = "))
                self.assertIn("not planTargetReachedUi", plan_gate)
                self.assertIn("not planEntryPassedUi", plan_gate)

    def test_plan_status_distinguishes_target_reached_and_entry_zone_missed(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                self.assertIn("TP1 ATTEINT — NE PAS ENTRER", source)
                self.assertIn("ZONE D’ENTRÉE DÉPASSÉE — ATTENDRE UN RETOUR", source)
                self.assertIn("Attendre un retour confirmé dans la zone", source)

    def test_tp1_touch_uses_m1_intrabar_data_on_higher_chart_timeframes(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                self.assertIn("f_tp1_reached_m1(int planDir, float planEntry, float planStop, float planTp1, float planTp2, string planStrategy) =>", source)
                self.assertIn("lastEntry := planEntry", source)
                self.assertIn("lastStop := planStop", source)
                self.assertIn("lastTarget2 := planTp2", source)
                self.assertIn("lastStrategy := planStrategy", source)
                self.assertIn("var bool reached = false", source)
                self.assertIn("touchedNow = planDir == 1 ? high >= planTp1", source)
                self.assertIn('[planPriceM1, tp1ReachedOnM1] = request.security(syminfo.tickerid, "1", [close, f_tp1_reached_m1(dirPlan, ent, sl, tp1, tp2, strat)]', source)
                self.assertNotIn("request.security_lower_tf", source)


    def test_tp1_m1_wick_closes_entry_before_the_plan_gate(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                touch_state = source.index("f_tp1_reached_m1(int planDir, float planEntry, float planStop, float planTp1, float planTp2, string planStrategy) =>")
                target_gate = source.index("planTargetReachedUi =")
                confirmed_gate = source.index("planConfirmedUi =")
                self.assertLess(touch_state, target_gate)
                self.assertLess(target_gate, confirmed_gate)
                target_line = next(line for line in source.splitlines() if line.startswith("planTargetReachedUi ="))
                self.assertIn("or tp1ReachedOnM1", target_line)
                self.assertIn("planDisplayUi = planConfirmedUi or planTargetReachedUi", source)
                self.assertIn("decisionPlanUi = planTargetReachedUi ?", source)
                self.assertIn('"Décision : " + decisionPlanUi', source)
                self.assertIn("decisionPlanUi", next(line for line in source.splitlines() if line.startswith("bridgePayload = ")))
                self.assertIn('tooltip=planTargetReachedUi ? "⛔ TP1 ATTEINT — NE PAS ENTRER. Le plan est terminé. Les niveaux restent visibles uniquement pour le suivi."', source)
                self.assertIn('planTargetReachedUi ? "⛔ TP1 ATTEINT — NE PAS ENTRER" : (dirPlan == -1 ?', source)
                self.assertIn('tooltip=planTargetReachedUi ? "⛔ TP1 ATTEINT — NE PAS ENTRER. Trait conservé uniquement pour le suivi du plan."', source)
                self.assertIn("if voirPlan and planDisplayUi", source)
                self.assertIn("if barstate.islast and tp1ReachedOnM1 and voirPlan and planDisplayUi", source)

    def test_tp1_touch_label_is_not_hidden_behind_the_optional_tp2_toggle(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                start = source.index("if barstate.islast and tp1ReachedOnM1 and voirPlan and planDisplayUi")
                end = source.index("// ═════════ LIGNES BLANCHES D'EXPLICATION", start)
                block = source[start:end]
                self.assertLess(block.index("if not na(eTP1)"), block.index("if voirTP2"))
                self.assertIn('label.set_text(eTP1, "✅ TP1 TOUCHÉ " + px(tp1M) + " • SL INCHANGÉ")', block)
                self.assertIn("ne déplace pas le stop automatiquement", block)

    def test_tp1_does_not_claim_break_even_without_a_tracked_position(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                self.assertIn('label.set_text(eTP1, "✅ TP1 TOUCHÉ " + px(tp1M) + " • SL INCHANGÉ")', source)
                self.assertIn("ne déplace pas le stop automatiquement", source)
                self.assertNotIn("SL à BE", source)

    def test_bridge_never_exports_an_actionable_confirmed_signal_after_target_or_missed_zone(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                bridge = next(line for line in source.splitlines() if line.startswith("bridgeConfirmed = "))
                self.assertIn("not planTargetReachedUi", bridge)
                self.assertIn("not planEntryPassedUi", bridge)


if __name__ == "__main__":
    unittest.main()
