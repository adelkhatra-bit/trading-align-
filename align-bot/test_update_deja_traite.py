"""Régression : un update Telegram redélivré ne déclenche pas deux fois « Mes marchés »."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class UpdateDejaTraite(unittest.TestCase):
    def test_meme_update_une_seule_reponse(self):
        etat = {"offset": 0}
        chats = {"42"}
        upd = {"update_id": 1001, "message": {"message_id": 7, "text": "📡 Mes marchés",
                                             "chat": {"id": 42, "type": "private"}, "from": {"id": 42}}}
        with mock.patch.object(ab, "menu_marches") as menu, \
             mock.patch.object(ab, "journal_ajouter"), \
             mock.patch.object(ab, "_envoi_sur"):
            try:
                ab.traiter(etat, chats, [dict(upd)])
                ab.traiter(etat, chats, [dict(upd)])
            except Exception:
                pass
        self.assertEqual(menu.call_count, 1)
        self.assertIn(1001, etat["updates_vus"])

    def test_memoire_bornee(self):
        etat = {"offset": 0, "updates_vus": list(range(600))}
        with mock.patch.object(ab, "journal_ajouter"):
            try:
                ab.traiter(etat, set(), [{"update_id": 9999}])
            except Exception:
                pass
        self.assertLessEqual(len(etat["updates_vus"]), 500)
        self.assertIn(9999, etat["updates_vus"])


if __name__ == "__main__":
    unittest.main()
