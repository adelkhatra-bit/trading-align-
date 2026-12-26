"""DXY CONSULTATIF — Adel, 26 décembre.

Le dollar est une CONFIRMATION COMPLÉMENTAIRE, jamais une condition obligatoire.
Favorable, défavorable, neutre ou indisponible : aucun de ces états ne doit annuler une
préparation GOLD, supprimer un ordre ou empêcher une entrée qui satisfait ALIGN TABLEAU.

Ce fichier couvre les six vérifications demandées :
  1. GOLD ACHAT non annulé par un dollar haussier.
  2. GOLD VENTE non annulé par un dollar baissier.
  3. Absence de DXY : ni préparation ni ordre supprimés.
  4. L'avis dollar reste disponible à titre consultatif.
  5. Les autres filtres GOLD (reglage_refuse, mémoire de risque) bloquent toujours.
  6. Les quatre points d'appel, un par un, et aucun blocage DXY indirect ailleurs.
"""
import pathlib
import re
import unittest
from unittest import mock

import align_bot as ab
from test_micropulse import T0, normalise
from test_micropulse_visuel import (DXY_BAISSIER, DXY_HAUSSIER, or_long, or_short,
                                    plan_or_long, plan_or_short)

MAINTENANT = T0 / 1000 + 5
SOURCE = pathlib.Path(ab.__file__).read_text(encoding="utf-8")


def _porte(evt, plan_retour, dxy, marche="GOLD"):
    with mock.patch.object(ab, "plan_indicateur", return_value=plan_retour), \
         mock.patch.object(ab, "dxy_info", return_value=dxy):
        return ab.niveaux_visuels_micropulse(marche, evt, {}, maintenant=MAINTENANT)


class GoldJamaisBloqueParLeDollar(unittest.TestCase):
    """1, 2 et 3 : le scénario GOLD va au bout quel que soit l'état du dollar."""

    def test_1_gold_achat_passe_avec_dollar_haussier(self):
        evt, motif = _porte(or_long(), plan_or_long(), DXY_HAUSSIER)
        self.assertIsNone(motif)
        self.assertEqual(evt["entry"], 3649.01)

    def test_2_gold_vente_passe_avec_dollar_baissier(self):
        evt, motif = _porte(or_short(), plan_or_short(), DXY_BAISSIER)
        self.assertIsNone(motif)
        self.assertEqual(evt["entry"], 3649.01)

    def test_3_gold_passe_sans_aucune_donnee_dxy(self):
        """Le fail-closed est supprimé : plus de DXY du tout ne supprime plus rien."""
        for evt_src, plan_src in ((or_long(), plan_or_long()), (or_short(), plan_or_short())):
            with self.subTest(sens=evt_src.get("sens")):
                evt, motif = _porte(evt_src, plan_src, None)
                self.assertIsNone(motif)
                self.assertIsNotNone(evt["entry"])

    def test_3bis_dollar_dans_la_zone_neutre_ne_bloque_pas(self):
        evt, motif = _porte(or_short(), plan_or_short(), (105.0, 0.0, 60))
        self.assertIsNone(motif)


class AvisDollarResteDisponible(unittest.TestCase):
    """4 : l'information dollar est conservée, à titre consultatif."""

    def test_4_avis_present_quand_le_dollar_ne_confirme_pas(self):
        evt, motif = _porte(or_short(), plan_or_short(), DXY_BAISSIER)
        self.assertIsNone(motif)
        self.assertEqual(evt["avis_dollar"], "dollar_non_confirme")

    def test_4bis_avis_indisponible_quand_pas_de_dxy(self):
        evt, _ = _porte(or_short(), plan_or_short(), None)
        self.assertEqual(evt["avis_dollar"], "dollar_indisponible")

    def test_4ter_avis_vide_quand_le_dollar_confirme(self):
        evt, _ = _porte(or_short(), plan_or_short(), DXY_HAUSSIER)
        self.assertIsNone(evt["avis_dollar"])

    def test_4quater_la_fonction_davis_calcule_toujours_juste(self):
        with mock.patch.object(ab, "dxy_info", return_value=DXY_BAISSIER):
            self.assertEqual(ab.dollar_avis_or({}, "GOLD", "SHORT", maintenant=MAINTENANT),
                             "dollar_non_confirme")
            self.assertIsNone(ab.dollar_avis_or({}, "GOLD", "LONG", maintenant=MAINTENANT))
            self.assertIsNone(ab.dollar_avis_or({}, "BTC", "SHORT", maintenant=MAINTENANT))


class LesAutresFiltresBloquentToujours(unittest.TestCase):
    """5 : supprimer le blocage dollar n'ouvre aucune autre vanne."""

    def test_5_plan_non_confirme_refuse_toujours(self):
        self.assertEqual(_porte(or_short(), plan_or_short(confirmed=False), DXY_HAUSSIER),
                         (None, "plan_visuel_non_confirme"))

    def test_5bis_prix_hors_zone_refuse_toujours(self):
        self.assertEqual(_porte(or_short(), plan_or_short(price_in_zone=False), DXY_HAUSSIER),
                         (None, "prix_hors_zone_visuelle"))

    def test_5ter_sens_different_refuse_toujours(self):
        self.assertEqual(_porte(or_short(), plan_or_long(), DXY_HAUSSIER),
                         (None, "sens_different_du_plan_visuel"))

    def test_5quater_reglage_refuse_garde_son_pouvoir_de_blocage(self):
        """reglage_refuse doit TOUJOURS pouvoir annuler prep et ordre : on le vérifie dans la source."""
        bloc = re.findall(r'motif_rg = reglage_refuse\([^\n]*\n\s*if motif_rg:\n\s*cle\["prep"\] = False',
                          SOURCE)
        self.assertEqual(len(bloc), 3, "reglage_refuse doit garder ses 3 blocages")

    def test_5quinquies_memoire_de_risque_garde_son_pouvoir(self):
        self.assertIn('cle.pop("ordre", None)', SOURCE)
        self.assertGreaterEqual(SOURCE.count('cle["prep"] = False'), 3)


class LesQuatrePointsDAppel(unittest.TestCase):
    """6 : les quatre appels, un par un, et aucun blocage indirect ailleurs."""

    def test_6_exactement_quatre_appels(self):
        self.assertEqual(SOURCE.count("dollar_avis_or("), 5,
                         "1 définition + 4 points d'appel")

    def test_6bis_aucun_appel_ne_bloque(self):
        """Après chaque appel, aucun return / prep=False / pop(ordre) dans les 4 lignes suivantes."""
        lignes = SOURCE.splitlines()
        for i, ligne in enumerate(lignes):
            if "dollar_avis_or(" not in ligne or ligne.lstrip().startswith("def "):
                continue
            suite = "\n".join(lignes[i + 1:i + 5])
            with self.subTest(ligne=i + 1):
                self.assertNotIn('cle["prep"] = False', suite)
                self.assertNotIn('cle.pop("ordre"', suite)
                self.assertNotRegex(suite, r'\breturn out\b')
                self.assertNotRegex(suite, r'return None, avis_dollar')

    def test_6ter_lancien_blocage_a_disparu(self):
        self.assertNotIn("DOLLAR_FILTRE", SOURCE)
        self.assertNotIn("dollar_refuse_or", SOURCE)
        self.assertNotIn("return None, motif_dollar", SOURCE)

    def test_6quater_aucun_autre_chemin_bloquant_sur_le_dxy(self):
        """dxy_info ne doit servir qu'à l'avis et à l'affichage, jamais à une condition d'entrée."""
        lignes = SOURCE.splitlines()
        for i, ligne in enumerate(lignes):
            if "dxy_info(" not in ligne or "def dxy_info" in ligne:
                continue
            suite = "\n".join(lignes[i:i + 3])
            with self.subTest(ligne=i + 1):
                self.assertNotIn('cle["prep"] = False', suite)
                self.assertNotIn('cle.pop("ordre"', suite)

    def test_6quinquies_btc_jamais_concerne(self):
        with mock.patch.object(ab, "dxy_info", return_value=None):
            self.assertIsNone(ab.dollar_avis_or({}, "BTC", "LONG", maintenant=MAINTENANT))
            self.assertIsNone(ab.dollar_avis_or({}, "BTC", "SHORT", maintenant=MAINTENANT))


if __name__ == "__main__":
    unittest.main()
