"""La ligne « Zone » du tableau doit montrer LA ZONE QU'ON VISE.

Adel, 26 décembre : « la zone, c'est la zone qu'on vise. Vérifie qu'elle soit bien
branchée. Pour un long ou pour un short. »

Avant correction, zBas/zHaut étaient écrits à deux endroits de la même boucle :
la zone qui CONTIENT le prix, et la zone du PLAN. Une zone contenante rencontrée
plus tard dans la boucle écrasait la zone du plan déjà retenue.
"""
import pathlib
import re
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class ZoneViseePrioritaire(unittest.TestCase):
    def test_le_drapeau_existe_avant_la_boucle(self):
        self.assertIn("bool zonePlan = false", PINE)

    def test_la_zone_contenante_ne_peut_plus_ecraser_la_zone_du_plan(self):
        bloc = ("                if high >= bas and low <= haut\n"
                "                    dansZone := true\n"
                "                    if not zonePlan\n"
                "                        zBas  := bas\n"
                "                        zHaut := haut\n")
        self.assertIn(bloc, PINE, "la zone contenante doit être conditionnée par « not zonePlan »")

    def test_lancienne_ecriture_inconditionnelle_a_disparu(self):
        ancien = ("                if high >= bas and low <= haut\n"
                  "                    dansZone := true\n"
                  "                    zBas  := bas\n")
        self.assertNotIn(ancien, PINE)

    def test_la_zone_du_plan_leve_le_drapeau(self):
        bloc = ("                        pStop := sc\n"
                "                        zBas  := bas\n"
                "                        zHaut := haut\n"
                "                        zonePlan := true\n")
        self.assertIn(bloc, PINE)

    def test_le_drapeau_est_remis_a_zero_a_chaque_barre(self):
        """« bool zonePlan = false » (et non « var bool ») : pas de fuite d'une barre à l'autre."""
        self.assertNotIn("var bool zonePlan", PINE)

    def test_dansZone_reste_inchange(self):
        """dansZone doit continuer à signaler la présence du prix, sans condition."""
        self.assertIn("                    dansZone := true\n", PINE)

    def test_la_ligne_du_tableau_nomme_la_zone_qu_elle_montre(self):
        """La meme ligne « Zone » montrait tantot la zone du prix, tantot celle du plan, jamais celle qu'on vise."""
        for nom in ("Zone du plan", "Zone visee ", "Zone du prix"):
            self.assertIn('"' + nom, PINE)
        self.assertNotIn('f_ligne(10, "Zone",', PINE)

    def test_les_deux_sens_sont_couverts(self):
        """La zone du plan est retenue via role == sensFiltre : vaut pour long (+1) et short (-1)."""
        self.assertIn("if not nouveau and sensFiltre != 0 and role == sensFiltre", PINE)

    def test_zBas_zHaut_partent_bien_vers_le_bot(self):
        """Source unique de vérité : la zone affichée est celle transmise dans l'état."""
        etat = re.search(r"Etat\.new\((.{0,4000}?)\)\s*:\s*na", PINE, re.S)
        self.assertIsNotNone(etat)
        self.assertIn("zBas, zHaut", etat.group(1))


if __name__ == "__main__":
    unittest.main()
