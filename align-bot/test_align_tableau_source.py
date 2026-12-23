#!/usr/bin/env python3
"""Source ALIGN_TABLEAU : le plan de l'indicateur unique arrive au bot sans niveau invente."""
import unittest

import align_tableau_source as src

OR = "FOREXCOM:XAUUSD"
BTC = "BINANCE:BTCUSDT"


def plan(**extra):
    base = {
        "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": OR, "interval": "1",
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
        self.assertEqual(store.read(OR, now_ms=tard)[1]["events"], [])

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
        self.assertIn("STOP DEPLACE", "\n".join(src.lignes_message(st)))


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


class InterrupteurFerme(unittest.TestCase):
    def test_diffusion_inerte_tant_que_l_interrupteur_est_ferme(self):
        import align_bot as ab
        self.assertFalse(ab.TABLEAU_TELEGRAM_ACTIF)
        appels = []
        self.assertEqual(ab.diffuser_tableau({}, now=0, lecteur=lambda m: appels.append(m) or []), 0)
        self.assertEqual(appels, [], "le lecteur ne doit meme pas etre appele")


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


if __name__ == "__main__":
    unittest.main()
