"""Garde-fou : la version du userscript doit être identique dans l'en-tête et dans le code.

Sans version incrémentée, Tampermonkey ne recharge jamais le script installé
(cause de l'incident des infobulles masquées, PR #1327).
"""
import re
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "docs" / "live" / "align-bande-live.user.js"


class VersionBandeTests(unittest.TestCase):
    def test_entete_et_constante_identiques(self):
        texte = SCRIPT.read_text(encoding="utf-8")
        entete = re.search(r"@version\s+([0-9.]+)", texte)
        constante = re.search(r"const VERSION = '([0-9.]+)'", texte)
        self.assertIsNotNone(entete)
        self.assertIsNotNone(constante)
        self.assertEqual(entete.group(1), constante.group(1))

    def test_version_au_moins_12236(self):
        texte = SCRIPT.read_text(encoding="utf-8")
        version = re.search(r"@version\s+([0-9.]+)", texte).group(1)
        self.assertGreaterEqual(tuple(int(x) for x in version.split(".")), (12, 2, 36))


if __name__ == "__main__":
    unittest.main()
