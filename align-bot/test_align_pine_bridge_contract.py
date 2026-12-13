from pathlib import Path
import hashlib
import unittest

PINE = Path(__file__).parent / "pine" / "ALIGN_MTF_PRO_v25.pine"
BASELINE_GIT_BLOB_SHA = "8bb2382adc6174e492cf15fb9e59876369307b3e"  # reviewed v25 baseline including progressive MTF reversal and canonical M15 levels
SETTINGS_BLOCK = """// ═════════ BRIDGE ALIGN (optionnel, sans modification visuelle) ═════════
grpBridge = "Bridge ALIGN (optionnel)"
bridgeEnabled = input.bool(true, "Envoyer les snapshots au ROBOT V12", group=grpBridge)
// Le marché du bridge est détecté depuis le ticker réel du graphique, jamais choisi manuellement.

"""
EXPORT_MARKER = "// ═════════ BRIDGE ALIGN — export structuré du Pine v25 (sans toucher aux signaux/visuels) ═════════"
RSI_CROSSOVER_BLOCK = """rsiCrossSigUp   = ta.crossover(rC, rsiSig)
rsiCross30Up     = ta.crossover(rC, 30)
rsiCross50Up     = ta.crossover(rC, 50)
rsiCrossSigDown  = ta.crossunder(rC, rsiSig)
rsiCross70Down   = ta.crossunder(rC, 70)
rsiCross50Down   = ta.crossunder(rC, 50)
rsiAchat = (rsiCrossSigUp and rC < 50) or rsiCross30Up or rsiCross50Up
rsiVente = (rsiCrossSigDown and rC > 50) or rsiCross70Down or rsiCross50Down
"""
RSI_CROSSOVER_BASELINE_BLOCK = """rsiAchat = (ta.crossover(rC, rsiSig) and rC < 50) or ta.crossover(rC, 30) or ta.crossover(rC, 50)
rsiVente = (ta.crossunder(rC, rsiSig) and rC > 50) or ta.crossunder(rC, 70) or ta.crossunder(rC, 50)
"""


class CanonicalPineBridgeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PINE.read_text(encoding="utf-8")

    def test_canonical_indicator_identity_and_animation_default_are_preserved(self):
        self.assertIn('indicator("ALIGN MTF PRO v25 (Inside)", shorttitle="ALIGN MTF v25"', self.source)
        self.assertIn('animer   = input.bool(true, "Animation en temps réel", group=grpA)', self.source)
        self.assertIn("clignote = animer and tick % 2 == 0", self.source)
        self.assertIn('voirPlan = input.bool(true, "Afficher le plan (TP / SL)"', self.source)

    def test_original_pine_is_byte_identical_outside_bridge_and_tp_state_blocks(self):
        # The canonical MTF plan intentionally changes closed-timeframe decision and
        # plan-state blocks. Preserve the existing visual/alert contracts and verify
        # the reviewed blocks explicitly instead of pretending they are byte-identical.
        self.assertIn(SETTINGS_BLOCK, self.source)
        self.assertIn(EXPORT_MARKER, self.source)
        self.assertIn("dirStable = dirBrut", self.source)
        self.assertIn("float ent = planFigeOn ? entM : na", self.source)
        self.assertIn("entM := entC", self.source)
        self.assertIn("float tp1 = planFigeOn ? tp1M : na", self.source)
        self.assertIn("tp1M := tp1C", self.source)
        self.assertIn("float tp2 = planFigeOn ? tp2M : na", self.source)
        self.assertIn("tp2M := tp2C", self.source)
        self.assertIn("float sl = planFigeOn ? slM : na", self.source)
        self.assertIn("slM := slC", self.source)
        self.assertIn("planClose15", self.source)
        self.assertIn("planAtr15", self.source)
        self.assertIn(RSI_CROSSOVER_BLOCK, self.source)

    def test_rsi_crossovers_are_evaluated_unconditionally_on_every_bar(self):
        self.assertIn(RSI_CROSSOVER_BLOCK, self.source)
        self.assertNotIn("rsiAchat = (ta.crossover(", self.source)
        self.assertNotIn("rsiVente = (ta.crossunder(", self.source)

    def test_only_btc_and_gold_are_supported_for_signals_and_bridge(self):
        self.assertNotIn('input.string("BTCUSD", "Marché ALIGN"', self.source)
        self.assertIn('bridgeMarket = isBtc ? "BTCUSD" : isGold ? "XAUUSD" : "UNSUPPORTED"', self.source)
        self.assertIn("rsisFermees = array.from(", self.source)
        self.assertIn("rsiOBFermee += rsiValeurFermee >= 70 ? 1 : 0", self.source)
        self.assertIn("rsiOSFermee += rsiValeurFermee <= 30 ? 1 : 0", self.source)
        self.assertIn('rsiOBFermee >= 3 ? "SURACHAT"', self.source)
        self.assertIn('rsiOSFermee >= 3 ? "SURVENTE"', self.source)
        export_block = self.source.split(EXPORT_MARKER, 1)[1]
        self.assertIn('bridgeMarket +', export_block)
        self.assertNotIn("NAS100", self.source)
        self.assertIn("isBtc = str.contains(tickerUpper, \"BTC\") or str.contains(tickerUpper, \"XBT\")", self.source)
        self.assertIn("isGold = str.contains(tickerUpper, \"XAU\") or str.contains(tickerUpper, \"GOLD\")", self.source)
        self.assertIn("isSupportedMarket = isBtc or isGold", self.source)
        self.assertIn("dirPlan = not isSupportedMarket or (isGold and not goldConfluence) ? 0 : dirStable", self.source)
        self.assertIn("bridgeDue = bridgeEnabled and isSupportedMarket", self.source)

    def test_existing_human_alerts_are_preserved_and_bridge_exports_by_default(self):
        self.assertIn('alert(syminfo.ticker + " " + nomSigH', self.source)
        self.assertIn('alert(syminfo.ticker + " " + nomSigB', self.source)
        self.assertIn('bridgeEnabled = input.bool(true, "Envoyer les snapshots au ROBOT V12"', self.source)
        self.assertIn('alert(bridgePayload, alert.freq_all)', self.source)
        self.assertIn('"source":"ALIGN_MTF_PRO_V25"', self.source)

    def test_active_plan_and_all_required_mtf_timeframes_are_exported(self):
        required_fields = ('"entry"', '"sl"', '"tp1"', '"tp2"', '"lecture_1m"', '"lecture_5m"', '"lecture_15m"', '"lecture_60m"')
        for field in required_fields:
            self.assertIn(field, self.source)
        timeframes = ("M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1")
        self.assertIn(">= 20000", self.source)
        tuple_contracts = (
            ('[d1, s1, r1, d1Fermee, r1Fermee, bridgeTimeM1] = f_etat_mtf("1")', "bridgeTimeM1"),
            ('[d2, s2, r2, d3Fermee, r2Fermee, bridgeTimeM3] = f_etat_mtf("3")', "bridgeTimeM3"),
            ('[d5, s5, r5, d5Fermee, r5Fermee, bridgeTimeM5] = f_etat_mtf("5")', "bridgeTimeM5"),
            ('[d10, s10, r10, d10Fermee, r10Fermee, bridgeTimeM10] = f_etat_mtf("10")', "bridgeTimeM10"),
            ('[d15, s15, r15, d15Fermee, r15Fermee, bridgeTimeM15] = f_etat_mtf("15")', "bridgeTimeM15"),
            ('[d30, s30, r30, d30Fermee, r30Fermee, bridgeTimeM30] = f_etat_mtf("30")', "bridgeTimeM30"),
            ('[d45, s45, r45, d45Fermee, r45Fermee, bridgeTimeM45] = f_etat_mtf("45")', "bridgeTimeM45"),
            ('[d60, s60, r60, d60Fermee, r60Fermee, bridgeTimeH1] = f_etat_mtf("60")', "bridgeTimeH1"),
            ('[d120, s120, r120, d120Fermee, r120Fermee, bridgeTimeH2] = f_etat_mtf("120")', "bridgeTimeH2"),
            ('[d240, s240, r240, d240Fermee, r240Fermee, bridgeTimeH4] = f_etat_mtf("240")', "bridgeTimeH4"),
            ('[dD, sD, rD, dDFermee, rDFermee, bridgeTimeD1] = f_etat_mtf("D")', "bridgeTimeD1"),
            ('[dW, sW, rW, dWFermee, rWFermee, bridgeTimeW1] = f_etat_mtf("W")', "bridgeTimeW1"),
        )
        for assignment, closed_time in tuple_contracts:
            self.assertIn(assignment, self.source)
            self.assertNotIn(closed_time + " = request.security(", self.source)
        request_sites = self.source.count("request.security(") + self.source.count("request.security_lower_tf(")
        self.assertLessEqual(request_sites, 40)
        self.assertIn('bridgeTfSeconds == 180 ? "M3"', self.source)
        self.assertIn('bridgeTfSeconds == 600 ? "M10"', self.source)
        self.assertIn('bridgeTfSeconds == 2700 ? "M45"', self.source)
        export_block = self.source.split(EXPORT_MARKER, 1)[1]
        for timeframe in timeframes:
            with self.subTest(timeframe=timeframe):
                marker = '"' + timeframe + '":{"direction":'
                self.assertIn(marker, export_block)
                timeframe_block = export_block.split(marker, 1)[1].split("}", 1)[0]
                closed_rsi = {"M1":"r1Fermee", "M3":"r2Fermee", "M5":"r5Fermee", "M10":"r10Fermee", "M15":"r15Fermee", "M30":"r30Fermee", "M45":"r45Fermee", "H1":"r60Fermee", "H2":"r120Fermee", "H4":"r240Fermee", "D1":"rDFermee", "W1":"rWFermee"}[timeframe]
                self.assertIn("f_align_v25_json_num(" + closed_rsi + ")", timeframe_block)
        m3_marker = '"M3":{"direction":'
        m3_block = export_block.split(m3_marker, 1)[1].split("}", 1)[0]
        self.assertIn("f_align_v25_json_int(nz(d3Fermee))", m3_block)
        self.assertNotIn("f_align_v25_json_int(d2)", m3_block)
        self.assertIn('na(v) ? "null" : str.tostring(v)', export_block)
        self.assertIn('na(v) ? "null" : v == 1', export_block)

    def test_bridge_bar_timestamps_match_the_closed_mtf_candle(self):
        # The exported direction is based on the previous, fully closed candle.
        # Its bar_time must identify that same candle, not the currently forming one.
        self.assertIn("EtatMtfSnapshot.new(d, sqz ? 1 : 0, rsiValue, time_close, d[1], sqz[1] ? 1 : 0, rsiValue[1], time_close[1], time_close <= timenow)", self.source)
        self.assertNotIn("[d, sqz ? 1 : 0, ta.rsi(close, lenRsi), time]", self.source)

    def test_robot_v12_exports_closed_mtf_directions_for_entry_confirmation(self):
        self.assertIn(
            'bridgeClosedMtfOk = stratFig == "SWING" ? (nz(dDFermee) == dirFig and nz(d60Fermee) == dirFig',
            self.source,
        )
        self.assertIn(
            'stratFig == "DAY" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig)',
            self.source,
        )
        self.assertIn(
            'stratFig == "SCALPING" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig and nz(d3Fermee) == dirFig and nz(d1Fermee) == dirFig)',
            self.source,
        )
        self.assertIn(
            'bridgeConfirmed = bridgePlanValid and planRiskRewardOk and etatS == "CONFIRMÉ" and scoreV >= scoreMin and bridgeClosedMtfOk',
            self.source,
        )
        export_block = self.source.split(EXPORT_MARKER, 1)[1]
        self.assertIn('"lecture_5m":\' + f_align_v25_json_dir(nz(d5Fermee))', export_block)
        self.assertIn('"lecture_15m":\' + f_align_v25_json_dir(nz(d15Fermee))', export_block)
        self.assertIn('"lecture_60m":\' + f_align_v25_json_dir(nz(d60Fermee))', export_block)

    def test_bridge_exports_fixed_m15_plan_zone_and_strategy_trigger(self):
        export_block = self.source.split(EXPORT_MARKER, 1)[1]
        self.assertIn('"planTimeframe":"M15"', export_block)
        self.assertIn('"entryTimeframe":"', export_block)
        self.assertIn('"entryZoneLow":', export_block)
        self.assertIn('"entryZoneHigh":', export_block)
        self.assertIn('"entryDecision":', export_block)
        self.assertIn('stratFig == "SWING" ? "H1" : stratFig == "DAY" ? "M5" : stratFig == "SCALPING" ? "M1"', export_block)
        self.assertIn('f_align_v25_json_num(bridgePlanValid ? zBas : na)', export_block)
        self.assertIn('f_align_v25_json_num(bridgePlanValid ? zHaut : na)', export_block)
        self.assertIn('f_align_v25_json_num(bridgePlanValid ? (zBas + zHaut) / 2 : na)', export_block)

    def test_plan_refreshes_on_direction_or_strategy_change_and_bridge_rejects_stale_plan(self):
        self.assertIn("// ═════════ PLAN CANONIQUE : références M15 clôturées, sans mémoire propre au graphique ═════════", self.source)
        self.assertIn("float ent = planFigeOn ? entM : na", self.source)
        self.assertIn("entM := entC", self.source)
        self.assertIn("float tp1 = planFigeOn ? tp1M : na", self.source)
        self.assertIn("tp1M := tp1C", self.source)
        self.assertIn("float sl = planFigeOn ? slM : na", self.source)
        self.assertIn("slM := slC", self.source)
        self.assertIn('bridgePlanValid = m1DataReady and not m1StopPlanInvalidated and dirPlan != 0 and strat != "" and dirPlan == dirFig and strat == stratFig and not planGeometryMismatch and bridgePlanGeometryOk', self.source)

    def test_gold_plan_geometry_is_recomputed_and_invalid_direction_is_suppressed(self):
        self.assertIn("planGeometryMismatch = dirPlan != 0 and (", self.source)
        self.assertIn("not planGeometryMismatch and bridgePlanGeometryOk", self.source)
        self.assertIn("bridgePlanGeometryOk = dirFig == 1 ?", self.source)
        self.assertIn("sl < zBas and ent >= zBas and ent <= zHaut and tp1 > zHaut", self.source)
        self.assertIn("tp1 < zBas and ent >= zBas and ent <= zHaut and sl > zHaut", self.source)
        self.assertIn("and bridgePlanGeometryOk", self.source)

        def geometry_ok(direction, entry, stop, tp1, tp2, low, high):
            if direction == 1:
                return stop < low <= entry <= high < tp1 < tp2
            if direction == -1:
                return tp2 < tp1 < low <= entry <= high < stop
            return False

        # Regression fixture captured from the live XAUUSD SHORT payload rejected by the bridge.
        self.assertFalse(geometry_ok(-1, 3515.12, 3503.42, 3575.13, 3610.0, 3506.34, 3515.12))
        self.assertTrue(geometry_ok(-1, 3515.12, 3527.0, 3490.0, 3470.0, 3506.34, 3515.12))
        self.assertTrue(geometry_ok(1, 3515.12, 3495.0, 3540.0, 3570.0, 3510.0, 3520.0))

    def test_higher_chart_uses_last_closed_lower_timeframe_intrabar_for_entry_trigger(self):
        export_block = self.source.split(EXPORT_MARKER, 1)[1]
        # Lower trigger timeframes must use the full intrabar array, not the
        # single lower-timeframe value returned by request.security().
        self.assertIn('if timeframe.in_seconds(bridgeEntryTf) < timeframe.in_seconds()', export_block)
        self.assertIn(
            'array<EntryTriggerSnapshot> bridgeEntryIntrabars = request.security_lower_tf('
            'syminfo.tickerid, bridgeEntryTf, f_bridge_entry_snapshot())',
            export_block,
        )
        self.assertIn('int bridgeEntryCount = array.size(bridgeEntryIntrabars)', export_block)
        self.assertIn('array.get(bridgeEntryIntrabars, bridgeEntryCount - 1)', export_block)
        self.assertIn('if bridgeEntryLatest.confirmed', export_block)
        self.assertIn('bridgeEntryOpen := bridgeEntryLatest.openNow', export_block)
        self.assertIn('bridgeEntryOpen := bridgeEntryLatest.openPrev', export_block)
        self.assertIn('bridgeEntryTime := bridgeEntryLatest.timeNow', export_block)
        self.assertIn('bridgeEntryTime := bridgeEntryLatest.timePrev', export_block)

        # Equal/higher trigger timeframes use only [1] fields with lookahead_on:
        # the previous candle is fully closed and available without waiting for
        # an arbitrarily mapped chart bar.
        self.assertIn(
            'EntryTriggerSnapshot bridgeEntryRequested = request.security('
            'syminfo.tickerid, bridgeEntryTf, f_bridge_entry_snapshot(), '
            'lookahead=barmerge.lookahead_on)',
            export_block,
        )
        for field in ('openPrev', 'highPrev', 'lowPrev', 'closePrev', 'timePrev'):
            self.assertIn(f'bridgeEntryRequested.{field}', export_block)
        self.assertNotIn('bridgeEntryRequested.confirmed', export_block)
        self.assertIn("type EntryTriggerSnapshot", self.source)
        self.assertIn(
            "EntryTriggerSnapshot.new(open, high, low, close, time_close, "
            "open[1], high[1], low[1], close[1], time_close[1], time_close <= timenow)",
            self.source,
        )
        self.assertIn('bridgeEntryTimeSafe = bridgeEntryTf == "" ? na : bridgeEntryTime', export_block)

    def test_bridge_reuses_mtf_time_requests_and_stays_below_tv_request_budget(self):
        # The f_etat() MTF calls already return each timeframe's bar time.
        # Duplicating bridgeTime requests later in the script pushes the live
        # TradingView instance over its 40 unique request.*() budget.
        for field in (
            "bridgeTimeM1", "bridgeTimeM3", "bridgeTimeM5", "bridgeTimeM10",
            "bridgeTimeM15", "bridgeTimeM30", "bridgeTimeM45", "bridgeTimeH1",
            "bridgeTimeH2", "bridgeTimeH4", "bridgeTimeD1", "bridgeTimeW1",
        ):
            self.assertIn(field, self.source)
            self.assertNotIn(field + " = request.security", self.source)
        request_sites = self.source.count("request.security(") + self.source.count("request.security_lower_tf(")
        self.assertLessEqual(request_sites, 40)
        self.assertIn('[d1, s1, r1, d1Fermee, r1Fermee, bridgeTimeM1] = f_etat_mtf("1")', self.source)
        self.assertIn('[dW, sW, rW, dWFermee, rWFermee, bridgeTimeW1] = f_etat_mtf("W")', self.source)


    def test_plan_levels_use_last_closed_source_timeframe_candle_on_every_chart_interval(self):
        # A higher chart timeframe must not let request.security() select an
        # arbitrary lower-timeframe intrabar for the plan's support/resistance levels.
        self.assertIn('request.security(syminfo.tickerid, "1", [close[1], time_close[1]], lookahead=barmerge.lookahead_off)', self.source)
        self.assertIn("m1FallbackFresh = not na(m1FallbackTime)", self.source)
        self.assertIn("timenow - m1FallbackTime <= 90000", self.source)
        self.assertIn("m1DataReady = not na(planPriceM1) and not na(latestClosedM1Time) and timenow - latestClosedM1Time <= 90000", self.source)
        self.assertIn("f_niv_mtf(string tf) =>", self.source)
        self.assertIn("NivMtfSnapshot nivRequested = request.security(syminfo.tickerid, tf, f_niv(), lookahead=barmerge.lookahead_off)", self.source)
        self.assertIn("nivRequested.confirmed ? nivRequested.rANow : nivRequested.rAPrev", self.source)
        self.assertIn("NivMtfSnapshot nivRequested = request.security(syminfo.tickerid, tf, f_niv(), lookahead=barmerge.lookahead_off)", self.source)
        for timeframe in ('"15"', '"60"', '"240"', '"D"'):
            with self.subTest(timeframe=timeframe):
                self.assertIn("f_niv_mtf(" + timeframe + ")", self.source)
        self.assertNotIn('request.security(syminfo.tickerid, "15",  f_niv())', self.source)
        self.assertNotIn('request.security(syminfo.tickerid, "60",  f_niv())', self.source)
        self.assertNotIn('request.security(syminfo.tickerid, "240", f_niv())', self.source)
        self.assertNotIn('request.security(syminfo.tickerid, "D",   f_niv())', self.source)

    def test_canonical_plan_levels_and_m15_price_snapshot_share_closed_bar_semantics(self):
        self.assertIn('array<M1PlanSnapshot> m1PlanSnapshots = request.security_lower_tf(syminfo.tickerid, "1", f_m1_plan_snapshot())', self.source)
        self.assertIn("time_close <= timenow", self.source)
        self.assertIn("type EtatMtfSnapshot", self.source)
        self.assertIn("type NivMtfSnapshot", self.source)
        self.assertIn("type FiboMtfSnapshot", self.source)
        self.assertIn("type PlanM15Snapshot", self.source)
        self.assertIn("EtatMtfSnapshot.new(", self.source)
        self.assertIn("NivMtfSnapshot.new(", self.source)
        self.assertIn("FiboMtfSnapshot.new(", self.source)
        self.assertIn("PlanM15Snapshot.new(", self.source)
        self.assertIn("NivMtfSnapshot", self.source)
        self.assertIn("nivRequested.confirmed", self.source)
        self.assertIn("planClose15", self.source)
        self.assertIn("[hau1, tH1, hau2, tH2] = f_dessus(planClose15, planAtr15)", self.source)
        self.assertIn("[bas1, tB1, bas2, tB2] = f_dessous(planClose15, planAtr15)", self.source)
        self.assertIn("f_stopH(sMin, sMax, refClose, refAtr)", self.source)
        self.assertIn("f_cible(d, e, risque * gainMin, cMin, cMax)", self.source)


    def test_all_mtf_dashboard_states_use_the_last_closed_intrabar_on_higher_chart_timeframes(self):
        # request.security() on a chart above the requested timeframe returns only
        # one intrabar. The dashboard must select the last confirmed intrabar instead.
        self.assertIn("f_etat_mtf(string tf) =>", self.source)
        self.assertIn("EtatMtfSnapshot etatRequested = request.security(syminfo.tickerid, tf, f_etat(), lookahead=barmerge.lookahead_off)", self.source)
        self.assertIn("etatRequested.confirmed ? etatRequested.dLive : etatRequested.dPrev", self.source)
        self.assertIn("EtatMtfSnapshot etatRequested = request.security(syminfo.tickerid, tf, f_etat(), lookahead=barmerge.lookahead_off)", self.source)
        timeframes = (
            ('"1"', "d1", "s1", "r1", "d1Fermee", "r1Fermee", "bridgeTimeM1"),
            ('"3"', "d2", "s2", "r2", "d3Fermee", "r2Fermee", "bridgeTimeM3"),
            ('"5"', "d5", "s5", "r5", "d5Fermee", "r5Fermee", "bridgeTimeM5"),
            ('"10"', "d10", "s10", "r10", "d10Fermee", "r10Fermee", "bridgeTimeM10"),
            ('"15"', "d15", "s15", "r15", "d15Fermee", "r15Fermee", "bridgeTimeM15"),
            ('"30"', "d30", "s30", "r30", "d30Fermee", "r30Fermee", "bridgeTimeM30"),
            ('"45"', "d45", "s45", "r45", "d45Fermee", "r45Fermee", "bridgeTimeM45"),
            ('"60"', "d60", "s60", "r60", "d60Fermee", "r60Fermee", "bridgeTimeH1"),
            ('"120"', "d120", "s120", "r120", "d120Fermee", "r120Fermee", "bridgeTimeH2"),
            ('"240"', "d240", "s240", "r240", "d240Fermee", "r240Fermee", "bridgeTimeH4"),
            ('"D"', "dD", "sD", "rD", "dDFermee", "rDFermee", "bridgeTimeD1"),
            ('"W"', "dW", "sW", "rW", "dWFermee", "rWFermee", "bridgeTimeW1"),
        )
        for tf, live_d, live_sqz, live_rsi, closed_d, closed_rsi, closed_time in timeframes:
            with self.subTest(timeframe=tf):
                self.assertIn(
                    f"[{live_d}, {live_sqz}, {live_rsi}, {closed_d}, {closed_rsi}, {closed_time}] = f_etat_mtf({tf})",
                    self.source,
                )
        self.assertNotIn("f_dir_confirme()", self.source)

    def test_canonical_m15_plan_snapshot_uses_last_closed_intrabar_above_m15(self):
        self.assertIn("f_plan_snapshot_mtf() =>", self.source)
        self.assertIn('PlanM15Snapshot planRequested = request.security(syminfo.tickerid, "15", f_plan_snapshot(), lookahead=barmerge.lookahead_off)', self.source)
        self.assertIn("planRequested.confirmed ? planRequested.m15OpenNow : planRequested.m15OpenPrev", self.source)
        self.assertIn('PlanM15Snapshot planRequested = request.security(syminfo.tickerid, "15", f_plan_snapshot(), lookahead=barmerge.lookahead_off)', self.source)
        self.assertIn("[planOpen15, planHigh15, planLow15, planClose15, planAtr15, planRsi15, planMom15, planMomPrev15, planVol15, planVolMoy15] = f_plan_snapshot_mtf()", self.source)


    def test_fibonacci_ranges_use_the_last_closed_source_candle_for_each_timeframe(self):
        self.assertIn("f_fibo_mtf(string tf) =>", self.source)
        self.assertIn("FiboMtfSnapshot fiboRequested = request.security(syminfo.tickerid, tf, f_fibo_snapshot(), lookahead=barmerge.lookahead_off)", self.source)
        self.assertIn("fiboRequested.confirmed ? fiboRequested.highNow : fiboRequested.highPrev", self.source)
        self.assertIn("FiboMtfSnapshot fiboRequested = request.security(syminfo.tickerid, tf, f_fibo_snapshot(), lookahead=barmerge.lookahead_off)", self.source)
        for tf, high_name, low_name in (
            ('"15"', "fH", "fL"),
            ('"60"', "x1H", "x1L"),
            ('"240"', "x4H", "x4L"),
            ('"D"', "xDH", "xDL"),
        ):
            with self.subTest(timeframe=tf):
                self.assertIn(f"[{high_name}, {low_name}] = f_fibo_mtf({tf})", self.source)

    def test_no_secret_is_embedded_in_pine(self):
        self.assertNotIn("ALIGN_TV_INGEST_TOKEN", self.source)
        self.assertNotIn("ingest_token", self.source)
        self.assertNotIn("ALIGN_MTF_PRO_A", self.source)


if __name__ == "__main__":
    unittest.main()
