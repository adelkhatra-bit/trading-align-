"""Entrees et pre-alertes depuis les zones 1 h et 4 h seulement, BTC et or ; la mesure reste eteinte par defaut."""
import pathlib
import re
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]


class Entrees(unittest.TestCase):
    def test_les_deux_entrees_ignorent_la_zone_15_min(self):
        self.assertIn("int UT_ENTREE_MINI = 60", PINE)
        self.assertIn("if cE == 0 and array.get(solT, x) >= UT_ENTREE_MINI and dedans and nz(d240) != -zs", MOTEUR)      # cloture 1 min
        self.assertIn("not cNeuf and array.get(solT, x) >= UT_ENTREE_MINI and not na(tape) and nz(d240) != -zs", MOTEUR)      # deux meches

    def test_achat_et_vente_en_miroir(self):
        """Une seule condition pour les deux sens : jamais de seuil propre a l'achat ou a la vente."""
        for ligne in MOTEUR.splitlines():
            if "UT_ENTREE_MINI" in ligne:
                self.assertNotRegex(ligne, r"zs == -?1")

    def test_pre_alerte_et_tableau_lisent_les_zones_d_entree(self):
        for nom in ("sProB", "rProB", "a1Bas", "v1Bas"):
            self.assertRegex(PINE, re.escape("[" + nom) + r"[^\n]*entB, entH, entT")

    def test_les_trois_zones_sont_nommees_des_deux_cotes(self):
        """Adel, 27 decembre : « comment ca se fait qu'il n'y en a plus 3 ? BTC ou Gold, regle des 2 cotes »."""
        bloc = PINE.split("f_zonesDe(int cote) =>")[1].split("[vertB, vertH, vertT]")[0]
        self.assertIn("if array.get(zr, i) == cote\n", bloc)
        self.assertNotIn("f_zoneEntree", bloc)
        self.assertIn('(f_zoneEntree(n) ? "" : ", repere sans entree")', PINE)      # la 15 min dit qu'aucune entree n'en part
        self.assertEqual(PINE.count("f_nomForce("), 4)      # definition, zones 1 et 2, 3e zone achat, 3e zone vente

    def test_le_suiveur_garde_la_15_min_et_les_boites_restent(self):
        self.assertIn("if array.get(solR, x) == -vSens and (vSens == 1 ? close > array.get(solH, x)", MOTEUR)
        self.assertNotIn("UT_ENTREE_MINI", PINE.split("var box[] boites")[1].split("suiChemin")[0])

    def test_mesure_eteinte_par_defaut_et_reglages_non_decales(self):
        entrees = re.findall(r"^(\w+) *= input\.", PINE, re.M)
        self.assertEqual(entrees[-1], "joursMesure")      # en dernier : les reglages deja enregistres gardent leur place
        self.assertIn("joursMesure = input.int(0,", PINE)


if __name__ == "__main__":
    unittest.main()
