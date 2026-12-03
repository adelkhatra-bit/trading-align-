"""Le bouton « Le live » des chaînes et du menu ouvre le choix BTC / Gold du bot.
Il ne part jamais directement sur TikTok, qui afficherait le graphique BTC par défaut.
Le lien TikTok reste accessible dans ce choix quand le live est actif.
Le paiement « prendre la main » reste derrière un choix explicite."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import align_bot as ab

SRC = (ROOT / "align_bot.py").read_text(encoding="utf-8")
LIVE_PAR_LE_BOT = ab.BOT_LIEN + "?start=live"


def _urls(clavier):
    return [b["url"] for ligne in json.loads(clavier)["inline_keyboard"] for b in ligne if "url" in b]


def _message_prive(cid, texte):
    return {"update_id": 99301,
            "message": {"message_id": 1, "chat": {"id": int(cid), "type": "private"},
                        "from": {"id": int(cid), "first_name": "Test"}, "text": texte}}


class TelegramLiveChoixMarche(unittest.TestCase):
    def test_live_des_chaines_ouvre_le_choix_et_non_tiktok(self):
        _texte, clavier = ab.menu_chaine({}, "BTC")
        urls = _urls(clavier)
        self.assertIn(LIVE_PAR_LE_BOT, urls)
        self.assertNotIn(ab.LIVE_LIEN, urls)

    def test_live_du_menu_rapide_ouvre_le_choix_et_non_tiktok(self):
        urls = _urls(ab.boutons_menu_rapide({}))
        self.assertIn(LIVE_PAR_LE_BOT, urls)
        self.assertNotIn(ab.LIVE_LIEN, urls)

    def test_deep_link_live_ouvre_le_menu_live_pour_un_visiteur(self):
        etat = {}
        with mock.patch.object(ab, "menu_live") as menu, mock.patch.object(ab, "telegram", return_value={"ok": True}):
            ab.traiter(etat, {"11"}, [_message_prive("11", "/start live")])
        menu.assert_called_once_with(etat, "11")

    def test_deep_link_live_ouvre_le_menu_live_pour_le_proprietaire(self):
        etat = {"proprio": ["11"]}
        with mock.patch.object(ab, "menu_live") as menu, mock.patch.object(ab, "telegram", return_value={"ok": True}):
            ab.traiter(etat, {"11"}, [_message_prive("11", "/start live")])
        menu.assert_called_once_with(etat, "11")

    def test_menu_live_pose_la_question_btc_ou_gold_en_premier(self):
        premiere = json.loads(ab.clavier_live({}, "11"))["inline_keyboard"][0]
        self.assertEqual([b["callback_data"] for b in premiere], ["livemkt:BTC", "livemkt:GOLD"])

    def test_live_actif_garde_le_lien_tiktok_dans_le_choix(self):
        with mock.patch.object(ab, "LIVE_24H", False):
            urls = _urls(ab.clavier_live({"live_on": True}, "11"))
        self.assertIn(ab.LIVE_LIEN, urls)

    def test_paiement_pris_la_main_reste_derriere_un_choix_explicite(self):
        self.assertIn('telegram("sendInvoice"', SRC)
        self.assertIn('payload=f"livemain:{mk}"', SRC)
        self.assertNotRegex(SRC, r'livemain:BTC"\s*(?!,)\s*\)')


if __name__ == "__main__":
    unittest.main()
