"""Surcharge du RSI : une seule règle, du graphique jusqu'à Telegram, et une bande du live qui ne lit qu'ALIGN TABLEAU."""
import json
import pathlib
import unittest
from unittest import mock

import align_bot as ab
import align_tableau_source as src
from test_arrivee_zone import arrivee

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
TEXTE = ("🎯 ARRIVEE SUR ZONE — ACHAT (long) — BTCUSD · Zone  148503.17 - 148806.51   (15 rebonds) · Entree visee  148806.51   (bord de la zone) · "
         "SL prevu  148491.40 · TP 1 prevu  149244.81 · TP 2 prevu  149379.45 · TP 3 prevu  149502.35 · "
         "TopStep  entree 149105, SL 148790, TP 149545 / 149680 / 149800 · "
         "Declencheur  valide si cloture 1 min au-dessus de 149190.20, puis retour au bord de la zone · Prix  149050.00, a 243.49 de la zone · "
         "Unites  5m ▼  15m ▼  1h —  4h ▲  J —  S ▼ · RSI  5 min 74, 15 min 62, 1 h 48, 4 h 27 · "
         "Retournement RSI  5 min 100 %, 15 min 40 %, 1 h 12 %, 4 h 30 % · "
         "Avis  la 4 h est CONTRE, pas d'entree tant qu'elle ne change pas · Ce n'est PAS une entree : attends ENTRY READY.")


class Graphique(unittest.TestCase):
    def test_une_seule_regle_lue_partout(self):
        self.assertIn("f_surchauffe(int s, float r5, float r15) => s == 1 ? math.max(nz(r5, 50), nz(r15, 50)) > regRsiHaut : s == -1 ? math.min(nz(r5, 50), nz(r15, 50)) < regRsiBas : false", PINE)
        self.assertEqual(PINE.count("f_surchauffe("), 5)      # definition, entree, motif du refus, pre-alerte, zone allumee

    def test_toute_entree_passe_par_le_refus(self):
        """Le verrou vient apres tous les chemins qui posent une entree (cassure, 1 min, meches) et avant les objectifs."""
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        verrou = moteur.index("if stopToucheBarre or (parM1 and (cBloc or m1OBPlan) and not f_stopOBValide(pEnt, pStop, atr15)) or (nouveau and f_surchauffe(int(pSens), rsi5, rsi15)) or strict and f_accord(")
        self.assertLess(moteur.index("parM1 := true"), verrou)
        self.assertLess(moteur.rindex("pEnt := prixZone"), verrou)
        self.assertLess(verrou, moteur.index("[o1, o2, o3, obstacleAvantR] = f_objectifs(pEnt"))
        self.assertIn("pEnt  := na", moteur[verrou:verrou + 600])


class Pourcentage(unittest.TestCase):
    def test_meme_echelle_sur_le_graphique_et_telegram(self):
        self.assertIn("math.min(100, math.floor(math.abs(v - 50) * 5))", PINE)
        for rsi, attendu in ((50, "surcharge 0 %"), (60, "surcharge 50 %"), (70, "surcharge 100 %"), (31, "surcharge 95 %"), (29, "VENTE 100 %")):
            self.assertIn(attendu, src.lignes_rsi(f"5 min {rsi}", "5 min 10 %")[0])


class Telegram(unittest.TestCase):
    def test_fleche_pourcentage_et_couleur(self):
        m = "\n".join(src.lignes_message(arrivee(texte=TEXTE)))
        for x in ("🟠 RSI 5 min : 74 ▲ ⚠️ surcharge ACHAT 100 % · retournement 100 %", "🟢 RSI 15 min : 62 ▲ · surcharge 60 % · retournement 40 %",
                  "🟠 RSI 1 h : 48 ▼ · surcharge 10 % · retournement 12 %", "🔴 RSI 4 h : 27 ▼ ⚠️ surcharge VENTE 100 % · retournement 30 %", "🔎 Avis"):
            self.assertIn(x, m)

    def test_message_entier_jusqu_au_robot(self):
        self.assertLess(len(TEXTE), 900)
        relais = (pathlib.Path(__file__).resolve().parents[1] / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
        self.assertIn('String(payload.texte || "").slice(0, 900)', relais)
        self.assertIn('[:900]', pathlib.Path(src.__file__).read_text(encoding="utf-8"))

    def test_ancien_format_toujours_lu(self):
        self.assertIn("RSI : 5 min 41, 15 min 47", "\n".join(src.lignes_message(arrivee())))


class BandeDuLive(unittest.TestCase):
    def phrases(self, etat, ouvert=True):
        envois = []
        with mock.patch.object(ab, "live_actif", return_value=True), mock.patch.object(ab, "cme_ouvert", return_value=ouvert), \
             mock.patch.object(ab, "ia", side_effect=AssertionError("aucune IA")), \
             mock.patch.object(ab, "contexte_technique_live", side_effect=AssertionError("aucun calcul du robot")), \
             mock.patch.object(ab, "live_publier", side_effect=lambda x: envois.append(x) or True):
            self.assertTrue(ab.live_phrases_ia(etat, 10_000, {"BTC": {"rC": 80}}))
        return json.loads(envois[0][3:])

    def test_seulement_le_tableau_et_phrases_valides(self):
        zone = {"tableau_contexte": {"BTC": {"zone": {"t": 9_000_000, "sens": "LONG"}}}}
        cas = [({}, True, "attend"), ({}, False, "fermé"), (zone, True, "zone d'achat"),
               ({"agenda_positions": {"BTC": {"pos": {"sens": "SHORT", "contre": True, "annoncee": True}}}}, True, "baisse")]
        for etat, ouvert, mot in cas:
            p = self.phrases(etat, ouvert)
            self.assertIn(mot, json.dumps(p, ensure_ascii=False))
            for marche, paires in p.items():
                texte = "\n".join(" | ".join([marche] + x) for x in paires)
                self.assertEqual(ab.phrases_bande_par_marche(texte)[marche], paires)      # acceptees par la bande


if __name__ == "__main__":
    unittest.main()
