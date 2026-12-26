"""Parcours réel de bout en bout : TradingView → relais → pont → robot → Telegram.

Les VRAIS programmes tournent et se parlent en HTTP local : code du Worker, `align_tv_bridge.py`,
`align_tv_mailbox_feeder.py`, puis `lire_tableau` et `diffuser_tableau`. Seuls Telegram et le prix
courant sont simulés. Aucun ordre, aucun réseau extérieur.
"""
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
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
  if (!o.has(id)) { const m = new Map(); o.set(id, new AlignMailbox({storage: {put: async (k, v) => m.set(k, v), get: async k => m.get(k),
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
        for p in (subprocess.Popen(["node", "--input-type=module", "-e", RELAIS_JS], cwd=ICI.parent / "cloud" / "align-tv-mailbox", env=env, **muet),
                  subprocess.Popen([sys.executable, "align_tv_bridge.py"], cwd=ICI, env=env, **muet)):
            self.addCleanup(p.wait)
            self.addCleanup(p.kill)
        for port in (self.p_relais, self.p_pont):
            fin = time.time() + 15
            while True:
                try:
                    socket.create_connection(("127.0.0.1", port), 1).close()
                    break
                except OSError:
                    self.assertLess(time.time(), fin, "programme non démarré")
                    time.sleep(0.1)
        self.etat, self.envois = {"proprio": ["1"]}, []

    def alerte(self, event, ticker, bar, **x):
        """Ce que TradingView envoie vraiment : un texte lisible, puis le JSON en dernière ligne."""
        corps = "texte lisible\nmoteur\n" + json.dumps({"source": "ALIGN_TABLEAU", "moteur": src.version_attendue(), "event": event, "tickerid": ticker,
                                                       "interval": "1", "bar_time": str(bar), "jour": 0, "h1": 1, "atr15": 3.0, "texte": "", **x})
        req = urllib.request.Request(f"http://127.0.0.1:{self.p_relais}/ingest/tradingview", data=corps.encode(), headers={"cf-connecting-ip": "52.89.214.238"})
        self.assertEqual(urllib.request.urlopen(req, timeout=5).status, 200)
        subprocess.run([sys.executable, "align_tv_mailbox_feeder.py", "--once"], cwd=ICI, env=self.env, capture_output=True, timeout=60)
        with mock.patch.multiple(ab, ALIGN_TV_API_URL=f"http://127.0.0.1:{self.p_pont}", ALIGN_TV_READ_TOKEN=JETON_LEC, TABLEAU_TELEGRAM_ACTIF=True,
                                 cme_ouvert=lambda t: True, abonnes_tableau=lambda e, m: [], prix_actuel=lambda m: None, dxy_info=lambda *a, **k: None,
                                 _telegram_envoyer_tableau=lambda e, c, t, m: self.envois.append(t) or {"ok": True}):
            ab.diffuser_tableau(self.etat, lecteur=ab.lire_tableau)

    def cycle(self, ticker, sens, ref, zone, plan):
        self.alerte("ZONE_APPROCHEE", ticker, 1, sens=sens, scenario=ref, **zone)
        self.alerte("PREPARATION", ticker, 2, sens=sens, scenario=ref)
        self.alerte("PLAN", ticker, 3, sens=sens, scenario=ref, **plan)
        self.alerte("TP1", ticker, 4, sens=sens, scenario=ref, tp1=plan["tp1"])
        self.alerte("PLAN_EFFACE", ticker, 5, scenario=ref)
        self.assertEqual(len(self.envois), 5, self.envois)
        self.assertTrue(all(f"Réf. {ref}" in m for m in self.envois), self.envois)
        entree = self.envois[2]
        self.assertIn("ENTRY READY", entree)
        for cle in ("entry", "sl", "tp1", "tp2", "tp3"):
            self.assertIn(src._px(plan[cle]), entree)       # les niveaux du graphique, au centime

    def test_btc_achat(self):
        self.cycle("BITSTAMP:BTCUSD", "LONG", "BTC-261226-1205", {"zone_low": 48699.68, "zone_high": 48798.74},
                   {"entry": 48798.74, "sl": 48412.31, "tp1": 49185.17, "tp2": 49900.5, "tp3": 50730.25})

    def test_or_achat_sans_aucune_donnee_dollar(self):
        self.cycle("FOREXCOM:XAUUSD", "LONG", "OR-261228-0915", {"zone_low": 3630.8, "zone_high": 3635.92},
                   {"entry": 3635.92, "sl": 3629.9, "tp1": 3642.9, "tp2": 3648.6, "tp3": 3654.09})


if __name__ == "__main__":
    unittest.main()
