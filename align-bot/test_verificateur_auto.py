"""Vérificateur automatique : le bot se note lui-même sur ce qu'il a annoncé.

Les textes sont ceux réellement envoyés sur Telegram le 22 décembre 2026."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_verificateur as v


class SensTests(unittest.TestCase):
    def test_baisse_annoncee(self):
        self.assertEqual(v.sens_annonce("⬇️ ÇA BAISSE\nGOLD · attends la zone"), -1)
        self.assertEqual(v.sens_annonce("RÉSISTANCE ATTEINTE GOLD"), -1)

    def test_hausse_annoncee(self):
        self.assertEqual(v.sens_annonce("⬆️ ÇA MONTE\nBTC"), 1)
        self.assertEqual(v.sens_annonce("🔄 RETOURNEMENT ↑ GOLD"), 1)

    def test_pas_de_short_n_est_pas_un_short(self):
        """Le piège : « PAS DE SHORT » contient le mot SHORT."""
        self.assertEqual(v.sens_annonce("⛔ PAS DE SHORT : une zone peut faire remonter"), 0)
        self.assertEqual(v.sens_annonce("⛔ PAS DE LONG : une zone bloque au-dessus"), 0)

    def test_attendre_n_est_pas_une_annonce(self):
        for t in ("⏳ ATTENDRE : le prix est entre deux zones", "⏳ ATTENTE BTC · rien à faire",
                  "ATTENDRE • AUCUNE STRATÉGIE", "⌛ TROP TARD pour le SHORT",
                  "⏳ ZONE RÉSISTANCE touchée"):
            self.assertEqual(v.sens_annonce(t), 0, t)

    def test_texte_vide_ou_pourri(self):
        for t in (None, "", "   ", 42, []):
            self.assertEqual(v.sens_annonce(t), 0, t)


class PrixTests(unittest.TestCase):
    def test_formats_reels(self):
        self.assertAlmostEqual(v.prix_annonce("💵 Prix TradingView M3 : 3,591.84"), 3591.84)
        self.assertAlmostEqual(v.prix_annonce("Prix : 3574.43"), 3574.43)
        self.assertAlmostEqual(v.prix_annonce("💵 Prix TradingView M15 : 45,281.70"), 45281.70)

    def test_l_unite_de_temps_n_est_pas_un_prix(self):
        """« M3 » ne doit jamais être lu comme le prix 3."""
        self.assertAlmostEqual(v.prix_annonce("💵 Prix TradingView M3 : 3,591.84"), 3591.84)

    def test_sans_prix(self):
        for t in (None, "", "ÇA BAISSE", "💵 Prix : 0"):
            self.assertIsNone(v.prix_annonce(t), t)


class EnregistrerTests(unittest.TestCase):
    MSG = "⬇️ ÇA BAISSE\nGOLD · attends la zone\n💵 Prix TradingView M3 : 3,591.84"

    def test_annonce_exploitable_enregistree(self):
        j = []
        e = v.enregistrer(j, self.MSG, "GOLD", 1000.0)
        self.assertIsNotNone(e)
        self.assertEqual((e["sens"], e["marche"]), (-1, "GOLD"))
        self.assertAlmostEqual(e["prix"], 3591.84)
        self.assertEqual(len(j), 1)

    def test_rien_sans_direction_sans_prix_ou_sans_marche(self):
        for texte, marche in ((self.MSG, ""), ("⏳ ATTENDRE\n💵 Prix : 3591.84", "GOLD"),
                              ("⬇️ ÇA BAISSE", "GOLD")):
            j = []
            self.assertIsNone(v.enregistrer(j, texte, marche, 1000.0))
            self.assertEqual(j, [])

    def test_horodatage_invalide(self):
        j = []
        self.assertIsNone(v.enregistrer(j, self.MSG, "GOLD", "hier"))

    def test_journal_borne(self):
        j = []
        for i in range(v.JOURNAL_MAX + 50):
            v.enregistrer(j, self.MSG, "GOLD", 1000.0 + i)
        self.assertEqual(len(j), v.JOURNAL_MAX)


class VerifierTests(unittest.TestCase):
    def bougies(self, *couples):
        return [{"t": t, "c": c} for t, c in couples]

    def test_baisse_annoncee_et_le_prix_baisse(self):
        e = {"t": 0.0, "sens": -1, "prix": 3600.0, "marche": "GOLD"}
        b = self.bougies((0, 3600.0), (900, 3595.0), (1800, 3590.0))
        self.assertEqual(v.verifier(e, b, 3600.0), (v.JUSTE, 10.0))

    def test_baisse_annoncee_et_le_prix_monte(self):
        e = {"t": 0.0, "sens": -1, "prix": 3600.0, "marche": "GOLD"}
        b = self.bougies((0, 3600.0), (1800, 3612.0))
        self.assertEqual(v.verifier(e, b, 3600.0), (v.FAUX, -12.0))

    def test_mouvement_sous_le_seuil_est_neutre(self):
        e = {"t": 0.0, "sens": 1, "prix": 3600.0, "marche": "GOLD"}
        b = self.bougies((0, 3600.0), (1800, 3600.4))
        self.assertEqual(v.verifier(e, b, 3600.0, seuil=1.0)[0], v.NEUTRE)

    def test_avant_la_fin_du_delai(self):
        e = {"t": 0.0, "sens": -1, "prix": 3600.0, "marche": "GOLD"}
        self.assertEqual(v.verifier(e, self.bougies((0, 3600.0)), 1200.0), (v.EN_ATTENTE, None))

    def test_sans_bougie_apres_l_annonce(self):
        e = {"t": 5000.0, "sens": -1, "prix": 3600.0, "marche": "GOLD"}
        self.assertEqual(v.verifier(e, self.bougies((0, 3600.0)), 9000.0), (v.EN_ATTENTE, None))

    def test_entree_pourrie_ne_casse_rien(self):
        for e in ({}, {"t": "x", "sens": -1, "prix": 1}, {"t": 0, "sens": 0, "prix": 1}, None):
            self.assertEqual(v.verifier(e, [], 99999.0)[0], v.EN_ATTENTE)


class BilanTests(unittest.TestCase):
    def test_bilan_et_rapport(self):
        j = [{"t": 0.0, "sens": -1, "prix": 3600.0, "marche": "GOLD"},
             {"t": 0.0, "sens": 1, "prix": 3600.0, "marche": "GOLD"}]
        b = {"GOLD": [{"t": 0, "c": 3600.0}, {"t": 1800, "c": 3590.0}]}
        compte = v.bilan(j, b, 3600.0)
        self.assertEqual(compte["GOLD"][v.JUSTE], 1)
        self.assertEqual(compte["GOLD"][v.FAUX], 1)
        ligne = v.rapport(compte)[0]
        self.assertIn("GOLD", ligne)
        self.assertIn("1 justes", ligne)
        self.assertIn("50 %", ligne)

    def test_rapport_vide_si_rien_de_jugeable(self):
        self.assertEqual(v.rapport({}), [])
        self.assertEqual(v.rapport({"GOLD": {v.JUSTE: 0, v.FAUX: 0, v.NEUTRE: 0,
                                             v.EN_ATTENTE: 3, "points": 0.0}}), [])


if __name__ == "__main__":
    unittest.main()
