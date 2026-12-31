"""BTC et or : zone touchée, cassure en 1 min, sortie de la zone, retour au milieu de l’OB = entrée. Zone cassée = annulé."""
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
        elif (c - (bas if sens == 1 else haut)) * sens < 0:
            sorties.append("annule")
            etat = 0
        else:
            if etat == 1 and ((c > niveau) if sens == 1 else (c < niveau)):
                etat = 2
            if etat == 2 and ((c > haut) if sens == 1 else (c < bas)):
                sorties.append(("plan", (bas + haut) / 2))
                etat = 0
    return sorties


class Regle(unittest.TestCase):
    def test_achat_confirme_entree_au_milieu_ob(self):
        self.assertEqual(rejouer([(110, 98, 99), (104, 97, 103), (107, 102, 106)], 95, 100, 1, 102), [("plan", 97.5)])

    def test_short_confirme_entree_au_milieu_ob(self):
        self.assertEqual(rejouer([(101, 90, 101), (102, 96, 97), (98, 93, 94)], 100, 105, -1, 98), [("plan", 102.5)])

    def test_zone_cassee_annule(self):
        self.assertEqual(rejouer([(110, 98, 99), (99, 90, 94)], 95, 100, 1, 102), ["annule"])

    def test_sans_cassure_1_min_aucun_plan(self):
        self.assertEqual(rejouer([(110, 98, 99), (101, 97, 101), (101, 98, 100)], 95, 100, 1, 102), [])


class CasReel31Decembre(unittest.TestCase):
    """GOLD, 31 decembre 22 h 47, journal TradingView : zone 1 h 3565.43 - 3580.30, prix 3579.55."""
    ZONE = (3565.43, 3580.30)

    def test_cloture_dans_la_zone_n_annule_pas_le_short(self):
        self.assertNotIn("annule", rejouer([(3579.8, 3571.0, 3572.0), (3580.1, 3576.0, 3579.55)], *self.ZONE, -1, 3560.0))

    def test_cloture_au_dessus_du_bord_haut_annule_le_short(self):
        self.assertEqual(rejouer([(3579.8, 3571.0, 3572.0), (3581.5, 3579.0, 3581.08)], *self.ZONE, -1, 3560.0), ["annule"])

    def test_symetrie_long(self):
        self.assertNotIn("annule", rejouer([(3575.0, 3566.0, 3574.0), (3570.0, 3565.5, 3566.0)], *self.ZONE, 1, 3585.0))
        self.assertEqual(rejouer([(3575.0, 3566.0, 3574.0), (3570.0, 3564.0, 3565.0)], *self.ZONE, 1, 3585.0), ["annule"])


class Code(unittest.TestCase):
    def test_bougies_fermees_et_4_h_jamais_contre(self):
        self.assertIn("if solide and barstate.isconfirmed and not na(atr15)", BLOC)
        self.assertIn("nz(d240) != -zs", BLOC)
        self.assertIn("(close - f_limite(cB, cH, cS)) * cS < 0 or nz(d240) == -cS", BLOC)

    def test_le_plan_exige_cassure_puis_sortie_de_la_zone(self):
        self.assertIn("if cE == 1 and not na(cC) and (cS == 1 ? close > cC : close < cC)\n                    cE := 2", BLOC)
        # Le chemin OB est imbrique dans le else de suivi du candidat : indentation variable.
        self.assertRegex(BLOC, r"if cE == 2 and \(cBloc or \(cS == 1 \? close > cH : close < cB\) or f_stopLarge\(close, stopC, atr15\)\)\s+cNeuf := true")
        self.assertIn("float stopC = cS == 1 ? math.min(cB, cX) - margeConf * atr15 : math.max(cH, cX) + margeConf * atr15", BLOC)      # le meme stop que l'entree
        self.assertNotIn("(cS == 1 ? close < cB : close > cH)", BLOC)      # un seul calcul : f_limite, jamais recopie
        self.assertEqual(MOTEUR.count("cNeuf := true"), 1)

    def test_un_meme_order_block_fournit_entree_stop_et_objectifs(self):
        # Le candidat retenu (cB/cH/cS) reste la référence jusqu au plan.
        self.assertIn("cB  := oB", BLOC)
        self.assertIn("cH  := oH", BLOC)
        self.assertIn("m1Stop := cNeuf ? (cBloc ? f_stopOB(cB, cH, cS, atr15)", MOTEUR)
        self.assertIn("bool stopM1Ok = (cBloc or m1OBPlan)", MOTEUR)
        self.assertIn("m1OBPlan ? f_entreeOB(m1Sens == 1 ? m1ObAB : m1ObVB", MOTEUR)
        self.assertIn("float orB = solide ? solBas : m1OBPlan ? (m1Sens == 1 ? m1ObAB : m1ObVB) : orB0", MOTEUR)
        self.assertIn("float prixZone = regEntree == 3 and not (cBloc or m1OBPlan) ? close : f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", MOTEUR)
        self.assertIn("float stopPlan = f_stopZone(orB, orH, m1Sens, atr15, cBloc or m1OBPlan)", MOTEUR)
        self.assertIn("pStop := stopPlan", MOTEUR)
        self.assertIn("[o1, o2, o3, obstacleAvantR] = f_objectifs(pEnt, pStop, pSens, zb, zh, bl, obCibleBas, obCibleHaut)", MOTEUR)

    def test_le_trait_suit_le_dernier_sommet_ou_creux_partout(self):
        """Adel, 28 décembre 11 h 12 : trait figé au contact (48131), le dernier creux était à 48302. Moteur, plan et zone refusée : même règle."""
        self.assertIn("                if cE == 1\n                    cC := cS == 1 ? dH1 : dL1\n                if cE == 1 and not na(cC)", BLOC)
        self.assertIn("            if na(pCas)\n                pC := pS == 1 ? cP : cQ\n            float pTrait", PINE)
        self.assertIn("        float nC = nS == 1 ? cP : cQ\n        float trait", PINE)

    def test_entree_impossible_n_affiche_plus_confirme(self):
        """11 h 13 : « s'il n'y a pas d'entrée, pourquoi il y a besoin d'une confirmation ? »."""
        self.assertIn('if motif != ""\n                    array.push(etiqRangs, label.new(bar_index - 30, tV + 0.15 * atr15, "⛔ PAS D\'ENTREE " + motT', PINE)
        self.assertIn('contre ? "zone contre la 4 h,', PINE)
        self.assertIn("bool contre = nz(d240) == -tS", PINE)
        self.assertIn("not f_zoneEntree(array.get(zt, rT), tS)", PINE)      # l'unite de CETTE zone, pas de la plus proche

    def test_btc_et_or_utilisent_la_meme_regle(self):
        self.assertIn("    if solide\n        m1Sens := cNeuf ? cS : 0", MOTEUR)
        self.assertIn("bool solide = estBtc or estOr", PINE)
        self.assertIn('estOr = str.contains(syminfo.ticker, "XAU") or str.contains(syminfo.ticker, "GC") or str.contains(syminfo.ticker, "MGC")', PINE)
        self.assertIn("else if nz(x240) == -s\n            m := \"la 4 h est contre\"", PINE)

    def test_les_deux_traits_lisent_le_moteur_en_1_minute_sans_position(self):
        dessin = PINE.split("Etat lu =")[1]
        self.assertIn("if voirZones and solide and bonneUT and vSens == 0", dessin)
        for x in ("\" ANNULE\\nclot. 1 min \"", "\" CONFIRME\\nsi cloture 1 min\\n\"", "f_valide(tS, cE == 2 ? na : cE == 1 ? cC : nS == 0 and pS != 0 ? pC : tS == 1 ? cP : cQ, tB, tH)", "float cC = etat.cC", "float cB = etat.cB"):
            self.assertIn(x, dessin)


if __name__ == "__main__":
    unittest.main()
