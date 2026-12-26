"""Parcours réel de bout en bout : TradingView → relais → pont → robot → Telegram.

Les VRAIS programmes tournent et se parlent en HTTP local : code du Worker, `align_tv_bridge.py`,
`align_tv_mailbox_feeder.py`, puis `lire_tableau` et `diffuser_tableau`. Seuls Telegram et le prix
courant sont simulés. Aucun ordre, aucun réseau extérieur.
"""
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from unittest import mock

import align_bot as ab
import align_tableau_source as src

ICI = pathlib.Path(__file__).resolve().parent
JETON_IN, JETON_LEC, JETON_BOITE = "i" * 48, "l" * 48, "r" * 48
RELAIS_JS = """
import http from 'node:http';
import w, {AlignMailbox} from './worker.js';
const o = new Map();
const ns = {idFromName: n => n, get: id => {
  if (!o.has(id)) { const m = new Map(); o.set(id, new AlignMailbox({storage: {put: async (k, v) => m.set(k, v), get: async k => m.get(k), delete: async k => m.delete(k),
    list: async ({prefix = ''} = {}) => new Map([...m].filter(([k]) => k.startsWith(prefix)))}})); }
  return {fetch: (u, i) => o.get(id).fetch(new Request(u, i))}; }};
const env = {ALIGN_TV_INGEST_TOKEN: process.env.JI, ALIGN_TV_MAILBOX_TOKEN: process.env.JB, ALIGN_PRESENCE_TOKEN: 'p'.repeat(40), ALIGN_TV_MAILBOX: ns};
http.createServer(async (q, r) => {
  let b = ''; for await (const c of q) b += c;
  const x = await w.fetch(new Request('http://x' + q.url, {method: q.method, headers: q.headers, body: b || undefined}), env);
  r.writeHead(x.status, {'content-type': 'application/json'}); r.end(await x.text());
}).listen(+process.env.PORT, '127.0.0.1', () => console.log('PRET'));
"""


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(shutil.which("node"), "node absent")
class ParcoursEntree(unittest.TestCase):
    def setUp(self):
        self.p_relais, self.p_pont = port_libre(), port_libre()
        env = dict(os.environ, JI=JETON_IN, JB=JETON_BOITE, PORT=str(self.p_relais), ALIGN_TV_INGEST_TOKEN=JETON_IN,
                   ALIGN_TV_READ_TOKEN=JETON_LEC, ALIGN_TV_BRIDGE_PORT=str(self.p_pont), ALIGN_TV_MAILBOX_TOKEN=JETON_BOITE,
                   ALIGN_TV_MAILBOX_URL=f"http://127.0.0.1:{self.p_relais}", ALIGN_TV_LOCAL_URL=f"http://127.0.0.1:{self.p_pont}")
        self.env, muet = env, {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        env["RUNNER_TEMP"] = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, env["RUNNER_TEMP"], True)
        relais = subprocess.Popen(["node", "--input-type=module", "-e", RELAIS_JS], cwd=ICI.parent / "cloud" / "align-tv-mailbox", env=env, **muet)
        self.addCleanup(relais.wait)
        self.addCleanup(relais.kill)
        self.demarrer_pont()
        self.attendre(self.p_relais)
        self.etat, self.envois, self.telegram_ok, self.or_ouvert = {"proprio": ["1"]}, [], True, True

    def demarrer_pont(self):
        self.pont = subprocess.Popen([sys.executable, "align_tv_bridge.py"], cwd=ICI, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.pont.wait)
        self.addCleanup(self.pont.kill)
        self.attendre(self.p_pont)

    def couper_pont(self):
        self.pont.kill()
        self.pont.wait()

    def attendre(self, *ports):
        for port in ports:
            fin = time.time() + 15
            while True:
                try:
                    socket.create_connection(("127.0.0.1", port), 1).close()
                    break
                except OSError:
                    self.assertLess(time.time(), fin, "programme non démarré")
                    time.sleep(0.1)

    def publier(self, event, ticker, bar, **x):
        """Ce que TradingView envoie vraiment : un texte lisible, puis le JSON en dernière ligne."""
        corps = "texte lisible\nmoteur\n" + json.dumps({"source": "ALIGN_TABLEAU", "moteur": src.version_attendue(), "event": event, "tickerid": ticker,
                                                       "interval": "1", "bar_time": str(bar), "jour": 0, "h1": 1, "atr15": 3.0, "texte": "", **x})
        req = urllib.request.Request(f"http://127.0.0.1:{self.p_relais}/ingest/tradingview", data=corps.encode(), headers={"cf-connecting-ip": "52.89.214.238"})
        self.assertEqual(urllib.request.urlopen(req, timeout=5).status, 200)

    def alerte(self, event, ticker, bar, **x):
        self.publier(event, ticker, bar, **x)
        self.lire()

    def redemarrer_robot(self):
        self.etat = json.loads(json.dumps(self.etat))      # tout ce qui n'est pas dans la sauvegarde est perdu

    def telegram(self, texte):
        if self.telegram_ok:
            self.envois.append(texte)
        return {"ok": self.telegram_ok}

    def lire(self, relayer=True):
        relayer and subprocess.run([sys.executable, "align_tv_mailbox_feeder.py", "--once"], cwd=ICI, env=self.env, capture_output=True, timeout=60)
        with mock.patch.multiple(ab, ALIGN_TV_API_URL=f"http://127.0.0.1:{self.p_pont}", ALIGN_TV_READ_TOKEN=JETON_LEC, TABLEAU_TELEGRAM_ACTIF=True,
                                 cme_ouvert=lambda t: self.or_ouvert, abonnes_tableau=lambda e, m: [], prix_actuel=mock.Mock(side_effect=AssertionError('prix externe interdit')), dxy_info=lambda *a, **k: None,
                                 _telegram_envoyer_tableau=lambda e, c, t, m: self.telegram(t)):
            ab.diffuser_tableau(self.etat, lecteur=ab.lire_tableau)

    def cycle(self, ticker, sens, ref, zone, plan, debut=1_798_286_400_000):
        b, j = (lambda n: debut + n * 60_000), {"sens": sens, "scenario": ref, "position": str(debut + 3 * 60_000)}
        rappel = {"entry": plan["entry"], "sl": plan["sl"]}
        self.alerte("ZONE_APPROCHEE", ticker, b(1), sens=sens, scenario=ref, **zone)
        self.alerte("PREPARATION", ticker, b(2), sens=sens, scenario=ref)
        self.alerte("PLAN", ticker, b(3), **j, **plan)
        self.alerte("TP1", ticker, b(4), **j, **rappel, tp1=plan["tp1"])
        self.alerte("STOP_DEPLACE", ticker, b(5), **j, **rappel, stop_suiveur=plan["entry"])
        self.alerte("PLAN_EFFACE", ticker, b(6), scenario=ref, position=j["position"], texte="🛑 STOP TOUCHE, SORS — X  ACHAT\nSortie  %s" % plan["entry"])
        self.assertEqual(len(self.envois), 6, self.envois)
        self.assertTrue(all(f"Réf. {ref}" in m for m in self.envois), self.envois)
        entree = self.envois[2]
        self.assertIn("ENTRY READY", entree)
        for cle in ("entry", "sl", "tp1", "tp2", "tp3"):
            self.assertIn(src._px(plan[cle]), entree)       # les niveaux du graphique, au centime
        self.assertIn(src._px(plan["tp1"]), self.envois[3])
        self.assertIn(src._px(plan["entry"]), self.envois[4])
        self.assertIsNone(self.etat["agenda_positions"]["BTC" if "BTC" in ticker else "GOLD"]["pos"])
        self.lire()                                         # relu : rien ne repart
        self.assertEqual(len(self.envois), 6)

    def test_btc_achat(self):
        self.cycle("BITSTAMP:BTCUSD", "LONG", "BTC-261226-1205", {"zone_low": 48699.68, "zone_high": 48798.74},
                   {"entry": 48798.74, "sl": 48412.31, "tp1": 49185.17, "tp2": 49900.5, "tp3": 50730.25})

    def test_or_achat_sans_aucune_donnee_dollar(self):
        self.cycle("FOREXCOM:XAUUSD", "LONG", "OR-261228-0915", {"zone_low": 3630.8, "zone_high": 3635.92},
                   {"entry": 3635.92, "sl": 3629.9, "tp1": 3642.9, "tp2": 3648.6, "tp3": 3654.09})

    BTC, OR = "CRYPTO:BTCUSD", "OANDA:XAUUSD"
    T0 = 1_798_286_400_000

    def ouvrir(self, ticker, n, entry, lire=True, **x):
        """Position n : achat, stop 10 points dessous. Renvoie les champs de suivi."""
        t = self.T0 + n * 3_600_000
        pos = {} if x.get("moteur") else {"position": str(t)}
        self.publier("PLAN", ticker, t, sens="LONG", entry=entry, sl=entry - 10, tp1=entry + 10, tp2=entry + 20, tp3=entry + 30, **pos, **x)
        lire and self.lire()
        return t, dict(sens="LONG", entry=entry, sl=entry - 10, **pos, **x)

    def sortir(self, ticker, t, j, prix):
        self.publier("PLAN_EFFACE", ticker, t, **{k: v for k, v in j.items() if k in ("position", "moteur")}, texte=f"🛑 STOP TOUCHE, SORS — X  ACHAT\nSortie  {prix}")

    def test_deux_positions_completes_pendant_une_coupure_rien_n_est_remplace(self):
        """Avant : un seul emplacement par type, le second PLAN, TP1 et PLAN_EFFACE effacaient les premiers."""
        for n, e in ((0, 49000.0), (1, 49500.0)):
            t, j = self.ouvrir(self.BTC, n, e, lire=False)
            self.publier("TP1", self.BTC, t + 60_000, **j, tp1=e + 10)
            self.publier("STOP_DEPLACE", self.BTC, t + 120_000, **j, stop_suiveur=e)
            self.publier("STOP_DEPLACE", self.BTC, t + 180_000, **j, stop_suiveur=e + 5)
            self.sortir(self.BTC, t + 240_000, j, e + 5)
        self.lire()
        recus = self.etat["agenda_positions"]["BTC"]["vus"]
        self.assertEqual({k: sum("|" + k + "|" in v for v in recus) for k in ("PLAN", "TP1", "STOP_DEPLACE", "PLAN_EFFACE")},
                         {"PLAN": 2, "TP1": 2, "STOP_DEPLACE": 4, "PLAN_EFFACE": 2})
        self.assertIsNone(self.etat["agenda_positions"]["BTC"]["pos"])

    def test_pont_coupe_puis_relance_la_sortie_arrive_et_l_entree_ne_repart_pas(self):
        t, j = self.ouvrir(self.OR, 0, 3600.0)
        self.couper_pont()
        self.publier("TP1", self.OR, t + 60_000, **j, tp1=3610.0)
        self.sortir(self.OR, t + 120_000, j, 3600.0)
        self.lire()
        self.assertEqual(len(self.envois), 1)
        self.demarrer_pont()                                # memoire vide
        self.lire()
        self.assertEqual(sum("ENTRY READY" in m for m in self.envois), 1)
        self.assertEqual(len(self.envois), 3, self.envois)
        self.assertIn("SORS", self.envois[-1])

    def test_robot_relance_pendant_une_position(self):
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        self.redemarrer_robot()
        self.alerte("STOP_DEPLACE", self.BTC, t + 60_000, **j, stop_suiveur=48995.0)
        self.redemarrer_robot()
        self.sortir(self.BTC, t + 120_000, j, 48995.0)
        self.lire()
        self.redemarrer_robot()
        self.lire()
        self.assertEqual(len(self.envois), 3, self.envois)
        self.assertNotIn("Entrée non reçue", "".join(self.envois))

    def test_telegram_en_panne_puis_revenu(self):
        self.telegram_ok = False
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        self.telegram_ok = True
        self.lire()
        self.telegram_ok = False
        self.sortir(self.BTC, t + 60_000, j, 48990.0)
        self.lire()
        self.redemarrer_robot()
        self.telegram_ok = True
        self.lire(); self.lire()
        self.assertEqual(["ENTRY READY" in m for m in self.envois], [True, False])
        self.assertIn("SORS", self.envois[1])

    def test_evenements_d_une_ancienne_position_ne_touchent_pas_la_nouvelle(self):
        for moteur in (None, "M1-20261226-16"):             # avec l'identite du graphique, puis avec une alerte -16
            with self.subTest(moteur=moteur):
                self.etat, self.envois = {"proprio": ["1"]}, []
                n = 10 if moteur else 0
                x = {"moteur": moteur} if moteur else {}
                t, j = self.ouvrir(self.BTC, n, 49000.0, **x)
                self.sortir(self.BTC, t + 60_000, j, 48990.0)
                self.lire()
                self.etat["tableau_source"]["BTC"]["dernier_ms"] = 0
                self.ouvrir(self.BTC, n + 1, 49500.0, **x)
                avant, envoyes = dict(self.etat["agenda_positions"]["BTC"]["pos"]), len(self.envois)
                self.publier("TP1", self.BTC, t + 30_000, **j, tp1=49010.0)
                self.publier("STOP_DEPLACE", self.BTC, t + 40_000, **j, stop_suiveur=49999.0)
                self.publier("RETOURNEMENT", self.BTC, t + 50_000, **dict(j, sens="LONG"))
                self.sortir(self.BTC, t + 55_000, j, 48990.0)
                self.publier("TP1", self.BTC, t + 60_000, **j, tp1=49010.0)      # doublon tardif
                self.lire()
                self.assertEqual(self.etat["agenda_positions"]["BTC"]["pos"], avant)
                self.assertEqual(len(self.envois), envoyes, self.envois)

    def test_or_ferme_position_gardee_sortie_annoncee(self):
        t, j = self.ouvrir(self.OR, 0, 3600.0)
        self.or_ouvert = False
        for h in range(49):
            ab.align_agenda.purger(self.etat["agenda_positions"], time.time() + h * 3600, or_ouvert=False)
        self.redemarrer_robot()
        self.assertEqual(self.etat["agenda_positions"]["GOLD"]["pos"]["entry"], 3600.0)
        self.alerte("ZONE_APPROCHEE", self.OR, t + 30_000, sens="LONG", zone_low=3580.0, zone_high=3585.0)      # seance fermee : aucune annonce
        self.assertEqual(len(self.envois), 1)
        self.sortir(self.OR, t + 60_000, j, 3590.0)        # derniere bougie, recue apres la cloche
        self.lire()
        self.assertIn("SORS", self.envois[-1])
        self.or_ouvert = True
        self.lire()
        self.assertEqual(len(self.envois), 2, self.envois)

    def test_sortie_recue_tres_en_retard_dite_quand_meme(self):
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        sortie = src.normaliser({"source": "ALIGN_TABLEAU", "event": "PLAN_EFFACE", "tickerid": self.BTC, "bar_time": str(t + 60_000), "position": j["position"],
                                 "texte": "🛑 STOP TOUCHE, SORS — X  ACHAT\nSortie  48990.0"}, time.time() * 1000)[0]
        with mock.patch.multiple(ab, TABLEAU_TELEGRAM_ACTIF=True, abonnes_tableau=lambda e, m: [], _telegram_envoyer_tableau=lambda e, c, x, m: self.telegram(x)):
            for _ in range(2):
                ab.diffuser_tableau(self.etat, now=time.time() + 5 * 3600, lecteur=lambda m: [dict(sortie)] if m == "BTC" else [])
        self.assertEqual(len(self.envois), 2)
        self.assertIn("300 min de retard", self.envois[1])
        self.assertIn("48990", self.envois[1])

    def test_reference_des_alertes_16_sans_faux_lien(self):
        x, t = {"moteur": "M1-20261226-16"}, self.T0
        self.alerte("ZONE_APPROCHEE", self.BTC, t, sens="LONG", zone_low=48900.0, zone_high=48950.0, **x)
        self.alerte("PREPARATION", self.BTC, t + 300_000, sens="LONG", texte="👀 PRE-ALERTE\nEntree prevue  49000.00", **x)
        self.publier("PLAN", self.BTC, t + 360_000, sens="LONG", entry=49000.0, sl=48990.0, tp1=49010.0, **x)
        self.lire()
        refs = [re.search(r"Réf\. (\S+)", m).group(1) for m in self.envois]
        self.assertEqual(refs, ["BTC-261226-1300", "BTC-261226-1305", "BTC-261226-1305"])      # preparation = entree ; pre-alerte non rattachee
        self.assertNotIn("pas à jour", self.envois[-1])
        self.sortir(self.BTC, t + 420_000, x, 48990.0)
        self.lire()
        self.assertIn("Réf. BTC-261226-1305", self.envois[-1])

    def test_refus_trace_mais_jamais_envoye(self):
        self.alerte("REFUS", self.BTC, self.T0, sens="LONG", texte="⛔ PAS D'ENTREE — ACHAT refuse : 4 h contre")
        self.assertEqual(self.envois, [])


if __name__ == "__main__":
    unittest.main()
