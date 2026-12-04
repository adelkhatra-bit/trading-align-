"""Tests du scénario duo Thomas / Leïla (module pur, non branché à la production)."""
import unittest

from coach_duo_scenario import LEILA, THOMAS, PHASES, repliques_duo, verifier_repliques


class CoachDuoScenario(unittest.TestCase):
    def test_chaque_phase_donne_quatre_repliques_conformes(self):
        for phase in PHASES:
            with self.subTest(phase=phase):
                reps = repliques_duo({"phase": phase, "signal_publie": True, "entree": 1.0, "sl": 0.9, "tp1": 1.1, "tp2": 1.2,
                                      "zone": (0.95, 1.0), "unites_manquantes": ["M1"], "tendance_grosse": "hausse"})
                self.assertEqual(verifier_repliques(reps), [])

    def test_intervenants_alternent_thomas_leila(self):
        reps = repliques_duo({"phase": "attente"})
        self.assertEqual([r["speaker"] for r in reps], [THOMAS, LEILA, THOMAS, LEILA])

    def test_entree_jamais_annoncee_sans_signal_publie(self):
        reps = repliques_duo({"phase": "entree", "signal_publie": False, "entree": 1.0, "sl": 0.9})
        texte = " ".join(r["fr"] for r in reps)
        self.assertNotIn("Signal publié", texte)
        self.assertIn("Pourquoi ça bloque", texte)

    def test_entree_annoncee_quand_signal_publie(self):
        reps = repliques_duo({"phase": "entree", "signal_publie": True, "entree": 2345.5, "sl": 2340.0, "tp1": 2355.0, "tp2": 2365.0})
        self.assertIn("Signal publié", reps[0]["fr"])
        self.assertIn("2345.5", reps[0]["fr"])
        self.assertIn("TP1 2355.0", reps[1]["fr"])

    def test_francais_et_anglais_ont_le_meme_nombre_de_repliques(self):
        reps = repliques_duo({"phase": "tp", "tp1": 1.1})
        self.assertEqual(len(reps), 4)
        for r in reps:
            self.assertTrue(r["fr"].strip())
            self.assertTrue(r["en"].strip())

    def test_aucune_formule_de_promesse_ni_appel_a_l_action(self):
        for phase in PHASES:
            reps = repliques_duo({"phase": phase, "signal_publie": True, "entree": 1, "sl": 0, "tp1": 2, "tp2": 3,
                                  "zone": (0, 1), "unites_manquantes": []})
            for r in reps:
                for langue in ("fr", "en"):
                    self.assertNotIn("garanti", r[langue].lower())
                    self.assertNotIn("gagnez", r[langue].lower())

    def test_phase_inconnue_retombe_sur_attente(self):
        self.assertEqual(repliques_duo({"phase": "n_importe_quoi"}), repliques_duo({"phase": "attente"}))

    def test_verifier_detecte_une_violation(self):
        mauvais = [{"speaker": THOMAS, "fr": "Gagnez garanti.", "en": "ok"},
                   {"speaker": THOMAS, "fr": "ok", "en": "ok"},
                   {"speaker": THOMAS, "fr": "ok", "en": "ok"},
                   {"speaker": LEILA, "fr": "ok", "en": "ok"}]
        problemes = verifier_repliques(mauvais)
        self.assertTrue(any("non alterné" in p for p in problemes))
        self.assertTrue(any("interdite" in p for p in problemes))


if __name__ == "__main__":
    unittest.main()
