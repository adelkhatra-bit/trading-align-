"""Static regression checks for the TradingView closed-timeframe safety gate."""
from pathlib import Path
import unittest

PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_MTF_PRO_v25.pine"


class PineClosedMtfGuard(unittest.TestCase):
    def test_gold_uses_previous_closed_candle_for_m5_m15_h1_h4(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("f_etat_mtf(string tf) =>", source)
        self.assertIn("EtatMtfSnapshot etatRequested = request.security(syminfo.tickerid, tf, f_etat(), lookahead=barmerge.lookahead_off)", source)
        self.assertIn("request.security(syminfo.tickerid, tf, f_etat(), lookahead=barmerge.lookahead_off)", source)
        self.assertIn("d[1]", source)
        self.assertIn("time_close <= timenow", source)
        for tf in ('"5"', '"15"', '"60"', '"240"'):
            self.assertIn(f"f_etat_mtf({tf})", source)

    def test_gold_requires_m5_m15_confluence_without_h1_h4_veto(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("isGold", source)
        self.assertIn("isSupportedMarket = isBtc or isGold", source)
        self.assertIn("goldConfluence = dirStable != 0 and nz(d5Fermee) == dirStable and nz(d15Fermee) == dirStable", source)
        self.assertNotIn("nz(d60Fermee) == dirStable and nz(d240Fermee) == dirStable", source)
        self.assertIn("intradayLong = nz(d15Fermee) == 1 and nz(d5Fermee) == 1 and nz(dDFermee) != -1", source)
        self.assertIn("intradayShort = nz(d15Fermee) == -1 and nz(d5Fermee) == -1 and nz(dDFermee) != 1", source)
        self.assertIn("intradayLong ? 1 : intradayShort ? -1", source)
        self.assertIn("dirPlan = not isSupportedMarket or (isGold and not goldConfluence) ? 0 : dirStable", source)
        self.assertIn("sigHaut = isSupportedMarket and sigHaut0", source)
        self.assertIn("sigBas  = isSupportedMarket and sigBas0", source)


    def test_strategy_specific_bridge_gates_use_closed_timeframes(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("d1Fermee", source)
        self.assertIn("dDFermee", source)
        self.assertIn("dWFermee", source)
        self.assertIn(
            'stratFig == "SWING" ? (nz(dDFermee) == dirFig and nz(d60Fermee) == dirFig and nz(d240Fermee) != -dirFig and nz(dWFermee) != -dirFig)',
            source,
        )
        self.assertIn(
            'stratFig == "DAY" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig)',
            source,
        )
        self.assertIn(
            'stratFig == "SCALPING" ? (nz(d15Fermee) == dirFig and nz(d5Fermee) == dirFig and nz(d3Fermee) == dirFig and nz(d1Fermee) == dirFig)',
            source,
        )

    def test_intraday_h1_h4_are_context_only_and_swing_guard_is_preserved(self):
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("dyOk  = dP != 0 and u15 and u5", source)
        self.assertIn("scOk  = dP != 0 and u15 and u5 and u3 and u1", source)
        self.assertIn('strat = scOk ? "SCALPING" : dyOk ? "DAY" : swOk ? "SWING"', source)
        self.assertIn('ptsStruct = strat == "" ? 0 : strat == "SWING" ? (ctxU ? 20 : ctxO ? 0 : 10) : (u4 and u1h ? 20 : 10)', source)
        self.assertIn('sensPlan = strat == "SWING" ? (longT > 0 ? 1 : longT < 0 ? -1 : 0) : (nz(d15Fermee) == nz(d5Fermee) ? nz(d15Fermee) : 0)', source)
        self.assertIn("swOk  = dP != 0 and uD and not oW and u1h and not o4", source)
        self.assertIn('alignMax = strat == "SCALPING" ? 4.0 : strat == "DAY" ? 2.0 : 4.0', source)

    def test_visual_and_bridge_share_the_same_strategy_confirmation_gate(self):
        source = PINE.read_text(encoding="utf-8")
        ui_line = next(line for line in source.splitlines() if line.startswith("planClosedMtfOkUi = "))
        bridge_line = next(line for line in source.splitlines() if line.startswith("bridgeClosedMtfOk = "))
        self.assertEqual(ui_line.replace("planClosedMtfOkUi", "bridgeClosedMtfOk", 1), bridge_line)
        for gate in (
            'stratFig == "SWING" ?',
            'stratFig == "DAY" ?',
            'stratFig == "SCALPING" ?',
            'nz(dDFermee) == dirFig',
            'nz(d5Fermee) == dirFig',
            'nz(d1Fermee) == dirFig',
        ):
            self.assertIn(gate, ui_line)
            self.assertIn(gate, bridge_line)

    def test_direction_confirmation_uses_closed_htf_candles_not_live_ones(self):
        # The executable direction is a pure projection of already-confirmed MTF states.
        source = PINE.read_text(encoding="utf-8")
        self.assertIn("dirStable = dirBrut", source)
        self.assertNotIn("var int dirStable = 0", source)
        # Include the confirmation declarations: they intentionally precede dirBrut.
        decision_start = source.index("zoneLongConfirmee =")
        decision_end = source.index("// Intraday : confluence courte M15/M5", decision_start)
        decision = source[decision_start:decision_end]
        self.assertNotIn("nz(d15)", decision)
        self.assertNotIn("nz(d60)", decision)
        self.assertIn("zoneLongConfirmee = (zoneHaut or retHaut) and retLongConfirme", decision)
        self.assertIn("zoneShortConfirmee = (zoneBas or retBas) and retShortConfirme", decision)


if __name__ == "__main__":
    unittest.main()
