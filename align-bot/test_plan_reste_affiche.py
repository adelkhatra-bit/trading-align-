"""Adel, 27 décembre 18 h 36 : « dès qu'il arrive sur le point d'entrée, il ne faut pas l'enlever s'il redescend. Il faut laisser le plan »."""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import align_tableau_source as src
import test_parcours_entree as parcours

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
BLOC = PINE.split("// ═══ LE PLAN RESTE AFFICHE ═══")[1].split("// ═══ ZONES D'ATTENTE ET ZONE VISEE ═══")[0]
DESSIN = PINE.split("// ═══ ZONES D'ATTENTE ET ZONE VISEE ═══")[1]


class Plan(unittest.TestCase):
    def test_reste_jusqu_a_la_cassure_une_position_ou_4_h(self):
        self.assertIn("if vSens != 0 or gOn\n        pS := 0", BLOC)
        self.assertIn("(pS == 1 ? close < pB : close > pH) or time - pT > 4 * 3600000", BLOC)
        self.assertIn("else if pS == cote and not pAnnule      // 14 h 23 : « pourquoi on a encore le long en gris ? il est annule, on devrait recalculer » : zone suivante\n                int garde = f_rangProche(pB, pH, cote)", DESSIN)

    def test_btc_et_or_achat_et_vente(self):
        self.assertIn("if bonneUT and solide and moteurActif and barstate.isconfirmed", BLOC)
        self.assertNotIn("estBtc", BLOC)
        self.assertNotIn("estOr", BLOC)
        self.assertIn("pC := pS == 1 ? cP : cQ", BLOC)

    def test_le_plan_s_affiche_aussi_quand_le_prix_est_deja_dans_la_zone(self):
        self.assertIn("rz == 1 and close >= bi ? math.max(0.0, close - hi) : rz == -1 and close <= hi ? math.max(0.0, bi - close) : na", BLOC)

    def test_memoire_l_etat_copie_dure_3_jours_mais_le_calcul_garde_5_jours(self):
        self.assertIn("(joursMesure == 0 ? barstate.islast or time > timenow - 3 * 86400000 : ", PINE)
        self.assertIn("f_recent() => barstate.islast or time > timenow - 5 * 86400000", PINE)
        self.assertEqual(PINE.count("if f_recent()"), 4)

    def test_aucune_entree_ne_lit_le_plan_affiche(self):
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        for nom in ("pCasse", "pContact", "pTrait", "f_rangProche"):
            self.assertNotIn(nom, moteur)
        for ecrit in ("vSens :=", "gSens :=", "cE :=", "vEnt :="):
            self.assertNotIn(ecrit, BLOC)

    def test_trait_casse_sans_contact_bipe_selon_sa_case(self):
        """1er janvier 2027 : alerte de la version 64 conservée, avec sa propre case (remplace le retrait du 28 décembre)."""
        self.assertIn("if not pContact and pN >= 2 and not pDeja and not nCasse\n", BLOC)
        self.assertIn("if voirTrait and (nCasse or pCasse)\n", BLOC)
        self.assertIn("pCas := time", BLOC)      # l'heure reste écrite sur le trait


class Diffusion(parcours.ParcoursEntree):
    @mock.patch.object(src, "sans_entree_possible", return_value=False)      # le texte reste vérifié ; l'envoi est coupé (test_messages_utiles)
    def test_btc_et_or_recus_sans_position(self, _):
        for tk, sym, sens, ref, mot, cote, trait, motif in (
                ("CRYPTO:BTCUSD", "BTCUSD", "SHORT", "BTC-261226-1300", "VENTE (short)", "sous ", "49899.00", " et la 4 h est CONTRE"),
                ("FOREXCOM:XAUUSD", "XAUUSD", "LONG", "OR-261226-1300", "ACHAT (long)", "au-dessus de ", "3612.40", "")):
            avant = len(self.envois)
            self.alerte("PREPARATION", tk, self.T0 + 360_000, sens=sens, scenario=ref, texte=(
                f"👀 TRAIT CASSE, SANS ENTREE — {sym}  {mot} · Le prix s'est approche 3 fois sans toucher la zone, puis une bougie 1 min a ferme {cote}{trait}"
                f" · Prix  {trait} · N'entre pas : la zone n'a pas ete touchee{motif} · Information seulement, attends ENTRY READY."))
            self.assertEqual(len(self.envois), avant + 1)
            recu = self.envois[-1]
            self.assertIn("Le prix s'est approché 3 fois sans toucher la zone, puis une bougie 1 min a fermé " + cote + trait, recu)
            self.assertIn("N'entre pas : la zone n'a pas été touchée" + motif, recu)
            anglais = src.en_anglais(recu)
            self.assertIn("Price came close 3 times without touching the zone", anglais)
            self.assertIn("Do not enter: the zone was not touched", anglais)
        self.assertFalse((self.etat.get("stats_tableau") or {}).get("ouvertes"))


if __name__ == "__main__":
    unittest.main()
