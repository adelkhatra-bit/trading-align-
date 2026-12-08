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
    "// Le Daily reste un garde-fou. Pour DAY/SCALPING, le sens vient d'abord des clôtures M15 + M5."
)
GARDE_DIRBRUT = (
    "dirBrut = zoneLongConfirmee ? 1 : zoneShortConfirmee ? -1 : "
    "intradayLong ? 1 : intradayShort ? -1 : "
    "(longT >= 2 and nz(dDFermee) != -1) ? 1 : "
    "(longT <= -2 and nz(dDFermee) != 1) ? -1 : 0"
)
INTRADAY_GUARDS = (
    "intradayLong = nz(d15Fermee) == 1 and nz(d5Fermee) == 1 and nz(dDFermee) != -1",
    "intradayShort = nz(d15Fermee) == -1 and nz(d5Fermee) == -1 and nz(dDFermee) != 1",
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
    def test_gold_intraday_direction_respects_daily_without_h1_h4_veto(self):
        text = _texte(GOLD)
        self.assertEqual(_lignes_dirbrut(GOLD), [GARDE_DIRBRUT])
        self.assertIn(GARDE_COMMENT, text)
        for guard in INTRADAY_GUARDS:
            self.assertIn(guard, text)

    def test_btc_intraday_direction_respects_daily_without_h1_h4_veto(self):
        text = _texte(BTC)
        self.assertEqual(_lignes_dirbrut(BTC), [GARDE_DIRBRUT])
        self.assertIn(GARDE_COMMENT, text)
        for guard in INTRADAY_GUARDS:
            self.assertIn(guard, text)

    def test_gold_et_btc_portent_exactement_la_meme_garde(self):
        self.assertEqual(_lignes_dirbrut(GOLD), _lignes_dirbrut(BTC))

    def test_ancienne_formule_sans_garde_est_absente(self):
        for path in (GOLD, BTC):
            self.assertNotIn(ANCIEN_DIRBRUT, _texte(path))


if __name__ == "__main__":
    unittest.main()
