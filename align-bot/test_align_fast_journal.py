import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.modules.setdefault("websockets", types.SimpleNamespace(connect=None))

import align_fast_detector as afd  # noqa: E402


class JournalAlerteTest(unittest.TestCase):
    def test_sans_chemin_aucune_ecriture(self):
        with mock.patch.object(afd, "ALIGN_JOURNAL_PATH", ""):
            afd._journaliser_alerte({"etat": "SETUP"})  # ne doit rien lever

    def test_ajoute_une_ligne_json_par_evenement(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "journal.jsonl")
            with mock.patch.object(afd, "ALIGN_JOURNAL_PATH", chemin):
                afd._journaliser_alerte({"etat": "SETUP", "prix": 3604.5})
                afd._journaliser_alerte({"etat": "ENTRY_READY", "prix": 3610.3})
            with open(chemin, encoding="utf-8") as f:
                lignes = [json.loads(x) for x in f if x.strip()]
            self.assertEqual([l["etat"] for l in lignes], ["SETUP", "ENTRY_READY"])
            self.assertEqual(lignes[1]["prix"], 3610.3)

    def test_chemin_invalide_ne_leve_pas(self):
        with mock.patch.object(afd, "ALIGN_JOURNAL_PATH", "/chemin/inexistant/x/y.jsonl"):
            afd._journaliser_alerte({"etat": "SETUP"})


if __name__ == "__main__":
    unittest.main()
