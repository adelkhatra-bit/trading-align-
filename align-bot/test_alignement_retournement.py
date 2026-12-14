"""Retournement / préalerte : Telegram dit clairement le sens, l'alignement des clôtures M1/M3/M5/M15 et un RSI extrême.

Demande d'Adel : « est-ce que ça va monter ? est-ce qu'on peut rentrer ? » et « il est à 92 %, flèche vers le haut :
est-ce que ça veut dire que ça va se retourner ? Telegram doit le dire ». Lecture seule des directions/RSI déjà publiés
(mêmes seuils que le tableau de bord de l'indicateur : RSI >= 70 / <= 30). Aucune entrée, aucun niveau inventé.
"""
import unittest

import align_bot as ab


class PhraseAlignement(unittest.TestCase):
    def test_trois_sur_quatre_et_ce_qui_manque(self):
        self.assertEqual(ab.phrase_alignement("BAISSIER", -1, -1, 0, -1), "3/4 alignées, manque M5")
        self.assertEqual(ab.phrase_alignement("BAISSIER", -1, -1, 0, -1, anglais=True), "3/4 aligned, missing M5")

    def test_quatre_sur_quatre(self):
        self.assertIn("4/4 alignées", ab.phrase_alignement("HAUSSIER", 1, 1, 1, 1))
        self.assertIn("4/4 aligned", ab.phrase_alignement("LONG", 1, 1, 1, 1, anglais=True))

    def test_les_clotures_contraires_ou_absentes_manquent(self):
        self.assertEqual(ab.phrase_alignement("SHORT", 1, -1, None, -1), "2/4 alignées, manque M1, M5")
        self.assertEqual(ab.phrase_alignement("LONG", -1, -1, -1, -1), "0/4 alignées, manque M1, M3, M5, M15")

    def test_sens_non_net_pas_de_phrase(self):
        for d in ("INDECIS", "", None, "NEUTRE"):
            self.assertEqual(ab.phrase_alignement(d, 1, 1, 1, 1), "")


class PhraseRsiExtreme(unittest.TestCase):
    def test_surachete_comme_le_tableau(self):
        self.assertEqual(ab.phrase_rsi_extreme((("M1", 50), ("M5", 92.4))), "⚠️ M5 92 suracheté : repli possible, pas confirmé")
        self.assertIn("overbought: pullback possible, not confirmed", ab.phrase_rsi_extreme((("M5", 92),), True))

    def test_survendu(self):
        self.assertEqual(ab.phrase_rsi_extreme((("M3", 24.0),)), "⚠️ M3 24 survendu : rebond possible, pas confirmé")
        self.assertIn("oversold: bounce possible, not confirmed", ab.phrase_rsi_extreme((("M3", 24),), True))

    def test_seuils_exacts_70_et_30(self):
        self.assertTrue(ab.phrase_rsi_extreme((("M5", 70),)))
        self.assertEqual(ab.phrase_rsi_extreme((("M5", 69.9),)), "")
        self.assertTrue(ab.phrase_rsi_extreme((("M5", 30),)))
        self.assertEqual(ab.phrase_rsi_extreme((("M5", 30.1),)), "")

    def test_donnees_invalides_ignorees(self):
        for v in (None, "x", float("nan"), float("inf"), -5, 150):
            self.assertEqual(ab.phrase_rsi_extreme((("M5", v),)), "", v)

    def test_plusieurs_ut(self):
        self.assertIn("M1 91, M5 88", ab.phrase_rsi_extreme((("M1", 91), ("M3", 55), ("M5", 88))))


def _evt(**extra):
    base = {"market": "GOLD", "state": "REVERSAL_WATCH", "price": 4210.5, "feed_source": "TradingView",
            "indicator_direction": "BAISSIER", "anticipation": "BAISSIER", "m15_direction": -1, "m1_direction": -1,
            "m3_direction": -1, "m5_direction": 0, "rsi_1m": 60.0, "rsi_3m": 63.0, "rsi_5m": 92.0, "rsi_15m": 66.0,
            "plan": None, "indicator_reason": "Lecture anticipée des clôtures MTF."}
    base.update(extra)
    return base


def _msg(**extra):
    item = ab._evenement_fast_vers_telegram({}, _evt(**extra))
    return item[1], item[2]


class MessageRetournement(unittest.TestCase):
    def test_ligne_voyant_dit_alignement_et_rsi_extreme(self):
        fr, en = _msg()
        voyant = next(x for x in fr if x.startswith("🧭"))
        self.assertIn("3/4 alignées, manque M5", voyant)
        self.assertIn("⚠️ M5 92 suracheté : repli possible, pas confirmé", voyant)
        voyant_en = next(x for x in en if x.startswith("🧭"))
        self.assertIn("3/4 aligned, missing M5", voyant_en)
        self.assertIn("M5 92 overbought: pullback possible, not confirmed", voyant_en)

    def test_visible_dans_les_quatre_premieres_lignes(self):
        fr, en = _msg()
        self.assertTrue(any(x.startswith("🧭") for x in fr[:4]))
        self.assertTrue(any(x.startswith("🧭") for x in en[:4]))

    def test_rsi_normal_pas_d_avertissement(self):
        fr, en = _msg(rsi_5m=55.0)
        self.assertFalse(any("⚠️" in x for x in fr))
        self.assertFalse(any("⚠️" in x for x in en))

    def test_ligne_rsi_inchangee(self):
        fr, _ = _msg()
        rsi = next(x for x in fr if x.startswith("📊"))
        self.assertIn("RSI M1/M3/M5/M15 : 60.0/63.0/92.0/66.0", rsi)
        self.assertNotIn("suracheté", rsi)   # l'avertissement est dans la ligne visible « Voyant », pas dans la ligne RSI coupée

    def test_prealerte_confluence_meme_alignement(self):
        fr, en = _msg(state="INDICATOR_WATCH", indicator_direction="HAUSSIER", m1_direction=1, m3_direction=1, m5_direction=1,
                      m15_direction=-1, rsi_5m=50.0)
        voyant = next(x for x in fr if x.startswith("🧭"))
        self.assertIn("3/4 alignées, manque M15", voyant)
        self.assertIn("3/4 aligned, missing M15", next(x for x in en if x.startswith("🧭")))

    def test_aucun_niveau_ni_entree_ajoutee(self):
        fr, en = _msg()
        for ligne in fr + en:
            for mot in ("Entry :", "SL :", "TP1", "Stop :"):
                self.assertNotIn(mot, ligne)


class SavoirPlusRetournement(unittest.TestCase):
    def _detail(self, **extra):
        etat = {}
        ab._fast_store_detail(etat, "GOLD", "REVERSAL_WATCH", _evt(**extra))
        return etat["fast_detail"]["GOLD"], etat["fast_detail_en"]["GOLD"]

    def test_alignement_et_rsi_expliques(self):
        fr, en = self._detail()
        self.assertIn("Alignement dans le sens BAISSIER : 3/4 alignées, manque M5", fr)
        self.assertIn("pas un retournement confirmé", fr)
        self.assertIn("Alignment toward BAISSIER: 3/4 aligned, missing M5", en)
        self.assertIn("not a confirmed reversal", en)

    def test_rien_si_rsi_normal(self):
        fr, en = self._detail(rsi_5m=50.0)
        self.assertNotIn("pas un retournement confirmé", fr)
        self.assertNotIn("not a confirmed reversal", en)


class TitreRetournement(unittest.TestCase):
    def test_sens_et_pas_d_entree(self):
        self.assertEqual(ab.titre_notification("🔄 ALIGN FAST — GOLD RETOURNEMENT EN FORMATION • BAISSIER"),
                         "🔄 RETOURNEMENT ↓\nGOLD · peut baisser, pas d'entrée — attends la clôture")
        self.assertEqual(ab.titre_notification("🔄 ALIGN FAST — BTC RETOURNEMENT EN FORMATION • HAUSSIER"),
                         "🔄 RETOURNEMENT ↑\nBTC · peut monter, pas d'entrée — attends la clôture")

    def test_anglais(self):
        self.assertEqual(ab.titre_notification("🔄 ALIGN FAST — GOLD REVERSAL FORMING • BAISSIER", anglais=True),
                         "🔄 REVERSAL ↓\nGOLD · may fall, no entry — wait for the close")


if __name__ == "__main__":
    unittest.main()
