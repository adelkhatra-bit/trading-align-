"""Adel, 1er janvier 2027, 22 h 29 : un abonne francais recoit tout en francais, un abonne anglais tout en anglais, news de derniere minute et discours compris."""
import re
import unittest
import unittest.mock

import align_bot as ab
import align_news_langue as nl
import economic_news as en
import test_news_urgentes as tu

T = 1_800_000_000
ANGLAIS = re.compile(r"\b(the|speaks|claims|rate|sales|press conference|statement|high|medium|low|wait|hits|attack|after|price)\b", re.I)
FRANCAIS = re.compile(r"[àâçéèêîôùû]|\b(le|la|les|des|une|avant|prévu|marchés|attends|plutôt|dans|sur|news usa)\b", re.I)


def envoyer(texte, anglais):
    """Le texte tel que Telegram le recoit, par le vrai `telegram` du robot ; seul l'appel reseau est remplace."""
    sortie = []
    with unittest.mock.patch.object(ab, "_telegram_sortant_autorise", lambda *a: True), unittest.mock.patch.object(ab, "LANG_EN", {"7"} if anglais else set()), \
         unittest.mock.patch.object(ab, "http_json", lambda url, corps=None, **k: sortie.append(corps) or {"ok": True, "result": {"message_id": 1}}):
        ab.telegram("sendMessage", chat_id="7", text=texte)
    return re.sub(r"https?://\S+", "", re.sub(r"<[^>]+>", "", ab.urllib.parse.parse_qs(sortie[0].decode())["text"][0]))


def evenement(titre, impact="High", pays="USD", **k):
    return en.normaliser_evenement({"title": titre, "country": pays, "date": T, "impact": impact, "forecast": "3.1%", "previous": "3.0%", **k}, T)


def urgente(reponse_traduction):
    """(message, bande) d'une news urgente : 1er appel IA = classement, 2e = traduction du titre."""
    reps, bande = [tu.reponse(markets=["GOLD"], directions={"GOLD": "BEARISH"}), reponse_traduction], []
    with unittest.mock.patch.object(ab, "ia", lambda *a, **k: reps.pop(0)), unittest.mock.patch.object(ab, "live_publier", bande.append), unittest.mock.patch.object(ab, "TOKEN", ""):
        return ab.news_urgentes({}, T, lire=lambda u: tu.rss("Missile attack hits port - Reuters", 300)), bande[0]


class LangueDesNews(unittest.TestCase):
    def test_news_urgente_francaise_puis_anglaise(self):
        texte, bande = urgente("Une attaque de missile touche un port")
        fr, an = (" ".join(envoyer(texte, a).split()) for a in (False, True))
        self.assertIn("Une attaque de missile touche un port (Reuters)", fr)
        self.assertNotIn("Missile attack", fr)
        self.assertIsNone(ANGLAIS.search(fr))
        self.assertIn("Missile attack hits port", an)
        self.assertIsNone(FRANCAIS.search(an), FRANCAIS.search(an))
        self.assertIn("Actualité: Une attaque", bande)
        self.assertIn("Breaking news: Missile attack hits port", bande)

    def test_traduction_absente_ou_suspecte_jamais_de_titre_anglais(self):
        for mauvaise in ("", "Missile attack hits port", "The port is hit by a missile after the attack", "Attaque : voir https://x.io", '{"a": 1}', "Une attaque tue 12 personnes"):
            fr = " ".join(envoyer(urgente(mauvaise)[0], False).split())
            self.assertIn("Dépêche importante : conflit ou attaque (Reuters)", fr, mauvaise)
            self.assertNotIn("Missile", fr)

    def test_le_message_garde_son_autorisation_d_envoi(self):
        self.assertTrue(urgente("Une attaque de missile touche un port")[0].startswith("🚨 NEWS DE DERNIÈRE MINUTE\n📰 "))

    def test_annonces_et_discours_dans_les_deux_langues(self):
        cas = [evenement("FOMC Press Conference"), evenement("Fed Chair Powell Speaks"), evenement("Core CPI m/m"), evenement("Unemployment Claims", "Medium"),
               evenement("Core CPI m/m", actual="3.4%"), evenement("ECB Press Conference", pays="EUR")]
        for e in cas:
            lignes = "\n".join(en.impact_lines(e))
            for t in (f"📰 NEWS USA DANS 1 H — 14:30\n🗞 {e['titre']}\n🛑 Évite toute nouvelle position à partir de 14:15\n🔒 En position ? Vérifie ton SL ; ne le déplace pas sans validation du coach\n"
                      f"🔢 Prévu : 3.1% • avant : 3.0%\n{lignes}\n🔎 {en.source_line(e)}",
                      f"🎤 DISCOURS {en.zone(e)} DANS 1 H — 14:30\n🗞 {e['titre']} (impact {e['impact']})\n{lignes}",
                      f"📰 COMPTE RENDU APRÈS NEWS — {e['titre']}\n{en.facts_line(e)}\n\n{lignes}\n\n🧠 Analyse de la réaction prix par l'IA ALIGN\nLe marché hésite.",
                      f"🎤 RETOUR DU DISCOURS — {e['titre']}\n🕒 Commencé à 14:30\n🟠 BTC : 🟢 HAUSSE (+120.0 en 30 min)\n📈 Ce que le prix a fait depuis le début, pas une prévision.\n🛡 Attends le message d'entrée."):
                fr, an = envoyer(t, False), envoyer(t, True)
                self.assertNotIn(e["titre"], fr)
                self.assertIsNone(ANGLAIS.search(re.sub(r"Forex Factory / Fair Economy", "", fr)), fr)
                reste = [l for l in an.split("\n") if FRANCAIS.search(l)]
                self.assertEqual(reste, [], an)
                self.assertIn(e["titre"], an)

    def test_une_entree_previent_avant_la_news_dans_la_langue_de_chacun(self):
        """23 h 01 : « quand il y a une news, il faut qu'on arrive un peu avant »."""
        h = lambda t: "14:30"
        e = evenement("Core CPI m/m")
        av = lambda etat, m="BTC", t=T: nl.avertissement(etat, m, t, en.proche, h)
        self.assertEqual(av({"cal": {"ev": [e]}}, t=T - 3000), "Inflation sous-jacente (mois) à 14:30")      # 50 minutes avant
        self.assertEqual(av({"cal": {"ev": [e]}}, t=T - 3700), "")
        self.assertEqual(nl.titre_origine("News USA : Inflation sous-jacente (mois) à 14:30"), "News USA : Core CPI m/m à 14:30")
        etat = {"news_urg_derniere": {"t": T, "titre": "Une attaque (Reuters)", "marches": ["GOLD"]}}
        self.assertEqual(av(etat, "GOLD", T + 600), "Une attaque (Reuters) à 14:30")
        self.assertEqual((av(etat, "BTC", T + 600), av(etat, "GOLD", T + 1900), av({})), ("", "", ""))

    def test_lecture_chaque_minute_sans_appeler_l_ia_plus_souvent(self):
        lus, appels, etat = [], [], {}
        lire = lambda u: lus.append(1) or tu.rss("Missile attack hits port", 300)
        with unittest.mock.patch.object(ab, "ia", lambda *a, **k: appels.append(1) or ""), unittest.mock.patch.object(ab, "TOKEN", ""):
            for s in range(0, 601, 20):
                ab.news_urgentes(etat, T + s, lire=lire)
        self.assertLessEqual(len(appels), 3)
        rien = []
        for s in range(0, 601, 20):
            ab.news_urgentes(etat, T + 5000 + s, lire=lambda u: rien.append(1) or "<rss></rss>")
        self.assertGreaterEqual(len(rien), 10)

    def test_la_depeche_forte_est_gardee_pour_les_entrees(self):
        etat, reps = {}, [tu.reponse(markets=["GOLD"], directions={"GOLD": "BEARISH"}), "Une attaque de missile touche un port"]
        with unittest.mock.patch.object(ab, "ia", lambda *a, **k: reps.pop(0)), unittest.mock.patch.object(ab, "live_publier", lambda t: None), unittest.mock.patch.object(ab, "TOKEN", ""):
            ab.news_urgentes(etat, T, lire=lambda u: tu.rss("Missile attack hits port - Reuters", 300))
        self.assertEqual(etat["news_urg_derniere"], {"t": T, "titre": "Une attaque de missile touche un port (Reuters)", "marches": ["GOLD"]})

    def test_un_message_sans_news_ne_change_pas(self):
        for t in ("✅ ENTRY READY, ENTREE CONFIRMEE — BTCUSD  VENTE\nEntree  49272.67", "👀 PRE-ALERTE, RETEST LONG — BTCUSD  48890.23\n🟩 ACHAT (long) possible", "🟥 SIGNAL HIGH RISK"):
            self.assertEqual(nl.en_francais(t), t)
            self.assertEqual(nl.avant_anglais(t), t)

    def test_les_cles_du_calendrier_gardent_le_titre_d_origine(self):
        self.assertEqual(evenement("Fed Chair Powell Speaks")["titre"], "Fed Chair Powell Speaks")
        self.assertEqual(en.famille(evenement("Fed Chair Powell Speaks"))[0], "parole")


if __name__ == "__main__":
    unittest.main()
