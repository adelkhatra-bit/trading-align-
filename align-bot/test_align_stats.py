"""Statistiques des positions du TABLEAU : TP, stops et stops suiveurs comptés tout seuls, visibles par tous (Adel, 24/12/2026)."""
import os, re, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab
import align_stats as st
import align_tableau_source as src

PINE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_TABLEAU.pine"), encoding="utf-8").read()
T0 = st.DEPUIS + 600


def evt(nom, t, marche="GOLD", sens="SHORT", texte="", **k):
    return {"evenement": nom, "marche": marche, "sens": sens, "id": f"{marche}|{nom}|{t * 1000}", "texte": texte, "recu_ms": t * 1000, "moteur": src.version_attendue(), **k}


def jouer(*evts):
    s = st.nouveau()
    for e in evts:
        st.suivre(s, e)
    return s


def position(sortie, motif="STOP TOUCHE", marche="GOLD", avant=(), entry=3600.0):
    suivis = []
    for i, nom in enumerate(avant):
        champs = {"stop_suiveur": entry + 5.0} if nom == "STOP_DEPLACE" else {}
        if nom in ("TP1", "TP2", "TP3"):
            champs[nom.lower()] = entry - 10.0 * int(nom[-1])
        suivis.append(evt(nom, T0 + 60 * (i + 1), marche, **champs))
    plan = evt("PLAN", T0, marche, entry=entry, sl=entry + 10.0,
               tp1=entry - 10.0, tp2=entry - 20.0, tp3=entry - 30.0)
    return jouer(plan, *suivis, evt("PLAN_EFFACE", T0 + 900, marche,
                                    texte=f"{motif} — Sortie  {sortie}",
                                    solde=["SHORT", entry]))


class Comptage(unittest.TestCase):
    def test_migration_des_positions_legacy_recompte_un_ou_deux_tp(self):
        for objectifs, attendu in (
            ({"tp1": 3590.0}, 1),
            ({"tp1": 3590.0, "tp2": 3580.0}, 2),
        ):
            with self.subTest(attendu=attendu):
                position_legacy = {
                    "sens": "SHORT", "entry": 3600.0, "sl": 3610.0, "stop": 3610.0,
                    "tp": 0, "barre": T0, "position": "1798286400000",
                    "tickerid": "FOREXCOM:XAUUSD", "moteur": src.version_attendue(),
                    **objectifs,
                }
                etat = {"agenda_positions": {"GOLD": {"pos": position_legacy}}}
                self.assertTrue(st.migrer(etat))
                ouverte = etat["stats_tableau"]["ouvertes"]["GOLD"]
                self.assertEqual(ouverte["tp_total"], attendu)
                fermee = st._fermer(etat["stats_tableau"], "GOLD", 3580.0, "tp", T0 + 900)
                self.assertEqual(fermee["tp"], attendu)
                self.assertEqual(fermee["tp_total"], attendu)
                self.assertIn(f"après {attendu}/{attendu} TP atteints", st._ligne(fermee))

    def test_position_legacy_sans_aucun_niveau_ne_fabrique_pas_trois_tp(self):
        pos = {"tp": 0, "sens": "SHORT", "entry": 3600.0, "sl": 3610.0}
        self.assertEqual(st.nombre_objectifs(pos), 0)
        stats = st.nouveau()
        stats["ouvertes"]["GOLD"] = dict({"m": "GOLD", "sortie": None, "tp": 0}, **pos)
        fermee = st._fermer(stats, "GOLD", 3590.0, "tp", T0 + 900)
        self.assertEqual(fermee["tp_total"], 0)
        self.assertEqual(fermee["tp"], 0)
        self.assertIn("nombre d'objectifs non documenté", st._ligne(fermee))
        self.assertNotIn("avant tout TP", st._ligne(fermee))
        self.assertNotIn("(0/3)", st._ligne(fermee))
        self.assertIn("target count not recorded", st._ligne(fermee, anglais=True))

    def test_stop_suiveur_positif_est_un_gain_et_garde_le_nombre_de_tp(self):
        s = position(3590.0, avant=("TP1", "STOP_DEPLACE"))
        self.assertEqual([(st.classer(p), st.points(p), p["tp"]) for p in s["fermees"]], [("gagnante", 10.0, 1)])
        self.assertIn("SL suiveur gagnant", st.nature(s["fermees"][0]))
        self.assertIn("après 1/3 TP atteints (TP1)", st._ligne(s["fermees"][0]))
        bilan = st.texte_bilan(s, T0 + 1000)
        self.assertIn("SL SUIVEURS   1", bilan)
        self.assertIn("1 SL suiveur gagnant", bilan)
        self.assertIn("dont 0 SL suiveur perdant(s)", bilan)

    def test_stop_suiveur_negatif_reste_une_perte_et_affiche_les_tp(self):
        p = position(3603.0, avant=("TP1", "TP2", "STOP_DEPLACE"))["fermees"][0]
        self.assertEqual(st.classer(p), "perdante")
        self.assertIn("SL suiveur perdant", st.nature(p))
        self.assertIn("après 2/3 TP atteints (TP1, TP2)", st._ligne(p))

    def test_objectif_deplace_synchronise_tp2_et_refuse_tp3_inactif(self):
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD"}
        plan = evt("PLAN", T0, sens="SHORT", entry=3600.0, sl=3610.0,
                   tp1=3590.0, tp2=3580.0, **identite)
        move = evt("OBJECTIF_DEPLACE", T0 + 60, sens="SHORT", entry=3600.0,
                   tp2=3570.0, **identite)
        stats = jouer(plan, move)
        self.assertEqual(stats["ouvertes"]["GOLD"]["tp2"], 3570.0)
        self.assertIsNone(stats["ouvertes"]["GOLD"].get("tp3"))
        tp3_inactif = evt("TP3", T0 + 120, sens="SHORT", entry=3600.0,
                          tp3=3560.0, **identite)
        stats = jouer(plan, tp3_inactif)
        self.assertEqual(stats["ouvertes"]["GOLD"]["tp"], 0)

    def test_evenement_stop_deplace_sans_progres_reel_ne_compte_pas_un_suiveur(self):
        plan = evt("PLAN", T0, entry=3600.0, sl=3610.0, tp1=3590.0, tp2=3580.0, tp3=3570.0)
        meme_niveau = evt("STOP_DEPLACE", T0 + 60, sens="SHORT", stop_suiveur=3610.0, entry=3600.0)
        fin = evt("PLAN_EFFACE", T0 + 120, sens="SHORT", entry=3600.0,
                  texte="STOP TOUCHE Sortie  3590", solde=["SHORT", 3600.0])
        p = jouer(plan, meme_niveau, fin)["fermees"][0]
        self.assertFalse(p["suiveur"])
        self.assertIn("SL initial", st.nature(p))

    def test_stop_origine_entree_et_dernier_tp(self):
        self.assertIn("SL initial", st.nature(position(3612.0)["fermees"][0]))
        self.assertEqual(st.classer(position(3599.8)["fermees"][0]), "neutre")
        self.assertEqual(position(3570.0, "DERNIER TP ATTEINT")["fermees"][0]["tp"], 3)

    def test_cloture_tp_final_compte_tp2_si_le_plan_a_deux_objectifs(self):
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD"}
        plan = evt("PLAN", T0, sens="SHORT", entry=3600.0, sl=3610.0,
                   tp1=3590.0, tp2=3580.0, **identite)
        fin = evt("PLAN_EFFACE", T0 + 120, sens="SHORT", texte="DERNIER TP ATTEINT Sortie  3580",
                  solde=["SHORT", 3600.0], **identite)
        fermee = jouer(plan, fin)["fermees"][0]
        self.assertEqual(fermee["tp_total"], 2)
        self.assertEqual(fermee["tp"], 2)
        self.assertIn("après 2/2 TP atteints (TP1, TP2)", st._ligne(fermee))

    def test_cloture_tp_final_compte_exactement_un_tp_si_plan_a_un_objectif(self):
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD"}
        plan = evt("PLAN", T0, sens="SHORT", entry=3600.0, sl=3610.0, tp1=3590.0, **identite)
        fin = evt("PLAN_EFFACE", T0 + 120, sens="SHORT", texte="DERNIER TP ATTEINT Sortie  3590",
                  solde=["SHORT", 3600.0], **identite)
        fermee = jouer(plan, fin)["fermees"][0]
        self.assertEqual(fermee["tp_total"], 1)
        self.assertEqual(fermee["tp"], 1)
        self.assertIn("après 1/1 TP atteints (TP1)", st._ligne(fermee))

    def test_doublon_et_sortie_perdue(self):
        plan = evt("PLAN", T0, entry=3600.0)
        fin = evt("PLAN_EFFACE", T0 + 900, texte="STOP TOUCHE Sortie  3590")
        self.assertEqual(len(jouer(plan, fin, fin)["fermees"]), 1)
        s = jouer(plan, evt("PLAN", T0 + 5000, entry=3500.0))
        self.assertEqual(st.classer(s["fermees"][0]), "inconnue")
        self.assertNotIn("+0.0 pts\n✅ Gagnantes   1", st.texte_bilan(s, T0 + 6000))

    def test_sl_initiaux_et_sl_suiveurs_sont_deux_categories_separees(self):
        initial = position(3612.0)["fermees"][0]
        suivi = position(3590.0, avant=("TP1", "STOP_DEPLACE"))["fermees"][0]
        s = st.nouveau()
        s["fermees"] = [initial, suivi]
        bilan = st.texte_bilan(s, T0 + 1000)
        self.assertIn("SL INITIAUX   1", bilan)
        self.assertIn("SL SUIVEURS   1", bilan)
        self.assertIn("1 SL suiveur gagnant", bilan)

    def test_stats_reprennent_tp_et_sl_reels_de_l_agenda(self):
        identity = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD"}
        etat = {"stats_tableau": {"ouvertes": {"GOLD": {
            "m": "GOLD", "sens": "SHORT", "entry": 3600.0, "sl": 3610.0, "stop": 3610.0,
            "tp": 0, "tp1": 3590.0, "tp2": 3580.0, "tp3": 3570.0, "tp_total": 3,
            "position": identity["position"], "tickerid": identity["tickerid"], "suiveur": True, "t": T0
        }}, "fermees": [], "vus": []}}
        pos_agenda = {"sens": "SHORT", "entry": 3600.0, "sl": 3610.0, "stop": 3610.0,
                      "tp": 1, "tp1": 3590.0, "tp2": 3580.0, "tp3": 3570.0, "tp_total": 3,
                      "position": identity["position"], "tickerid": identity["tickerid"], "suiveur": False}
        tp = evt("TP1", T0 + 60, sens="SHORT", entry=3600.0, tp1=3590.0, **identity)
        ab.suivre_stats_tableau(etat, tp, pos_agenda)
        ouverte = etat["stats_tableau"]["ouvertes"]["GOLD"]
        self.assertEqual(ouverte["tp"], 1)
        self.assertFalse(ouverte["suiveur"])     # l'ancien booléen True est remplacé par l'état prouvé du TABLEAU

        pos_agenda.update(stop=3605.0, suiveur=True)
        deplacement = evt("STOP_DEPLACE", T0 + 120, sens="SHORT", entry=3600.0,
                          stop_suiveur=3605.0, **identity)
        ab.suivre_stats_tableau(etat, deplacement, pos_agenda)
        self.assertTrue(ouverte["suiveur"])
        self.assertEqual(ouverte["stop"], 3605.0)

    def test_tp_tardif_apres_stop_n_est_pas_compte(self):
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD", "moteur": src.version_attendue()}
        plan = evt("PLAN", T0, entry=3600.0, tp1=3590.0, tp2=3580.0, tp3=3570.0, **identite)
        fin = evt("PLAN_EFFACE", T0 + 900, texte="STOP TOUCHE Sortie  3590",
                  solde=["SHORT", 3600.0], **identite)
        tardif = evt("TP3", T0 + 900, sens="SHORT", entry=3600.0, tp3=3570.0, **identite)
        self.assertEqual(jouer(plan, fin, tardif)["fermees"][0]["tp"], 0)
        autre_bougie = evt("TP1", T0 + 960, sens="SHORT", entry=3600.0, tp1=3590.0, **identite)
        self.assertEqual(jouer(plan, fin, autre_bougie)["fermees"][0]["tp"], 0)

    def test_tp_tardif_apres_cloture_tp_final_est_admis(self):
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD", "moteur": src.version_attendue()}
        plan = evt("PLAN", T0, entry=3600.0, tp1=3590.0, tp2=3580.0, tp3=3570.0, **identite)
        fin = evt("PLAN_EFFACE", T0 + 900, sens="SHORT", texte="DERNIER TP ATTEINT Sortie  3570",
                  solde=["SHORT", 3600.0], **identite)
        tardif = evt("TP3", T0 + 900, sens="SHORT", entry=3600.0, tp3=3570.0, **identite)
        self.assertEqual(jouer(plan, fin, tardif)["fermees"][0]["tp"], 3)

    def test_tp_d_un_autre_tickerid_est_refuse_mais_ancienne_version_lisible_acceptee(self):
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD", "moteur": src.version_attendue()}
        plan = evt("PLAN", T0, entry=3600.0, tp1=3590.0, tp2=3580.0, tp3=3570.0, **identite)
        mauvais = evt("TP3", T0 + 60, sens="SHORT", entry=3600.0, tp3=3570.0, **dict(identite, tickerid="OANDA:XAUUSD"))
        s = jouer(plan, mauvais)
        self.assertEqual(s["ouvertes"]["GOLD"]["tp"], 0)
        ancien = evt("TP2", T0 + 120, sens="SHORT", entry=3600.0, tp2=3580.0,
                     **dict(identite, moteur="M1-20261229-66"))
        s = jouer(plan, ancien)
        self.assertEqual(s["ouvertes"]["GOLD"]["tp"], 2)

    def test_position_d_avant_affichee_mais_non_comptee(self):
        for t in (st.DEPUIS - 3600, None):
            s = st.nouveau()
            s["ouvertes"]["GOLD"] = {"m": "GOLD", "sens": "SHORT", "entry": 3648.0, "tp": 1, "suiveur": True, "t": t}
            st.suivre(s, evt("PLAN_EFFACE", T0, texte="STOP TOUCHE Sortie  3641.4"))
            txt = st.texte_bilan(s, T0 + 60)
            self.assertIn("Aucune position terminée", txt)
            self.assertIn("non comptée", txt)

    def test_or_et_btc_jamais_additionnes(self):
        s = position(3590.0)
        b = position(80100.0, marche="BTC", entry=80000.0)
        s["fermees"] += b["fermees"]
        txt = st.texte_bilan(s, T0 + 1000)
        self.assertIn("GOLD   +10.0 pts", txt)
        self.assertIn("BTC   -100.0 pts", txt)
        self.assertNotIn("-90", txt)


class AccordAvecLeTableau(unittest.TestCase):
    def test_date_et_mots_du_pine(self):
        ligne = next(l for l in PINE.splitlines() if re.match(r"\s*(const |int |var )*.*DEBUT_ACCORD\s*=", l))
        self.assertIn("2026, 12, 24, 12, 35", ligne)
        self.assertIn("Sortie  ", PINE)
        for cle, _ in st._MOTIFS:
            self.assertIn(cle, PINE)


class Telegram(unittest.TestCase):
    def test_visibles_par_un_abonne_en_deux_langues(self):
        etat = {"proprio": ["1"], "stats_tableau": position(3590.0, avant=("TP1", "STOP_DEPLACE"))}
        fr = ab.texte_bilan(etat, "42")
        self.assertIn("SL suiveur gagnant", fr)
        with mock.patch.object(ab, "LANG_EN", {"42"}):
            en = ab.texte_bilan(etat, "42")
            liste = ab.texte_journal(etat, True, cid="42")
        for txt in (en, liste):
            self.assertIn("winning trailing stop", txt)
            self.assertEqual(ab.traduire(txt), txt)          # déjà en anglais : le dictionnaire n'y touche pas
            self.assertNotRegex(txt, r"[éèàçùê]| : ")

    def test_migration_une_seule_fois(self):
        etat = {"bilan": {"tp": 3}, "agenda_positions": {"GOLD": {"pos": {"sens": "SHORT", "entry": 3648.0, "barre": T0 * 1000, "tp": 1}}}}
        self.assertTrue(st.migrer(etat))
        self.assertFalse(st.migrer(etat))
        self.assertEqual(etat[st.ARCHIVE], {"bilan": {"tp": 3}})
        self.assertIn("GOLD", etat["stats_tableau"]["ouvertes"])

    def test_plan_non_livre_jamais_compte(self):
        etat = {"proprio": ["1"]}
        with mock.patch.object(ab, "_telegram_envoyer_tableau", return_value={"ok": False}):
            ab.diffuser_tableau(etat, now=T0, lecteur=lambda m: [evt("PLAN", T0, m, entry=3600.0)] if m == "GOLD" else [])
        self.assertFalse((etat.get("stats_tableau") or {}).get("ouvertes"))


if __name__ == "__main__":
    unittest.main()
