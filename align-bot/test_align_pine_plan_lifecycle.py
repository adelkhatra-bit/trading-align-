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
        # Gel du plan : les niveaux exécutables ne changent qu'à la clôture M15 (ou quand aucun plan n'est gelé).
        # Au gel, l'état TP1 et l'invalidation M1 sont remis à zéro avant toute lecture M1.
        tracked_prices = (
            ("ent", "entC", "entM"),
            ("sl", "slC", "slM"),
            ("zBas", "zBasC", "zBasM"),
            ("zHaut", "zHautC", "zHautM"),
            ("tp1", "tp1C", "tp1M"),
            ("tp2", "tp2C", "tp2M"),
        )
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                start = source.index("varip int dirM = 0")
                end = source.index("m1DataReady =", start)
                block = source[start:end]
                refreeze_start = block.index("if canonOk and not planMemeClos and (not planFigeOn or planMajM15)")
                refreeze = block[refreeze_start:block.index("if newM15 and not canonOk", refreeze_start)]
                self.assertIn("varip int dirM = 0", block)
                self.assertIn('varip string stratM = ""', block)
                self.assertIn("bool planMemeClos = planClos and dirPlan == dirClosM and slC == slClosM", block)
                self.assertIn("dirM := dirPlan", refreeze)
                self.assertIn("stratM := strat", refreeze)
                self.assertNotIn("dirPlan != nz(dirPlan[1])", block)
                for current, canonical, remembered in tracked_prices:
                    self.assertIn(f"varip float {remembered} = na", block)
                    self.assertIn(f"float {current} = planFigeOn ? {remembered} : na", block)
                    self.assertIn(f"{remembered} := {canonical}", refreeze)
                for reset in (
                    "tp1Ok := false",
                    "m1StopConsecutive := 0",
                    "m1StopPlanInvalidated := false",
                    "m1PlanLastProcessedTime := latestClosedM1Time",
                ):
                    self.assertIn(reset, refreeze)
                self.assertLess(refreeze_start, block.index("tp1Ok := true"))

    def test_reached_tp1_keeps_the_plan_levels_and_allows_optional_tp2_visuals(self):
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                plan_block = source.split("// ═════════ LIGNES DU PLAN (TP1, TP2, STOP)", 1)[1].split("// ═════════ BARRE", 1)[0]
                self.assertIn("if voirPlan and planDrawUi", plan_block)
                self.assertIn("planAffUi", plan_block)
                self.assertIn("planAffUi and voirFibo and fR > 0", plan_block)
                self.assertIn("if planAffUi and voirFibo and fR > 0", plan_block)
                if name == "ALIGN_BTC_MTF_PRO_v25.pine":
                    self.assertIn("if voirPlan and planAffUi and not planTargetReachedUi", source)
                    self.assertIn("lConf := line.new(bar_index, ent", source)
                    self.assertIn("eConf := label.new(bar_index + 30, ent", source)
                    self.assertNotIn("lE := line.new", source)
                tp2_gate = next(line for line in source.splitlines() if line.startswith("if barstate.islast and voirTP2 and tp1Ok and voirPlan"))
                self.assertIn("planTargetReachedUi", tp2_gate)

    def test_frozen_plan_state_and_entry_marker_are_shared_by_gold_and_btc(self):
        # Gel M15, décision et repère d'entrée : mêmes règles sur les deux indicateurs.
        # Le repère d'entrée n'apparaît jamais après TP1 atteint ; « ATTENTE DÉCLENCHEUR » seulement si le plan est confirmé.
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                self.assertIn("varip bool planFigeOn = false", source)
                self.assertIn("if canonOk and not planMemeClos and (not planFigeOn or planMajM15)", source)
                self.assertIn("int dirFig = planFigeOn ? dirM : 0", source)
                self.assertIn('string stratFig = planFigeOn ? stratM : ""', source)
                self.assertIn("planAffUi = planFigeOn and not m1StopPlanInvalidated", source)
                self.assertIn("planPendingUi = planAffUi and not planConfirmedUi and not planTargetReachedUi", source)
                self.assertIn("if voirPlan and planAffUi and not planTargetReachedUi", source)
                self.assertIn("decisionS = m1StopPlanInvalidated ?", source)
                self.assertIn("bridgePlanValid = m1DataReady and not m1StopPlanInvalidated", source)
                self.assertIn("CASSURE M1 — bougie 1 min clôturée", source)
                self.assertIn("line.delete(lConf)\n    lConf := na\n    label.delete(eConf)\n    eConf := na", source)

    def test_frozen_plan_levels_do_not_move_on_m15_close_without_a_plan_change(self):
        # Régression : chaque clôture M15 redessinait le plan gelé (entrée, SL, TP, zone) même sans changement de sens ni de stratégie.
        # Un plan gelé ne se redessine plus qu'à la clôture M15 où le sens ou la stratégie change, ou quand un plan clôturé se rouvre.
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                self.assertNotIn("(newM15 or not planFigeOn)", source)
                self.assertIn("bool planMajM15 = planFigeOn and newM15 and (planClos or ((dirPlan != dirM or strat != stratM) and timenow >= planVerrouFinMs))", source)
                self.assertIn("if canonOk and not planMemeClos and (not planFigeOn or planMajM15)", source)
                self.assertIn("if newM15 and not canonOk", source)

    def test_plan_is_locked_thirty_minutes_and_invalidated_by_first_stop_close(self):
        # Verrou 30 min : un plan gelé ne se reprend ni ne s'efface pendant 30 min (seuls une invalidation ou un TP1 le clôturent).
        # Invalidation : la première bougie 1 min qui clôture au-delà du stop invalide le plan, sans attendre une seconde clôture.
        for name, source in self.sources.items():
            with self.subTest(indicator=name):
                self.assertIn("varip int planVerrouFinMs = 0", source)
                self.assertIn("planVerrouFinMs := timenow + 1800000", source)
                self.assertIn("bool planMajM15 = planFigeOn and newM15 and (planClos or ((dirPlan != dirM or strat != stratM) and timenow >= planVerrouFinMs))", source)
                self.assertIn("if newM15 and not canonOk and timenow >= planVerrouFinMs", source)
                self.assertIn("if m1StopConsecutive >= 1", source)
                self.assertNotIn("m1StopConsecutive >= 2", source)
                self.assertNotIn("2 clôtures M1", source)
                self.assertNotIn("2 CLÔTURES M1", source)

    def test_frozen_plan_block_is_identical_on_gold_and_btc(self):
        # Parité GOLD / BTC : le bloc de gel et la reprise du curseur M1 doivent être strictement identiques sur les deux indicateurs.
        blocks = {}
        for name, source in self.sources.items():
            start = source.index("// Plan clôturé (TP1 touché ou stop invalidé)")
            end = source.index("if na(m1PlanLastProcessedTime) and not na(latestClosedM1Time)", start)
            blocks[name] = source[start:end]
        self.assertEqual(len(blocks), 2)
        self.assertEqual(len(set(blocks.values())), 1, "Le bloc de gel diffère entre GOLD et BTC")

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
