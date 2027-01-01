"""Adel, 1er janvier 2027 : le scenario attendu et le commentaire en direct arrivent sur Telegram par le robot ACTUEL, sans regle nouvelle."""
import time
import unittest

import align_tableau_source as src

LU = ("M1 : retournement si 49454.25 casse, encore contre, RSI 84 TROP ACHETE · M3 : encore contre, RSI 70 · M5 : encore contre, RSI 66 · "
      "M15 : encore contre, RSI 66 · H1 : neutre, RSI 52 · H4 : encore contre, RSI 53")
NIV = ("Niveau a tester : 49400.01  (TopStep 49600) · Retest : 49312.90 - 49400.01, 50 % 49356.46 (ancienne resistance cassee) · "
       "Resistance a surveiller : 49607.40  (TopStep 49805) (ancien support casse) · Declencheur : cloture 1 min au-dessus de 49454.25  (TopStep 49655) · "
       "Il manque : · - retour du prix dans la zone · - cloture 1 min au-dessus de 49454.25")


def evt(event, texte, t, **k):
    p = {"source": "ALIGN_TABLEAU", "moteur": src.version_attendue(), "event": event, "tickerid": "CRYPTO:BTCUSD", "interval": "1",
         "bar_time": str(t - 60_000), "jour": 0, "h1": 0, "atr15": 100.0, "sens": "LONG", "texte": texte, **k}
    e, erreur = src.normaliser(p, t)
    assert erreur is None, erreur
    return e


class ScenarioTelegram(unittest.TestCase):
    def setUp(self):
        self.t = int(time.time() * 1000)

    def annonce(self, memoire, e, **k):
        return src.decider(memoire, e, self.t, **k)

    def test_scenario_puis_retest_de_la_meme_zone_sont_tous_deux_envoyes(self):
        m = {}
        prepare = evt("PREPARATION", f"📍 SCENARIO LONG EN PREPARATION — BTCUSD  49564.30  (TopStep 49765) · {NIV} · {LU} · ACTION : Attendre le retour. · Information : attends le message d'entree.",
                      self.t, zone_low=49312.90, zone_high=49400.01)
        self.assertEqual(self.annonce(m, prepare), (True, "ok"))
        src.valider_envoi(m, prepare, self.t)
        self.assertEqual(self.annonce(m, prepare), (False, "doublon"))
        retest = evt("PREPARATION", f"👆 RETEST EN COURS, LONG — BTCUSD  49390.00 · {NIV} · {LU} · Information : attends le message d'entree.", self.t + 60_000)
        self.assertEqual(self.annonce(m, retest), (True, "ok"))

    def test_le_message_garde_tous_les_niveaux_topstep_et_ne_dit_jamais_d_entrer(self):
        e = evt("PREPARATION", f"📍 SCENARIO LONG EN PREPARATION — BTCUSD  49564.30  (TopStep 49765) · {NIV} · {LU} · Information : attends le message d'entree.", self.t)
        m = src.rendu_telegram("\n".join(src.lignes_message(e)))
        for x in ("49400.01", "49600", "49356.46", "49607.40", "49805", "49454.25", "49655", "M15", "H4"):
            self.assertIn(x, m)
        self.assertTrue(m.split("\n")[0].startswith("<b>🟠 BTC · 📍 SCENARIO LONG"), m[:80])      # le titre reste visible, hors du volet
        self.assertNotIn("ENTRE TOUT DE SUITE", m)
        self.assertIn("attends le message d", m)

    def test_le_direct_est_envoye_pendant_une_position_et_jamais_sans_elle(self):
        e = evt("PROGRESSION", f"🎙 EN DIRECT — BTCUSD  ACHAT  49500.00  (TopStep 49700) · En gain de +45.00 pts depuis l'entree · {LU} · Le mouvement continue dans ton sens. · "
                               "Prochain objectif : TP 1  49700.00  (TopStep 49900) · Stop en place  49400.00  (TopStep 49600)", self.t, entry=49455.0, sl=49400.0)
        self.assertEqual(self.annonce({}, e), (False, "suivi_sans_position"))
        self.assertEqual(self.annonce({}, e, position={"annoncee": True, "sens": "LONG"}), (True, "ok"))
        m = src.rendu_telegram("\n".join(src.lignes_message(e)))
        for x in ("49500.00", "49700", "49900", "49600", "+45.00"):
            self.assertIn(x, m)


if __name__ == "__main__":
    unittest.main()
