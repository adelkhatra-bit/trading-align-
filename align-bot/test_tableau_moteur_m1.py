"""Garde-fous du moteur M1 du TABLEAU (demande d'Adel, 23 decembre 2026)."""
import pathlib
import re
import unittest

SRC = (pathlib.Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


def bloc(debut, fin):
    i = SRC.index(debut)
    return SRC[i:SRC.index(fin, i)]


GESTION = bloc("// Rien ne compte sur la bougie d'entree", "// ───────────────────────────── affichage")


class MoteurM1(unittest.TestCase):
    def test_rien_n_est_compte_sur_la_bougie_d_entree(self):
        self.assertIn("if vSens != 0 and bar_index > vDepuis", GESTION)
        self.assertLess(GESTION.index("bar_index > vDepuis"), GESTION.index("vT1 := vT1 or"))
        self.assertIn("vExt  := pEnt\n", SRC)

    def test_le_stop_en_vigueur_est_juge_avant_les_objectifs(self):
        self.assertLess(GESTION.index("bool stopTouche"), GESTION.index("vT1 := vT1 or"))
        self.assertIn("if not stopTouche", GESTION)

    def test_le_stop_ne_s_eloigne_jamais(self):
        affectations = re.findall(r"vSui\s*:= (.+)", GESTION)
        self.assertEqual(
            affectations,
            ["vSens == 1 ? math.max(stopEff, brut) : math.min(stopEff, brut)", "na"],
        )

    def test_tp1_reste_fixe(self):
        self.assertNotRegex(GESTION, r"\bvObj\s*:=")

    def test_entree_sur_bougie_m1_cloturee(self):
        self.assertRegex(SRC, r"bool m1Entre = nouveau and barstate\.isconfirmed")

    def test_m3_m5_renforcent_sans_bloquer(self):
        entree = next(l for l in SRC.splitlines() if l.startswith("bool m1Entre"))
        veto = next(l for l in SRC.splitlines() if l.startswith("bool m1Veto"))
        for mot in ("s3m", "s5m"):
            self.assertNotIn(mot, entree + veto)

    def test_visuel_historique_sans_les_ajouts(self):
        for mot in ("plotshape", "Si ca casse", "RETEST ACHAT", '"Retournement"', '"1m 3m 5m"',
                    '"Liquidite"', '"Desequilibre"', "f_boxOB"):
            self.assertNotIn(mot, SRC)
        for mot in ('"Entree"', '"Stop"', '"TP 1"', '"TP 2"', '"TP 3"', "— TOPSTEP —", "SUPPORT", "RESISTANCE"):
            self.assertIn(mot, SRC)

    def test_ancien_moteur_toujours_disponible(self):
        self.assertIn('options=["Nouveau (M1)", "Ancien"]', SRC)

    def test_donnees_du_graphique_tradingview_uniquement(self):
        self.assertNotIn("yahoo", SRC.lower())
        for appel in re.findall(r"request\.\w+\(([^,]+),", SRC):
            self.assertEqual(appel, "syminfo.tickerid")

    def test_le_stop_suit_la_structure_avec_une_marge(self):
        f = bloc("f_structure(float px", "// ───────────────────────────── moteur M1")
        for niveau in ("sigB : sigH", "aB5  : vH5", "aB15 : vH15", "aB60 : vH60", "array.get(zb, y) : array.get(zh, y)"):
            self.assertIn(niveau, f)
        self.assertIn("f_structure(close, vSens, 0.5 * nz(atr15f)) - vSens * margeSL * nz(atr15f)", GESTION)

    def test_le_stop_n_avance_que_sur_un_nouvel_extreme(self):
        self.assertIn("if slS and barstate.isconfirmed and (vExt - vExtSL) * vSens > 0", GESTION)

    def test_le_stop_n_utilise_que_des_bougies_terminees(self):
        self.assertIn('atr15f = request.security(syminfo.tickerid, "15", ta.atr(14)[1], lookahead=barmerge.lookahead_on)', SRC)
        self.assertNotRegex(GESTION, r"\batr15\b")

    def test_stop_precedent_toujours_disponible(self):
        self.assertIn('options=["Structure", "Precedent"]', SRC)

    def test_banc_absent_de_la_production(self):
        self.assertNotIn("BANC", SRC)


if __name__ == "__main__":
    unittest.main()
