"""Adel, 27 décembre : message court, prix TradingView et TopStep alignés, le reste dans « Savoir plus »."""
import html
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import align_bot as ab
import align_tableau_source as src

NIV = [("Entrée", "50517.20", "50795"), ("SL", "50830.00", "51110"), ("TP 1", "50060.00", "50340"), ("TP 2", "49780.00", "50060"), ("TP 3", "49060.09", "49340")]
PRE = ("🎯 BTC — PRÉ-ALERTE : le prix se rapproche d’une zone de vente\n🟥 VENTE (short) possible\nZone : 50517.20 - 50788.98 (1 h)\n📍 Entrée visée : 50517.20 (bord de la zone)\n"
       "🛑 SL prévu : 50830.00\n🎯 TP 1 prévu : 50060.00\n🎯 TP 2 prévu : 49780.00\n🎯 TP 3 prévu : 49060.09\n🏦 TopStep : entrée 50795, SL 51110, TP 50340 / 50060 / 49340\n"
       "🧭 Unités : 5m ▼ 4h ▲\n🟢 RSI 5 min : 58 ▲\n⛔ Pas d'entrée pour l'instant : la 4 h est contre. Surveille seulement.\n"
       "N'entre pas encore : attends le message d'entrée.\n📰 News USA : CPI m/m à 14:30. Le prix peut sauter ton stop.\nRéf. BTC-261226-1300")
PLAN = ("🟠 BTC — ALIGN TABLEAU\n✅ ENTRY READY — entrée confirmée\n🟥 VENTE\n👉 ENTRE TOUT DE SUITE, le prix a touché l'entrée annoncée\nEntrée  50517.20  (TopStep 50795)\nStop  50830.00  (TopStep 51110)\n"
        "TP 1  50060.00  (TopStep 50340)\nTP 2  49780.00  (TopStep 50060)\nTP 3  49060.09  (TopStep 49340)\n" + src.RISQUE + "\nRéf. BTC-261226-1300")


def decouper(texte):
    r = src.rendu_telegram(texte)
    table = re.search(r"<pre>(.*?)</pre>", r, re.S)
    volet = re.search(r"<blockquote expandable>(.*?)</blockquote>", r, re.S)
    visible = re.sub(r"<blockquote.*?</blockquote>|<pre>.*?</pre>", "", r, flags=re.S)
    return visible, [x.split("  ") for x in table.group(1).split("\n")] if table else [], volet.group(1) if volet else "", table.group(1) if table else ""


class MessageCourt(unittest.TestCase):
    def test_les_deux_colonnes_sont_alignees_avec_les_prix_exacts(self):
        for texte in (PRE, PLAN):
            bloc = decouper(texte)[3].split("\n")
            self.assertEqual(bloc[0].split(), ["TradingView", "TopStep"])
            for ligne, (nom, tv, top) in zip(bloc[1:], NIV):
                self.assertTrue(ligne.startswith(nom))
                self.assertEqual(ligne.split()[-2:], [tv, top])
            self.assertEqual({len(x) for x in bloc}, {len(bloc[0])})
            self.assertLessEqual(len(bloc[0]), 30)      # tient sur un téléphone

    def test_le_recit_est_replie_mais_jamais_une_mise_en_garde(self):
        visible, _, volet, _ = decouper(PRE)
        for x in ("Zone :", "🧭 Unités", "RSI 5 min", "Réf."):
            self.assertIn(x, volet)
            self.assertNotIn(x, visible)
        for x in ("⛔ Pas d'entrée", "N'entre pas encore", "📰 News USA", "VENTE (short)"):
            self.assertIn(x, visible)
        self.assertIn(src.RISQUE, decouper(PLAN)[0])      # l'avertissement des abonnés reste visible

    def test_aucun_prix_perdu_et_ligne_inconnue_visible(self):
        for texte in (PRE, PLAN, src.en_anglais(PRE), src.en_anglais(PLAN)):
            rendu = html.unescape(re.sub(r"<[^>]+>", "", src.rendu_telegram(texte)))
            for n in re.findall(r"\d+\.\d+", texte):
                self.assertIn(n, rendu)
        self.assertIn("Phrase nouvelle 123", decouper(PLAN + "\nPhrase nouvelle 123")[0])

    def test_topstep_incomplet_reste_ecrit(self):
        r = src.rendu_telegram(PRE.replace("🎯 TP 2 prévu : 49780.00\n", ""))
        self.assertIn("🏦 TopStep : entrée 50795, SL 51110, TP 50340 / 50060 / 49340", r)

    def test_caracteres_speciaux_echappes(self):
        self.assertIn("a &lt; b &amp; c", src.rendu_telegram("titre\na < b & c"))

    def envoyer(self, faux):
        with mock.patch.object(ab, "TELEGRAM_HTML", True), mock.patch.object(ab, "http_json", side_effect=faux), \
                mock.patch.object(ab, "_telegram_sortant_autorise", return_value=True):
            ab.TELEGRAM_PULL_CONTEXT.tableau_envoi = ("7", PLAN)
            try:
                return ab.telegram("sendMessage", chat_id="7", text=PLAN)
            finally:
                ab.TELEGRAM_PULL_CONTEXT.tableau_envoi = None

    def test_si_telegram_refuse_la_mise_en_page_le_message_part_quand_meme(self):
        import urllib.parse
        vus = []

        def faux(url, data=None, **k):
            vus.append(urllib.parse.parse_qs(data.decode()))
            if "parse_mode" in vus[-1]:
                raise RuntimeError("HTTP Error 400: Bad Request")
            return {"ok": True, "result": {"message_id": 1}}
        self.assertTrue(self.envoyer(faux)["ok"])
        self.assertEqual(len(vus), 2)
        self.assertEqual(vus[1]["text"][0], PLAN)


if __name__ == "__main__":
    unittest.main()
