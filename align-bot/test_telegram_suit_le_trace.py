"""Adel, 27 decembre 16 h 25 : « comment ca se fait que le pre-tracage est arrive et qu'on n'a pas eu la prealerte sur Telegram ? »."""
import pathlib
import unittest
from unittest import mock

import align_tableau_source as src
import test_parcours_entree as parcours

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
BLOC = PINE.split("// ═══ SCENARIO SUIVI SANS ENTREE ═══")[1].split("// ═══ ZONES D'ATTENTE ET ZONE VISEE ═══")[0]
CASSE = ("👀 TRAIT CASSE, SANS ENTREE — {sym}  {mot} · La zone a ete touchee, puis une bougie 1 min a ferme {cote}{trait} · Prix  {prix} · "
         "N'entre pas : {motif} · Information seulement, attends ENTRY READY.")


class Rappel(unittest.TestCase):
    def test_le_retour_de_16_h_23_est_annonce(self):
        """Zone annoncee a 15 h 46, prix parti a 287 points, revenu 37 minutes plus tard."""
        self.assertIn(">= 1.5 * arrPortee", PINE)
        self.assertGreaterEqual(287, 1.5 * 150)
        self.assertIn("(array.get(arrVuLoin, i) ? 0.5 : 4) * 3600000", PINE)
        self.assertLess(src.ARRIVEE_MEMOIRE_MS, 30 * 60_000)      # le robot ne retient jamais ce que le graphique a decide d'envoyer

    def test_le_trace_dit_quand_telegram_a_ete_prevenu(self):
        self.assertIn("(Telegram ", PINE)


class TraitCasse(unittest.TestCase):
    def test_seulement_les_zones_que_le_moteur_refuse_et_en_miroir(self):
        self.assertIn("bool refusee = nz(d240) == -cz or not f_zoneEntree(array.get(zt, i), cz)", BLOC)
        self.assertIn("if vSens != 0 or gOn or cE > 0\n        nS := 0", BLOC)
        self.assertIn("float nC = nS == 1 ? cP : cQ", BLOC)
        self.assertIn("(nS == 1 ? close > trait : close < trait)", BLOC)

    def test_ne_touche_jamais_au_moteur(self):
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        for nom in ("nCasse", "nTrait", "f_annonceLe"):
            self.assertNotIn(nom, moteur)
        for ecrit in ("vSens :=", "gSens :=", "cE :=", "vEnt :="):
            self.assertNotIn(ecrit, BLOC)


class Diffusion(parcours.ParcoursEntree):
    @mock.patch.object(src, "sans_entree_possible", return_value=False)      # le texte reste vérifié ; l'envoi est coupé (test_messages_utiles)
    def test_arrive_sur_telegram_sans_creer_de_position(self, _):
        for tk, sym, sens, ref, mot, cote, trait, prix, motif in (
                ("CRYPTO:BTCUSD", "BTCUSD", "SHORT", "BTC-261226-1300", "VENTE (short)", "sous ", "49826.47", "49808.00", "la 4 h est CONTRE"),
                ("FOREXCOM:XAUUSD", "XAUUSD", "LONG", "OR-261226-1300", "ACHAT (long)", "au-dessus de ", "3612.40", "3612.90", "zone 15 min sans surcharge 5 et 15 min avant")):
            avant = len(self.envois)
            self.alerte("PREPARATION", tk, self.T0 + 360_000, sens=sens, scenario=ref,
                        texte=CASSE.format(sym=sym, mot=mot, cote=cote, trait=trait, prix=prix, motif=motif))
            self.assertEqual(len(self.envois), avant + 1)
            recu = self.envois[-1]
            self.assertIn("TRAIT CASSÉ, SANS ENTRÉE", recu)
            self.assertIn("La zone a été touchée, puis une bougie 1 min a fermé " + cote + trait, recu)
            self.assertIn("N'entre pas : " + motif, recu)
            self.assertIn("LINE BROKEN, NO ENTRY", src.en_anglais(recu))
        self.assertFalse((self.etat.get("stats_tableau") or {}).get("ouvertes"))


if __name__ == "__main__":
    unittest.main()
