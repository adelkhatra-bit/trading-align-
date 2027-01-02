"""Arrivée sur zone : le prix est au bord, la pré-alerte part, alignée sur la zone. Passe par la vraie réception."""
import pathlib
import unittest

import align_tableau_source as src
from test_prealerte_utile import T, recu

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
ACHAT = ("🎯 ARRIVEE SUR ZONE — ACHAT (long) — BTCUSD · Zone  49049.10 - 49133.20   (15 rebonds) · "
         "Entree alignee  49133.20   (bord de la zone) · Prix  49154.00, a 20.80 de la zone · "
         "Unites  5m ▼  15m —  1h —  4h ▲  J —  S — · RSI  5 min 41, 15 min 47 · "
         "Avis  rien ne bloque, j'attends le rebond confirme · Ce n'est PAS une entree : attends ENTRY READY.")


def arrivee(minute=0, **x):
    return recu(minute, **{"sens": "LONG", "texte": ACHAT, "zone_low": 49049.1, "zone_high": 49133.2, **x})


def approche(minute=0, **x):
    return recu(minute, **{"sens": "LONG", "zone_low": 49049.1, "zone_high": 49133.2, **x})


class Message(unittest.TestCase):
    def test_entree_alignee_unites_rsi_et_avis(self):
        m = "\n".join(src.lignes_message(arrivee()))
        for attendu in ("zone d’achat", "Zone : 49049.10 - 49133.20", "Entrée alignée : 49133.20", "Unités : 5m ▼",
                        "RSI : 5 min 41, 15 min 47", "rien ne bloque", "N'entre pas encore"):
            self.assertIn(attendu, m)
        self.assertNotIn("Stop", m)
        self.assertNotIn("ENTRY READY", m)

    def test_vente(self):
        m = "\n".join(src.lignes_message(arrivee(sens="SHORT")))
        self.assertIn("zone de vente", m)
        self.assertIn("VENTE (short)", m)


class PlanPrevu(unittest.TestCase):
    """Adel, 27 décembre : la pré-alerte part 200 à 300 points avant, avec l'entrée, le SL et les TP visés."""
    TEXTE = ("🎯 ARRIVEE SUR ZONE — ACHAT (long) — BTCUSD · Zone  48503.17 - 48806.51   (1 h) · Entree visee  48806.51   (bord de la zone) · "
             "SL prevu  48491.40 · TP 1 prevu  49244.81 · TP 2 prevu  49379.45 · TP 3 prevu  49502.35 · "
             "Declencheur  valide si cloture 1 min au-dessus de 49190.20, puis retour au bord de la zone · Prix  49050.00, a 243.49 de la zone · "
             "Unites  5m ▼  15m ▼  1h —  4h ▲  J —  S ▼ · RSI  5 min 41, 15 min 47 · Avis  rien ne bloque, j'attends le rebond confirme · "
             "Ce n'est PAS une entree : attends ENTRY READY.")

    def test_message_complet_et_jamais_un_ordre(self):
        self.assertLess(len(self.TEXTE), 600)      # le relais coupe a 600 caracteres
        m = "\n".join(src.lignes_message(arrivee(texte=self.TEXTE, zone_low=48503.17, zone_high=48806.51)))
        for x in ("se rapproche d’une zone d’achat", "Entrée visée : 48806.51", "SL prévu : 48491.40", "TP 1 prévu : 49244.81",
                  "TP 3 prévu : 49502.35", "Déclencheur : valide si cloture 1 min au-dessus de 49190.20", "N'entre pas encore"):
            self.assertIn(x, m)
        self.assertNotIn("ENTRY READY", m)

    def test_prix_topstep_et_condition_de_contact(self):
        """Adel, 27 decembre : « comment ca se fait qu'il n'a pas dit l'entree sur TopStep pour les utilisateurs ? »"""
        top = "TopStep  entree 49105, SL 48790, TP 49545 / 49680 / 49800 · "
        texte = self.TEXTE.replace("Declencheur", top + "Declencheur")
        self.assertLess(len(texte), 600)
        lignes = src.lignes_message(arrivee(texte=texte, zone_low=48503.17, zone_high=48806.51))
        self.assertTrue(any(x.startswith("🏦 TopStep : entr") and "49105, SL 48790, TP 49545 / 49680 / 49800" in x for x in lignes), lignes)
        self.assertIn("⚠️ Entrée possible seulement si le prix touche 48806.51, ou s'il laisse 2 mèches juste avant.", lignes)
        self.assertIn("Entry possible only if price touches 48806.51, or leaves 2 wicks just before it.", src.en_anglais("\n".join(lignes)))
        self.assertIn('"\\nTopStep  entree " + f_top(ent)', PINE)
        self.assertIn("float ent = f_entreeZone(bz, hz, sz, ut < 0)", PINE)

    def test_4_h_contre_prevenu_mais_sans_promettre_d_entree(self):
        contre = self.TEXTE.replace("Avis  rien ne bloque, j'attends le rebond confirme", "Avis  la 4 h est CONTRE, pas d'entree tant qu'elle ne change pas")
        self.assertNotEqual(contre, self.TEXTE)
        for sens in ("LONG", "SHORT"):
            lignes = src.lignes_message(arrivee(0, bar=1, sens=sens, texte=contre))
            self.assertIn("⛔ Pas d'entrée pour l'instant : la 4 h est contre. Surveille seulement.", lignes)
            self.assertFalse(any("Entrée possible seulement" in x for x in lignes))

    def test_l_ecran_montre_le_plan_du_sens_de_la_4_h(self):
        self.assertIn("float entPr = not na(pr) ? f_entreeZone(pb, ph, cote, ob) : na", PINE)
        self.assertIn("if not na(pr) and f_allumee(cote, pr) and pd <= math.min(arrPortee, math.abs(array.get(z1, pr) - entPr)) and f_roleZone(pb, ph) == cote", PINE)
        self.assertIn("else if pS == cote and not pAnnule", PINE)      # 14 h 23 : un plan annulé ne reste plus affiché
        self.assertIn('"SHORT  (4 h en BAISSE)"', PINE)
        self.assertIn("float achEnt  = f_entreeZone(achBas, achHaut, 1, achTouches < 0)", PINE)
        self.assertIn("float shoEnt  = f_entreeZone(shoBas, shoHaut, -1, shoTouches < 0)", PINE)
        self.assertIn("if tS != 0 and not na(tN) and not loin", PINE)

    def test_50_points_sur_btc_et_3_sur_l_or(self):
        self.assertIn("float arrPortee = estBtc ? 50.0 : estOr ? 3.0 : arrDistMaxi * atr15", PINE)      # 28 décembre 18 h 52 : entrée à 3596, « la préalerte, tu l'envoies à 3593 »

    def test_niveaux_calcules_par_le_moteur_avec_la_fonction_du_plan(self):
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertIn("[p1, p2, p3, obstacleAvantR] = f_objectifs(ex, sl, float(sx), zb, zh, bl, obCibleBas, obCibleHaut)", moteur)
        self.assertIn("rsi5, rsi15, prS, pr1, pr2, pr3, cE, cS, cB, cH, cC, dH1, dL1, dMeche, rsi60, rsi240, rsiD, int(d1), rsi1, rt1, rt5, rt15, rt60, rt240, rtJ, int(bg15), int(bg60), int(bg240), int(bgJ), int(bg1), int(bg5), qN, qG, qP, qL, tVendu, tAchete, vives ? array.copy(solC) : na, m1ObAB, m1ObAH, m1ObVB, m1ObVH, int(dxyH4), aB5, aH5, vB5, vH5) : na", moteur)

    def test_le_plan_prevu_disparait_des_qu_un_plan_ou_une_position_existe(self):
        self.assertIn("if voirZones and solide and vSens == 0 and not gOn\n", PINE)


class Diffusion(unittest.TestCase):
    def test_part_meme_juste_apres_l_approche_de_la_meme_zone(self):
        memoire = {}
        src.valider_envoi(memoire, approche(0, bar=1), T)
        self.assertEqual(src.decider(memoire, arrivee(3, bar=2), T + 180_000), (True, "ok"))

    def test_rappel_au_bout_d_une_heure_le_cas_du_27_decembre(self):
        """Zone 15 min annoncee a 1 h 51, prix parti a 49 350 puis revenu a 3 h 19 : rien n'etait arrive sur Telegram."""
        memoire = {}
        src.valider_envoi(memoire, arrivee(0, bar=1, zone_low=48934.36, zone_high=49046.64), T)
        self.assertEqual(src.decider(memoire, arrivee(88, bar=2, zone_low=48930.68, zone_high=49050.32), T + 88 * 60_000), (True, "ok"))
        self.assertEqual(src.decider(memoire, arrivee(20, bar=3, zone_low=48930.68, zone_high=49050.32), T + 20 * 60_000), (False, "arrivee_deja_annoncee"))

    def test_le_graphique_exige_que_le_prix_se_soit_eloigne(self):
        self.assertIn("(array.get(arrVuLoin, i) ? 0.5 : 4) * 3600000", PINE)
        self.assertIn(">= 1.5 * arrPortee\n            array.set(arrVuLoin, i, true)", PINE)
        for op in ("array.push(arrVuLoin, false)", "array.shift(arrVuLoin)"):      # les quatre listes avancent ensemble
            self.assertEqual(PINE.count(op), 2)      # approche et contact

    def test_une_seule_fois_par_zone_puis_a_nouveau_apres_4_heures(self):
        memoire = {}
        src.valider_envoi(memoire, arrivee(0, bar=1), T)
        self.assertEqual(src.decider(memoire, arrivee(20, bar=2), T + 1_200_000), (False, "arrivee_deja_annoncee"))
        self.assertTrue(src.decider(memoire, arrivee(241, bar=3), T + 241 * 60_000)[0])

    def test_ne_retient_ni_l_approche_suivante_ni_la_preparation(self):
        memoire = {}
        src.valider_envoi(memoire, arrivee(0, bar=1), T)
        self.assertNotIn("pre_ms", memoire["BTC"])
        self.assertTrue(src.decider(memoire, approche(1, bar=2, zone_low=48000.0, zone_high=48100.0), T + 60_000)[0])
        self.assertTrue(src.decider(memoire, recu(2, event="PREPARATION", bar=3, sens="LONG", texte="PRE-ALERTE · Entree prevue 49133.20"), T + 120_000)[0])


class Graphique(unittest.TestCase):
    def bloc(self):
        return PINE.split("// ═══ ARRIVEE SUR ZONE ═══")[1].split("// Adel, 25 decembre : « sur le visuel")[0]

    def test_btc_et_or_au_bord_et_de_la_bonne_couleur(self):
        b = self.bloc()
        for x in ("bonneUT and solide and", "float arrDistMaxi = 0.25", "== 1\n", "== -1\n", "f_texteZone(arrSens, arrBas, arrHaut, arrRang,", "barstate.isconfirmed"):
            self.assertIn(x, b)

    def test_ajout_pur_aucune_decision_du_moteur(self):
        moteur = PINE.split("f_moteur() =>")[1].split("type Etat")[0] if "type Etat" in PINE.split("f_moteur() =>")[1] else PINE.split("f_moteur() =>")[1].split("Etat etat = ")[0]
        self.assertNotIn("arrSens", moteur)
        self.assertNotIn("zoneArrivee", moteur)
        self.assertNotRegex(self.bloc(), r"\b(pEnt|pStop|gEnt|vEnt|vStop)\b\s*:=")

    def test_jamais_d_entree_sans_zone(self):
        self.assertIn("if na(orB)", PINE)
        self.assertIn("bool cassureActive = entrerCassure and not estBtc and not estOr", PINE)

    def test_avis_gold_reflete_le_filtre_h1_h4_m5_et_le_daily(self):
        self.assertIn('estOr and regGrosses == 0 and nz(d60) != sz ? "1 h " + f_mot(d60)', PINE)
        self.assertIn('estOr and regGrosses == 0 and nz(d240) != sz ? "4 h " + f_mot(d240)', PINE)
        self.assertIn('estOr and regGrosses == 0 and nz(d5) != sz ? "5 min " + f_mot(d5)', PINE)
        self.assertIn('estOr and refuserContre and nz(dD) == -sz', PINE)
        self.assertIn('"filtre valide, j\'attends le rebond confirme"', PINE)

        def avis(side, h1, h4, m5, daily, surcharge=False):
            if surcharge:
                return "RSI"
            if h1 != side:
                return "H1"
            if h4 != side:
                return "H4"
            if m5 != side:
                return "M5"
            if daily == -side:
                return "DAILY"
            return "VALID"
        # Cas réel du message GOLD 15:31 : H1/H4 neutres, M5 haussier, short interdit.
        self.assertEqual(avis(-1, 0, 0, 1, -1), "H1")
        self.assertEqual(avis(-1, -1, 0, -1, -1), "H4")
        self.assertEqual(avis(-1, -1, -1, -1, 1), "DAILY")
        self.assertEqual(avis(-1, -1, -1, -1, -1), "VALID")


if __name__ == "__main__":
    unittest.main()
