"""⚙️ Réglages du propriétaire : défauts = comportement d'origine, ne font que durcir, propriétaire seulement."""
import json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


def trade(d=1, strat="DAY", rr=2.5):
    return {"d": d, "strat": strat, "rr": rr}


class Defauts(unittest.TestCase):
    def test_par_defaut_rien_ne_change(self):
        etat = {}
        for d in (1, -1):
            for st in ab.REGLAGES_STRATEGIES:
                self.assertEqual(ab.reglage_refuse(etat, "BTC", trade(d, st, ab.RR_MIN_ENTREE)), "")

    def test_reset(self):
        etat = {}
        ab.appliquer_reglage(etat, "BTC|sens")
        ab.appliquer_reglage(etat, "BTC|reset")
        self.assertEqual(ab.reglages_marche(etat, "BTC")["sens"], "LES2")


class Filtres(unittest.TestCase):
    def test_strategie_desactivee(self):
        etat = {}
        ab.appliquer_reglage(etat, "BTC|strat|SCALPING")
        self.assertIn("SCALPING", ab.reglage_refuse(etat, "BTC", trade(strat="SCALPING")))
        self.assertEqual(ab.reglage_refuse(etat, "BTC", trade(strat="DAY")), "")
        self.assertEqual(ab.reglage_refuse(etat, "GOLD", trade(strat="SCALPING")), "")   # marché par marché

    def test_au_moins_une_strategie(self):
        etat = {}
        for st in ab.REGLAGES_STRATEGIES:
            ab.appliquer_reglage(etat, f"GOLD|strat|{st}")
        self.assertEqual(len(ab.reglages_marche(etat, "GOLD")["strategies"]), 1)

    def test_sens_et_rr(self):
        etat = {}
        ab.appliquer_reglage(etat, "BTC|sens")          # LES2 -> LONG
        self.assertIn("SHORT", ab.reglage_refuse(etat, "BTC", trade(d=-1)))
        ab.appliquer_reglage(etat, "BTC|rr")            # 2.0 -> 2.5
        self.assertIn("gain/risque", ab.reglage_refuse(etat, "BTC", trade(d=1, rr=2.2)))
        self.assertEqual(ab.reglage_refuse(etat, "BTC", trade(d=1, rr=2.6)), "")

    def test_max_par_jour(self):
        etat = {}
        ab.appliquer_reglage(etat, "BTC|max")           # 0 -> 1
        self.assertEqual(ab.reglage_refuse(etat, "BTC", trade(), t=1_000_000), "")
        self.assertIn("limite", ab.reglage_refuse(etat, "BTC", trade(), t=1_000_100))
        self.assertEqual(ab.reglage_refuse(etat, "BTC", trade(), t=1_000_000 + 86400), "")   # jour suivant

    def test_pause_apres_sl(self):
        etat = {}
        ab.appliquer_reglage(etat, "GOLD|pause")         # 0 -> 2
        ab.reglage_noter_cloture(etat, "GOLD", -0.5, t=5000)
        self.assertEqual(ab.reglage_refuse(etat, "GOLD", trade(), t=5001), "")
        ab.reglage_noter_cloture(etat, "GOLD", -0.5, t=5002)
        self.assertIn("pause", ab.reglage_refuse(etat, "GOLD", trade(), t=5003))
        self.assertEqual(ab.reglage_refuse(etat, "GOLD", trade(), t=5003 + ab.REGLAGES_PAUSE_DUREE_S), "")

    def test_rr_jamais_sous_le_minimum_d_origine(self):
        self.assertTrue(all(x >= ab.RR_MIN_ENTREE for x in ab.REGLAGES_RR))


class Menu(unittest.TestCase):
    def _clic(self, etat, qui, data):
        envois = []
        upd = {"update_id": hash(data) % 10**6, "callback_query": {"id": "c", "data": data, "from": {"id": qui},
                                                                  "message": {"chat": {"id": qui, "type": "private"}, "message_id": 1}}}
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw)), \
             mock.patch.object(ab, "telegram", return_value={"ok": True}), \
             mock.patch.object(ab, "journal_ajouter"), \
             mock.patch.object(ab, "proprio", return_value={"1"}):
            try:
                ab.traiter(etat, {str(qui)}, [upd])
            except Exception:
                pass
        return envois

    def test_proprio_peut_regler(self):
        etat = {}
        envois = self._clic(etat, 1, "reglage:BTC|sens")
        self.assertEqual(ab.reglages_marche(etat, "BTC")["sens"], "LONG")
        self.assertIn("⚙️ RÉGLAGES", envois[-1]["text"])
        boutons = [b["callback_data"] for row in json.loads(envois[-1]["reply_markup"])["inline_keyboard"] for b in row]
        self.assertTrue(all(len(c.encode()) <= 64 for c in boutons))

    def test_autre_utilisateur_ne_peut_pas(self):
        etat = {}
        self._clic(etat, 2, "reglage:BTC|sens")
        self.assertNotIn("reglages", etat)


if __name__ == "__main__":
    unittest.main()
