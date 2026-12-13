"""Coach en direct : après un TP touché, le TP suivant vient du plan Pine M15 (jamais d'un calcul local) en bridge obligatoire."""
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_bot as ab


def plan(direction=1, tp1=118.0, tp2=125.0, **extra):
    base = {"available": True, "confirmed": True, "direction": direction, "tp1": tp1, "tp2": tp2,
            "entry": 100.0, "sl": 95.0}
    base.update(extra)
    return base


class ExtensionTpPineTests(unittest.TestCase):
    def _ext(self, p, d=1, e=100.0, t2=110.0):
        with mock.patch.object(ab, "plan_indicateur", return_value=p):
            return ab.extension_tp_pine({}, d, e, t2)

    def test_long_prend_le_niveau_pine_le_plus_proche_au_dela_du_tp_touche(self):
        self.assertEqual(self._ext(plan(tp1=118.0, tp2=125.0)), 118.0)

    def test_niveau_trop_proche_ignore_marge_25_pour_cent(self):
        # marge = 0,25 × |110 − 100| = 2,5 : 111 est du bruit, 125 convient
        self.assertEqual(self._ext(plan(tp1=111.0, tp2=125.0)), 125.0)
        self.assertIsNone(self._ext(plan(tp1=111.0, tp2=112.0)))

    def test_short_symetrique(self):
        self.assertEqual(self._ext(plan(direction=-1, tp1=82.0, tp2=75.0), d=-1, e=100.0, t2=90.0), 82.0)
        self.assertEqual(self._ext(plan(direction=-1, tp1=89.0, tp2=75.0), d=-1, e=100.0, t2=90.0), 75.0)

    def test_fail_closed(self):
        cas = {
            "plan indisponible": {"available": False},
            "plan non confirme": plan(confirmed=False),
            "sens oppose": plan(direction=-1),
            "niveaux absents": plan(tp1=None, tp2=None),
            "niveaux NaN": plan(tp1=float("nan"), tp2="abc"),
            "niveaux derriere": plan(tp1=105.0, tp2=108.0),
        }
        for nom, p in cas.items():
            with self.subTest(nom):
                self.assertIsNone(self._ext(p))
        self.assertIsNone(self._ext(None))
        self.assertIsNone(self._ext("nimporte quoi"))
        with mock.patch.object(ab, "plan_indicateur", side_effect=RuntimeError("boom")):
            self.assertIsNone(ab.extension_tp_pine({}, 1, 100.0, 110.0))


class CoachAgentTests(unittest.TestCase):
    def _trade(self, **extra):
        now = int(time.time())
        tr = {"d": 1, "e": 100.0, "sl": 100.0, "tp1": 105.0, "tp2": 110.0, "statut": "tp1", "n_tp": 2,
              "cree": now - 3600, "encore": 0, "be_dit": True, "qui": {}}
        tr.update(extra)
        return tr

    def _lance(self, tr, tv=True, p_plan=None, prix=110.4):
        now = int(time.time())
        r = {"t": now, "require_tv_bridge": tv, "atr": 2.0, "m1": [], "b15": [{"t": now - 900, "c": 109.0}],
             "grosses": [], "dirs": [1] * 11, "r15": 55.0, "niveaux": [], "posD": 0.5, "posW": 0.5, "confirme": 1}
        cle = {"trade": tr}
        tv_prix = {"price": prix, "bar_fresh": True, "bar_high": prix + 0.2, "bar_low": prix - 1.0}
        with mock.patch.object(ab, "prix_tradingview_actif", return_value=tv_prix), \
             mock.patch.object(ab, "plan_indicateur", return_value=p_plan), \
             mock.patch.object(ab, "mode_sans_signal", return_value=False), \
             mock.patch.object(ab, "alerte_retournement", return_value=None), \
             mock.patch.object(ab, "frole_tp", return_value=None), \
             mock.patch.object(ab, "approche_tp", return_value=None), \
             mock.patch.object(ab, "coupe_et_reprends", return_value=None), \
             mock.patch.object(ab, "carte_suivi", side_effect=lambda m, titre, lignes, action, *a, **k:
                               "\n".join([titre] + list(lignes) + ["ACTION: " + action])):
            out = ab.agent("BTC", r, cle, "")
        return "\n".join(str(x) for x in out), cle

    def test_tp2_touche_pine_donne_le_tp_suivant_et_le_sl_remonte(self):
        tr = self._trade()
        texte, cle = self._lance(tr, p_plan=plan(tp1=118.0, tp2=125.0))
        self.assertIn("TP2 TOUCHÉ", texte)
        self.assertNotIn("OBJECTIF FINAL", texte)
        self.assertIn(f"TP3 : {ab.px(118.0)}", texte)
        self.assertIn(f"Nouveau SL : {ab.px(105.0)} (au TP1)", texte)        # SL au TP précédent : plus de risque
        self.assertIn("plan Pine M15 (rien d'inventé)", texte)
        self.assertIn("ACTION: Déplace ton SL et ton TP", texte)
        t = cle["trade"]
        self.assertEqual((t["tp2"], t["n_tp"], t["sl"], t["tp_prec"], t["etendu"]), (118.0, 3, 105.0, 110.0, True))

    def test_sans_plan_pine_le_coach_conclut_comme_avant(self):
        for p in (None, {"available": False}, plan(confirmed=False), plan(direction=-1), plan(tp1=111.0, tp2=111.5)):
            with self.subTest(p):
                tr = self._trade()
                texte, cle = self._lance(tr, p_plan=p)
                self.assertIn("OBJECTIF FINAL ATTEINT", texte)
                self.assertNotIn("plan Pine", texte)
                self.assertNotIn("trade", cle)               # trade terminé, rien d'inventé

    def test_jamais_plus_de_cinq_tp(self):
        tr = self._trade(n_tp=5)
        texte, cle = self._lance(tr, p_plan=plan())
        self.assertIn("OBJECTIF FINAL ATTEINT", texte)

    def test_tp_pas_touche_rien_ne_bouge(self):
        tr = self._trade()
        texte, cle = self._lance(tr, p_plan=plan(), prix=107.0)
        self.assertNotIn("TP2 TOUCHÉ", texte)
        t = cle["trade"]
        self.assertEqual((t["tp2"], t["n_tp"], t["sl"]), (110.0, 2, 100.0))

    def test_short_symetrique(self):
        tr = self._trade(d=-1, e=100.0, sl=100.0, tp1=95.0, tp2=90.0)
        texte, cle = self._lance(tr, p_plan=plan(direction=-1, tp1=82.0, tp2=75.0), prix=89.6)
        self.assertIn("TP2 TOUCHÉ", texte)
        self.assertIn(f"TP3 : {ab.px(82.0)}", texte)
        self.assertIn(f"Nouveau SL : {ab.px(95.0)} (au TP1)", texte)
        self.assertEqual((cle["trade"]["tp2"], cle["trade"]["sl"]), (82.0, 95.0))

    def test_hors_bridge_le_comportement_local_est_inchange(self):
        tr = self._trade()
        r_extra = {"grosses": [(120.0, "1h")]}
        now = int(time.time())
        r = {"t": now, "require_tv_bridge": False, "atr": 2.0, "m1": [{"t": now, "o": 109.0, "h": 110.5, "l": 109.0, "c": 110.2}],
             "r5": [50.0, 50.0], "b15": [{"t": now - 900, "c": 109.0}], "grosses": r_extra["grosses"], "dirs": [1] * 11,
             "r15": 55.0, "niveaux": [], "posD": 0.5, "posW": 0.5, "confirme": 1}
        cle = {"trade": tr}
        with mock.patch.object(ab, "plan_indicateur", side_effect=AssertionError("Pine ne décide pas hors bridge")), \
             mock.patch.object(ab, "mode_sans_signal", return_value=False), \
             mock.patch.object(ab, "manipulation"), mock.patch.object(ab, "meche_suspecte"), \
             mock.patch.object(ab, "niveaux_cles"), mock.patch.object(ab, "resistance_fvg"), \
             mock.patch.object(ab, "suivre_apres_sl"), mock.patch.object(ab, "radar_climax"), \
             mock.patch.object(ab, "retournement_marche"), mock.patch.object(ab, "alerte_retournement", return_value=None), \
             mock.patch.object(ab, "frole_tp", return_value=None), mock.patch.object(ab, "approche_tp", return_value=None), \
             mock.patch.object(ab, "coupe_et_reprends", return_value=None), \
             mock.patch.object(ab, "carte_suivi", side_effect=lambda m, titre, lignes, action, *a, **k:
                               "\n".join([titre] + list(lignes) + ["ACTION: " + action])):
            out = "\n".join(str(x) for x in ab.agent("BTC", r, cle, ""))
        self.assertIn("TP2 TOUCHÉ", out)
        self.assertIn(f"TP3 : {ab.px(120.0)}", out)
        self.assertNotIn("Pine", out)
        self.assertIn("ACTION: Rester en position (tendance continue)", out)
        self.assertEqual((cle["trade"]["tp2"], cle["trade"]["n_tp"]), (120.0, 3))


class TraductionTests(unittest.TestCase):
    def test_lignes_ajoutees_traduites_en_anglais(self):
        t = ab.traduire("🧭 Niveau pris dans le plan Pine M15 (rien d'inventé)\nDéplace ton SL et ton TP (niveaux ci-dessus)")
        self.assertIn("Pine M15 plan (nothing invented)", t)
        self.assertIn("Move your SL and your TP (levels above)", t)
        self.assertNotIn("Déplace", t)


if __name__ == "__main__":
    unittest.main()
