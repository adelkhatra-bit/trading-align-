"""Keep canonical ALIGN scope and post-cleanup architecture unambiguous."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AlignDocumentationScopeTests(unittest.TestCase):
    def test_historical_source_doc_is_marked_obsolete_and_keeps_cleanup_evidence(self):
        source = (ROOT / "docs" / "ALIGN_SOURCE_DE_VERITE.md").read_text(encoding="utf-8")
        self.assertIn("DOCUMENT PÉRIMÉ", source)
        self.assertIn("ALIGN TABLEAU", source)
        self.assertIn("ont été retirés de l'arbre actif", source.lower())
        self.assertIn("PR #960, fusionnée le 25/11/2026", source)
        self.assertNotIn("pas encore retirés de main tant que la PR n'est pas fusionnée", source)
        self.assertNotIn("retrait proposé, non encore appliqué à main", source)
        self.assertNotIn("Leur retrait de main n'est pas effectif", source)

    def test_historical_system_map_redirects_to_active_architecture(self):
        source = (ROOT / "docs" / "ALIGN_SYSTEM_MAP.md").read_text(encoding="utf-8")
        self.assertIn("DOCUMENT PÉRIMÉ", source)
        self.assertIn("docs/ALIGN_ARCHITECTURE.md", source)
        self.assertIn("PR #960, fusionnée le 25/11/2026", source)
        self.assertNotIn("Ils restent présents sur main tant que cette PR n'est pas fusionnée", source)
        self.assertNotIn("Retrait proposé par PR #960", source)

    def test_code_agent_and_runtime_ai_are_separate_in_active_architecture(self):
        source = (ROOT / "docs" / "ALIGN_ARCHITECTURE.md").read_text(encoding="utf-8")
        self.assertIn("## 9. IA et commentaires", source)
        self.assertIn("Les agents de code et l'IA runtime sont deux rôles séparés", source)
        self.assertIn("La seule autorité pour un nouveau signal officiel reste ALIGN TABLEAU", source)


if __name__ == "__main__":
    unittest.main()
