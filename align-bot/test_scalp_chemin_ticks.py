"""Régression : le scalping envoyé par le chemin ticks (diffuser_evenements) ne doit pas partir deux fois."""
import unittest
from unittest import mock

import align_bot as ab


class ScalpCheminTicks(unittest.TestCase):
    FR = ["🔴 BTC - SHORT", "━━━━━━━━━━━━━━━", "⚡ SCALPING AUTOMATIQUE — RETEST M1 CONFIRMÉ",
          "📡 Source : Kraken XBTUSD", "🎯 Entry indicative : 47649"]

    def _etat(self):
        return {"canal": "-100", "canaux_marche": {}, "scalp_auto": {}}

    def test_meme_scalp_envoye_une_seule_fois(self):
        envois = []
        etat = self._etat()
        evt = ((frozenset({"BTC"}), self.FR, self.FR, ("BTC",), True))
        with mock.patch.object(ab, "destinataires_message", return_value={"-100"}), \
             mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw.get("text"))), \
             mock.patch.object(ab, "TOKEN", "x"), \
             mock.patch.object(ab, "doublon_message", wraps=ab.doublon_message) as dm:
            ab.diffuser_evenements(etat, {"-100"}, [evt])
            ab.diffuser_evenements(etat, {"-100"}, [evt])
        self.assertEqual(len(envois), 1, envois)
        self.assertGreaterEqual(dm.call_count, 2)


if __name__ == "__main__":
    unittest.main()
