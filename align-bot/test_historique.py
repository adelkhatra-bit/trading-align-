"""Historique complet : tout est gardé, une seule fois, avec les prix du graphique, et jamais publié."""
import json
import os
import pathlib
import tempfile
import unittest

import align_bot as ab
import align_historique as h
import align_stats
from test_arrivee_zone import PlanPrevu, arrivee

ICI = pathlib.Path(__file__).resolve().parent
WORKFLOW = (ICI.parent / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8")


class Historique(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.chemin = os.path.join(self.d.name, "h", "t.jsonl")
        self.avant, h.CHEMIN = h.CHEMIN, self.chemin

    def tearDown(self):
        h.CHEMIN = self.avant
        self.d.cleanup()

    def lignes(self):
        return [json.loads(x) for x in open(self.chemin, encoding="utf-8")]

    def test_pre_alerte_avec_tous_ses_niveaux(self):
        h.noter_alerte(arrivee(texte=PlanPrevu.TEXTE, zone_low=48503.17, zone_high=48806.51), "livre", 1000)
        l = self.lignes()[0]
        for cle, val in (("entree_visee", 48806.51), ("sl_prevu", 48491.40), ("tp1_prevu", 49244.81), ("tp3_prevu", 49502.35), ("valide", 49190.2),
                         ("rsi5", 41.0), ("rsi15", 47.0), ("zone_low", 48503.17), ("prix", 49050.0), ("statut", "livre")):
            self.assertEqual(l[cle], val, cle)
        self.assertEqual(l["texte"], PlanPrevu.TEXTE)

    def test_un_meme_statut_n_est_ecrit_qu_une_fois(self):
        etat, evt = {}, arrivee(texte=PlanPrevu.TEXTE)
        for t in (1, 2, 3):
            ab.noter_statut(etat, evt, "setup_deja_annonce", t)
        ab.noter_statut(etat, evt, "livre", 4)
        self.assertEqual([l["statut"] for l in self.lignes()], ["setup_deja_annonce", "livre"])

    def test_position_terminee_une_seule_fois_avec_ses_points(self):
        s = align_stats.nouveau()
        s["fermees"] = [{"m": "BTC", "sens": "SHORT", "entry": 49637.0, "sortie": 49400.0, "motif": "tp", "tp": 1, "t": 1, "fin": 2}]
        self.assertEqual((h.noter_positions(s, 10), h.noter_positions(s, 11)), (1, 0))
        self.assertEqual((self.lignes()[0]["points"], self.lignes()[0]["type"]), (237.0, "position"))

    def test_jamais_bloquant(self):
        self.assertFalse(h.ecrire({"a": 1}, "/proc/interdit/x.jsonl"))


class Conservation(unittest.TestCase):
    def test_sauvegarde_privee_restauree_et_jamais_publiee(self):
        self.assertIn("key: align-historique-${{ github.run_id }}\n          restore-keys: align-historique-", WORKFLOW)
        self.assertIn("key: align-historique-${{ github.run_id }}-${{ github.run_attempt }}", WORKFLOW)
        for bloc in WORKFLOW.split("uses: actions/upload-artifact")[1:]:
            self.assertNotIn("historique", bloc.split("- name:")[0])
        self.assertIn("ALIGN_HISTORIQUE: historique/tableau.jsonl", WORKFLOW)
        self.assertIn("historique/", (ICI / ".gitignore").read_text(encoding="utf-8"))

    def test_bougies_1_min_gardees(self):
        self.assertIn("m1", ab.BOUGIES_UT)


if __name__ == "__main__":
    unittest.main()
