"""Un seul ALIGN TABLEAU, trois jeux de reglages : GOLD, BTC, DXY."""
import pathlib
import re
import unittest

import align_tableau_source as src

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


def reglage(nom):
    m = re.search(rf"^(?:float|int)\s+{nom}\s*=[^\n]*?f_marche\(([\d.]+), ([\d.]+), ([\d.]+)\)", PINE, re.M)
    return dict(zip(("GOLD", "BTC", "DXY"), map(float, m.groups())))


class ReglagesParMarche(unittest.TestCase):
    def test_un_seul_indicateur(self):
        self.assertEqual(len(re.findall(r"^indicator\(", PINE, re.M)), 1)
        self.assertIn('indicator("ALIGN TABLEAU"', PINE)

    def test_dxy_n_ouvre_aucune_position(self):
        self.assertIn("bool moteurActif = not estDollar", PINE)

    def test_seuils_surcharge_inchanges(self):
        self.assertEqual(set(reglage("regRsiHaut").values()), {70.0})
        self.assertEqual(set(reglage("regRsiBas").values()), {30.0})
        self.assertEqual(set(reglage("regVieHeures").values()), {4.0})

    def test_stop_btc_et_dxy_inchanges(self):
        r = reglage("regStopZone")
        self.assertEqual((r["BTC"], r["DXY"]), (0.10, 0.10))

    def test_les_essais_ne_comptent_jamais_en_direct(self):
        self.assertRegex(PINE, r"bool\s+essais\s+= joursMesure > 0")
        for nom in ("regStopZone", "regGrosses", "regPetites", "regEntree"):
            self.assertRegex(PINE, rf"(?m)^(?:float|int)\s+{nom}\s*= essais and essai")

    def _refus(self, bas, haut, sens, atr):
        marge = max(0.03, reglage("regStopZone")["GOLD"] * atr) + 0.02
        entree = bas if sens == "LONG" else haut
        sl = entree - marge if sens == "LONG" else entree + marge
        s = 1 if sens == "LONG" else -1
        return src.controler({"evenement": src.PLAN, "marche": "GOLD", "sens": sens, "moteur": src.version_attendue(),
                              "entry": round(entree, 2), "sl": round(sl, 2), "atr15": atr, "ob": False, "jour": s, "h1": s})[0]

    def test_le_robot_accepte_le_stop_gold_des_deux_cotes(self):
        for atr in (2.5, 5.91807, 7.4, 12.337):
            for sens in ("LONG", "SHORT"):
                self.assertEqual(self._refus(3565.43, 3580.30, sens, atr), [], (atr, sens))

    def test_apercu_prealerte_et_plan_partagent_le_meme_stop(self):
        self.assertEqual(PINE.count("f_stopZone("), 5)      # definition, plan, apercu, achat, vente
        self.assertNotIn("achBas  - margeConf * atr15", PINE)


if __name__ == "__main__":
    unittest.main()
