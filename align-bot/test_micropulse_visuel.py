"""Micropulse ENTRÉE : seulement aux niveaux du plan visuel ALIGN confirmé (source unique), et or confirmé par le dollar.

Une SORTIE n'est jamais filtrée. Le BTC n'est pas soumis au filtre dollar. Tout doute = refus (fail closed)."""
import unittest
import urllib.parse
from unittest import mock

import align_bot as ab
from test_micropulse import T0, normalise

MAINTENANT = T0 / 1000 + 5


def plan(**champs):
    """Plan visuel ALIGN LONG BTC confirmé par défaut (entrée 47 910, SL 47 880, TP1 47 960, TP2 48 000)."""
    base = {"available": True, "confirmed": True, "direction": 1, "entry": 47910.0, "sl": 47880.0,
            "tp": 47960.0, "tp1": 47960.0, "tp2": 48000.0, "price_in_zone": True}
    base.update(champs)
    return base


def or_short(**extra):
    base = dict(event="ENTRY_SHORT", tickerid="FOREXCOM:XAUUSD", close=3649.0, entry=3649.01, sl=3651.29, tp=3642.52)
    base.update(extra)
    return normalise(**base)


def or_long(**extra):
    base = dict(event="ENTRY_LONG", tickerid="FOREXCOM:XAUUSD", close=3649.0, entry=3649.01, sl=3646.0, tp=3652.0)
    base.update(extra)
    return normalise(**base)


def plan_or_short(**champs):
    base = {"available": True, "confirmed": True, "direction": -1, "entry": 3649.01, "sl": 3651.29,
            "tp": 3642.52, "tp1": 3642.52, "tp2": 3640.0, "price_in_zone": True}
    base.update(champs)
    return base


def plan_or_long(**champs):
    base = {"available": True, "confirmed": True, "direction": 1, "entry": 3649.01, "sl": 3646.0,
            "tp": 3652.0, "tp1": 3652.0, "tp2": 3656.0, "price_in_zone": True}
    base.update(champs)
    return base


DXY_HAUSSIER = (105.0, 0.10, 60)
DXY_BAISSIER = (105.0, -0.10, 60)


class NiveauxVisuelsTests(unittest.TestCase):
    def _porte(self, evt, plan_retour, marche="BTC", dxy=DXY_HAUSSIER):
        with mock.patch.object(ab, "plan_indicateur", return_value=plan_retour), \
             mock.patch.object(ab, "dxy_info", return_value=dxy):
            return ab.niveaux_visuels_micropulse(marche, evt, {}, maintenant=MAINTENANT)

    def test_entree_confirmee_prend_entree_sl_et_tp2_du_plan_visuel(self):
        evt, motif = self._porte(normalise(), plan())
        self.assertIsNone(motif)
        self.assertEqual((evt["entry"], evt["sl"], evt["tp"], evt["niveaux"]), (47910.0, 47880.0, 48000.0, "visuel"))

    def test_tp1_utilise_quand_tp2_absent(self):
        # TP1 47 980 : gain 70 $ pour 30 $ de risque (2,33 ≥ 2).
        evt, motif = self._porte(normalise(), plan(tp1=47980.0, tp2=None))
        self.assertIsNone(motif)
        self.assertEqual(evt["tp"], 47980.0)

    def test_tp1_trop_proche_du_plan_visuel_refuse(self):
        # TP1 47 960 seul : 50 $ pour 30 $ de risque = 1,67, sous le minimum de 2.
        self.assertEqual(self._porte(normalise(), plan(tp2=None)), (None, "rr_visuel_insuffisant"))

    def test_plan_non_confirme_refuse(self):
        self.assertEqual(self._porte(normalise(), plan(confirmed=False)), (None, "plan_visuel_non_confirme"))

    def test_plan_absent_refuse(self):
        self.assertEqual(self._porte(normalise(), plan(available=False)), (None, "plan_visuel_non_confirme"))

    def test_sens_different_du_plan_refuse(self):
        self.assertEqual(self._porte(normalise(), plan(direction=-1)), (None, "sens_different_du_plan_visuel"))

    def test_prix_hors_zone_refuse(self):
        self.assertEqual(self._porte(normalise(), plan(price_in_zone=False)), (None, "prix_hors_zone_visuelle"))

    def test_rr_insuffisant_refuse(self):
        # Risque 30 $, cible 10 $ : ratio 0,33 sous le minimum de 2.
        self.assertEqual(self._porte(normalise(), plan(tp1=47920.0, tp2=None)), (None, "rr_visuel_insuffisant"))

    def test_cibles_du_mauvais_cote_refusees(self):
        self.assertEqual(self._porte(normalise(), plan(tp1=47900.0, tp2=47905.0)), (None, "tp_visuel_invalide"))

    def test_geometrie_invalide_refusee(self):
        # LONG avec SL au-dessus de l'entrée.
        self.assertEqual(self._porte(normalise(), plan(sl=47920.0)), (None, "geometrie_visuelle_invalide"))

    def test_plan_illisible_refuse(self):
        with mock.patch.object(ab, "plan_indicateur", side_effect=RuntimeError("boom")):
            self.assertEqual(ab.niveaux_visuels_micropulse("BTC", normalise(), {}, maintenant=MAINTENANT),
                             (None, "plan_visuel_illisible"))

    def test_niveau_absent_refuse(self):
        self.assertEqual(self._porte(normalise(), plan(entry=None)), (None, "niveaux_visuels_absents"))

    def test_btc_pas_soumis_au_filtre_dollar(self):
        # BTC SHORT : le dollar baisse, mais le BTC n'est pas filtré par le dollar.
        evt_short = normalise(event="ENTRY_SHORT", entry=47910.0, sl=47940.0, tp=47880.0, close=47905.0)
        plan_short = plan(direction=-1, entry=47910.0, sl=47940.0, tp1=47880.0, tp2=47850.0)
        out, motif = self._porte(evt_short, plan_short, dxy=DXY_BAISSIER)
        self.assertIsNone(motif)
        self.assertEqual(out["tp"], 47850.0)


class DollarOrTests(unittest.TestCase):
    def _dollar(self, marche, sens, dxy):
        with mock.patch.object(ab, "dxy_info", return_value=dxy):
            return ab.dollar_avis_or({}, marche, sens, maintenant=MAINTENANT)

    def test_or_short_confirme_si_dollar_haussier(self):
        self.assertIsNone(self._dollar("GOLD", "SHORT", DXY_HAUSSIER))

    def test_or_short_refuse_si_dollar_baissier(self):
        self.assertEqual(self._dollar("GOLD", "SHORT", DXY_BAISSIER), "dollar_non_confirme")

    def test_or_long_confirme_si_dollar_baissier(self):
        self.assertIsNone(self._dollar("GOLD", "LONG", DXY_BAISSIER))

    def test_or_long_refuse_si_dollar_haussier(self):
        self.assertEqual(self._dollar("GOLD", "LONG", DXY_HAUSSIER), "dollar_non_confirme")

    def test_or_refuse_dans_la_zone_neutre(self):
        self.assertEqual(self._dollar("GOLD", "SHORT", (105.0, 0.03, 60)), "dollar_non_confirme")
        self.assertEqual(self._dollar("GOLD", "LONG", (105.0, -0.03, 60)), "dollar_non_confirme")

    def test_or_sans_dxy_frais_refuse(self):
        self.assertEqual(self._dollar("GOLD", "SHORT", None), "dollar_indisponible")

    def test_btc_jamais_filtre_par_le_dollar(self):
        self.assertIsNone(self._dollar("BTC", "SHORT", DXY_BAISSIER))
        self.assertIsNone(self._dollar("BTC", "LONG", None))


class DiffuseurVisuelTests(unittest.TestCase):
    """Chemin réel diffuser_micropulse : même chaîne Telegram simulée que test_micropulse.py."""

    def _diffuse(self, evts_par_marche, plan_retour, dxy=DXY_HAUSSIER, etat=None):
        etat = etat if etat is not None else {}
        etat.update({"canaux_marche": {"BTC": "-100123", "GOLD": "-100456"}, "canal": "", "details_msg": {}})
        envois = []

        def faux_http(url, data=None, *args, **kwargs):
            envois.append(dict(urllib.parse.parse_qsl(data.decode())))
            return {"ok": True, "result": {"message_id": len(envois)}}

        with mock.patch.object(ab, "plan_indicateur", return_value=plan_retour), \
             mock.patch.object(ab, "dxy_info", return_value=dxy), \
             mock.patch.object(ab, "http_json", side_effect=faux_http), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "TOKEN", "test-token"), \
             mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set()), \
             mock.patch.object(ab, "cme_ouvert", return_value=True), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            n = ab.diffuser_micropulse(etat, now=MAINTENANT, lecteur=lambda m: evts_par_marche.get(m, []))
        return n, envois

    @staticmethod
    def _plat(envoi):
        import re
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", envoi["text"]))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_btc_entree_envoyee_avec_les_niveaux_visuels(self):
        n, envois = self._diffuse({"BTC": [normalise()]}, plan())
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100123"]))
        texte = self._plat(envois[0])
        for attendu in ("ENTRY : 47,910.00", "SL : 47,880.00", "TP : 48,000.00"):
            self.assertIn(attendu, texte)

    def test_btc_entree_non_envoyee_sans_plan_confirme(self):
        n, envois = self._diffuse({"BTC": [normalise()]}, plan(confirmed=False))
        self.assertEqual((n, envois), (0, []))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_entree_refusee_puis_confirmee_est_envoyee(self):
        # Refus = rien consommé : la même alerte passe dès que le plan visuel est confirmé.
        etat = {}
        evt = normalise()
        self.assertEqual(self._diffuse({"BTC": [evt]}, plan(confirmed=False), etat=etat)[0], 0)
        self.assertEqual(self._diffuse({"BTC": [evt]}, plan(), etat=etat)[0], 1)

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_or_short_envoye_si_dollar_haussier(self):
        n, envois = self._diffuse({"GOLD": [or_short()]}, plan_or_short(), dxy=DXY_HAUSSIER)
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100456"]))

    # DXY CONSULTATIF (Adel, 26 decembre) : le dollar est une confirmation complementaire,
    # jamais une condition obligatoire. Un dollar defavorable ne supprime plus l'entree OR.
    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_or_short_envoye_meme_si_dollar_baissier(self):
        n, envois = self._diffuse({"GOLD": [or_short()]}, plan_or_short(), dxy=DXY_BAISSIER)
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100456"]))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_or_long_envoye_meme_si_dollar_haussier(self):
        n, envois = self._diffuse({"GOLD": [or_long()]}, plan_or_long(), dxy=DXY_HAUSSIER)
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100456"]))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_or_envoye_meme_sans_dxy_frais(self):
        """Fail-closed supprime : plus de DXY du tout n'empeche plus une entree OR valide."""
        n, envois = self._diffuse({"GOLD": [or_short()]}, plan_or_short(), dxy=None)
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100456"]))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_or_long_envoye_si_dollar_baissier(self):
        n, envois = self._diffuse({"GOLD": [or_long()]}, plan_or_long(), dxy=DXY_BAISSIER)
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100456"]))

    def test_sortie_ne_passe_jamais_par_le_plan_visuel(self):
        sortie = normalise(event="SORTIE_LONG", entry=None, sl=None, tp=None)
        with mock.patch.object(ab, "niveaux_visuels_micropulse", wraps=ab.niveaux_visuels_micropulse) as porte:
            self._diffuse({"BTC": [sortie]}, plan(confirmed=False))
        porte.assert_not_called()


if __name__ == "__main__":
    unittest.main()
