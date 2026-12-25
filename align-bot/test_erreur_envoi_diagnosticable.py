"""Une erreur d'envoi doit pouvoir etre diagnostiquee, sans jamais exposer le jeton.

Adel, 25 decembre, journal de production : 4 TypeError et 3 RuntimeError sur des envois
ALIGN TABLEAU. Seul le TYPE de l'exception etait imprime : ni le marche, ni le message.
Impossible de remonter a la cause. Regle absolue par ailleurs : aucun secret dans les logs.
"""
import unittest

import align_bot


class JetonJamaisDansLesLogs(unittest.TestCase):
    def test_le_jeton_configure_est_retire(self):
        vrai = align_bot.TOKEN
        align_bot.TOKEN = "123456789:FAUX_JETON_DE_TEST_abcdefghijklmnop"
        try:
            propre = align_bot._sans_jeton("echec sur https://api.telegram.org/bot" + align_bot.TOKEN + "/sendMessage")
            self.assertNotIn("FAUX_JETON_DE_TEST", propre, "le jeton est encore lisible dans le log")
            self.assertIn("<jeton masque>", propre)
        finally:
            align_bot.TOKEN = vrai

    def test_un_jeton_inconnu_est_retire_aussi(self):
        """Meme un jeton qui n'est pas celui configure (ancien, autre bot) doit disparaitre."""
        propre = align_bot._sans_jeton("HTTP 401 sur /bot987654321:ZZZZaaaaBBBBccccDDDDeeeeFFFF/getMe")
        self.assertNotIn("ZZZZaaaaBBBBccccDDDDeeeeFFFF", propre)
        self.assertIn("<jeton masque>", propre)

    def test_un_message_ordinaire_passe_intact(self):
        self.assertEqual(align_bot._sans_jeton("TypeError: expected str, got list"),
                         "TypeError: expected str, got list")


if __name__ == "__main__":
    unittest.main()
