"""Agenda des marchés et protection de la position suivie par ALIGN TABLEAU."""
import datetime as dt
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import align_agenda as ag
import align_bot as ab
import align_tableau_source as src

PARIS = ZoneInfo("Europe/Paris")


def ts(*a, tz=PARIS):
    return int(dt.datetime(*a, tzinfo=tz).timestamp())


def evt(nom, barre=1000, marche="GOLD", sens="LONG", recu=0, **k):
    return dict({"id": f"{marche}|{nom}|{barre}", "marche": marche, "evenement": nom, "sens": sens, "recu_ms": recu * 1000, "position": "P-" + marche, "moteur": src.version_attendue()}, **k)


def plan(barre=1000, marche="GOLD", sens="LONG", recu=0, entry=3600.0, sl=3590.0, tp1=3620.0, tp2=None, tp3=None, **extra):
    champs = {"entry": entry, "sl": sl, "tp1": tp1}
    if tp2 is not None:
        champs["tp2"] = tp2
    if tp3 is not None:
        champs["tp3"] = tp3
    champs.update(extra)
    return evt("PLAN", barre, marche, sens, recu, **champs)


class Horaires(unittest.TestCase):
    def noms(self, now):
        return {ag.heure(e["t"]): e["nom"] for e in ag.ouvertures(now)}

    def test_hiver_heure_de_paris(self):
        n = self.noms(ts(2027, 1, 12, 0, 0))
        self.assertEqual(set(n), {"00:00", "01:00", "02:30", "09:00", "14:20", "15:30"})
        self.assertEqual(n["14:20"], "New York, séance de l'or (COMEX)")      # 28 décembre : « regarde tout ce qu'il y a comme ouverture de marché »
        self.assertIn("Londres", n["09:00"]); self.assertIn("Europe", n["09:00"])

    def test_ete_tokyo_se_decale_mais_pas_wall_street(self):
        n = self.noms(ts(2026, 7, 7, 0, 0))
        self.assertEqual(set(n), {"00:00", "02:00", "03:30", "09:00", "14:20", "15:30"})

    def test_changement_d_heure_decale_entre_europe_et_etats_unis(self):
        # 8 mars 2027 est passe : les Etats-Unis changent le 14 mars, l'Europe le 28.
        self.assertIn("14:30", self.noms(ts(2027, 3, 16, 0, 0)))

    def test_noel_et_lendemain(self):
        n = self.noms(ts(2026, 12, 25, 4, 0))
        self.assertNotIn("15:30", n); self.assertNotIn("09:00", n)
        n = self.noms(ts(2026, 12, 28, 4, 0))               # Londres ferme (Boxing Day reporte), Europe ouverte
        self.assertEqual(n["09:00"], "Europe (Paris, Francfort)")

    def test_week_end_sans_ouverture(self):
        self.assertEqual(ag.ouvertures(ts(2026, 12, 19, 10, 0)), [])

    def test_fermeture_avancee_de_l_or_le_24_decembre(self):
        self.assertTrue(ab.cme_ouvert(ts(2026, 12, 24, 19, 30)))
        self.assertFalse(ab.cme_ouvert(ts(2026, 12, 24, 19, 50)))
        self.assertFalse(ab.cme_ouvert(ts(2026, 12, 25, 12, 0)))
        self.assertTrue(ab.cme_ouvert(ts(2026, 12, 28, 0, 5)))
        _, fin, reouv = ab.horaires_gold(ts(2026, 12, 24, 12, 0))
        self.assertEqual((ag.heure(fin), reouv), ("19:45", ts(2026, 12, 28, 0, 0)))

    def test_jour_normal_inchange(self):
        self.assertEqual([ag.heure(x) for x in ab.horaires_gold(ts(2026, 12, 22, 12, 0))], ["22:10", "23:00", "00:00"])


class Suivi(unittest.TestCase):
    def test_cycle_complet(self):
        p = {}
        self.assertEqual(ag.securite(ag.suivre(p, plan())), (False, 10.0))
        ag.suivre(p, evt("STOP_DEPLACE", 1060, stop_suiveur=3602.0))
        self.assertEqual(ag.securite(p["GOLD"]["pos"]), (True, 2.0))
        ag.suivre(p, evt("STOP_DEPLACE", 1120, stop_suiveur=3595.0))      # un stop ne recule jamais
        self.assertEqual(p["GOLD"]["pos"]["stop"], 3602.0)
        ag.suivre(p, evt("TP1", 1180, tp1=3620.0))
        self.assertEqual(p["GOLD"]["pos"]["tp"], 1)
        ag.suivre(p, evt("PLAN_EFFACE", 1240))
        self.assertIsNone(p["GOLD"]["pos"])
        ag.suivre(p, evt("TP3", 1240, tp3=3650.0, entry=3600.0, sl=3602.0))   # arrive dans le desordre
        self.assertIsNone(p["GOLD"]["pos"])

    def test_position_legacy_sans_tp_total_cloture_avec_ses_vrais_objectifs(self):
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD",
                    "moteur": src.version_attendue()}
        for objectifs, attendu in (
            ({"tp1": 3610.0}, 1),
            ({"tp1": 3610.0, "tp2": 3620.0}, 2),
        ):
            with self.subTest(attendu=attendu):
                legacy = {"sens": "LONG", "entry": 3600.0, "sl": 3590.0, "stop": 3590.0,
                          "tp": 0, "barre": 1798286400000, "annoncee": True, **identite, **objectifs}
                p = {"GOLD": {"pos": legacy, "fin": 0, "vus": [], "orphelins": {}, "lies": {}}}
                sortie = evt("PLAN_EFFACE", 1798286460000, "GOLD", "LONG", **identite,
                             entry=3600.0, solde=["LONG", 3600.0],
                             texte="🏁 DERNIER TP ATTEINT, SORS — XAUUSD · Sortie  3620.00")
                fermee = ag.suivre(p, sortie)
                self.assertIs(fermee, legacy)
                self.assertEqual(fermee["tp_total"], attendu)
                self.assertEqual(fermee["tp"], attendu)
                self.assertNotIn("tp3", fermee)
                self.assertIn("Dernier objectif atteint", ag.contexte(fermee))
                self.assertNotIn("TP %d" % (attendu + 1), " ".join(ag.contexte(fermee)))

    def test_position_sans_niveau_tp_ne_devient_pas_un_plan_a_trois_objectifs(self):
        pos = {"sens": "LONG", "entry": 3600.0, "stop": 3590.0, "tp": 0}
        self.assertEqual(ag.nombre_objectifs(pos), 0)
        contexte = " ".join(ag.contexte(pos))
        self.assertNotIn("Dernier objectif atteint", contexte)
        self.assertNotIn("Prochain objectif", contexte)

    def test_tp_tardif_apres_stop_ne_devient_pas_un_tp_du_trade_cloture(self):
        p = {}
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD", "moteur": src.version_attendue()}
        ag.suivre(p, plan(**identite))
        sortie = evt("PLAN_EFFACE", 1240, "GOLD", "LONG", **identite,
                     solde=["LONG", 3600.0], texte="🛑 STOP TOUCHE, SORS — XAUUSD · Sortie  3590.00")
        ag.suivre(p, sortie)
        self.assertEqual(p["GOLD"]["derniere"]["fin_motif"], "stop")
        tardif = evt("TP3", 1240, "GOLD", "LONG", **identite, entry=3600.0, tp3=3640.0)
        self.assertIsNone(ag.suivre(p, tardif))
        self.assertEqual(p["GOLD"]["derniere"]["tp"], 0)
        self.assertIn(tardif["id"], p["GOLD"]["orphelins"])

    def test_tp_tardif_sur_cloture_tp_final_reste_rattache(self):
        p = {}
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD", "moteur": src.version_attendue()}
        ag.suivre(p, plan(**identite, tp2=3630.0, tp3=3640.0))
        sortie = evt("PLAN_EFFACE", 1240, "GOLD", "LONG", **identite,
                     solde=["LONG", 3600.0], texte="🏁 DERNIER TP ATTEINT, SORS — XAUUSD · Sortie  3640.00")
        ag.suivre(p, sortie)
        tardif = evt("TP3", 1240, "GOLD", "LONG", **identite, entry=3600.0, tp3=3640.0)
        self.assertIs(ag.suivre(p, tardif), p["GOLD"]["derniere"])
        self.assertEqual(p["GOLD"]["derniere"]["tp"], 3)

    def test_meme_heure_mais_autre_graphique_ou_moteur_ne_rattache_pas_le_tp(self):
        p = {}
        ag.suivre(p, plan(position="1798286400000", tickerid="FOREXCOM:XAUUSD", moteur=src.version_attendue(), tp2=3630.0))
        autre_fournisseur = evt("TP1", 1060, "GOLD", "LONG", position="1798286400000",
                               tickerid="OANDA:XAUUSD", moteur=src.version_attendue(),
                               entry=3600.0, tp1=3620.0)
        self.assertIsNone(ag.suivre(p, autre_fournisseur))
        ancien_moteur = evt("TP2", 1120, "GOLD", "LONG", position="1798286400000",
                             tickerid="FOREXCOM:XAUUSD", moteur="M1-20261229-66",
                             entry=3600.0, tp2=3630.0)
        self.assertIs(ag.suivre(p, ancien_moteur), p["GOLD"]["pos"])
        self.assertEqual(p["GOLD"]["pos"]["tp"], 2)
        self.assertEqual(len(p["GOLD"]["orphelins"]), 1)

    def test_deplacement_tp2_synchronise_l_agenda_sans_inventer_tp3(self):
        p = {}
        identite = {"position": "1798286400000", "tickerid": "FOREXCOM:XAUUSD"}
        ag.suivre(p, plan(**identite, tp2=3630.0))
        deplace = evt("OBJECTIF_DEPLACE", 1060, "GOLD", "LONG", **identite,
                      entry=3600.0, tp2=3640.0)
        self.assertIs(ag.suivre(p, deplace), p["GOLD"]["pos"])
        self.assertEqual(p["GOLD"]["pos"]["tp2"], 3640.0)
        self.assertIsNone(p["GOLD"]["pos"]["tp3"])
        tp3_inactif = evt("OBJECTIF_DEPLACE", 1120, "GOLD", "LONG", **identite,
                          entry=3600.0, tp3=3650.0)
        self.assertIsNone(ag.suivre(p, tp3_inactif))
        self.assertIn(tp3_inactif["id"], p["GOLD"]["orphelins"])

    def test_plan_deux_objectifs_refuse_tp3_apres_cloture_tp2(self):
        p = {}
        ag.suivre(p, plan(tp2=3630.0))
        fin = evt("PLAN_EFFACE", 1240, texte="🏁 DERNIER TP ATTEINT, SORS — XAUUSD · Sortie  3630.00")
        ag.suivre(p, fin)
        self.assertEqual(p["GOLD"]["derniere"]["tp"], 2)
        tp3_inactif = evt("TP3", 1240, tp3=3640.0, entry=3600.0)
        self.assertIsNone(ag.suivre(p, tp3_inactif))
        self.assertEqual(p["GOLD"]["derniere"]["tp"], 2)
        self.assertIn(tp3_inactif["id"], p["GOLD"]["orphelins"])

    def test_cycle_final_tp_recu_apres_sortie(self):
        p = {}
        ag.suivre(p, plan(tp2=3630.0, tp3=3650.0))
        fin = evt("PLAN_EFFACE", 1240, texte="🏁 DERNIER TP ATTEINT, SORS — XAUUSD · Sortie  3650.00")
        ag.suivre(p, fin)
        ag.suivre(p, evt("TP3", 1240, tp3=3650.0, entry=3600.0))
        self.assertIsNone(p["GOLD"]["pos"])
        self.assertEqual(p["GOLD"]["derniere"]["tp"], 3)

    def test_vente(self):
        p = {}
        ag.suivre(p, plan(sens="SHORT", entry=3600.0, sl=3610.0))
        ag.suivre(p, evt("STOP_DEPLACE", 1060, sens="SHORT", stop_suiveur=3599.0))
        self.assertEqual(ag.securite(p["GOLD"]["pos"]), (True, 1.0))

    def test_marches_jamais_melanges(self):
        p = {}
        ag.suivre(p, plan()); ag.suivre(p, plan(marche="BTC", sens="SHORT", entry=47000.0, sl=47200.0))
        ag.suivre(p, evt("PLAN_EFFACE", 1100, "BTC", sens="SHORT"))
        self.assertIsNotNone(p["GOLD"]["pos"]); self.assertIsNone(p["BTC"]["pos"])

    def test_un_suivi_ne_cree_jamais_une_position(self):
        p = {}
        for nom, x in (("STOP_DEPLACE", {"stop_suiveur": 3602.0}), ("TP1", {"tp1": 3620.0}), ("RETOURNEMENT", {}), ("PROGRESSION", {}),
                       ("OBJECTIF_DEPLACE", {"tp3": 3650.0}), ("PLAN_EFFACE", {})):
            self.assertIsNone(ag.suivre(p, evt(nom, 1000, entry=3600.0, sl=3590.0, **x)))
        self.assertEqual(len(p["GOLD"]["orphelins"]), 6)

    def test_sortie_refusee_sans_preuve(self):
        """La sortie doit porter l'identite de LA position ; sinon le sens et l'Entry au centime. Dans le doute : rien ne bouge."""
        sans = dict(position=None)
        cas = [({"position": "autre"}, False), (dict(sans), False), (dict(sans, solde=["SHORT", 3600.0]), False), (dict(sans, solde=["LONG", 3600.02]), False),
               (dict(sans, solde=["LONG", 3600.0], barre=900), False), (dict(sans, solde=["LONG", 3600.0]), True), ({}, True),
               ({"position": "autre", "solde": ["LONG", 3600.0]}, False)]      # une identite differente l'emporte sur des prix egaux
        for x, ferme in cas:
            with self.subTest(x=x):
                p, x = {}, dict(x)
                ag.suivre(p, plan())
                ag.suivre(p, evt("PLAN_EFFACE", x.pop("barre", 1060), **x))
                self.assertEqual(p["GOLD"]["pos"] is None, ferme)
                self.assertEqual(len(p["GOLD"].get("orphelins") or {}), 0 if ferme else 1)

    def test_position_or_gardee_quand_l_or_ferme(self):
        """Seance fermee n'est pas position fermee : nuit, week-end de 49 h, Noel de 4 jours."""
        for heures in (1, 49, 96):
            p = {}
            ag.suivre(p, plan(recu=1000))
            for h in range(heures * 60):
                ag.purger(p, 2000 + h * 60, or_ouvert=False)
            fin = 2000 + heures * 3600
            ag.purger(p, fin, or_ouvert=True)
            self.assertEqual((p["GOLD"]["pos"]["entry"], p["GOLD"]["pos"]["stop"]), (3600.0, 3590.0), heures)
            ag.purger(p, fin + ag.PEREMPTION_S - 3600, or_ouvert=True)
            self.assertIsNotNone(p["GOLD"]["pos"])
            ag.purger(p, fin + ag.PEREMPTION_S + 3600, or_ouvert=True)      # 72 h de marche OUVERT sans nouvelle
            self.assertIsNone(p["GOLD"]["pos"])


class Envoi(unittest.TestCase):
    def setUp(self):
        self.now = ts(2027, 1, 12, 15, 21)          # Wall Street ouvre a 15:30
        self.etat = {"proprio": ["111"], "cal": {"ev": []}}
        self.sorties = []
        self.ok = True

        def faux(methode, **k):
            self.sorties.append((str(k["chat_id"]), k["text"]))
            return {"ok": self.ok}
        for cible in (patch.object(ab, "telegram", side_effect=faux),):
            cible.start(); self.addCleanup(cible.stop)

    def test_sans_position_un_seul_message_par_palier(self):
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now), 1)
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now + 30), 0)
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now + 600), 1)
        self.assertIn("Wall Street (US) — 15:30", self.sorties[0][1]); self.assertIn("Aucune position", self.sorties[0][1])

    def test_position_non_securisee_bips_successifs(self):
        ag.suivre(self.etat.setdefault("agenda_positions", {}), plan(recu=self.now - 60))
        ab.diffuser_agenda(self.etat, self.now)
        self.assertIn("🔴 NON SÉCURISÉE", self.sorties[0][1]); self.assertIn("10 points encore en risque", self.sorties[0][1])
        ab.diffuser_agenda(self.etat, self.now + 13)
        self.assertIn("🚨 GOLD NON SÉCURISÉ — Wall Street (US) à 15:30", self.sorties[1][1])
        ab.diffuser_agenda(self.etat, self.now + 26); ab.diffuser_agenda(self.etat, self.now + 60)
        self.assertEqual(len(self.sorties), 3)            # le message complet, puis deux bips

    def test_position_securisee_sans_bip_d_urgence(self):
        p = self.etat.setdefault("agenda_positions", {})
        ag.suivre(p, plan(recu=self.now - 60)); ag.suivre(p, evt("STOP_DEPLACE", 1060, stop_suiveur=3601.0, recu=self.now))
        ab.diffuser_agenda(self.etat, self.now); ab.diffuser_agenda(self.etat, self.now + 40)
        self.assertEqual(len(self.sorties), 1); self.assertIn("🟢 SÉCURISÉE", self.sorties[0][1])

    def test_position_ouverte_apres_le_premier_message(self):
        ab.diffuser_agenda(self.etat, self.now)
        ag.suivre(self.etat["agenda_positions"], plan(recu=self.now + 60))
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now + 70), 1)

    def test_annonce_economique_seulement_si_position(self):
        self.etat["cal"]["ev"] = [{"t": self.now + 3500, "titre": "CPI y/y", "impact": "High"}]
        self.now -= 5400; self.etat["cal"]["ev"][0]["t"] = self.now + 3500
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now), 0)
        ag.suivre(self.etat["agenda_positions"], plan(marche="BTC", entry=47000.0, sl=46800.0, recu=self.now))
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now), 1)
        self.assertIn("CPI y/y", self.sorties[0][1]); self.assertIn("DANS 1 H", self.sorties[0][1])

    def test_echec_de_livraison_retente(self):
        self.ok = False
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now), 0)
        self.ok = True
        self.assertEqual(ab.diffuser_agenda(self.etat, self.now + 10), 1)

    def test_proprietaire_seul(self):
        self.etat["canal"] = "-100999"
        ab.diffuser_agenda(self.etat, self.now)
        self.assertEqual({c for c, _ in self.sorties}, {"111"})      # le canal VIP ne recoit rien

    def envois_chaines(self, *instants):
        self.etat["canaux_marche"] = {"BTC": "-100B", "GOLD": "-100G"}
        for t in instants:
            ab.diffuser_agenda(self.etat, t); ab.livrer_abonnes(self.etat, t)
        return [x for x in self.sorties if x[0] != "111"]

    def test_chaines_dix_minutes_avant_puis_a_l_ouverture(self):
        """Adel, 28 decembre : « 10 minutes avant et quand les ouvertures sont ouvertes »."""
        o = ts(2027, 1, 12, 15, 30)
        x = self.envois_chaines(*range(o - 1200, o + 900, 10))
        self.assertEqual(len(x), 4, x)                        # avant et a l'ouverture, une fois par chaine
        self.assertEqual({c for c, _ in x}, {"-100B", "-100G"})
        self.assertIn("🔔 OUVERTURE DANS 10 MIN", x[0][1]); self.assertIn("🟢 MARCHÉ OUVERT", x[-1][1])
        for _, t in x:
            self.assertIn("Wall Street (US) — 15:30, heure de Paris", t)
            self.assertNotIn("Position", t); self.assertNotIn("stop", t.lower())

    def test_reouverture_de_l_or_dans_sa_seule_chaine(self):
        o = ts(2026, 12, 28, 0, 0)                            # dimanche soir a Chicago, apres Noel
        x = self.envois_chaines(*range(o - 700, o + 300, 10))
        self.assertEqual([c for c, _ in x], ["-100G", "-100G"], x)
        self.assertIn("Gold (CME) — 00:00", x[0][1])

    def test_or_ferme_noel_nouvel_an_et_vendredi_soir(self):
        for jour in ((2026, 12, 25), (2026, 12, 26), (2027, 1, 1), (2027, 1, 2)):
            self.assertNotIn("00:00", {ag.heure(e["t"]) for e in ag.ouvertures(ts(*jour, 0, 0) - 60) if "gold" in e["codes"]}, jour)

    def test_ouvert_survit_a_un_redemarrage_mais_pas_trop_tard(self):
        o = ts(2027, 1, 12, 15, 30)
        self.assertEqual(len(self.envois_chaines(o + 400)), 2)
        self.sorties.clear(); self.etat["agenda_vus"] = {}
        self.assertEqual(self.envois_chaines(o + 700), [])

    def test_inscrit_aux_deux_marches_un_seul_message(self):
        with patch.object(ab, "abonnes_tableau", return_value=["222"]):
            ab.diffuser_agenda(self.etat, self.now); ab.livrer_abonnes(self.etat, self.now)
        self.assertEqual([c for c, _ in self.sorties].count("222"), 1)

    def test_du_plan_recu_jusqu_a_la_protection(self):
        import align_tableau_source as ts_
        brut = {"source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "FOREXCOM:XAUUSD", "interval": "1", "moteur": ts_.version_attendue(), "sens": "LONG", "bar_time": str(self.now * 1000),
                "entry": 3600, "sl": 3590, "tp1": 3620, "tp2": 3630, "tp3": 3640}
        e, erreur = ts_.normaliser(brut, self.now * 1000)
        self.assertIsNone(erreur)
        ab.diffuser_tableau(self.etat, now=self.now, lecteur=lambda m: [e] if m == "GOLD" else [])
        self.assertIn("ENTRY READY", self.sorties[0][1])
        ab.diffuser_agenda(self.etat, self.now + 1)
        self.assertIn("Entrée 3600 • stop 3590", self.sorties[1][1])


if __name__ == "__main__":
    unittest.main()
