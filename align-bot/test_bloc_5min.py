"""Adel, 28 décembre 17 h 38 : « il avait créé un order block vendeur, il aurait dû mettre son entrée, le SL et les TP, pareil pour le long et le short »."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_parcours_entree as parcours

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]


def tp_bloc(e, st, n):
    return e + (e - st) * n


class Regle(unittest.TestCase):
    def test_seulement_quand_1h_4h_et_jour_sont_d_accord_achat_et_short(self):
        self.assertIn("int dTend = nz(d60) == nz(dD) ? nz(d60) : 0", MOTEUR)
        self.assertIn("int dBloc = estOr ? nz(sensFiltre) : (nz(d240) == dTend ? dTend : 0)", MOTEUR)
        self.assertIn("array.from(aBD, aB240, aB60, aB15, aB5)", MOTEUR)
        self.assertIn("array.from(1440, 240, 60, 15, 5)", MOTEUR)
        self.assertIn("if estBtc", MOTEUR)      # BTC garde son candidat OB5 et son consensus strict
        self.assertIn("bool eligibleOB = tfOB == 5 ? s5m == dBloc : (f_utEntree(tfOB, dBloc, tVendu, tAchete) or dTend == dBloc)", MOTEUR)
        self.assertIn("tfOB == 5 ? s5m == dBloc", MOTEUR)  # l’OB5 GOLD reste éligible avec le sens M5 confirmé, même si le Daily est neutre
        self.assertIn("bool stopOBok = eligibleOB and toucheOB and f_stopOBValide(entreeOB, stopOB, atr15)", MOTEUR)
        self.assertIn("if eligibleOB and toucheOB and stopOBok and (prixMeilleur or uniteMeilleure)", MOTEUR)
        self.assertIn("else if eligibleOB and toucheOB and not stopOBok", MOTEUR)
        self.assertIn("if cE == 0 and array.size(solB) > 0 and not (estOr and obStopBloque)", MOTEUR)
        self.assertIn("if cE == 0 and array.size(solB) > 0", MOTEUR)

    def test_meme_confirmation_1_min_que_les_zones(self):
        self.assertEqual(MOTEUR.count("cNeuf := true"), 1)
        self.assertEqual(MOTEUR.count("cBloc := true"), 2)
        self.assertGreaterEqual(MOTEUR.count("cBloc := false"), 1)  # repli zones / double meches jamais classees OB

    def test_les_ob_gold_sont_classes_et_peuvent_remplacer_le_candidat(self):
        ob = MOTEUR.index("bool blocDedans = obTf != 0")
        repli = MOTEUR.index("if cE == 0 and array.size(solB) > 0")
        self.assertLess(ob, repli)
        self.assertIn("bool meilleurOB = estOr and dBloc == cS and obTf != 0", MOTEUR)
        self.assertIn("if cE == 1 and meilleurOB", MOTEUR)
        self.assertIn("cTf := obTf", MOTEUR)
        self.assertIn("int dBloc = ", MOTEUR)
        self.assertIn("f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", PINE)

    def test_entree_au_milieu_exact_de_l_ob_et_stop_court_hors_zone(self):
        def entree(bas, haut):
            return bas + (haut - bas) * 0.50
        def stop(bas, haut, sens, atr, tick):
            marge = max(3 * tick, 0.10 * atr)
            return haut + marge if sens == -1 else bas - marge
        def valide(e, st, atr, tick):
            risque = abs(e - st)
            return max(3 * tick, 0.10 * atr) <= risque <= 0.75 * atr

        # Le milieu est identique en LONG et SHORT ; le stop reste hors du bord invalide.
        e_short, sl_short = entree(100.0, 110.0), stop(100.0, 110.0, -1, 10.0, 0.1)
        e_long, sl_long = entree(100.0, 110.0), stop(100.0, 110.0, 1, 10.0, 0.1)
        self.assertEqual((e_short, sl_short), (105.0, 111.0))
        self.assertEqual((e_long, sl_long), (105.0, 99.0))
        self.assertTrue(valide(e_short, sl_short, 10.0, 0.1))
        self.assertTrue(valide(e_long, sl_long, 10.0, 0.1))
        # Un bloc trop large est refuse, jamais retreci artificiellement dans le bloc.
        e_wide, sl_wide = entree(100.0, 130.0), stop(100.0, 130.0, -1, 10.0, 0.1)
        self.assertFalse(valide(e_wide, sl_wide, 10.0, 0.1))
        self.assertIn("risque <= 0.75 * atr15", PINE)
        self.assertIn("risque >= risqueMin", PINE)

    def test_entree_sl_tp_et_prevision_ob_utilisent_les_memes_regles(self):
        self.assertIn("f_entreeOB(float bas, float haut, int sens) =>", PINE)
        self.assertIn("f_stopOB(float bas, float haut, int sens, float atr15) =>", PINE)
        self.assertIn("f_stopOBValide(float entree, float stop, float atr15) =>", PINE)
        self.assertIn("sens == -1 ? haut + marge : sens == 1 ? bas - marge : na", PINE)
        self.assertIn("float ex = f_entreeZone(bas, haut, sx, bl)", MOTEUR)
        self.assertIn("float sl = f_stopZone(bas, haut, sx, atr15, bl)", MOTEUR)
        self.assertIn("if bl and not f_stopOBValide(ex, sl, atr15)", MOTEUR)
        self.assertIn("m1Stop := cNeuf ? (cBloc ? f_stopOB(cB, cH, cS, atr15)", MOTEUR)
        self.assertIn("f_objectifs(pEnt, pStop, pSens, zb, zh, bl, obCibleBas, obCibleHaut)", MOTEUR)
        self.assertIn("repli1 = blocOB ? 1.01 : gainCible", PINE)
        self.assertIn("pasRepli = blocOB ? 1.0 : 1.5", PINE)
        self.assertIn("bool obstacleAvantR = false", PINE)
        self.assertIn("if blocOB and d > 0 and d < r", PINE)
        self.assertIn("if blocOB and nOB > 0", PINE)
        self.assertIn("bool distincte = (na(o1) or math.abs(v - o1) >= syminfo.mintick)", PINE)
        self.assertIn("tpBloque := bl and obstacleAvantR", MOTEUR)
        self.assertIn("Obstacle structurel ALIGN avant 1R : pas de TP propre", PINE)
        self.assertIn("array.from(vBD, vB240, vB60, vB15, vB5)", MOTEUR)
        self.assertIn("array.from(aBD, aB240, aB60, aB15, aB5)", MOTEUR)
        self.assertIn("bool ob = not na(pr) ? array.get(zt, pr) < 0 : false", PINE)
        self.assertIn("float entPr = not na(pr) ? f_entreeZone(pb, ph, cote, ob) : na", PINE)
        self.assertIn("float achEnt  = f_entreeZone(achBas, achHaut, 1, achTouches < 0)", PINE)
        self.assertIn("float shoEnt  = f_entreeZone(shoBas, shoHaut, -1, shoTouches < 0)", PINE)
        self.assertNotIn("f_stopOB5(", PINE)

    def test_tp_ob_veto_si_une_structure_est_avant_1r(self):
        def niveaux(entry, stop, sens, structures):
            risque = abs(entry - stop)
            distances = sorted(((v - entry) * sens, v) for v in structures if (v - entry) * sens > 0)
            if any(0 < d < risque for d, _ in distances):
                return None
            atteignables = [v for d, v in distances if d >= risque]
            if not atteignables:
                pas = risque
                return [entry + sens * risque * 1.01,
                        entry + sens * risque * 2.01,
                        entry + sens * risque * 3.01]
            resultat = atteignables[:3]
            while len(resultat) < 3:
                resultat.append(resultat[-1] + sens * risque)
            return resultat

        # LONG : une résistance interne avant 1R bloque le plan.
        self.assertIsNone(niveaux(100.0, 90.0, 1, [105.0, 115.0]))
        # SHORT : un support interne avant 1R bloque le plan.
        self.assertIsNone(niveaux(100.0, 110.0, -1, [97.0, 85.0]))
        # Si les prochaines structures sont atteignables, elles deviennent les TP.
        self.assertEqual(niveaux(100.0, 90.0, 1, [110.0, 125.0, 145.0]), [110.0, 125.0, 145.0])
        self.assertEqual(niveaux(100.0, 110.0, -1, [90.0, 80.0, 70.0]), [90.0, 80.0, 70.0])

    def test_identite_ob_conservee_pendant_le_retest_strict(self):
        self.assertIn("var bool  gOB   = false", MOTEUR)
        self.assertIn("gOB   := parM1 and (cBloc or m1OBPlan)", MOTEUR)
        self.assertIn("vOB   := strict and parM1 ? gOB : parM1 and (cBloc or m1OBPlan)", MOTEUR)
        self.assertIn("gOB   := false", MOTEUR)
        self.assertIn("bool vBloc = vOB", MOTEUR)

    def test_classement_compare_l_entree_reelle_et_non_le_bord_de_l_ob(self):
        def entree(bas, haut, sens):
            return bas + (haut - bas) * (0.75 if sens == -1 else 0.25)

        # SHORT : le bord bas de B est plus haut et l'ancien critere le preferait,
        # mais son prix d'entree interieur est plus bas : A est la meilleure vente.
        a_short, b_short = (100.0, 102.5), (100.3, 100.8)
        self.assertGreater(b_short[0], a_short[0] + 0.25)
        self.assertLess(entree(*b_short, -1), entree(*a_short, -1))

        # LONG miroir : le bord haut de B est plus bas et l'ancien critere le preferait,
        # mais son prix d'entree interieur est plus haut : A est le meilleur achat.
        a_long, b_long = (97.5, 100.0), (99.2, 99.7)
        self.assertLess(b_long[1], a_long[1] - 0.25)
        self.assertGreater(entree(*b_long, 1), entree(*a_long, 1))

        # Les deux niveaux de selection utilisent exactement la formule de l'entree du PLAN.
        self.assertIn("float entreeObRetenue = obTf != 0 ? f_entreeOB(oB, oH, dBloc) : na", MOTEUR)
        self.assertIn("entreeOB > entreeObRetenue + 0.25 * atr15", MOTEUR)
        self.assertIn("entreeOB < entreeObRetenue - 0.25 * atr15", MOTEUR)
        self.assertIn("math.abs(entreeOB - entreeObRetenue) <= 0.25 * atr15", MOTEUR)
        self.assertIn("f_entreeOB(oB, oH, dBloc)", MOTEUR)
        self.assertIn("f_entreeOB(cB, cH, cS)", MOTEUR)
        self.assertIn("math.abs(entreeObCandidate - entreeObRetenue) <= 0.25 * atr15", MOTEUR)

    def test_classement_gold_ne_garde_que_les_ob_avec_mini_sl_valide(self):
        def stop_valide(bas, haut, sens, atr, tick):
            entree = bas + (haut - bas) * (0.75 if sens == -1 else 0.25)
            stop = haut + max(3 * tick, 0.10 * atr) if sens == -1 else bas - max(3 * tick, 0.10 * atr)
            risque = abs(entree - stop)
            return risque >= max(3 * tick, 0.10 * atr) and risque <= 0.75 * atr

        self.assertTrue(stop_valide(100, 110, -1, 10, 0.1))
        self.assertFalse(stop_valide(100, 130, -1, 10, 0.1))
        self.assertTrue(stop_valide(100, 110, 1, 10, 0.1))
        self.assertFalse(stop_valide(100, 130, 1, 10, 0.1))
        self.assertIn("bool obStopBloque = false", MOTEUR)
        self.assertIn("obStopBloque := true", MOTEUR)

    def test_le_stop_ne_monte_qu_au_tp_2(self):
        self.assertIn("if vBloc\n                // OB 5 min : dès TP1, protection à BE ; dès TP2, le stop remonte à TP1.\n                brut := vT2 ? vObj : vT1 ? nz(vBE, vEnt) : na", MOTEUR)
        self.assertLess(MOTEUR.index("brut := vT2 ? vObj : vT1 ? nz(vBE, vEnt) : na"), MOTEUR.index("if not na(brut) and (brut - stopEff)"))
        self.assertIn("if nouveau and nbObj >= 2 and not vBloc and barstate.isconfirmed and not tousTp and vT1", MOTEUR)      # ses TP ne bougent pas

    def test_dessin_plan_et_pre_alerte_viennent_de_la_meme_liste_apres_les_decisions(self):
        ajout = MOTEUR.index("array.push(solT, -cTf)")
        self.assertGreater(ajout, MOTEUR.rindex("cE := 0"))
        self.assertGreater(ajout, MOTEUR.index("finPos  := stopTouche"))
        self.assertIn('n < 0 ? "OB " + (ut == 1440 ? "jour"', PINE)


class ToutesLesUnites(unittest.TestCase):
    def test_un_seul_moteur_lu_en_1_minute_par_toutes_les_unites(self):
        """17 h 50 : « une seule source de vérité sur toutes les unités de temps ». Graphique en 3 min : le sens 5 min à 4 h était vide."""
        self.assertEqual(PINE.count("f_moteur())"), 1)
        self.assertIn('Etat lu = request.security(syminfo.tickerid, "1", f_moteur())', PINE)
        self.assertIn("int d240 = etat.d240", PINE)
        self.assertIn('= request.security(syminfo.tickerid, "3", f_dir())', PINE)


class Telegram(parcours.ParcoursEntree):
    def test_pre_alerte_du_bloc_recue_btc_et_or_achat_et_short(self):
        for n, (tk, m, sens, mot, bas, haut) in enumerate((("CRYPTO:BTCUSD", "BTCUSD", "SHORT", "VENTE (short)", 48361.4, 48420.7), ("CRYPTO:BTCUSD", "BTCUSD", "LONG", "ACHAT (long)", 47576.31, 47620.03),
                                                           ("FOREXCOM:XAUUSD", "XAUUSD", "SHORT", "VENTE (short)", 3596.07, 3600.14), ("FOREXCOM:XAUUSD", "XAUUSD", "LONG", "ACHAT (long)", 3587.2, 3590.3))):
            avant = len(self.envois)
            ref = f"{'BTC' if 'BTC' in m else 'OR'}-261228-18{n}0"
            self.alerte("ZONE_APPROCHEE", tk, self.T0 + (1 + n * 20) * 60_000, sens=sens, scenario=ref, zone_low=bas, zone_high=haut, texte=(
                f"🎯 ZONE PROCHE — {mot} — {m} · Zone  {bas} - {haut}   (bloc 5 min) · Entree visee  {haut if sens == 'LONG' else bas}   (bord de la zone) · SL prevu  1.00"
                " · Prix  2.00, a 0.50 de la zone · Avis  rien ne bloque, j'attends le rebond confirme · Ce n'est PAS une entree : attends ENTRY READY."))
            self.assertEqual(len(self.envois), avant + 1, m + sens)
            self.assertIn("PRÉ-ALERTE", self.envois[-1])

    def test_position_complete_du_bloc_jusqu_au_tp3_achat_et_short(self):
        """18 h 37 : « l'entrée est validée sur Telegram, pareil pour les TP, le commentateur jusqu'à la fin, BTC et Gold ». Vrai relais, vrai pont, vrai robot."""
        self.abonnes = ["7"]
        for n, (tk, m, s, e, r) in enumerate((("CRYPTO:BTCUSD", "BTC", -1, 48361.4, 140.0), ("FOREXCOM:XAUUSD", "GOLD", -1, 3596.17, 6.7),
                                              ("CRYPTO:BTCUSD", "BTC", 1, 47620.0, 140.0), ("FOREXCOM:XAUUSD", "GOLD", 1, 3590.3, 6.7))):
            with self.subTest(marche=m, sens=s):
                self.envois, self.recus_abonnes = [], []
                t, ref = self.T0 + n * 7_200_000, f"{'BTC' if m == 'BTC' else 'OR'}-261228-19{n}0"
                sl, tp = round(e - s * r, 2), [round(e + s * k * r, 2) for k in (1.01, 2, 3)]
                j = dict(sens="LONG" if s == 1 else "SHORT", scenario=ref, position=str(t), entry=e, sl=sl)
                self.alerte("PLAN", tk, t, **j, tp1=tp[0], tp2=tp[1], tp3=tp[2])
                self.assertIn("ENTRY READY", self.envois[-1])
                for x in [e, sl] + tp:
                    self.assertIn(parcours.src._px(x), self.envois[-1])
                self.alerte("TP1", tk, t + 60_000, **j, tp1=tp[0])
                self.alerte("TP2", tk, t + 120_000, **j, tp2=tp[1])
                self.alerte("STOP_DEPLACE", tk, t + 180_000, **j, stop_suiveur=tp[0])
                self.assertIn(parcours.src._px(tp[0]), self.envois[-1])
                self.alerte("TP3", tk, t + 240_000, **j, tp3=tp[2])
                self.alerte("PLAN_EFFACE", tk, t + 300_000, scenario=ref, position=j["position"], texte=f"🏁 DERNIER TP ATTEINT, SORS — X · Sortie  {tp[2]}")
                self.assertEqual(len(self.envois), 6, self.envois)
                self.assertEqual(len(self.recus_abonnes), 6)      # le VIP reçoit la même suite
                self.assertIsNone(self.etat["agenda_positions"][m]["pos"])
                self.etat["tableau_source"][m]["dernier_ms"] = self.etat["tableau_source"][m]["stop_ms"] = 0      # quatre positions en deux secondes : l'ecart minimal ne compte pas ici


if __name__ == "__main__":
    unittest.main()
