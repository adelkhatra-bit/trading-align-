"""BTC et or : zone touchée, cassure en 1 min, sortie de la zone, retour au bord = entrée. Zone cassée = annulé (Adel, 27/12/2026)."""
import pathlib
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
BLOC = MOTEUR.split("bool cNeuf = false")[1].split("[solBas0, solHaut0]")[0]


def rejouer(bougies, bas, haut, sens, niveau):
    """Copie de la règle, pour vérifier l'ordre des étapes sur des bougies 1 min (haut, bas, clôture)."""
    etat, extreme, sorties = 0, None, []
    for h, l, c in bougies:
        if etat == 0:
            if (l <= haut and c >= bas) if sens == 1 else (h >= bas and c <= haut):
                etat, extreme = 1, l if sens == 1 else h
        elif (c < bas) if sens == 1 else (c > haut):
            sorties.append("annule")
            etat = 0
        else:
            if etat == 1 and ((c > niveau) if sens == 1 else (c < niveau)):
                etat = 2
            if etat == 2 and ((c > haut) if sens == 1 else (c < bas)):
                sorties.append(("plan", haut if sens == 1 else bas))
                etat = 0
    return sorties


class Regle(unittest.TestCase):
    def test_achat_confirme_entree_au_bord(self):
        self.assertEqual(rejouer([(110, 98, 99), (104, 97, 103), (107, 102, 106)], 95, 100, 1, 102), [("plan", 100)])

    def test_short_confirme_entree_au_bord(self):
        self.assertEqual(rejouer([(101, 90, 101), (102, 96, 97), (98, 93, 94)], 100, 105, -1, 98), [("plan", 100)])

    def test_zone_cassee_annule(self):
        self.assertEqual(rejouer([(110, 98, 99), (99, 90, 94)], 95, 100, 1, 102), ["annule"])

    def test_sans_cassure_1_min_aucun_plan(self):
        self.assertEqual(rejouer([(110, 98, 99), (101, 97, 101), (101, 98, 100)], 95, 100, 1, 102), [])


class Code(unittest.TestCase):
    def test_bougies_fermees_et_4_h_jamais_contre(self):
        self.assertIn("if solide and barstate.isconfirmed and not na(atr15)", BLOC)
        self.assertIn("nz(d240) != -zs", BLOC)
        self.assertIn("(cS == 1 ? close < cB : close > cH) or nz(d240) == -cS", BLOC)

    def test_le_plan_exige_cassure_puis_sortie_de_la_zone(self):
        self.assertIn("if cE == 1 and not na(cC) and (cS == 1 ? close > cC : close < cC)\n                cE := 2", BLOC)
        self.assertIn("if cE == 2 and ((cS == 1 ? close > cH : close < cB) or f_stopLarge(close, stopC, atr15))\n                cNeuf := true", BLOC)      # 27 decembre 19 h 30 : aussi dans la zone
        self.assertIn("float stopC = cS == 1 ? math.min(cB, cX) - margeConf * atr15 : math.max(cH, cX) + margeConf * atr15", BLOC)      # le meme stop que l'entree
        self.assertIn("(cS == 1 ? close < cB : close > cH)", BLOC)      # cloture au-dela du bord loin : annule, comme avant
        self.assertEqual(MOTEUR.count("cNeuf := true"), 1)

    def test_btc_et_or_utilisent_la_meme_regle(self):
        self.assertIn("    if solide\n        m1Sens := cNeuf ? cS : 0", MOTEUR)
        self.assertIn('bool solide = estBtc or str.contains(syminfo.ticker, "XAU")', PINE)
        self.assertIn("else if nz(x240) == -s\n            m := \"la 4 h est contre\"", PINE)

    def test_les_deux_traits_lisent_le_moteur_en_1_minute_sans_position(self):
        dessin = PINE.split("Etat lu =")[1]
        self.assertIn("if voirZones and solide and bonneUT and vSens == 0", dessin)
        for x in ("\" ANNULE\\nsi cloture 1 min\\n\"", "\" CONFIRME\\nsi cloture 1 min\\n\"", "f_valide(tS, cE == 2 ? na : cE == 1 ? cC : nS != 0 ? nC : pS != 0 and (pContact or not na(pCas)) ? pC : tS == 1 ? cP : cQ, tB, tH)", "float cC = etat.cC", "float cB = etat.cB"):
            self.assertIn(x, dessin)


if __name__ == "__main__":
    unittest.main()
