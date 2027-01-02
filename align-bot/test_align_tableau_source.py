#!/usr/bin/env python3
"""Source ALIGN_TABLEAU : le plan de l'indicateur unique arrive au bot sans niveau invente."""
import os
import pathlib
import re
import unittest

import align_tableau_source as src

OR = "FOREXCOM:XAUUSD"
BTC = "BINANCE:BTCUSDT"


def plan(**extra):
    base = {
        "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": OR, "interval": "1", "moteur": src.version_attendue(),
        "bar_time": "1766500000000", "sens": "LONG",
        "entry": 3580.0, "sl": 3570.0, "tp1": 3590.0, "tp2": 3600.0, "tp3": 3610.0,
        "texte": "📐 PLAN TRACE\nEntree  3580.00",
    }
    base.update(extra)
    return base


class Normalisation(unittest.TestCase):
    def test_plan_long_complet(self):
        evt, err = src.normaliser(plan(), 1_000)
        self.assertIsNone(err)
        self.assertEqual(evt["marche"], "GOLD")
        self.assertEqual(evt["symbole"], "XAUUSD")
        self.assertEqual(evt["tickerid"], OR)  # l'origine exacte du graphique survit à la normalisation
        self.assertEqual((evt["entry"], evt["sl"], evt["tp1"], evt["tp2"], evt["tp3"]),
                         (3580.0, 3570.0, 3590.0, 3600.0, 3610.0))
        self.assertEqual(evt["texte"], "📐 PLAN TRACE\nEntree  3580.00")

    def test_plan_short_complet(self):
        evt, err = src.normaliser(
            plan(sens="SHORT", entry=3580.0, sl=3590.0, tp1=3570.0, tp2=3560.0, tp3=3550.0), 1_000)
        self.assertIsNone(err)
        self.assertEqual(evt["sens"], "SHORT")

    def test_btc_reconnu(self):
        evt, err = src.normaliser(plan(tickerid=BTC), 1_000)
        self.assertIsNone(err)
        self.assertEqual(evt["marche"], "BTC")

    def test_equivalents_topstep_sont_conserves_sans_recalcul(self):
        evt, err = src.normaliser(plan(
            top_entry=3593.6, top_sl=3583.6, top_tp1=3603.6,
            top_tp2=3613.6, top_tp3=3623.6), 1_000)
        self.assertIsNone(err)
        self.assertEqual(
            (evt["top_entry"], evt["top_sl"], evt["top_tp1"], evt["top_tp2"], evt["top_tp3"]),
            (3593.6, 3583.6, 3603.6, 3613.6, 3623.6),
        )

    def test_tp_atteint_affiche_niveau_tradingview_et_topstep(self):
        evt, err = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "TP3", "tickerid": OR, "sens": "LONG",
            "tp3": 3610.0, "top_tp3": 3623.6,
        }, 1_000)
        self.assertIsNone(err)
        message = "\\n".join(src.lignes_message(evt))
        self.assertIn("TradingView : 3610", message)
        self.assertIn("Topstep : 3623.6", message)

    def test_stop_deplace_affiche_equivalent_topstep(self):
        evt, err = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "STOP_DEPLACE", "tickerid": OR, "sens": "LONG",
            "stop_suiveur": 3582.0, "top_sl": 3595.6,
        }, 1_000)
        self.assertIsNone(err)
        message = "\\n".join(src.lignes_message(evt))
        self.assertIn("TradingView : 3582", message)
        self.assertIn("Topstep : 3595.6", message)

    def test_source_etrangere_refusee(self):
        self.assertEqual(src.normaliser(plan(source="AUTRE"), 1_000)[1], "source_inconnue")

    def test_evenement_inconnu_refuse(self):
        self.assertEqual(src.normaliser(plan(event="N_IMPORTE_QUOI"), 1_000)[1], "evenement_inconnu")

    def test_marche_hors_perimetre_refuse(self):
        self.assertEqual(src.normaliser(plan(tickerid="NASDAQ:NDX"), 1_000)[1], "marche_inconnu")

    def test_niveau_manquant_refuse(self):
        sans_tp = plan()
        del sans_tp["tp1"]
        self.assertEqual(src.normaliser(sans_tp, 1_000)[1], "niveaux_absents")

    def test_stop_du_mauvais_cote_refuse(self):
        self.assertEqual(src.normaliser(plan(sl=3595.0), 1_000)[1], "geometrie_invalide")

    def test_objectifs_desordonnes_refuses(self):
        self.assertEqual(src.normaliser(plan(tp2=3585.0), 1_000)[1], "geometrie_invalide")

    def test_aucun_niveau_fabrique(self):
        evt, err = src.normaliser(plan(tp2=None, tp3=None), 1_000)
        self.assertIsNone(err)
        self.assertIsNone(evt["tp2"])
        self.assertIsNone(evt["tp3"])

    def test_plan_efface_sans_niveaux(self):
        evt, err = src.normaliser(
            {"source": "ALIGN_TABLEAU", "event": "PLAN_EFFACE", "tickerid": OR, "texte": "fini"}, 1_000)
        self.assertIsNone(err)
        self.assertEqual(evt["evenement"], "PLAN_EFFACE")

    def test_stop_deplace(self):
        evt, err = src.normaliser(
            {"source": "ALIGN_TABLEAU", "event": "STOP_DEPLACE", "tickerid": OR,
             "sens": "LONG", "stop_suiveur": 3582.0}, 1_000)
        self.assertIsNone(err)
        self.assertEqual(evt["stop_suiveur"], 3582.0)

    def test_stop_deplace_sans_niveau_refuse(self):
        self.assertEqual(src.normaliser(
            {"source": "ALIGN_TABLEAU", "event": "STOP_DEPLACE", "tickerid": OR, "sens": "LONG"},
            1_000)[1], "stop_suiveur_absent")

    def test_objectif_atteint(self):
        evt, err = src.normaliser(
            {"source": "ALIGN_TABLEAU", "event": "TP2", "tickerid": OR, "sens": "LONG", "tp2": 3600.0}, 1_000)
        self.assertIsNone(err)
        self.assertEqual(evt["tp2"], 3600.0)


class Boite(unittest.TestCase):
    def test_ingest_puis_lecture(self):
        store = src.TableauStore()
        self.assertEqual(store.ingest(plan(), now_ms=10_000)[0], 200)
        code, res = store.read(OR, now_ms=10_000)
        self.assertEqual(code, 200)
        self.assertEqual(len(res["events"]), 1)

    def test_doublon_non_rejoue(self):
        store = src.TableauStore()
        store.ingest(plan(), now_ms=10_000)
        code, res = store.ingest(plan(), now_ms=10_500)
        self.assertEqual((code, res["duplicate"]), (200, True))
        self.assertEqual(len(store.read(OR, now_ms=10_500)[1]["events"]), 1)

    def test_marches_jamais_melanges(self):
        store = src.TableauStore()
        store.ingest(plan(), now_ms=10_000)
        store.ingest(plan(tickerid=BTC, entry=90000.0, sl=89000.0, tp1=91000.0,
                          tp2=92000.0, tp3=93000.0), now_ms=10_000)
        self.assertEqual(store.read(OR, now_ms=10_000)[1]["market"], "GOLD")
        self.assertEqual(len(store.read(OR, now_ms=10_000)[1]["events"]), 1)
        self.assertEqual(len(store.read(BTC, now_ms=10_000)[1]["events"]), 1)

    def test_plan_perime_non_relu(self):
        store = src.TableauStore()
        store.ingest(plan(), now_ms=10_000)
        tard = 10_000 + src.MAX_AGE_MS + 1
        evts = store.read(OR, now_ms=tard)[1]["events"]      # garde 24 h pour le SUIVI, jamais annonce : une vieille entree n'est pas une entree
        self.assertEqual(src.decider({}, evts[0], tard), (False, "perime"))
        self.assertEqual(store.read(OR, now_ms=10_000 + src.CONSERVATION_MS + 1)[1]["events"], [])

    def test_intervalle_non_m1_refuse_par_la_boite(self):
        store = src.TableauStore()
        self.assertEqual(store.ingest(plan(interval="5"), now_ms=10_000)[0], 422)

    def test_message_invalide_refuse(self):
        self.assertEqual(src.TableauStore().ingest(plan(sl=3595.0), now_ms=10_000)[0], 422)



class MessageTelegram(unittest.TestCase):
    def test_plan_long_donne_entree_stop_et_objectifs(self):
        evt, _ = src.normaliser(plan(), 1_000)
        texte = "\n".join(src.lignes_message(evt))
        self.assertIn("🟩 ACHAT", texte)
        for niveau in ("3580", "3570", "3590", "3600", "3610"):
            self.assertIn(niveau, texte)

    def test_plan_short_dit_vente(self):
        evt, _ = src.normaliser(
            plan(sens="SHORT", entry=3580.0, sl=3590.0, tp1=3570.0, tp2=3560.0, tp3=3550.0), 1_000)
        self.assertIn("🟥 VENTE", "\n".join(src.lignes_message(evt)))

    def test_objectif_atteint_et_stop_deplace(self):
        tp, _ = src.normaliser({"source": "ALIGN_TABLEAU", "event": "TP2", "tickerid": OR,
                                "sens": "LONG", "tp2": 3600.0}, 1_000)
        self.assertIn("ATTEINT", "\n".join(src.lignes_message(tp)))
        st, _ = src.normaliser({"source": "ALIGN_TABLEAU", "event": "STOP_DEPLACE", "tickerid": OR,
                                "sens": "LONG", "stop_suiveur": 3582.0}, 1_000)
        self.assertIn("STOP DÉPLACÉ", "\n".join(src.lignes_message(st)))


class AntiDoublon(unittest.TestCase):
    def test_un_plan_n_est_annonce_qu_une_fois(self):
        memoire, evt = {}, src.normaliser(plan(), 10_000)[0]
        self.assertTrue(src.decider(memoire, evt, 10_000)[0])
        src.valider_envoi(memoire, evt, 10_000)
        self.assertEqual(src.decider(memoire, evt, 11_000), (False, "doublon"))

    def test_rien_n_est_marque_vu_sans_livraison(self):
        memoire, evt = {}, src.normaliser(plan(), 10_000)[0]
        self.assertTrue(src.decider(memoire, evt, 10_000)[0])
        self.assertTrue(src.decider(memoire, evt, 10_000)[0])   # pas de valider_envoi : toujours a envoyer

    def test_plan_perime_non_annonce(self):
        evt = src.normaliser(plan(), 10_000)[0]
        self.assertEqual(src.decider({}, evt, 10_000 + src.MAX_AGE_MS + 1)[1], "perime")


PLAN_TEXTE = ("📐 PLAN TRACE — XAUUSD  ACHAT · Entree  3580.00  (TopStep 3595.00) · Stop  3570.00  (TopStep 3585.00)"
              " · TP 1  3590.00  (TopStep 3605.00) · TP 2  3600.00  (TopStep 3615.00) · TP 3  3610.00  (TopStep 3625.00)")


class EnvoiProprietaire(unittest.TestCase):
    """Le tableau part au proprietaire seul ; les chaines publiques restent coupees."""

    def setUp(self):
        import align_bot as ab
        self.ab, self.envois, self.t = ab, [], 1766500000
        self._avant = (ab.telegram, ab.cme_ouvert)
        ab.cme_ouvert = lambda t: True

    def tearDown(self):
        self.ab.telegram, self.ab.cme_ouvert = self._avant

    def _etat(self):
        return {"proprio": ["111"], "canaux_marche": {"GOLD": "-1001", "BTC": "-1002"}}

    def _evt(self, **extra):
        return src.normaliser(plan(texte=PLAN_TEXTE, **extra), self.t * 1000)[0]

    def _brancher(self, ok=True):
        def faux(methode, chat_id, text):
            cid, texte = chat_id, text
            permis = self.ab._telegram_sortant_autorise("sendMessage", {"chat_id": cid, "text": texte})
            self.envois.append((cid, texte, permis))
            return {"ok": ok and permis}
        self.ab.telegram = faux

    def _diffuser(self, etat, evts, t=None):
        ancien, self.ab.DERNIER_ETAT = self.ab.DERNIER_ETAT, etat
        try:
            return self.ab.diffuser_tableau(etat, now=t or self.t, lecteur=lambda m: evts if m == "GOLD" else [])
        finally:
            self.ab.DERNIER_ETAT = ancien

    def test_plan_livre_au_seul_proprietaire_et_une_fois(self):
        self._brancher()
        etat = self._etat()
        self.assertEqual(self._diffuser(etat, [self._evt()]), 1)
        self.assertEqual(self._diffuser(etat, [self._evt()], self.t + 100), 0)
        self.assertEqual([(c, ok) for c, _, ok in self.envois], [("111", True)])
        for mot in ("ACHAT", "3580.00", "3570.00", "TopStep 3595.00", "3610.00"):
            self.assertIn(mot, self.envois[0][1])

    def test_version_65_est_ignoree_avant_position_et_notifiee_au_proprietaire(self):
        self._brancher()
        etat = self._etat()
        self.assertEqual(self._diffuser(etat, [self._evt(moteur="M1-20261228-65")]), 0)
        # Une notification privée de maintenance est permise ; aucun plan n'est livré aux abonnés.
        self.assertEqual(len(self.envois), 1)
        self.assertIn("M1-20261228-65", self.envois[0][1])
        self.assertIn(src.version_attendue(), self.envois[0][1])
        self.assertFalse((etat.get("agenda_positions") or {}).get("GOLD", {}).get("pos"))

    def test_echec_de_livraison_sera_retente(self):
        self._brancher(ok=False)
        etat = self._etat()
        self.assertEqual(self._diffuser(etat, [self._evt()]), 0)
        self._brancher()
        self.assertEqual(self._diffuser(etat, [self._evt()], self.t + 20), 1)

    def test_autre_chaine_et_inconnu_refuses(self):
        self._brancher()
        for cid in ("-1002", "222"):      # la chaîne BTC ne reçoit jamais l'or
            self.assertTrue(self.ab._telegram_envoyer_tableau(self._etat(), cid, "x", "GOLD").get("blocked_by_tableau_scope"))
        self.assertEqual(self.envois, [])

    def test_entree_de_plus_de_trois_minutes_jamais_annoncee(self):
        self._brancher()
        self.assertEqual(self._diffuser(self._etat(), [self._evt()], self.t + 200), 0)

    def test_sortie_et_tp_partent_sans_attendre(self):
        self._brancher()
        sortie = src.normaliser({"source": "ALIGN_TABLEAU", "event": "PLAN_EFFACE", "tickerid": OR, "bar_time": "1766500060000",
                                 "texte": "🛑 STOP TOUCHE, SORS — XAUUSD  ACHAT · Sortie  3570.00 · Ecart avec l'entree  -10.00 pts", "moteur": src.version_attendue()}, self.t * 1000)[0]
        self.assertEqual(self._diffuser(self._etat(), [self._evt(), sortie]), 2)
        self.assertIn("SORS", self.envois[1][1])


class VersionsMoteur(unittest.TestCase):
    def test_v70_reste_acceptable_pour_suivre_les_positions_existantes(self):
        self.assertIn("M1-20261230-70", src.VERSIONS_LISIBLES)
        self.assertIn("M1-20261230-69", src.VERSIONS_LISIBLES)
        self.assertIn("M1-20261229-68", src.VERSIONS_LISIBLES)
        self.assertIn("M1-20261230-71", src.VERSIONS_LISIBLES)
        self.assertIn("M1-20261231-72", src.VERSIONS_LISIBLES)
        self.assertIn("M1-20261231-73", src.VERSIONS_LISIBLES)
        self.assertEqual(src.version_depot(), "M1-20261231-73")

    def test_la_version_installee_ne_depend_jamais_du_pine_du_depot(self):
        """29/12 14 h -> 01/01 : le depot etait passe en -68..-72, TradingView envoyait -64, toutes les vraies entrees etaient refusees."""
        self.assertEqual(src.version_attendue(), "M1-20261228-64")
        self.assertIn(src.version_attendue(), src.VERSIONS_LISIBLES)
        self.assertIn(src.version_attendue(), src.VERSIONS_PREALERTES)

    def test_version_canonique_72_peut_completer_un_scenario_de_preparation(self):
        evt = src.normaliser({"source": "ALIGN_TABLEAU", "event": "PREPARATION", "tickerid": OR,
                              "bar_time": "1798646400000", "moteur": "M1-20261231-72",
                              "sens": "SHORT", "texte": "Entree prevue  3566.71"}, 1_000)[0]
        obtenu = src.completer_scenario({}, evt)
        self.assertTrue(obtenu.get("scenario"))


class PreAlerteEtObjectif(unittest.TestCase):
    def _evt(self, event, **extra):
        return src.normaliser(dict({"source": "ALIGN_TABLEAU", "event": event, "tickerid": OR, "sens": "LONG", "moteur": src.version_attendue()}, **extra), 1_000)

    def test_pre_alerte_sans_niveau_et_vite_perimee(self):
        evt, err = self._evt("PREPARATION", entry=3580.0, sl=3570.0)
        self.assertIsNone(err)
        self.assertNotIn("entry", evt)
        self.assertIn("N'entre pas encore", "\n".join(src.lignes_message(evt)))
        self.assertEqual(src.decider({}, evt, 1_000 + src.MAX_AGE_PLAN_MS + 1)[1], "perime")

    def test_pre_alerte_ne_retarde_pas_l_entree(self):
        memoire, pre = {}, self._evt("PREPARATION")[0]
        src.valider_envoi(memoire, pre, 1_000)
        self.assertTrue(src.decider(memoire, src.normaliser(plan(), 2_000)[0], 2_000)[0])

    def test_objectif_repousse(self):
        evt, err = self._evt("OBJECTIF_DEPLACE", tp2=3600.0, tp3=3620.0)
        self.assertIsNone(err)
        self.assertIn("3620", "\n".join(src.lignes_message(evt)))
        self.assertEqual(self._evt("OBJECTIF_DEPLACE")[1], "niveau_objectif_absent")

    def test_objectif_tp2_seul_pour_plan_deux_objectifs(self):
        evt, err = self._evt("OBJECTIF_DEPLACE", tp2=3600.0)
        self.assertIsNone(err)
        self.assertEqual(evt["tp2"], 3600.0)
        self.assertNotIn("tp3", evt)


class Retournement(unittest.TestCase):
    def test_avertissement_sans_niveau_ni_ordre_de_sortie(self):
        evt, err = src.normaliser({"source": "ALIGN_TABLEAU", "event": "RETOURNEMENT", "tickerid": OR, "sens": "LONG"}, 1_000)
        self.assertIsNone(err)
        texte = "\n".join(src.lignes_message(evt))
        self.assertIn("RETOURNEMENT", texte)
        self.assertNotIn("SORS", texte)


class Cassure(unittest.TestCase):
    def _evt(self, event, sens, **extra):
        return src.normaliser(dict({"source": "ALIGN_TABLEAU", "event": event, "tickerid": OR, "sens": sens}, **extra), 1_000)

    def test_cassure_acceptee_dans_les_deux_sens(self):
        for event, sens, mot in (("CASSURE_HAUT", "LONG", "HAUSSIER"), ("CASSURE_BAS", "SHORT", "BAISSIER")):
            evt, err = self._evt(event, sens, niveau=3584.0)
            self.assertIsNone(err)
            self.assertIn(mot, "\n".join(src.lignes_message(evt)))

    def test_cassure_incomplete_ou_incoherente_refusee(self):
        self.assertEqual(self._evt("CASSURE_HAUT", "LONG")[1], "niveau_cassure_absent")
        self.assertEqual(self._evt("CASSURE_HAUT", "SHORT", niveau=3584.0)[1], "sens_incoherent")


class InformationsGrossesUnites(unittest.TestCase):
    def test_tendance_et_zone_acceptees_pour_les_deux_marches(self):
        for symbole, marche in ((OR, "GOLD"), (BTC, "BTC")):
            for ev in ("TENDANCE", "ZONE", "CASSURE_ZONE"):
                evt, err = src.normaliser({"source": "ALIGN_TABLEAU", "event": ev, "tickerid": symbole, "bar_time": "9",
                                           "sens": "LONG", "texte": "titre · Grosses unites : 4h HAUSSE · N'entre pas"}, 1_000)
                self.assertIsNone(err)
                self.assertEqual(evt["marche"], marche)
                self.assertNotIn("entry", evt)
                self.assertNotIn("ENTRY READY — entrée confirmée", "\n".join(src.lignes_message(evt)))


class ControleAvantAnnonce(unittest.TestCase):
    """24/12 : une erreur de réglage ne doit plus jamais arriver à Adel comme une vraie entrée."""
    def test_pine_expose_le_premier_verrou_qui_bloque_un_candidat_m1(self):
        pine = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_TABLEAU.pine"), encoding="utf-8").read()
        for cause in (
            "M1/M3/M5 desalignes",
            "filtre directeur neutre",
            "filtre directeur oppose",
            "pas de nouvelle structure M1 confirmee",
            "declencheur M1 non confirme",
            "signal M1 deja consomme",
            "veto M15/H1/H4",
            "confiance M1 insuffisante",
            "stop trop eloigne",
            "RSI en surcharge",
            "contre la tendance du jour",
            "stop OB hors gabarit",
            "confirmation M1 en attente",
        ):
            self.assertIn(cause, pine)
        self.assertIn("m1Sens != 0 and vSens == 0 and gSens == 0", pine)
        self.assertIn("Diagnostic uniquement : il explique le premier verrou", pine)


    def evt(self, **extra):
        base = {"moteur": src.version_attendue(), "jour": 1, "atr15": 5.0}
        base.update(extra)
        return src.normaliser(plan(texte=PLAN_TEXTE, **base), 1_000)[0]

    def test_version_lue_dans_le_vrai_tableau(self):
        self.assertRegex(src.version_attendue(), r"^M1-\d{8}-\d+$")
        self.assertIsNone(src.version_attendue("/absent.pine"))

    def test_entree_conforme_inchangee(self):
        self.assertEqual(src.controler(self.evt()), ([], []))
        self.assertIn("ENTRY READY", "\n".join(src.lignes_message(self.evt())))

    AVANT = "M1-20261227-21"

    def test_or_comme_le_btc_le_robot_ne_refuse_plus_ce_que_le_graphique_accepte(self):
        """Adel, 27/12 : « pareil BTC et Gold ». Depuis -22 le graphique entre contre le jour ; le robot disait encore « refuse »."""
        pine = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_TABLEAU.pine"), encoding="utf-8").read()
        self.assertIn("bool jourFiltre = estOr and refuserContre and not solide", pine)
        for moteur in (src.version_attendue(),):
            evt = self.evt(jour=-1, h1=-1, moteur=moteur)
            self.assertEqual(src.controler(evt)[0], [])
            self.assertIn("ENTRY READY", "\n".join(src.lignes_message(evt)))

    def test_contre_le_jour_refuse(self):
        evt = self.evt(jour=-1, moteur=self.AVANT)
        refus, _ = src.controler(evt, attendue=self.AVANT)
        self.assertIn("contre la tendance du jour", refus)
        self.assertNotIn("ENTRY READY", "\n".join(src.lignes_message(evt)))

    def test_contre_le_jour_accepte_seulement_avec_la_1h(self):
        self.assertEqual(src.controler(self.evt(jour=-1, h1=1, moteur=self.AVANT), attendue=self.AVANT)[0], [])
        for h1 in (0, -1):
            self.assertEqual(src.controler(self.evt(jour=-1, h1=h1, moteur=self.AVANT), attendue=self.AVANT)[0], ["contre la tendance du jour"])

    def test_stop_trop_serre_refuse(self):
        evt = self.evt(atr15=50.0)
        self.assertEqual(src.controler(evt)[0], ["stop trop serré"])

    def test_seuil_stop_non_ob_gold_est_exactement_un_atr_comme_dans_pine(self):
        pine = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_TABLEAU.pine"), encoding="utf-8").read()
        self.assertIn("float stopMini = estOr ? 1.0 : 0.0", pine)
        sous_seuil = self.evt(atr15=10.0, sl=3570.05)  # risque 0,995 ATR15 : interdit par le Pine
        self.assertIn("stop trop serré", src.controler(sous_seuil)[0])
        au_seuil = self.evt(atr15=10.0, sl=3570.0)  # risque exactement 1 ATR15 : accepté
        self.assertEqual(src.controler(au_seuil)[0], [])

    def test_ancienne_version_refuse_toute_nouvelle_entree(self):
        for moteur in ("M1-20261223-4", "M1-20261227-21", "M1-20261231-73"):      # -73 : ecrite dans le depot, pas installee
            with self.subTest(moteur=moteur):
                evt = self.evt(moteur=moteur)
                refus, avis = src.controler(evt)
                self.assertIn("version moteur périmée", refus)
                self.assertTrue(avis)
                texte = "\n".join(src.lignes_message(evt))
                self.assertIn("SIGNAL REFUSÉ", texte)
                self.assertNotIn("ENTRY READY", texte)

    def test_btc_jamais_juge_avec_les_regles_de_l_or(self):
        evt = dict(self.evt(jour=-1, atr15=50.0), marche="BTC")
        self.assertEqual(src.controler(evt)[0], [])

    def test_sortie_et_stop_jamais_retenus(self):
        evt = dict(self.evt(jour=-1, moteur="vieux"), evenement="PLAN_EFFACE")
        self.assertEqual(src.controler(evt), ([], []))

    def test_cloture_conserve_tp_et_nature_du_suiveur(self):
        evt, err = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "PLAN_EFFACE", "tickerid": OR,
            "sens": "SHORT", "entry": 3575.0, "sl": 3585.0, "stop_suiveur": 3560.0,
            "stop_est_suiveur": True, "tp_atteints": 2, "tp_total": 3,
            "texte": "🛑 STOP TOUCHE, SORS — XAUUSD  VENTE · Sortie 3560.00 · Ecart avec l'entree +15.00 pts"
        }, 1_000)
        self.assertIsNone(err)
        self.assertEqual((evt["tp_atteints"], evt["tp_total"]), (2, 3))
        self.assertTrue(evt["stop_est_suiveur"])
        message = "\n".join(src.lignes_message(evt))
        self.assertIn("GAIN SÉCURISÉ", message)
        self.assertIn("TP atteints avant le SL : 2/3 (TP1 + TP2)", message)
        self.assertNotIn("SL INITIAL TOUCHÉ", message)

    def test_cloture_sans_tp_ne_fabrique_pas_de_tp(self):
        evt, err = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "PLAN_EFFACE", "tickerid": OR,
            "sens": "LONG", "entry": 3575.0, "tp_atteints": 0, "tp_total": 3,
            "stop_est_suiveur": False, "texte": "🛑 STOP TOUCHE, SORS"
        }, 1_000)
        self.assertIsNone(err)
        self.assertEqual(evt["tp_atteints"], 0)
        self.assertFalse(evt["stop_est_suiveur"])



class MemeListePartout(unittest.TestCase):
    """24/12 : le relais Cloudflare refusait ZONE, TENDANCE et CASSURE_ZONE, que le graphique envoyait et que le bot savait lire."""
    RACINE = pathlib.Path(__file__).resolve().parents[1]

    def test_relais_accepte_tous_les_evenements_du_bot(self):
        js = (self.RACINE / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
        liste = re.search(r"TABLEAU_EVENTS = new Set\(\[(.*?)\]\)", js, re.S).group(1)
        self.assertEqual(set(re.findall(r'"([A-Z0-9_]+)"', liste)), set(src.EVENEMENTS))

    def test_tout_evenement_du_graphique_est_connu_du_bot(self):
        pine = (self.RACINE / "align-bot" / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
        envoyes = set()
        for args in re.findall(r"f_jbase\(([^)]*)\)", pine):
            envoyes |= set(re.findall(r'"([A-Z0-9_]+)"', args))
        self.assertTrue(envoyes)
        self.assertLessEqual(envoyes, set(src.EVENEMENTS))

    def test_or_et_btc_envoient_toujours_au_robot(self):
        pine = (self.RACINE / "align-bot" / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
        self.assertIn("bool envoyerJson = estOr or estBtc ? true : jsonReglage", pine)


if __name__ == "__main__":
    unittest.main()
