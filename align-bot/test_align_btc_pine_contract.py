"""Contract tests for the dedicated BTC-only TradingView Pine indicator."""
from pathlib import Path
import unittest

PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_BTC_MTF_PRO_v25.pine"
MTF_PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_MTF_PRO_v25.pine"


class AlignBtcPineContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PINE.read_text(encoding="utf-8")
    def test_indicator_is_a_distinct_btc_only_script(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn('indicator("ALIGN BTC MTF PRO v25 (Dedicated)", shorttitle="ALIGN BTC v25"', source)
        self.assertIn('isBtc = str.contains(tickerUpper, "BTC") or str.contains(tickerUpper, "XBT")', source)
        self.assertIn("isGold = false", source)
        self.assertIn("isSupportedMarket = isBtc", source)
        self.assertIn('bridgeEnabled = input.bool(false, "Envoyer les snapshots au ROBOT V12", group=grpBridge)', source)
        self.assertIn('bridgeMarket = isBtc ? "BTCUSD" : "UNSUPPORTED"', source)
        self.assertIn('"source":"ALIGN_MTF_PRO_V25"', source)
        self.assertNotIn('bridgeMarket = isBtc ? "BTCUSD" : isGold ? "XAUUSD"', source)


    def test_btc_global_score_uses_closed_mtf_and_fixed_m15_momentum(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("rs += w * (array.get(rsisFermees, i) - 50) / 50", source)
        self.assertIn("score = 0.45 * trendS + 0.30 * rsiS + 0.25 * planMomS15", source)
        self.assertIn("momS reste réservé aux signaux locaux", source)
        self.assertIn("confirmation microstructure SCALP", source)
        self.assertIn('3 min " + (u3 ? "✅" : "⏳")', source)


    def test_btc_ui_and_bridge_use_the_strategy_specific_closed_mtf_gates(self):
        source = PINE.read_text(encoding="utf-8")
        bridge = next(line for line in source.splitlines() if line.startswith("bridgeClosedMtfOk = "))
        self.assertIn('stratFig == "SWING" ?', bridge)
        self.assertIn('stratFig == "DAY" ?', bridge)
        self.assertIn('stratFig == "SCALPING" ?', bridge)
        self.assertIn("nz(d3Fermee) == dirFig", bridge)
        self.assertIn("and u15 and u5 and u3 and u1", source)
        self.assertIn("nz(dDFermee) == dirFig", bridge)
        self.assertIn("nz(dWFermee) != -dirFig", bridge)
        self.assertIn("nz(d5Fermee) == dirFig", bridge)
        self.assertIn("nz(d1Fermee) == dirFig", bridge)
        mtf_source = MTF_PINE.read_text(encoding="utf-8")
        self.assertEqual(bridge, next(line for line in mtf_source.splitlines() if line.startswith("bridgeClosedMtfOk = ")))
        mtf_ui = next(line for line in mtf_source.splitlines() if line.startswith("planClosedMtfOkUi = "))
        btc_ui = next(line.strip() for line in source.splitlines() if line.strip().startswith("planClosedMtfOkUi = "))
        self.assertEqual(btc_ui, mtf_ui)
        self.assertLess(source.index("planConfirmedUi ="), source.index("planPreviewUi ="))
        self.assertLess(source.index("planPreviewUi ="), source.index("if voirPlan and planDrawUi"))
        self.assertIn("planConfirmedUi", source)
        self.assertIn("bridgeSignal = bridgeConfirmed ?", source)
        self.assertIn("intradayLong = nz(d15Fermee) == 1 and nz(d5Fermee) == 1 and nz(dDFermee) != -1", source)
        self.assertIn("dyOk  = dP != 0 and u15 and u5", source)
        self.assertIn("scOk  = dP != 0 and u15 and u5 and u3 and u1", source)
        self.assertIn("swOk  = dP != 0 and uD and not oW and u1h and not o4", source)


    def test_btc_and_general_indicators_share_identical_canonical_mtf_sampling(self):
        btc = PINE.read_text(encoding="utf-8")
        mtf = MTF_PINE.read_text(encoding="utf-8")

        def block(source, start, end):
            i = source.index(start)
            j = source.index(end, i)
            return source[i:j].strip()

        def function_block(source, start):
            lines = source.splitlines()
            i = next(i for i, line in enumerate(lines) if line.startswith(start))
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or lines[j].startswith("    ")):
                j += 1
            return "\n".join(lines[i:j]).strip()

        self.assertEqual(block(btc, "type EntryTriggerSnapshot", "f_etat() =>"), block(mtf, "type EntryTriggerSnapshot", "f_etat() =>"))
        for start in ("f_etat() =>", "f_etat_mtf(string tf) =>", "f_bridge_entry_snapshot() =>"):
            with self.subTest(helper=start):
                self.assertEqual(function_block(btc, start), function_block(mtf, start))

        for start, end in (
            ("f_niv() =>", "[rA15,"),
            ("f_plan_snapshot() =>", "[planOpen15,"),
            ("f_fibo_snapshot() =>", "\n\nf_fibo_mtf"),
            ("f_fibo_mtf(string tf) =>", "\nniveaux ="),
            ("f_plan(d, sMin", "[e, t1, t2, s, n1, n2]"),
        ):
            with self.subTest(helper=start):
                self.assertEqual(block(btc, start, end), block(mtf, start, end))

        def bridge_entry_block(source):
            start = source.index("bridgeEntryTf =")
            end = source.index("bridgeEntryTimeSafe =", start)
            return source[start:end]

        self.assertEqual(bridge_entry_block(btc), bridge_entry_block(mtf))

        for source in (btc, mtf):
            self.assertIn('tEnt = ent == planClose15 ? "au marché" : "ordre limite"', source)
            self.assertIn("contexteOpposeCourt", source)
            self.assertIn("contexteOpposeTxt", source)
            self.assertIn("nz(d120Fermee) == -dirFig", source)
            self.assertIn('"H2 "', source)
            for tf, high_name, low_name in (
                ('"15"', "fH", "fL"),
                ('"60"', "x1H", "x1L"),
                ('"240"', "x4H", "x4L"),
                ('"D"', "xDH", "xDL"),
            ):
                self.assertIn(f"[{high_name}, {low_name}] = f_fibo_mtf({tf})", source)
            self.assertIn("+ contexteOpposeCourt", next(line for line in source.splitlines() if line.strip().startswith("ligne = ")))
            request_sites = source.count("request.security(") + source.count("request.security_lower_tf(")
            self.assertLessEqual(request_sites, 40)
            self.assertIn("time_close <= timenow", source)
            self.assertIn('array<M1PlanSnapshot> m1PlanSnapshots = request.security_lower_tf(syminfo.tickerid, "1", f_m1_plan_snapshot())', source)
            self.assertIn("EtatMtfSnapshot etatRequested = request.security(syminfo.tickerid, tf, f_etat(), lookahead=barmerge.lookahead_off)", source)
            self.assertIn("NivMtfSnapshot nivRequested = request.security(syminfo.tickerid, tf, f_niv(), lookahead=barmerge.lookahead_off)", source)
            self.assertIn('PlanM15Snapshot planRequested = request.security(syminfo.tickerid, "15", f_plan_snapshot(), lookahead=barmerge.lookahead_off)', source)


    def test_btc_entry_trigger_timestamp_uses_closed_candle_close(self):
        source = PINE.read_text(encoding="utf-8")
        bridge_start = source.index("f_bridge_entry_snapshot() =>")
        bridge_end = source.index("\n\nbridgeEntryTf =", bridge_start)
        bridge_entry = source[bridge_start:bridge_end]
        self.assertIn("type EntryTriggerSnapshot", source)
        self.assertIn("EntryTriggerSnapshot.new(open, high, low, close, time_close, open[1], high[1], low[1], close[1], time_close[1], time_close <= timenow)", source)
        self.assertIn("time_close[1]", bridge_entry)
        self.assertNotIn("time[1]", bridge_entry)

    def test_gold_routing_is_not_present_in_the_dedicated_btc_export(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertNotIn('"XAUUSD"', source)
        self.assertNotIn('isGold = str.contains', source)
        self.assertIn('"UNSUPPORTED"', source)

    def test_every_timeframe_direction_comes_from_its_last_closed_candle(self):
        source = PINE.read_text(encoding="utf-8")
        for tf in ('"1"', '"3"', '"5"', '"10"', '"15"', '"30"', '"45"', '"60"', '"120"', '"240"', '"D"', '"W"'):
            self.assertIn(f"f_etat_mtf({tf})", source)
        self.assertIn("EtatMtfSnapshot etatRequested = request.security(syminfo.tickerid, tf, f_etat(), lookahead=barmerge.lookahead_off)", source)
        self.assertIn("time_close <= timenow", source)
        self.assertIn("dirs = array.from(nz(d1Fermee), nz(d3Fermee)", source)
        self.assertIn("intradayLong = nz(d15Fermee) == 1 and nz(d5Fermee) == 1 and nz(dDFermee) != -1", source)
        self.assertIn("intradayShort = nz(d15Fermee) == -1 and nz(d5Fermee) == -1 and nz(dDFermee) != 1", source)
        self.assertIn("dirBrut = zoneLongConfirmee ? 1 : zoneShortConfirmee ? -1 : intradayLong ? 1 : intradayShort ? -1", source)
        self.assertIn("dirStable = dirBrut", source)
        self.assertNotIn("var int dirStable = 0", source)

    def test_btc_strategy_and_entry_sl_targets_share_the_canonical_m15_plan(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("uW = nz(dWFermee) == dP", source)
        self.assertIn("uD = nz(dDFermee) == dP", source)
        self.assertIn("d4Strat = nz(d240Fermee)", source)
        self.assertIn("d1hStrat = nz(d60Fermee)", source)
        self.assertIn("d15Strat = nz(d15Fermee)", source)
        self.assertIn("d5Strat = nz(d5Fermee)", source)
        self.assertIn("d1Strat = nz(d1Fermee)", source)
        self.assertIn("float ent = planFigeOn ? entM : na", source)
        self.assertIn("entM := entC", source)
        self.assertIn("float tp1 = planFigeOn ? tp1M : na", source)
        self.assertIn("tp1M := tp1C", source)
        self.assertIn("float tp2 = planFigeOn ? tp2M : na", source)
        self.assertIn("tp2M := tp2C", source)
        self.assertIn("float sl = planFigeOn ? slM : na", source)
        self.assertIn("slM := slC", source)
        self.assertNotIn("var float ent = na", source)
        self.assertNotIn("var int dirStable = 0", source)
        self.assertIn("[planOpen15, planHigh15, planLow15, planClose15, planAtr15, planRsi15, planMom15, planMomPrev15, planVol15, planVolMoy15] = f_plan_snapshot_mtf()", source)

    def test_validation_score_and_risk_gate_use_canonical_m15_inputs(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("distE = math.abs(planClose15 - ent)", source)
        self.assertIn("distE <= 0.5 * planAtr15", source)
        self.assertIn("volOk = not na(planVol15) and planVol15 > 0 and not na(planVolMoy15) and planVolMoy15 > 0", source)
        self.assertIn('rsiT = strat == "SWING" ? nz(r60Fermee, 50) : strat == "DAY" ? nz(r5Fermee, 50) : nz(r1Fermee, 50)', source)
        self.assertIn('sensPlan = strat == "SWING" ? (longT > 0 ? 1 : longT < 0 ? -1 : 0) : (nz(d15Fermee) == nz(d5Fermee) ? nz(d15Fermee) : 0)', source)
        self.assertIn("planRiskRewardOk = not na(atr15) and atr15 > 0 and rrS >= gainMin and planRisk <= 1.5 * atr15", source)
        self.assertIn("and planRiskRewardOk and not na(ent)", source)
        self.assertIn("bridgeConfirmed = bridgePlanValid and planRiskRewardOk", source)
        self.assertIn("bridgePlanValid = m1DataReady and not m1StopPlanInvalidated and dirPlan != 0 and strat != \"\" and dirPlan == dirFig and strat == stratFig and not planGeometryMismatch and bridgePlanGeometryOk", source)

    def test_plan_and_confirmation_are_independent_of_the_chart_timeframe(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("longT += i >= 7 ? dv : 0", source)
        levels = source.split("f_dessus(refClose, refAtr) =>", 1)[1].split("[hau1, tH1, hau2, tH2]", 1)[0]
        self.assertIn("math.abs(v - a1) > refAtr * 0.3", levels)
        self.assertIn("math.abs(v - b1) > refAtr * 0.3", levels)
        self.assertNotIn("atrC", levels)
        self.assertIn("if voirPlan and planDrawUi", source)
        self.assertIn("ZONE PRÉVISIONNELLE — NON VALIDÉE", source)
        self.assertIn("planPreviewUi", source)
        self.assertIn("longT += i >= 7 ? dv : 0", source)

    def test_entry_stop_targets_and_table_keep_explanatory_hover_text(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn('eConf := label.new(bar_index + 30, ent, (planPendingUi ? "🟠 ENTRÉE ANTICIPÉE — NON VALIDÉE MTF" : "🎯 ENTRÉE PLANIFIÉE — ATTENTE DÉCLENCHEUR")', source)
        self.assertIn('tooltip="🎯 PRIX D\'ENTRÉE PLANIFIÉ : "', source)
        self.assertIn('tooltip="Stop placé derrière', source)
        self.assertIn('tooltip="Objectif 1 :', source)
        self.assertIn('tooltip="Objectif 2 :', source)
        self.assertIn("tooltip=tip", source)
        self.assertIn('table.cell(t, 11, 0, "1W"', source)
        # Hover labels must sit on the visible line endpoint.
        for anchor in (
            "eTP1 := label.new(x2, tp1,",
            "eTP2 := label.new(x2, tp2,",
            "eSL  := label.new(x2, sl,",
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, source)
        self.assertIn('tooltip=titre + "\\n" + plan', source)


    def test_all_optional_visual_elements_have_hover_explanations_in_both_indicators(self):
        for path in (PINE, MTF_PINE):
            source = path.read_text(encoding="utf-8")
            with self.subTest(indicator=path.name):
                for token in (
                    "FIBO 50 %",
                    "FIBO 61,8 %",
                    "FIBO 78,6 %",
                    "FIBONACCI 50 % DAILY",
                    "CONFLUENCE FIBONACCI",
                    "ESSOUFFLEMENT HAUSSIER / DIVERGENCE BAISSIÈRE",
                    "ESSOUFFLEMENT BAISSIER / DIVERGENCE HAUSSIÈRE",
                    "COMPRESSION QUI SE LIBÈRE",
                ):
                    with self.subTest(token=token):
                        self.assertIn(token, source)
                self.assertIn("tooltip=tip", source)
                self.assertNotIn("plotshape(voirEss", source)
                self.assertNotIn("plotchar(voirExpl", source)

    def test_main_mtf_ui_gate_matches_its_bridge_with_h1_h4_context_only_for_intraday(self):
        source = MTF_PINE.read_text(encoding="utf-8")
        ui = next(line for line in source.splitlines() if line.startswith("planClosedMtfOkUi = "))
        bridge = next(line for line in source.splitlines() if line.startswith("bridgeClosedMtfOk = "))
        self.assertEqual(ui.replace("planClosedMtfOkUi", "bridgeClosedMtfOk", 1), bridge)
        self.assertIn('stratFig == "SWING" ? (nz(dDFermee) == dirFig and nz(d60Fermee) == dirFig and nz(d240Fermee) != -dirFig and nz(dWFermee) != -dirFig)', ui)
        self.assertIn('stratFig == "DAY" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig)', ui)
        self.assertIn('stratFig == "SCALPING" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig and nz(d3Fermee) == dirFig and nz(d1Fermee) == dirFig)', ui)
        self.assertNotIn("nz(d60Fermee) != -dirFig", ui)


    def test_btc_plan_entry_marker_is_only_shown_after_the_canonical_plan_confirmation_gate(self):
        self.assertIn("if voirPlan and planAffUi and not planTargetReachedUi", self.source)
        self.assertIn('(planPendingUi ? "🟠 ENTRÉE ANTICIPÉE — NON VALIDÉE MTF" : "🎯 ENTRÉE PLANIFIÉE — ATTENTE DÉCLENCHEUR")', self.source)
        self.assertNotIn("if voirPlan and dirPlan != 0 and not na(sl) and not na(ent)", self.source)
        self.assertIn("PLAN LONG VALIDÉ — ATTENTE ENTRÉE", self.source)
        self.assertIn("PLAN SHORT VALIDÉ — ATTENTE ENTRÉE", self.source)
        self.assertNotIn("LONG CONFIRMÉ", self.source)
        self.assertNotIn("SHORT CONFIRMÉ", self.source)

    def test_btc_uses_one_explicit_planned_entry_marker_not_a_legacy_duplicate(self):
        self.assertNotIn("var line lE = na", self.source)
        self.assertNotIn("var label eE = na", self.source)
        self.assertNotIn("lE := line.new", self.source)
        self.assertNotIn('eE := label.new(x2, ent, "ENTRÉE "', self.source)
        self.assertIn('eConf := label.new(bar_index + 30, ent, (planPendingUi ? "🟠 ENTRÉE ANTICIPÉE — NON VALIDÉE MTF" : "🎯 ENTRÉE PLANIFIÉE — ATTENTE DÉCLENCHEUR")', self.source)
        self.assertIn("PRIX D'ENTRÉE PLANIFIÉ", self.source)

    def test_btc_visual_entry_trigger_matches_gold_fresh_closed_candle_gate(self):
        btc = PINE.read_text(encoding="utf-8")
        gold = MTF_PINE.read_text(encoding="utf-8")

        def trigger_block(source):
            start = source.index("bridgeEntryTfMs =")
            end = source.index("\n\nbridgePayload =", start)
            return source[start:end]

        self.assertEqual(trigger_block(btc), trigger_block(gold))
        for required in (
            "bridgeEntryFreshUi",
            "bridgeEntryOhlcValidUi",
            "bridgeEntryRetestedUi",
            "bridgeEntryDecisionUi",
            "bridgeEntryBeforeStopUi",
            "entryTriggeredUi = bridgeConfirmed and bridgeEntryFreshUi",
            "entryReadyUi = entryTriggeredUi",
            "RETEST + DÉCLENCHEUR LONG VALIDÉ",
            "RETEST + DÉCLENCHEUR SHORT VALIDÉ",
            "🟢 ZONE ATTEINTE — LONG PRÊT",
            "🔴 ZONE ATTEINTE — SHORT PRÊT",
        ):
            with self.subTest(required=required):
                self.assertIn(required, btc)

if __name__ == "__main__":
    unittest.main()
