"""Contract tests for the dedicated BTC-only TradingView Pine indicator."""
from pathlib import Path
import unittest

PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_BTC_MTF_PRO_v25.pine"
MTF_PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_MTF_PRO_v25.pine"


class AlignBtcPineContract(unittest.TestCase):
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
        self.assertIn('strat == "SWING" ?', bridge)
        self.assertIn('strat == "DAY" ?', bridge)
        self.assertIn('strat == "SCALPING" ?', bridge)
        self.assertIn("nz(d3Fermee) == dirPlan", bridge)
        self.assertIn("and u15 and u5 and u3 and u1", source)
        self.assertIn("nz(dDFermee) == dirPlan", bridge)
        self.assertIn("nz(dWFermee) != -dirPlan", bridge)
        self.assertIn("nz(d5Fermee) == dirPlan", bridge)
        self.assertIn("nz(d1Fermee) == dirPlan", bridge)
        mtf_source = MTF_PINE.read_text(encoding="utf-8")
        self.assertEqual(bridge, next(line for line in mtf_source.splitlines() if line.startswith("bridgeClosedMtfOk = ")))
        mtf_ui = next(line for line in mtf_source.splitlines() if line.startswith("planClosedMtfOkUi = "))
        btc_ui = next(line.strip() for line in source.splitlines() if line.strip().startswith("planClosedMtfOkUi = "))
        self.assertEqual(btc_ui, mtf_ui)
        self.assertLess(source.index("planConfirmedUi ="), source.index("planDisplayUi ="))
        self.assertIn("planDisplayUi = planConfirmedUi or planTargetReachedUi", source)
        self.assertIn("if voirPlan and planDisplayUi", source)
        self.assertIn("planConfirmedUi", source)
        self.assertIn("bridgeSignal = bridgeConfirmed ?", source)
        self.assertIn("if voirPlan and planConfirmedUi and not na(sl) and not na(ent)", source)
        self.assertIn("decisionPlanUi = planTargetReachedUi ?", source)
        self.assertIn('planTargetReachedUi ? "ENTRÉE HISTORIQUE — TP1 ATTEINT "', source)
        self.assertIn('tooltip=planTargetReachedUi ? "⛔ TP1 ATTEINT — ce prix est historique, ne pas entrer."', source)
        self.assertIn('tooltip=planTargetReachedUi ? "⛔ TP1 ATTEINT — NE PAS ENTRER. Le plan est terminé. Les niveaux restent visibles uniquement pour le suivi."', source)
        self.assertIn('tooltip=planTargetReachedUi ? "⛔ TP1 ATTEINT — NE PAS ENTRER. Trait conservé uniquement pour le suivi du plan."', source)


    def test_btc_and_general_indicators_share_identical_m1_tp1_lifecycle(self):
        btc = PINE.read_text(encoding="utf-8")
        mtf = MTF_PINE.read_text(encoding="utf-8")

        def block(source, start, end):
            i = source.index(start)
            j = source.index(end, i)
            return source[i:j].strip()

        for source in (btc, mtf):
            self.assertIn("f_tp1_reached_m1(int planDir, float planEntry, float planStop, float planTp1, float planTp2, string planStrategy) =>", source)
            self.assertIn('[planPriceM1, tp1ReachedOnM1] = request.security(syminfo.tickerid, "1", [close, f_tp1_reached_m1(dirPlan, ent, sl, tp1, tp2, strat)]', source)
            self.assertIn("planTargetReachedUi = ", source)
            self.assertIn("or tp1ReachedOnM1", next(line for line in source.splitlines() if line.startswith("planTargetReachedUi =")))

        self.assertEqual(
            block(btc, "f_tp1_reached_m1(int planDir", "var float tp1M = na"),
            block(mtf, "f_tp1_reached_m1(int planDir", "var float tp1M = na"),
        )
        self.assertEqual(
            next(line for line in btc.splitlines() if line.startswith('[planPriceM1, tp1ReachedOnM1] = request.security')),
            next(line for line in mtf.splitlines() if line.startswith('[planPriceM1, tp1ReachedOnM1] = request.security')),
        )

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
            self.assertIn("nz(d120Fermee) == -dirPlan", source)
            self.assertIn('"H2 "', source)
            for tf, high_name, low_name in (
                ('"15"', "fH", "fL"),
                ('"60"', "x1H", "x1L"),
                ('"240"', "x4H", "x4L"),
                ('"D"', "xDH", "xDL"),
            ):
                self.assertIn(f"[{high_name}, {low_name}] = f_fibo_mtf({tf})", source)
            self.assertIn("+ contexteOpposeCourt", next(line for line in source.splitlines() if line.strip().startswith("ligne = ")))
            request_sites = source.count("request.security(")
            self.assertLessEqual(request_sites, 40)
            self.assertIn("time_close <= timenow", source)
            self.assertNotIn("request.security_lower_tf", source)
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
        self.assertIn("dirBrut = zoneLongConfirmee ? 1 : zoneShortConfirmee ? -1 : longT >= 2 ? 1 : longT <= -2 ? -1 : 0", source)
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
        self.assertIn("ent = entC", source)
        self.assertIn("tp1 = tp1C", source)
        self.assertIn("tp2 = tp2C", source)
        self.assertIn("sl = slC", source)
        self.assertNotIn("var float ent = na", source)
        self.assertNotIn("var int dirStable = 0", source)
        self.assertIn("[planOpen15, planHigh15, planLow15, planClose15, planAtr15, planRsi15, planMom15, planMomPrev15, planVol15, planVolMoy15] = f_plan_snapshot_mtf()", source)

    def test_validation_score_and_risk_gate_use_canonical_m15_inputs(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("distE = math.abs(planClose15 - ent)", source)
        self.assertIn("distE <= 0.5 * planAtr15", source)
        self.assertIn("volOk = not na(planVol15) and planVol15 > 0 and not na(planVolMoy15) and planVolMoy15 > 0", source)
        self.assertIn('rsiT = strat == "SWING" ? nz(r60Fermee, 50) : strat == "DAY" ? nz(r5Fermee, 50) : nz(r1Fermee, 50)', source)
        self.assertIn("sensPlan = longT > 0 ? 1 : longT < 0 ? -1 : 0", source)
        self.assertIn("planRiskRewardOk = not na(atr15) and atr15 > 0 and rrS >= 2.0 and planRisk <= 1.5 * atr15", source)
        self.assertIn("and planRiskRewardOk and not na(ent)", source)
        self.assertIn("bridgeConfirmed = bridgePlanValid and planRiskRewardOk", source)
        self.assertIn("bridgePlanValid = dirPlan != 0 and strat != \"\" and dirPlan == dirFig and strat == stratFig and not planGeometryMismatch and bridgePlanGeometryOk", source)
        bridge_valid = next(line for line in source.splitlines() if line.startswith("bridgePlanValid = "))
        self.assertIn("not planTargetReachedUi", bridge_valid)
        self.assertIn("not planEntryPassedUi", bridge_valid)

    def test_plan_and_confirmation_are_independent_of_the_chart_timeframe(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("longT += i >= 7 ? dv : 0", source)
        levels = source.split("f_dessus(refClose, refAtr) =>", 1)[1].split("[hau1, tH1, hau2, tH2]", 1)[0]
        self.assertIn("math.abs(v - a1) > refAtr * 0.3", levels)
        self.assertIn("math.abs(v - b1) > refAtr * 0.3", levels)
        self.assertNotIn("atrC", levels)
        self.assertIn("if voirPlan and planDisplayUi", source)
        self.assertIn("planDisplayUi = planConfirmedUi or planTargetReachedUi", source)
        self.assertIn("longT += i >= 7 ? dv : 0", source)

    def test_entry_stop_targets_and_table_keep_explanatory_hover_text(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("eE := label.new", source)
        self.assertIn('tooltip="ENTRÉE ALIGN', source)
        self.assertIn('tooltip="Stop placé derrière', source)
        self.assertIn('tooltip="Objectif 1 :', source)
        self.assertIn('tooltip="Objectif 2 :', source)
        self.assertIn("tooltip=tip", source)
        self.assertIn('table.cell(t, 11, 0, "1W"', source)
        # Hover labels must sit on the visible line endpoint.
        for anchor in (
            "eE := label.new(x2, ent,",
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

    def test_main_mtf_ui_gate_matches_its_bridge_for_confirmed_scalp_reversal(self):
        source = MTF_PINE.read_text(encoding="utf-8")
        ui = next(line for line in source.splitlines() if line.startswith("planClosedMtfOkUi = "))
        bridge = next(line for line in source.splitlines() if line.startswith("bridgeClosedMtfOk = "))
        reversal_exception = "(nz(d60Fermee) != -dirPlan or (dirPlan == 1 and retLongConfirme) or (dirPlan == -1 and retShortConfirme))"
        self.assertIn(reversal_exception, ui)
        self.assertIn(reversal_exception, bridge)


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
            "🟢 DÉCLENCHEUR LONG VALIDÉ",
            "🔴 DÉCLENCHEUR SHORT VALIDÉ",
            "🟢 ZONE ATTEINTE — LONG PRÊT",
            "🔴 ZONE ATTEINTE — SHORT PRÊT",
        ):
            with self.subTest(required=required):
                self.assertIn(required, btc)

if __name__ == "__main__":
    unittest.main()
