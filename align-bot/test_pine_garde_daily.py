"""Régression GARDE DAILY du vote de biais (dirBrut), identique sur GOLD et BTC.

Défaut : `longT >= 2` donnait un LONG même lorsque le Daily fermé était baissier
(replay 2026-12-03 ~20:15 : LONG • DAY avec D ▼, 1h / 2h / 4h haussiers).
La garde ne bloque que le vote contraire au Daily fermé. Les zones confirmées
(zoneLongConfirmee / zoneShortConfirmee) restent prioritaires et inchangées.
"""
from pathlib import Path
import unittest

PINE_DIR = Path(__file__).resolve().parent / "pine"
GOLD = PINE_DIR / "ALIGN_MTF_PRO_v25.pine"
BTC = PINE_DIR / "ALIGN_BTC_MTF_PRO_v25.pine"

GARDE_COMMENT = (
    "// Garde Daily : le vote de biais ne donne pas de long si le Daily fermé est baissier, "
    "ni de short s'il est haussier ; les zones confirmées restent prioritaires."
)
GARDE_DIRBRUT = (
    "dirBrut = zoneLongConfirmee ? 1 : zoneShortConfirmee ? -1 : "
    "(longT >= 2 and nz(dDFermee) != -1) ? 1 : "
    "(longT <= -2 and nz(dDFermee) != 1) ? -1 : 0"
)
ANCIEN_DIRBRUT = (
    "dirBrut = zoneLongConfirmee ? 1 : zoneShortConfirmee ? -1 : "
    "longT >= 2 ? 1 : longT <= -2 ? -1 : 0"
)


def _texte(path):
    return path.read_text(encoding="utf-8")


def _lignes_dirbrut(path):
    return [ligne.strip() for ligne in _texte(path).splitlines() if ligne.strip().startswith("dirBrut =")]


class GardeDailyDirBrutTest(unittest.TestCase):
    def test_gold_vote_de_biais_respecte_le_daily_ferme(self):
        self.assertEqual(_lignes_dirbrut(GOLD), [GARDE_DIRBRUT])
        self.assertIn(GARDE_COMMENT, _texte(GOLD))

    def test_btc_vote_de_biais_respecte_le_daily_ferme(self):
        self.assertEqual(_lignes_dirbrut(BTC), [GARDE_DIRBRUT])
        self.assertIn(GARDE_COMMENT, _texte(BTC))

    def test_gold_et_btc_portent_exactement_la_meme_garde(self):
        self.assertEqual(_lignes_dirbrut(GOLD), _lignes_dirbrut(BTC))

    def test_ancienne_formule_sans_garde_est_absente(self):
        for path in (GOLD, BTC):
            self.assertNotIn(ANCIEN_DIRBRUT, _texte(path))


if __name__ == "__main__":
    unittest.main()
