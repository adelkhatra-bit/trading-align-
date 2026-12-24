"""Régression : Gagnantes / Perdantes et le bilan n'affichent que BTC et GOLD (jamais NASDAQ) ; l'ancien historique est archivé."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab
import align_stats


class JournalSansNasdaq(unittest.TestCase):
    def test_ancien_journal_archive_et_jamais_affiche(self):
        ancien = [{"m": m, "d": -1, "e": 1.0, "s": 1.0, "g": 2.0, "pips": 10, "t": 1763300000, "motif": "TP"} for m in ("NASDAQ", "BTC", "GOLD")]
        etat = {"journal_trades": list(ancien)}
        self.assertTrue(align_stats.migrer(etat))
        for gagnantes in (True, False):
            txt = ab.texte_journal(etat, gagnantes, cid="42")
            self.assertNotIn("NASDAQ", txt)
            self.assertIn("Aucune position terminée", txt)
        self.assertEqual(etat[align_stats.ARCHIVE]["journal_trades"], ancien)      # mis de côté, jamais détruit


if __name__ == "__main__":
    unittest.main()
