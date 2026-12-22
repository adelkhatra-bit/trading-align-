"""Décision d'Adel (21 déc. 2026) : MICROPULSE reste sur le graphique TradingView, mais n'est plus
publié sur Telegram. Le publieur `diffuser_micropulse` n'est appelé en production que si l'interrupteur
MICROPULSE_TELEGRAM_ACTIF est True : il est False."""
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).with_name("align_bot.py").read_text(encoding="utf-8")


class MicropulseHorsTelegramTests(unittest.TestCase):
    def test_interrupteur_micropulse_telegram_est_desactive(self):
        self.assertIn("MICROPULSE_TELEGRAM_ACTIF = False", SOURCE)

    def test_appel_production_du_publieur_est_garde_par_l_interrupteur(self):
        self.assertIn("if TOKEN and MICROPULSE_TELEGRAM_ACTIF:\n                    diffuser_micropulse(etat)", SOURCE)
        self.assertNotIn("if TOKEN:\n                    diffuser_micropulse(etat)", SOURCE)


if __name__ == "__main__":
    unittest.main()
