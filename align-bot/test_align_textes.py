"""Parcours public : 100 % gratuit, aucun VIP payant, français et anglais complets, lien commercial toujours dit."""
import json, os, re, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab
import align_textes as tx

FRANCAIS = re.compile(r"[éèàçùêâîôû]|\b(le|les|des|une|avec|pour|sur|dans|tu|ton|tes|est|et|que|quel|commence|toutes?|aucune?|gratuit|marché)\b", re.I)


def boutons(kb):
    j = json.loads(kb)
    return [b for cle in ("keyboard", "inline_keyboard") for l in j.get(cle, []) for b in l]


class Parcours(unittest.TestCase):
    def setUp(self):
        self.envois = []
        p = mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **k: self.envois.append(k) or {"ok": True})
        p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(ab, "telegram", return_value={"ok": True})
        p.start(); self.addCleanup(p.stop)
        self.addCleanup(ab.LANG_EN.clear)

    def ecrire(self, texte, langue="fr", etat=None):
        etat = {} if etat is None else etat
        ab.traiter(etat, set(), [{"update_id": 1, "message": {"chat": {"id": 42, "type": "private"}, "text": texte,
                                                               "from": {"id": 42, "first_name": "Marie", "language_code": langue}}}])
        return etat

    def parcours(self):
        for t in ("/start", "/start vip", "/start topstep", "/start financeplus", tx.BOUTON_STATS, tx.BOUTON_COMPTE,
                  "🏆 Positions gagnantes", "❌ Positions perdantes", "🎙 Mes chaînes", tx.BOUTON_COMMENTATEUR, tx.BOUTON_ALERTES, "📡 Mes marchés", "🔴 Live"):
            self.ecrire(t)
        ab.accueil_liens({}, "42", "BOTH"); ab.refuser({}, "42")
        ab.menu_bot({}, "42")

    def test_plus_aucun_vip_ni_prix_dans_le_parcours(self):
        self.parcours()
        self.assertGreater(len(self.envois), 12)
        for k in self.envois:
            tout = k["text"] + " ".join(b["text"] for b in boutons(k.get("reply_markup") or "{}"))
            self.assertNotRegex(tout, r"VIP|49,90")

    def test_anglais_complet(self):
        ab.LANG_EN.add("42")
        etat = {"en": ["42"]}
        self.parcours()
        for k in self.envois:
            for ligne in ab.traduire(k["text"]).split("\n"):
                self.assertNotRegex(ligne.replace("🌐 Français", "").replace("ALIGN", ""), FRANCAIS, ligne)
            if k.get("reply_markup"):
                for b in boutons(ab.traduire_clavier(k["reply_markup"])):
                    self.assertNotRegex(b["text"].replace("🌐 Français", ""), FRANCAIS, b["text"])

    def test_lien_commercial_et_risque_toujours_dits(self):
        for t in (ab.texte_compte_finance(), ab.texte_compte_finance_court(), ab.PITCH_GRATUIT):
            self.assertIn(tx.PARTENAIRE, t)
            self.assertIn("Advertising", ab.traduire(t))
        for t in (ab.texte_compte_finance(), ab.texte_compte_finance_court()):
            self.assertRegex(t, "[Rr]isque de perte")

    def test_telephone_non_francophone_en_anglais_au_premier_start(self):
        self.assertIn("42", self.ecrire("/start", "en-GB")["en"])
        self.assertFalse(self.ecrire("/start", "fr").get("en"))
        self.assertFalse(self.ecrire("/start", "").get("en"))

    def test_boutons_anglais_ouvrent_la_meme_page(self):
        self.ecrire("🏦 Funded account")
        self.assertEqual(self.envois[-1]["text"], ab.texte_compte_finance_court())
        self.ecrire("🏆 Statistics")
        self.assertIn("STATISTIQUES ALIGN", self.envois[-1]["text"])

    def test_commentateur_un_clic_et_arret(self):
        for t in (tx.BOUTON_COMMENTATEUR, "🎙 Live commentator", "🎙 Mes chaînes", "/commentateur"):
            self.ecrire(t)
            self.assertEqual(self.envois[-1]["text"], tx.COMMENTATEUR)
            self.assertEqual([b.get("url") for b in boutons(self.envois[-1]["reply_markup"])][:2], [ab.LIENS_CHAINES["GOLD"], ab.LIENS_CHAINES["BTC"]])
        for t in (tx.BOUTON_ALERTES, "/stop"):
            self.ecrire(t)
            self.assertIn("botoff:x", self.envois[-1]["reply_markup"])

    def test_limites_telegram(self):
        for v in tx.DESCRIPTION_COURTE.values():
            self.assertLessEqual(len(v), 120)
        for v in tx.DESCRIPTION.values():
            self.assertLessEqual(len(v), 512)


if __name__ == "__main__":
    unittest.main()
