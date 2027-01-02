"""Entrees depuis les zones 1 h et 4 h, et 15 min apres une surcharge, BTC et or ; la mesure reste eteinte par defaut."""
import pathlib
import re
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]


# Ordre des reglages de la version 64 installee : le changer decalerait les valeurs enregistrees sur les graphiques et les alertes.
ORDRE_V64 = ("place taille voirLignes voirZones porteeZones joursOr pivotsMax approcheZone dureePre zonesSemaine "
             "moteur modeSL margeSL confMini entrerCassure utCassure exigerOB forceCassure refuserContre sensReglage "
             "bordReglage margeConf nbObj jsonReglage structReglage margeStruct margeBE gainMini fraicheur seuilOr "
             "exigerMicro margeCompte valeurPoint pireSerie ecartRegle monSens monEntree monStop monHeure joursMesure ").split()

class Entrees(unittest.TestCase):
    def test_la_zone_15_min_n_entre_qu_apres_une_surcharge_5_et_15(self):
        self.assertIn("int UT_ENTREE_MINI = 60", PINE)
        self.assertIn("f_utEntree(int ut, int s, int tVendu, int tAchete) => math.abs(ut) >= UT_ENTREE_MINI or time - (s == 1 ? tVendu : tAchete) <= SURCHARGE_15_MS", PINE)
        self.assertEqual(MOTEUR.count("f_utEntree(array.get(solT, x), zs, tVendu, tAchete)"), 2)      # cloture 1 min et deux meches
        self.assertNotIn("UT_ENTREE_MINI", MOTEUR)

    def test_les_ob_negatifs_reutilisent_la_meme_eligibilite_timeframe(self):
        self.assertIn("math.abs(ut) >= UT_ENTREE_MINI", PINE)
        self.assertIn("f_utEntree(math.abs(ut), cote", PINE)
        def eligible(ut, recent=False):
            return abs(ut) >= 60 or recent
        self.assertTrue(eligible(-240))
        self.assertTrue(eligible(-60))
        self.assertFalse(eligible(-15))
        self.assertTrue(eligible(-15, recent=True))
        self.assertFalse(eligible(-5))
        self.assertTrue(eligible(-5, recent=True))

    def test_achat_et_vente_en_miroir(self):
        self.assertIn("math.max(nz(rsi5, 50), nz(rsi15, 50)) <= regRsiBas\n        tVendu := time", MOTEUR)
        self.assertIn("math.min(nz(rsi5, 50), nz(rsi15, 50)) >= regRsiHaut\n        tAchete := time", MOTEUR)

    def test_pre_alerte_tableau_et_traits_couvrent_les_trois_zones(self):
        """Adel, 27 decembre : « on approche la zone, ca renvoie la prealerte [...] assure-toi qu'il y a bien le trait »."""
        self.assertEqual(PINE.count("f_zoneRang(close, atr15, porteeZones, zb, zh, zt,"), 3)      # un seul calcul par côté, plus la zone visée
        for nom in ("a1Bas", "v1Bas"):
            self.assertRegex(PINE, re.escape("[" + nom) + r"[^\n]*f_zoneRang\(close, atr15, porteeZones, zb, zh, zt,")
        self.assertNotIn("entB", PINE)
        # la pre-alerte et le trait disent quand la 15 min attend encore une surcharge
        self.assertIn("zone 15 min a surveiller, entree seulement apres une surcharge 5 et 15 min", PINE)
        self.assertIn("attend RSI 5 et 15 min a ", PINE)

    def test_les_trois_zones_sont_nommees_des_deux_cotes(self):
        """Adel, 27 decembre : « comment ca se fait qu'il n'y en a plus 3 ? BTC ou Gold, regle des 2 cotes »."""
        bloc = PINE.split("f_zonesDe(int cote) =>")[1].split("[vertB, vertH, vertT]")[0]
        self.assertIn("if array.get(zr, i) == cote\n", bloc)
        self.assertNotIn("f_zoneEntree", bloc)
        self.assertEqual(PINE.count("f_nomForce("), 4)      # definition, zones 1 et 2, 3e zone achat, 3e zone vente

    def test_le_suiveur_garde_la_15_min_et_les_boites_restent(self):
        self.assertIn("if array.get(solR, x) == -vSens and (vSens == 1 ? close > array.get(solH, x)", MOTEUR)
        self.assertNotIn("UT_ENTREE_MINI", PINE.split("var box[] boites")[1].split("suiChemin")[0])

    def test_mesure_eteinte_par_defaut_et_reglages_non_decales(self):
        entrees = re.findall(r"^(?:\w+ )?(\w+) *= *input\.", PINE, re.M)
        self.assertEqual(entrees[-11:], ["joursMesure", "voirInfos", "essaiGrosses", "essaiPetites", "essaiEntree", "essaiStop", "margeOBTicks", "voirRetour", "voirTrait", "voirOBM1", "voirTour"])
        self.assertEqual(entrees[:40], ORDRE_V64)      # en dernier : les reglages deja enregistres gardent leur place
        self.assertIn("joursMesure = input.int(0,", PINE)


if __name__ == "__main__":
    unittest.main()
