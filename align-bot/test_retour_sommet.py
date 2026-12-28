"""Adel, 27 décembre 22 h 13 : le BTC revient deux fois sur son sommet sans zone connue ; la zone, créée après la chute, était dessinée en arrière."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import align_tableau_source as src
import test_parcours_entree as parcours

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]


class HeureDesZones(unittest.TestCase):
    def test_l_heure_est_celle_ou_le_moteur_connait_la_zone(self):
        self.assertIn("array.set(nivT, x, bar_index == 0 ? na : time)", MOTEUR)      # plus ancienne que le calcul : pas d'heure inventee
        self.assertIn('"   vue le " + str.format_time(array.get(etat.zc, x), "dd/MM HH:mm", "Europe/Paris")', PINE)

    def test_les_listes_restent_alignees(self):
        for liste in ("solB", "solH", "solT", "solR", "solC", "solX"):
            self.assertEqual(MOTEUR.count(f"array.push({liste}, "), 1, liste)
        for liste in ("solB", "solH", "solT", "solR", "solC"):
            self.assertEqual(MOTEUR.count(f"array.remove({liste}, x)"), 1, liste)

    def test_aucune_decision_ne_lit_l_heure(self):
        for ligne in MOTEUR.split("\n"):
            code = ligne.split("//")[0]
            if ("solC" in code or "nivT" in code) and "Etat.new(" not in code:      # Etat.new ne fait que transporter
                self.assertFalse(any(v in code for v in ("cE", "pEnt", "vEnt", "gEnt", "cNeuf")), ligne)


class Retour(parcours.ParcoursEntree):
    def test_une_fois_par_cote_et_jamais_pres_d_une_zone(self):
        f = PINE.split("f_retourExt(int s, float bord) =>")[1].split("float retS =")[0]
        for x in ("time - dit >= 4 * 3600000", "repli >= atr15", "-s * bord - ext > atr15", "vSens == 0 and not gOn", "barstate.isconfirmed"):
            self.assertIn(x, f)
        self.assertNotIn("f_retourExt", MOTEUR)

    def test_message_btc_et_or(self):
        for tk, m, sens, mot, en in (("CRYPTO:BTCUSD", "BTCUSD", "SHORT", "SOMMET", "HIGH"), ("FOREXCOM:XAUUSD", "XAUUSD", "LONG", "CREUX", "LOW")):
            avant = len(self.envois)
            t = (f"👀 RETOUR SUR LE DERNIER {mot} — {m} · Niveau  50285.05  (TopStep 50590) · Retournement possible, aucune zone ici et la 4 h est CONTRE"
                 " · Information seulement, attends ENTRY READY.")
            self.alerte("PREPARATION", tk, self.T0 + 60_000, sens=sens, scenario="BTC-261228-0004", texte=t)
            self.assertEqual(len(self.envois), avant + 1)
            x = self.envois[-1]
            for attendu in (f"RETOUR SUR LE DERNIER {mot}", "50285.05", "aucune zone ici", "4 h est CONTRE", "attends"):
                self.assertIn(attendu, x)
            self.assertIn(f"BACK TO THE LAST {en}", src.en_anglais(x)); self.assertIn("no zone here", src.en_anglais(x))


if __name__ == "__main__":
    unittest.main()
