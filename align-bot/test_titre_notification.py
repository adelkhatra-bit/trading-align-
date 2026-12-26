"""Notification sur 2 lignes : ligne 1 = emoji + 2-3 mots ; ligne 2 = marché · quoi faire. Menus inchangés."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab

S = "━━━━━━━━━━━━━━━"
T = ab.titre_notification


class Entrees(unittest.TestCase):
    def test_entrees_btc_et_gold(self):
        for m in ("BTC", "GOLD"):
            for sens, icone in (("SHORT", "🔴"), ("LONG", "🟢")):
                t = f"🎯 ENTRÉE PINE VALIDÉE — DAY 🟠 {m} : {sens} 47662.98 • zone 47600–47700"
                self.assertEqual(T(t), f"{icone} ENTRÉE {sens}\n{m} · entre maintenant")
                self.assertEqual(T(f"{icone} {m} - {sens}\n📌 Entrée 47662"), f"{icone} ENTRÉE {sens}\n{m} · entre maintenant")

    def test_vente_achat_et_statuts(self):
        self.assertEqual(T("🎯 ENTRÉE PINE VALIDÉE — DAY 🥇 GOLD : VENTE 2650.5"), "🔴 ENTRÉE SHORT\nGOLD · entre maintenant")
        self.assertEqual(T(f"🥇 GOLD\n{S}\n⌛ TROP TARD"), "⌛ TROP TARD\nGOLD · attends le suivant")
        self.assertEqual(T(f"🟠 BTC\n{S}\n🧭 Biais LONG\n✅ ENTRÉE OK"), "🟢 ENTRÉE LONG\nBTC · entre maintenant")
        self.assertEqual(T("🙅 JE N'ENTRE PAS — BTC"), "⛔ N'ENTRE PAS\nBTC · attends le suivant")


class Preparation(unittest.TestCase):
    def test_prealerte_zone_attente(self):
        self.assertEqual(T(f"BTC\n{S}\nPRÉALERTE M1/M3/M5\ntendance locale SHORT (2/3)"), "🟡 PRÉALERTE SHORT\nBTC · prépare-toi")
        self.assertEqual(T(f"🟠 ALIGN FAST — BTC SETUP\n{S}\n💵 Prix TradingView M15 : 47,749.93\n🧭 Sens surveillé : LONG"),
                         "🟠 ZONE ATTEINTE\nBTC · surveille le LONG")
        self.assertEqual(T(f"POURQUOI ALIGN ? — GOLD\n{S}\nDIVERGENCE DES SOURCES\n— ATTENTE"), "⏳ ATTENTE\nGOLD · rien à faire")

    def test_mouvements(self):
        self.assertEqual(T("👀 ALIGN FAST — BTC CONFLUENCE MICRO EN FORMATION • HAUSSIER"), "⏳ ATTENDS\nBTC · pas encore dans la zone")
        self.assertEqual(T("👀 ALIGN FAST — GOLD CONFLUENCE MICRO EN FORMATION • BAISSIER"), "⏳ ATTENDS\nGOLD · pas encore dans la zone")
        self.assertEqual(T(f"ALIGN FAST — BTC MARCHÉ EN FORTE AGITATION\n{S}\nIMPULSION HAUSSIÈRE RAPIDE"), "⏳ ATTENDS\nBTC · pas encore dans la zone")
        self.assertEqual(T("🔄 ALIGN FAST — GOLD RETOURNEMENT EN FORMATION • BAISSIER"), "🔄 RETOURNEMENT ↓\nGOLD · peut baisser, pas d'entrée — attends la clôture")
        self.assertEqual(T(f"🎙 GROSSE MÈCHE HAUTE — PRESSION VENDEUSE POSSIBLE\n{S}\nBTC : 47811,29"), "🕯 MÈCHE HAUTE\nBTC · prudence si LONG")
        self.assertEqual(T(f"EN DIRECT DU LIVE — BTC\n{S}\nÇA CASSE : dernier plus haut cassé"), "📺 ÇA CASSE\nBTC · en direct")


class Precision(unittest.TestCase):
    def test_rien_n_a_bouge_et_sens_non_confirme(self):
        self.assertEqual(T("😎 RIEN N'A BOUGÉ — 🟠 BTC   47736,04\n" + S + "\nPetites unités :"), "😴 RIEN N'A BOUGÉ\nBTC · aucune entrée, j'attends")
        self.assertEqual(T("RIEN N'A BOUGÉ — GOLD 3730,84", anglais=True), "😴 NOTHING MOVED\nGOLD · no entry, waiting")
        self.assertEqual(T(f"⚡ ALIGN FAST — BTC MARCHÉ EN FORTE AGITATION\n{S}\nFORTE AGITATION • SENS NON CONFIRMÉ"), "⚡ ÇA BOUGE FORT\nBTC · attends la zone")


class Resultats(unittest.TestCase):
    def test_tp_stop_bilan(self):
        self.assertEqual(T("🏁 CLÔTURE CONFIRMÉE — TP ATTEINT — 🟠 BTC\n🟢 LONG"), "🎯 TP ATTEINT\nBTC · SL à l'entrée")
        self.assertEqual(T("😤 STOP TOUCHÉ — BTC"), "🛑 STOP TOUCHÉ\nBTC · position fermée")
        self.assertEqual(T(f"🎙 COACH COMMENTATEUR\n👁 EN DIRECT\n{S}\n📊 BILAN 15 MIN\nBTC (prix actuel) : 47801"),
                         "🎙 BILAN 15 MIN\nBTC · point du marché")


class News(unittest.TestCase):
    def test_news_dollar_sessions(self):
        self.assertEqual(T("📰 NEWS USA DANS 1 H — CPI"), "📰 NEWS BIENTÔT\npas de nouvelle position")
        self.assertEqual(T("🚨 NEWS DE DERNIÈRE MINUTE\nUS House"), "🚨 NEWS URGENTE\nprudence, ça peut bouger")
        self.assertEqual(T("💵 DOLLAR EN FORTE BAISSE"), "💵 DOLLAR EN BAISSE\nfavorable au GOLD")
        self.assertEqual(T("🌙 FERMETURE DU GOLD DANS 40 MIN — GOLD"), "🌙 GOLD FERME\nbientôt · sécurise")
        self.assertEqual(T("📰 RÉACTION À LA NEWS — GOLD"), "📰 RÉACTION NEWS\nGOLD · le point après la news")


class Divers(unittest.TestCase):
    def test_anglais(self):
        self.assertEqual(T(f"BTC\n{S}\nPRÉALERTE M1/M3/M5\ntendance locale LONG", anglais=True), "🟡 PRE-ALERT LONG\nBTC · get ready")

    def test_secours(self):
        self.assertEqual(T("🧲 NIVEAU CLÉ — BTC\n📍 Le prix approche le plus haut d'hier"), "ℹ️ NIVEAU CLÉ\nBTC · détail dans le message")

    def test_menus_intacts(self):
        for menu in (f"MES MARCHÉS\n{S}\nTouche pour cocher\nCochés en ce moment : BTC + GOLD",
                     f"🏆 POSITIONS GAGNANTES\n{S}\nBTC SHORT +13 pips",
                     "📸 Envoie la capture de ton gain\nUne image seulement"):
            self.assertIsNone(T(menu))
            self.assertEqual(ab.avec_titre_notification(menu), menu)

    def test_idempotent_et_premieres_lignes(self):
        t = f"BTC\n{S}\nPRÉALERTE M1/M3/M5\ntendance locale SHORT"
        une = ab.avec_titre_notification(t)
        self.assertEqual(ab.avec_titre_notification(une), une)
        self.assertEqual(une.split("\n")[:2], ["🟡 PRÉALERTE SHORT", "BTC · prépare-toi"])


if __name__ == "__main__":
    unittest.main()


class EnvoiReel(unittest.TestCase):
    """Le message réellement envoyé à Telegram commence par les 2 lignes de notification, sans séparateur entre elles."""

    def _envoyer(self, texte, chat="-200"):
        from unittest import mock
        captures = []
        def fake_http(url, data=None, **kw):
            import urllib.parse
            captures.append(dict(urllib.parse.parse_qsl(data.decode())))
            return {"ok": True, "result": {"message_id": 1}}
        with mock.patch.object(ab, "http_json", side_effect=fake_http), \
             mock.patch.object(ab, "TOKEN", "t"), \
             mock.patch.object(ab, "chaine_silencieuse", return_value=False), \
             mock.patch.object(ab, "boutons_auto_chaine", return_value=None):
            ab.telegram("sendMessage", chat_id=chat, text=texte)
        return captures[-1]["text"]

    @unittest.mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_setup_deux_lignes_en_tete(self):
        t = (f"🟠 ALIGN FAST — BTC SETUP\n{S}\n💵 Prix TradingView M15 : 47,749.93\n📍 Zone Pine M15 proche ou atteinte\n"
             "🧭 Sens surveillé : LONG\n⏳ Déclencheur non confirmé : aucune entrée autorisée.")
        envoye = self._envoyer(t)
        lignes = envoye.split("\n")
        self.assertIn("🟠 ZONE ATTEINTE", lignes[0])
        self.assertEqual(lignes[1], "BTC · surveille le LONG")


class AgitationPasPrealerte(unittest.TestCase):
    def test_agitation_baissiere_avec_candidat_long(self):
        t = (f"⚡ ALIGN FAST — BTC MARCHÉ EN FORTE AGITATION\n{S}\n📉 IMPULSION BAISSIÈRE RAPIDE\n"
             "💵 Bybit BTCUSDT : 47,967.90\n📏 amplitude 60 s : 0,100%\n🧭 Candidat Pine LONG : validation MTF incomplète.\n"
             "🟡 Préalerte uniquement : surveillance zone/reprise")
        self.assertEqual(T(t), "⏳ ATTENDS\nBTC · pas encore dans la zone")


class PrealerteSansPlan(unittest.TestCase):
    """Préalerte « tendance locale » (plan Pine M15 non confirmé) : aucun plan ni zone → « attends le plan », pas « prépare-toi »."""
    FR = ("₿ BTC\n🟡 ALIGN FAST — BTC PRÉALERTE MTF • tendance locale LONG (8/12) — pas un signal Pine\n"
          "⏳ Pas encore un signal : plan Pine M15 non confirmé ; aucun Entry/SL/TP et aucune entrée autorisée. Attends.")

    def test_sans_plan_confirme(self):
        self.assertEqual(T(self.FR), "🟡 PRÉALERTE LONG\nBTC · attends le plan")
        self.assertEqual(T(self.FR, anglais=True), "🟡 PRE-ALERT LONG\nBTC · wait for the plan")

    def test_gold_et_court_terme(self):
        t = self.FR.replace("BTC", "GOLD").replace("PRÉALERTE MTF", "PRÉALERTE M1/M3/M5").replace("LONG", "SHORT")
        self.assertEqual(T(t), "🟡 PRÉALERTE SHORT\nGOLD · attends le plan")

    def test_approche_de_zone_garde_prepare_toi(self):
        t = (f"🟡 ALIGN FAST — BTC PRÉALERTE\n💵 Prix TradingView M15 : 47,749.93\n"
             "📍 Approche de la zone Pine M15 • distance 0.120%\n🧭 Sens surveillé : LONG\n⏳ Signal non validé : attendre la confirmation Pine.")
        self.assertEqual(T(t), "🟡 PRÉALERTE LONG\nBTC · prépare-toi")
