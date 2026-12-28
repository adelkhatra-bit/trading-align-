"""Le controle de fin de tournee applique les durees du pont : un ordre de position de 3 h est normal, une info de 3 h ne l'est pas."""
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

import align_tableau_source as src

ICI = pathlib.Path(__file__).resolve().parent


class ControleFinal(unittest.TestCase):
    def lancer(self, evenement, age_ms):
        y = (ICI.parent / ".github/workflows/align-bot.yml").read_text(encoding="utf-8")
        code = textwrap.dedent(re.search(r"id: bridge_final.*?python3 - <<'PY'\n(.*?)\n          PY\n", y, re.S).group(1))
        faux = textwrap.dedent('''
            import io, json, time, urllib.request
            class R(io.BytesIO):
                pass
            def urlopen(req, timeout=0):
                s = "BTCUSD" if "BTCUSD" in req.full_url else "XAUUSD"
                market = "BTC" if s == "BTCUSD" else "GOLD"
                e = [{"marche": market, "symbole": s, "evenement": EVT, "recu_ms": int(time.time() * 1000) - AGE}] if s == "BTCUSD" else []
                return R(json.dumps({"ok": True, "market": market, "events": e}).encode())
            urllib.request.urlopen = urlopen
        ''').replace("EVT", repr(evenement)).replace("AGE", str(age_ms))
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "controle.py"
            f.write_text(faux + code, encoding="utf-8")
            return subprocess.run([sys.executable, str(f)], capture_output=True, text=True, timeout=60, cwd=d, env={
                **os.environ, "PYTHONPATH": str(ICI), "ALIGN_TV_API_URL": "http://127.0.0.1:1", "ALIGN_TV_READ_TOKEN": "x"})

    def test_ordre_de_position_de_trois_heures_accepte(self):
        r = self.lancer(src.PLAN, 3 * 3600_000)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        self.assertIn("TABLEAU_POSTRUN_OK market=BTC", r.stdout)

    def test_info_ancienne_ou_ordre_de_plus_de_24_h_refuses(self):
        self.assertNotEqual(self.lancer("COMMENTAIRE", 3 * 3600_000).returncode, 0)
        self.assertNotEqual(self.lancer(src.PLAN, src.CONSERVATION_MS + 60_000).returncode, 0)


if __name__ == "__main__":
    unittest.main()
