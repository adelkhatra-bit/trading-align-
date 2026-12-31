"""Entry ALIGN au milieu exact de l'Order Block, pour longs et shorts."""
from pathlib import Path
import unittest

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class EntreeOB50Pourcent(unittest.TestCase):
    def test_entry_est_le_milieu_exact_pour_les_deux_sens(self):
        fn = PINE.split("f_entreeOB(float bas, float haut, int sens) =>", 1)[1].split("f_stopOB(", 1)[0]
        self.assertIn("float part = sens == -1 or sens == 1 ? 0.50 : na", fn)
        self.assertIn("bas + (haut - bas) * part", fn)
        self.assertNotIn("0.75", fn)
        self.assertNotIn("0.25", fn)

    def test_plafond_de_risque_ob_ne_bloque_pas_les_zones_structurelles(self):
        moteur = PINE.split("f_moteur() =>", 1)[1].split("Etat lu =", 1)[0]
        self.assertIn("(parM1 and (cBloc or m1OBPlan) and not f_stopOBValide(pEnt, pStop, atr15))", moteur)

    def test_message_de_zone_decrit_le_retest_reel(self):
        self.assertIn('accordStrict ? ", puis retest de l entree visee" : ", entree au prix du marche"', PINE)
        self.assertNotIn('entree a la cloture de cette bougie', PINE)

    def test_meme_fonction_utilisee_pour_l_ob_m1(self):
        moteur = PINE.split("f_moteur() =>", 1)[1].split("Etat lu =", 1)[0]
        self.assertIn("m1OBPlan ? f_entreeOB(m1Sens == 1 ? m1ObAB : m1ObVB", moteur)
        self.assertIn("float prixZone = regEntree == 3 and not (cBloc or m1OBPlan) ? close : f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", moteur)


if __name__ == "__main__":
    unittest.main()
