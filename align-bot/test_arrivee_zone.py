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
        self.assertIn("    float ent = autre ? (sz == 1 ? v1Bas : a1Haut) : sz == 1 ? hz : bz\n", PINE)      # contre la 4 h : prix du sens de la 4 h

    def test_4_h_contre_prevenu_mais_sans_promettre_d_entree(self):
        contre = self.TEXTE.replace("Avis  rien ne bloque, j'attends le rebond confirme", "Avis  la 4 h est CONTRE, pas d'entree tant qu'elle ne change pas")
        self.assertNotEqual(contre, self.TEXTE)
        for sens in ("LONG", "SHORT"):
            lignes = src.lignes_message(arrivee(0, bar=1, sens=sens, texte=contre))
            self.assertIn("⛔ Pas d'entrée pour l'instant : la 4 h est contre. Surveille seulement.", lignes)
            self.assertFalse(any("Entrée possible seulement" in x for x in lignes))

    def test_contre_la_4_h_les_prix_sont_ceux_de_la_tendance(self):
        """28 décembre 14 h 18 : « si la tendance est baissière, il faut qu'on cherche des positions à la baisse, là ça porte à confusion »."""
        top = "TopStep  entree 3627.7, SL 3636.6, TP 3614.1 / 3605.0 / 3594.9 · "
        for sens, titre, pas, cherche, mot, tendance in (
                ("LONG", "ACHAT (long)", "⛔ Pas d’achat ici : la tendance 4 h est en BAISSE", "🟥 On cherche une VENTE (short), à la prochaine zone :", "VENTE (short)", "No buy here: the 4h trend is DOWN"),
                ("SHORT", "VENTE (short)", "⛔ Pas de vente ici : la tendance 4 h est en HAUSSE", "🟩 On cherche un ACHAT (long), à la prochaine zone :", "ACHAT (long)", "No sell here: the 4h trend is UP")):
            for etat in ("", "Etat  zone touchee · "):
                texte = (f"{'👆 ZONE TOUCHEE' if etat else '🎯 ZONE PROCHE'} — {titre} — XAUUSD · {etat}Zone  3581.01 - 3589.60   (15 min) · Cherche  {mot} · Entree visee  3615.04   (bord de la zone) · "
                         f"SL prevu  3623.90 · TP 1 prevu  3601.36 · TP 2 prevu  3592.30 · TP 3 prevu  3582.26 · {top}Declencheur  valide si cloture 1 min au-dessus de 3600.15, entree a la cloture de cette bougie · "
                         "Prix  3589.50, a 0.00 de la zone · Unites  5m ▼  15m ▼  1h ▼  4h ▼  J ▼  S ▼ · RSI  5 min 38, 15 min 37, 1 h 38, 4 h 41 · "
                         "Retournement RSI  5 min 100 %, 15 min 89 %, 1 h 85 %, 4 h 89 % · Avis  la 4 h est CONTRE, pas d'entree tant qu'elle ne change pas · Ce n'est PAS une entree : attends ENTRY READY.")
                self.assertLess(len(texte), 900)      # le relais coupe à 900
                lignes = src.lignes_message(arrivee(0, bar=1, sens=sens, texte=texte, zone_low=3581.01, zone_high=3589.60))
                self.assertEqual(lignes[1:3], [pas, cherche])
                self.assertFalse(any("possible" in x or "Déclencheur" in x for x in lignes), lignes)
                self.assertEqual(lignes[-1], "N'entre pas encore : attends le message d'entrée.")
                rendu = src.rendu_telegram("\n".join(lignes))
                visible = rendu.split("<blockquote")[0]
                for prix in ("3615.04", "3623.90", "3601.36", "3592.30", "3582.26", "3627.7", "3636.6", "3614.1"):
                    self.assertIn(f"<b>{prix}</b>", visible)
                self.assertNotIn("3581.01", visible)      # la zone touchée est dans « En savoir plus »
                anglais = src.en_anglais("\n".join(lignes))
                self.assertIn(tendance, anglais)
                self.assertNotRegex(anglais, "cherche|tendance|prochaine")

    def test_l_ecran_montre_le_plan_du_sens_de_la_4_h(self):
        self.assertIn("if not na(pr) and nz(d240) != -cote and (pd <= arrPortee or nz(d240) == cote) and f_roleZone(pb, ph) == cote", PINE)
        self.assertIn("else if pS == cote and not pAnnule", PINE)      # 14 h 23 : un plan annulé ne reste plus affiché
        self.assertIn('"SHORT  (4 h en BAISSE)"', PINE)
        self.assertIn("if tS != 0 and not na(tN) and not contre", PINE)

    def test_150_points_sur_btc_et_9_sur_l_or(self):
        self.assertIn("float arrPortee = estBtc ? 150.0 : estOr ? 9.0 : arrDistMaxi * atr15", PINE)

    def test_niveaux_calcules_par_le_moteur_avec_la_fonction_du_plan(self):
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertIn("[p1, p2, p3] = f_objectifs(ex, sl, float(sx), zb, zh)", moteur)
        self.assertIn("rsi5, rsi15, prS, pr1, pr2, pr3, cE, cS, cB, cH, cC, dH1, dL1, dMeche, rsi60, rsi240, rsiD, int(d1), rsi1, rt1, rt5, rt15, rt60, rt240, rtJ, int(bg15), int(bg60), int(bg240), int(bgJ), int(bg1), int(bg5), qN, qG, qP, qL, tVendu, tAchete, vives ? array.copy(solC) : na) : na", moteur)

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


if __name__ == "__main__":
    unittest.main()
