"""Régression : « Est-ce que tu vas trader aujourd'hui ? » est posée une seule fois par jour et par personne.
Une fin de position le même jour ne la repose pas, et l'ancien format de mémoire reste reconnu."""
import datetime
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_bot as ab


def _position_ouverte():
    return {
        "auto": {"BTC": ["11"], "GOLD": ["11"]},
        "BTC": {"trade": {"qui": {"11": {"e": 100.0, "d": 1, "fini": False}}}},
        "bot_off": [],
    }


class QuestionJourUniqueTest(unittest.TestCase):
    def test_helper_reconnait_ancien_et_nouveau_format(self):
        jour = "2026-12-03"
        self.assertTrue(ab.question_posee_aujourdhui({"question_quotidienne": {"11": jour}}, "11", jour))
        self.assertTrue(ab.question_posee_aujourdhui({"question_quotidienne": {"11": f"{jour}|londres"}}, "11", jour))
        self.assertFalse(ab.question_posee_aujourdhui({"question_quotidienne": {"11": "2026-12-02|londres"}}, "11", jour))
        self.assertFalse(ab.question_posee_aujourdhui({}, "11", jour))

    def test_fin_de_position_pose_la_question_une_fois_puis_la_marque(self):
        jour = datetime.datetime.now(ab.PARIS).strftime("%Y-%m-%d")
        etat = _position_ouverte()
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw) or {"ok": True}):
            ab.noter(etat, "11", "BTC", etat["BTC"]["trade"]["qui"]["11"], 104.0, "TP1 touché")
        self.assertEqual(len(envois), 1)
        boutons = [b for ligne in json.loads(envois[0]["reply_markup"])["inline_keyboard"] for b in ligne]
        self.assertIn(("🎯 Trouve-moi une position", "next:yes"), [(b["text"], b["callback_data"]) for b in boutons])
        self.assertEqual(etat["question_quotidienne"]["11"], f"{jour}|fermeture")

    def test_fin_de_position_ne_repose_pas_la_question_le_meme_jour(self):
        jour = datetime.datetime.now(ab.PARIS).strftime("%Y-%m-%d")
        etat = _position_ouverte()
        etat["question_quotidienne"] = {"11": f"{jour}|londres"}
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw) or {"ok": True}):
            ab.noter(etat, "11", "BTC", etat["BTC"]["trade"]["qui"]["11"], 104.0, "TP1 touché")
        self.assertEqual(len(envois), 1)
        self.assertNotIn("next:yes", envois[0].get("reply_markup", ""))
        self.assertNotIn("rechercher une autre position", envois[0]["text"])
        self.assertIn("11", etat["bot_off"])        # le coach reste mis en pause

    def test_bouton_coach_en_live_de_la_question_ouvre_le_menu_live(self):
        # Vrai callback Telegram : le bouton « Coach-moi, je suis en live » doit avoir une action.
        etat = {"question_quotidienne": {"11": "2026-12-03"}}
        update = {
            "update_id": 99201,
            "callback_query": {
                "id": "livemenu-question-test",
                "data": "livemenu:x",
                "message": {"chat": {"id": 11, "type": "private"}},
                "from": {"id": 11},
            },
        }
        with mock.patch.object(ab, "telegram", return_value={"ok": True}) as telegram:
            with mock.patch.object(ab, "menu_live") as live_menu:
                ab.traiter(etat, {"11"}, [update])
        live_menu.assert_called_once_with(etat, "11")
        self.assertTrue(any(call.args[0] == "answerCallbackQuery" for call in telegram.call_args_list))


if __name__ == "__main__":
    unittest.main()
