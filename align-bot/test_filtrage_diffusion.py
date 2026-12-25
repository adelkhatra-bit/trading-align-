"""Diffusion vers les abonnes : une pre-entree par setup, une entree confirmee, rien d'autre.

Adel, 25 decembre, journal reel de ses alertes TradingView : 50 declenchements, dont
42 ZONE_APPROCHEE (84 %) pour UNE SEULE vraie entree. « J'arrete pas de recevoir des
notifications. C'est vraiment incoherent. »

Ce fichier verrouille la regle : le moteur continue de tout recevoir, seuls les abonnes
sont proteges du bruit. Une vraie entree n'est JAMAIS bloquee.
"""
import unittest

import align_tableau_source as S


def evenement(ev, **kw):
    base = {"marche": "BTC", "evenement": ev, "sens": "LONG",
            "recu_ms": 1_700_000_000_000, "id": ev + "-" + str(kw.pop("n", 0)),
            "atr15": 50.0, "texte": "ligne une · ligne deux"}
    base.update(kw)
    return base


class DiffusionFiltree(unittest.TestCase):
    def setUp(self):
        self.mem = {}
        self.t = 1_700_000_000_000

    def envoyer(self, evt, decalage_ms=0):
        ok, raison = S.decider(self.mem, evt, self.t + decalage_ms)
        if ok:
            S.valider_envoi(self.mem, evt, self.t + decalage_ms)
        return ok, raison

    # ─── le bruit disparait ───
    def test_une_seule_pre_entree_pour_la_meme_zone(self):
        """42 ZONE_APPROCHEE sur la meme zone ne doivent donner qu'UN message."""
        envoyes = 0
        for i in range(42):
            evt = evenement("ZONE_APPROCHEE", n=i, zone_low=49179.21, zone_high=49313.19)
            ok, _ = self.envoyer(evt, decalage_ms=i * 10_000)
            envoyes += 1 if ok else 0
        self.assertEqual(envoyes, 1, "la meme zone a ete annoncee {} fois".format(envoyes))

    def test_deux_zones_distinctes_donnent_deux_messages(self):
        """Le scenario reel d'Adel : zone A, zone B, puis A, B, A, B -> 2 messages, pas 6."""
        zones = [(49034.0, 49260.0), (49305.0, 49530.0)] * 3
        envoyes = 0
        for i, (bas, haut) in enumerate(zones):
            evt = evenement("ZONE_APPROCHEE", n=i, sens="LONG" if i % 2 == 0 else "SHORT",
                            zone_low=bas, zone_high=haut)
            ok, _ = self.envoyer(evt, decalage_ms=i * 660_000)
            envoyes += 1 if ok else 0
        self.assertEqual(envoyes, 2, "6 messages contradictoires attendus reduits a 2, obtenu {}".format(envoyes))

    def test_les_bords_qui_derivent_restent_la_meme_zone(self):
        """Les zones sont rebaties ; une derive cumulee de 9 points reste sous 0,25 ATR."""
        envoyes = 0
        for i in range(4):
            evt = evenement("ZONE_APPROCHEE", n=i, zone_low=49305.0 + 3 * i, zone_high=49530.0 + 3 * i)
            ok, _ = self.envoyer(evt, decalage_ms=i * 660_000)
            envoyes += 1 if ok else 0
        self.assertEqual(envoyes, 1, "la meme resistance a ete annoncee {} fois".format(envoyes))

    def test_deux_zones_distinctes_a_moins_d_un_atr_ne_sont_pas_fusionnees(self):
        """A 0,5 ATR d'ecart, deux bandes distinctes doivent toutes deux passer."""
        envoyes = 0
        for i, (bas, haut) in enumerate(((100.0, 110.0), (125.0, 135.0))):
            evt = evenement("ZONE_APPROCHEE", n=i, zone_low=bas, zone_high=haut, atr15=50.0)
            ok, _ = self.envoyer(evt, decalage_ms=i * 660_000)
            envoyes += 1 if ok else 0
        self.assertEqual(envoyes, 2, "les deux zones distinctes ont ete fusionnees : {}".format(envoyes))

    def test_les_informations_de_marche_ne_sont_plus_diffusees(self):
        """TENDANCE, ZONE, CASSURE_ZONE, CASSURE_HAUT/BAS : internes, jamais aux abonnes."""
        for ev in ("TENDANCE", "ZONE", "CASSURE_ZONE", "CASSURE_HAUT", "CASSURE_BAS"):
            ok, raison = S.decider({}, evenement(ev), self.t)
            self.assertFalse(ok, "{} est encore diffuse aux abonnes".format(ev))
            self.assertEqual(raison, "information_interne")

    def test_le_stop_suiveur_ne_part_pas_a_la_minute(self):
        """Un tick suffisait a declencher un message : jusqu'a 60 par heure."""
        envoyes = 0
        for i in range(10):
            evt = evenement("STOP_DEPLACE", n=i, stop_suiveur=49200.0 + i)
            ok, _ = self.envoyer(evt, decalage_ms=i * 60_000)
            envoyes += 1 if ok else 0
        self.assertLessEqual(envoyes, 3, "{} messages de stop en 10 minutes".format(envoyes))
        self.assertGreaterEqual(envoyes, 1, "le stop doit quand meme etre annonce")

    # ─── une vraie entree n'est JAMAIS bloquee ───
    def test_une_entree_passe_meme_apres_sa_pre_entree(self):
        self.envoyer(evenement("ZONE_APPROCHEE", n=1, zone_low=49179.0, zone_high=49313.0))
        ok, raison = self.envoyer(evenement("PLAN", n=2, entry=49300.0, sl=49100.0, tp1=49600.0),
                                  decalage_ms=60_000)
        self.assertTrue(ok, "une vraie entree a ete bloquee : {}".format(raison))

    def test_une_nouvelle_entree_passe_apres_une_sortie(self):
        self.envoyer(evenement("PLAN", n=1, entry=49300.0, sl=49100.0, tp1=49600.0))
        self.envoyer(evenement("PLAN_EFFACE", n=2), decalage_ms=60_000)
        ok, raison = self.envoyer(evenement("PLAN", n=3, entry=49300.0, sl=49100.0, tp1=49600.0),
                                  decalage_ms=180_000)
        self.assertTrue(ok, "l'entree suivante a ete bloquee : {}".format(raison))

    def test_une_entree_a_un_prix_different_passe_toujours(self):
        self.envoyer(evenement("PLAN", n=1, entry=49300.0, sl=49100.0, tp1=49600.0))
        ok, _ = self.envoyer(evenement("PLAN", n=2, entry=49300.5, sl=49100.0, tp1=49600.0),
                             decalage_ms=120_000)
        self.assertTrue(ok, "une entree a un prix different a ete prise pour un doublon")

    def test_les_evenements_de_gestion_passent_toujours(self):
        for ev, extra in (("TP1", {"tp1": 49600.0}), ("TP2", {"tp2": 49700.0}),
                          ("PLAN_EFFACE", {}), ("RETOURNEMENT", {})):
            ok, raison = S.decider({}, evenement(ev, **extra), self.t)
            self.assertTrue(ok, "{} ne passe plus : {}".format(ev, raison))

    # ─── le texte vu par l'abonne ───
    def test_la_pre_entree_n_affiche_aucun_niveau_officiel(self):
        """Adel : pas de faux Entry/SL/TP presente comme un plan confirme."""
        evt = evenement("ZONE_APPROCHEE", zone_low=49179.21, zone_high=49313.19,
                        texte="🔭 ZONE APPROCHEE · PREVU · Entree 49305 · PREVU · Stop 49580 · PREVU · TP 1 49100")
        lignes = S._lignes_message(evt)
        joint = " ".join(lignes)
        self.assertNotIn("PREVU", joint, "les niveaux PREVUS sont encore montres a l'abonne")
        self.assertNotIn("ENTRY READY", joint, "une pre-entree ne doit jamais dire ENTRY READY")
        self.assertIn("49179.21", joint, "la zone doit rester visible")

    def test_une_pre_entree_garde_toujours_son_avertissement(self):
        """Une pre-entree est diffusee : elle doit TOUJOURS dire de ne pas entrer,
        meme quand le graphique envoie un texte de plusieurs lignes."""
        for ev, extra in ((S.ZONE_APPROCHEE, {"zone_low": 1.0, "zone_high": 2.0}),
                          (S.PREPARATION, {})):
            lignes = S._lignes_message(evenement(ev, texte="ligne une · ligne deux · ligne trois", **extra))
            joint = " ".join(lignes).lower()
            self.assertIn("attends", joint, "{} ne porte plus son avertissement".format(ev))
            self.assertNotIn("entry ready", joint, "{} ressemble a une entree confirmee".format(ev))

    def test_la_zone_approchee_n_est_pas_annoncee_comme_touchee(self):
        lignes = S._lignes_message(evenement("ZONE_APPROCHEE", zone_low=1.0, zone_high=2.0))
        self.assertNotIn("TOUCHÉE", " ".join(lignes).upper(),
                         "une zone seulement approchee est annoncee comme touchee")

    # ─── le moteur ne perd rien ───
    def test_la_liste_des_evenements_reste_complete(self):
        """Le moteur, l'agenda et les statistiques continuent de tout recevoir."""
        for ev in ("TENDANCE", "ZONE", "CASSURE_ZONE", "ZONE_APPROCHEE", "CASSURE_HAUT", "CASSURE_BAS"):
            self.assertIn(ev, S.EVENEMENTS, "{} a disparu de la liste du moteur".format(ev))


if __name__ == "__main__":
    unittest.main()


class ZoneReelleDAdel(unittest.TestCase):
    """Ses 4 vraies alertes du 25 decembre 22 h, prix BTC 49 437,42.

    La MEME bande 49329.65-49473.57 annoncee en SHORT puis en LONG, et le prix
    deja DEDANS. « Il m'a marque zone de support, point d'entree. On est loin
    de la zone, je comprends plus rien. »
    """

    def test_la_meme_bande_dans_les_deux_sens_ne_part_qu_une_fois(self):
        mem, t = {}, 1_700_000_000_000
        reelles = [("SHORT", 49329.65, 49473.57),
                   ("LONG", 49179.21, 49313.19),
                   ("SHORT", 49502.35, 49646.85),
                   ("LONG", 49329.65, 49473.57)]
        envoyes = []
        for i, (sens, bas, haut) in enumerate(reelles):
            evt = evenement(S.ZONE_APPROCHEE, n=i, sens=sens, zone_low=bas,
                            zone_high=haut, atr15=148.6)
            ok, _ = S.decider(mem, evt, t + i * 240_000)
            if ok:
                S.valider_envoi(mem, evt, t + i * 240_000)
                envoyes.append((sens, bas))
        self.assertNotIn(("LONG", 49329.65), envoyes,
                         "la bande annoncee en SHORT repart en LONG : la contradiction d'Adel")
        self.assertLessEqual(len(envoyes), 3, "trop de messages : {}".format(envoyes))

    def test_une_vraie_entree_garde_son_sens(self):
        """Retirer le sens des ZONES ne doit pas melanger deux entrees opposees."""
        mem, t = {}, 1_700_000_000_000
        achat = evenement(S.PLAN, n=1, sens="LONG", entry=49300.0, sl=49100.0, tp1=49600.0)
        vente = evenement(S.PLAN, n=2, sens="SHORT", entry=49300.0, sl=49500.0, tp1=49000.0)
        ok1, _ = S.decider(mem, achat, t); S.valider_envoi(mem, achat, t)
        ok2, raison = S.decider(mem, vente, t + 120_000)
        self.assertTrue(ok1)
        self.assertTrue(ok2, "une vente a ete prise pour un doublon d'achat : {}".format(raison))
