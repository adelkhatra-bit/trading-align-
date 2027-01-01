"""Chaîne complète avec les VRAIS textes et contenus de la version 64 installée sur TradingView (relevés dans son code) :
relais Cloudflare (worker.js exécuté par node) -> relève -> pont local -> robot -> Telegram simulé. BTC et OR séparés, achat et vente.
Chaque évènement est posté deux fois. Aucun ordre, aucun prix extérieur : le robot lève une erreur s'il en demande un."""
import json
import re
import shutil
import time
import unittest
import urllib.error
import urllib.request

import align_tableau_source as src
import test_parcours_entree as banc

V64 = "M1-20261228-64"
T0 = 1_798_286_400_000
MARCHES = {"GOLD": dict(ticker="OANDA:XAUUSD", nom="XAUUSD", ref="OR", e=3580.78, pas=4.12, atr=3.9),
           "BTC": dict(ticker="BITSTAMP:BTCUSD", nom="BTCUSD", ref="BTC", e=50120.35, pas=171.08, atr=160.0)}


@unittest.skipUnless(shutil.which("node"), "node absent")
class ChaineV64(unittest.TestCase):
    setUp, demarrer_relais, demarrer_pont, attendre = (getattr(banc.ParcoursEntree, n) for n in ("setUp", "demarrer_relais", "demarrer_pont", "attendre"))
    lire, telegram = banc.ParcoursEntree.lire, banc.ParcoursEntree.telegram

    def plan(self, marche, sens, n=0):
        m, s = MARCHES[marche], 1 if sens == "LONG" else -1
        px = lambda k: round(m["e"] + s * k * m["pas"], 2)
        return dict(m, marche=marche, sens=sens, s=s, mot="ACHAT" if s == 1 else "VENTE", scen=f"{m['ref']}-261231-{1449 + n}", pos=str(T0 + n * 3_600_000),
                    entry=m["e"], sl=px(-1), tp1=px(1), tp2=px(2), tp3=px(3), bas=min(m["e"], px(-0.6)), haut=max(m["e"], px(-0.6)))

    def poster(self, p, event, minute, texte, moteur=V64, **x):
        """f_bip : texte lisible, « moteur ... », puis le JSON dont le texte a ses retours à la ligne remplacés par « · »."""
        corps = {"source": "ALIGN_TABLEAU", "moteur": moteur, "event": event, "tickerid": p["ticker"], "interval": "1",
                 "bar_time": str(int(p["pos"]) + minute * 60_000), "jour": p["s"], "h1": p["s"], "atr15": p["atr"], "scenario": p["scen"], **x,
                 "texte": texte.replace("\n", " · ")}
        donnees = f"{texte}\nmoteur {moteur}\n{json.dumps(corps, ensure_ascii=False)}".encode()
        for _ in range(2):      # TradingView peut rejouer un webhook
            req = urllib.request.Request(f"http://127.0.0.1:{self.p_relais}/ingest/tradingview", data=donnees, headers={"cf-connecting-ip": "52.89.214.238"})
            self.assertEqual(urllib.request.urlopen(req, timeout=5).status, 200)
        avant = len(self.envois)
        self.lire()
        self.lire()
        return self.envois[avant:]

    def un_seul(self, p, *a, **k):
        recus = self.poster(p, *a, **k)
        self.assertEqual(len(recus), 1, (a[0], recus))
        self.assertIn(f"Réf. {p['scen']}", recus[0])
        return recus[0]

    def zone(self, p, minute, touchee):
        t = (("👆 ZONE TOUCHEE — " if touchee else "🎯 ZONE PROCHE — ") + f"{p['mot']} ({p['sens'].lower()}) — {p['nom']}" + ("\nEtat  zone touchee" if touchee else "")
             + f"\nZone  {p['bas']} - {p['haut']}   (1 h)\nEntree visee  {p['entry']}   (bord de la zone)\nSL prevu  {p['sl']}\nTP 1 prevu  {p['tp1']}\nTP 2 prevu  {p['tp2']}"
             f"\nTP 3 prevu  {p['tp3']}\nDeclencheur  valide si cloture 1 min au-dessus de {p['entry']}, entree a la cloture de cette bougie\nPrix  {p['entry']}, a 0.00 de la zone"
             "\nUnites  4h hausse\nRSI  5 min 41, 15 min 45\nAvis  rien ne bloque\nCe n'est PAS une entree : attends ENTRY READY.")
        recu = self.un_seul(p, "ZONE_APPROCHEE", minute, t, sens=p["sens"], zone_low=p["bas"], zone_high=p["haut"])
        self.prix(recu, p, "entry", "sl", "tp1", "tp2", "tp3")
        self.assertNotIn("ENTRE TOUT DE SUITE", recu)

    def prix(self, recu, p, *cles):
        nombres = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", recu)}
        for c in cles:
            self.assertIn(p[c], nombres, (c, recu))

    def preparation(self, p, minute):
        t = (f"👀 PRE-ALERTE — {p['nom']}  {p['mot']} ({p['sens'].lower()}), tout est d'accord\nEntree prevue  {p['entry']}\nStop prevu  {p['sl']}\nTP 1 prevu  {p['tp1']}"
             f"\nTP 2 prevu  {p['tp2']}\nTP 3 prevu  {p['tp3']}\nN'entre pas encore : attends que le prix revienne a l'entree. Le message ENTRE TOUT DE SUITE arrive.")
        self.prix(self.un_seul(p, "PREPARATION", minute, t, sens=p["sens"]), p, "entry", "sl", "tp1", "tp2", "tp3")

    def entree(self, p, minute=0, **k):
        t = (f"✅ ENTRY READY, ENTREE CONFIRMEE — {p['nom']}  {p['mot']} ({p['sens'].lower()})\n👉 ENTRE TOUT DE SUITE, le prix a touche l'entree annoncee\nEntree  {p['entry']}"
             f"\nStop  {p['sl']}\nTP 1  {p['tp1']}\nTP 2  {p['tp2']}\nTP 3  {p['tp3']}")
        return self.poster(p, "PLAN", minute, t, sens=p["sens"], position=p["pos"], entry=p["entry"], sl=p["sl"], tp1=p["tp1"], tp2=p["tp2"], tp3=p["tp3"],
                           zone_low=p["bas"], zone_high=p["haut"], top_entry=p["entry"], **k)

    def suivi(self, p, event, minute, texte, **x):
        return self.un_seul(p, event, minute, texte, sens=p["sens"], position=p["pos"], entry=p["entry"], sl=p["sl"], **x)

    def tp(self, p, k, minute):
        recu = self.suivi(p, f"TP{k}", minute, f"🎯 TP {k} ATTEINT — {p['nom']}  {p[f'tp{k}']}", **{f"tp{k}": p[f"tp{k}"]})
        self.prix(recu, p, f"tp{k}")

    def stop(self, p, niveau, minute):
        self.etat["tableau_source"][p["marche"]]["stop_ms"] = 0      # plus de 5 min se sont passées
        recu = self.suivi(p, "STOP_DEPLACE", minute, f"🟠 STOP SUIVEUR DEPLACE — {p['nom']}\nNouveau stop  {niveau}", stop_suiveur=niveau)
        self.assertIn(src._px(niveau), recu)

    def fin(self, p, minute, motif, prix):
        points = round((prix - p["entry"]) * p["s"], 2)
        return self.un_seul(p, "PLAN_EFFACE", minute, f"{'🏁' if 'TP' in motif else '🛑'} {motif}, SORS — {p['nom']}  {p['mot']}\nSortie  {prix}\nEcart avec l'entree  {points:+} pts",
                            sens=p["sens"], position=p["pos"], entry=p["entry"])

    def cas(self):
        """BTC et OR, achat et vente : relais, pont et mémoire du robot repartent à neuf à chaque cas."""
        for n, (marche, sens) in enumerate((m, x) for m in MARCHES for x in ("LONG", "SHORT")):
            self.setUp()
            self.abonnes = ["7"]
            yield self.plan(marche, sens, n)

    def ouvrir(self, p):
        self.zone(p, -3, False)
        self.zone(p, -2, True)
        self.preparation(p, -1)
        recus = self.entree(p)
        self.assertEqual(len(recus), 1, recus)
        self.assertIn("ENTRY READY", recus[0])
        self.assertNotIn("REFUS", recus[0])
        self.prix(recus[0], p, "entry", "sl", "tp1", "tp2", "tp3")

    def conclure(self, p, total):
        self.assertIsNone(self.etat["agenda_positions"][p["marche"]]["pos"])
        self.assertEqual(len(self.envois), total, self.envois)
        self.assertEqual(len(self.recus_abonnes), total, self.recus_abonnes)      # l'abonné reçoit la même suite, une fois chacun
        self.assertEqual({x["statut"] for x in self.etat["tableau_journal"].values()}, {"livre"})

    def test_prealerte_zone_entree_tp1_tp2_tp3(self):
        for p in self.cas():
            self.ouvrir(p)
            self.tp(p, 1, 1)
            self.stop(p, p["entry"], 2)      # seuil de rentabilité
            self.tp(p, 2, 3)
            self.stop(p, p["tp1"], 4)        # stop suiveur
            self.tp(p, 3, 5)
            self.assertNotIn("SL", self.fin(p, 6, "DERNIER TP ATTEINT", p["tp3"]))
            self.conclure(p, 10)

    def test_stop_initial_touche(self):
        for p in self.cas():
            self.ouvrir(p)
            recu = self.fin(p, 1, "STOP TOUCHE", p["sl"])
            self.prix(recu, p, "sl")
            self.assertIn("TP touchés : 0/3", recu)
            self.conclure(p, 5)

    def test_sortie_au_stop_suiveur_en_gain(self):
        for p in self.cas():
            self.ouvrir(p)
            self.tp(p, 1, 1)
            self.stop(p, p["tp1"], 2)
            recu = self.fin(p, 3, "STOP TOUCHE", p["tp1"])
            self.assertIn("TP touchés : 1/3 (TP1)", recu)
            self.conclure(p, 7)

    def test_annulation_avant_l_entree_puis_silence(self):
        for p in self.cas():
            self.zone(p, -3, False)
            self.zone(p, -2, True)
            mort = f"❌ ZONE CASSEE, {p['mot']} ANNULE{'' if p['s'] == 1 else 'E'} — {p['nom']}\nUne bougie 1 min a ferme {'sous' if p['s'] == 1 else 'au-dessus de'} {p['sl']}\nPrix  {p['sl']}"
            self.assertIn("ANNUL", self.un_seul(p, "PREPARATION", -1, mort, sens=p["sens"]))
            avant = len(self.envois)
            self.assertEqual(self.poster(p, "TP1", 1, "🎯 TP 1 ATTEINT", sens=p["sens"], entry=p["entry"], sl=p["sl"], tp1=p["tp1"]), [])      # plus aucun suivi
            self.assertEqual(len(self.envois), avant)
            self.assertIsNone((self.etat["agenda_positions"].get(p["marche"]) or {}).get("pos"))

    def test_entree_annulee_apres_la_preparation(self):
        for p in self.cas():
            self.preparation(p, -1)
            recu = self.un_seul(p, "PREPARATION", 0, f"⛔ PAS D'ENTREE — {p['nom']}  {p['mot']} refuse : plan expire\nN'entre pas. Si tu as place un ordre, retire-le.", sens=p["sens"])
            self.assertIn("N'entre pas", recu)

    def test_deux_alertes_sur_le_meme_marche_n_annoncent_qu_une_fois(self):
        for p in self.cas():
            self.ouvrir(p)
            self.tp(p, 1, 1)
            self.assertEqual(self.poster(p, "TP1", 2, "🎯 TP 1 ATTEINT", sens=p["sens"], position=p["pos"], entry=p["entry"], sl=p["sl"], tp1=p["tp1"]), [])
            pousse = dict(sens=p["sens"], position=p["pos"], tp2=p["tp2"], tp3=round(p["tp3"] + p["s"], 2))
            self.assertEqual(len(self.poster(p, "OBJECTIF_DEPLACE", 3, "🚀 OBJECTIF REPOUSSE", **pousse)), 1)
            self.assertEqual(self.poster(p, "OBJECTIF_DEPLACE", 4, "🚀 OBJECTIF REPOUSSE", **pousse), [])

    def test_version_73_refusee_tant_qu_elle_n_est_pas_installee(self):
        for p in self.cas():
            recus = self.entree(p, moteur="M1-20261231-73")
            self.assertEqual(len(recus), 1)
            self.assertIn("VERSION D'INDICATEUR OBSOLÈTE", recus[0])
            self.assertEqual(self.recus_abonnes, [])

    def test_dxy_ne_cree_jamais_de_signal(self):
        p = dict(self.plan("GOLD", "LONG"), ticker="TVC:DXY", nom="DXY")
        with self.assertRaises(urllib.error.HTTPError) as erreur:
            self.entree(p)
        self.assertEqual(erreur.exception.code, 400)
        self.assertEqual(self.envois, [])


if __name__ == "__main__":
    unittest.main()
