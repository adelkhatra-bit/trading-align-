"""Régression : la carte CONFLUENCE MICRO ne repart pas chaque minute quand seuls RSI, volume, cours ou source du cours changent."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


def conf(rsi, prix, feed="M15", d="HAUSSIER", etat_rsi="NORMAL", micro="M1 LONG • M3 LONG • M5 NEUTRE • M15 LONG"):
    return ("👀 ALIGN FAST — BTC CONFLUENCE MICRO EN FORMATION • " + d + "\n━━━━━━━━━━━━━━━\n💵 Prix TradingView " + feed + " : " + prix
            + "\n🧭 Indicateurs clôturés : " + micro
            + "\n📊 RSI M1/M3/M5/M15 : " + rsi + " • RSI " + etat_rsi + " • vol OK | Vol M5 0.22x / Vol M15 1.54x • 🧠 Savoir plus")


class ConfluenceRepetee(unittest.TestCase):
    def test_lectures_du_moment_ne_relancent_pas(self):
        e = {}
        self.assertFalse(ab.doublon_message(e, conf("57.01/55.11/55.81/49.83", "47,797.17"), t=1000))
        self.assertTrue(ab.doublon_message(e, conf("51.29/55.13/53.81/48.9", "47,797.28", "M3"), t=1180))
        self.assertTrue(ab.doublon_message(e, conf("58.1/56.13/57.18/50.5", "47,806.13", "M3"), t=1300))

    def test_vrai_changement_passe(self):
        e = {}
        self.assertFalse(ab.doublon_message(e, conf("57/55/55/49", "47,797.17"), t=1000))
        self.assertFalse(ab.doublon_message(e, conf("57/55/55/49", "47,797.17", d="BAISSIER"), t=1100))
        self.assertFalse(ab.doublon_message(e, conf("71/70/69/68", "47,797.17", etat_rsi="SURACHAT"), t=1200))
        self.assertFalse(ab.doublon_message(e, conf("57/55/55/49", "47,797.17", micro="M1 LONG • M3 LONG • M5 LONG • M15 LONG"), t=1300))

    def test_titres(self):
        self.assertEqual(ab.titre_notification(conf("1/2/3/4", "47,797.17")), "⏳ ATTENDS\nBTC · pas encore dans la zone")
        self.assertEqual(ab.titre_notification(conf("1/2/3/4", "47,797.17", d="BAISSIER")), "⏳ ATTENDS\nBTC · pas encore dans la zone")
        self.assertEqual(ab.titre_notification("🎙 COACH COMMENTATEUR\n👁 EN DIRECT\n━━━━━━━━━━━━━━━\n📊 BILAN 15 MIN\nBTC (prix actuel) : 47801,31"),
                         "🎙 BILAN 15 MIN\nBTC · point du marché")
        self.assertEqual(ab.titre_notification("🎙 GROSSE MÈCHE HAUTE — PRESSION VENDEUSE POSSIBLE\n━━━━━━━━━━━━━━━\nBTC : 47811,29"),
                         "🕯 MÈCHE HAUTE\nBTC · prudence si LONG")
        self.assertEqual(ab.titre_notification("🧠 ALIGN FAST — EXPLICATION BTC\n━━━━━━━━━━━━━━━\nÉvénement : MARKET_ACTIVE"),
                         "🧠 EXPLICATION\nBTC · le pourquoi du signal")
        self.assertEqual(ab.titre_notification("🔄 ALIGN FAST — GOLD RETOURNEMENT EN FORMATION • BAISSIER\n💵 Prix TradingView M15 : 2,650.10"),
                         "🔄 RETOURNEMENT ↓\nGOLD · peut baisser, pas d'entrée — attends la clôture")


if __name__ == "__main__":
    unittest.main()
