"""Arbitre unique : une seule réponse, quoi que disent les quatre modules.

Chaque test rejoue une situation réelle du 22 décembre 2026 sur le gold."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_arbitre as ar


class GroupeTests(unittest.TestCase):
    def test_groupe_aligne(self):
        self.assertEqual(ar.groupe(1, 1, 1), 1)
        self.assertEqual(ar.groupe(-1, -1, -1), -1)

    def test_une_seule_unite_neutre_rend_le_groupe_neutre(self):
        self.assertEqual(ar.groupe(1, 1, 0), 0)
        self.assertEqual(ar.groupe(1, -1, 1), 0)

    def test_donnee_manquante_ou_pourrie_vaut_neutre(self):
        for valeurs in ((1, 1, None), (1, 1, "x"), (), (None, None, None)):
            self.assertEqual(ar.groupe(*valeurs), 0, valeurs)


class MurTests(unittest.TestCase):
    ZONES = [(3613.72, 3620.19), (3627.82, 3635.92)]

    def test_mur_devant_un_long(self):
        mur = ar.mur_devant(3613.0, 1, 5.0, self.ZONES)
        self.assertIsNotNone(mur)
        self.assertAlmostEqual(mur[0], 3613.72)
        self.assertAlmostEqual(mur[2], 0.72, places=2)

    def test_pas_de_mur_si_assez_loin(self):
        self.assertIsNone(ar.mur_devant(3600.0, 1, 5.0, self.ZONES))

    def test_zone_derriere_le_prix_ignoree(self):
        self.assertIsNone(ar.mur_devant(3640.0, 1, 50.0, self.ZONES))

    def test_entrees_invalides_sans_exception(self):
        for args in ((None, 1, 5, self.ZONES), (3600, 0, 5, self.ZONES),
                     (3600, 1, 0, self.ZONES), (3600, 1, 5, [("a", "b"), (3, None), (9, 1)])):
            self.assertIsNone(ar.mur_devant(*args), args)


class ArbitreTests(unittest.TestCase):
    def test_prix_dans_la_zone_on_attend_la_sortie(self):
        """15h53 : prix dans la résistance 3604,57 → 3612,81 (7 rebonds)."""
        v = ar.arbitrer(m1=1, m3=1, m5=1, h1=-1, h4=-1, d1=-1,
                        prix=3608.0, zone_bas=3604.57, zone_haut=3612.81, sens_zone=-1)
        self.assertEqual(v["etat"], ar.ATTENDRE)
        self.assertAlmostEqual(v["declencheur"], 3604.57)
        self.assertIn("dans la zone", v["raison"])

    def test_zone_a_contresens_des_unites_rapides_bloque(self):
        """Le défaut signalé : un SHORT de zone pendant que 1/3/5 min montent."""
        v = ar.arbitrer(m1=1, m3=1, m5=1, prix=3600.0,
                        zone_bas=3604.57, zone_haut=3612.81, sens_zone=-1)
        self.assertEqual(v["etat"], ar.ATTENDRE)
        self.assertIn("la zone du plan propose l'inverse", v["raison"])

    def test_prix_ecrit_a_la_francaise(self):
        v = ar.arbitrer(m1=1, m3=1, m5=1, prix=3608.0,
                        zone_bas=3604.57, zone_haut=3612.81, sens_zone=-1)
        self.assertIn("3604,57", v["raison"])
        self.assertNotIn("3604.57", v["raison"])

    def test_mur_trop_pres_bloque(self):
        v = ar.arbitrer(m1=1, m3=1, m5=1, prix=3613.0, sens_zone=1,
                        risque=5.0, zones=[(3613.72, 3620.19)])
        self.assertEqual(v["etat"], ar.ATTENDRE)
        self.assertIn("mur", v["raison"])

    def test_unites_rapides_pas_alignees(self):
        v = ar.arbitrer(m1=1, m3=-1, m5=1, prix=3600.0)
        self.assertEqual(v["etat"], ar.ATTENDRE)
        self.assertIn("pas alignées", v["blocages"][0])

    def test_long_propose_quand_tout_est_libre(self):
        v = ar.arbitrer(m1=1, m3=1, m5=1, h1=1, h4=1, d1=1, prix=3600.0,
                        risque=5.0, zones=[(3650.0, 3660.0)])
        self.assertEqual(v["etat"], ar.LONG)
        self.assertNotIn("Attention", v["raison"])

    def test_grandes_unites_contre_les_rapides_nest_pas_une_entree(self):
        """Les rapides baissent, les grandes montent : ce n'est pas une confluence.
        Avant, l'arbitre donnait SHORT avec un simple avertissement — c'est ce que
        le graphique a arrêté de faire, le robot doit dire la même chose."""
        v = ar.arbitrer(m1=-1, m3=-1, m5=-1, h1=1, h4=1, d1=1, prix=3600.0,
                        risque=5.0, zones=[(3500.0, 3510.0)])
        self.assertEqual(v["etat"], ar.ATTENDRE)
        self.assertEqual(v["titre"], "🟡 PLAN FAIBLE")
        self.assertIn("grandes unités", v["raison"])

    def test_rapides_seules_nest_pas_une_entree(self):
        """Personne d'autre n'a d'avis : plan faible, pas une entrée."""
        v = ar.arbitrer(m1=1, m3=1, m5=1, prix=3600.0, risque=5.0, zones=[(3650.0, 3660.0)])
        self.assertEqual(v["etat"], ar.ATTENDRE)
        self.assertEqual(v["titre"], "🟡 PLAN FAIBLE")

    def test_le_rouge_ne_veut_jamais_dire_entre(self):
        """Rouge = n'entre pas, partout. Une vente à essayer s'annonce en vert."""
        v = ar.arbitrer(m1=-1, m3=-1, m5=-1, h1=-1, h4=-1, d1=-1, prix=3600.0,
                        risque=5.0, zones=[(3500.0, 3510.0)])
        self.assertEqual(v["etat"], ar.SHORT)
        self.assertNotIn("🔴", v["titre"])
        self.assertIn("🟢", v["titre"])

    def test_sans_prix_on_ne_decide_rien(self):
        v = ar.arbitrer(m1=1, m3=1, m5=1, prix=None)
        self.assertEqual(v["etat"], ar.ATTENDRE)
        self.assertIsNone(v["declencheur"])

    def test_un_seul_etat_possible(self):
        """Quoi qu'on lui donne, l'arbitre ne sort jamais deux avis."""
        for p in (None, "x", 3600.0, float("nan")):
            for sz in (-1, 0, 1, None):
                v = ar.arbitrer(m1=1, m3=1, m5=1, prix=p, sens_zone=sz)
                self.assertIn(v["etat"], (ar.ATTENDRE, ar.LONG, ar.SHORT))
                self.assertTrue(v["raison"])


class LigneTests(unittest.TestCase):
    def test_ligne_lisible(self):
        v = ar.arbitrer(m1=1, m3=1, m5=1, h1=1, h4=1, d1=1, prix=3600.0,
                        risque=5.0, zones=[(3650.0, 3660.0)])
        self.assertTrue(ar.ligne_arbitre(v).startswith("🧭 🟢 LONG à essayer • "))
        self.assertEqual(ar.ligne_arbitre(v, True), "🧭 🟢 LONG to try")

    def test_verdict_pourri_ne_casse_rien(self):
        for mauvais in (None, {}, {"etat": "PEUT-ÊTRE"}, "texte"):
            self.assertIsNone(ar.ligne_arbitre(mauvais))


if __name__ == "__main__":
    unittest.main()
