import pathlib
import unittest


SOURCE = pathlib.Path(__file__).with_name("align_bot.py").read_text(encoding="utf-8")


class SignalDeliveryPriorityTests(unittest.TestCase):
    def test_market_signals_are_flushed_before_optional_live_tasks(self):
        start = SOURCE.index("def un_tour(etat, chats):")
        end = SOURCE.index("\nSTATE_SCHEMA_VERSION =", start)
        worker = SOURCE[start:end]

        market_loop = worker.index("for nom_marche, pair in MARCHES.items():")
        first_flush = worker.index("# Publication prioritaire")
        live_screen = worker.index("ecran_vers_telegram(etat)")
        self.assertLess(market_loop, first_flush)
        self.assertLess(first_flush, live_screen)
        self.assertIn("_envoyer_envois_telegram(etat, chats, envois)", worker[first_flush:live_screen])
        self.assertIn("nb_envois_prioritaires = len(envois)", worker[first_flush:live_screen])
        early_block = worker[first_flush:live_screen]
        self.assertIn("if TOKEN:", early_block)
        self.assertIn("envois.clear()", early_block)
        self.assertLess(early_block.index("if TOKEN:"), early_block.index("envois.clear()"))

    def test_optional_messages_keep_their_later_delivery_pass(self):
        start = SOURCE.index("def un_tour(etat, chats):")
        end = SOURCE.index("\nSTATE_SCHEMA_VERSION =", start)
        worker = SOURCE[start:end]

        news = worker.index("news_urgentes(etat)")
        later_flush = worker.index("if TOKEN:\n        _envoyer_envois_telegram(etat, chats, envois)")
        prepare = worker.index("preparer_chaines(etat)")
        self.assertLess(news, later_flush)
        self.assertLess(later_flush, prepare)
        self.assertIn("nb_envois_prepares = nb_envois_prioritaires + len(envois) if TOKEN else len(envois)", worker)
        self.assertIn('print(f"{nb_envois_prepares} message(s) préparé(s)', worker)

    def test_only_one_shared_delivery_implementation_exists(self):
        self.assertEqual(SOURCE.count("def _envoyer_envois_telegram("), 1)
        self.assertEqual(SOURCE.count("for t in envois:"), 1)


if __name__ == "__main__":
    unittest.main()
