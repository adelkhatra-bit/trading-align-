"""Non-régression : le bouton « Le live » des chaînes passe par le choix BTC / Gold du bot,
sans lien TikTok direct qui ouvre le graphique BTC par défaut."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = (ROOT / "align_bot.py").read_text(encoding="utf-8")


class TelegramLiveChoixMarche(unittest.TestCase):
    def test_bouton_live_des_chaines_pointe_vers_le_bot_et_non_tiktok(self):
        self.assertIn('"🎙 Choisir BTC ou Gold", "url": BOT_LIEN + "?start=live"', SRC)

    def test_start_live_ouvre_le_menu_live_avec_choix_marche(self):
        self.assertRegex(SRC, r'elif "start live" in txt or txt\.strip\(\) == "live":[^\n]*\n\s*menu_live\(etat, cid\)')

    def test_menu_live_propose_btc_et_gold_avant_toute_action(self):
        bloc = SRC[SRC.index("def clavier_live("):SRC.index("def texte_choix_coach(")]
        premiere_ligne = bloc.split("lignes = [")[1].split("\n")[0]
        self.assertIn('"livemkt:{k}"', premiere_ligne)
        self.assertIn('for k in ("BTC", "GOLD")', premiere_ligne)

    def test_paiement_pris_la_main_reste_derriere_un_choix_explicite(self):
        # Le paiement ne se déclenche que sur un bouton livemain:<marché> explicite, jamais par défaut.
        self.assertIn('telegram("sendInvoice"', SRC)
        self.assertIn('payload=f"livemain:{mk}"', SRC)
        self.assertNotRegex(SRC, r'livemain:BTC"\s*(?!,)\s*\)')


if __name__ == "__main__":
    unittest.main()
