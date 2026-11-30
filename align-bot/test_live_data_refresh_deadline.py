import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class LiveDataRefreshDeadlineTests(unittest.TestCase):
    def setUp(self):
        self.markets = [{
            "m": "BTC",
            "etat": "calme",
            "biais": "baissier",
            "ut": 12,
            "seuil": 8,
            "profil": "SWING",
        }]

    def _publish_patches(self):
        return (
            mock.patch.object(ab, "LIVE_INTERVALLE", 120),
            mock.patch.object(ab, "LIVE_RAFRAICHIR", 300),
            mock.patch.object(ab, "construire_live", return_value={"marches": self.markets}),
            mock.patch.object(ab, "_api_github", side_effect=[{"sha": "existing-blob"}, {}]),
            mock.patch.dict(os.environ, {"GITHUB_TOKEN": "test-token"}),
        )

    def test_stable_live_data_is_republished_at_five_minutes_not_seven(self):
        now = 1_000_000
        stable = json.dumps(self.markets, sort_keys=True)
        state = {
            "live_t": now - 120,
            "live_pub": now - 240,
            "live_sig": stable,
        }
        p_interval, p_refresh, p_data, p_api, p_token = self._publish_patches()

        with p_interval, p_refresh, p_data, p_api as api, p_token:
            self.assertFalse(ab.publier_live(state, {}, now=now))
            self.assertEqual(api.call_count, 0)
            # Il ne reste que 60 s avant l'échéance : le prochain essai est programmé à +60 s.
            self.assertEqual(state["live_t"], now - 60)

            self.assertFalse(ab.publier_live(state, {}, now=now + 59))
            self.assertEqual(api.call_count, 0)

            self.assertTrue(ab.publier_live(state, {}, now=now + 60))
            self.assertEqual(api.call_count, 2)
            self.assertEqual(state["live_pub"], now + 60)
            self.assertEqual(state["live_sig"], stable)

    def test_normal_two_minute_attempt_spacing_is_preserved_before_deadline(self):
        now = 2_000_000
        stable = json.dumps(self.markets, sort_keys=True)
        state = {
            "live_t": now - 120,
            "live_pub": now - 120,
            "live_sig": stable,
        }
        p_interval, p_refresh, p_data, p_api, p_token = self._publish_patches()

        with p_interval, p_refresh, p_data, p_api as api, p_token:
            self.assertFalse(ab.publier_live(state, {}, now=now))
            self.assertEqual(api.call_count, 0)
            self.assertEqual(state["live_t"], now)

            # L'intervalle usuel de 120 s reste intact tant que l'échéance n'est pas proche.
            self.assertFalse(ab.publier_live(state, {}, now=now + 119))
            self.assertEqual(api.call_count, 0)

            # À 240 s, il reste 60 s : le correctif raccourcit seulement le dernier délai.
            self.assertFalse(ab.publier_live(state, {}, now=now + 120))
            self.assertEqual(api.call_count, 0)
            self.assertEqual(state["live_t"], now + 60)

            self.assertTrue(ab.publier_live(state, {}, now=now + 180))
            self.assertEqual(api.call_count, 2)
            self.assertEqual(state["live_pub"], now + 180)


if __name__ == "__main__":
    unittest.main()
