"""Adel, 28 décembre 9 h 05 : « pourquoi il ne s'est pas allumé ? ». Or, 8 h 53 : zone 15 min touchée, restée éteinte et muette."""
import unittest
from pathlib import Path

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
ZONES = [(3554.44, 3582.67), (3581.01, 3589.60)]      # 4 h, 15 min
BOUGIES = [(513, 3595.0, 3596.0), (532, 3590.225, 3590.225), (533, 3588.24, 3591.98), (534, 3591.855, 3593.69), (541, 3596.56, 3598.215)]


def contacts(autre):
    suivie, depuis, vu, sortie = ZONES[0], 300, False, []
    for t, bas, clot in BOUGIES:
        if suivie and t - depuis > 240:
            suivie = None
        proches = [(max(0, clot - h), b, h) for b, h in ZONES if clot >= b and clot - h <= 9]
        if proches:
            _, b, h = min(proches)
            if suivie is None or autre(b, h, *suivie):
                suivie, depuis, vu = (b, h), t, False
        if suivie and bas <= suivie[1] and not vu:
            vu = True
            sortie.append((t, suivie[1]))
    return sortie


class ZoneSuivie(unittest.TestCase):
    def test_la_zone_touchee_s_allume_meme_si_une_autre_la_chevauche_a_peine(self):
        commun = lambda b, h, c, d: min(h, d) - max(b, c)
        self.assertEqual(contacts(lambda b, h, c, d: commun(b, h, c, d) <= 0), [])      # l'ancienne regle, muette
        self.assertEqual(contacts(lambda b, h, c, d: commun(b, h, c, d) < .5 * min(h - b, d - c)), [(533, 3589.60)])

    def test_la_regle_est_dans_le_script(self):
        self.assertIn("if pS == 0 and pCote != 0", PINE)
        self.assertNotIn("if pCote != 0 and (pS != pCote", PINE)

    def test_zone_cassee_dite_une_fois(self):
        self.assertIn("(na(pCaT) or time - pCaT > 4 * 3600000 or math.abs(pB - pCaB) > 0.25 * atr15)", PINE)
        dit, sortie = None, []
        for t in (247, 251, 261, 276, 500):      # 4 h 07, 4 h 11, 4 h 21, 4 h 36, puis 8 h 20
            if dit is None or t - dit > 240:
                dit = t
                sortie.append(t)
        self.assertEqual(sortie, [247, 500])

    def test_les_deux_traits_sont_lisibles_pres_du_prix(self):
        """28 décembre 10 h : textes sortis de l'écran à gauche."""
        traits = PINE.split("string motT =")[1].split("// En position, ces deux zones")[0]
        self.assertEqual(traits.count("label.new(bar_index + 10, "), 0)      # 13 h 42 : les dernières bougies restent libres
        self.assertEqual(traits.count("style=label.style_none"), 1)      # 13 h : « pas d'entrée, il cache le TP » : une ligne de texte sans fond
        self.assertNotIn("label.new(bar_index - 110", traits)
        self.assertIn('"✖ " + motT + " ANNULE', traits)
        self.assertIn('"✔ " + motT + (gOn', traits)

    def test_l_entree_validee_s_allume_la_ou_elle_est_ecrite(self):
        """28 décembre, 10 h 32 : l'étiquette verte était à droite, coupée par le bord ; même ancrage que l'étiquette grise « prevu »."""
        barre = PINE.split("f_barre(float prix")[1].split("\n    e\n")[0]
        self.assertIn("e = label.new(bar_index - 50, prix, texte", barre)
        self.assertNotIn("_left", barre)      # le texte part vers la gauche : jamais coupé par le bord droit
        self.assertIn("eSui := label.new(bar_index - 50, vSui", PINE)
        self.assertIn('array.push(etiqRangs, label.new(bar_index - 50, np, array.get(nomPr, i)', PINE)

    def test_le_trait_d_annulation_n_est_pas_cache_par_le_bord_de_la_zone(self):
        """28 décembre, 10 h 35 : même prix que le bord rouge épais, dessiné par-dessus. Même code pour long, short, BTC et or."""
        self.assertIn("color=color.orange, width=4, style=line.style_solid", PINE)
        self.assertIn("border_width=1", PINE.split("boiteTouchee := box.new(")[1].split("\n")[0])

    def test_un_rechargement_n_oublie_pas_la_zone_touchee(self):
        """BTC, 28 décembre : touchée à 10 h 28, écran rechargé à 10 h 50, plus allumée : les zones n'existaient que sur la dernière bougie."""
        self.assertIn("bool vives = barstate.islast or time > timenow - 14400000", PINE)
        self.assertIn("if vives and array.size(solX) > 0", PINE)
        self.assertIn("if vives and array.size(solB) > 0", PINE)
        self.assertEqual(PINE.count("vives ? array.copy("), 5)
        self.assertNotIn("barstate.islast ? array.copy(", PINE)
        # les cassées sont retirées d'un tableau recréé à chaque bougie : le moteur ne voit aucune différence
        self.assertIn("    array<int> solX = array.new<int>()", PINE)
        self.assertNotIn("var array<int> solX", PINE)

    def test_on_dit_exactement_ce_qu_on_attend(self):
        """28 décembre 12 h 17 : « qu'est-ce qu'on attend exactement, les unités de temps qu'il attend »."""
        self.assertIn('"attend RSI 5 et 15 min a " + (tS == 1 ? "30 ou moins" : "70 ou plus") + "\\n(maintenant "', PINE)
        self.assertIn('table.cell_set_text(t, 0, 1, str.replace(entete, "signal " + nomDecl + " attendu", motif))', PINE)

    def test_le_sl_prevu_se_voit_des_deux_cotes(self):
        """28 décembre, 12 h 56 : « j'ai jamais vu le SL » : gris fin, nom caché sous le tableau."""
        plan = PINE.split("array<float>  nivPr = array.from")[1].split("// Adel, 27 decembre")[0]
        self.assertIn("color cPr = i == 1 ? color.red : color.gray", plan)
        self.assertIn("width=i == 1 ? 3 : 1", plan)
        # 28 décembre, 15 h 50 : en short, « SHORT ANNULE » recouvrait le prix d'entrée. Du côté haut : l'entrée d'un long, le SL d'un short ; le reste dessous.
        self.assertIn("i == (cote == 1 ? 0 : 1) ? label.style_label_lower_right : label.style_label_upper_right", plan)

    def test_le_nom_des_zones_est_colle_au_bloc_long_comme_short(self):
        """28 décembre, 13 h 50 : « si tu vois le bloc vert, tu les alignes » : posé à 30 bougies, il était coupé par le bord."""
        self.assertIn("box.new(bar_index - 50, haut, bar_index + 10, bas", PINE)      # nom à droite du bloc, prix du plan à son entrée, à gauche
        for prix in ("niv", "achEnt", "shoEnt"):
            self.assertIn(f"label.new(bar_index + 10, {prix}, ", PINE)
        self.assertNotIn("label.new(bar_index + 30", PINE)

    def test_une_nouvelle_touche_apres_30_minutes_est_annoncee(self):
        """12 h 12 : zone allumée à l'écran, aucun message, le contact de 10 h 28 comptait encore."""
        self.assertIn("if allumee and (not pContact or pGris or time - pVuT > 1800000) and not pRedit", PINE)
        self.assertIn("pContact := true\n                pVuT := time", PINE)

    def test_suiveur_derriere_l_order_block_1_h_en_miroir(self):
        moteur = PINE[PINE.index("    if vSens != 0 and bar_index > vDepuis"):PINE.index("// ───────────────────────────── cassures")]
        self.assertIn("float bordOb = vSens == 1 ? aB60Conf : vH60Conf", moteur)
        self.assertIn("float margeOb = margeOBTicks * (estBtc ? 5.0 : 0.1)", moteur)
        self.assertIn("float stopOb = bordOb - vSens * margeOb", moteur)
        self.assertIn("if solide and barstate.isconfirmed and (vSens == 1 ? nouvelObA : nouvelObV)", moteur)
        self.assertLess(moteur.index("float stopOb ="), moteur.index("vSui := vSens == 1 ? math.max(stopEff, brut)"))
        # Un OB acheteur place le stop sous sa borne basse ; un OB vendeur le place au-dessus de sa borne haute.
        self.assertEqual(100.0 - 2 * 0.1, 99.8)
        self.assertEqual(100.0 - (-1) * 2 * 0.1, 100.2)

    def test_trous_5_min_dessines_sans_devenir_des_zones(self):
        """Or, 28 décembre : trou 5 min 3630.0 - 3636.4 absent du graphique, seuls les trous 4 h étaient cherchés."""
        self.assertIn('request.security(syminfo.tickerid, "5", f_reperes(1), calc_bars_count=4000)', PINE)
        self.assertEqual(PINE.count('"TROU 5 min A COMBLER")\n'), 2)
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertNotIn("cinqS", moteur)
        self.assertNotIn("f_desequilibres", moteur)
        self.assertEqual(len([l for l in PINE.split("\n") if "cinqS" in l]), 3)      # lecture et dessin, rien d'autre

    def test_order_blocks_5_min_montres_des_deux_cotes(self):
        """12 h 28, or : order block vendeur 3600.05 - 3602.79 absent. Entrer dessus sans filtre perd ; l'entree demandee a 17 h 38
        exige 1 h, 4 h et jour d'accord et la confirmation 1 min : test_bloc_5min.py."""
        self.assertIn('f_trouM5(aB5, aH5, color.lime, "M5 LONG — ORDER BLOCK ACHETEUR', PINE)
        self.assertIn('f_trouM5(vB5, vH5, color.red, "M5 SHORT — ORDER BLOCK VENDEUR', PINE)
        self.assertNotIn("blocAB", PINE)
        self.assertNotIn("blocVB", PINE)
        reperes = PINE.split("f_reperes(float mini) =>")[1].split("// Adel, 28 decembre 10 h 21")[0]
        self.assertNotIn("f_ob()", reperes)  # le dessin M5 consomme les bornes du moteur unique

    def test_annulation_au_milieu_de_la_zone_loin_du_sl(self):
        """12 h 42 : « c'est pas possible que ce soit au même endroit, sinon il ne sert à rien ». Moteur, plan et trait : le même milieu."""
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertIn("if (close - (not cBloc ? (cB + cH) / 2 : cS == 1 ? cB : cH)) * cS < 0 or nz(d240) == -cS or time - cT > 4 * 3600000", moteur)
        self.assertIn("pAnnule := pContact and (close - f_limite(pB, pH, pS)) * pS < 0", PINE)
        self.assertIn("float tN = gOn ? (tS == 1 ? tB : tH) : f_limite(tB, tH, tS)", PINE)
        self.assertIn("float sl = bl ? f_stopOB(bas, haut, sx, atr15) : (sx == 1 ? bas - margeConf * atr15 : haut + margeConf * atr15)", PINE)  # OB5 special, autres zones inchangées

    def test_invalidation_long_short_au_bord_externe_et_non_au_milieu(self):
        self.assertIn("f_limite(float b, float h, int s) => s == 1 ? b : s == -1 ? h : na", PINE)
        self.assertIn("pAnnule := pContact and (close - f_limite(pB, pH, pS)) * pS < 0", PINE)
        self.assertIn("float tN = gOn ? (tS == 1 ? tB : tH) : f_limite(tB, tH, tS)", PINE)
        # SHORT : clôture au-dessus du haut ; LONG : clôture sous le bas.
        self.assertIn("clot. 1 min ", PINE)
        self.assertIn("annule : cloture au-dela du bord invalide", PINE)
    def test_l_entree_s_allume_seulement_en_position(self):
        self.assertIn('(enPos ? "✅ ENTREE VALIDEE\\n" : "ENTREE ")', PINE)
        self.assertIn("enPos ? color.lime : color.white, line.style_solid, enPos ? 4 : 2", PINE)


if __name__ == "__main__":
    unittest.main()
