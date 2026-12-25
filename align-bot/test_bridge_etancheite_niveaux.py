"""Etancheite du bridge : AUCUN niveau du graphique ne doit se perdre ni s'inventer.

Adel, 25 decembre : « Ne recalcule jamais Entry, SL ou TP pendant le transport. »

Les tests existants verifiaient les DEUX BOUTS separement : un grep dans le Pine
(« il envoie bien top_entry ») et un grep dans le bot (« il lit bien top_entry »).
Les deux passaient. Personne ne testait le MILIEU, et c'est la que les niveaux
disparaissaient. Ce fichier teste le transport lui-meme, valeur par valeur.
"""
import unittest

import align_tv_bridge as bridge


def plan_complet(**remplacements):
    """Un PLAN d'achat tel que le Pine l'envoie, avec TOUS ses niveaux."""
    base = {
        "source": bridge.SOURCE,
        "signal": "LONG",
        "confirmed": True,
        "strategy": "SCALPING",
        "entry": 100.0,
        "sl": 95.0,
        "tp1": 110.0,
        "tp2": 120.0,
        "tp3": 130.0,
        "top_entry": 113.6,
        "top_sl": 108.6,
        "top_tp1": 123.6,
        "top_tp2": 133.6,
        "top_tp3": 143.6,
    }
    base.update(remplacements)
    for cle, valeur in list(base.items()):
        if valeur is None:
            del base[cle]
    return base


class EtancheiteDesNiveaux(unittest.TestCase):
    def robot(self, **remplacements):
        return bridge._safe_robot(plan_complet(**remplacements), 100.0, 1_700_000_000_000)

    def test_le_troisieme_objectif_du_graphique_arrive_jusquau_bot(self):
        """Le Pine trace un TP 3 et l'envoie. Il ne doit pas disparaitre en route."""
        r = self.robot()
        self.assertEqual(r.get("tp3"), 130.0,
                         "le TP3 du graphique est perdu par le bridge : il ne sera jamais annonce")

    def test_les_prix_topstep_arrivent_jusquau_bot(self):
        """Adel, 25 decembre : « on leur donne le montant de top step ». L'indicateur
        les calcule ; le bridge doit seulement les transporter."""
        r = self.robot()
        for cle, attendu in (("top_entry", 113.6), ("top_sl", 108.6), ("top_tp1", 123.6),
                             ("top_tp2", 133.6), ("top_tp3", 143.6)):
            self.assertEqual(r.get(cle), attendu,
                             "{} est perdu par le bridge : la ligne TopStep ne peut jamais s'afficher".format(cle))

    def test_un_tp2_absent_ne_doit_jamais_etre_invente(self):
        """Quand le graphique n'affiche qu'un seul objectif, Telegram ne doit pas
        montrer un « TP2 » au prix exact du TP1. C'est un chiffre invente."""
        r = self.robot(tp2=None, tp3=None, top_tp2=None, top_tp3=None)
        self.assertIsNone(r.get("tp2"),
                          "le bridge invente un TP2 egal au TP1 : les abonnes voient un objectif qui n'existe pas")
        self.assertEqual(r.get("tp1"), 110.0, "le TP1 doit rester intact")

    def test_un_plan_a_un_seul_objectif_reste_valide(self):
        """Ne pas inventer le TP2 ne doit pas faire tomber le plan en WAIT."""
        r = self.robot(tp2=None, tp3=None, top_tp2=None, top_tp3=None)
        self.assertEqual(r.get("signal"), "LONG", "un plan a un seul objectif reste un plan")
        self.assertEqual(r.get("entry"), 100.0)

    def test_aucun_niveau_n_est_modifie_pendant_le_transport(self):
        """Regle d'Adel : le transport ne recalcule rien. Valeur pour valeur."""
        envoye = plan_complet()
        r = bridge._safe_robot(envoye, 100.0, 1_700_000_000_000)
        for cle in ("entry", "sl", "tp1", "tp2", "tp3",
                    "top_entry", "top_sl", "top_tp1", "top_tp2", "top_tp3"):
            self.assertEqual(r.get(cle), envoye[cle],
                             "{} a ete modifie pendant le transport".format(cle))

    def test_un_plan_vendeur_transporte_aussi_ses_niveaux(self):
        """Le short ne doit pas etre moins bien servi que le long."""
        r = bridge._safe_robot(plan_complet(
            signal="SHORT", entry=100.0, sl=105.0, tp1=90.0, tp2=80.0, tp3=70.0,
            top_entry=113.6, top_sl=118.6, top_tp1=103.6, top_tp2=93.6, top_tp3=83.6,
        ), 100.0, 1_700_000_000_000)
        self.assertEqual(r.get("signal"), "SHORT")
        self.assertEqual(r.get("tp3"), 70.0)
        self.assertEqual(r.get("top_tp3"), 83.6)


if __name__ == "__main__":
    unittest.main()
