from pathlib import Path
import re
import unittest


PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_MTF_PRO_v25.pine"
PINE_V24 = Path(__file__).resolve().parent / "pine" / "ALIGN_MTF_PRO_v24.pine"
TIMEFRAMES = ("M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1")


class PineTpPlanStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PINE.read_text(encoding="utf-8")
        cls.source_v24 = PINE_V24.read_text(encoding="utf-8")

    def test_tp_touch_state_is_bound_to_current_plan_levels(self):
        start = self.source.index("varip bool tp1Ok = false")
        end = self.source.index("// ═════════ LIGNES BLANCHES D'EXPLICATION", start)
        block = self.source[start:end]
        self.assertIn("(not na(tp1) and not na(tp1M) and tp1 != tp1M)", block)
        self.assertIn("(not na(tp2) and not na(tp2M) and tp2 != tp2M)", block)
        self.assertIn("(na(tp1) != na(tp1M))", block)
        self.assertIn("(na(tp2) != na(tp2M))", block)
        self.assertLess(block.index("if planTpChange"), block.index("if not tp1Ok and dirPlan"))

    def test_v24_is_a_context_only_companion_and_does_not_publish_a_second_plan_by_default(self):
        self.assertIn("voirPlan = false", self.source_v24)
        self.assertIn("voirFibo = false", self.source_v24)
        self.assertIn("voirSignauxV24 = false", self.source_v24)
        self.assertIn("PRESSION À LA RÉSISTANCE (CONTEXTE)", self.source_v24)
        self.assertIn("BIAIS HAUSSIER — CONTEXTE", self.source_v24)
        self.assertIn("CONTEXTE MTF v24 — clôtures par unité • décision et plan sur v25", self.source_v24)
        self.assertIn("dirsFermees = array.from(nz(d1Fermee), nz(d3Fermee)", self.source_v24)
        self.assertIn("dv = array.get(dirsFermees, i)", self.source_v24)
        self.assertIn("Bougie en formation :", self.source_v24)
        self.assertIn("CONTEXTE UNIQUEMENT", self.source_v24)
        self.assertLessEqual(self.source_v24.count("request.security("), 40)

    def test_pending_plan_levels_are_visible_without_executable_confirmation(self):
        self.assertIn("planConfirmedUi = m1DataReady and not m1StopPlanInvalidated and dirPlan != 0 and strat != \"\" and dirPlan == dirFig", self.source)
        self.assertIn("planPreviewUi = m1DataReady and not m1StopPlanInvalidated", self.source)
        self.assertIn("planPendingUi = planPreviewUi and not planConfirmedUi", self.source)
        self.assertIn("planDrawUi = planConfirmedUi or planPreviewUi or planTargetReachedUi", self.source)
        self.assertIn("if voirPlan and planDrawUi", self.source)
        self.assertIn("ZONE PRÉVISIONNELLE — NON VALIDÉE", self.source)
        self.assertIn("ENTRÉE ANTICIPÉE — NON VALIDÉE MTF", self.source)
        bridge_line = next(line for line in self.source.splitlines() if line.startswith("bridgeConfirmed = "))
        self.assertIn('etatS == "CONFIRMÉ"', bridge_line)
        self.assertIn("scoreV >= 75", bridge_line)
        self.assertNotIn("planPreviewUi", bridge_line)
        self.assertNotIn("if voirPlan and dirPlan != 0", self.source)
        self.assertIn("voirTP2 and tp1Ok and voirPlan and planTargetReachedUi", self.source)

    def test_visual_confirmation_line_and_label_are_preserved_without_entry_marker(self):
        self.assertIn("lConf := line.new(bar_index, ent, bar_index + 30, ent", self.source)
        self.assertIn('eConf := label.new(bar_index + 30, ent, (planPendingUi ? "🟠 ENTRÉE ANTICIPÉE — NON VALIDÉE MTF" : "🎯 ENTRÉE PLANIFIÉE — ATTENTE DÉCLENCHEUR")', self.source)
        self.assertIn('tooltip="🎯 PRIX D\'ENTRÉE PLANIFIÉ : " + px(ent)', self.source)
        self.assertIn("line.delete(lConf)", self.source)
        self.assertIn("label.delete(eConf)", self.source)
        self.assertNotIn('eE := label.new(x1, ent, "ENTRÉE "', self.source)
        self.assertNotIn("lE := line.new(x1, ent", self.source)
        self.assertIn("var table t = table.new(pos, 12, 3", self.source)
        self.assertIn("lZH := line.new(x1, zMil", self.source)

    def test_targets_and_stop_visual_contract_is_preserved(self):
        self.assertIn('eTP1 := label.new(x2, tp1, (planPendingUi ? "TP1 PRÉVU " : "TP1 ") + px(tp1)', self.source)
        self.assertIn('eTP2 := label.new(x2, tp2, (planPendingUi ? "TP2 PRÉVU " : "TP2 ") + px(tp2)', self.source)
        self.assertIn('eSL  := label.new(x2, sl, (planPendingUi ? "STOP PRÉVISIONNEL " : "STOP ") + px(sl)', self.source)
        self.assertIn('voirTP2  = input.bool(false, "TP1 touché : garder TP1 + afficher TP2", group=grpX)', self.source)
        self.assertIn('label.set_text(eTP1, "✅ TP1 TOUCHÉ " + px(tp1M)', self.source)
        self.assertIn('label.set_text(eTP2, "🎯 TP2 VISÉ " + px(tp2M)', self.source)

    def test_bridge_exports_all_twelve_timeframes_and_strategy_trigger_map(self):
        self.assertIn("bridgePayload =", self.source)
        for tf in TIMEFRAMES:
            self.assertRegex(self.source, rf'"{tf}"\s*:\{{')
        self.assertIn('strat == "SWING" ? "H1"', self.source)
        self.assertIn('strat == "DAY" ? "M5"', self.source)
        self.assertIn('strat == "SCALPING" ? "M1"', self.source)

    def test_all_eleven_displayed_and_bridged_directions_use_the_last_closed_candle(self):
        for name in ("d1Fermee", "d3Fermee", "d5Fermee", "d10Fermee", "d15Fermee",
                     "d30Fermee", "d45Fermee", "d60Fermee", "d120Fermee", "d240Fermee", "dDFermee"):
            self.assertIn(name, self.source)
        self.assertIn('[d2, s2, r2, d3Fermee, r2Fermee, bridgeTimeM3] = f_etat_mtf("3")', self.source)
        self.assertIn("dirsFermees = array.from(nz(d1Fermee), nz(d3Fermee), nz(d5Fermee)", self.source)
        self.assertIn("dvLive = array.get(dirs, i)", self.source)
        self.assertIn("dv = array.get(dirsFermees, i)", self.source)
        self.assertIn("Bougie en formation :", self.source)
        for name in ("d1Fermee", "d3Fermee", "d5Fermee", "d10Fermee", "d15Fermee",
                     "d30Fermee", "d45Fermee", "d60Fermee", "d120Fermee", "d240Fermee", "dDFermee", "dWFermee"):
            self.assertIn(f"f_align_v25_json_int(nz({name}))", self.source)
        self.assertIn("f_align_v25_json_dir(nz(d1Fermee))", self.source)
        self.assertIn("str.tostring(bullFermee)", self.source)
        self.assertIn("str.tostring(bearFermee)", self.source)
        self.assertIn("d5Strat = nz(d5Fermee)", self.source)
        self.assertIn("d1Strat = nz(d1Fermee)", self.source)
        self.assertIn("uD  = nz(dDFermee) == dP", self.source)
        self.assertIn("uW  = nz(dWFermee) == dP", self.source)
        self.assertIn('strat == "SWING" ? (nz(dDFermee) == dirPlan', self.source)
        self.assertIn('strat == "DAY" ? (nz(d60Fermee) == dirPlan and nz(d5Fermee) == dirPlan', self.source)
        self.assertIn('strat == "SCALPING" ? ((nz(d60Fermee) != -dirPlan or (dirPlan == 1 and retLongConfirme) or (dirPlan == -1 and retShortConfirme)) and nz(d15Fermee) == dirPlan and nz(d5Fermee) == dirPlan and nz(d3Fermee) == dirPlan and nz(d1Fermee) == dirPlan)', self.source)

    def test_visual_and_bridge_share_the_coach_risk_reward_and_atr_gate(self):
        self.assertRegex(self.source, r'gainMin\s*=\s*input\.float\(1\.5, "Gain minimum du TP1 \(x le risque\)"')
        self.assertIn("planRiskRewardOk = not na(atr15) and atr15 > 0 and rrS >= gainMin and planRisk <= 1.5 * atr15", self.source)
        self.assertIn("and bridgePlanGeometryOk and planRiskRewardOk and not na(ent)", self.source)
        self.assertIn("bridgeConfirmed = bridgePlanValid and planRiskRewardOk", self.source)
        self.assertIn("AUCUNE ENTRÉE : risque ou gain/risque insuffisant", self.source)
        self.assertIn("PLAN VALIDÉ : attendre le déclencheur", self.source)

    def test_risk_reward_ratio_is_declared_before_plan_confirmation_gate(self):
        rr_s = self.source.index("rrS =")
        risk_gate = self.source.index("planRiskRewardOk =")
        rr_later = self.source.index("rr  =")
        self.assertLess(rr_s, risk_gate)
        self.assertLess(risk_gate, rr_later)
        risk_line = next(line for line in self.source.splitlines() if line.startswith("planRiskRewardOk ="))
        self.assertIn("rrS >= gainMin", risk_line)

    def test_entry_ready_uses_current_chart_price_like_the_bridge_not_only_trigger_bar_close(self):
        expected = "entryReadyUi = entryTriggeredUi and close >= zBas and close <= zHaut and (dirPlan == 1 ? close > (zBas + zHaut) / 2 : dirPlan == -1 ? close < (zBas + zHaut) / 2 : false)"
        self.assertIn(expected, self.source)
        self.assertNotIn("entryReadyUi = entryTriggeredUi and bridgeEntryClose >=", self.source)

    def test_visual_plan_status_does_not_claim_entry_is_already_executable(self):
        self.assertIn("PLAN LONG VALIDÉ — ATTENTE ENTRÉE", self.source)
        self.assertIn("PLAN SHORT VALIDÉ — ATTENTE ENTRÉE", self.source)
        self.assertNotIn("▲ LONG CONFIRMÉ", self.source)
        self.assertNotIn("▼ SHORT CONFIRMÉ", self.source)

    def test_entry_sl_tp_geometry_is_guarded_before_bridge_publication(self):
        self.assertIn("bridgePlanValid =", self.source)
        self.assertRegex(self.source, r"bridgePlanValid\s*=\s*m1DataReady and not m1StopPlanInvalidated and dirPlan != 0")
        self.assertIn('f_align_v25_json_num(bridgePlanValid ? ent : na)', self.source)
        self.assertIn('f_align_v25_json_num(bridgePlanValid ? sl : na)', self.source)
        self.assertIn('f_align_v25_json_num(bridgePlanValid ? tp1 : na)', self.source)
        self.assertIn('f_align_v25_json_num(bridgePlanValid ? tp2 : na)', self.source)


    def test_m1_stop_break_processes_every_new_closed_intrabar_in_order(self):
        self.assertIn('array<M1PlanSnapshot> m1PlanSnapshots = request.security_lower_tf(syminfo.tickerid, "1", f_m1_plan_snapshot())', self.source)
        self.assertIn("varip int m1PlanLastProcessedTime = na", self.source)
        self.assertIn('request.security(syminfo.tickerid, "1", [close[1], time_close[1]], lookahead=barmerge.lookahead_off)', self.source)
        self.assertIn("m1FallbackFresh = not na(m1FallbackTime)", self.source)
        self.assertIn("timenow - m1FallbackTime <= 90000", self.source)
        self.assertIn("m1DataReady = not na(planPriceM1) and not na(latestClosedM1Time) and timenow - latestClosedM1Time <= 90000", self.source)
        self.assertIn("varip int m1StopConsecutive = 0", self.source)
        self.assertIn("varip bool m1StopPlanInvalidated = false", self.source)
        self.assertIn("m1Probe.closeTime <= m1PlanLastProcessedTime", self.source)
        self.assertIn("m1Bar.closeTime <= timenow", self.source)
        self.assertIn("m1Bar.closeTime - m1PlanLastProcessedTime == 60000", self.source)
        self.assertIn("m1PlanLastProcessedTime := m1Bar.closeTime", self.source)
        self.assertIn("m1StopConsecutive >= 2", self.source)
        self.assertIn("m1StopPlanInvalidated := true", self.source)
        self.assertIn("ALERTE M1 — première clôture", self.source)
        self.assertIn("CASSURE M1 CONFIRMÉE", self.source)
        self.assertIn("bridgePlanValid = m1DataReady and not m1StopPlanInvalidated", self.source)
        self.assertIn("2 clôtures M1 consécutives", self.source)

    def test_plan_identity_is_not_reinitialized_on_every_tick_after_a_direction_change(self):
        self.assertIn("varip int dirM = 0", self.source)
        self.assertIn("planTpChange = dirPlan != dirM or", self.source)
        self.assertIn("dirM := dirPlan", self.source)
        self.assertNotIn("dirPlan != nz(dirPlan[1])", self.source)



if __name__ == "__main__":
    unittest.main()
