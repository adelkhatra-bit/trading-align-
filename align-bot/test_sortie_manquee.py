"""Nuit du 1er au 2 janvier 2027 : LONG BTC de 22 h 36, SL franchi à 23 h 42, sortie jamais envoyée car son alerte avait été remplacée à 23 h 17."""
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_agenda as ag
import align_bot as ab
import align_stats
import align_tableau_source as src

OUVERT, DERNIER, NUIT = 1798839360000, 1798841700, 1798847400      # 22 h 36, 23 h 15 (dernier commentaire), 0 h 50


def position(**k):
    return dict({"sens": "LONG", "entry": 47997.76, "sl": 47267.70, "stop": 47267.70, "tp1": 48776.87, "tp2": 48991.27, "tp3": 49193.25, "tp": 0, "tp_total": 3,
                 "annoncee": True, "suiveur": False, "barre": OUVERT, "maj": DERNIER, "contre": False, "position": str(OUVERT), "tickerid": "CRYPTO:BTCUSD",
                 "moteur": "M1-20261228-64", "scenario": None}, **k)


def evt(prix, barre, nom="PREPARATION"):
    return {"id": f"BTC|{nom}|{barre}", "marche": "BTC", "evenement": nom, "recu_ms": barre + 60000, "texte": f"👆 ZONE TOUCHEE, RETEST LONG — BTCUSD  {prix}  (TopStep 1)"}


class SortieManquee(unittest.TestCase):
    def deduire(self, pos, evts=(), now=NUIT):
        return ag.sortie_manquee({"BTC": {"pos": pos}}, "BTC", list(evts), now)

    def test_le_trade_du_1er_janvier(self):
        e = self.deduire(position())
        self.assertIn("Sortie  47267.70", e["texte"])
        self.assertIn("-730.06 pts", e["texte"])
        self.assertIn("SL touché à 23:42", e["texte"])

    def test_regle_generale_cloture_au_dela_du_sl_et_alerte_muette(self):
        p = position(entry=48000.0, sl=47950.0, stop=47950.0)
        b = (DERNIER + 1500) * 1000
        self.assertIn("-50.00 pts", self.deduire(p, [evt("47940.00", b)])["texte"])
        self.assertIsNone(self.deduire(p, [evt("47951.00", b)]))                                  # SL pas franchi
        self.assertIsNone(self.deduire(p, [evt("47940.00", b)], now=DERNIER + 600))               # l'alerte parle encore
        self.assertIsNone(self.deduire(dict(p, annoncee=False), [evt("47940.00", b)]))            # jamais annoncée : rien à corriger
        self.assertIsNone(self.deduire(p, [evt("47940.00", b), evt("1", b, "PLAN_EFFACE")]))      # la vraie sortie prime
        s = position(sens="SHORT", entry=48000.0, sl=48050.0, stop=48050.0)
        self.assertIsNotNone(self.deduire(s, [evt("48060.00", b)]))
        self.assertIsNone(self.deduire(s, [evt("47900.00", b)]))

    def test_annoncee_une_seule_fois_comptee_en_perte_et_position_fermee(self):
        stats = align_stats.nouveau()
        stats["ouvertes"]["BTC"] = {"m": "BTC", "sens": "LONG", "entry": 47997.76, "tp": 0, "tp1": 48776.87, "tp2": 48991.27, "tp3": 49193.25, "tp_total": 3, "sl": 47267.70,
                                    "stop": 47267.70, "position": str(OUVERT), "tickerid": "CRYPTO:BTCUSD", "moteur": "M1-20261228-64", "suiveur": False, "t": OUVERT // 1000}
        etat = {"proprio": ["1"], "agenda_positions": {"BTC": {"pos": position()}}, "stats_tableau": stats, "canaux_marche": {"BTC": "-100"}}
        envois = []
        with mock.patch.object(ab, "TABLEAU_TELEGRAM_ACTIF", True), mock.patch.object(ab, "_telegram_envoyer_tableau",
                               side_effect=lambda e, c, t, m, s=None: envois.append((c, t)) or {"ok": True}):
            for k in range(3):
                ab.diffuser_tableau(etat, now=NUIT + 60 * k, lecteur=lambda m: [])
        self.assertEqual([c for c, _ in envois].count("1"), 1)
        self.assertEqual([c for c, _ in envois].count("-100"), 1)
        print(envois[-1][1])
        self.assertIn("SL INITIAL TOUCHÉ", envois[0][1])
        self.assertIsNone(etat["agenda_positions"]["BTC"]["pos"])
        self.assertNotIn("BTC", stats["ouvertes"])
        self.assertEqual((stats["fermees"][-1]["sortie"], stats["fermees"][-1]["motif"]), (47267.70, "stop"))


class RemiseTopstep(unittest.TestCase):
    def test_jamais_une_remise_perimee(self):
        self.assertEqual(ab.topstep_remise(ab.TOPSTEP_PROMO_FIN - 1), 50)
        self.assertEqual(ab.topstep_remise(ab.TOPSTEP_PROMO_FIN + 1), 15)
        for t, x in ((ab.TOPSTEP_PROMO_FIN - 9, "50 %"), (ab.TOPSTEP_PROMO_FIN + 9, "15 %")):
            with mock.patch.object(ab.time, "time", return_value=t):
                for m in (ab.texte_compte_finance(), ab.texte_compte_finance_court(), ab.markup_compte_finance(), ab.bouton_compte_finance()):
                    self.assertIn(x, m)
                    self.assertNotIn("15 %" if x == "50 %" else "50 %", m)
                self.assertNotRegex(ab.traduire(ab.texte_compte_finance_court()), r"(?i)\b(?:gagnes|jusqu|évaluation|réservé)\b")


if __name__ == "__main__":
    unittest.main()
