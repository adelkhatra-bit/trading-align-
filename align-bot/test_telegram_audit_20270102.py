"""Audit du 2 janvier 2027 : SL perdu dans les 5 minutes, sortie dite avant le dernier TP, phrases contradictoires, messages anglais en partie en français.

Simulation par le vrai code du robot (pont en mémoire, aucun envoi réel)."""
import os
import re
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab
import align_tableau_source as src

T0 = 1_798_880_400_000      # une clôture 1 min
ENTREE = 48000.0
TP = {"tp1": 48100.0, "tp2": 48200.0, "tp3": 48300.0}
PLAN = ("✅ ENTRY READY, ENTREE CONFIRMEE — BTCUSD  ACHAT (long)\n👉 ENTRE TOUT DE SUITE, le prix a touche l'entree annoncee\nEntree  48000.00  (TopStep 48195)\n"
        "Stop  47900.00  (TopStep 48095)\nTP 1  48100.00  (TopStep 48295)\nTP 2  48200.00  (TopStep 48395)\nTP 3  48300.00  (TopStep 48495)")


class Robot(unittest.TestCase):
    def setUp(self):
        self.pont, self.etat, self.envois, self.refus = src.TableauStore(), {"proprio": ["1"]}, [], False
        for quoi, par in (("_telegram_envoyer_tableau", self._envoi), ("TABLEAU_TELEGRAM_ACTIF", True), ("MARCHES", ("BTC",))):
            p = mock.patch.object(ab, quoi, par); p.start(); self.addCleanup(p.stop)
        p = mock.patch.dict(ab.CHAINE, {k: {} for k in ab.CHAINE}); p.start(); self.addCleanup(p.stop)      # aucune trace pour les autres tests

    def _envoi(self, etat, cid, texte, marche, sonner=None):
        if self.refus:
            return {"ok": False, "erreur": "http error 500"}
        self.envois.append(texte)
        return {"ok": True}

    def poster(self, event, s, texte, barre=None, **k):
        """Événement reçu `s` secondes après T0, pour la bougie `barre` (par défaut, celle qui vient de fermer)."""
        recu = T0 + s * 1000
        p = {"source": src.SOURCE, "moteur": src.version_attendue(), "event": event, "tickerid": "CRYPTO:BTCUSD", "interval": "1", "sens": "LONG", "position": str(T0),
             "bar_time": str(barre if barre is not None else recu // 60000 * 60000 - 60000), "texte": texte.replace("\n", " · "), "entry": ENTREE, "sl": 47900.0, **k}
        code, rep = self.pont.ingest(p, recu)
        self.assertEqual(code, 200, rep)

    def lire(self, s):
        avant = len(self.envois)
        ab.diffuser_tableau(self.etat, now=T0 / 1000 + s, lecteur=lambda m: self.pont.read("BTCUSD", T0 + s * 1000)[1]["events"] if m == "BTC" else [])
        return self.envois[avant:]

    def ouvrir(self):
        self.poster("PLAN", 1, PLAN, atr15=100.0, **TP)
        self.assertEqual(len(self.lire(2)), 1)

    def stop(self, s, niveau, **k):
        self.poster("STOP_DEPLACE", s, f"🟠 STOP SUIVEUR DEPLACE — BTCUSD\nNouveau stop  {niveau:.2f}\nIl est sous la derniere structure.", stop_suiveur=niveau, **k)


class DeuxiemeSl(Robot):
    def test_un_deuxieme_sl_trop_proche_part_a_la_fin_du_delai(self):
        self.ouvrir()
        self.stop(61, 47950.0)
        self.assertEqual(len(self.lire(63)), 1)
        self.stop(121, 47980.0)
        self.assertEqual([self.lire(s) for s in (123, 200, 300, 360)], [[]] * 4)      # au plus un message de SL toutes les 5 minutes : inchangé
        recus = self.lire(364)
        self.assertEqual(len(recus), 1)
        self.assertIn("47980.00", recus[0])
        self.assertEqual([self.lire(s) for s in (380, 700, 1000)], [[]] * 3)

    def test_seul_le_dernier_sl_part(self):
        self.ouvrir()
        self.stop(61, 47950.0)
        self.lire(63)
        for s, n in ((121, 47960.0), (181, 47970.0), (241, 47990.0)):
            self.stop(s, n)
            self.assertEqual(self.lire(s + 2), [])
        recus = self.lire(364)
        self.assertEqual(len(recus), 1)
        self.assertIn("47990.00", recus[0])
        self.assertEqual(self.lire(700), [])

    def test_un_sl_arrive_pile_a_la_fin_du_delai_remplace_celui_qui_attendait(self):
        self.ouvrir()
        self.stop(61, 47950.0)
        self.lire(63)
        self.stop(121, 47960.0)
        self.lire(123)
        self.stop(364, 47999.0)
        recus = self.lire(366)
        self.assertEqual(len(recus), 1)
        self.assertIn("47999.00", recus[0])

    def test_position_finie_pendant_l_attente_aucun_sl_apres_la_sortie(self):
        self.ouvrir()
        self.stop(61, 47950.0)
        self.lire(63)
        self.stop(121, 47980.0)
        self.lire(123)
        self.poster("PLAN_EFFACE", 181, "🛑 STOP TOUCHE, SORS — BTCUSD  ACHAT\nSortie  47980.00\nEcart avec l'entree  -20.00 pts")
        self.assertIn("SORS", self.lire(183)[0])
        self.assertEqual([self.lire(s) for s in (364, 700)], [[], []])

    def test_sl_plus_ancien_ou_repete_jamais_renvoye(self):
        self.ouvrir()
        self.stop(121, 47980.0)
        self.assertEqual(len(self.lire(123)), 1)
        self.stop(124, 47950.0, barre=T0)                 # bougie précédente, arrivé en retard
        self.stop(181, 47980.0)                           # même SL redit par une deuxième alerte
        self.assertEqual([self.lire(s) for s in (125, 183, 430, 700)], [[]] * 4)

    def test_attente_gardee_apres_redemarrage_du_robot(self):
        import json
        self.ouvrir()
        self.stop(61, 47950.0)
        self.lire(63)
        self.stop(121, 47980.0)
        self.lire(123)
        self.etat = json.loads(json.dumps(self.etat))
        self.assertEqual(len(self.lire(364)), 1)

    def test_envoi_en_echec_reessaye(self):
        self.ouvrir()
        self.stop(61, 47950.0)
        self.refus = True
        self.assertEqual(self.lire(63), [])
        self.refus = False
        self.assertEqual(len(self.lire(66)), 1)


class DernierTpAvantLaSortie(Robot):
    def fin(self, s, motif="🏁 DERNIER TP ATTEINT", prix=48300.0):
        self.poster("PLAN_EFFACE", s, f"{motif}, SORS — BTCUSD  ACHAT\nSortie  {prix:.2f}\nEcart avec l'entree  {prix - ENTREE:+.2f} pts")

    def test_tp3_dit_avant_la_sortie(self):
        self.ouvrir()
        self.fin(61)                                       # ordre du graphique : la sortie part la première
        self.poster("TP3", 61, "🎯 TP 3 ATTEINT — BTCUSD  48300.00  (TopStep 48495)\nTous les objectifs sont pris.", tp3=48300.0)
        recus = self.lire(63)
        self.assertEqual(["TP 3 ATTEINT" in x.split("\n")[1] for x in recus], [True, False])
        self.assertIn("SORS", recus[1])
        self.assertIsNone(self.etat["agenda_positions"]["BTC"]["pos"])
        self.assertEqual(self.etat["agenda_positions"]["BTC"]["derniere"]["tp"], 3)
        self.assertEqual(self.lire(80), [])

    def test_trois_tp_sur_la_meme_bougie_dans_l_ordre(self):
        self.ouvrir()
        self.fin(61)
        for n in (3, 1, 2):
            self.poster(f"TP{n}", 61, f"🎯 TP {n} ATTEINT — BTCUSD  {TP[f'tp{n}']:.2f}\nx", **{f"tp{n}": TP[f"tp{n}"]})
        recus = self.lire(63)
        self.assertEqual([m.group(1) if (m := re.search(r"TP (\d) ATTEINT —", x)) else "fin" for x in recus], ["1", "2", "3", "fin"])

    def test_sortie_au_sl_la_regle_du_stop_prioritaire_reste(self):
        """Le moteur a fermé au SL : un TP de la même bougie n'est toujours ni annoncé ni compté."""
        self.ouvrir()
        self.fin(61, "🛑 STOP TOUCHE", 47900.0)
        self.poster("TP1", 61, "🎯 TP 1 ATTEINT — BTCUSD  48100.00\nx", tp1=48100.0)
        recus = self.lire(63)
        self.assertEqual(len(recus), 1)
        self.assertIn("SORS", recus[0])
        self.assertEqual(self.etat["agenda_positions"]["BTC"]["derniere"]["tp"], 0)


LU = "🧭 M1 ▼ 26 SURVENDU, M3 — 50, M5 ▲ 79 SURACHETE\n🧭 M15 ▼ 30 SURVENDU, H1 ▼ 47, H4 ▲ 52"
NIV = ("📍 Entrée visée  49400.01\n🛑 SL prévu  49304.18\n🎯 TP 1 prévu  49582.54\n🎯 TP 2 prévu  49726.28\n🎯 TP 3 prévu  49870.02\n"
       "🏦 TopStep : entrée 49585, SL 49490, TP 49770 / 49910 / 50055\n")
RT = "🔎 RETEST SHORT : 49582.54 (bloc 15 min)\n🔎 RETEST LONG : 49400.01 (resistance 1 h)\n"


def corps(ev, texte, sens="LONG", **k):
    return "\n".join(src.lignes_message(dict(evenement=ev, marche="BTC", sens=sens, moteur=src.version_attendue(), texte=texte, **k), public=True))


class Contradictions(unittest.TestCase):
    INVALIDE = ("❌ SCENARIO INVALIDE, LONG — BTCUSD  49300.00  (TopStep 49485)\n🟩 ACHAT (long) possible\n👉 Zone cassee, ou aucun retournement. Nouveau scenario dans 1 minute.\n\n" + RT + LU)
    REFUS = "⛔ PAS D'ENTREE — BTCUSD  pre-alerte annulee, TP 1 atteint sans revenir sur l'entree\nN'entre pas. Si tu as place un ordre, retire-le."

    def test_scenario_invalide_ne_dit_plus_possible(self):
        m = corps("PREPARATION", self.INVALIDE)
        self.assertIn("SCENARIO INVALIDE, LONG", m)
        self.assertNotIn("possible", m)
        self.assertIn("Zone cassée, ou aucun retournement.", m)
        self.assertNotIn("possible", corps("PREPARATION", self.INVALIDE.replace("🟩 ACHAT (long)", "🟥 VENTE (short)"), "SHORT"))

    def test_pas_d_entree_ne_dit_plus_pas_encore(self):
        m = corps("PREPARATION", self.REFUS)
        self.assertNotIn("N'entre pas encore", m)
        self.assertIn("N'entre pas. Si tu as placé un ordre, retire-le.", m)

    def test_partout_ailleurs_les_deux_phrases_restent(self):
        m = corps("PREPARATION", "👀 PRE-ALERTE, RETEST LONG — BTCUSD  49397.00\n🟩 ACHAT (long) possible\n" + NIV + RT + LU)
        self.assertIn("🟩 ACHAT (long) possible", m)
        self.assertIn("N'entre pas encore : attends le message d'entrée.", m)
        self.assertIn("N'entre pas encore", corps("PREPARATION", "📉 REPLI A LA BAISSE EN COURS — BTCUSD  49397.00\n🟩 ACHAT (long) possible\n⛔ Zone repere : ALIGN n'entre pas seul"))


def scenarios():
    """Chaque morceau de phrase que les graphiques BTC et or peuvent mettre dans un message de scénario, de suivi ou d'annulation."""
    for titre in ("👀 PRE-ALERTE, RETEST LONG", "👆 ZONE TOUCHEE, RETEST SHORT", "👆 RETEST EN COURS, LONG", "❌ SCENARIO INVALIDE, SHORT", "📈 REBOND A LA HAUSSE POSSIBLE",
                  "📈 REBOND A LA HAUSSE EN COURS", "📉 REPLI A LA BAISSE POSSIBLE", "📉 REPLI A LA BAISSE EN COURS"):
        yield "PREPARATION", f"{titre} — BTCUSD  49397.00  (TopStep 49580)\n🟩 ACHAT (long) possible\n{NIV}{RT}{LU}"
    for milieu in ("REPLI A LA BAISSE POSSIBLE si une bougie 1 min ferme sous 49300.00\nArret probable 49400.01, surcharge",
                   "REBOND A LA HAUSSE POSSIBLE si une bougie 1 min ferme au-dessus de 49300.00\nArret probable 49400.01",
                   "REPLI A LA BAISSE EN COURS : 190.49 depuis 49588.49\n🕯 Fini si une bougie 1 min ferme au-dessus de 49488.19",
                   "REBOND A LA HAUSSE EN COURS : 190.49 depuis 49588.49\n🕯 Fini si une bougie 1 min ferme sous 49488.19",
                   "👉 Attendre que le prix touche 49400.01, puis le declencheur.", "👉 Attendre la cloture 1 min au-dessus de 49400.01.", "👉 Attendre la cloture 1 min sous 49400.01.",
                   "👉 Le marche se retourne a la HAUSSE.\n👉 SHORT attendu plus loin, a 49582.54  (TopStep 49765).\nALIGN n'entre que si son message d'entree arrive.",
                   "👉 Le marche se retourne a la BAISSE.\n👉 LONG attendu plus loin, a 49312.90.", "👉 ALIGN n'entre pas : MACD 1 min contre. Zone suivante attendue.",
                   "👉 ALIGN n'entre pas : prix deja trop loin du niveau. Zone suivante attendue.", "👉 ALIGN n'entre pas : 3 ou 5 min contre. Zone suivante attendue.",
                   "👉 ALIGN n'entre pas : aucune confirmation en 30 min. Zone suivante attendue.", "👉 ALIGN n'entre pas : aucune surcharge RSI. Zone suivante attendue.",
                   "👉 Le prix est parti sans passer par l'entree. Nouveau scenario dans 1 minute.", "👉 Zone cassee, ou aucun retournement. Nouveau scenario dans 1 minute.",
                   "👉 Attendre que 1, 3, 5 et 15 min choisissent un sens.",
                   "⏳ Il manque : contact, MACD 1 min, surcharge RSI, 3 et 5 min LONG, cloture 1 min au-dessus de 49400.01",
                   "⏳ Il manque : declencheur, 3 et 5 min SHORT, RSI 5 et 15 min a 70 ou plus, signal du moteur\n⛔ ALIGN n'entre pas : la 4 h est contre",
                   "⏳ Il manque : declencheur, RSI 5 et 15 min a 30 ou moins, signal du moteur\n⛔ Zone repere : ALIGN n'entre pas seul",
                   "🧭 Au contact : surcharge 1, 3, 5 min 2 sur 3, MACD 1 min ▲, volume x1.4", "🔎 RETEST LONG : 49400.01 (order block 15 min)\n🔎 RETEST SHORT : 49582.54 (bloc 5 min)",
                   "🔎 RETEST LONG : 49400.01 (zone bloc 5 min)\n🔎 RETEST SHORT : 49582.54 (support 4 h)",
                   "🔎 RETEST LONG : 49400.01 (support casse)\n🔎 RETEST SHORT : 49582.54 (resistance cassee)",
                   "🔎 Zone LONG : 49312.90 - 49400.01, 50 % 49356.46\n🕯 Declencheur : cloture 1 min au-dessus de 49400.01",
                   "↕ Si ca pousse : 49582.54 en haut, 49312.90 en bas\n💵 Dollar 99.12 ▼ -0.04 % en 1 h, confirme", "💵 Dollar 99.12 ▲ 0.04 % en 1 h, contre", "💵 Dollar 99.12 — 0.01 % en 1 h, neutre"):
        yield "PREPARATION", f"👆 RETEST EN COURS, LONG — BTCUSD  49397.00\n🟩 ACHAT (long) possible\n{milieu}"
    for resultat in ("En gain de +45.00 pts depuis l'entree", "En perte de -45.00 pts depuis l'entree"):
        for avis in ("Le mouvement continue dans ton sens.", "Le marche va contre toi : respecte le stop.", "Le marche hesite.",
                     "Simple repli : garde ta position tant que le stop n'est pas touche. Surcharge 5 et 15 min : un repli est possible."):
            yield "PROGRESSION", f"🎙 EN DIRECT — BTCUSD  ACHAT  49500.00  (TopStep 49700)\n{resultat}\n{LU}\n{avis}\n🎯 Prochain TP 1 : 49700.00  (TopStep 49900)\nStop en place  49400.00  (TopStep 49600)"
    for motif in ("pre-alerte annulee, cloture au-dela du SL", "pre-alerte annulee, le prix n'est pas revenu en 20 min", "ACHAT refuse : RSI en surcharge (trop achete)", "VENTE refuse : RSI en surcharge (trop vendu)"):
        yield "PREPARATION", f"⛔ PAS D'ENTREE — BTCUSD  {motif}\nN'entre pas. Si tu as place un ordre, retire-le."
    yield "PREPARATION", "❌ ZONE CASSEE, ACHAT ANNULE — BTCUSD\nUne bougie 1 min a ferme sous 49300.00  (TopStep 49485)\nPrix  49290.00\nProchaine zone d'achat  49000.00 - 49100.00\nInformation seulement, attends ENTRY READY."


FRANCAIS = re.compile(r"[éèêàçùîôÉÈÊÀÇ]|\b(?:a la|ou|au|aux|au-dessus|sous|le|la|les|un|une|de|du|des|est|pas|ton|ta|tu|et|en|dans|avec|entre|attends|attendre|attendu|sortie|jour|casse|prix|sens|si|ca|"
                      r"pousse|haut|bas|depuis|ferme|fini|bougie|cloture|declencheur|manque|surcharge|bloc|contre|confirme|neutre|marche|repli|rebond|gain|perte|prochain|surachete|survendu|"
                      r"invalide|arret|aucune|suivante|moteur|direct|cours|trop|achat|vente|hausse|baisse|avis|hesite|garde|loin|touche|repere)\b", re.I)


class AnglaisComplet(unittest.TestCase):
    def test_plus_un_mot_de_francais_et_memes_prix(self):
        for ev, texte in scenarios():
            fr = corps(ev, texte)
            en = src.en_anglais(fr)
            with self.subTest(texte[:60], en=en):
                self.assertIsNone(FRANCAIS.search(en), en)
                self.assertEqual(re.findall(r"\d+\.\d+", fr), re.findall(r"\d+\.\d+", en))

    def test_le_volet_est_aussi_en_anglais(self):
        t = "🟠 STOP SUIVEUR DEPLACE — BTCUSD\nNouveau stop  47980.00\nIl est sous la derniere structure."
        r = src.rendu_telegram(src.en_anglais(corps("STOP_DEPLACE", t)))
        self.assertIn("🧠 Learn more", r)
        self.assertIn("🧠 En savoir plus", src.rendu_telegram(corps("STOP_DEPLACE", t)))


if __name__ == "__main__":
    unittest.main()
