"""Régression : une carte ALIGN FAST SETUP dont seul le cours « 47,749.93 » change n'est pas renvoyée en boucle."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


def setup(prix, sens="LONG"):
    return ("🟠 ALIGN FAST — BTC SETUP\n━━━━━━━━━━━━━━━\n"
            f"💵 Prix TradingView M15 : {prix}\n📍 Zone Pine M15 proche ou atteinte\n"
            f"🧭 Sens surveillé : {sens}\n⏳ Déclencheur non confirmé : aucune entrée autorisée.")


class AntiRepetitionPrixAnglais(unittest.TestCase):
    def test_meme_carte_prix_different_est_un_doublon(self):
        etat = {}
        self.assertFalse(ab.doublon_message(etat, setup("47,749.93"), t=1000))
        self.assertTrue(ab.doublon_message(etat, setup("47,774.63"), t=2800))
        self.assertTrue(ab.doublon_message(etat, setup("47,788.59"), t=4000))

    def test_changement_de_sens_passe(self):
        etat = {}
        self.assertFalse(ab.doublon_message(etat, setup("47,749.93", "LONG"), t=1000))
        self.assertFalse(ab.doublon_message(etat, setup("47,749.93", "SHORT"), t=1100))

    def test_lecture_des_nombres(self):
        self.assertEqual(ab._nombre_float("47,749.93"), 47749.93)
        self.assertEqual(ab._nombre_float("47 749,93"), 47749.93)
        self.assertEqual(ab._nombre_float("0,102"), 0.102)
        self.assertEqual(ab._NOMBRE_RE.findall("amplitude 60 s : 0,102% • 47,749.93 • 47 749,93"),
                         ["60", "0,102", "47,749.93", "47 749,93"])


if __name__ == "__main__":
    unittest.main()
