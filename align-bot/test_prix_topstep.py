"""Prix Topstep (demande d'Adel 15/11) : l'utilisateur qui trade sur Topstep reçoit les niveaux au vrai prix du contrat."""
import os, sys, unittest, unittest.mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab
import topstep_trade as ts

TR = {"d": 1, "e": 20000.0, "sl": 19950.0, "tp1": 20100.0, "tp2": 20200.0}


class TestNiveaux(unittest.TestCase):
    def test_decalage_et_tick(self):
        n = ts.niveaux_futures("GOLD", 4000.0, {"e": 4000.0, "sl": 3950.0}, 4123.4)
        self.assertEqual(n, {"e": 4123.4, "sl": 4073.4})          # tick MGC = 0,10
        self.assertEqual(ts.niveaux_futures("BTC", 64000, {"e": 64000}, 64212)["e"], 64210.0)  # tick MBT = 5

    def test_sans_prix_rien(self):
        self.assertIsNone(ts.niveaux_futures("GOLD", 4000, {"e": 4000}, None))

    def test_arrondi_gold_et_btc_sur_le_pas_du_contrat(self):
        gold = ts.niveaux_futures("GOLD", 3601.16, {"e": 3601.16, "sl": 3598.04, "tp1": 3605.06}, 3614.76)
        self.assertEqual(gold, {"e": 3614.8, "sl": 3611.6, "tp1": 3618.7})
        btc = ts.niveaux_futures("BTC", 64000.0, {"e": 64000.0, "sl": 63980.0, "tp1": 64025.0}, 64212.0)
        self.assertEqual(btc, {"e": 64210.0, "sl": 64190.0, "tp1": 64235.0})

    def test_pine_uses_one_tick_conversion_for_all_topstep_levels(self):
        pine_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_TABLEAU.pine")
        with open(pine_path, encoding="utf-8") as f:
            pine = f.read()
        self.assertIn('f_arrondiTop(float v) => estBtc ? math.round(v / 5.0) * 5.0 : math.round(v / 0.1) * 0.1', pine)
        self.assertIn('str.tostring(f_arrondiTop(v + ecartTop)', pine)
        self.assertIn('f_topNum(float v) => na(v) or not aTop ? na : f_arrondiTop(v + ecartTop)', pine)
        self.assertIn('estBtc ? "CME:MBT1!" : "COMEX_MINI:MGC1!"', pine)
        self.assertNotIn('"COMEX:GC1!"', pine)
        self.assertIn("math.abs(ecartMesure - ecartRegle) > 8 ? na : ecartMesure", pine)
        self.assertNotIn("math.abs(ecartMesure - ecartRegle) > 8 ? ecartRegle", pine)
        self.assertIn('str.tostring(f_arrondiTop(v + monEntree - aEnt)', pine)

    def test_texte_gold(self):
        gold = {"d": 1, "e": 4000.0, "sl": 3995.0, "tp1": 4100.0, "tp2": 4200.0}
        t = ab.texte_prix_topstep("GOLD", gold, 4000.0, 4120.0)
        self.assertIn("PRIX TOPSTEP", t); self.assertIn("MGC", t)
        self.assertIn("4120", t); self.assertIn("4115", t); self.assertIn("4220", t)
        self.assertIn("DYOR", t)
        self.assertIn("Risque 1 micro-contrat ≈ 50 $", t)
        self.assertNotIn("trop large", t)

    def test_nasdaq_pricing_disabled(self):
        self.assertIsNone(ts.niveaux_futures("NASDAQ", 20000.0, {"e": 20000.0}, 20120.0))
        self.assertEqual(ts.risque_dollars("NASDAQ", 20000.0, 19950.0), 0.0)


class TestEnvoi(unittest.TestCase):
    def test_topstep_prices_are_not_fetched_or_sent_while_platforms_are_paused(self):
        etat = {"plateforme": {"111": "topstep", "222": "tv"}, "auto": {"GOLD": ["111"]}}
        with unittest.mock.patch.object(ab, "_envoi_sur") as send, \
             unittest.mock.patch.object(ts, "prix_futures") as futures:
            self.assertEqual(ab.prix_topstep_inscrits(etat, "GOLD", {"d": 1, "e": 4000.0, "sl": 3995.0, "tp1": 4100.0, "tp2": 4200.0}, 4000.0), 0)
        send.assert_not_called()
        futures.assert_not_called()

    def test_historical_platform_choice_is_preserved_but_ignored(self):
        etat = {"plateforme": {"111": "topstep"}}
        with unittest.mock.patch.object(ab, "_envoi_sur") as send:
            ab.regler_plateforme(etat, 111, "tv")
        self.assertEqual(etat["plateforme"]["111"], "topstep")
        self.assertEqual(ab.plateforme(etat, "111"), "tv")
        self.assertEqual(ab.bouton_plateforme(etat, 111)["callback_data"], "plateforme:menu")
        self.assertIn("EN PAUSE", ab.bouton_plateforme(etat, 111)["text"])
        send.assert_called_once()
        self.assertIn("désactivées", send.call_args.kwargs["text"])

    def test_all_platform_choices_receive_no_topstep_prices(self):
        etat = {"plateforme": {"111": "deux", "222": "tv", "333": "topstep"}, "auto": {"GOLD": ["111", "333"]}}
        with unittest.mock.patch.object(ab, "_envoi_sur") as send, \
             unittest.mock.patch.object(ts, "prix_futures") as futures:
            self.assertEqual(ab.prix_topstep_inscrits(etat, "GOLD", {"d": 1, "e": 4000.0, "sl": 3995.0, "tp1": 4100.0, "tp2": 4200.0}, 4000.0), 0)
        send.assert_not_called()
        futures.assert_not_called()

    def test_platform_menu_is_paused_without_selectable_broker_buttons(self):
        seen = []
        with unittest.mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: seen.append(kw)):
            ab.regler_plateforme({}, 1, "menu")
        self.assertEqual(len(seen), 1)
        self.assertIn("désactivées", seen[0]["text"])
        self.assertNotIn("reply_markup", seen[0])

    def test_platform_callback_acknowledges_pause_without_saying_saved(self):
        etat = {}
        update = {
            "update_id": 1,
            "callback_query": {
                "id": "callback-1",
                "data": "plateforme:topstep",
                "from": {"id": 7, "first_name": "Test"},
                "message": {"message_id": 10, "chat": {"id": 7, "type": "private"}},
            },
        }
        replies, sent = [], []
        with unittest.mock.patch.object(ab, "PLATEFORMES_EXTERNES_ACTIVES", False), \
             unittest.mock.patch.object(ab, "telegram", side_effect=lambda method, **kw: replies.append((method, kw)) or {"ok": True}), \
             unittest.mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: sent.append((cid, kw))):
            ab.traiter(etat, set(), [update])
        acknowledgements = [kw for method, kw in replies if method == "answerCallbackQuery"]
        self.assertEqual(acknowledgements[0]["text"], "⏸ Plateformes externes en pause")
        self.assertIn("désactivées", sent[0][1]["text"])


if __name__ == "__main__":
    unittest.main()
