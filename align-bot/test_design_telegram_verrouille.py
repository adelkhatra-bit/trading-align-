#!/usr/bin/env python3
"""MODÈLE VERROUILLÉ. Adel, 1er janvier 2027, 23 h 49 : « je veux la même mise en page, tu rajoutes juste VT Markets, arrête de changer le design,
intègre-le dans le code, qu'il n'y ait plus jamais cette confusion ».

Ordre figé : titre, sens, action, 📈 TradingView, 🏦 TopStep, 🏦 VT Markets (📍 Entrée, 🛑 SL, 🎯 TP 1, 🎯 TP 2, 🎯 TP 3 dans chaque bloc), puis le reste
dans « En savoir plus ». Ne jamais modifier les textes attendus ci-dessous sans une demande écrite d'Adel qui porte sur la mise en page.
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

    def test_la_raison_et_l_ecart_ne_touchent_pas_la_partie_visible(self):
        sans = message().replace("🔎 Ecart VT Markets  56.1\n", "")
        r, bloc_vt = src.rendu_telegram(message()), "\n\n" + blocs(("📍 Entrée", "🛑 SL", "🎯 TP 1", "🎯 TP 2", "🎯 TP 3")).split("\n\n")[2]
        self.assertEqual(self.visible(message()).replace(bloc_vt, ""), self.visible(sans))      # sans écart : l'ancien message, au caractère près
        self.assertNotIn("Ecart VT", r)
        self.assertIn("🔎 Pourquoi : order block 15 min", r.split("<blockquote")[1])

    def test_ecart_illisible_aucun_bloc_invente(self):
        for x in ("NaN", "", "abc"):
            self.assertNotIn("<b>VT Markets</b>", src.rendu_telegram(message().replace("Markets  56.1", "Markets  " + x)))


if __name__ == "__main__":
    unittest.main()
