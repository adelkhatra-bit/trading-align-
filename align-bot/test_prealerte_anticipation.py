"""La pre-alerte doit PREVENIR, pas constater.

Adel, 26 decembre : « une pre-alerte doit prevenir suffisamment tot pour permettre de
surveiller une zone, et non annoncer un mouvement deja termine. »

Mesure du 26 decembre, 34,7 jours de BTC en 5 min :
  ancien comportement : 1 032 pre-alertes, 5 points de distance moyenne (0,05 ATR), ZERO utile
  nouveau             :   646 pre-alertes, 179 points (1,40 ATR), 646 utiles, 70 % de contact
  par quart           : 165 / 128 / 150 / 190 utiles contre 0 / 0 / 0 / 0 -> 4 periodes sur 4
"""
import unittest
from pathlib import Path

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class SelectionParImportance(unittest.TestCase):
    def test_la_zone_la_plus_importante_gagne_pas_la_plus_proche(self):
        self.assertIn("ti > rt or (ti == rt and d < rd)", PINE)

    def test_l_ancien_tri_par_distance_seule_a_disparu(self):
        """Le bug : « na(rd) or d < rd » rendait TOUJOURS la zone la plus proche.

        Teste UNIQUEMENT f_zoneDevant : f_zoneOppose garde volontairement la plus proche,
        elle ne sert qu'a afficher la zone du cote oppose, jamais a choisir un sens.
        """
        corps = PINE.split("f_zoneDevant(", 1)[1].split("\nf_", 1)[0]
        self.assertNotIn("(na(rd) or d < rd)", corps)
        self.assertIn("ti > rt or (ti == rt and d < rd)", corps)


class SeuilDeDistance(unittest.TestCase):
    def test_une_distance_minimale_est_exigee(self):
        self.assertIn("float apDistMini = 1.0", PINE)
        self.assertIn("apDist >= apDistMini * atr15", PINE)

    def test_le_seuil_est_bien_dans_la_porte_de_la_pre_alerte(self):
        ligne = next(l for l in PINE.splitlines() if l.startswith("bool zoneApprochee ="))
        for condition in ("apSeRapproche", "apNouvelle", "apTouches >= 3", "apDist >= apDistMini * atr15"):
            self.assertIn(condition, ligne)

    def test_le_reglage_ne_se_presente_plus_comme_un_seuil(self):
        """Il n'a jamais ete qu'un rayon de recherche ; son ancien nom le faisait croire."""
        self.assertIn('"Zone approchee : rayon de recherche (x ATR 15 min)"', PINE)


class AucuneRegleDEntreeTouchee(unittest.TestCase):
    """La pre-alerte ne peut pas deplacer une entree : elle n'alimente aucun calcul d'entree."""

    def test_la_vraie_entree_passe_toujours_par_f_bonneZone(self):
        self.assertIn("f_bonneZone(m1Sens, m1Ext, zb, zh, atr15", PINE)

    def test_les_verrous_par_marche_sont_intacts(self):
        for verrou in ("float capStop  = estBtc ? 3.0 : 2.0",
                       "f_contreJour(int s, int dD, float d60)",
                       'sensSource = estOr ? "H1 + H4"'):
            self.assertIn(verrou, PINE)

    def test_la_version_du_moteur_a_bien_avance(self):
        """L'oubli de dc12741 a laisse l'alerte d'Adel deux jours en arriere sans aucun signal."""
        self.assertIn('VERSION_MOTEUR = "M1-20261226-16"', PINE)


if __name__ == "__main__":
    unittest.main()
