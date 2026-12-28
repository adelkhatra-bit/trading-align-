"""Adel, 28 décembre 0 h 15 : « il a traversé la zone d'achat, pourquoi il repropose le long ? Il a clôturé en dessous. On vise la zone 1 »."""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import align_tableau_source as src
import test_parcours_entree as parcours

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]


class Regle(unittest.TestCase):
    def test_seules_les_zones_15_min_sont_annulees_pour_de_bon(self):
        self.assertIn("if okL15 and not na(vl15) and close < vl15 - 0.5 * tailleA\n            mort15A := vl15", MOTEUR)
        self.assertIn("if okH15 and not na(vh15) and close > vh15 + 0.5 * tailleV\n            mort15V := vh15", MOTEUR)
        self.assertIn("(x == 4 and vl15 == mort15A) or (x == 5 and vh15 == mort15V) ? 1 : 0", MOTEUR)
        self.assertNotIn("mort60", PINE); self.assertNotIn("mort240", PINE)

    def test_la_largeur_reste_celle_de_la_creation(self):
        """Adel, 27 décembre 23 h 45 : « pourquoi la zone d'achat a bougé ? »"""
        self.assertIn("array.from(va240, va240, va60, va60, tailleA, tailleV)", MOTEUR)
        self.assertIn("if na(tailleA) or neuveA\n        tailleA := va15", MOTEUR)
        self.assertIn("if na(tailleV) or neuveV\n        tailleV := va15", MOTEUR)
        self.assertEqual(MOTEUR.count("tailleA :="), 1); self.assertEqual(MOTEUR.count("tailleV :="), 1)

    def test_les_deux_entrees_la_refusent(self):
        self.assertEqual(MOTEUR.count("array.get(solX, x) == 0 and (f_utEntree("), 2)
        self.assertEqual(MOTEUR.count("f_utEntree(array.get(solT, x)"), 2)

    def test_le_suiveur_la_lit_encore_puis_elle_quitte_l_ecran(self):
        suiveur = MOTEUR.index("if slS and solide and barstate.isconfirmed and array.size(solB) > 0")
        retrait = MOTEUR.index("array.remove(solB, x)")
        self.assertLess(suiveur, retrait)
        self.assertLess(retrait, MOTEUR.index("zr = vives ? array.copy(solR)"))
        self.assertLess(retrait, MOTEUR.index("array.copy(solide ? solB : zb)"))


class Message(parcours.ParcoursEntree):
    @mock.patch.object(src, "sans_entree_possible", return_value=False)      # le texte reste vérifié ; l'envoi est coupé (test_messages_utiles)
    def test_zone_cassee_part_une_fois_btc_et_or(self, _):
        for tk, m, sens, mot, cote, prix, proch, suiv in (
                ("CRYPTO:BTCUSD", "BTCUSD", "LONG", "ACHAT ANNULE", "sous 49179.00", "49168.00", "Prochaine zone d'achat  ", "48485.08 - 48824.60"),
                ("FOREXCOM:XAUUSD", "XAUUSD", "SHORT", "VENTE ANNULEE", "au-dessus de 3665.44", "3666.10", "Prochaine zone de vente  ", "3680.00 - 3690.00")):
            avant = len(self.envois)
            t = (f"❌ ZONE CASSEE, {mot} — {m} · Une bougie 1 min a ferme {cote}  (TopStep 1) · Prix  {prix} · {proch}{suiv} · Information seulement, attends ENTRY READY.")
            self.alerte("PREPARATION", tk, self.T0 + 60_000, sens=sens, scenario="BTC-261228-0004", texte=t)
            self.assertEqual(len(self.envois), avant + 1, self.envois[avant:])
            x = self.envois[-1]
            self.assertIn("❌ ZONE CASSÉE, " + ("ACHAT ANNULÉ" if sens == "LONG" else "VENTE ANNULÉE"), x)
            self.assertIn(cote, x); self.assertIn(suiv, x); self.assertIn("attends", x.lower())
            self.assertIn("ZONE BROKEN", src.en_anglais(x)); self.assertIn("zone: " if ": " in x else "zone", src.en_anglais(x))

    def test_le_graphique_ne_l_envoie_qu_apres_un_contact(self):
        self.assertIn("if pS != 0 and pContact and (pS == 1 ? close < pB : close > pH) and (na(pCaT) or ", PINE)


if __name__ == "__main__":
    unittest.main()
