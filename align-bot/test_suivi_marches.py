"""Le bot ne présente que BTC et GOLD, même avec d'anciennes préférences NASDAQ en mémoire."""
import json
import os
import sys
import unittest
from unittest import mock

os.environ.setdefault("TELEGRAM_TOKEN", "test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class SuiviMarchesTest(unittest.TestCase):
    def setUp(self):
        self.envois = []
        def faux_telegram(methode, **kw):
            self.envois.append((methode, kw))
            return {"ok": True, "result": {"message_id": 1}}
        p1 = mock.patch.object(ab, "telegram", faux_telegram)
        p2 = mock.patch.object(ab, "autorise", lambda *a: True)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)
        self.e = {"marches_par_chat": {}, "auto": {}, "bot_off": [], "bienvenue": {}}

    def test_gold_nasdaq_suivis_btc_non(self):
        ab.selectionner_marches_suivi(self.e, "42", ["GOLD", "NASDAQ"])
        t = ab.texte_suivi(self.e, "42")
        self.assertIn("JE SURVEILLE POUR TOI", t)
        self.assertIn("🥇 GOLD : ⏳", t)
        self.assertNotIn("NASDAQ", t)
        self.assertIn("🟠 BTC : ⬜ non suivi", t)


    def test_reply_keyboards_have_no_nasdaq_or_telegram_button(self):
        for raw in (ab.CLAVIER, ab.CLAVIER_VISITEUR):
            labels = [
                str(button.get("text", ""))
                for row in json.loads(raw).get("keyboard", [])
                for button in row
            ]
            self.assertTrue(any("BTC" in label.upper() for label in labels))
            self.assertTrue(any("GOLD" in label.upper() for label in labels))
            self.assertFalse(any("NASDAQ" in label.upper() for label in labels))
            self.assertFalse(any("TELEGRAM" in label.upper() for label in labels))

    def test_keyboard_version_migrates_old_chat_to_btc_gold(self):
        state = {"clavier_v": {"42": 2}, "prospects": []}
        with mock.patch.object(ab, "TOKEN", "test"):
            ab.renvoyer_clavier_sur_interaction(state, {"message": {"chat": {"id": 42, "type": "private"}}})
            sends = [kw for method, kw in self.envois if method == "sendMessage"]
            self.assertEqual(len(sends), 1)
            keyboard = json.loads(sends[0]["reply_markup"])["keyboard"]
            labels = [button["text"] for row in keyboard for button in row]
            self.assertFalse(any("NASDAQ" in label.upper() for label in labels))
            self.assertFalse(any("TELEGRAM" in label.upper() for label in labels))
            self.assertTrue(any("BTC" in label.upper() for label in labels))
            self.assertTrue(any("GOLD" in label.upper() for label in labels))
            self.assertFalse(any("MON BOT" in label.upper() for label in labels))
            self.assertEqual(state["clavier_v"]["42"], ab.CLAVIER_VERSION)
            ab.renvoyer_claviers(state, {"42"})
            self.assertEqual(len([kw for method, kw in self.envois if method == "sendMessage"]), 1)

    def test_private_keyboard_migration_does_not_iterate_other_prospects(self):
        state = {"clavier_v": {}, "prospects": ["99", "100"]}
        delivered = []
        old_envoi = ab._envoi_sur
        self.addCleanup(setattr, ab, "_envoi_sur", old_envoi)
        def faux_envoi(cid, **kw):
            delivered.append(str(cid))
            return {"ok": True}
        with mock.patch.object(ab, "TOKEN", "test"), mock.patch.object(ab, "_envoi_sur", faux_envoi):
            ab.renvoyer_clavier_sur_interaction(state, {"message": {"chat": {"id": 42, "type": "private"}}})
        self.assertEqual(delivered, ["42"])
        self.assertEqual(state["clavier_v"], {"42": ab.CLAVIER_VERSION})

    def test_keyboard_migration_is_blocked_without_private_user_interaction(self):
        state = {"clavier_v": {"42": 2}, "prospects": []}
        old_mode = ab.TELEGRAM_PULL_MODE
        old_chat = getattr(ab.TELEGRAM_PULL_CONTEXT, "chat_id", None)
        old_private = getattr(ab.TELEGRAM_PULL_CONTEXT, "private", False)
        ab.TELEGRAM_PULL_MODE = True
        ab.TELEGRAM_PULL_CONTEXT.chat_id = None
        ab.TELEGRAM_PULL_CONTEXT.private = False
        self.addCleanup(setattr, ab, "TELEGRAM_PULL_MODE", old_mode)
        self.addCleanup(setattr, ab.TELEGRAM_PULL_CONTEXT, "chat_id", old_chat)
        self.addCleanup(setattr, ab.TELEGRAM_PULL_CONTEXT, "private", old_private)
        def faux_telegram_pull(methode, **kw):
            if not ab._telegram_sortant_autorise(methode, kw):
                return {"ok": False, "result": None, "blocked_by_pull_mode": True}
            self.envois.append((methode, kw))
            return {"ok": True, "result": {"message_id": 1}}
        with mock.patch.object(ab, "TOKEN", "test"), mock.patch.object(ab, "telegram", faux_telegram_pull):
            ab.renvoyer_claviers(state, {"42"})
        self.assertEqual(self.envois, [])
        self.assertEqual(state["clavier_v"]["42"], 2)

    def test_keyboard_migration_ignores_non_private_interactions(self):
        state = {"clavier_v": {"42": 2}, "prospects": []}
        old_mode = ab.TELEGRAM_PULL_MODE
        ab.TELEGRAM_PULL_MODE = True
        self.addCleanup(setattr, ab, "TELEGRAM_PULL_MODE", old_mode)
        with mock.patch.object(ab, "TOKEN", "test"):
            result = ab.renvoyer_clavier_sur_interaction(state, {"message": {"chat": {"id": "-100123", "type": "group"}}})
        self.assertFalse(result)
        self.assertEqual(self.envois, [])
        self.assertEqual(state["clavier_v"]["42"], 2)
    def test_keyboard_migration_failed_delivery_retries(self):
        state = {"clavier_v": {"42": 2}, "prospects": []}
        with mock.patch.object(ab, "TOKEN", "test"), mock.patch.object(ab, "_envoi_sur", return_value=None):
            ab.renvoyer_claviers(state, {"42"})
        self.assertEqual(state["clavier_v"]["42"], 2)
        with mock.patch.object(ab, "TOKEN", "test"), mock.patch.object(ab, "_envoi_sur", return_value={"ok": True}):
            ab.renvoyer_claviers(state, {"42"})
        self.assertEqual(state["clavier_v"]["42"], ab.CLAVIER_VERSION)

    def test_visible_mon_bot_shortcuts_removed_from_reply_and_inline_menus(self):
        for raw in (ab.CLAVIER, ab.CLAVIER_VISITEUR):
            labels = [str(button.get("text", "")) for row in json.loads(raw).get("keyboard", []) for button in row]
            self.assertFalse(any("MON BOT" in label.upper() for label in labels))
            self.assertFalse(any("NASDAQ" in label.upper() for label in labels))
            self.assertFalse(any("TELEGRAM" in label.upper() for label in labels))
        with open(ab.__file__, encoding="utf-8") as source_file:
            source = source_file.read()
        self.assertNotIn('"text": "🤖 Ouvrir mon menu ALIGN"', source)
        self.assertNotIn('"text": "🤖 Mon bot", "url": lien("mon_bot")', source)
        self.assertNotIn('"callback_data": "botmenu:x"', source)
        self.assertIn('"/mon_bot"', source)

    def test_ancien_bouton_nasdaq_est_refuse_et_remplace_par_menu_btc_gold(self):
        update = {
            "update_id": 910,
            "callback_query": {
                "id": "old-nasdaq-button",
                "data": "markets:NASDAQ",
                "from": {"id": 42, "first_name": "Test"},
                "message": {"message_id": 99, "chat": {"id": 42, "type": "private"}},
            },
        }
        ab.traiter(self.e, {"42"}, [update])
        answers = [kw.get("text", "") for method, kw in self.envois if method == "answerCallbackQuery"]
        edits = [kw for method, kw in self.envois if method == "editMessageText"]
        self.assertIn("Choisis BTC ou GOLD", answers)
        self.assertEqual(len(edits), 1)
        self.assertEqual(edits[0]["message_id"], 99)
        labels = [row[0]["text"] for row in json.loads(edits[0]["reply_markup"])["inline_keyboard"]]
        self.assertTrue(any("BTC" in label for label in labels))
        self.assertTrue(any("GOLD" in label for label in labels))
        self.assertFalse(any("NASDAQ" in label for label in labels))

    def test_ancien_bouton_analyse_nasdaq_est_retire_et_menu_actuel_affiche(self):
        update = {
            "update_id": 911,
            "callback_query": {
                "id": "old-nasdaq-analysis",
                "data": "analysechoice:NASDAQ",
                "from": {"id": 42, "first_name": "Test"},
                "message": {"message_id": 100, "chat": {"id": 42, "type": "private"}},
            },
        }
        ab.traiter(self.e, {"42"}, [update])
        edits = [(m, kw) for m, kw in self.envois if m == "editMessageReplyMarkup"]
        self.assertEqual(len(edits), 1)
        self.assertEqual(edits[0][1]["message_id"], 100)
        self.assertIn("Choisis BTC ou GOLD", [kw.get("text", "") for method, kw in self.envois if method == "answerCallbackQuery"])
        answers = [kw.get("text", "") for method, kw in self.envois if method == "answerCallbackQuery"]
        self.assertFalse(any("NASDAQ" in value.upper() for value in answers))
        self.assertEqual(json.loads(edits[0][1]["reply_markup"]), {"inline_keyboard": []})
        menus = [kw for method, kw in self.envois if method == "sendMessage"
                 and kw.get("reply_markup") and "inline_keyboard" in json.loads(kw["reply_markup"])]
        self.assertTrue(menus)
        callbacks = [b["callback_data"] for row in json.loads(menus[0]["reply_markup"])["inline_keyboard"] for b in row]
        self.assertEqual(callbacks, ["analysechoice:GOLD", "analysechoice:BTC", "analysechoice:BOTH"])

    def test_ancien_bouton_suivi_nasdaq_est_retire_et_menu_actuel_affiche(self):
        update = {
            "update_id": 912,
            "callback_query": {
                "id": "old-nasdaq-follow",
                "data": "followmarket:NASDAQ",
                "from": {"id": 42, "first_name": "Test"},
                "message": {"message_id": 101, "chat": {"id": 42, "type": "private"}},
            },
        }
        ab.traiter(self.e, {"42"}, [update])
        edits = [(m, kw) for m, kw in self.envois if m == "editMessageReplyMarkup"]
        self.assertEqual(len(edits), 1)
        self.assertEqual(edits[0][1]["message_id"], 101)
        self.assertIn("Choisis BTC ou GOLD", [kw.get("text", "") for method, kw in self.envois if method == "answerCallbackQuery"])
        answers = [kw.get("text", "") for method, kw in self.envois if method == "answerCallbackQuery"]
        self.assertFalse(any("NASDAQ" in value.upper() for value in answers))
        self.assertEqual(json.loads(edits[0][1]["reply_markup"]), {"inline_keyboard": []})
        menus = [kw for method, kw in self.envois if method == "sendMessage"
                 and kw.get("reply_markup") and "inline_keyboard" in json.loads(kw["reply_markup"])]
        self.assertTrue(menus)
        callbacks = [b["callback_data"] for row in json.loads(menus[0]["reply_markup"])["inline_keyboard"] for b in row]
        self.assertEqual(callbacks, ["followmarket:BTC", "followmarket:GOLD", "followmarket:BOTH"])

    def test_ancien_bouton_nasdaq_du_clavier_reponse_est_remplace(self):
        update = {
            "update_id": 913,
            "message": {
                "text": "💠 NASDAQ",
                "from": {"id": 42, "first_name": "Test"},
                "chat": {"id": 42, "type": "private"},
            },
        }
        ab.traiter(self.e, {"42"}, [update])
        sends = [kw for method, kw in self.envois if method == "sendMessage"]
        self.assertTrue(sends)
        self.assertIn("Choisis BTC ou GOLD", sends[0]["text"])
        self.assertNotIn("NASDAQ", sends[0]["text"])
        keyboard = json.loads(sends[0]["reply_markup"])["keyboard"]
        labels = [button["text"] for row in keyboard for button in row]
        self.assertFalse(any("NASDAQ" in label for label in labels))
        self.assertTrue(any("Analyse BTC" in label for label in labels))
        self.assertTrue(any("Analyse Gold" in label for label in labels))

    def test_ou_en_est_avec_vraies_donnees(self):
        ab.selectionner_marches_suivi(self.e, "42", ["GOLD"])
        with mock.patch.object(ab, "DERNIERS", {"GOLD": {"prix": 3975.2, "dirPlan": -1, "bear": 11, "strat": "SWING", "atr": 5}}), \
             mock.patch.object(ab, "strategie_alignement", lambda *a: (None, "OK")):
            t = ab.texte_suivi(self.e, "42")
        self.assertIn("↳ 11/11 UT alignées • SWING • prochaine clôture 1h dans ", t)

    def test_trois_marches(self):
        ab.selectionner_marches_suivi(self.e, "42", "ALL")
        self.assertEqual(ab.texte_suivi(self.e, "42").count("⏳"), 2)

    def test_valider_affiche_le_bloc(self):
        ab.selectionner_marches_suivi(self.e, "42", ["GOLD", "NASDAQ"])
        self.assertTrue(ab.valider_et_suivre_marches(self.e, "42", 42))
        txt = [kw.get("text", "") for m, kw in self.envois if m == "sendMessage"][-1]
        self.assertIn("Suivi activé : GOLD", txt)
        self.assertIn("JE SURVEILLE POUR TOI", txt)

    def test_case_cochee_edite_le_meme_message(self):
        ab.selectionner_marches_suivi(self.e, "42", ["GOLD"])
        ab.basculer_marche(self.e, "42", "NASDAQ")
        ab.menu_marches(self.e, "42", 99)
        methode, kw = self.envois[-1]
        self.assertEqual(methode, "editMessageText")
        self.assertEqual(kw["message_id"], 99)
        textes = [l[0]["text"] for l in json.loads(kw["reply_markup"])["inline_keyboard"]]
        self.assertNotIn("NASDAQ", textes)
        self.assertIn("⬜ Tout recevoir", textes)
        self.assertIn("Cochés en ce moment : 🥇 GOLD", kw["text"])

    def test_tout_recevoir_coche_seulement_si_tout(self):
        ab.selectionner_marches_suivi(self.e, "42", "ALL")
        ab.menu_marches(self.e, "42")
        textes = [l[0]["text"] for l in json.loads(self.envois[-1][1]["reply_markup"])["inline_keyboard"]]
        self.assertIn("✅ Tout recevoir", textes)


class MigrationMarchesBtcGoldOnlyTest(unittest.TestCase):
    def test_legacy_nasdaq_state_and_archive_are_purged_from_persisted_database(self):
        legacy_trade = {"d": -1, "e": 100, "sl": 105, "tp1": 90, "qui": {"42": {"fini": False}}}
        etat = {
            "schema_version": 3,
            "NASDAQ": {"trade": legacy_trade, "pine": {"old": True}},
            "marches_par_chat": {"42": ["GOLD", "NASDAQ"], "43": "NASDAQ", "44": "BOTH"},
            "auto": {"BTC": ["42"], "GOLD": ["44"], "NASDAQ": ["43"]},
            "auto_marches": {"BTC": True, "GOLD": False, "NASDAQ": True},
            "coach_live": {"NASDAQ": {"43": {"expire": 9999999999}}, "GOLD": {"44": {"expire": 9999999999}}},
            "canaux_marche": {"NASDAQ": "-1009", "BTC": "-1001"},
            "liens_marche": {"NASDAQ": "https://t.me/old_nasdaq", "GOLD": "https://t.me/gold"},
            "veille_cloture": {"NASDAQ": {"43": {"expire": 9999999999}}},
            "canal_live": {"NASDAQ": {"message_id": 100}, "GOLD": {"message_id": 200}},
            "pause_auto": {"NASDAQ": 9999999999, "GOLD": 0},
        }

        self.assertTrue(ab.migrer_scope_marches_btc_gold_only(etat))
        self.assertEqual(tuple(ab.MARCHES), ("BTC", "GOLD"))
        self.assertEqual(ab.MARCHES_HISTORIQUES, ("BTC", "GOLD"))
        self.assertEqual(etat["marches_actifs"], ["BTC", "GOLD"])
        self.assertNotIn("NASDAQ", etat)
        self.assertNotIn("archives_marches_retirees", etat)
        self.assertEqual(etat["marches_par_chat"], {"42": ["GOLD"], "43": [], "44": "BOTH"})
        for key in ("auto", "auto_marches", "coach_live", "canaux_marche", "canal_live", "liens_marche", "veille_cloture", "pause_auto"):
            self.assertNotIn("NASDAQ", etat.get(key, {}))
        self.assertEqual(ab.marches_choisis(etat, "43"), set())
        self.assertEqual(ab.marches_choisis(etat, "44"), {"BTC", "GOLD"})
        self.assertEqual(ab.en_position(etat, "42"), [])

        self.assertFalse(ab.migrer_scope_marches_btc_gold_only(etat))
        self.assertNotIn("archives_marches_retirees", etat)

    def test_legacy_market_selection_cannot_reintroduce_nasdaq(self):
        etat = {"marches_par_chat": {}, "auto": {}}
        ab.selectionner_marches_suivi(etat, "42", ["NASDAQ", "GOLD"])
        self.assertEqual(ab.marches_choisis(etat, "42"), {"GOLD"})
        self.assertEqual(etat["marches_par_chat"]["42"], ["GOLD"])
        self.assertEqual(ab.MARCHES_HISTORIQUES, ("BTC", "GOLD"))


class IaEnPositionTest(unittest.TestCase):
    @unittest.mock.patch("align_bot.IA_AUTO", True)   # IA automatique coupée en prod (règle d'Adel) : on teste le mécanisme quand on la rallume
    def test_ia_branchee_au_sl_be_et_retournement(self):
        appels = []
        with mock.patch.object(ab, "ia", lambda etat, consigne, data, **kw: appels.append(consigne) or "🧠 test"), \
             mock.patch.object(ab, "donnees_ia", lambda *a, **k: {}):
            for i, entete in enumerate(("❌ STOP TOUCHÉ — 🥇 GOLD", "🔒 🥇 GOLD : sorti à BE", "↩ RETOURNEMENT EN PRÉPARATION — 🥇 GOLD")):
                out = ab.commentaires_ia_temps_reel({"ia_moments": {}}, f"M{i}", {}, {}, [entete + "\nligne"])
                self.assertTrue(out and "L'IA ALIGN EN DIRECT" in out[0], entete)
        self.assertEqual(len(appels), 3)


class VisionEtFormatTest(unittest.TestCase):
    def test_zone_garde_ses_deux_bornes(self):
        t = ab.mise_en_forme("📍 Zone d'entrée : 3981,48 – 4012,15 (prix dans la zone)")
        self.assertIn("3981,48 → 4012,15 (prix dans la zone)", t)

    def test_niveaux_sans_plan_donne_la_vision(self):
        r = {"dirs": [-1, -1, 1, -1, -1, -1, 0, -1, 1, -1, -1]}
        h = {"d": -1, "pct": 81, "n": 7, "strat": "SWING", "zp": {"za": 3981.48, "zb": 4012.15}, "prix": 3989.5}
        with mock.patch.object(ab, "hb_etat_surveille", lambda r: h), \
             mock.patch.object(ab, "raison_attente", lambda r, c: "J'attends une clôture 1h sous 3996,81"):
            t = ab.texte_vision("GOLD", r, {})
        self.assertIn("Sens probable : SHORT", t)
        self.assertIn("UT alignées : 7/11", t)
        self.assertIn("1m🟥 3m🟥 5m🟩 15m🟥 1h🟥 4h🟥 D🟥", t)
        self.assertIn("(prix dans la zone)", t)
        self.assertNotIn("Aucun plan", t)


class AntiBruitClotureTest(unittest.TestCase):
    def test_meme_decision_meme_signature(self):
        a = "🥇 GOLD · 3994,98\n━━━\n🔴 PAS D'ENTRÉE — SIGNAL NON CONFIRMÉ\n🕯 5m clôturée 02:10 · BAISSE\nH4 SHORT · H1 SHORT · ALIGN 2/2\n🎯 SWING SHORT\n⏳ Prochaine validation : clôture 5m dans 04:47"
        b = "🥇 GOLD · 3998,06\n━━━\n🔴 PAS D'ENTRÉE — SIGNAL NON CONFIRMÉ\n🕯 5m clôturée 02:15 · HAUSSE\nH4 SHORT · H1 SHORT · ALIGN 2/2\n🎯 SWING SHORT\n⏳ Prochaine validation : clôture 5m dans 04:19"
        c = b.replace("🔴 PAS D'ENTRÉE — SIGNAL NON CONFIRMÉ", "🟢 J'ENTRE MAINTENANT")
        self.assertEqual(ab.signature_cloture(a), ab.signature_cloture(b))
        self.assertNotEqual(ab.signature_cloture(a), ab.signature_cloture(c))


class FiltreDailyTendanceTest(unittest.TestCase):
    base = {"posD": 0.05, "posW": 0.4}

    def test_jour_de_baisse_aligne_ne_bloque_plus_le_short(self):
        r = dict(self.base, dirs=[-1] * 11)
        self.assertFalse(ab.bloque_dw(r, -1))

    def test_bas_du_daily_avec_retournement_bloque_toujours(self):
        r = dict(self.base, dirs=[1, 1, -1, -1, -1, -1, -1, -1, -1, -1, -1])     # 1 min et 3 min repartent à la hausse
        self.assertTrue(ab.bloque_dw(r, -1))

    def test_daily_pas_aligne_bloque_toujours(self):
        r = dict(self.base, dirs=[-1] * 10 + [1])
        self.assertTrue(ab.bloque_dw(r, -1))


class StrategieMecheTest(unittest.TestCase):
    def _r(self, hs, ls):
        b5 = [{"h": h, "l": l, "o": l, "c": l, "t": i} for i, (h, l) in enumerate(zip(hs, ls))] + [{"h": 0, "l": 0, "o": 0, "c": 0, "t": 99}]
        return {"b5": b5, "atr5": 4.0}

    def test_short_sl_juste_au_dessus_de_la_meche_5m(self):
        r = self._r([4001, 4005, 4003, 3999], [3990, 3995, 3992, 3990])
        sl = ab.stop_meche_5m(r, -1, 3995)
        self.assertAlmostEqual(sl, 4005 + 1.6)            # mèche 4005 + 0,4 ATR5

    def test_long_sl_juste_sous_la_meche_5m(self):
        r = self._r([4010, 4012, 4011, 4013], [4000, 3996, 3999, 4002])
        self.assertAlmostEqual(ab.stop_meche_5m(r, 1, 4005), 3996 - 1.6)

    def test_niveaux_ordre_graphique(self):
        tr = {"d": -1, "e": 4000, "sl": 4012, "tp1": 3980, "tp2": 3950, "rr": 2.0, "n1": "projection", "n2": "projection"}
        bloc = ab.fmt_trade("GOLD", tr).split("PLAN D'EXÉCUTION")[1].split("⚖️")[0]
        noms = [l.split(" :")[0].split(" ", 1)[1] for l in bloc.splitlines() if " : " in l]
        self.assertEqual(noms, ["Stop Loss", "Entrée", "TP1", "TP2"])

    def test_resume_dit_l_unite(self):
        tr = {"d": -1, "e": 4000, "sl": 4006, "tp1": 3970, "tp2": 3950, "sl_ut": "5 min"}
        self.assertIn("vue 5 min", ab.resume_ordre(tr))
        self.assertIn("(mèche)", ab.resume_ordre(tr))


class CarteOrdreEtMecheTest(unittest.TestCase):
    def test_carte_signal_short_entry_then_risk_and_targets(self):
        tr = {"d": -1, "e": 71624, "sl": 71700, "tp1": 70489, "tp2": 69581, "sl_ut": "5 min"}
        with mock.patch.object(ab, "niveaux_rs", lambda r: (None, None)):
            txt = ab.carte_coach("BTC", {"macro_data": None}, {}, "signal", tr=tr)
        lignes = [l for l in txt.splitlines() if l.startswith(("📍", "🛑", "💰", "🏁"))]
        self.assertTrue(lignes[0].startswith("📍 Entrée"), lignes)
        self.assertTrue(lignes[1].startswith("🛑 SL"), lignes)
        self.assertTrue(lignes[2].startswith("💰 TP1"), lignes)
        self.assertTrue(lignes[3].startswith("🏁 TP2"), lignes)
        self.assertIn("mèche 5 min", lignes[1])
        self.assertIn("vue 5 min", lignes[0])

    def test_carte_signal_long_entry_then_risk_and_targets(self):
        tr = {"d": 1, "e": 100, "sl": 98, "tp1": 104, "tp2": 108}
        with mock.patch.object(ab, "niveaux_rs", lambda r: (None, None)):
            txt = ab.carte_coach("GOLD", {"macro_data": None}, {}, "signal", tr=tr)
        lignes = [l for l in txt.splitlines() if l.startswith(("📍", "🛑", "💰", "🏁"))]
        self.assertTrue(lignes[0].startswith("📍 Entrée"), lignes)
        self.assertTrue(lignes[1].startswith("🛑 SL"), lignes)
        self.assertTrue(lignes[2].startswith("💰 TP1"), lignes)
        self.assertTrue(lignes[3].startswith("🏁 TP2"), lignes)


class FeteEtManipTest(unittest.TestCase):
    def test_tp_se_fete(self):
        t = ab.carte_suivi("GOLD", "TP1 TOUCHÉ", ["💰 TP1 : 3985 ✅"], "Sécuriser", {})
        self.assertTrue(t.startswith("🎉🥳 GOLD - TP1 TOUCHÉ"))
        self.assertIn("🎊", t)

    def test_stop_ne_se_fete_pas(self):
        t = ab.carte_suivi("GOLD", "STOP TOUCHÉ", ["🛑 SL : 4000"], "Attendre", {})
        self.assertTrue(t.startswith("📍 GOLD - STOP TOUCHÉ"))

    def test_pre_manip_perimee_jamais_annoncee(self):
        b15 = [{"t": 1000 + 900 * i, "o": 100, "h": 101, "l": 99, "c": 100} for i in range(30)]
        r = {"b15": b15, "atr": 1.0, "m1": []}
        cle = {"pre_manip": {"t15": 1000, "d": 1}}            # bougie de plusieurs heures avant
        out = []
        ab.meche_suspecte(out, "BTC", r, cle)
        self.assertFalse(any("pas de manipulation" in x for x in out))
        self.assertNotIn("pre_manip", cle)



class EpinglesSansDoublon(unittest.TestCase):
    """Les règles ne sont jamais ré-épinglées si elles le sont déjà ; les anciennes versions sont migrées sans doublon."""
    def test_deja_epinglees(self):
        from unittest.mock import patch
        appels = []
        def tg(meth, **k):
            appels.append(meth)
            return {"ok": True, "result": {"pinned_message": {"text": ab.REGLES, "message_id": 5}}} if meth == "getChat" else {"ok": True, "result": {"message_id": 9}}
        etat = {}
        with patch.object(ab, "telegram", side_effect=tg):
            ab.epingler(etat, "42")
        self.assertEqual(appels, ["getChat"])
        self.assertIn("42", etat["epingles_v7"])

    def test_pas_encore_epinglees(self):
        from unittest.mock import patch
        appels = []
        def tg(meth, **k):
            appels.append(meth)
            if meth == "getChat":
                return {"ok": True, "result": {}}
            if meth == "sendMessage":
                return {"ok": True, "result": {"message_id": 9}}
            return {"ok": True, "result": True}
        etat = {}
        with patch.object(ab, "telegram", side_effect=tg):
            ab.epingler(etat, "42")
        self.assertEqual(appels, ["getChat", "sendMessage", "pinChatMessage"])
        self.assertIn("42", etat["epingles_v7"])

if __name__ == "__main__":
    unittest.main()


class CourseDesTP(unittest.TestCase):
    """TP2 → TP3 → … : le bot compte les TP touchés et remonte le SL au TP précédent ; fête à chaque TP."""
    def test_fete_pour_tout_tp(self):
        for n in (1, 2, 3, 4, 5):
            self.assertTrue(ab.carte_suivi("GOLD", f"TP{n} TOUCHÉ", ["x"], "S", {}).startswith("🎉🥳"))


class ReleveDuWorker(unittest.TestCase):
    """Un nouveau worker en file = l'ancien s'arrête lui-même et sauve sa mémoire (plus de doublons après redémarrage)."""
    def test_detecte_le_nouveau_worker(self):
        self.assertTrue(ab.releve_en_attente([{"id": 10, "status": "in_progress"}, {"id": 12, "status": "pending"}], 10))
        self.assertTrue(ab.releve_en_attente([{"id": 12, "status": "queued"}], 10))

    def test_ignore_un_run_en_cours_dont_le_job_signaux_est_skipped(self):
        self.assertFalse(ab.releve_en_attente([{"id": 12, "status": "in_progress", "worker_job_status": "skipped"}], 10))
        self.assertTrue(ab.releve_en_attente([{"id": 12, "status": "in_progress", "worker_job_status": "in_progress"}], 10))

    def test_l_ancien_travaille_tant_que_les_controles_du_nouveau_ne_sont_pas_reussis(self):
        """28 décembre : coupé de 11 h 35 à 11 h 39, une pré-alerte or est arrivée avec 5 min de retard."""
        nom = "validate / validate"
        for jobs, passe in (([], False), ([{"name": nom, "status": "in_progress"}], False), ([{"name": nom, "status": "queued"}], False),
                            ([{"name": nom, "status": "completed", "conclusion": "failure"}], False), ([{"name": nom, "status": "completed", "conclusion": "cancelled"}], False),
                            ([{"name": nom, "status": "completed", "conclusion": "success"}], True),
                            ([{"name": nom, "status": "completed", "conclusion": "success"}, {"name": "signaux", "status": "pending"}], True)):
            self.assertEqual(ab.releve_en_attente([{"id": 12, "status": "in_progress", "worker_job_status": ab.statut_job_signaux(jobs)}], 10), passe, jobs)

    def test_job_signaux_explicitement_skipped_ne_declenche_pas_la_releve(self):
        statut = ab.statut_job_signaux([
            {"name": "signaux", "status": "completed", "conclusion": "skipped"}
        ])
        self.assertEqual(statut, "skipped")
        self.assertFalse(ab.releve_en_attente([
            {"id": 12, "status": "in_progress", "worker_job_status": statut}
        ], 10))

    def test_job_signaux_queued_ou_running_declenche_la_releve(self):
        self.assertEqual(ab.statut_job_signaux([
            {"name": "signaux", "status": "queued"}
        ]), "queued")
        self.assertEqual(ab.statut_job_signaux([
            {"name": "signaux", "status": "in_progress"}
        ]), "in_progress")

    def test_ignore_les_anciens_et_les_termines(self):
        self.assertFalse(ab.releve_en_attente([{"id": 9, "status": "in_progress"}, {"id": 11, "status": "completed"}], 10))
        self.assertFalse(ab.releve_en_attente([], 10))


class EtalonTradingView(unittest.TestCase):
    """Même prix que le graphique : décalage mesuré sur le symbole TradingView, lissé, ignoré s'il est aberrant."""
    def setUp(self):
        for k in [k for k in ab._CACHE if isinstance(k, tuple) and k[0] in ("tv_prix", "tv_ecart")]:
            ab._CACHE.pop(k)

    def test_ecart_applique_et_lisse(self):
        with mock.patch.object(ab, "prix_tradingview", return_value=3880.0):
            self.assertAlmostEqual(ab.ecart_tradingview("XAUUSD", 3875.0), 5.0)
        with mock.patch.object(ab, "prix_tradingview", return_value=3881.0):
            self.assertAlmostEqual(ab.ecart_tradingview("XAUUSD", 3875.0), 0.7 * 5.0 + 0.3 * 6.0)
        b = ab.decaler([dict(t=1, o=1.0, h=2.0, l=0.5, c=1.5)], 5.0)[0]
        self.assertEqual((b["o"], b["h"], b["l"], b["c"]), (6.0, 7.0, 5.5, 6.5))

    def test_ecart_aberrant_ou_absent_ignore(self):
        with mock.patch.object(ab, "prix_tradingview", return_value=None):
            self.assertEqual(ab.ecart_tradingview("NAS100", 28000.0), 0.0)
        with mock.patch.object(ab, "prix_tradingview", return_value=30000.0):
            self.assertEqual(ab.ecart_tradingview("NAS100", 28000.0), 0.0)   # > 2 % : jamais appliqué
