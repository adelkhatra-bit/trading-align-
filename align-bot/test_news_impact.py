"""Adel, 27 decembre : « les news, les discours [...] si ca impacte pour la baisse ou la hausse du marche, pour le Gold ou le BTC [...] sur Telegram »."""
import datetime
import os
import sys
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import align_bot as ab
import align_tableau_source as src
import economic_news as eco
import test_telegram_programmed_announcements as base


def lignes(titre, **k):
    return "\n".join(eco.impact_lines(dict({"titre": titre, "prev": "0.3%"}, **k)))


class Impact(unittest.TestCase):
    def test_deux_scenarios_avant_la_publication(self):
        t = lignes("CPI m/m")
        self.assertIn("🔴 Plus HAUT que prévu (0.3%) → plutôt BAISSE", t)
        self.assertIn("🟢 Plus BAS que prévu (0.3%) → plutôt HAUSSE", t)

    def test_chomage_a_l_inverse(self):
        self.assertIn("🟢 Plus HAUT que prévu (220K) → plutôt HAUSSE", lignes("Unemployment Claims", prev="220K"))

    def test_resultat_par_marche(self):
        for titre, prevu, reel, mot in (("Core PCE Price Index m/m", "0.3%", "0.5%", "🔴 plutôt BAISSE"), ("Non-Farm Employment Change", "180K", "95K", "🟢 plutôt HAUSSE"),
                                        ("Unemployment Rate", "4.1%", "4.4%", "🟢 plutôt HAUSSE")):
            t = lignes(titre, prev=prevu, actual=reel)
            self.assertIn("🟠 BTC : " + mot, t, titre)
            self.assertIn("🥇 GOLD : " + mot, t, titre)
        self.assertIn("comme prévu", lignes("CPI m/m", actual="0.3%"))

    def test_discours_jamais_de_sens_invente(self):
        t = lignes("Fed Chair Powell Speaks", prev="")
        self.assertIn("inconnu avant le discours", t)
        self.assertNotIn("BTC : ", t)
        self.assertIn("pas de sens habituel", lignes("Bank Holiday"))

    def test_toujours_presente_comme_un_repere(self):
        for t in (lignes("CPI m/m"), lignes("CPI m/m", actual="0.5%"), lignes("FOMC Statement")):
            self.assertIn("pas une certitude", t)


class Envoi(base.ProgrammedAnnouncementDeliveryTests):
    def envoyer(self, texte):
        recus = []

        def faux(url, data=None, **k):
            p = urllib.parse.parse_qs(data.decode("utf-8"))
            recus.append(p["chat_id"][0])
            return {"ok": True, "result": {"message_id": 1}}
        with mock.patch.object(ab, "doublon_message", return_value=False), mock.patch.object(ab, "alerte_gratuite_preparation"), \
                mock.patch.object(ab, "envoyer_prospects"), mock.patch.object(ab, "http_json", side_effect=faux):
            ab._envoyer_envois_telegram(self.state, {"111", "222"}, [texte])
        return set(recus)

    def test_arrive_dans_les_deux_commentateurs(self):
        self.assertEqual(self.envoyer(ab.annonce("📰 NEWS USA", "BTC", "GOLD")), {"111", "-100VIP", "-100BTC", "-100GOLD"})
        self.assertEqual(self.envoyer(ab.annonce("petite annonce")), {"111", "-100VIP"})
        self.assertFalse(getattr(ab.TELEGRAM_PULL_CONTEXT, "annonce_programmee_marches", None))

    def test_reprise_apres_un_refus_de_telegram(self):
        with mock.patch.object(ab, "http_json", side_effect=RuntimeError("HTTP Error 429: retry after 30")):
            with self.assertRaises(RuntimeError):
                ab._telegram_envoyer_annonce_programmee("-100BTC", "📰 NEWS USA", marches=("BTC", "GOLD"))
        ab.TELEGRAM_RETRY_UNTIL.clear()
        self.state["telegram_outbox"][0]["next_t"] = 0
        with mock.patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 2}}):
            self.assertEqual(ab.traiter_file_telegram(self.state, maintenant=time.time() + 60), 1)
        self.assertEqual(self.state["telegram_outbox"], [])

    def test_cycle_complet_cpi_et_discours(self):
        t0 = int(datetime.datetime(2026, 12, 29, 14, 30, tzinfo=ab.PARIS).timestamp())
        brut = [{"date": datetime.datetime.fromtimestamp(t0, ab.PARIS).isoformat(), "title": n, "country": "USD", "impact": i, "forecast": "0.3%", "previous": "0.2%"}
                for n, i in (("CPI m/m", "High"), ("FOMC Member Bowman Speaks", "Low"))]
        etat = dict(self.state)
        tout = []
        for d in (-60 * 60 + 5, -13 * 60, 7 * 60):
            b = [dict(x, actual="0.5%") if d > 0 and "CPI" in x["title"] else x for x in brut]
            ev, veille, jour = eco.normaliser_evenements(b, t0 + d)
            etat["cal"] = {"ev": ev, "veille": veille, "jour": jour, "t": t0 + d, "schema": 3, "statut": "ok"}
            with mock.patch.object(ab, "ia", return_value=""):      # toutes les IA en panne : le sens est donné quand même
                tout += ab.annonces_et_sessions(etat, t0 + d, {})
        cpi = [x for x in tout if "CPI" in x and "surveiller" not in x]
        self.assertEqual(len(cpi), 3)
        self.assertTrue(all(x.marches == {"BTC", "GOLD"} and "📊" in x for x in cpi))
        self.assertIn("🥇 GOLD : 🔴 plutôt BAISSE", cpi[-1])
        discours = [x for x in tout if "Bowman" in x and "surveiller" not in x]
        self.assertTrue(discours and all(x.marches == {"BTC", "GOLD"} for x in discours))
        self.assertFalse(any("JE N'ENTRE PAS" in x or "Pause automatique" in x for x in tout))      # ALIGN TABLEAU ne lit pas les news


    def test_discours_du_monde_et_retour_a_30_minutes(self):
        """28 décembre 14 h 19 : « tous les discours, averti 10 ou 15 min avant, et qu'on ait le retour du discours »."""
        t0 = int(datetime.datetime(2026, 12, 29, 14, 45, tzinfo=ab.PARIS).timestamp())
        fiche = lambda titre, pays, impact, t=t0: {"date": datetime.datetime.fromtimestamp(t, ab.PARIS).isoformat(), "title": titre, "country": pays, "impact": impact}
        brut = [fiche("ECB Press Conference", "EUR", "High"), fiche("BOJ Gov Ueda Speaks", "JPY", "Medium"), fiche("Main Refinancing Rate", "EUR", "High"),
                fiche("German Factory Orders m/m", "EUR", "Low"), fiche("Spanish Flash CPI y/y", "EUR", "Medium"), fiche("RBNZ Statement", "NZD", "High")]
        ev, veille, jour = eco.normaliser_evenements(brut, t0 - 3600)
        self.assertEqual((ev, jour), ([], []))      # jamais une « news USA », jamais un blocage
        self.assertEqual({e["titre"] for e in veille}, {"ECB Press Conference", "BOJ Gov Ueda Speaks", "Main Refinancing Rate"})
        self.assertFalse(any(e["entry_block"] for e in veille))
        etat, tout = dict(self.state), []
        m1 = lambda o, c: [{"t": t0 + 60 * i, "o": o + (c - o) * i / 32, "c": o + (c - o) * (i + 1) / 32, "h": max(o, c), "l": min(o, c)} for i in range(32)]
        for d in (-60 * 60 + 5, -13 * 60, 7 * 60, 32 * 60, 34 * 60, 50 * 60):
            etat["cal"] = {"ev": ev, "veille": veille, "jour": jour, "t": t0 + d, "schema": 3, "statut": "ok"}
            with mock.patch.object(ab, "ia", return_value=""):
                tout += ab.annonces_et_sessions(etat, t0 + d, {"BTC": {"m1": m1(48000.0, 48300.0)}, "GOLD": {"m1": m1(3600.0, 3588.0)}} if d > 0 else {})
        bce = [x for x in tout if "ECB Press" in x and "surveiller aujourd" not in x]
        self.assertTrue(all(x.marches == {"BTC", "GOLD"} for x in bce))
        self.assertEqual(sum("DISCOURS Zone euro (BCE) DANS 1 H" in x for x in bce), 1)
        self.assertEqual(sum("DISCOURS Zone euro (BCE) dans 13 min" in x for x in bce), 1)
        retour = [x for x in bce if "RETOUR DU DISCOURS" in x]
        self.assertEqual(len(retour), 1)      # une seule fois, jamais en double
        self.assertIn("BTC : 🟢 HAUSSE (+300.0", retour[0])
        self.assertIn("GOLD : 🔴 BAISSE (-12.0", retour[0])
        self.assertFalse(any("RETOUR DU DISCOURS — Main" in x for x in tout))      # un chiffre a déjà son compte rendu
        self.assertFalse(any("N'ouvre AUCUN trade" in x for x in bce))

    def test_reaction_sans_direction_ou_sans_bougie(self):
        plat = [{"t": 10, "o": 100.0, "c": 101.0, "h": 180.0, "l": 90.0}]
        self.assertIn("sans direction", eco.reaction("BTC", plat, 0))
        self.assertIsNone(eco.reaction("BTC", plat, 20))
        self.assertIsNone(eco.reaction("BTC", None, 0))


class Tableau(unittest.TestCase):
    def test_une_entree_pres_d_une_annonce_le_dit(self):
        ev = [{"t": 1000, "titre": "CPI m/m", "impact": "High"}, {"t": 1000, "titre": "x", "impact": "Low"}]
        self.assertEqual(eco.proche(ev, 400)["titre"], "CPI m/m")
        self.assertIsNone(eco.proche(ev, 1000 - 16 * 60))
        self.assertIsNone(eco.proche(ev[1:], 1000))
        evt = {"evenement": "PREPARATION", "marche": "BTC", "sens": "LONG", "moteur": src.version_attendue(), "texte": "👀 PRE-ALERTE — BTCUSD  ACHAT (long)", "news_proche": "CPI m/m à 14:30"}
        self.assertIn("📰 News USA : CPI m/m à 14:30. Le prix peut sauter ton stop.", src.lignes_message(evt))


if __name__ == "__main__":
    unittest.main()
