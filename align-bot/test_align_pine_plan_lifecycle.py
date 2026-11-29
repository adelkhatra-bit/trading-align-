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
                    'planPriceM1 = request.security(syminfo.tickerid, "1", close, lookahead=barmerge.lookahead_off)',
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
                self.assertIn('m1TpHigh = request.security(syminfo.tickerid, "1", high, lookahead=barmerge.lookahead_off)', source)
                self.assertIn('m1TpLow = request.security(syminfo.tickerid, "1", low, lookahead=barmerge.lookahead_off)', source)
                self.assertIn("varip bool tp1Ok = false", source)
                self.assertIn("tp1TouchedOnM1 = dirPlan == 1 ? m1TpHigh >= tp1M", source)
                self.assertIn("or tp1Ok", next(line for line in source.splitlines() if line.startswith("planTargetReachedUi = ")))
                self.assertLess(source.index("if not tp1Ok and dirPlan"), source.index("planTargetReachedUi = "))
                self.assertNotIn("request.security_lower_tf", source)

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
