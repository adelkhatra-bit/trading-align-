import json
import unittest
from unittest.mock import patch

import align_bot as ab


def _boutons(clavier):
    """Aplatit un clavier inline (JSON ou dict) en liste de boutons."""
    payload = json.loads(clavier) if isinstance(clavier, str) else clavier
    return [bouton for ligne in payload["inline_keyboard"] for bouton in ligne]


class RecherchePositionParMarcheTests(unittest.TestCase):
    def test_marche_seul_rejoint_la_selection_et_la_recherche_suit_toute_la_selection(self):
        # GOLD rejoint la sélection sans retirer BTC ; la recherche (et le message) couvrent BTC + GOLD,
        # mais seul GOLD reçoit l'alerte « préviens-moi » : BTC ne se réactive pas tout seul.
        etat = {"marches_par_chat": {"101": ["BTC"]}, "recherche_positions_active": []}
        with patch.object(ab, "inscrire_auto") as activer:
            marches = ab.demarrer_recherche_positions(etat, "101", "GOLD")

        self.assertEqual(marches, ("BTC", "GOLD"))
        self.assertEqual(set(etat["marches_par_chat"]["101"]), {"BTC", "GOLD"})
        activer.assert_called_once_with(etat, "101", "GOLD", notifier=False)
        self.assertIn("101", etat["recherche_positions_active"])

    def test_marche_seul_sans_choix_enregistre_ne_suit_que_ce_marche(self):
        etat = {"recherche_positions_active": []}
        with patch.object(ab, "inscrire_auto") as activer:
            marches = ab.demarrer_recherche_positions(etat, "101", "BTC")

        self.assertEqual(marches, ("BTC",))
        self.assertEqual(etat["marches_par_chat"]["101"], ["BTC"])
        activer.assert_called_once_with(etat, "101", "BTC", notifier=False)

    def test_marche_hors_perimetre_est_refuse_sans_rien_modifier(self):
        etat = {"marches_par_chat": {"101": ["BTC"]}, "recherche_positions_active": []}
        with patch.object(ab, "inscrire_auto") as activer:
            marches = ab.demarrer_recherche_positions(etat, "101", "NASDAQ")

        self.assertEqual(marches, ())
        activer.assert_not_called()
        self.assertEqual(etat["marches_par_chat"]["101"], ["BTC"])
        self.assertEqual(etat["recherche_positions_active"], [])

    def test_abonne_en_attente_ne_lance_pas_la_recherche_par_marche(self):
        etat = {"coach_pending": ["101"], "marches_par_chat": {"101": []}, "recherche_positions_active": []}
        with patch.object(ab, "inscrire_auto") as activer, \
             patch.object(ab, "selectionner_marches_suivi") as enregistrer:
            marches = ab.demarrer_recherche_positions(etat, "101", "GOLD")

        self.assertEqual(marches, ())
        activer.assert_not_called()
        enregistrer.assert_not_called()
        self.assertEqual(etat["recherche_positions_active"], [])

    def test_bouton_par_marche_passe_par_le_vrai_dispatch_telegram(self):
        etat = {"marches_par_chat": {"101": ["BTC"]}, "recherche_positions_active": []}
        update = {
            "update_id": 99104,
            "callback_query": {
                "id": "searchpos-gold-test",
                "data": "searchpos:GOLD",
                "message": {"chat": {"id": 101, "type": "private"}},
                "from": {"id": 101},
            },
        }
        with patch.object(ab, "telegram", return_value={"ok": True}), \
             patch.object(ab, "_envoi_sur") as envoi, \
             patch.object(ab, "inscrire_auto") as activer:
            ab.traiter(etat, set(), [update])

        activer.assert_called_once_with(etat, "101", "GOLD", notifier=False)
        self.assertEqual(set(etat["marches_par_chat"]["101"]), {"BTC", "GOLD"})
        self.assertIn("RECHERCHE DE POSITION ACTIVE — BTC + GOLD", envoi.call_args.kwargs["text"])
        arrets = [b["callback_data"] for b in _boutons(envoi.call_args.kwargs["reply_markup"])]
        self.assertEqual(arrets, ["autostop:BTC", "autostop:GOLD"])
        self.assertIn("101", etat["recherche_positions_active"])

    def test_menu_live_propose_la_recherche_de_chaque_marche_a_cote_du_commentateur(self):
        etat = {"live_on": True}
        francais = {b.get("callback_data"): b["text"] for b in _boutons(ab.clavier_live(etat, "101"))}
        anglais = {b.get("callback_data"): b["text"] for b in _boutons(ab.clavier_live(etat, "101", anglais=True))}
        self.assertEqual(francais["searchpos:BTC"], "🎯 Trouve-moi une position BTC")
        self.assertEqual(francais["searchpos:GOLD"], "🎯 Trouve-moi une position GOLD")
        self.assertEqual(anglais["searchpos:GOLD"], "🎯 Find a position GOLD")
        self.assertIn("searchpos:BOTH", francais)
        self.assertIn("coachlive:BTC", francais)


if __name__ == "__main__":
    unittest.main()
