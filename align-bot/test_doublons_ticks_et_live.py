"""Régression doublons : l'agitation FAST (chemin ticks) et la carte « EN DIRECT DU LIVE » ne doivent pas partir deux fois."""
import unittest
from unittest import mock

import align_bot as ab


class DoublonsTicksEtLive(unittest.TestCase):
    FAST = ["⚡ ALIGN FAST — BTC MARCHÉ EN FORTE AGITATION • haussier",
            "💵 flux ticks : 47650 • amplitude 60 s : 40 • net : +12",
            "⏳ Préalerte uniquement : surveillance zone/reprise"]

    def _etat(self):
        return {"canal": "-100", "canaux_marche": {}, "scalp_auto": {}}

    def test_agitation_fast_meme_texte_envoyee_une_fois(self):
        envois = []
        etat = self._etat()
        evt = (frozenset({"BTC"}), self.FAST, self.FAST, ("BTC",), True)
        with mock.patch.object(ab, "destinataires_message", return_value={"-100"}), \
             mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw.get("text"))), \
             mock.patch.object(ab, "TOKEN", "x"):
            ab.diffuser_evenements(etat, {"-100"}, [evt])
            ab.diffuser_evenements(etat, {"-100"}, [evt])
        self.assertEqual(len(envois), 1, envois)

    def test_live_carte_identique_bloquee_meme_relancee(self):
        etat = self._etat()
        carte = "🎬 EN DIRECT DU LIVE — ₿ BTC\nGROSSE DISTRIBUTION EN VUE\n🧠 Pourquoi, où regarder : bouton En savoir plus 👇"
        self.assertFalse(ab.doublon_message(etat, carte))
        # Un nouveau passage du bot : l'état persistant est relu, la même carte doit être bloquée
        self.assertTrue(ab.doublon_message(etat, carte))


if __name__ == "__main__":
    unittest.main()
