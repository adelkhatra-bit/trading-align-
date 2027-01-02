#!/usr/bin/env python3
"""MODÈLE VERROUILLÉ. Adel, 1er janvier 2027, 23 h 49 : « je veux la même mise en page, arrête de changer le design,
intègre-le dans le code, qu'il n'y ait plus jamais cette confusion ».

Ordre figé : titre, sens, action, 📈 TradingView, 🏦 TopStep, 🏦 VT Markets (📍 Entrée, 🛑 SL, 🎯 TP 1, 🎯 TP 2, 🎯 TP 3 dans chaque bloc), puis le reste
dans « En savoir plus ». Demande écrite d'Adel du 2 janvier 2027, 21 h 21 : « sur le Telegram il manque le VT Market, rajoute ça » ; elle annule sa réponse
du même jour, 0 h 15 (« oui, sans VT Markets »). BTC : prix TradingView + écart écrit par le graphique, aucun bloc sans cet écart. Or : même prix que le
graphique. Dollar : jamais. Ne jamais modifier les textes attendus ci-dessous sans une demande écrite d'Adel qui porte sur la mise en page.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_tableau_source as src

NIVEAUX = (("47997.76", "48195", "48053.86"), ("47947.76", "48145", "48003.86"), ("48147.76", "48345", "48203.86"),
           ("48222.76", "48420", "48278.86"), ("48297.76", "48495", "48353.86"))
ENTREE = ("✅ ENTRY READY, ENTREE CONFIRMEE — BTCUSD  ACHAT\n👉 ENTRE TOUT DE SUITE, au prix du marche\n"
          "Entree  47997.76  (TopStep 48195)\nStop  47947.76  (TopStep 48145)\nTP 1  48147.76  (TopStep 48345)\nTP 2  48222.76  (TopStep 48420)\n"
          "TP 3  48297.76  (TopStep 48495)\n🔎 Ecart VT Markets  56.1\n🔎 Pourquoi : order block 15 min 47900.10 / 47980.20 touche, confirme en 1 min\n"
          "🧭 3 min neutre, 5 min HAUSSE. RSI 5 min 40, 15 min 29\nGrosses unites : 4h HAUSSE, 1h HAUSSE, jour BAISSE, semaine BAISSE\n"
          "🟢 ACHETE MAINTENANT — Retournement confirme en M1, confiance 65/100")
PRE = ("🟠 BTC · 👀 PRÉ-ALERTE, RETEST LONG\n🟩 ACHAT (long) possible\n📍 Entrée visée  47997.76\n🛑 SL prévu  47947.76\n🎯 TP 1 prévu  48147.76\n"
       "🎯 TP 2 prévu  48222.76\n🎯 TP 3 prévu  48297.76\n🏦 TopStep : entrée 48195, SL 48145, TP 48345 / 48420 / 48495\n🔎 Ecart VT Markets  56.1\n"
       "N'entre pas encore : attends le message d'entrée.")


def blocs(noms, note=""):
    return "\n\n".join("%s <b>%s</b>\n" % (i, t) + "\n".join("%s : <b>%s</b>" % (n, v[c]) for n, v in zip(noms, NIVEAUX))
                       for c, (i, t) in enumerate((("📈", "TradingView"), ("🏦", "TopStep"), ("🏦", "VT Markets"))))


def message():
    return "\n".join(src._lignes_message(dict(evenement="PLAN", marche="BTC", sens="LONG", texte=ENTREE, moteur="M1-20261228-64")))


class DesignVerrouille(unittest.TestCase):
    maxDiff = None

    def visible(self, texte):
        return src.rendu_telegram(texte).split("\n\n<blockquote")[0]

    def test_entree_en_francais(self):
        self.assertEqual(self.visible(message()),
                         "<b>🟠 BTC · ✅ ENTRY READY — entrée confirmée</b>\n🟩 ACHAT\n👉 ENTRE TOUT DE SUITE, au prix du marche\n\n"
                         + blocs(("📍 Entrée", "🛑 SL", "🎯 TP 1", "🎯 TP 2", "🎯 TP 3"))
                         + "\n\n🟢 ACHETE MAINTENANT — Retournement confirme en M1, confiance 65/100")

    def test_entree_en_anglais_sans_un_mot_de_francais(self):
        r = src.rendu_telegram(src.en_anglais(message()))
        self.assertIn(blocs(("📍 Entry", "🛑 SL", "🎯 TP 1", "🎯 TP 2", "🎯 TP 3")), r)
        self.assertNotRegex(r, r"(?i)\b(?:entrée|achat|achete|pourquoi|touché|confirmé|baisse|hausse|neutre|grosses|exécution|prix|vérifie|savoir)\b")

    def test_pre_alerte(self):
        self.assertIn(blocs(("📍 Entrée visée", "🛑 SL prévu", "🎯 TP 1 prévu", "🎯 TP 2 prévu", "🎯 TP 3 prévu")), self.visible(PRE))
        self.assertIn("N'entre pas encore", self.visible(PRE))

    def test_zone_touchee_meme_modele(self):
        z = ("👆 ZONE TOUCHEE — ACHAT (long) — BTCUSD\nEtat  zone touchee\nZone  47900.00 - 47997.76   (1 h)\nEntree visee  47997.76\nSL prevu  47947.76\nTP 1 prevu  48147.76\n"
             "TP 2 prevu  48222.76\nTP 3 prevu  48297.76\nTopStep  entree 48195, SL 48145, TP 48345 / 48420 / 48495\n🔎 Ecart VT Markets  56.1\nPrix  47990.00, a 5 de la zone")
        t = "\n".join(src._lignes_message(dict(evenement="ZONE_APPROCHEE", marche="BTC", sens="LONG", texte=z, moteur="M1-20261228-64", zone_low=47900.0, zone_high=47997.76)))
        self.assertIn(blocs(("📍 Entrée visée", "🛑 SL prévu", "🎯 TP 1 prévu", "🎯 TP 2 prévu", "🎯 TP 3 prévu")), self.visible(t))

    def test_la_raison_ne_touche_pas_la_partie_visible(self):
        r = src.rendu_telegram(message())
        self.assertNotIn("Pourquoi", self.visible(message()))
        self.assertIn("🔎 Pourquoi : order block 15 min", r.split("<blockquote")[1])

    def test_sans_ecart_l_ancien_message_au_caractere_pres(self):
        for t, noms in ((message(), ("📍 Entrée", "🛑 SL", "🎯 TP 1", "🎯 TP 2", "🎯 TP 3")), (PRE, ("📍 Entrée visée", "🛑 SL prévu", "🎯 TP 1 prévu", "🎯 TP 2 prévu", "🎯 TP 3 prévu"))):
            sans = src.rendu_telegram(t.replace("🔎 Ecart VT Markets  56.1\n", "").replace("\n🔎 Ecart VT Markets  56.1", ""))
            self.assertNotIn("VT Markets", sans)      # BTC sans écart : aucun prix inventé
            self.assertEqual(self.visible(t).replace("\n\n" + blocs(noms).split("\n\n")[2], ""), sans.split("\n\n<blockquote")[0])

    def test_ecart_illisible_ni_bloc_ni_ligne(self):
        for x in ("NaN", "", "abc", "—"):
            for t in (message(), PRE, brut("PLAN", ENTREE.replace("Markets  56.1", "Markets  " + x))):
                self.assertNotIn("VT Markets", src.rendu_telegram(t.replace("Markets  56.1", "Markets  " + x)))

    def test_ecart_coupe_par_la_limite_du_relais_aucun_faux_prix(self):
        t = ENTREE.replace("🔎 Ecart VT Markets  56.1\n", "") + "\n"
        t += "x" * (900 - len((t + "\n🔎 Ecart VT Markets  5").encode("utf-16-le")) // 2) + "\n🔎 Ecart VT Markets  5"
        self.assertNotIn("VT Markets", src.rendu_telegram(brut("PLAN", t)))

    def test_note_en_bas_et_ligne_d_ecart_invisible(self):
        for t, note in ((message(), src.NOTE_VT[0]), (src.en_anglais(message()), src.NOTE_VT[1])):
            r = src.rendu_telegram(t)
            self.assertEqual(r.count(note), 1)
            self.assertTrue(r.endswith(note + "</blockquote>"))
            self.assertNotRegex(r, "(?i)(?:ecart|écart|gap) VT")
            self.assertNotRegex(r, r"(?i)https?:|www\.|code promo|inscri|ouvre un compte")

    def test_reference_seule_gardee_telle_quelle_puis_la_note(self):
        r = src.rendu_telegram("🥇 GOLD — ALIGN TABLEAU\n🏁 DERNIER TP ATTEINT, SORS — XAUUSD  ACHAT\nSortie  3650.00\nRéf. OR-270102-2100")
        self.assertIn("<i>Réf. OR-270102-2100</i>\n\n<blockquote expandable><b>🧠 En savoir plus</b>\n" + src.NOTE_VT[0], r)


def brut(ev, texte, marche="BTC", **k):
    return "\n".join(src._lignes_message(dict(evenement=ev, marche=marche, sens="LONG", texte=texte, moteur="M1-20261228-64", **k)))


class VtMarketsPartout(unittest.TestCase):
    """Chaque message à niveaux chiffrés : pré-alerte, retest, zone touchée, entrée, TP, SL déplacé, sortie ; français et anglais."""
    ECART = "\n🔎 Ecart VT Markets  56.1"

    def bloc(self, t):
        r = src.rendu_telegram(t)
        self.assertNotIn("Ecart VT", r)
        return r.split("🏦 <b>VT Markets</b>\n")[1].split("\n\n")[0] if "<b>VT Markets</b>" in r else None

    CAS = (("STOP_DEPLACE", "🟠 STOP SUIVEUR DEPLACE — X\nNouveau stop  48000.00  (TopStep 48195)\nIl est sous la derniere structure.", "🛑 Nouveau SL : <b>%s</b>", 48000.0),
           ("PLAN_EFFACE", "🛑 STOP TOUCHE, SORS — X  ACHAT\nSortie  48000.00  (TopStep 48195)\nEcart avec l'entree  +20.00 pts", "🏁 Sortie : <b>%s</b>", 48000.0),
           ("TP1", "🎯 TP 1 ATTEINT — X  48000.00  (TopStep 48195)\nSa barre disparait du graphique ; le stop suiveur protege le reste.", "🎯 TP 1 : <b>%s</b>", 48000.0),
           ("TP2", "🎯 TP 2 ATTEINT — X  48000.00  (TopStep 48195)", "🎯 TP 2 : <b>%s</b>", 48000.0),      # une seule ligne : message court du robot
           ("OBJECTIF_DEPLACE", "🚀 OBJECTIF REPOUSSE — X  ACHAT\nTP 3  48000.00  (TopStep 48195)", "🎯 TP 3 : <b>%s</b>", 48000.0))

    def test_suivi_btc_et_or(self):
        for ev, texte, attendu, prix in self.CAS:
            k = {"tp2": prix} if ev == "TP2" else {}
            with self.subTest(ev):
                self.assertEqual(self.bloc(brut(ev, texte.replace("X", "BTCUSD") + self.ECART, **k)), attendu % "48056.10")
                self.assertIsNone(self.bloc(brut(ev, texte.replace("X", "BTCUSD"), **k)))
                or_ = brut(ev, texte.replace("X", "XAUUSD").replace("48000.00", "3600.50"), "GOLD", **({"tp2": 3600.5} if k else {}))
                self.assertEqual(self.bloc(or_), attendu % ("3600.5" if k else "3600.50"))      # même prix que le graphique, sans ligne d'écart
                en = src.en_anglais(or_)
                self.assertIn("3600.5", self.bloc(en))
                self.assertNotRegex(self.bloc(en), "Sortie|Nouveau")

    def test_la_ligne_d_ecart_ne_change_rien_d_autre(self):
        for ev, texte, attendu, prix in self.CAS:
            k, t = {"tp2": prix} if ev == "TP2" else {}, texte.replace("X", "BTCUSD")
            avec, sans = src.rendu_telegram(brut(ev, t + self.ECART, **k)), src.rendu_telegram(brut(ev, t, **k))
            vide = "\n\n<blockquote expandable><b>🧠 En savoir plus</b>"
            reste = avec.replace("\n\n🏦 <b>VT Markets</b>\n" + attendu % "48056.10", "").replace("\n" + src.NOTE_VT[0], "").replace(vide + "</blockquote>", "")
            self.assertEqual(reste, sans, ev)

    def test_retest_or_et_dollar(self):
        t = PRE.replace("🔎 Ecart VT Markets  56.1\n", "")
        self.assertIn("📍 Entrée visée : <b>47997.76</b>", self.bloc(t.replace("🟠 BTC", "🥇 GOLD")))
        for nom in ("DXY", "DOLLAR"):
            self.assertIsNone(self.bloc(PRE.replace("🟠 BTC", "💵 " + nom)))

    def test_vt_sous_topstep_meme_quand_topstep_tient_sur_une_ligne(self):
        t = PRE.replace("🎯 TP 2 prévu  48222.76\n🎯 TP 3 prévu  48297.76\n", "").replace("TP 48345 / 48420 / 48495", "TP 48345")
        r = src.rendu_telegram(t)
        self.assertLess(r.index("🏦 TopStep : entrée 48195, SL 48145, TP 48345"), r.index("🏦 <b>VT Markets</b>"))
        self.assertLess(r.index("🎯 TP 1 prévu : <b>48203.86</b>"), r.index("N'entre pas encore"))

    def test_message_sans_niveau_aucun_bloc(self):
        self.assertIsNone(self.bloc(brut("PREPARATION", "⛔ PAS D'ENTREE — XAUUSD  ACHAT refuse : la 4 h est contre\nN'entre pas.", "GOLD")))

    def test_texte_simple_sans_la_ligne_d_ecart(self):
        """Mise en page refusée par Telegram : le message part en texte simple, l'écart reste invisible."""
        import urllib.parse
        from unittest import mock
        import align_bot as ab
        vus = []

        def faux(url, data=None, **k):
            vus.append(urllib.parse.parse_qs(data.decode()))
            if "parse_mode" in vus[-1]:
                raise RuntimeError("HTTP Error 400: Bad Request")
            return {"ok": True, "result": {"message_id": 1}}
        for html in (True, False):
            vus.clear()
            with mock.patch.object(ab, "TELEGRAM_HTML", html), mock.patch.object(ab, "http_json", side_effect=faux), mock.patch.object(ab, "_telegram_sortant_autorise", return_value=True):
                ab.TELEGRAM_PULL_CONTEXT.tableau_envoi = ("7", PRE)
                try:
                    self.assertTrue(ab.telegram("sendMessage", chat_id="7", text=PRE)["ok"])
                finally:
                    ab.TELEGRAM_PULL_CONTEXT.tableau_envoi = None
            self.assertEqual(vus[-1]["text"][0], PRE.replace("🔎 Ecart VT Markets  56.1\n", ""))


if __name__ == "__main__":
    unittest.main()
