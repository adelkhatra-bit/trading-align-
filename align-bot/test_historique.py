"""Historique complet : tout est gardé, une seule fois, avec les prix du graphique, et jamais publié."""
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock
import urllib.parse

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


class CopieDurable(unittest.TestCase):
    JOUR = 1798329600      # 27/12/2026 0 h UTC

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.chemin = os.path.join(self.d.name, "historique", "t.jsonl")
        self.bougies = os.path.join(self.d.name, "bougies")
        os.makedirs(self.bougies)
        self.coffre, self.appels = {}, 0
        for i in range(120):
            h.ecrire({"type": "alerte", "t": 1000 + i, "id": i}, self.chemin)
        with open(os.path.join(self.bougies, "BTC_m1.jsonl"), "w", encoding="utf-8") as f:
            for t in (self.JOUR - 120, self.JOUR - 60, self.JOUR):
                f.write(json.dumps([t, 1, 2, 0, 1]) + "\n")

    def tearDown(self):
        self.d.cleanup()

    def appel(self, url, jeton, corps=None):
        self.appels += 1
        self.assertEqual(jeton, "j")
        if corps is not None:
            for x in corps["lignes"]:
                self.assertRegex(x["cle"], r"^[hb]:[A-Za-z0-9_.-]{1,60}$")
                self.coffre.setdefault(x["cle"], x["ligne"])
            return {"ok": True, "total": len(self.coffre)}
        apres = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("apres", [""])[0]
        return {"ok": True, "lignes": [{"cle": k, "ligne": v} for k, v in sorted(self.coffre.items()) if k[0] == "h" and k > apres][:100]}

    def copier(self):
        return h.copier("https://x", "j", self.chemin, self.bougies, self.JOUR + 3600, self.appel)

    def test_tout_part_une_fois_puis_plus_rien(self):
        self.assertEqual(self.copier(), (121, 121))
        n = self.appels
        self.assertEqual((self.copier(), self.appels), ((0, None), n))

    def test_seules_les_journees_terminees_de_bougies_partent(self):
        self.copier()
        self.assertEqual({k: len(json.loads(v)) for k, v in self.coffre.items() if k[0] == "b"}, {"b:BTC_m1-2026-12-26": 2})

    def test_une_panne_ne_perd_rien(self):
        with self.assertRaises(OSError):
            h.copier("https://x", "j", self.chemin, self.bougies, self.JOUR, lambda *a: (_ for _ in ()).throw(OSError()))
        self.assertEqual(self.copier()[0], 121)

    def test_memoire_effacee_puis_relue_a_l_identique(self):
        self.copier()
        avant = open(self.chemin, encoding="utf-8").read()
        self.assertEqual(h.restaurer("https://x", "j", self.chemin, self.appel), 0)      # rien n'est écrasé
        os.remove(self.chemin)
        self.assertEqual(h.restaurer("https://x", "j", self.chemin, self.appel), 120)
        self.assertEqual(open(self.chemin, encoding="utf-8").read(), avant)

    def test_le_workflow_ne_convertit_plus_les_echecs_du_coffre_en_succes(self):
        self.assertIn("run: timeout 90 python3 align_historique.py restaurer", WORKFLOW)
        self.assertIn("run: timeout 150 python3 align_historique.py copier", WORKFLOW)
        self.assertNotIn("align_historique.py restaurer || echo", WORKFLOW)
        self.assertNotIn("align_historique.py copier || echo", WORKFLOW)
        self.assertLess(WORKFLOW.index("align_historique.py copier"), WORKFLOW.index("- name: Sauver l'historique complet"))

    def test_main_signale_une_panne_de_copie_du_coffre(self):
        with (
            mock.patch.object(h, "CHEMIN", self.chemin),
            mock.patch("align_tv_mailbox_feeder.jeton_lecture", return_value="jeton-test"),
            mock.patch.object(h, "copier", side_effect=OSError("coffre indisponible")),
        ):
            self.assertEqual(h.main(["align_historique.py", "copier"]), 1)

    def test_main_signale_une_panne_de_restauration_quand_le_cache_est_absent(self):
        chemin = os.path.join(self.d.name, "cache-absent", "tableau.jsonl")
        with (
            mock.patch.object(h, "CHEMIN", chemin),
            mock.patch("align_tv_mailbox_feeder.jeton_lecture", return_value="jeton-test"),
            mock.patch.object(h, "restaurer", side_effect=OSError("coffre indisponible")),
        ):
            self.assertEqual(h.main(["align_historique.py", "restaurer"]), 1)

    def test_main_signale_un_jeton_absent_pour_la_copie_durable(self):
        with (
            mock.patch.object(h, "CHEMIN", self.chemin),
            mock.patch("align_tv_mailbox_feeder.jeton_lecture", return_value=""),
        ):
            self.assertEqual(h.main(["align_historique.py", "copier"]), 2)

    def test_restauration_ne_requiert_pas_le_reseau_quand_le_cache_local_existe(self):
        with (
            mock.patch.object(h, "CHEMIN", self.chemin),
            mock.patch("align_tv_mailbox_feeder.jeton_lecture", return_value=""),
        ):
            self.assertEqual(h.main(["align_historique.py", "restaurer"]), 0)


if __name__ == "__main__":
    unittest.main()
