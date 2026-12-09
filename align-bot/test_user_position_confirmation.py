import json
import unittest
from unittest.mock import patch

import align_bot as ab


class ConfirmationEntreePersonnelleTests(unittest.TestCase):
    def _trade(self):
        return {
            "d": 1,
            "e": 100.0,
            "sl": 98.0,
            "tp1": 106.0,
            "tp2": 110.0,
            "qui": {},
            "fini": False,
        }

    def test_signal_actif_affiche_un_bouton_clair_pour_confirmer_son_entree(self):
        etat = {"BTC": {"trade": self._trade()}}
        keyboard = json.loads(ab.markup_analyse(etat, "BTC", {}, "101"))
        boutons = [b for row in keyboard["inline_keyboard"] for b in row]
        entree = next(b for b in boutons if b.get("callback_data") == "in:BTC")

        self.assertEqual(entree["text"], "✅ Moi aussi, je suis rentré — active le coach")

    def test_callback_entree_enregistre_le_prix_tradingview_et_active_le_suivi_personnel(self):
        etat = {"BTC": {"trade": self._trade()}}
        update = {
            "update_id": 99141,
            "callback_query": {
                "id": "personal-entry-btc",
                "data": "in:BTC",
                "message": {"chat": {"id": 101, "type": "private"}},
                "from": {"id": 101},
            },
        }

        with patch.object(ab, "autorise", return_value=True), \
             patch.object(ab, "DERNIERS", {"BTC": {"require_tv_bridge": True}}), \
             patch.object(ab, "prix_tradingview_actif", return_value={"price": 101.25}), \
             patch.object(ab, "live_suivi") as start_follow, \
             patch.object(ab, "markup_position", return_value="{}"), \
             patch.object(ab, "_envoi_sur") as send, \
             patch.object(ab, "telegram", return_value={"ok": True}):
            ab.traiter(etat, set(), [update])

        position = etat["BTC"]["trade"]["qui"]["101"]
        self.assertEqual(position["e"], 101.25)
        self.assertEqual(position["sl"], 98.0)
        self.assertEqual(position["tp1"], 106.0)
        self.assertEqual(position["d"], 1)
        start_follow.assert_called_once_with(etat, "101", "BTC")
        self.assertIn("SUIVI PERSONNEL ACTIVÉ", send.call_args.kwargs["text"])
        self.assertIn("prix TradingView au clic", send.call_args.kwargs["text"])


    def test_ancienne_position_personnelle_cloturee_ne_bloque_pas_une_nouvelle_entree(self):
        etat = {"BTC": {"trade": self._trade()}}
        etat["BTC"]["trade"]["qui"]["101"] = {
            "e": 99.0, "sl": 98.0, "tp1": 106.0, "d": 1, "t": 1, "fini": True
        }

        with patch.object(ab, "DERNIERS", {"BTC": {"require_tv_bridge": True}}), \
             patch.object(ab, "prix_tradingview_actif", return_value={"price": 101.5}), \
             patch.object(ab, "live_suivi"), \
             patch.object(ab, "markup_position", return_value="{}"), \
             patch.object(ab, "_envoi_sur") as send:
            ab.repondre(etat, "101", True, "BTC")

        position = etat["BTC"]["trade"]["qui"]["101"]
        self.assertEqual(position["e"], 101.5)
        self.assertFalse(position.get("fini", False))
        self.assertIn("SUIVI PERSONNEL ACTIVÉ", send.call_args.kwargs["text"])


if __name__ == "__main__":
    unittest.main()
