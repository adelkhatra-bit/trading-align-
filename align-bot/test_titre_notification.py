"""La 1re ligne (celle de la notification) dit en 2-3 mots quoi faire ; les menus restent inchangés."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab

SEP = "━━━━━━━━━━━━━━━"


class TitreNotification(unittest.TestCase):
    def test_prealerte(self):
        t = f"BTC\n{SEP}\nALIGN FAST — BTC\nPRÉALERTE M1/M3/M5\ntendance locale SHORT (2/3) — pas un signal Pine"
        self.assertEqual(ab.titre_notification(t), "🟡 BTC — PRÉALERTE SHORT")

    def test_setup(self):
        t = f"🟠 ALIGN FAST — BTC SETUP\n{SEP}\n💵 Prix TradingView M15 : 47,749.93\n📍 Zone Pine M15 proche ou atteinte\n🧭 Sens surveillé : LONG"
        self.assertEqual(ab.titre_notification(t), "🟠 BTC — ZONE PROCHE LONG")

    def test_agitation_et_live(self):
        self.assertEqual(ab.titre_notification(f"ALIGN FAST — BTC MARCHÉ EN FORTE AGITATION\n{SEP}\nIMPULSION HAUSSIÈRE RAPIDE"),
                         "⚡ BTC — ÇA BOUGE FORT ↑")
        self.assertEqual(ab.titre_notification(f"EN DIRECT DU LIVE — BTC\n{SEP}\nÇA CASSE : dernier plus haut cassé"),
                         "📺 BTC — ÇA CASSE")

    def test_resultats_et_attente(self):
        self.assertEqual(ab.titre_notification("🏁 CLÔTURE CONFIRMÉE — TP ATTEINT — 🟠 BTC\n🟢 LONG"), "🎯 BTC — TP ATTEINT")
        self.assertEqual(ab.titre_notification(f"POURQUOI ALIGN ? — GOLD\n{SEP}\nDIVERGENCE DES SOURCES\n— ATTENTE"), "⏳ GOLD — ATTENDRE")

    def test_anglais(self):
        t = f"BTC\n{SEP}\nALIGN FAST — BTC\nPRÉALERTE M1/M3/M5\ntendance locale LONG"
        self.assertEqual(ab.titre_notification(t, anglais=True), "🟡 BTC — PRE-ALERT LONG")

    def test_menu_inchange(self):
        menu = f"MES MARCHÉS\n{SEP}\nTouche pour cocher / décocher\nCochés en ce moment : BTC + GOLD"
        self.assertIsNone(ab.titre_notification(menu))
        self.assertEqual(ab.avec_titre_notification(menu), menu)

    def test_idempotent(self):
        t = f"BTC\n{SEP}\nPRÉALERTE M1/M3/M5\ntendance locale SHORT"
        une = ab.avec_titre_notification(t)
        self.assertEqual(ab.avec_titre_notification(une), une)
        self.assertTrue(une.startswith("🟡 BTC — PRÉALERTE SHORT\n"))


if __name__ == "__main__":
    unittest.main()


class TitreEntrees(unittest.TestCase):
    def test_entrees_btc_et_gold(self):
        for m in ("BTC", "GOLD"):
            for sens, icone in (("SHORT", "🔴"), ("LONG", "🟢")):
                t = f"🎯 ENTRÉE PINE VALIDÉE — DAY 🟠 {m} : {sens} 47662.98 • zone 47600–47700\n🛑 SL Pine 47750"
                self.assertEqual(ab.titre_notification(t), f"{icone} {m} — ENTRÉE {sens}")
                self.assertEqual(ab.titre_notification(f"{icone} {m} - {sens}\n📌 Entrée 47662"), f"{icone} {m} — ENTRÉE {sens}")

    def test_vente_achat(self):
        t = "🎯 ENTRÉE PINE VALIDÉE — DAY 🥇 GOLD : VENTE 2650.5 • zone 2648–2652"
        self.assertEqual(ab.titre_notification(t), "🔴 GOLD — ENTRÉE SHORT")
