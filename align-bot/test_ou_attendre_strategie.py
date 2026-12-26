"""« Où attendre » (une ligne dans la préalerte) + « Comment entrer » (stratégie pas à pas dans « Savoir plus »).

Règle d'or (AGENTS.md) : la zone vient UNIQUEMENT du plan Pine v25 canonique ; le bot ne la calcule jamais et ne la
montre que si le plan est frais, cohérent et dans le même sens que l'alerte. Sinon : aucune zone, texte générique
sans aucun prix. La ligne est TOUJOURS étiquetée « Pas une entrée » et ne doit jamais déclencher le filtre des niveaux.
"""
import re
import sys
import types
import unittest
from unittest.mock import patch

sys.modules.setdefault("websockets", types.SimpleNamespace(connect=None))

import align_bot as ab
from test_bridge_mtf_watch_alerts import NOW, bridge_with_directions


def plan(**extra):
    base = dict(available=True, direction=-1, zone_low=48081.13, zone_high=48252.14, price=47720.0, decision=48166.0,
                strategy="SWING", entry_timeframe="H1", confirmed=False)
    base.update(extra)
    return base


def plan_detecteur(**extra):
    base = dict(fresh=True, geometry_valid=True, strategy_valid=True, confirmed=False, tv_price=47720.0, strategy="SWING",
                entry_timeframe="H1", direction="SHORT", entry_low=48081.13, entry_high=48252.14)
    base.update(extra)
    p = types.SimpleNamespace(**base)
    p.zone_low = lambda: p.entry_low
    p.zone_high = lambda: p.entry_high
    return p


class ZoneFailClosed(unittest.TestCase):
    def test_plan_valide_donne_la_zone(self):
        z = ab.zone_pine_a_attendre(plan(), -1)
        self.assertEqual((z["bas"], z["haut"], z["d"], z["ut"]), (48081.13, 48252.14, -1, "H1"))

    def test_aucune_zone_si_plan_indisponible_ou_perime(self):
        for p in (None, {}, {"available": False, "reason": "Pine WAIT"}, plan(available=False), "x", plan(available=None)):
            self.assertIsNone(ab.zone_pine_a_attendre(p, -1), p)
            self.assertIsNone(ab.ligne_ou_attendre(p, -1), p)
            self.assertIsNone(ab.ligne_ou_attendre(p, -1, True), p)

    def test_aucune_zone_si_geometrie_invalide(self):
        for extra in (dict(zone_low=None), dict(zone_high=None), dict(zone_low=float("nan")), dict(zone_high=float("inf")),
                      dict(zone_low=48300.0, zone_high=48100.0), dict(zone_low=48100.0, zone_high=48100.0),
                      dict(zone_low=-5.0), dict(price=0.0), dict(price=None), dict(price=float("nan")), dict(direction=0),
                      dict(direction=None), dict(direction=2)):
            self.assertIsNone(ab.zone_pine_a_attendre(plan(**extra), -1), extra)

    def test_aucune_zone_si_profil_et_unite_incoherents(self):
        for strategie, ut in (("SWING", "M5"), ("DAY", "H1"), ("SCALPING", "M5"), ("", "H1"), ("INCONNU", "M1"), ("SWING", "")):
            self.assertIsNone(ab.zone_pine_a_attendre(plan(strategy=strategie, entry_timeframe=ut), -1), (strategie, ut))

    def test_aucune_zone_si_sens_oppose_a_l_alerte(self):
        self.assertIsNone(ab.zone_pine_a_attendre(plan(direction=-1), 1))
        self.assertIsNone(ab.zone_pine_a_attendre(plan(direction=1), -1))
        self.assertIsNotNone(ab.zone_pine_a_attendre(plan(direction=1), 1))

    def test_ligne_de_decision_hors_zone_ignoree_mais_zone_conservee(self):
        z = ab.zone_pine_a_attendre(plan(decision=50000.0), -1)
        self.assertIsNotNone(z)
        self.assertIsNone(z["decision"])
        self.assertIsNone(ab.zone_pine_a_attendre(plan(decision="x"), -1)["decision"])


class LigneOuAttendre(unittest.TestCase):
    def test_une_seule_ligne_courte_et_etiquetee_pas_une_entree(self):
        fr, en = ab.ligne_ou_attendre(plan(), -1), ab.ligne_ou_attendre(plan(), -1, True)
        for ligne in (fr, en):
            self.assertNotIn("\n", ligne)
            self.assertLessEqual(len(ligne), 200)
        self.assertTrue(fr.startswith("📍 Où attendre"))
        self.assertIn("48081,13 → 48252,14", fr)
        self.assertTrue(fr.endswith("Pas une entrée."))
        self.assertTrue(en.startswith("📍 Where to wait"))
        self.assertTrue(en.endswith("Not an entry."))

    def test_verbe_selon_la_position_du_prix(self):
        self.assertIn("doit remonter la tester", ab.ligne_ou_attendre(plan(price=47000.0), -1))
        self.assertIn("doit redescendre la tester", ab.ligne_ou_attendre(plan(price=49000.0), -1))
        self.assertIn("est dans la zone : attends la bougie de validation", ab.ligne_ou_attendre(plan(price=48100.0), -1))
        self.assertIn("must rise to test it", ab.ligne_ou_attendre(plan(price=47000.0), -1, True))
        self.assertIn("must drop to test it", ab.ligne_ou_attendre(plan(price=49000.0), -1, True))
        self.assertIn("is in the zone", ab.ligne_ou_attendre(plan(price=48100.0), -1, True))

    def test_sens_et_statut_de_confirmation(self):
        self.assertIn("plan Pine SHORT, non confirmé", ab.ligne_ou_attendre(plan(), -1))
        self.assertIn("plan Pine LONG, non confirmé", ab.ligne_ou_attendre(plan(direction=1), 1))
        self.assertNotIn("non confirmé", ab.ligne_ou_attendre(plan(confirmed=True), -1))
        self.assertIn("not confirmed", ab.ligne_ou_attendre(plan(), -1, True))
        self.assertNotIn("not confirmed", ab.ligne_ou_attendre(plan(confirmed=True), -1, True))

    def test_pas_de_prix_courant_dans_la_ligne_donc_pas_de_doublon_d_un_tick_a_l_autre(self):
        self.assertEqual(ab.ligne_ou_attendre(plan(price=47720.0), -1), ab.ligne_ou_attendre(plan(price=47500.0), -1))

    def test_francais_et_anglais_ne_se_melangent_pas(self):
        fr, en = ab.ligne_ou_attendre(plan(), -1), ab.ligne_ou_attendre(plan(), -1, True)
        for mot in ("Where", "wait", "price must", "zone:", "Not an entry"):
            self.assertNotIn(mot, fr)
        for mot in ("Où", "attendre", "le prix", "Pas une entrée", "non confirmé"):
            self.assertNotIn(mot, en)

    def test_ne_declenche_jamais_le_filtre_des_niveaux(self):
        for p in (plan(), plan(direction=1, price=49000.0), plan(price=48100.0, confirmed=True)):
            d = p["direction"]
            for anglais in (False, True):
                self.assertFalse(ab.contient_niveaux(ab.ligne_ou_attendre(p, d, anglais)))
                self.assertFalse(ab.contient_niveaux("\n".join(ab.lignes_strategie_entree(p, d, anglais))))
        self.assertFalse(ab.contient_niveaux("\n".join(ab.lignes_strategie_entree(None))))


class StrategieEntree(unittest.TestCase):
    def test_unite_de_validation_selon_le_profil(self):
        for strategie, ut, unite, profil in (("SCALPING", "M1", "1 min", "SCALP"), ("DAY", "M5", "5 min", "INTRADAY"),
                                               ("SWING", "H1", "1 h", "SWING")):
            txt = "\n".join(ab.lignes_strategie_entree(plan(strategy=strategie, entry_timeframe=ut), -1))
            self.assertIn(f"Passe en vue {unite} ({profil}", txt, strategie)
            self.assertIn(f"CLÔTURE d'une bougie {unite}", txt, strategie)
            en = "\n".join(ab.lignes_strategie_entree(plan(strategy=strategie, entry_timeframe=ut), -1, True))
            self.assertIn(f"Switch to the {unite} view", en, strategie)
            self.assertIn(f"CLOSE of a {unite} candle", en, strategie)

    def test_trois_minutes_est_un_contexte_jamais_un_declencheur(self):
        for p in (plan(), None):
            for anglais in (False, True):
                txt = "\n".join(ab.lignes_strategie_entree(p, -1, anglais))
                self.assertIn("La 3 min sert de contexte" if not anglais else "3-min view is context only", txt)
                self.assertNotIn("Passe en vue 3 min", txt)
                self.assertNotIn("Switch to the 3 min", txt)

    def test_cote_de_la_cloture_selon_le_sens(self):
        short = "\n".join(ab.lignes_strategie_entree(plan(), -1))
        long_ = "\n".join(ab.lignes_strategie_entree(plan(direction=1, decision=48166.0), 1))
        self.assertIn("ferme sous 48166", short)
        self.assertIn("ferme au-dessus de 48166", long_)
        self.assertIn("« ENTRÉE SHORT »", short)
        self.assertIn("« ENTRÉE LONG »", long_)
        self.assertIn("closes below 48166", "\n".join(ab.lignes_strategie_entree(plan(), -1, True)))
        self.assertIn("closes above 48166", "\n".join(ab.lignes_strategie_entree(plan(direction=1), 1, True)))

    def test_sans_ligne_de_decision_texte_generique_sans_prix_invente(self):
        txt = "\n".join(ab.lignes_strategie_entree(plan(decision=None), -1))
        self.assertIn("ferme dans le sens SHORT", txt)
        self.assertNotIn("sous None", txt)

    def test_distance_a_la_zone(self):
        self.assertIn("361,13 points sous la zone", "\n".join(ab.lignes_strategie_entree(plan(), -1)))
        self.assertIn("points au-dessus de la zone", "\n".join(ab.lignes_strategie_entree(plan(price=49000.0), -1)))
        self.assertIn("dans la zone", "\n".join(ab.lignes_strategie_entree(plan(price=48100.0), -1)))

    def test_plan_non_confirme_avertit_que_la_zone_peut_bouger(self):
        self.assertIn("pas encore confirmé", "\n".join(ab.lignes_strategie_entree(plan(), -1)))
        self.assertNotIn("pas encore confirmé", "\n".join(ab.lignes_strategie_entree(plan(confirmed=True), -1)))
        self.assertIn("not confirmed yet", "\n".join(ab.lignes_strategie_entree(plan(), -1, True)))

    def test_sans_plan_valide_version_generique_sans_aucun_niveau(self):
        for p in (None, plan(available=False), plan(zone_low=float("nan")), plan(direction=1)):
            for anglais in (False, True):
                txt = "\n".join(ab.lignes_strategie_entree(p, -1, anglais))
                self.assertNotRegex(txt, r"\d{3,}", (p, anglais))      # aucun prix
                self.assertIn("ENTRÉE LONG" if not anglais else "ENTRY LONG", txt)
                self.assertIn("1 min" if not anglais else "1-min", txt)

    def test_lignes_courtes_et_langues_separees(self):
        for p in (plan(), None):
            fr, en = ab.lignes_strategie_entree(p, -1), ab.lignes_strategie_entree(p, -1, True)
            for ligne in fr + en:
                self.assertLessEqual(len(ligne), 200, ligne)
            self.assertNotIn("Switch", "\n".join(fr))
            self.assertNotIn("Passe en", "\n".join(en))


class PrealerteMtf(unittest.TestCase):
    def _evenements(self, plan_pine, directions=None, state=None):
        bridge = bridge_with_directions(directions or ([-1] * 9 + [1] * 3))
        market = {"require_tv_bridge": True, "tv_indicator_mtf": bridge, "dirs": [-1] * 11, "sqzs": [0] * 11, "comp": 0,
                  "m1": [], "b15": [], "atr": 0, "ret_dir": 0, "ret_conf": False, "sniper": None}
        with patch.object(ab, "etat_marche_hb", return_value=("ouvert", None)), \
             patch.object(ab, "hb_etat_surveille", return_value={"d": -1, "n": 9, "comp": 0}), \
             patch.object(ab, "plan_indicateur", return_value=plan_pine):
            events = ab.evenements_pine(state if state is not None else {}, "BTC", market, {}, NOW)
        return [e for e in events if e["kind"] == "align_haut"]

    def test_la_ligne_apparait_une_fois_avec_un_plan_valide(self):
        watch = self._evenements(plan())
        self.assertEqual(len(watch), 1)
        lignes = ab.texte_pine({}, watch[0])
        self.assertEqual(sum(l.startswith("📍 Où attendre") for l in lignes), 1)
        for ligne in lignes:
            self.assertEqual(lignes.count(ligne), 1, ligne)
        self.assertIn("48081,13 → 48252,14", "\n".join(lignes))
        en = ab.texte_pine({}, watch[0], True)
        self.assertEqual(sum(l.startswith("📍 Where to wait") for l in en), 1)
        self.assertFalse(any("Où attendre" in l for l in en))

    def test_aucune_ligne_sans_plan_pine_valide(self):
        for p in ({"available": False, "reason": "Pine WAIT"}, plan(available=False), plan(zone_low=float("nan")),
                  plan(strategy="DAY", entry_timeframe="H1"), plan(direction=1)):
            watch = self._evenements(p)
            self.assertEqual(len(watch), 1, p)
            texte = "\n".join(ab.texte_pine({}, watch[0]))
            self.assertNotIn("Où attendre", texte, p)
            self.assertIn("Pas encore un signal", texte)
            self.assertNotIn("48081", texte)

    def test_message_toujours_sans_entry_sl_tp(self):
        texte = "\n".join(ab.texte_pine({}, self._evenements(plan())[0]))
        self.assertIn("aucun Entry/SL/TP", texte)
        self.assertNotIn("Entry :", texte)
        self.assertNotIn("ENTRÉE PINE VALIDÉE", texte)
        self.assertFalse(ab.contient_niveaux(texte))

    def test_titre_inchange(self):
        for p in (plan(), {"available": False, "reason": "Pine WAIT"}):
            watch = self._evenements(p)[0]
            self.assertEqual(ab.titre_notification("\n".join(ab.texte_pine({}, watch))), "🟡 PRÉALERTE SHORT\nBTC · attends le plan")

    def test_savoir_plus_est_celui_de_la_prealerte_et_remplace_un_detail_perime(self):
        watch = self._evenements(plan())[0]
        etat = {"fast_detail": {"BTC": "ANCIEN DETAIL D'UN AUTRE EVENEMENT"}, "fast_detail_en": {"BTC": "OLD DETAIL"}}
        ab._fast_store_detail_prealerte_mtf(etat, "BTC", watch)
        fr, en = etat["fast_detail"]["BTC"], etat["fast_detail_en"]["BTC"]
        self.assertNotIn("ANCIEN", fr)
        self.assertNotIn("OLD", en)
        for attendu in ("EXPLICATION BTC", "Sens surveillé : SHORT", "Ce n'est PAS une entrée", "📍 Où attendre",
                        "Comment entrer (stratégie)", "Passe en vue 1 h (SWING)", "« ENTRÉE SHORT »", "La 3 min sert de contexte"):
            self.assertIn(attendu, fr)
        for attendu in ("EXPLANATION", "Direction watched: SHORT", "NOT an entry", "📍 Where to wait", "How to enter (strategy)",
                        "Switch to the 1 h view", "« ENTRY SHORT »"):
            self.assertIn(attendu, en)
        self.assertNotIn("Passe en", en)
        self.assertNotIn("Switch to", fr)
        self.assertFalse(ab.contient_niveaux(fr))
        self.assertFalse(ab.contient_niveaux(en))
        self.assertEqual(ab.titre_notification(fr), "🧠 EXPLICATION\nBTC · le pourquoi du signal")

    def test_savoir_plus_sans_plan_est_generique_sans_prix(self):
        watch = self._evenements({"available": False, "reason": "Pine WAIT"})[0]
        etat = {}
        ab._fast_store_detail_prealerte_mtf(etat, "BTC", watch)
        fr = etat["fast_detail"]["BTC"]
        self.assertIn("Comment entrer (stratégie)", fr)
        self.assertIn("pas disponible pour le moment", fr)
        self.assertNotIn("📍 Où attendre (plan", fr)       # le texte générique cite seulement le nom de la ligne, jamais une zone
        self.assertNotRegex(fr, r"\d{4,}")

    @patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_alertes_courtes_enregistre_le_detail_avant_l_envoi(self):
        watch = self._evenements(plan())[0]
        etat = {"fast_detail": {"BTC": "ANCIEN"}}
        with patch.object(ab, "evenements_sessions", return_value=[]), \
             patch.object(ab, "evenements_pine", return_value=[watch]), \
             patch.object(ab, "ajouter_evenements_fast"), patch.object(ab, "TOKEN", ""):
            ab.alertes_courtes(etat, set(), {"BTC": {}}, NOW)
        self.assertIn("Comment entrer (stratégie)", etat["fast_detail"]["BTC"])
        self.assertNotIn("ANCIEN", etat["fast_detail"]["BTC"])

    @patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_une_erreur_de_detail_ne_bloque_pas_la_prealerte(self):
        watch = self._evenements(plan())[0]
        queued = []
        with patch.object(ab, "evenements_sessions", return_value=[]), \
             patch.object(ab, "evenements_pine", return_value=[watch]), \
             patch.object(ab, "_fast_store_detail_prealerte_mtf", side_effect=RuntimeError("boom")), \
             patch.object(ab, "ajouter_evenements_fast", side_effect=lambda etat, evts: queued.extend(evts)), \
             patch.object(ab, "TOKEN", ""):
            ab.alertes_courtes({}, set(), {"BTC": {}}, NOW)
        self.assertEqual(len(queued), 1)
        self.assertIn("PRÉALERTE MTF", "\n".join(queued[0][1]))


class PrealerteDetecteurRapide(unittest.TestCase):
    def _evt(self, state="INDICATOR_WATCH", sens="BAISSIER", **extra):
        base = {"market": "BTC", "state": state, "price": 47725.0, "feed_source": "Bybit BTCUSDT", "indicator_direction": sens,
                "m15_direction": -1 if sens == "BAISSIER" else 1, "m1_direction": -1, "m3_direction": -1, "m5_direction": -1,
                "plan": plan_detecteur()}
        base.update(extra)
        return base

    def test_ligne_dans_les_deux_veilles_avec_plan_valide(self):
        for state in ("INDICATOR_WATCH", "REVERSAL_WATCH"):
            sortie = ab._evenement_fast_vers_telegram({}, self._evt(state))
            fr, en = "\n".join(sortie[1]), "\n".join(sortie[2])
            self.assertEqual(fr.count("📍 Où attendre"), 1, state)
            self.assertEqual(en.count("📍 Where to wait"), 1, state)
            self.assertIn("48081,13 → 48252,14", fr)
            self.assertFalse(ab.contient_niveaux(fr))
            self.assertFalse(ab.contient_niveaux(en))
            self.assertNotIn("Où attendre", en)

    def test_aucune_ligne_si_plan_absent_perime_invalide_ou_sens_oppose(self):
        for extra in (dict(plan=None), dict(plan=plan_detecteur(fresh=False)), dict(plan=plan_detecteur(geometry_valid=False)),
                      dict(plan=plan_detecteur(strategy_valid=False)), dict(plan=plan_detecteur(entry_low=None)),
                      dict(plan=plan_detecteur(entry_low=48300.0, entry_high=48100.0)),
                      dict(plan=plan_detecteur(strategy="DAY", entry_timeframe="H1")), dict(plan=plan_detecteur(direction="LONG")),
                      dict(plan=plan_detecteur(tv_price=None), price=None)):
            sortie = ab._evenement_fast_vers_telegram({}, self._evt(**extra))
            self.assertNotIn("Où attendre", "\n".join(sortie[1]), extra)
            self.assertNotIn("Where to wait", "\n".join(sortie[2]), extra)

    def test_titre_inchange_avec_ou_sans_la_ligne(self):
        for state in ("INDICATOR_WATCH", "REVERSAL_WATCH"):
            avec = ab._evenement_fast_vers_telegram({}, self._evt(state))
            sans = ab._evenement_fast_vers_telegram({}, self._evt(state, plan=None))
            self.assertEqual(ab.titre_notification("\n".join(avec[1])), ab.titre_notification("\n".join(sans[1])), state)
            self.assertEqual(ab.titre_notification("\n".join(avec[2]), anglais=True),
                             ab.titre_notification("\n".join(sans[2]), anglais=True), state)

    def test_savoir_plus_contient_la_strategie_pour_les_veilles_d_entree(self):
        for state in ("INDICATOR_WATCH", "REVERSAL_WATCH"):
            etat = {}
            ab._evenement_fast_vers_telegram(etat, self._evt(state))
            fr, en = etat["fast_detail"]["BTC"], etat["fast_detail_en"]["BTC"]
            self.assertIn("Comment entrer (stratégie)", fr, state)
            self.assertIn("Passe en vue 1 h (SWING)", fr, state)
            self.assertIn("La 3 min sert de contexte", fr, state)
            self.assertIn("How to enter (strategy)", en, state)
            self.assertIn("Switch to the 1 h view", en, state)
            self.assertFalse(ab.contient_niveaux(fr), state)
            self.assertFalse(ab.contient_niveaux(en), state)
            self.assertEqual(ab.titre_notification(fr), "🧠 EXPLICATION\nBTC · le pourquoi du signal")

    def test_savoir_plus_sans_plan_valide_est_generique(self):
        etat = {}
        ab._evenement_fast_vers_telegram(etat, self._evt(plan=None))
        fr = etat["fast_detail"]["BTC"]
        self.assertIn("Comment entrer (stratégie)", fr)
        self.assertNotIn("📍 Où attendre (plan", fr)
        self.assertIn("pas disponible pour le moment", fr)

    def test_agitation_du_marche_inchangee_pas_de_strategie(self):
        etat = {}
        ab._evenement_fast_vers_telegram(etat, self._evt("MARKET_ACTIVE", sens="INDECIS"))
        fr = etat["fast_detail"]["BTC"]
        self.assertNotIn("Comment entrer", fr)
        self.assertNotIn("Où attendre", fr)
        self.assertIn("Ce n'est pas une entrée" if "Ce n'est pas une entrée" in fr else "Elle ne constitue pas une entrée", fr)


if __name__ == "__main__":
    unittest.main()
