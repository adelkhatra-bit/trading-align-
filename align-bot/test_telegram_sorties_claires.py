"""Adel, 31 decembre : une sortie en gain s'annonce en gain, avec le nombre de TP touches. 2 janvier, 0 h 08 : mise en page verrouillee, textes en service gardes."""
import unittest

import align_tableau_source as src


def message(ticker, prix, suiveur, tp, ecart):
    evt, err = src.normaliser({"source": "ALIGN_TABLEAU", "moteur": src.version_attendue(), "tickerid": ticker, "sens": "SHORT",
                               "bar_time": "1798700000000", "scenario": "S-1", "event": "PLAN_EFFACE", "entry": 3572.86, "sl": 3581.1,
                               "tp_atteints": tp, "tp_total": 3, "stop_est_suiveur": suiveur, **({"stop_suiveur": prix} if suiveur else {}),
                               "texte": f"🛑 STOP TOUCHE, SORS — X  VENTE\nSortie  {prix}\nEcart avec l'entree  {ecart:+.2f} pts"}, 1798700000000)
    assert err is None, err
    return src.rendu_telegram("\n".join(src.lignes_message(evt)))


class Sorties(unittest.TestCase):
    def test_gain_annonce_en_gain(self):
        for ticker in ("FOREXCOM:XAUUSD", "CRYPTO:BTCUSD"):
            for tp in (0, 1, 2):
                m = message(ticker, 3565.03, True, tp, 7.83)
                self.assertIn("GAIN SÉCURISÉ", m)
                self.assertNotIn("SL INITIAL", m.split("<blockquote")[0])
                visible = m.split("<blockquote")[0]
                self.assertIn(f"TP atteints avant le SL : {tp}/3", m)
                self.assertIn("✅ Gain : +7.83 pts", visible)

    def test_vrai_sl_reste_un_sl(self):
        m = message("FOREXCOM:XAUUSD", 3581.1, False, 0, -8.24)
        self.assertIn("SL INITIAL TOUCHÉ", m)
        self.assertIn("❌ Perte : -8.24 pts", m)


if __name__ == "__main__":
    unittest.main()
