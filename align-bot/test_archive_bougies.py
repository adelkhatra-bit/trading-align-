"""L'archive des bougies TradingView.

Adel, 25 decembre : TradingView refuse l'export sur son abonnement Essential.
Le robot recoit pourtant ces bougies a chaque tour : on les ecrit au passage.
"""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import align_bot as ab


def _serie(debut, n, pas):
    return [{"t": debut + i * pas, "o": 100 + i, "h": 101 + i, "l": 99 + i, "c": 100.5 + i} for i in range(n)]


class ArchiveBougies(unittest.TestCase):

    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        ab._BOUGIES_DERNIERE.clear()
        self._patch = patch.object(ab, "BOUGIES_DOSSIER", self.dossier)
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        ab._BOUGIES_DERNIERE.clear()

    def _lire(self, marche, ut):
        chemin = os.path.join(self.dossier, marche + "_" + ut + ".jsonl")
        if not os.path.exists(chemin):
            return []
        with open(chemin, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]

    def test_la_bougie_en_formation_n_est_jamais_archivee(self):
        """La derniere bougie bouge encore : l'archiver falsifierait l'historique."""
        S = {"m5": _serie(1000, 5, 300)}
        ab.enregistrer_bougies("BTC", S)
        lignes = self._lire("BTC", "m5")
        self.assertEqual(len(lignes), 4, "4 cloturees sur 5")
        self.assertEqual(lignes[-1][0], 1000 + 3 * 300)

    def test_aucun_doublon_quand_le_robot_repasse(self):
        S = {"m5": _serie(1000, 5, 300)}
        ab.enregistrer_bougies("BTC", S)
        ab.enregistrer_bougies("BTC", S)
        ab.enregistrer_bougies("BTC", S)
        self.assertEqual(len(self._lire("BTC", "m5")), 4)

    def test_les_nouvelles_bougies_s_ajoutent(self):
        ab.enregistrer_bougies("BTC", {"m5": _serie(1000, 5, 300)})
        ab.enregistrer_bougies("BTC", {"m5": _serie(1000, 9, 300)})
        lignes = self._lire("BTC", "m5")
        self.assertEqual(len(lignes), 8)
        self.assertEqual([x[0] for x in lignes], [1000 + i * 300 for i in range(8)])

    def test_un_redemarrage_ne_duplique_rien(self):
        """La memoire est vide au demarrage : la derniere date est relue du fichier."""
        ab.enregistrer_bougies("BTC", {"m5": _serie(1000, 5, 300)})
        ab._BOUGIES_DERNIERE.clear()                      # comme apres un redemarrage
        ab.enregistrer_bougies("BTC", {"m5": _serie(1000, 5, 300)})
        self.assertEqual(len(self._lire("BTC", "m5")), 4)

    def test_chaque_marche_et_chaque_unite_ont_leur_fichier(self):
        S = {"m5": _serie(1000, 4, 300), "h1": _serie(1000, 4, 3600)}
        ab.enregistrer_bougies("BTC", S)
        ab.enregistrer_bougies("GOLD", S)
        for marche in ("BTC", "GOLD"):
            for ut in ("m5", "h1"):
                self.assertEqual(len(self._lire(marche, ut)), 3, marche + " " + ut)

    def test_la_minute_est_archivee(self):
        """Exclue jusqu'au 26 decembre (volume). Gardee depuis le 27 : la confirmation de l'entree se fait en 1 min."""
        self.assertIn("m1", ab.BOUGIES_UT)
        ab.enregistrer_bougies("BTC", {"m1": _serie(1000, 5, 60)})
        self.assertEqual(len(self._lire("BTC", "m1")), 4)      # la 5e est encore en formation

    def test_l_archive_ne_casse_jamais_l_analyse(self):
        """Un dossier impossible ne doit pas empecher le robot de travailler."""
        with patch.object(ab, "BOUGIES_DOSSIER", "/proc/interdit/impossible"):
            self.assertEqual(ab.enregistrer_bougies("BTC", {"m5": _serie(1000, 5, 300)}), 0)


if __name__ == "__main__":
    unittest.main()
