"""« Savoir plus » des préalertes / agitations : texte en clair (pourquoi · ce qu'on attend · quoi faire).

Avant : « Événement : INDICATOR_WATCH », « État volume Pine : DISPONIBLE (Pine transmet ici un état de disponibilité… ) »,
lignes « indisponible » : illisible pour un non-développeur. Ces tests verrouillent le texte clair, sans toucher aux entrées
(le « Savoir plus » d'une vraie ENTRÉE vient de detail_entree, inchangé) et sans jamais inventer de niveau.
"""
import types
import unittest

import align_bot as ab

CODES_INTERNES = ("INDICATOR_WATCH", "REVERSAL_WATCH", "MARKET_ACTIVE", "Événement :", "Event:",
                  "Pine transmet", "Pine provides", "État volume Pine", "Pine volume state", "Pine RSI state")


def _evt(**extra):
    base = {"price": 47664.1, "feed_source": "Bybit BTCUSDT", "indicator_direction": "BAISSIER",
            "m15_direction": -1, "m1_direction": -1, "m3_direction": -1, "m5_direction": -1,
            "rsi_1m": 38.2, "rsi_3m": 41.0, "rsi_5m": 44.5, "rsi_15m": 47.9, "plan": None}
    base.update(extra)
    return base


def _detail(state, market="BTC", **extra):
    etat = {}
    ab._fast_store_detail(etat, market, state, _evt(**extra))
    return etat["fast_detail"][market], etat["fast_detail_en"][market]


class PrealerteEnClair(unittest.TestCase):
    def test_lignes_cles_dans_l_ordre(self):
        fr, _ = _detail("INDICATOR_WATCH")
        ordre = ["Ce que je vois", "Sens surveillé : SHORT (baisse)", "Pourquoi", "Ce n'est PAS une entrée",
                 "J'attends", "À faire : rien", "Détails"]
        positions = [fr.index(x) for x in ordre]
        self.assertEqual(positions, sorted(positions))
        self.assertLess(fr.index("À faire : rien"), fr.index("Biais M15"))   # le clair d'abord, le technique ensuite

    def test_message_d_entree_attendu_suit_le_sens(self):
        self.assertIn("« ENTRÉE SHORT »", _detail("INDICATOR_WATCH")[0])
        self.assertIn("« ENTRÉE LONG »", _detail("INDICATOR_WATCH", indicator_direction="HAUSSIER", m15_direction=1)[0])
        self.assertIn("« ENTRY SHORT »", _detail("INDICATOR_WATCH")[1])
        self.assertIn("« ENTRY LONG »", _detail("INDICATOR_WATCH", indicator_direction="HAUSSIER", m15_direction=1)[1])

    def test_aucun_code_interne_ni_jargon(self):
        for state in ("INDICATOR_WATCH", "REVERSAL_WATCH", "MARKET_ACTIVE", "SETUP", "PREALERTE"):
            for texte in _detail(state):
                for code in CODES_INTERNES:
                    self.assertNotIn(code, texte, (state, code))

    def test_donnee_absente_non_affichee(self):
        fr, en = _detail("INDICATOR_WATCH", rsi_1m=None, rsi_3m=None, rsi_5m=None, rsi_15m=None)
        self.assertNotIn("indisponible", fr)
        self.assertNotIn("unavailable", en)
        self.assertNotIn("RSI M1", fr)

    def test_details_techniques_conserves_apres_le_clair(self):
        fr, en = _detail("INDICATOR_WATCH")
        # Adel, 25 decembre : « c'est pas la peine de le mettre dans les messages.
        # Les utilisateurs, ils n'ont pas besoin de savoir. » Le nom de la place de
        # marche qui fournit le tick ne doit plus apparaitre nulle part.
        self.assertNotIn("Bybit", fr)
        self.assertNotIn("source ", fr)
        for attendu in ("Biais M15 : SHORT", "RSI M15 : 47.9/100", "valide seul une entrée"):
            self.assertIn(attendu, fr)
        for attendu in ("M15 bias: SHORT", "RSI M15: 47.9/100", "neither confirms an entry"):
            self.assertIn(attendu, en)

    def test_lignes_courtes(self):
        for state in ("INDICATOR_WATCH", "REVERSAL_WATCH", "MARKET_ACTIVE"):
            for texte in _detail(state):
                for ligne in texte.splitlines():
                    self.assertLessEqual(len(ligne), 200, ligne)

    def test_anglais_et_francais_ne_se_melangent_pas(self):
        fr, en = _detail("INDICATOR_WATCH")
        self.assertIn("Ce que je vois", fr)
        self.assertNotIn("What I see", fr)
        self.assertIn("What I see", en)
        self.assertNotIn("Ce que je vois", en)
        self.assertIn("This is NOT an entry", en)

    def test_jamais_de_niveau_invente_sans_plan(self):
        for state in ("INDICATOR_WATCH", "REVERSAL_WATCH", "MARKET_ACTIVE"):
            for texte in _detail(state):
                for interdit in ("Entry indicative", "Indicative Entry", "SL ", "TP1", "ENTRÉE AUTORISÉE"):
                    self.assertNotIn(interdit, texte, (state, interdit))

    def test_gold_meme_texte(self):
        fr, _ = _detail("INDICATOR_WATCH", market="GOLD")
        self.assertIn("EXPLICATION GOLD", fr)
        self.assertIn("Ce n'est PAS une entrée", fr)

    def test_le_titre_de_notification_reste_reconnu(self):
        fr, _en = _detail("INDICATOR_WATCH")
        self.assertEqual(ab.titre_notification(fr), "🧠 EXPLICATION\nBTC · le pourquoi du signal")
        # comme en production : le titre anglais se calcule depuis le texte français
        self.assertEqual(ab.titre_notification(fr, anglais=True), "🧠 EXPLANATION\nBTC · why this signal")


class RetournementEnClair(unittest.TestCase):
    def test_retournement_explique_et_sens_traduit(self):
        fr, en = _detail("REVERSAL_WATCH", indicator_direction="HAUSSIER", anticipation="HAUSSIER", m15_direction=-1)
        self.assertIn("Retournement possible, pas confirmé", fr)
        self.assertIn("retournement vers LONG (hausse)", fr)
        self.assertIn("la tendance 15 min est SHORT", fr)
        self.assertNotIn("HAUSSIER", fr.split("Détails")[0].split("Pourquoi")[1])
        self.assertIn("reversal toward LONG (up)", en)
        self.assertIn("« ENTRÉE LONG » ou « ENTRÉE SHORT »", fr)

    def test_retournement_baissier(self):
        fr, en = _detail("REVERSAL_WATCH", anticipation="BAISSIER", m15_direction=1)
        self.assertIn("retournement vers SHORT (baisse)", fr)
        self.assertIn("reversal toward SHORT (down)", en)


class AgitationEnClair(unittest.TestCase):
    def test_sens_du_mouvement(self):
        for impulsion, fr_attendu, en_attendu in (("BAISSIER", "le prix baisse vite", "price is dropping fast"),
                                                  ("HAUSSIER", "le prix monte vite", "price is rising fast"),
                                                  ("INDECIS", "sans sens clair", "no clear direction")):
            fr, en = _detail("MARKET_ACTIVE", indicator_direction="INDECIS", impulse_direction=impulsion)
            self.assertIn(fr_attendu, fr)
            self.assertIn(en_attendu, en)

    def test_agitation_n_est_pas_un_signal(self):
        fr, en = _detail("MARKET_ACTIVE", indicator_direction="INDECIS", impulse_direction="BAISSIER")
        self.assertIn("ce n'est pas un signal", fr)
        self.assertIn("not a signal", en)
        self.assertIn("J'attends : le plan Pine 15 min", fr)
        self.assertIn("À faire : rien", fr)
        self.assertNotIn("Sens surveillé", fr)    # pas de faux « SHORT » pour une simple agitation


class AutresEtatsInchanges(unittest.TestCase):
    PLAN = types.SimpleNamespace(fresh_now=True, geometry_valid=True, has_levels=True, entry=100.0, sl=99.0,
                                 tp1=101.0, tp2=102.0, direction="LONG", confirmed=True)

    def test_etat_inconnu_garde_son_texte_mais_sans_code(self):
        fr, en = _detail("SETUP", indicator_direction="INDECIS")
        self.assertIn("Alerte de veille", fr)
        self.assertIn("Watch alert", en)
        self.assertIn("Cette alerte est une veille", fr)
        self.assertNotIn("J'attends", fr)         # on n'invente pas « j'attends le plan » pour un état dont le plan existe peut-être

    def test_plan_frais_garde_ses_niveaux_indicatifs(self):
        fr, en = _detail("SETUP", plan=self.PLAN, indicator_direction="HAUSSIER")
        self.assertIn("Entry indicative 100.00 • SL 99.00 • TP1 101.00 • TP2 102.00", fr)
        self.assertIn("Indicative Entry 100.00 • SL 99.00 • TP1 101.00 • TP2 102.00", en)
        self.assertNotIn("aucun niveau", fr)     # un plan frais peut avoir des niveaux : pas de phrase contradictoire

    def test_aucun_ordre_broker_jamais_envoye(self):
        for state in ("INDICATOR_WATCH", "MARKET_ACTIVE", "SETUP"):
            fr, _ = _detail(state)
            self.assertTrue("aucun ordre" in fr.lower() or "Aucun ordre" in fr, state)


if __name__ == "__main__":
    unittest.main()
