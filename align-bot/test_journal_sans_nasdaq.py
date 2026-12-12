"""Régression : Gagnantes / Perdantes et le bilan n'affichent que BTC et GOLD (jamais NASDAQ)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


def _t(m, g, t):
    return {"m": m, "d": -1, "e": 1.0, "s": 1.0, "g": g, "pips": 10, "t": t, "motif": "TP"}


class JournalSansNasdaq(unittest.TestCase):
    def setUp(self):
        self.etat = {"journal_trades": [_t("NASDAQ", 2.95, 1763300000), _t("BTC", 0.02, 1763280000),
                                        _t("BTC", -0.5, 1763290000), _t("GOLD", -0.3, 1763295000)]}

    def test_gagnantes_sans_nasdaq(self):
        txt = ab.texte_journal(self.etat, True)
        self.assertNotIn("NASDAQ", txt)
        self.assertIn("BTC", txt)
        self.assertIn("Bilan : 1 gagnées / 2 perdues", txt)

    def test_perdantes_sans_nasdaq(self):
        txt = ab.texte_journal(self.etat, False)
        self.assertNotIn("NASDAQ", txt)
        self.assertIn("Bilan : 1 gagnées / 2 perdues", txt)

    def test_historique_conserve(self):
        ab.texte_journal(self.etat, True)
        self.assertEqual(len(self.etat["journal_trades"]), 4)


if __name__ == "__main__":
    unittest.main()
