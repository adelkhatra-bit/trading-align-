"""Règle d'Adel : aucun message privé Telegram par défaut.

Une personne ne reçoit que ce qu'elle a demandé (marché choisi + coach activé, ou une commande).
Les envois spontanés (question du jour, nouveaux boutons, règles épinglées en privé, relance VIP)
sont éteints par défaut ; la chaîne VIP garde ses règles épinglées.
"""
import json
import os
import re
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("TELEGRAM_TOKEN", "")
import align_bot as ab  # noqa: E402

SOURCE = (Path(__file__).resolve().parent / "align_bot.py").read_text(encoding="utf-8")


class ZeroMessageParDefaut(unittest.TestCase):
    def test_tous_les_envois_spontanes_sont_eteints_par_defaut(self):
        # Une seule exception voulue par Adel : la question du jour (1 notification spontanée par jour).
        self.assertEqual(ab.envois_spontanes_prives(),
                         {"question_quotidienne": True, "clavier": False,
                          "regles_privees": False, "relance_vip": False})

    def test_aucune_variable_ne_les_rallume_par_defaut(self):
        self.assertIn('os.environ.get("ALIGN_QUESTION_QUOTIDIENNE", "1") == "1"', SOURCE)
        for var in ("ALIGN_ENVOI_CLAVIER_SPONTANE",
                    "ALIGN_REGLES_PRIVEES_SPONTANEES", "ALIGN_RELANCE_VIP_SPONTANEE"):
            self.assertIn(f'os.environ.get("{var}", "0") == "1"', SOURCE)

    def test_question_quotidienne_appelee_seulement_si_rallumee(self):
        appels = [l.strip() for l in SOURCE.splitlines() if re.search(r"\bquestion_quotidienne\(etat, chats", l) and not l.lstrip().startswith("def ")]
        self.assertEqual(appels, ["question_quotidienne(etat, chats, creneau=creneau_)"])
        self.assertRegex(SOURCE, r"if QUESTION_QUOTIDIENNE and creneau_:\n\s+question_quotidienne\(etat, chats, creneau=creneau_\)")

    def test_migration_claviers_obsoletes_only_on_private_interaction(self):
        # Migration des claviers: jamais au démarrage, seulement sur message privé entrant.
        self.assertNotIn("renvoyer_claviers(etat, chats)", SOURCE)
        self.assertIn("def renvoyer_clavier_sur_interaction(etat, update):", SOURCE)
        self.assertIn("renvoyer_clavier_sur_interaction(etat, update)", SOURCE)
        self.assertIn('chat.get("type") != "private"', SOURCE)
        self.assertIn("CLAVIER_VERSION = 5", SOURCE)
        self.assertIn("if vus.get(cid) == CLAVIER_VERSION:", SOURCE)

    def test_regles_epinglees_sur_les_chaines_publiques_et_prive_seulement_si_rallume(self):
        self.assertIn("for cid in destinations_regles(etat, chats):", SOURCE)
        self.assertIn('cibles.update(str(cid) for cid in (etat.get("canaux_marche") or {}).values() if cid)', SOURCE)
        self.assertIn("if REGLES_PRIVEES_SPONTANEES:", SOURCE)

    def test_relance_vip_jamais_envoyee_par_defaut(self):
        bloc = SOURCE.split("if not RELANCE_VIP_SPONTANEE:", 1)
        self.assertEqual(len(bloc), 2, "garde de la relance VIP absente")
        self.assertTrue(bloc[1].lstrip().startswith("continue"))
        self.assertIn("Les positions en direct sont réservées aux VIP", bloc[1][:600])

    def test_destinataires_prives_exigent_marche_choisi_et_coach_actif(self):
        etat = {"canal": "-100", "marches_par_chat": {"11": ["BTC"], "22": ["BTC"]},
                "auto": {"BTC": ["11"]}}
        texte = "🟢 LONG BTC"
        with mock.patch.object(ab, "bot_on", return_value=True):
            dest = ab.destinataires_message(etat, {"11", "22", "33"}, texte)
        self.assertIn("-100", dest)          # chaîne VIP
        self.assertIn("11", dest)            # a choisi BTC ET activé le coach
        self.assertNotIn("22", dest)         # a choisi BTC mais coach éteint
        self.assertNotIn("33", dest)         # n'a rien demandé

    def test_aucune_diffusion_privee_pour_un_message_sans_marche(self):
        etat = {"canal": "-100", "auto": {m: ["11"] for m in ab.MARCHES}}
        with mock.patch.object(ab, "bot_on", return_value=True):
            dest = ab.destinataires_message(etat, {"11"}, "📰 Agenda du jour")
        self.assertEqual(dest, ["-100"])


    def test_recherche_persistante_optin_recoit_entree_complete_sans_coach(self):
        etat = {"canal": "-100", "marches_par_chat": {"44": ["BTC"], "55": ["GOLD"], "66": ["BTC"]},
                 "recherche_positions_active": ["44", "55", "66"], "bot_off": ["66"]}
        texte = "🟢 BTC - LONG\n📍 Entrée 65 000.0\n🛑 SL 64 500.0\n🎯 TP1 66 000.0"
        with mock.patch.object(ab, "DERNIER_ETAT", etat), mock.patch.object(ab, "TELEGRAM_PULL_MODE", True):
            dest = ab.destinataires_message(etat, {"11", "22"}, texte)
            self.assertIn("44", dest)                 # recherche active, même hors chats/prospects
            self.assertNotIn("55", dest)              # marché non choisi pour ce signal
            self.assertNotIn("66", dest)              # opt-in désactivé par bot OFF
            self.assertNotIn("11", dest)              # aucune inscription de recherche
            self.assertNotIn("22", dest)              # aucun coach actif
            self.assertTrue(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "44", "text": texte}))
            self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "55", "text": texte}))
            self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "66", "text": texte}))

    def test_recherche_persistante_ne_recoit_pas_prealertes_ni_signal_sans_niveaux(self):
        etat = {"canal": "-100", "marches_par_chat": {"44": ["BTC"]},
                "recherche_positions_active": ["44"]}
        preparation = "🔔 JE PRÉPARE UNE POSITION — BTC\n🛑 SL 64 980.5\n🎯 TP1 66 200.0"
        entree_sans_niveaux = "🟢 BTC - LONG"
        with mock.patch.object(ab, "DERNIER_ETAT", etat), mock.patch.object(ab, "TELEGRAM_PULL_MODE", True):
            self.assertEqual(ab.destinataires_message(etat, set(), preparation), ["-100"])
            self.assertEqual(ab.destinataires_message(etat, set(), entree_sans_niveaux), ["-100"])


class ParcoursLiveEtBudget(unittest.TestCase):
    def test_bouton_live_commence_par_le_choix_du_marche_meme_sans_live(self):
        etat = {"live_on": False}
        kb = json.loads(ab.clavier_live(etat, "7"))["inline_keyboard"]
        self.assertEqual([b["callback_data"] for b in kb[0]], ["livemkt:BTC", "livemkt:GOLD"])

    def test_choix_du_marche_propose_la_seule_prochaine_position(self):
        kb = json.loads(ab.clavier_choix_coach("GOLD"))["inline_keyboard"]
        self.assertEqual(kb[0][0]["callback_data"], "auto:GOLD")
        self.assertIn("prochaine position", kb[0][0]["text"])
        t = ab.texte_choix_coach("GOLD")
        self.assertIn("UNIQUEMENT la prochaine position", t)
        self.assertIn("se coupe tout seul", t)

    def test_aucun_niveau_en_prive_avant_validation(self):
        etat = {"canal": "-100", "marches_par_chat": {"11": ["BTC"]}, "auto": {"BTC": ["11"]}}
        with mock.patch.object(ab, "bot_on", return_value=True):
            prep = ab.destinataires_message(etat, {"11"}, "🔔 JE PRÉPARE UNE POSITION — BTC\n🛑 SL 64 980.5\n🎯 TP1 66 200.0")
            pre_alerte = ab.destinataires_message(etat, {"11"}, "👀 ÇA ARRIVE — BTC\nPrépare-toi, attends mon feu vert")
        self.assertEqual(prep, ["-100"])            # niveaux avant validation : chaîne VIP seulement
        self.assertIn("11", pre_alerte)             # pré-alerte sans niveau : le coaché la reçoit

    def test_entree_validee_arrive_avec_ses_niveaux(self):
        etat = {"canal": "-100", "marches_par_chat": {"11": ["BTC"]}, "auto": {"BTC": ["11"]}}
        with mock.patch.object(ab, "bot_on", return_value=True), mock.patch.object(ab, "est_entree", return_value=True):
            dest = ab.destinataires_message(etat, {"11"}, "🟢 BTC - LONG\n📍 Entrée 65 000.0\n🛑 SL 64 500.0\n🎯 TP1 66 000.0")
        self.assertIn("11", dest)

    def test_deux_notifications_spontanees_par_jour_au_maximum(self):
        etat = {}
        for _ in range(2):
            self.assertTrue(ab.notif_du_jour_libre(etat, "11", "2026-11-18"))
            ab.marquer_notif_du_jour(etat, "11", "2026-11-18")
        self.assertFalse(ab.notif_du_jour_libre(etat, "11", "2026-11-18"))
        self.assertTrue(ab.notif_du_jour_libre(etat, "11", "2026-11-19"))

    def test_creneaux_londres_et_new_york_heure_de_paris(self):
        def a(h, mi):
            return ab.datetime.datetime(2026, 11, 18, h, mi, tzinfo=ab.PARIS).timestamp()
        self.assertEqual(ab.creneau_notif(a(9, 0)), "londres")
        self.assertEqual(ab.creneau_notif(a(15, 30)), "new-york")
        self.assertIsNone(ab.creneau_notif(a(12, 0)))
        self.assertIsNone(ab.creneau_notif(a(22, 0)))

    def test_question_une_seule_fois_par_jour_meme_sur_new_york(self):
        # Une seule question par jour et par personne : le créneau de New York ne relance jamais Londres.
        matin = ab.datetime.datetime(2026, 11, 18, 9, 0, tzinfo=ab.PARIS).timestamp()
        apres_midi = ab.datetime.datetime(2026, 11, 18, 15, 30, tzinfo=ab.PARIS).timestamp()
        etat = {}
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append(str(c)) or {"ok": True}), \
             mock.patch.object(ab, "en_position", return_value=[]), mock.patch.object(ab, "coach_actif", return_value=False):
            ab.question_quotidienne(etat, {"11", "22"}, matin, creneau="londres")
            ab.question_quotidienne(etat, {"11", "22"}, apres_midi, creneau="new-york")
            ab.question_quotidienne(etat, {"11", "22"}, apres_midi, creneau="new-york")
        self.assertEqual(envois, ["11", "22"])      # une question chacun, aucune relance le même jour

    def test_personne_qui_a_repondu_nest_pas_relancee_sur_new_york(self):
        jour_ts = ab.datetime.datetime(2026, 11, 18, 15, 30, tzinfo=ab.PARIS).timestamp()
        etat = {"reponse_jour": {"22": "2026-11-18"}}
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append(str(c)) or {"ok": True}), \
             mock.patch.object(ab, "en_position", return_value=[]), mock.patch.object(ab, "coach_actif", return_value=False):
            ab.question_quotidienne(etat, {"11", "22"}, jour_ts, creneau="new-york")
        self.assertEqual(envois, ["11"])            # 22 a déjà répondu ; 11 n'a jamais été sollicitée

    def test_question_quotidienne_lance_le_coach_en_un_clic(self):
        now = ab.datetime.datetime(2026, 11, 18, 9, 0, tzinfo=ab.PARIS).timestamp()
        etat = {}
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append((str(c), k)) or {"ok": True}), \
             mock.patch.object(ab, "en_position", return_value=[]), \
             mock.patch.object(ab, "coach_actif", return_value=False):
            ab.question_quotidienne(etat, {"11"}, now, creneau="londres")
        self.assertEqual(len(envois), 1)
        texte = envois[0][1]["text"]
        clavier = json.loads(envois[0][1]["reply_markup"])["inline_keyboard"]
        self.assertIn("Est-ce que tu vas trader aujourd'hui", texte)
        self.assertEqual(clavier[0][0]["callback_data"], "searchpos:BOTH")
        self.assertIn("Trouve-moi une position", clavier[0][0]["text"])
        self.assertEqual(clavier[1][0]["callback_data"], "livemenu:x")
        self.assertIn("Coach-moi, je suis en live", clavier[1][0]["text"])
        self.assertEqual(clavier[2][0]["callback_data"], "trade:no")

    def test_recherche_du_coach_compte_comme_reponse_quotidienne(self):
        bloc = SOURCE.split('if choix == "searchpos" and (mk == "BOTH" or mk in MARCHES):', 1)[1].split(
            'if choix == "analysechoice"', 1
        )[0]
        self.assertIn('etat.setdefault("reponse_jour", {})[qui]', bloc)

    def test_chaines_silencieuses_sauf_entree_validee(self):
        etat = {"canal": "-1001", "canaux_marche": {"BTC": "-1002"}}
        self.assertTrue(ab.chaine_silencieuse(etat, "-1002", "📐 Fibonacci 61,8 % touché"))
        self.assertTrue(ab.chaine_silencieuse(etat, "-1001", "🔌 Prochaine position ▓▓▓░░ 70%"))
        with mock.patch.object(ab, "est_entree", return_value=True):
            self.assertFalse(ab.chaine_silencieuse(etat, "-1001", "🟢 BTC - LONG"))
        self.assertFalse(ab.chaine_silencieuse(etat, "555", "réponse privée"))

    def test_annonce_du_live_respecte_le_budget_du_jour(self):
        jour = ab.datetime.datetime.now(ab.PARIS).strftime("%Y-%m-%d")
        etat = {"notif_spontanee": {"11": {"jour": jour, "n": 2}}, "quiet": ["33"]}
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append(str(c))), \
             mock.patch.object(ab, "clavier_live", return_value=None):
            ab.live_annoncer_debut(etat, {"11", "22", "33"})
            ab.live_annoncer_debut(etat, {"11", "22", "33"})
        self.assertEqual(envois, ["22", "22"])      # 11 a déjà ses 2, 33 a dit « pas aujourd'hui », 22 jusqu'à 2 maximum
        envois.clear()
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append(str(c))), \
             mock.patch.object(ab, "clavier_live", return_value=None):
            ab.live_annoncer_debut(etat, {"22"})
        self.assertEqual(envois, [])                # budget de 2 atteint

    def test_le_coach_demande_la_plateforme_une_fois(self):
        bloc = SOURCE.split('if choix == "auto" and mk in MARCHES:', 1)[1].split('if choix == "followmarket"', 1)[0]
        self.assertIn('if str(qui) not in (etat.get("plateforme") or {}):', bloc)
        self.assertIn("menu_plateforme(etat, qui)", bloc)

    def test_entree_lisible_sans_defiler(self):
        self.assertIn("l += [\"\"] + co[:2] if co else []", SOURCE)

    def test_le_coach_se_coupe_apres_l_entree(self):
        """Une fois la position donnée, la personne sort de la liste d'attente : pas de 2e position."""
        self.assertIn('for cid in list(dict.fromkeys(etat.get("auto", {}).pop(m, []) + auto)):', SOURCE)


if __name__ == "__main__":
    unittest.main()
