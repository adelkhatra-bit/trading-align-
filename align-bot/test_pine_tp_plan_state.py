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
        # Le toucher de TP1 se mesure sur le TP1 gelé (tp1M) ; tout nouveau plan gelé remet cet état à zéro.
        start = self.source.index("varip int dirM = 0")
        end = self.source.index("// ═════════ LIGNES BLANCHES D'EXPLICATION", start)
        block = self.source[start:end]
        refreeze_start = block.index("if canonOk and not planMemeClos and (not planFigeOn or planMajM15)")
        refreeze = block[refreeze_start:block.index("if newM15 and not canonOk", refreeze_start)]
        self.assertIn("float tp1 = planFigeOn ? tp1M : na", block)
        self.assertIn("float tp2 = planFigeOn ? tp2M : na", block)
        self.assertIn("tp1M := tp1C", refreeze)
        self.assertIn("tp2M := tp2C", refreeze)
        self.assertIn("tp1Ok := false", refreeze)
        self.assertIn("bool m1TpTouched = dirM == 1 ? m1Bar.highPrice >= tp1M : dirM == -1 ? m1Bar.lowPrice <= tp1M : false", block)
        self.assertIn("if planFigeOn and not tp1Ok and dirM != 0 and not na(tp1M) and m1TpTouched", block)
        self.assertLess(refreeze_start, block.index("if planFigeOn and not tp1Ok and dirM != 0"))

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
        self.assertIn("planPendingUi = planAffUi and not planConfirmedUi and not planTargetReachedUi", self.source)
        self.assertIn("planDrawUi = planAffUi or planTargetReachedUi", self.source)
        self.assertIn("if voirPlan and planDrawUi", self.source)
        self.assertIn("ZONE PRÉVISIONNELLE — NON VALIDÉE", self.source)
        self.assertIn("ENTRÉE ANTICIPÉE — NON VALIDÉE MTF", self.source)
        bridge_line = next(line for line in self.source.splitlines() if line.startswith("bridgeConfirmed = "))
        self.assertIn('etatS == "CONFIRMÉ"', bridge_line)
        self.assertIn("scoreV >= scoreMin", bridge_line)
        self.assertNotIn("planPreviewUi", bridge_line)
        self.assertNotIn("if voirPlan and dirPlan != 0", self.source)
        self.assertIn("voirTP2 and tp1Ok and voirPlan and planTargetReachedUi", self.source)

    def test_decision_line_checks_invalidation_then_tp1_then_entry_zone_first(self):
        decision = next(line for line in self.source.splitlines() if line.startswith("decisionS = "))
        self.assertLess(decision.index("m1StopPlanInvalidated"), decision.index("planTargetReachedUi"))
        self.assertLess(decision.index("planTargetReachedUi"), decision.index("planEntryPassedUi"))
        self.assertLess(decision.index("planEntryPassedUi"), decision.index("planConfirmedUi"))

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
        self.assertIn('stratFig == "SWING" ? "H1"', self.source)
        self.assertIn('stratFig == "DAY" ? "M5"', self.source)
        self.assertIn('stratFig == "SCALPING" ? "M1"', self.source)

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
        self.assertIn('stratFig == "SWING" ? (nz(dDFermee) == dirFig', self.source)
        self.assertIn('stratFig == "DAY" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig)', self.source)
        self.assertIn('stratFig == "SCALPING" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig and nz(d3Fermee) == dirFig and nz(d1Fermee) == dirFig)', self.source)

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
        expected = "entryReadyUi = entryTriggeredUi and close >= zBas and close <= zHaut and (dirFig == 1 ? close > (zBas + zHaut) / 2 : dirFig == -1 ? close < (zBas + zHaut) / 2 : false)"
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
        self.assertIn("m1StopConsecutive >= 1", self.source)
        self.assertIn("m1StopPlanInvalidated := true", self.source)
        self.assertIn("CASSURE M1 — bougie 1 min clôturée", self.source)
        self.assertIn("bridgePlanValid = m1DataReady and not m1StopPlanInvalidated", self.source)
        self.assertIn("une bougie 1 min a clôturé au-delà", self.source)

    def test_plan_identity_is_not_reinitialized_on_every_tick_after_a_direction_change(self):
        # Gel : sens, stratégie et niveaux ne changent qu'à la clôture M15 (ou quand aucun plan n'est gelé).
        self.assertIn("varip int dirM = 0", self.source)
        self.assertIn("bool planMajM15 = planFigeOn and newM15 and (planClos or ((dirPlan != dirM or strat != stratM) and time >= planVerrouFinMs))", self.source)
        self.assertIn("if canonOk and not planMemeClos and (not planFigeOn or planMajM15)", self.source)
        self.assertIn("dirM := dirPlan", self.source)
        self.assertIn("stratM := strat", self.source)
        self.assertIn("int dirFig = planFigeOn ? dirM : 0", self.source)
        self.assertNotIn("planTpChange", self.source)
        self.assertNotIn("dirPlan != nz(dirPlan[1])", self.source)


class PineCibleScalpingJusquA4h(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PINE.read_text(encoding="utf-8")

    def test_plage_de_cible_scalping_inclut_les_niveaux_4h(self):
        # Index 8-11 = 4 h. Le scalping doit pouvoir viser un niveau 4 h (et le libellé affiché doit le dire).
        self.assertIn("cMaxP = profNiv == 3 ? 15 : profNiv == 2 ? 11 : profNiv == 1 ? 11 : 15", self.source)
        self.assertIn("TP 15 min / 1h / 4h • validation clôture 1 min", self.source)


if __name__ == "__main__":
    unittest.main()
