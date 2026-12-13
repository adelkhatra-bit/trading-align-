"""« Je suis rentré » cliqué sur une pré-alerte : le clic est retenu et le coach suit dès que le plan Pine est confirmé."""
from __future__ import annotations

import json
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


def _trade(d=-1):
    # SHORT : entrée 48 000, SL 48 300, TP1 47 700
    return {"d": d, "e": 48000.0, "sl": 48300.0 if d == -1 else 47700.0, "tp1": 47700.0 if d == -1 else 48300.0,
            "tp2": 47400.0 if d == -1 else 48600.0, "qui": {}, "fini": False, "tv_price": 47990.0, "strat": "SWING"}


class PayloadRentreTests(unittest.TestCase):
    def test_prealerte_short_btc_porte_marche_et_sens(self):
        self.assertEqual(ab.payload_rentre("PRÉALERTE SHORT BTC · attends le plan\nsuite"), "rentre_btc_short")

    def test_prealerte_long_gold_porte_marche_et_sens(self):
        self.assertEqual(ab.payload_rentre("🟡 PRÉALERTE LONG GOLD · prépare-toi"), "rentre_gold_long")

    def test_ancien_format_de_prealerte_reste_reconnu(self):
        self.assertEqual(ab.payload_rentre("🟡 ALIGN FAST — BTC PRÉALERTE M1/M3/M5 • SHORT (2/3)"), "rentre_btc_short")

    def test_entree_ou_message_ambigu_garde_le_lien_d_avant(self):
        self.assertEqual(ab.payload_rentre("🟢 BTC - LONG\nJ'ENTRE MAINTENANT"), "rentre")
        self.assertEqual(ab.payload_rentre("ENTRÉE SHORT BTC"), "rentre")
        self.assertEqual(ab.payload_rentre("PRÉALERTE LONG SHORT BTC"), "rentre")
        self.assertEqual(ab.payload_rentre("PRÉALERTE SHORT"), "rentre")

    def test_marche_force_utilise_quand_le_titre_ne_le_dit_pas(self):
        self.assertEqual(ab.payload_rentre("PRÉALERTE SHORT · attends", "GOLD"), "rentre_gold_short")

    def test_bouton_de_chaine_utilise_le_lien_avec_sens(self):
        texte = "🟡 PRÉALERTE SHORT BTC · attends le plan\nPlan Pine M15 non confirmé ; aucun Entry/SL/TP et aucune entrée autorisée."
        boutons = [b for row in json.loads(ab.boutons_canal({"bot": "align_mtf_adel_bot"}, texte))["inline_keyboard"] for b in row]
        prends = next(b for b in boutons if b["text"] == "📍 Je prends cette position")
        self.assertTrue(prends["url"].endswith("?start=rentre_btc_short"))


class RentreEnAttenteTests(unittest.TestCase):
    def setUp(self):
        self.envois = []
        patches = [
            mock.patch.object(ab, "_envoi_sur", side_effect=self._envoi_livre),
            mock.patch.object(ab, "live_suivi"),
            mock.patch.object(ab, "markup_position", return_value="{}"),
            mock.patch.object(ab, "DERNIERS", {"BTC": {"require_tv_bridge": True}}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _envoi_livre(self, cid, **kw):
        self.envois.append((str(cid), kw))
        return {"ok": True}

    def test_clic_sans_plan_confirme_est_retenu_sans_inventer_de_niveau(self):
        etat = {"BTC": {}}
        with mock.patch.object(ab, "prix_tradingview_actif", return_value={"price": 47861.4}):
            ab.rentre_en_attente(etat, "101", "rentre_btc_short")
        rec = etat["rentre_attente"]["BTC"]["101"]
        self.assertEqual((rec["d"], rec["prix"]), (-1, 47861.4))
        texte = self.envois[-1][1]["text"]
        self.assertIn("NOTÉ", texte)
        self.assertIn("n'invente ni SL ni TP", texte)
        self.assertNotIn("Aucun signal d'entrée confirmé", texte)
        self.assertNotIn("Stop", texte)

    def test_prix_tradingview_indisponible_n_est_pas_remplace_par_un_prix_local(self):
        etat = {"BTC": {}}
        with mock.patch.object(ab, "prix_tradingview_actif", return_value=None):
            ab.rentre_en_attente(etat, "101", "rentre_btc_long")
        self.assertIsNone(etat["rentre_attente"]["BTC"]["101"]["prix"])

    def test_plan_deja_confirme_dans_le_meme_sens_demarre_le_suivi_tout_de_suite(self):
        etat = {"BTC": {"trade": _trade(-1)}}
        with mock.patch.object(ab, "prix_tradingview_actif", return_value={"price": 47990.0}):
            ab.rentre_en_attente(etat, "101", "rentre_btc_short")
        self.assertIn("101", etat["BTC"]["trade"]["qui"])
        self.assertIn("SUIVI PERSONNEL ACTIVÉ", self.envois[-1][1]["text"])
        self.assertNotIn("rentre_attente", etat)

    def test_plan_deja_confirme_dans_l_autre_sens_ne_suit_pas(self):
        etat = {"BTC": {"trade": _trade(-1)}}
        ab.rentre_en_attente(etat, "101", "rentre_btc_long")
        self.assertEqual(etat["BTC"]["trade"]["qui"], {})
        self.assertIn("autre sens", self.envois[-1][1]["text"])

    def test_lien_ancien_ou_incomplet_garde_le_comportement_d_avant(self):
        etat = {"BTC": {}}
        ab.rentre_en_attente(etat, "101", "rentre_btc")
        self.assertIn("Aucun signal d'entrée confirmé", self.envois[-1][1]["text"])
        self.assertNotIn("rentre_attente", etat)

    def test_plan_confirme_dans_le_meme_sens_rattache_le_membre_avec_les_niveaux_du_plan(self):
        etat = {"BTC": {}, "rentre_attente": {"BTC": {"101": {"d": -1, "t": int(time.time()), "prix": 47995.0}}}}
        tr = _trade(-1)
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}):
            ab.rattacher_rentres_en_attente("BTC", tr)
        pos = tr["qui"]["101"]
        self.assertEqual((pos["e"], pos["sl"], pos["tp1"], pos["d"]), (47995.0, 48300.0, 47700.0, -1))
        self.assertTrue(pos["declare_avant_plan"])
        self.assertEqual(etat["rentre_attente"]["BTC"], {})
        texte = self.envois[-1][1]["text"]
        self.assertIn("SUIVI PERSONNEL ACTIVÉ", texte)
        self.assertIn("tu étais déjà rentré", texte)
        ab.live_suivi.assert_called_once_with(etat, "101", "BTC")

    def test_sans_prix_au_clic_on_utilise_le_prix_tradingview_du_plan_jamais_un_prix_local(self):
        etat = {"BTC": {}, "rentre_attente": {"BTC": {"101": {"d": -1, "t": int(time.time()), "prix": None}}}}
        tr = _trade(-1)
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}):
            ab.rattacher_rentres_en_attente("BTC", tr)
        self.assertEqual(tr["qui"]["101"]["e"], 47990.0)

    def test_plan_dans_l_autre_sens_ne_rattache_personne_et_previent(self):
        etat = {"BTC": {}, "rentre_attente": {"BTC": {"101": {"d": 1, "t": int(time.time()), "prix": 47995.0}}}}
        tr = _trade(-1)
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}):
            ab.rattacher_rentres_en_attente("BTC", tr)
        self.assertEqual(tr["qui"], {})
        self.assertIn("autre sens", self.envois[-1][1]["text"])
        self.assertEqual(etat["rentre_attente"]["BTC"], {})

    def test_clic_perime_n_est_pas_rattache(self):
        vieux = int(time.time()) - ab.ATTENTE_RENTRE_MAX_S - 5
        etat = {"BTC": {}, "rentre_attente": {"BTC": {"101": {"d": -1, "t": vieux, "prix": 47995.0}}}}
        tr = _trade(-1)
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}):
            ab.rattacher_rentres_en_attente("BTC", tr)
        self.assertEqual(tr["qui"], {})

    def test_prix_deja_colle_au_stop_ne_lance_pas_un_suivi_perdant(self):
        etat = {"BTC": {}, "rentre_attente": {"BTC": {"101": {"d": -1, "t": int(time.time()), "prix": 48290.0}}}}
        tr = _trade(-1)
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}):
            ab.rattacher_rentres_en_attente("BTC", tr)
        self.assertEqual(tr["qui"], {})
        self.assertIn("collé au stop", self.envois[-1][1]["text"])

    def test_un_membre_en_erreur_ne_bloque_pas_les_autres(self):
        maintenant = int(time.time())
        etat = {"BTC": {}, "rentre_attente": {"BTC": {
            "101": {"d": -1, "t": maintenant, "prix": 47995.0},
            "102": {"d": -1, "t": maintenant, "prix": 47996.0}}}}
        tr = _trade(-1)
        vrai = ab.alerte_latence_entree
        def capricieux(t, prix):
            if prix == 47995.0:
                raise RuntimeError("boom")
            return vrai(t, prix)
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}), mock.patch.object(ab, "alerte_latence_entree", side_effect=capricieux):
            ab.rattacher_rentres_en_attente("BTC", tr)
        self.assertEqual(list(tr["qui"]), ["102"])

    def test_aucun_clic_en_attente_ne_change_rien(self):
        tr = _trade(-1)
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": {"BTC": {}}}):
            ab.rattacher_rentres_en_attente("BTC", tr)
        self.assertEqual(tr["qui"], {})
        self.assertEqual(self.envois, [])

    def test_expiration_previent_une_fois_puis_oublie(self):
        vieux = int(time.time()) - ab.ATTENTE_RENTRE_MAX_S - 5
        etat = {"rentre_attente": {"BTC": {"101": {"d": -1, "t": vieux, "prix": None},
                                            "102": {"d": -1, "t": int(time.time()), "prix": None}}}}
        ab.expirer_rentres_en_attente(etat)
        ab.expirer_rentres_en_attente(etat)
        self.assertEqual(list(etat["rentre_attente"]["BTC"]), ["102"])
        self.assertEqual(len(self.envois), 1)
        self.assertEqual(self.envois[0][0], "101")
        self.assertIn("pas été confirmé", self.envois[0][1]["text"])

    def test_pas_rentre_n_oublie_que_le_clic_du_marche_du_lien(self):
        maintenant = int(time.time())
        etat = {"rentre_attente": {"BTC": {"101": {"d": -1, "t": maintenant, "prix": None}},
                                   "GOLD": {"101": {"d": 1, "t": maintenant, "prix": None}}}}
        with mock.patch.object(ab, "ecran_membre_libre", return_value=False):
            ab.pas_rentre(etat, "101", "BTC")
        self.assertEqual(etat["rentre_attente"]["BTC"], {})
        self.assertIn("101", etat["rentre_attente"]["GOLD"])          # l'autre marché reste suivi

    def test_pas_rentre_sans_marche_ne_touche_aucun_clic_en_attente(self):
        maintenant = int(time.time())
        etat = {"rentre_attente": {"BTC": {"101": {"d": -1, "t": maintenant, "prix": None}},
                                   "GOLD": {"101": {"d": 1, "t": maintenant, "prix": None}}}}
        with mock.patch.object(ab, "ecran_membre_libre", return_value=False):
            ab.pas_rentre(etat, "101")
        self.assertIn("101", etat["rentre_attente"]["BTC"])
        self.assertIn("101", etat["rentre_attente"]["GOLD"])

    def test_lien_profond_pasrentre_marche_n_efface_que_ce_marche(self):
        maintenant = int(time.time())
        etat = {"rentre_attente": {"BTC": {"101": {"d": -1, "t": maintenant, "prix": None}},
                                   "GOLD": {"101": {"d": 1, "t": maintenant, "prix": None}}}}
        with mock.patch.object(ab, "ecran_membre_libre", return_value=False):
            self.assertTrue(ab._traiter_payload_start_direct(etat, "101", "pasrentre_gold"))
        self.assertIn("101", etat["rentre_attente"]["BTC"])
        self.assertEqual(etat["rentre_attente"]["GOLD"], {})


class OuverturePlanPineTests(unittest.TestCase):
    """Chemin réel : le plan Pine confirmé s'ouvre dans agent() et rattache les membres déjà « rentrés » dans ce sens."""

    def _marche(self):
        import test_align_mtf
        return test_align_mtf.PineOnlyEntryGateTests("test_required_bridge_uses_exact_pine_levels_once_per_closed_entry_bar")._market()

    def _ouvrir(self, attente):
        r = self._marche()
        r["require_tv_bridge"] = True
        r["tv_indicator_mtf"]["snapshots"]["M15"]["robotV12"]["entryTriggered"] = True
        etat = {"rentre_attente": {"BTC": attente}}
        state = {"t1m": 0}
        envois = []
        with mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}), \
             mock.patch.object(ab, "plan_cassure", side_effect=AssertionError("repli local")), \
             mock.patch.object(ab, "point_entree", side_effect=AssertionError("repli local")), \
             mock.patch.object(ab, "pause_entree_marche", return_value=None), \
             mock.patch.object(ab, "bloque_dw", return_value=False), \
             mock.patch.object(ab, "profil_trade", return_value={"mode": "DAY"}), \
             mock.patch.object(ab, "memoire_refuse", return_value=(False, 0, 0)), \
             mock.patch.object(ab, "carte_coach", return_value="PINE_SIGNAL"), \
             mock.patch.object(ab, "strategie_trade", return_value={"strat": "SWING"}), \
             mock.patch.object(ab, "live_suivi"), \
             mock.patch.object(ab, "markup_position", return_value="{}"), \
             mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append((str(cid), kw)) or {"ok": True}):
            ab.agent("BTC", r, state, "")
        return etat, state, envois

    def test_membre_rentre_dans_le_meme_sens_est_suivi_avec_les_niveaux_exacts_du_plan_pine(self):
        etat, state, envois = self._ouvrir({"101": {"d": 1, "t": int(time.time()), "prix": 100.5}})
        pos = state["trade"]["qui"]["101"]
        self.assertEqual((pos["e"], pos["sl"], pos["tp1"], pos["d"]), (100.5, 95.0, 110.0, 1))
        self.assertTrue(pos["declare_avant_plan"])
        self.assertEqual(etat["rentre_attente"]["BTC"], {})
        self.assertIn("SUIVI PERSONNEL ACTIVÉ", envois[-1][1]["text"])

    def test_membre_rentre_dans_l_autre_sens_n_est_pas_suivi(self):
        etat, state, envois = self._ouvrir({"101": {"d": -1, "t": int(time.time()), "prix": 100.5}})
        self.assertEqual(state["trade"].get("qui", {}), {})
        self.assertIn("autre sens", envois[-1][1]["text"])



class LivraisonSuiviTests(unittest.TestCase):
    """Le suivi personnel ne s'ouvre que si Telegram a livré le message d'activation (429, ok=False, envoi bloqué)."""

    def setUp(self):
        self.resultats = []                       # file des réponses simulées de _envoi_sur
        self.envois = []

        def envoi(cid, **kw):
            self.envois.append((str(cid), kw.get("text")))
            return self.resultats.pop(0) if self.resultats else {"ok": True}

        patches = [
            mock.patch.object(ab, "_envoi_sur", side_effect=envoi),
            mock.patch.object(ab, "live_suivi"),
            mock.patch.object(ab, "markup_position", return_value="{}"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: ab.TELEGRAM_RETRY_UNTIL.pop("101", None))
        self.rec = {"d": -1, "t": int(time.time()), "prix": 47995.0}
        self.etat = {"BTC": {}, "rentre_attente": {"BTC": {"101": self.rec}}}
        self.tr = _trade(-1)
        self.etat["BTC"]["trade"] = self.tr

    def _rattacher(self):
        ab.rattacher_rentres_en_attente("BTC", self.tr, self.etat)

    def _assert_non_suivi_clic_garde(self, essais=1):
        self.assertEqual(self.tr["qui"], {})
        self.assertIs(self.etat["rentre_attente"]["BTC"].get("101"), self.rec)
        self.assertEqual(self.rec["essais"], essais)
        self.assertGreater(self.rec["prochain"], time.time())
        ab.live_suivi.assert_not_called()

    def test_envoi_perdu_429_n_ouvre_pas_le_suivi_et_garde_le_clic(self):
        self.resultats = [None]                   # _envoi_sur attrape l'exception 429 et rend None
        self._rattacher()
        self._assert_non_suivi_clic_garde()

    def test_reponse_telegram_ok_false_n_ouvre_pas_le_suivi(self):
        self.resultats = [{"ok": False, "description": "Bad Gateway"}]
        self._rattacher()
        self._assert_non_suivi_clic_garde()

    def test_envoi_bloque_abandonne_le_clic_sans_suivi_invisible(self):
        self.resultats = [{"ok": False, "blocked_by_pull_mode": True}]
        self._rattacher()
        self.assertEqual(self.tr["qui"], {})
        self.assertEqual(self.etat["rentre_attente"]["BTC"], {})
        ab.live_suivi.assert_not_called()

    def test_pas_de_nouvel_essai_avant_l_heure(self):
        self.resultats = [None]
        self._rattacher()
        ab.reessayer_rentres_en_attente(self.etat)
        ab.reessayer_rentres_en_attente(self.etat)
        self.assertEqual(len(self.envois), 1)

    def test_nouvel_essai_livre_ouvre_le_suivi_une_seule_fois(self):
        self.resultats = [None, {"ok": True}]
        self._rattacher()
        self.rec["prochain"] = 0                  # le délai d'attente est écoulé
        ab.reessayer_rentres_en_attente(self.etat)
        ab.reessayer_rentres_en_attente(self.etat)
        self.assertEqual(len(self.envois), 2)
        self.assertIn("101", self.tr["qui"])
        self.assertEqual(self.etat["rentre_attente"]["BTC"], {})
        ab.live_suivi.assert_called_once_with(self.etat, "101", "BTC")

    def test_abandon_apres_le_maximum_d_essais(self):
        self.rec["essais"] = ab.ATTENTE_RENTRE_ESSAIS_MAX - 1
        self.resultats = [None]
        self._rattacher()
        self.assertEqual(self.etat["rentre_attente"]["BTC"], {})
        self.assertEqual(self.tr["qui"], {})

    def test_pause_telegram_du_membre_differe_sans_envoyer(self):
        ab.TELEGRAM_RETRY_UNTIL["101"] = time.time() + 60
        self._rattacher()
        self.assertEqual(self.envois, [])
        self.assertIs(self.etat["rentre_attente"]["BTC"].get("101"), self.rec)
        self.assertGreater(self.rec["prochain"], time.time())
        self.assertEqual(self.tr["qui"], {})

    def test_reessai_ignore_un_clic_sans_echec_de_livraison(self):
        ab.reessayer_rentres_en_attente(self.etat)
        self.assertEqual(self.envois, [])
        self.assertIs(self.etat["rentre_attente"]["BTC"].get("101"), self.rec)

    def test_reessai_sans_plan_actif_ne_fait_rien(self):
        self.rec["essais"] = 1
        self.etat["BTC"].pop("trade")
        ab.reessayer_rentres_en_attente(self.etat)
        self.assertEqual(self.envois, [])

    def test_clic_perime_pendant_les_essais_n_est_plus_suivi(self):
        self.rec["essais"] = 1
        self.rec["t"] = int(time.time()) - ab.ATTENTE_RENTRE_MAX_S - 5
        ab.reessayer_rentres_en_attente(self.etat)
        self.assertEqual(self.envois, [])
        self.assertEqual(self.tr["qui"], {})


class AlertesFastRealistesTests(unittest.TestCase):
    """Les alertes FAST mettent le marché et l'état dans le titre, le sens sur la ligne « Sens surveillé »."""

    def _alerte(self, etat_fast, direction, marche="BTC", langue=1):
        from types import SimpleNamespace
        plan = SimpleNamespace(direction=direction, candidate_only=False, candidate_score=None)
        item = ab._evenement_fast_vers_telegram({}, {"market": marche, "state": etat_fast, "price": 47900.0,
                                                    "distance_pct": 0.05, "feed_source": "TradingView M3", "plan": plan})
        return "\n".join(item[langue])

    def test_prealerte_fast_lit_le_sens_sur_la_ligne_sens_surveille(self):
        texte = self._alerte("PREALERTE", "SHORT")
        self.assertNotIn("SHORT", texte.split("\n")[0])
        self.assertEqual(ab.payload_rentre(texte, "BTC"), "rentre_btc_short")
        self.assertEqual(ab.payload_pas_rentre(texte, "BTC"), "pasrentre_btc")

    def test_setup_fast_gold_long(self):
        self.assertEqual(ab.payload_rentre(self._alerte("SETUP", "LONG", "GOLD")), "rentre_gold_long")

    def test_version_anglaise_de_la_prealerte_fast(self):
        self.assertEqual(ab.payload_rentre(self._alerte("PREALERTE", "LONG", langue=2), "BTC"), "rentre_btc_long")

    def test_sens_inconnu_garde_le_lien_d_avant(self):
        texte = self._alerte("PREALERTE", "")
        self.assertEqual(ab.payload_rentre(texte, "BTC"), "rentre")
        self.assertEqual(ab.payload_pas_rentre(texte, "BTC"), "pasrentre")

    def test_une_ligne_de_sens_ne_sauve_pas_un_message_d_entree(self):
        texte = "🟢 ALIGN FAST — BTC ENTRY READY\n🧭 Sens surveillé : SHORT\nEntry 48000"
        self.assertEqual(ab.payload_rentre(texte, "BTC"), "rentre")
        self.assertEqual(ab.payload_pas_rentre(texte, "BTC"), "pasrentre")

    def test_bouton_pas_rentre_de_prealerte_porte_le_marche(self):
        texte = "🟡 PRÉALERTE SHORT BTC · attends le plan\nPlan Pine M15 non confirmé ; aucun Entry/SL/TP et aucune entrée autorisée."
        boutons = [b for row in json.loads(ab.boutons_canal({"bot": "align_mtf_adel_bot"}, texte))["inline_keyboard"] for b in row]
        pas = next(b for b in boutons if b["text"] == "🙅 Pas rentré cette fois")
        self.assertTrue(pas["url"].endswith("?start=pasrentre_btc"))


class EnvoiDifferePolitiqueTests(unittest.TestCase):
    """Mode production (envois sur demande) : l'avis différé passe par une autorisation bornée, jamais par le hasard."""

    def setUp(self):
        self.envois = []
        self.etat = None

        def faux_telegram(methode, **params):
            ok = ab._telegram_sortant_autorise(methode, params)
            self.envois.append((str(params.get("chat_id")), params.get("text"), ok))
            return {"ok": True} if ok else {"ok": False, "blocked_by_pull_mode": True}

        patches = [
            mock.patch.object(ab, "TELEGRAM_PULL_MODE", True),
            mock.patch.object(ab, "telegram", side_effect=faux_telegram),
            mock.patch.object(ab, "live_suivi"),
            mock.patch.object(ab, "markup_position", return_value="{}"),
            mock.patch.object(ab, "_telegram_audit"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _lancer(self, etat, tr, fonction):
        etat["BTC"] = {"trade": tr}
        with mock.patch.object(ab, "DERNIER_ETAT", etat), mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}):
            fonction()

    def test_suivi_active_est_livre_au_membre_qui_a_clique(self):
        etat = {"rentre_attente": {"BTC": {"101": {"d": -1, "t": int(time.time()), "prix": 47995.0}}}}
        tr = _trade(-1)
        self._lancer(etat, tr, lambda: ab.rattacher_rentres_en_attente("BTC", tr))
        self.assertEqual([(c, ok) for c, _, ok in self.envois], [("101", True)])
        self.assertIn("SUIVI PERSONNEL ACTIVÉ", self.envois[0][1])
        self.assertIn("101", tr["qui"])
        ab.live_suivi.assert_called_once()

    def test_429_telegram_n_ouvre_pas_le_suivi_puis_le_reessai_livre(self):
        etat = {"rentre_attente": {"BTC": {"101": {"d": -1, "t": int(time.time()), "prix": 47995.0}}}}
        tr = _trade(-1)
        etat["BTC"] = {"trade": tr}
        ab.telegram.side_effect = RuntimeError("HTTP Error 429: Too Many Requests: retry after 3")
        with mock.patch.object(ab, "DERNIER_ETAT", etat), mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}):
            ab.rattacher_rentres_en_attente("BTC", tr)
            self.assertEqual(tr["qui"], {})
            rec = etat["rentre_attente"]["BTC"]["101"]
            self.assertEqual(rec["essais"], 1)
            ab.live_suivi.assert_not_called()
            ab.telegram.side_effect = lambda methode, **params: (
                self.envois.append((str(params.get("chat_id")), params.get("text"),
                                    ab._telegram_sortant_autorise(methode, params))) or {"ok": True})
            rec["prochain"] = 0
            ab.reessayer_rentres_en_attente(etat)
        self.assertIn("101", tr["qui"])
        self.assertEqual(etat["rentre_attente"]["BTC"], {})
        ab.live_suivi.assert_called_once()
        self.assertEqual([ok for _, _, ok in self.envois], [True])

    def test_membre_qui_a_coupe_le_bot_n_est_pas_suivi_en_silence(self):
        etat = {"bot_off": ["101"], "rentre_attente": {"BTC": {"101": {"d": -1, "t": int(time.time()), "prix": 47995.0}}}}
        tr = _trade(-1)
        self._lancer(etat, tr, lambda: ab.rattacher_rentres_en_attente("BTC", tr))
        self.assertEqual([ok for _, _, ok in self.envois], [False])
        self.assertNotIn("101", tr["qui"])
        ab.live_suivi.assert_not_called()

    def test_avis_sens_contraire_est_livre(self):
        etat = {"rentre_attente": {"BTC": {"101": {"d": 1, "t": int(time.time()), "prix": 47995.0}}}}
        tr = _trade(-1)
        self._lancer(etat, tr, lambda: ab.rattacher_rentres_en_attente("BTC", tr))
        self.assertEqual([(c, ok) for c, _, ok in self.envois], [("101", True)])
        self.assertIn("autre sens", self.envois[0][1])
        self.assertEqual(etat["rentre_attente"]["BTC"], {})

    def test_avis_d_expiration_est_livre_une_fois(self):
        vieux = int(time.time()) - ab.ATTENTE_RENTRE_MAX_S - 5
        etat = {"rentre_attente": {"BTC": {"101": {"d": -1, "t": vieux, "prix": None}}}}
        with mock.patch.object(ab, "DERNIER_ETAT", etat):
            ab.expirer_rentres_en_attente(etat)
            ab.expirer_rentres_en_attente(etat)
        self.assertEqual([(c, ok) for c, _, ok in self.envois], [("101", True)])
        self.assertEqual(etat["rentre_attente"]["BTC"], {})

    def test_l_autorisation_ne_sert_qu_au_membre_au_marche_et_sans_niveau(self):
        rec = {"d": -1, "t": int(time.time()), "prix": None}
        etat = {"rentre_attente": {"BTC": {"101": rec}}}
        cles = ("rentre_differe_chat_id", "rentre_differe_market", "rentre_differe_record")
        valeurs = ("101", "BTC", rec)
        for k, v in zip(cles, valeurs):
            setattr(ab.TELEGRAM_PULL_CONTEXT, k, v)
        self.addCleanup(lambda: [setattr(ab.TELEGRAM_PULL_CONTEXT, k, None) for k in cles])
        with mock.patch.object(ab, "DERNIER_ETAT", etat):
            ok = lambda cid, texte: ab._telegram_sortant_autorise("sendMessage", {"chat_id": cid, "text": texte})
            self.assertTrue(ok("101", "⌛ BTC : pas confirmé"))
            self.assertFalse(ok("999", "⌛ BTC : pas confirmé"))                       # autre membre
            self.assertFalse(ok("101", "BTC Entry 48000 SL 48300 TP1 47700"))          # niveaux interdits
            ab.TELEGRAM_PULL_CONTEXT.rentre_differe_market = "GOLD"
            self.assertFalse(ok("101", "⌛ GOLD : pas confirmé"))                       # autre marché
            ab.TELEGRAM_PULL_CONTEXT.rentre_differe_market = "BTC"
            etat["rentre_attente"]["BTC"]["101"] = dict(rec)                           # clic remplacé / retiré
            self.assertFalse(ok("101", "⌛ BTC : pas confirmé"))

class LienProfondTests(unittest.TestCase):
    def _update(self, texte):
        return {"update_id": 7001, "message": {"message_id": 1, "text": texte, "chat": {"id": 101, "type": "private"},
                                               "from": {"id": 101, "first_name": "Test"}}}

    def test_membre_autorise_qui_clique_la_prealerte_est_retenu(self):
        etat = {"BTC": {}}
        with mock.patch.object(ab, "autorise", return_value=True), \
             mock.patch.object(ab, "DERNIERS", {"BTC": {"require_tv_bridge": True}}), \
             mock.patch.object(ab, "prix_tradingview_actif", return_value={"price": 47861.4}), \
             mock.patch.object(ab, "_envoi_sur") as envoi, \
             mock.patch.object(ab, "telegram", return_value={"ok": True}):
            ab.traiter(etat, {"101"}, [self._update("/start rentre_btc_short")])
        self.assertEqual(etat["rentre_attente"]["BTC"]["101"]["d"], -1)
        self.assertIn("NOTÉ", envoi.call_args.kwargs["text"])

    def test_visiteur_non_autorise_n_est_pas_enregistre(self):
        etat = {"BTC": {}}
        with mock.patch.object(ab, "autorise", return_value=False), \
             mock.patch.object(ab, "refuser"), \
             mock.patch.object(ab, "live_bande"), \
             mock.patch.object(ab, "_envoi_sur"), \
             mock.patch.object(ab, "telegram", return_value={"ok": True}):
            ab.traiter(etat, set(), [self._update("/start rentre_btc_short")])
        self.assertNotIn("rentre_attente", etat)


if __name__ == "__main__":
    unittest.main()
