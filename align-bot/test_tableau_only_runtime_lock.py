"""Le démarrage production verrouille toute la chaîne sur ALIGN TABLEAU."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent


class TableauOnlyRuntimeLock(unittest.TestCase):
    def test_bot_force_le_mode_canonique_avant_chargement_et_traitement(self):
        source = (ROOT / "align_bot.py").read_text(encoding="utf-8")
        main = source.split("def main():", 1)[1].split('\n\nif __name__', 1)[0]
        verrou = 'os.environ["ALIGN_TABLEAU_CANONICAL_ONLY"] = "1"'
        self.assertIn(verrou, main)
        self.assertLess(main.index(verrou), main.index("charger_etat()"))

    def test_feeder_force_le_mode_canonique_avant_le_premier_poll(self):
        source = (ROOT / "align_tv_mailbox_feeder.py").read_text(encoding="utf-8")
        main = source.split("def main():", 1)[1].split('\n\nif __name__', 1)[0]
        verrou = 'os.environ["ALIGN_TABLEAU_CANONICAL_ONLY"] = "1"'
        self.assertIn(verrou, main)
        self.assertLess(main.index(verrou), main.index("while True:"))

    def test_bridge_force_le_mode_canonique_avant_la_creation_du_serveur(self):
        source = (ROOT / "align_tv_bridge.py").read_text(encoding="utf-8")
        main = source.split("def main():", 1)[1].split('\n\nif __name__', 1)[0]
        verrou = 'os.environ["ALIGN_TABLEAU_CANONICAL_ONLY"] = "1"'
        self.assertIn(verrou, main)
        self.assertLess(main.index(verrou), main.index("make_handler(store)"))

    def test_worker_est_tableau_only_par_defaut_et_dans_wrangler(self):
        worker = (ROOT.parent / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
        wrangler = (ROOT.parent / "cloud" / "align-tv-mailbox" / "wrangler.toml").read_text(encoding="utf-8")
        self.assertIn('String(env.ALIGN_TABLEAU_CANONICAL_ONLY ?? "1") !== "0"', worker)
        self.assertIn('String(env.ALIGN_TABLEAU_TEST_ALLOW_LEGACY ?? "") !== "1"', worker)
        self.assertIn('payload.source !== TABLEAU_SOURCE', worker)
        self.assertIn('sources: canonique ? [TABLEAU_SOURCE]', worker)
        self.assertIn('ALIGN_TABLEAU_CANONICAL_ONLY = "1"', wrangler)

    def test_worker_decrit_le_verrou_dans_ses_tests(self):
        tests = (ROOT.parent / "cloud" / "align-tv-mailbox" / "test_worker.mjs").read_text(encoding="utf-8")
        self.assertIn('ALIGN_TABLEAU_CANONICAL_ONLY: "0"', tests)
        self.assertIn('"ancien Pine rejeté en production"', tests)
        self.assertIn('"Micropulse rejeté en production"', tests)


if __name__ == "__main__":
    unittest.main()
