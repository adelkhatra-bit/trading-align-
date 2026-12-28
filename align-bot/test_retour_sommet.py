"""Adel, 27 décembre 22 h 13 : le BTC revient deux fois sur son sommet sans zone connue ; la zone, créée après la chute, était dessinée en arrière."""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import align_tableau_source as src
import test_parcours_entree as parcours

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]


class HeureDesZones(unittest.TestCase):
    def test_l_heure_est_celle_ou_le_moteur_connait_la_zone(self):
        self.assertIn("array.set(nivT, x, bar_index == 0 ? na : time)", MOTEUR)      # plus ancienne que le calcul : pas d'heure inventee
        self.assertIn('"\\nvue le " + str.format_time(array.get(etat.zc, x), "dd/MM HH:mm", "Europe/Paris")', PINE)

    def test_les_listes_restent_alignees(self):
        for liste in ("solB", "solH", "solT", "solR", "solC", "solX"):
            self.assertEqual(MOTEUR.count(f"array.push({liste}, "), 1 if liste == "solX" else 2, liste)      # la 2e fois : l'order block 5 min, après les décisions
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
        for x in ("time - dit >= 4 * 3600000", "repli >= atr15", "-s * bord - ext > atr15", "vSens == 0 and not gOn", "barstate.isconfirmed", "pS != s"):
            self.assertIn(x, f)
        self.assertNotIn("f_retourExt", MOTEUR)

    @mock.patch.object(src, "sans_entree_possible", return_value=False)      # le texte reste vérifié ; l'envoi est coupé (test_messages_utiles)
    def test_message_btc_et_or(self, _):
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


class TitreDuJournal(parcours.ParcoursEntree):
    """Adel, 28 décembre 1 h 37 : le journal disait « ARRIVEE SUR ZONE » alors que l'or était à 9 points."""

    def test_le_titre_dit_si_la_zone_est_proche_ou_touchee(self):
        self.assertIn('(touchee ? "👆 ZONE TOUCHEE — " : "🎯 ZONE PROCHE — ")', PINE)
        self.assertNotIn('"🎯 ARRIVEE SUR ZONE', PINE)

    def test_ancien_et_nouveau_titre_donnent_le_meme_message(self):
        corps = " — ACHAT (long) — XAUUSD{} · Zone  3603.45 - 3609.81   (15 min) · Entree visee  3609.81   (bord de la zone) · SL prevu  3602.84 · TP 1 prevu  3620.19 · Prix  3618.40, a 8.59 de la zone"
        for nouveau, etat, attendu in (("🎯 ZONE PROCHE", "", "PRÉ-ALERTE"), ("👆 ZONE TOUCHEE", " · Etat  zone touchee", "ZONE TOUCHÉE")):
            evt = lambda titre: {"evenement": "ZONE_APPROCHEE", "marche": "GOLD", "sens": "LONG", "texte": titre + corps.format(etat)}
            self.assertTrue(src.est_arrivee(evt(nouveau)))
            self.assertEqual(src.est_touchee(evt(nouveau)), bool(etat))
            self.assertEqual(src._lignes_message(evt(nouveau)), src._lignes_message(evt("🎯 ARRIVEE SUR ZONE")))
            self.assertIn(attendu, src._lignes_message(evt(nouveau))[0])


if __name__ == "__main__":
    unittest.main()
