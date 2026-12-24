"""Messages du TABLEAU : français correct et sortie claire (stop suiveur positif = gain, pas une perte)."""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_tableau_source as src

FIN = "{t}, SORS — XAUUSD  VENTE\nSortie  3641.40  (TopStep 3656.13)\nEcart avec l'entree  {e} pts"


class Clarte(unittest.TestCase):
    def test_stop_suiveur_en_gain(self):
        t = src.clarifier(FIN.format(t="🛑 STOP TOUCHE", e="+6.64"))
        self.assertIn("🟢 STOP SUIVEUR TOUCHÉ, SORS EN GAIN", t)
        self.assertIn("✅ Gain : +6.64 pts", t)
        self.assertNotIn("🛑", t)

    def test_stop_en_perte_reste_une_perte(self):
        t = src.clarifier(FIN.format(t="🛑 STOP TOUCHE", e="-3.51"))
        self.assertIn("🛑 STOP TOUCHÉ, SORS", t)
        self.assertIn("❌ Perte : -3.51 pts", t)

    def test_dernier_tp_et_sortie_a_l_entree(self):
        self.assertIn("✅ Gain : +20.00 pts", src.clarifier(FIN.format(t="🏁 DERNIER TP ATTEINT", e="+20")))
        self.assertIn("⚪ Sortie à l'entrée", src.clarifier(FIN.format(t="🛑 STOP TOUCHE", e="0")))

    def test_4h_neutre_jamais_dans_le_sens(self):
        t = src.clarifier("Grosses unites : 4h neutre, 1h HAUSSE, jour BAISSE, semaine BAISSE (dans le sens de la 4h)")
        self.assertEqual(t, "Grosses unités : 4h neutre, 1h HAUSSE, jour BAISSE, semaine BAISSE")
        self.assertIn("dans le sens", src.clarifier("Grosses unites : 4h BAISSE, 1h HAUSSE (dans le sens de la 4h)"))

    def test_accents_sans_toucher_aux_prix(self):
        brut = ("👀 PRE-ALERTE — XAUUSD  VENTE, tout est d'accord\nEntree prevue  3648.04  (TopStep 3663.62)\nStop prevu  3653.70\n"
                "🟥 SUPPORT casse, il devient resistance  3645.57 - 3648.36 (5 jours)\n🟩 Order block VENTE 1 h casse a la hausse\n"
                "Il est en dessous de ton entree : tu ne peux plus perdre.\nDeja a l'abri : +66.38 $/contrat\n"
                "N'entre pas encore : attends que le prix revienne a l'entree.")
        t = src.clarifier(brut)
        self.assertEqual(re.findall(r"\d+\.\d+", t), re.findall(r"\d+\.\d+", brut))
        for bon in ("PRÉ-ALERTE", "Entrée prévue", "Stop prévu", "SUPPORT cassé, il devient résistance", "1 h cassé à la hausse",
                    "ton entrée", "Déjà à l'abri", "revienne à l'entrée"):
            self.assertIn(bon, t)


if __name__ == "__main__":
    unittest.main()
