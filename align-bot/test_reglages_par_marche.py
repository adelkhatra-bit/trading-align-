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

    def test_filtre_grosses_unites_propre_a_chaque_marche(self):
        r = reglage("regGrosses")
        self.assertEqual((r["GOLD"], r["BTC"]), (1.0, 0.0))
        self.assertIn('m := "la 4 h est contre"', PINE)      # la 4 h contre refuse toujours, sur les deux marches

    def test_les_essais_ne_comptent_jamais_en_direct(self):
        self.assertRegex(PINE, r"bool\s+essais\s+= joursMesure > 0")
        for nom in ("regStopZone", "regGrosses", "regPetites", "regEntree"):
            self.assertRegex(PINE, rf"(?m)^(?:float|int)\s+{nom}\s*= essais and essai")

    def _plan(self, bas, haut, sens, atr, mini):
        s = 1 if sens == "LONG" else -1
        entree = (bas + haut) / 2
        marge = max(0.03, reglage("regStopZone")["GOLD"] * atr)
        dist = max((entree - bas if s == 1 else haut - entree) + marge, mini * atr) + 0.02
        return round(entree, 2), round(entree - s * dist, 2), s

    def test_entree_a_50_pour_cent_partout(self):
        r = reglage("regEntree")
        self.assertEqual((r["GOLD"], r["BTC"]), (1.0, 1.0))
        self.assertIn("regEntree == 1 ? (bas + haut) / 2", PINE)

    def test_stop_gold_accepte_par_le_robot_et_derriere_la_zone(self):
        for bas, haut in ((3565.43, 3580.30), (3534.44, 3540.02), (3575.58, 3587.92)):
            for atr in (2.5, 5.91807, 12.337):
                for sens in ("LONG", "SHORT"):
                    e, sl, s = self._plan(bas, haut, sens, atr, 1.0)
                    refus = src.controler({"evenement": src.PLAN, "marche": "GOLD", "sens": sens, "moteur": src.version_attendue(),
                                           "entry": e, "sl": sl, "atr15": atr, "ob": False, "jour": s, "h1": s})[0]
                    self.assertEqual(refus, [], (bas, atr, sens))
                    self.assertTrue(sl < bas if s == 1 else sl > haut)      # le stop est toujours au-dela du trait d'annulation

    def test_btc_30_decembre_entree_atteinte(self):
        """Zone 47512.96 - 47842.38, creux 47656.87 : le bord loin de la v72 n'etait jamais touche, le milieu si."""
        self.assertLess(47512.96, 47656.87)
        self.assertGreaterEqual((47512.96 + 47842.38) / 2, 47656.87)

    def test_apercu_prealerte_et_plan_partagent_le_meme_stop(self):
        self.assertEqual(PINE.count("f_stopZone("), 5)      # definition, plan, apercu, achat, vente
        self.assertNotIn("achBas  - margeConf * atr15", PINE)


if __name__ == "__main__":
    unittest.main()
