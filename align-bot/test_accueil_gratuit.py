"""Accueil gratuit (premier /start) : la pub ALIGN Gratuit et le choix BTC / Gold / les 2.

Le choix donne le lien de la chaîne du ou des marchés choisis, puis l'info de chaque marché,
dans un message séparé. Rien n'est envoyé sans demande : tout part d'un /start ou d'un bouton.
"""
import os, sys, json, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


def _start(uid=42, texte="/start"):
    return {"update_id": 1, "message": {
        "chat": {"id": uid, "type": "private"},
        "from": {"id": uid, "first_name": "Marie"},
        "text": texte}}


def _choix(data, uid=42):
    return {"update_id": 2, "callback_query": {
        "id": "cb1", "from": {"id": uid}, "data": data,
        "message": {"chat": {"id": uid, "type": "private"}, "message_id": 5}}}


def _boutons(message):
    markup = json.loads(message["reply_markup"])
    return [b for ligne in markup["inline_keyboard"] for b in ligne]


class AccueilGratuit(unittest.TestCase):
    def setUp(self):
        self.envoyes, self.visiteurs = [], []
        self.patches = [
            mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: self.envoyes.append((cid, kw)) or {"ok": True}),
            mock.patch.object(ab, "telegram", side_effect=lambda m, **kw: {"ok": True}),
            mock.patch.object(ab, "analyse_visiteur",
                              side_effect=lambda etat, cid, mq=None: self.visiteurs.append((str(cid), mq))),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_premier_start_visiteur_donne_pub_et_choix_sans_bonjour(self):
        etat = {}
        with mock.patch.object(ab, "TOUT_GRATUIT", False):
            ab.traiter(etat, set(), [_start()])
        self.assertEqual(len(self.envoyes), 2)
        self.assertEqual(self.envoyes[0][1]["reply_markup"], ab.CLAVIER_VISITEUR)
        pub = self.envoyes[1][1]
        self.assertIn("Bienvenue sur ALIGN\n🎁 100 % gratuit", pub["text"])
        self.assertNotIn("Bonjour", pub["text"])
        self.assertIn("TROIS ENDROITS, PAS PLUS", pub["text"])
        premiers = _boutons(pub)[:2]      # les commentateurs s'ouvrent directement, tout en haut
        self.assertEqual([b["url"] for b in premiers], [ab.LIENS_CHAINES["GOLD"], ab.LIENS_CHAINES["BTC"]])
        self.assertTrue(all("commentateur" in b["text"] for b in premiers))
        self.assertEqual(etat["accueil_gratuit_v1"], ["42"])

    def test_premier_start_abonne_recoit_le_clavier_abonne(self):
        etat = {}
        ab.traiter(etat, set(), [_start()])          # TOUT_GRATUIT par défaut : tout le monde a accès
        self.assertEqual(self.envoyes[0][1]["reply_markup"], ab.CLAVIER)

    def test_premier_start_ne_souscrit_a_aucun_marche(self):
        # Pull-only : l'accueil ne choisit pas de marché et n'inscrit personne au coach.
        etat = {}
        with mock.patch.object(ab, "TOUT_GRATUIT", False):
            ab.traiter(etat, set(), [_start()])
        self.assertNotIn("marches_par_chat", etat)
        self.assertFalse(etat.get("auto"))

    def test_start_repete_donne_le_menu_sans_nouvel_accueil(self):
        etat = {"accueil_gratuit_v1": ["42"]}
        demandes = ab.traiter(etat, set(), [_start()])
        self.assertEqual(len(self.envoyes), 1)
        self.assertIn("/boutons", self.envoyes[0][1]["text"])
        self.assertEqual(demandes, [])

    def test_ancien_accueil_bienvenue_pull_ne_revient_pas_en_double(self):
        # P2 Codex : une personne accueillie avant ce changement (marqueur bienvenue_pull_v1) reçoit le menu, pas la pub.
        etat = {"bienvenue_pull_v1": ["42"]}
        demandes = ab.traiter(etat, set(), [_start()])
        self.assertEqual(len(self.envoyes), 1)
        self.assertIn("/boutons", self.envoyes[0][1]["text"])
        self.assertEqual(demandes, [])

    def test_choix_les_2_donne_les_deux_liens_puis_les_deux_infos_pour_abonne(self):
        etat = {}
        demandes = ab.traiter(etat, set(), [_choix("choixcanal:BOTH")])
        liens = [b.get("url") for b in _boutons(self.envoyes[-1][1]) if b.get("url")]
        self.assertIn(ab.LIENS_CHAINES["BTC"], liens)
        self.assertIn(ab.LIENS_CHAINES["GOLD"], liens)
        self.assertEqual(demandes, [("42", "BTC"), ("42", "GOLD")])   # une analyse par marché, séparées

    def test_choix_btc_seul_ne_donne_que_le_lien_et_l_info_btc(self):
        etat = {}
        demandes = ab.traiter(etat, set(), [_choix("choixcanal:BTC")])
        liens = [b.get("url") for b in _boutons(self.envoyes[-1][1]) if b.get("url")]
        self.assertEqual(liens, [ab.LIENS_CHAINES["BTC"]])
        self.assertEqual(demandes, [("42", "BTC")])

    def test_visiteur_choix_les_2_recoit_l_info_par_marche_sans_analyse_complete(self):
        etat = {}
        with mock.patch.object(ab, "TOUT_GRATUIT", False):
            demandes = ab.traiter(etat, set(), [_choix("choixcanal:BOTH")])
        self.assertEqual(self.visiteurs, [("42", None)])   # analyse_visiteur sort BTC puis Gold, séparés
        self.assertEqual(demandes, [])

    def test_visiteur_choix_gold_recoit_l_info_gold_seulement(self):
        etat = {}
        with mock.patch.object(ab, "TOUT_GRATUIT", False):
            ab.traiter(etat, set(), [_choix("choixcanal:GOLD")])
        self.assertEqual(self.visiteurs, [("42", "GOLD")])

    def test_lien_compte_finance_ouvre_l_offre_et_pas_l_accueil(self):
        etat = {}
        ab.traiter(etat, set(), [_start(texte="/start topstep")])
        self.assertEqual(self.envoyes[-1][1]["text"], ab.texte_compte_finance_court())
        self.assertNotIn("accueil_gratuit_v1", etat)

    def test_refuser_garde_la_meme_pub_gratuite(self):
        ab.refuser({}, "42")
        self.assertEqual(self.envoyes[0][1]["text"], ab.ENTETE_SIGNAUX)
        self.assertIn("Bienvenue sur ALIGN\n🎁 100 % gratuit", self.envoyes[1][1]["text"])
        self.assertNotRegex(self.envoyes[1][1]["text"], "VIP|tu paies")


if __name__ == "__main__":
    unittest.main()
