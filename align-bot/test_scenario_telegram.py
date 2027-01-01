"""Adel, 1er janvier 2027, 13 h 25 : « je reveux la meme mise en page, en savoir plus [...] avec le meme design ». Le message du scenario passe
par le robot ACTUEL, sans regle nouvelle : bloc TradingView, bloc TopStep, puis le detail replie."""
import time
import unittest

import align_tableau_source as src

LU = "🧭 M1 ▼ 26 SURVENDU, M3 ▼ 28 SURVENDU, M5 ▼ 29 SURVENDU\n🧭 M15 ▼ 30 SURVENDU, H1 ▼ 47, H4 ▲ 52"
NIVEAUX = ("📍 Entrée visée  49400.01\n🛑 SL prévu  49304.18\n🎯 TP 1 prévu  49582.54\n🎯 TP 2 prévu  49726.28\n🎯 TP 3 prévu  49870.02\n"
           "🏦 TopStep : entrée 49585, SL 49490, TP 49770 / 49910 / 50055\n")
MVT = ("REPLI A LA BAISSE EN COURS : 190.49 depuis 49588.49\n🕯 Fini si une bougie 1 min ferme au-dessus de 49488.19\n"
       "Arret probable 49400.01, surcharge\n")
RETEST = ("🔎 RETEST SHORT : 49582.54 (order block 15 min)\n🔎 RETEST LONG : 49400.01 (order block 15 min)\n"
          "🔎 Zone SHORT : 49312.90 - 49400.01, 50 % 49356.46\n🕯 Declencheur : cloture 1 min au-dessus de 49400.01\n")


def texte(titre, sens="LONG", niveaux=NIVEAUX):
    return (f"{titre} — BTCUSD  49397.00  (TopStep 49580)\n" + ("🟩 ACHAT (long)" if sens == "LONG" else "🟥 VENTE (short)") + f" possible\n{niveaux}{MVT}"
            "👉 Pas de LONG pendant ce mouvement.\n⏳ Il manque : declencheur, 3 et 5 min LONG, RSI 5 et 15 min a 30 ou moins, signal du moteur\n"
            f"⛔ Zone repere : ALIGN n'entre pas seul\n{RETEST}{LU}")


def evt(event, t, heure, **k):
    p = {"source": "ALIGN_TABLEAU", "moteur": src.version_attendue(), "event": event, "tickerid": "CRYPTO:BTCUSD", "interval": "1",
         "bar_time": str(heure - 60_000), "jour": 0, "h1": 0, "atr15": 100.0, "sens": "LONG", "texte": t.replace("\n", " · "), **k}
    e, erreur = src.normaliser(p, heure)
    assert erreur is None, erreur
    return e


def rendu(e):
    return src.rendu_telegram("\n".join(src.lignes_message(e)))


class ScenarioTelegram(unittest.TestCase):
    def setUp(self):
        self.t = int(time.time() * 1000)

    def test_meme_mise_en_page_que_les_pre_alertes(self):
        m = rendu(evt("PREPARATION", texte("👆 ZONE TOUCHEE, RETEST LONG"), self.t))
        visible, replie = m.split("<blockquote expandable>")
        for x in ("📈 <b>TradingView</b>\n📍 Entrée visée : <b>49400.01</b>\n🛑 SL prévu : <b>49304.18</b>\n🎯 TP 1 prévu : <b>49582.54</b>",
                  "🏦 <b>TopStep</b>\n📍 Entrée visée : <b>49585</b>\n🛑 SL prévu : <b>49490</b>\n🎯 TP 1 prévu : <b>49770</b>",
                  "REPLI A LA BAISSE EN COURS", "Arret probable 49400.01", "⏳ Il manque", "N'entre pas encore"):
            self.assertIn(x, visible)
        for x in ("🧠 En savoir plus", "RETEST LONG : 49400.01", "RETEST SHORT : 49582.54", "Declencheur", "Fini si une bougie", "M15 ▼ 30", "H4 ▲ 52"):
            self.assertIn(x, replie)
        self.assertNotIn("ENTRE TOUT DE SUITE", m)

    def test_niveau_suivant_et_dollar_arrivent_entiers(self):
        t = texte("👆 ZONE TOUCHEE, RETEST LONG").replace(MVT, "") + "\n↕ Si ca pousse : 49582.54 en haut, 49312.90 en bas\n💵 Dollar ▼ 38, confirme"
        self.assertLessEqual(len(t.replace("\n", " · ")), 900)
        m = rendu(evt("PREPARATION", t, self.t))
        for x in ("Si ca pousse : 49582.54 en haut, 49312.90 en bas", "Dollar ▼ 38, confirme"):
            self.assertIn(x, m)

    def test_entree_test_annoncee_et_finie_sans_jamais_ouvrir_de_position(self):
        bilan = "👉 Aucun ordre reel, ALIGN n'est pas entre.\n🧪 Bilan TEST : 3 trades, 2 gagnants, 412.50 pts"
        m = {}
        for i, (quoi, niv) in enumerate((("ENTREE", NIVEAUX), ("STOP DEPLACE", NIVEAUX), ("TP 1 ATTEINT", NIVEAUX), ("CONSERVE, SIMPLE REPLI", NIVEAUX), ("TP 4 ATTEINT", NIVEAUX), ("TERMINE, GAIN 210.40 pts", ""))):
            t = f"🧪 TEST LONG, {quoi} — BTCUSD  49397.00  (TopStep 49580)\n🟩 ACHAT (long)\n{niv}🎯 TP 2 vise : 49726.28, tant que le SL n'est pas touche.\n{bilan}"
            self.assertLessEqual(len(t.replace("\n", " · ")), 900)
            e = evt("PREPARATION", t, self.t + i * 60_000)
            self.assertEqual(src.decider(m, e, self.t), (True, "ok"), quoi)
            src.valider_envoi(m, e, self.t)
            r = rendu(e)
            for x in ("TEST LONG", quoi.replace("ENTREE", "ENTRÉE").replace("DEPLACE", "DÉPLACÉ"), "Aucun ordre reel", "Bilan TEST"):
                self.assertIn(x, r)
            self.assertNotIn("ENTRE TOUT DE SUITE", r)
            print(r) if i in (0, 3) else None
        self.assertFalse([k for k in m if "position" in str(k).lower()])

    def test_entree_breaker_block_puis_direct_puis_tp_arrivent_dans_l_ordre(self):
        """18 h 36 : pre-alerte, entree validee, commentateur jusqu'a la fin, conseil de conserver. Passe par le vrai code du robot."""
        m, niveaux = {}, dict(entry=49272.67, sl=49404.0, tp1=49110.0, tp2=48930.0, tp3=48720.0)
        pos = {"annoncee": True, "sens": "SHORT"}
        entree = ("✅ ENTRY READY, ENTREE CONFIRMEE — BTCUSD  VENTE\n👉 ENTRE TOUT DE SUITE, au prix du marche"
                  "\nEntree  49272.67  (TopStep 49465)\nStop  49404.00  (TopStep 49596)\nTP 1  49110.00  (TopStep 49302)\nTP 2  48930.00  (TopStep 49122)\nTP 3  48720.00  (TopStep 48912)\n🔎 Ecart VT Markets  56.1\n🔎 Pourquoi : order block 15 min 49260.10 / 49402.00 touche, confirme en 1 min\n🧭 3 min BAISSE, 5 min neutre. RSI 5 min 61, 15 min 66")
        direct = (f"🎙 EN DIRECT — BTCUSD  VENTE  49090.00  (TopStep 49282)\nEn gain de +182.67 pts depuis l'entree\n{LU}\nLe mouvement continue dans ton sens.\n"
                  "🎯 Prochain TP 2 : 48930.00  (TopStep 49122)\nStop en place  49260.00  (TopStep 49452)")
        for i, (ev, texte_ev, p) in enumerate((("PREPARATION", texte("👀 PRE-ALERTE, RETEST SHORT", "SHORT"), None), ("PLAN", entree, None), ("PROGRESSION", direct, pos))):
            e = evt(ev, texte_ev, self.t + i * 60_000, sens="SHORT", **({} if ev == "PREPARATION" else niveaux))
            self.assertEqual(src.decider(m, e, self.t + i * 60_000, position=p), (True, "ok"), ev)
            src.valider_envoi(m, e, self.t + i * 60_000)
            r = rendu(e)
            self.assertLessEqual(len(texte_ev.replace("\n", " · ")), 900)
            print(r, "\n-----") if ev != "PREPARATION" else None
            if ev == "PLAN":
                self.assertIn("49272.67", r)
                self.assertIn("order block 15 min", r)
            if ev == "PROGRESSION":
                self.assertIn("Prochain TP 2", r)

    def test_entree_or_avec_sl_serre_acceptee_par_le_robot(self):
        """1er janvier, 22 h : SL de 4 points pour un ATR de 8. Refuse (« stop trop serre ») sans la declaration order block, annonce avec."""
        plan = ("✅ ENTRY READY, ENTREE CONFIRMEE — XAUUSD  VENTE\n👉 ENTRE TOUT DE SUITE, au prix du marche"
                "\nEntree  3578.80  (TopStep 3590.40)\nStop  3582.80  (TopStep 3594.40)\nTP 1  3570.50  (TopStep 3582.10)")
        k = dict(sens="SHORT", tickerid="OANDA:XAUUSD", atr15=8.0, entry=3578.80, sl=3582.80, tp1=3570.50, tp2=3560.0, tp3=3549.8)
        self.assertIn("REFUSÉ", rendu(evt("PLAN", plan, self.t, **k)))
        r = rendu(evt("PLAN", plan, self.t, ob=True, **k))
        self.assertNotIn("REFUSÉ", r)
        self.assertIn("3578.80", r)
        self.assertIn("3582.80", r)

    def test_un_seul_tp_vise_un_seul_tp_annonce(self):
        """21 h 04 : « si tu vises un seul TP, tu marques un seul TP »."""
        n = "📍 Entrée visée  48988.20\n🛑 SL prévu  48863.94\n🎯 TP 1 prévu  49230.04\n🏦 TopStep : entrée 49175, SL 49050, TP 49415\n"
        r = rendu(evt("PREPARATION", texte("👀 PRE-ALERTE, RETEST LONG", niveaux=n), self.t))
        print(r)
        for x in ("48988.20", "48863.94", "49230.04", "49175", "49050", "49415"):
            self.assertIn(x, r)
        self.assertNotIn("TP 2", r)

    def test_le_relais_ne_coupe_rien(self):
        """Limite de 900 caracteres du relais et du robot, avec les textes les plus longs."""
        self.assertLessEqual(len(texte("👀 PRE-ALERTE, RETEST SHORT", "SHORT").replace("\n", " · ")), 900)

    def test_pre_alerte_puis_retest_puis_repli_sont_tous_envoyes(self):
        m = {}
        for i, titre in enumerate(("👀 PRE-ALERTE, RETEST LONG", "👆 RETEST EN COURS, LONG", "✅ RETEST CONFIRME, LONG", "📉 REPLI A LA BAISSE EN COURS", "❌ SCENARIO INVALIDE, LONG")):
            e = evt("PREPARATION", texte(titre, niveaux="" if "INVALIDE" in titre else NIVEAUX), self.t + i * 60_000)
            self.assertEqual(src.decider(m, e, self.t), (True, "ok"), titre)
            src.valider_envoi(m, e, self.t)
            self.assertEqual(src.decider(m, e, self.t), (False, "doublon"))

    def test_le_direct_est_envoye_pendant_une_position_et_jamais_sans_elle(self):
        e = evt("PROGRESSION", f"🎙 EN DIRECT — BTCUSD  ACHAT  49500.00  (TopStep 49700)\nEn gain de +45.00 pts depuis l'entree\n{LU}\nLe mouvement continue dans ton sens.\n"
                               "🎯 Prochain TP 1 : 49700.00  (TopStep 49900)\nStop en place  49400.00  (TopStep 49600)", self.t, entry=49455.0, sl=49400.0)
        self.assertEqual(src.decider({}, e, self.t), (False, "suivi_sans_position"))
        self.assertEqual(src.decider({}, e, self.t, position={"annoncee": True, "sens": "LONG"}), (True, "ok"))
        visible, replie = rendu(e).split("<blockquote expandable>")
        for x in ("49500.00", "49700", "49900", "49600", "+45.00"):
            self.assertIn(x, visible)
        self.assertIn("M15 ▼ 30", replie)


if __name__ == "__main__":
    unittest.main()
