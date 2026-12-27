"""Entree apres deux meches sur la zone (Adel, 27 decembre). Meme automate que le graphique, rejoue sur le cas de la nuit."""
import pathlib
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
BLOC = PINE.split("// DEUX MECHES.")[1].split("    [solBas0, solHaut0] = f_solide(")[0]


def rejoue(meches, zone, sens=1, atr=120.0, rsi=(44, 42), d240=1):
    """meches : (minute, prix, part de la bougie). Rend (minute, entree) ou None."""
    b, h = zone
    n, niveau, debut = 0, None, None
    for minute, prix, part in meches:
        pres = b <= prix <= h + .6 * atr if sens == 1 else b - .6 * atr <= prix <= h
        if not pres or part < .3 or d240 == -sens:
            continue
        if n and abs(prix - niveau) <= .25 * atr and minute - debut <= 240:
            n, niveau = n + 1, (min if sens == 1 else max)(niveau, prix)
        else:
            n, niveau, debut = 1, prix, minute
        if n >= 2 and (max(rsi) <= 50 if sens == 1 else min(rsi) >= 50):
            return minute, round(niveau + sens * .1 * atr, 2)
    return None


class DeuxMeches(unittest.TestCase):
    ZONE = (48930.0, 49050.0)
    NUIT = [(200, 49112.0, .5), (220, 49105.0, .5), (241, 49110.0, .5)]

    def test_le_cas_de_la_nuit_donne_l_entree_a_la_deuxieme_meche(self):
        self.assertEqual(rejoue(self.NUIT, self.ZONE), (220, 49117.0))

    def test_une_seule_meche_ne_suffit_pas(self):
        self.assertIsNone(rejoue(self.NUIT[:1], self.ZONE))

    def test_rsi_trop_haut_ou_4_h_contre_refuse(self):
        self.assertIsNone(rejoue(self.NUIT, self.ZONE, rsi=(58, 45)))
        self.assertIsNone(rejoue(self.NUIT, self.ZONE, d240=-1))

    def test_loin_de_la_zone_ou_niveaux_differents(self):
        self.assertIsNone(rejoue([(1, 49300.0, .5), (9, 49301.0, .5)], self.ZONE))
        self.assertIsNone(rejoue([(1, 49110.0, .5), (9, 48990.0, .5)], self.ZONE))

    def test_vente_en_miroir(self):
        self.assertEqual(rejoue([(1, 49950.0, .4), (9, 49955.0, .4)], (50000.0, 50120.0), sens=-1, rsi=(60, 55), d240=-1), (9, 49943.0))

    def test_le_graphique_applique_les_memes_regles(self):
        for x in ("nz(d240) != -zs", "tape <= h + 0.6 * atr15 and tape >= b : tape >= b - 0.6 * atr15 and tape <= h", ">= 0.3 * ampleur3",
                  "math.abs(tape - mP) <= 0.25 * atr15 and time - mT <= 4 * 3600000", "mN >= 2 and rsiOk and time - mPris > 4 * 3600000",
                  "<= 50 : math.min(nz(rsi5, 50), nz(rsi15, 50)) >= 50", "barstate.isconfirmed"):
            self.assertIn(x, BLOC)
        self.assertIn("pEnt := cX + m1Sens * 0.1 * atr15", PINE)

    def test_bandeau_une_seule_ligne_de_plus_rien_deplace(self):
        entete = PINE.split("string entete = raison")[1].split("string ligneContrats")[0]
        self.assertEqual(entete.count("\\n"), 2)      # toujours trois lignes
        self.assertIn('"\\nBougies  " + ligneMicro + "   RSI  5m "', entete)
        self.assertIn('str.tostring(v, "#") + f_fleche(v > 50 ? 1 : v < 50 ? -1 : 0) + (v > 70 or v < 30 ? "!" : "")', PINE)
        self.assertLess(PINE.index("f_fleche(int v) =>"), PINE.index("f_rsi(float v) =>"))


if __name__ == "__main__":
    unittest.main()
