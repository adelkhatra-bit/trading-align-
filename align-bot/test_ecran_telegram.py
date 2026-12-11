import unittest
from unittest import mock
import align_bot as ab


class EcranVersTelegram(unittest.TestCase):
    def r(self):
        b = [{"t": i, "o": 100, "h": 101 + i, "l": 99 - i, "c": 100} for i in range(10)]
        return {"m1": [{"c": 95.5}], "b15": b}

    def test_message_detaille_couleur_et_sans_plan(self):
        t = ab.texte_ecran("BTC", "pression", -1, 7, self.r(), {})
        self.assertIn("PRESSION VENDEUSE EN HAUSSE", t)
        self.assertIn("dans 7 min", t)
        self.assertIn("Dernier plus bas 15 min", t)
        self.assertIn("pas un signal d'entrée", t.lower())
        self.assertNotIn("Telegram", t)

    def test_publie_dans_la_chaine_une_fois(self):
        envois = []
        etat = {"canaux_marche": {"BTC": -5}}
        with mock.patch.object(ab, "ecran_lire", return_value=["EVT|BTC|manip|1|4", "EVT|BTC|manip|1|4", "n'importe quoi"]), \
             mock.patch.dict(ab.DERNIERS, {"BTC": self.r()}), \
             mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append((c, k["text"]))), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            ab._LIVE_DERNIER.pop("ecranBTCmanip1", None)
            ab.ecran_vers_telegram(etat)
        self.assertEqual(len(envois), 1)
        self.assertEqual(envois[0][0], -5)
        self.assertIn("🟢 REJET CONTRE LA TENDANCE", envois[0][1])
        self.assertIn("En savoir plus", envois[0][1])
        self.assertIn("Dernier plus haut", etat["ecran_detail"]["BTC"])


class GoldFermeSansMessageDirect(unittest.TestCase):
    def r(self):
        return {"m1": [{"c": 4200.0}], "b15": [{"t": i, "o": 100, "h": 101, "l": 99, "c": 100} for i in range(10)]}

    def _envois(self, ts, marche="GOLD"):
        envois = []
        with mock.patch.object(ab, "ecran_lire", return_value=[f"EVT|{marche}|pression|-1|7"]), \
             mock.patch.dict(ab.DERNIERS, {marche: self.r()}), \
             mock.patch.object(ab.time, "time", return_value=ts), \
             mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append(k["text"])), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            ab._LIVE_DERNIER.clear()
            ab.ecran_vers_telegram({"canaux_marche": {marche: -3}})
        return envois

    def test_samedi_matin_paris_gold_ferme_aucun_message(self):
        # Samedi 2026-12-05 07:17 Paris = 06:17 UTC : CME fermé
        self.assertEqual(self._envois(1796451420), [])

    def test_mardi_session_ouverte_gold_publie(self):
        # Mardi 2026-12-08 15:00 UTC = 09:00 Chicago : session CME ouverte
        self.assertEqual(len(self._envois(1796742000)), 1)


class RebondSurLigne(unittest.TestCase):
    def test_rebond_tp_rassure(self):
        r = {"m1": [{"c": 95.5}], "b15": [{"t": i, "o": 100, "h": 101, "l": 99, "c": 100} for i in range(10)]}
        t = ab.texte_ecran("BTC", "rebond", 1, 0, r, {}, "TP1")
        self.assertIn("LE PRIX TOUCHE l'objectif 1", t)
        self.assertIn("Un retour du prix après le premier objectif est fréquent", t)
        self.assertIsNone(ab.texte_ecran("BTC", "rebond", 1, 0, r, {}, "XYZ"))


if __name__ == "__main__":
    unittest.main()


class RisqueFrEn(unittest.TestCase):
    def test_signal_scalp_garde_un_avertissement_court_et_bilingue(self):
        message = (
            "🔴 GOLD - SHORT\\n"
            "🎯 ENTRÉE INDICATIVE : 3 677,74\\n"
            "🛑 STOP-LOSS : 3 684,20\\n"
            "💰 TP1 : 3 665,00 • TP2 : 3 658,00\\n"
            "✅ SIGNAL SCALP CONFIRMÉ • RETEST M1 • M3/M5 ALIGNÉES"
        )
        text = ab.avec_risque(message)
        self.assertIn("Risque de perte", text)
        self.assertIn("pas un conseil financier", text)
        self.assertIn("Risk of loss", text)
        self.assertIn("not financial advice", text)
        self.assertNotIn("Fais tes propres recherches", text)
        self.assertNotIn("Do your own research", text)
        self.assertEqual(ab.avec_risque(text), text)

    def test_message_trading_rappelle_le_risque(self):
        t = ab.avec_risque("🔴 SHORT BTC\nSL au-dessus")
        self.assertIn("pas un conseil en investissement", t); self.assertIn("DYOR", t)
        self.assertIn("not financial advice", t)
        self.assertEqual(ab.avec_risque(t), t)                 # jamais deux fois

    def test_message_neutre_inchange(self):
        self.assertEqual(ab.avec_risque("⬇️ Tes boutons sont là 👇"), "⬇️ Tes boutons sont là 👇")


class UneAnnonceParQuart(unittest.TestCase):
    def test_pression_une_seule_fois_par_quart_d_heure(self):
        envois = []
        r = {"m1": [{"c": 95.5}], "b15": [{"t": i, "o": 100, "h": 101, "l": 99, "c": 100} for i in range(10)]}
        with mock.patch.object(ab, "ecran_lire", return_value=["EVT|BTC|pression|-1|9", "EVT|BTC|pression|-1|7"]), \
             mock.patch.dict(ab.DERNIERS, {"BTC": r}), mock.patch.object(ab.time, "time", return_value=900 * 5000 + 10), \
             mock.patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append(k["text"])), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            ab.ecran_vers_telegram({"canaux_marche": {"BTC": -5}})
        self.assertEqual(len(envois), 1)

    def test_respire_rassure(self):
        r = {"m1": [{"c": 95.5}], "b15": [{"t": i, "o": 100, "h": 101, "l": 99, "c": 100} for i in range(10)]}
        t = ab.texte_ecran("BTC", "respire", -1, 0, r, {})
        self.assertIn("le marché ralentit", t)
        self.assertIn("La clôture de 15 minutes n'a pas confirmé le mouvement", t)


class Feinte(unittest.TestCase):
    def test_feinte_explique_le_piege(self):
        r = {"m1": [{"c": 95.5}], "b15": [{"t": i, "o": 100, "h": 101, "l": 99, "c": 100} for i in range(10)]}
        t = ab.texte_ecran("BTC", "feinte", -1, 6, r, {})
        self.assertIn("MOUVEMENT OPPOSÉ À LA TENDANCE", t)
        self.assertIn("Ne poursuis pas le rebond", t)
        self.assertIn("repli temporaire", t)
        self.assertIn("dans 6 min", t)
