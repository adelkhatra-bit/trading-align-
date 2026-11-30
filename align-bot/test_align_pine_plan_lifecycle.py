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
                self.assertIn('array<M1PlanSnapshot> m1PlanSnapshots = request.security_lower_tf(syminfo.tickerid, "1", f_m1_plan_snapshot())', source)
                self.assertIn("M1PlanSnapshot.new(high, low, close, time_close)", source)
                self.assertIn("m1Latest.closeTime <= timenow", source)
                self.assertIn("planPriceM1 := m1Latest.closePrice", source)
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
                self.assertIn('array<M1PlanSnapshot> m1PlanSnapshots = request.security_lower_tf(syminfo.tickerid, "1", f_m1_plan_snapshot())', source)
                self.assertIn("varip bool tp1Ok = false", source)
                self.assertIn("m1Bar.highPrice >= tp1M", source)
                self.assertIn("m1Bar.lowPrice <= tp1M", source)
                self.assertIn("m1Bar.closeTime > m1PlanLastProcessedTime", source)
                self.assertIn("m1PlanLastProcessedTime := m1Bar.closeTime", source)
                self.assertIn("or tp1Ok", next(line for line in source.splitlines() if line.startswith("planTargetReachedUi = ")))
                self.assertLess(source.index("tp1Ok := true"), source.index("planTargetReachedUi = "))
                self.assertIn('request.security(syminfo.tickerid, "1", [close[1], time_close[1]], lookahead=barmerge.lookahead_off)', source)
                self.assertIn("m1FallbackFresh = not na(m1FallbackTime)", source)
                self.assertIn("timenow - m1FallbackTime <= 90000", source)
                self.assertIn("m1DataReady = not na(planPriceM1) and not na(latestClosedM1Time) and timenow - latestClosedM1Time <= 90000", source)

    def test_tp1_touch_memory_is_reset_when_any_execution_level_changes(self):
        tracked_prices = (
            ("ent", "entM"),
            ("sl", "slM"),
            ("zBas", "zBasM"),
            ("zHaut", "zHautM"),
            ("tp1", "tp1M"),
            ("tp2", "tp2M"),
        )
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                start = source.index("varip bool tp1Ok = false")
                end = source.index("m1DataReady =", start)
                block = source[start:end]
                self.assertIn("varip int dirM = 0", block)
                self.assertIn('varip string stratM = ""', block)
                self.assertIn("strat != stratM", block)
                self.assertIn("stratM := strat", block)
                self.assertIn("planTpChange = dirPlan != dirM or", block)
                self.assertIn("dirM := dirPlan", block)
                self.assertNotIn("dirPlan != nz(dirPlan[1])", block)
                for current, remembered in tracked_prices:
                    self.assertIn(f"varip float {remembered} = na", block)
                    self.assertIn(f"(na({current}) != na({remembered}))", block)
                    self.assertIn(
                        f"not na({current}) and not na({remembered}) and {current} != {remembered}",
                        block,
                    )
                    self.assertIn(f"{remembered} := {current}", block)
                self.assertLess(block.index("if planTpChange"), block.index("m1PlanLastProcessedTime := latestClosedM1Time"))

    def test_reached_tp1_keeps_the_plan_levels_and_allows_optional_tp2_visuals(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                plan_block = source.split("// ═════════ LIGNES DU PLAN (TP1, TP2, STOP)", 1)[1].split("// ═════════ BARRE", 1)[0]
                self.assertIn("if voirPlan and planDrawUi", plan_block)
                self.assertIn("planPreviewUi", plan_block)
                self.assertIn("(planConfirmedUi or planPreviewUi) and voirFibo and fR > 0", plan_block)
                self.assertIn("if (planConfirmedUi or planPreviewUi) and voirFibo and fR > 0", plan_block)
                if name == "ALIGN_BTC_MTF_PRO_v25.pine":
                    self.assertIn("if voirPlan and planConfirmedUi and not na(sl) and not na(ent)", source)
                    self.assertIn("lConf := line.new(bar_index, ent", source)
                    self.assertIn("eConf := label.new(bar_index + 30, ent", source)
                    self.assertNotIn("lE := line.new", source)
                tp2_gate = next(line for line in source.splitlines() if line.startswith("if barstate.islast and voirTP2 and tp1Ok and voirPlan"))
                self.assertIn("planTargetReachedUi", tp2_gate)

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
