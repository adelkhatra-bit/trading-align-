import json
import unittest
from unittest.mock import patch

import align_bot as ab


def _boutons(clavier):
    """Aplatit un clavier inline (JSON ou dict) en liste de boutons."""
    payload = json.loads(clavier) if isinstance(clavier, str) else clavier
    return [bouton for ligne in payload["inline_keyboard"] for bouton in ligne]


ENTREE_BTC = "🟢 BTC - LONG\nEntrée 60000\nSL 59000\nTP 62000"
ENTREE_GOLD = "🟢 GOLD - LONG\nEntrée 2400\nSL 2390\nTP 2420"


def _cliquer(etat, donnee, update_id):
    """Passe un vrai callback Telegram dans le dispatch du bot, sans rien envoyer ni appeler le réseau."""
    update = {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb-{update_id}",
            "data": donnee,
            "message": {"chat": {"id": 101, "type": "private"}},
            "from": {"id": 101},
        },
    }
    with patch.object(ab, "telegram", return_value={"ok": True}), \
         patch.object(ab, "_envoi_sur"), \
         patch.object(ab, "lancer_chrono"), \
         patch.dict(ab.DERNIERS, {}, clear=True):
        ab.traiter(etat, set(), [update])


def _mise_a_jour(donnee, update_id):
    """Un callback Telegram minimal (chat 101), prêt à passer dans traiter()."""
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb-{update_id}",
            "data": donnee,
            "message": {"chat": {"id": 101, "type": "private"}},
            "from": {"id": 101},
        },
    }


def _toasts(telegram_mock):
    """Textes des réponses answerCallbackQuery (toasts) envoyées pendant le dispatch."""
    return [appel.kwargs["text"] for appel in telegram_mock.call_args_list
            if appel.args and appel.args[0] == "answerCallbackQuery"]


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
        self.assertNotIn("searchpos:BOTH", francais)          # doublon supprimé : une recherche par marché
        self.assertIn("coachlive:BTC", francais)

    def test_arret_d_un_marche_coupe_ses_entrees_sans_toucher_l_autre(self):
        # Retour Codex P2 (PR #1356) : « ⏹ Arrêter BTC » ne retirait que l'abonnement coach de BTC ;
        # BTC restant coché, les entrées BTC continuaient d'arriver. L'arrêt doit couper BTC, rien d'autre.
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99301)
        _cliquer(etat, "autostop:BTC", 99302)

        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_BTC), [])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_GOLD), ["101"])
        self.assertEqual(ab.marches_recherche_actifs(etat, "101"), ("GOLD",))
        self.assertEqual(set(etat["marches_par_chat"]["101"]), {"BTC", "GOLD"})  # la sélection reste intacte

    def test_arret_apres_recherche_globale_coupe_aussi_les_entrees(self):
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:BOTH", 99303)
        _cliquer(etat, "autostop:BTC", 99304)

        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_BTC), [])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_GOLD), ["101"])

    def test_relancer_un_marche_rend_ses_entrees(self):
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99305)
        _cliquer(etat, "autostop:BTC", 99306)
        _cliquer(etat, "searchpos:BTC", 99307)

        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_BTC), ["101"])

    def test_recherche_globale_relance_tous_les_marches_arretes(self):
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99308)
        _cliquer(etat, "autostop:BTC", 99309)
        _cliquer(etat, "searchpos:BOTH", 99310)

        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_BTC), ["101"])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_GOLD), ["101"])

    def test_arret_du_marche_abonne_garde_la_recherche_de_l_autre(self):
        # Le message promet « Le suivi de l'autre marché reste inchangé » : arrêter GOLD (abonné coach)
        # ne doit pas couper la recherche BTC, qui reste cochée sans être abonnée au coach.
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99311)
        _cliquer(etat, "autostop:GOLD", 99312)

        self.assertIn("101", etat["recherche_positions_active"])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_BTC), ["101"])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_GOLD), [])

    def test_arreter_tous_les_marches_termine_la_recherche(self):
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99313)
        _cliquer(etat, "autostop:GOLD", 99314)
        _cliquer(etat, "autostop:BTC", 99315)

        self.assertNotIn("101", etat["recherche_positions_active"])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_BTC), [])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_GOLD), [])

    def test_arret_du_commentateur_ne_coupe_pas_une_recherche_ouverte(self):
        # Retour Codex P2 (PR #1356) : « searchpos:GOLD » ouvre la recherche sur toute la sélection (BTC + GOLD).
        # Lancer puis arrêter le commentateur BTC retirait le drapeau commun : les entrées BTC étaient perdues.
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99316)
        _cliquer(etat, "coachlive:BTC", 99317)
        _cliquer(etat, "coachstop:BTC", 99318)

        self.assertIn("101", etat["recherche_positions_active"])
        self.assertEqual(ab.destinataires_message(etat, set(), ENTREE_BTC), ["101"])

    def test_arret_du_commentateur_sans_recherche_retire_toujours_le_drapeau(self):
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "coachlive:BTC", 99319)
        _cliquer(etat, "coachstop:BTC", 99320)

        self.assertNotIn("101", etat["recherche_positions_active"])

    def test_refus_quotidien_coupe_la_recherche_ouverte(self):
        # Le refus « Pas aujourd'hui » coupe toute recherche : elle ne doit pas survivre à la coupure globale.
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99321)
        _cliquer(etat, "trade:no", 99322)

        self.assertNotIn("101", etat["recherche_positions_active"])

    def test_refus_persistant_coupe_la_recherche_ouverte(self):
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        _cliquer(etat, "searchpos:GOLD", 99323)
        _cliquer(etat, "quiet:x", 99324)

        self.assertNotIn("101", etat["recherche_positions_active"])

    def test_recherche_par_marche_repond_en_anglais_aux_utilisateurs_anglais(self):
        # Retour Codex P2 (PR #1356) : toast, message et boutons « ⏹ Arrêter » restaient en français pour LANG_EN.
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        with patch.object(ab, "LANG_EN", {"101"}), \
             patch.object(ab, "telegram", return_value={"ok": True}) as telegram, \
             patch.object(ab, "_envoi_sur") as envoi, \
             patch.object(ab, "inscrire_auto"):
            ab.traiter(etat, set(), [_mise_a_jour("searchpos:BOTH", 99325)])

        self.assertEqual(_toasts(telegram), ["🎯 Search activated"])
        texte = envoi.call_args.kwargs["text"]
        self.assertIn("POSITION SEARCH ACTIVE — BTC + GOLD", texte)
        self.assertNotIn("Arrêter", texte)
        self.assertNotIn("RECHERCHE", texte)
        boutons = [(b["text"], b["callback_data"]) for b in _boutons(envoi.call_args.kwargs["reply_markup"])]
        self.assertEqual(boutons, [("⏹ Stop BTC", "autostop:BTC"), ("⏹ Stop GOLD", "autostop:GOLD")])

    def test_recherche_sans_selection_validee_repond_en_anglais(self):
        etat = {"coach_pending": ["101"], "marches_par_chat": {"101": []}, "recherche_positions_active": []}
        with patch.object(ab, "LANG_EN", {"101"}), \
             patch.object(ab, "telegram", return_value={"ok": True}) as telegram, \
             patch.object(ab, "_envoi_sur") as envoi, \
             patch.object(ab, "menu_marches"):
            ab.traiter(etat, set(), [_mise_a_jour("searchpos:GOLD", 99326)])

        self.assertEqual(_toasts(telegram), ["Pick your markets and confirm them first"])
        self.assertIn("First pick the markets", envoi.call_args_list[0].kwargs["text"])
        self.assertNotIn("101", etat["recherche_positions_active"])

    def test_bouton_arreter_un_marche_repond_en_anglais(self):
        etat = {"marches_par_chat": {"101": ["BTC", "GOLD"]}, "recherche_positions_active": []}
        with patch.object(ab, "LANG_EN", {"101"}), \
             patch.object(ab, "telegram", return_value={"ok": True}) as telegram, \
             patch.object(ab, "_envoi_sur") as envoi, \
             patch.object(ab, "desinscrire_auto"):
            ab.traiter(etat, set(), [_mise_a_jour("autostop:BTC", 99327)])

        self.assertEqual(_toasts(telegram), ["⏹ Coach follow-up stopped for BTC"])
        texte = envoi.call_args.kwargs["text"]
        self.assertIn("COACH FOLLOW-UP STOPPED", texte)
        self.assertNotIn("ARRÊTÉ", texte)


if __name__ == "__main__":
    unittest.main()
