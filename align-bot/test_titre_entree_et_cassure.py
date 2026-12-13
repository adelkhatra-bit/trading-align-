"""Demande d'Adel : le PREMIER mot d'une notification d'entrée est « ENTRÉE », puis LONG ou SHORT, puis « encore possible » si c'est le cas.
Et une alerte « BAISSE / HAUSSE EN COURS » (message seul, jamais une entrée) quand le marché casse le plus bas / plus haut des 3 dernières heures.

Défauts prouvés avant correction :
- « ENTRÉE ENCORE POSSIBLE » devenait « ℹ️ LONG ENTRÉE ENCORE » (sens en premier, phrase coupée, « détail dans le message »).
- « SNIPER VALIDÉ » (la vraie entrée avec SL/TP quand le détecteur local confirme) n'avait AUCUN titre : la notification montrait « 🔴 BTC ».
- Aucune alerte quand BTC cassait lentement son range vers le bas (ex. 09:45, 48 214 → 47 547)."""
import re
import unittest
from unittest.mock import patch

import align_bot as ab

NOW = 1_800_000_000


def mot_1(titre):
    """Premier mot de la ligne 1 du titre (sans l'emoji)."""
    ligne1 = titre.split("\n", 1)[0]
    return re.sub(r"^[^\w]+", "", ligne1).split(" ")[0]


def en_texte(t):
    return t if isinstance(t, str) else "\n".join(t)


class TitresEntreeClairs(unittest.TestCase):
    BASE = dict(m="BTC", ic="🟠", d=-1, profil="SCALP", ordre="vente", entree="47 892", za="47 880", zb="47 910",
                sl="48 705", tp1="46 266", tp="45 500", rr="2,0", rrp="2,5", ut_plan="M5", ut="M1/M3",
                rejets="rejet M1 ; mèche haute M3", horizon="2 h")

    def titre(self, kind, variante, anglais=False, **kw):
        with patch.object(ab, "_tournante", lambda etat, cle, longueur: variante % longueur):
            texte = en_texte(ab.texte_pine({}, dict(self.BASE, kind=kind, **kw), anglais))
        return ab.titre_notification(texte, anglais)

    def test_entree_normale_et_sniper_commencent_par_entree_short(self):
        for kind in ("pine_entry", "sniper"):
            for variante in range(3):
                with self.subTest(kind=kind, variante=variante):
                    t = self.titre(kind, variante)
                    self.assertEqual(t, "🔴 ENTRÉE SHORT\nBTC · entre maintenant")
                    self.assertEqual(mot_1(t), "ENTRÉE")

    def test_entree_sniper_achat_donne_entree_long(self):
        for variante in range(3):
            with self.subTest(variante=variante):
                t = self.titre("sniper", variante, d=1, ordre="achat")
                self.assertEqual(t, "🟢 ENTRÉE LONG\nBTC · entre maintenant")

    def test_sniper_avec_meche_dans_la_detection_n_est_pas_pris_pour_une_carte_meche(self):
        t = self.titre("sniper", 2)                    # le motif cite « mèche haute » : ce n'est pas la carte « MÈCHE HAUTE »
        self.assertNotIn("MÈCHE", t)
        self.assertTrue(t.startswith("🔴 ENTRÉE SHORT"))

    def test_anglais_entry_long_short(self):
        for kind in ("pine_entry", "sniper"):
            for variante in range(3):
                with self.subTest(kind=kind, variante=variante):
                    self.assertEqual(self.titre(kind, variante, anglais=True), "🔴 ENTRY SHORT\nBTC · enter now")

    def test_entree_encore_possible_long_et_short(self):
        for d, attendu in ((1, "🟢 ENTRÉE LONG\nBTC · encore possible"), (-1, "🔴 ENTRÉE SHORT\nBTC · encore possible")):
            with self.subTest(d=d):
                carte = ab.carte_suivi("BTC", "ENTRÉE ENCORE POSSIBLE",
                                       ["🕯 Prix actuel 47 850 : encore près de l'entrée du bot (47 800)", "✅ Le plan tient", "🛑 SL : 47 500"],
                                       "Entrer (bouton de suivi)", {"t": 0}, d=d)
                t = ab.titre_notification(carte)
                self.assertEqual(t, attendu)
                self.assertEqual(mot_1(t), "ENTRÉE")
                self.assertNotIn("ℹ️", t)
                self.assertNotIn("détail dans le message", t)

    def test_entree_encore_possible_anglais(self):
        carte = "🟢 LONG BTC - ENTRY STILL POSSIBLE\n\n✅ The plan holds\n🛑 SL: 47,500"
        self.assertEqual(ab.titre_notification(carte, True), "🟢 ENTRY LONG\nBTC · still possible")

    def test_trop_tard_et_prealerte_ne_commencent_jamais_par_entree(self):
        tard = ab.carte_suivi("BTC", "TROP TARD POUR ENTRER", ["📏 Prix trop loin de l'entrée 47 800"], "NE PAS ENTRER", {"t": 0}, d=1)
        self.assertEqual(ab.titre_notification(tard).split("\n")[0], "⌛ TROP TARD")
        pre = "🟡 ALIGN FAST — BTC PRÉALERTE MTF • tendance locale SHORT (6/11) — pas un signal Pine\n⏳ plan Pine M15 non confirmé"
        self.assertNotEqual(mot_1(ab.titre_notification(pre)), "ENTRÉE")


class CassureEnCours(unittest.TestCase):
    def barres(self, now, cloture=97.0, bas=96.5, haut=100.2, ouverture=100.0, age_cloture=120, en_formation=True):
        """30 bougies 15 min dans un range 99–101 ; la dernière bougie CLÔTURÉE est modifiée ; age_cloture = secondes depuis sa clôture.
        en_formation=True : la liste se termine par la bougie en formation (Gold) ; False : elle se termine par la bougie clôturée (Kraken/BTC)."""
        b = [{"t": now - age_cloture + 900 * (i - 29), "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5, "v": 1.0} for i in range(30)]
        b[-2] = dict(b[-2], o=ouverture, c=cloture, l=bas, h=haut)
        return b if en_formation else b[:-1]

    def etat_r(self, b15, now=NOW):
        return {"dirPlan": 1, "bull": 5, "bear": 2, "sens": 1, "pctH": 70, "strat": "", "dirs": [1] * 11, "dirW": 0, "atr": 2.0, "atr5": 1.0,
                "prix": 100.5, "comp": 0, "sqzs": [0] * 11, "b15": b15, "b5": b15, "b1h": b15, "b4h": b15,
                "m1": [{"t": now - 30, "o": 100, "h": 101, "l": 99, "c": 100.5}] * 5, "zone_pine": {"za": 98.0, "zb": 100.0, "zmil": 99.0},
                "ret_dir": 0, "ret_conf": False, "dirs_cloturees": [1] * 11}

    def lance(self, etat, b15, now=NOW, m="BTC", cle=None):
        with patch.object(ab, "cme_ouvert", return_value=True):
            return ab.evenements_pine(etat, m, self.etat_r(b15, now), etat.setdefault(m, {}) if cle is None else cle, now)

    def kinds(self, evs):
        return [e["kind"] for e in evs]

    def test_baisse_en_cours_sous_le_plus_bas_des_3_heures(self):
        etat = {}
        evs = self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, haut=100.2, ouverture=99.8))
        self.assertEqual(self.kinds(evs), ["cassure"])
        self.assertEqual(evs[0]["d"], -1)
        fr = en_texte(ab.texte_pine(etat, evs[0]))
        self.assertIn("BAISSE EN COURS", fr)
        self.assertIn("sous le plus bas des 3 dernières heures", fr)
        self.assertIn("Pas une entrée", fr)
        self.assertIn("aucun niveau", fr)
        self.assertIn("j'attends un rebond", fr)

    def test_hausse_en_cours_au_dessus_du_plus_haut(self):
        etat = {}
        evs = self.lance(etat, self.barres(NOW, cloture=102.0, bas=99.9, haut=102.3, ouverture=100.2))
        self.assertEqual(self.kinds(evs), ["cassure"])
        self.assertEqual(evs[0]["d"], 1)
        fr = en_texte(ab.texte_pine(etat, evs[0]))
        self.assertIn("HAUSSE EN COURS", fr)
        self.assertIn("au-dessus du plus haut des 3 dernières heures", fr)
        self.assertIn("j'attends un repli", fr)

    def test_jamais_une_entree_ni_des_niveaux(self):
        etat = {}
        ev = self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, haut=100.2, ouverture=99.8))[0]
        for anglais in (False, True):
            texte = en_texte(ab.texte_pine(etat, ev, anglais))
            titre = ab.titre_notification(texte, anglais)
            with self.subTest(anglais=anglais):
                self.assertNotIn("SL ", texte.replace("SL", "SL "))   # aucun SL
                self.assertFalse(re.search(r"\bTP\d?\b|\bSL\b", texte), texte)
                self.assertFalse(ab.est_entree(texte))
                self.assertNotEqual(mot_1(titre), "ENTRÉE")
                self.assertNotEqual(mot_1(titre), "ENTRY")

    def test_titres_francais_et_anglais(self):
        etat = {}
        baisse = self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, haut=100.2, ouverture=99.8))[0]
        hausse = self.lance({}, self.barres(NOW, cloture=102.0, bas=99.9, haut=102.3, ouverture=100.2))[0]
        self.assertEqual(ab.titre_notification(en_texte(ab.texte_pine(etat, baisse))), "📉 BAISSE EN COURS\nBTC · pas une entrée")
        self.assertEqual(ab.titre_notification(en_texte(ab.texte_pine(etat, hausse))), "📈 HAUSSE EN COURS\nBTC · pas une entrée")
        self.assertEqual(ab.titre_notification(en_texte(ab.texte_pine(etat, baisse, True)), True), "📉 DROP UNDER WAY\nBTC · not an entry")
        self.assertEqual(ab.titre_notification(en_texte(ab.texte_pine(etat, hausse, True)), True), "📈 RISE UNDER WAY\nBTC · not an entry")

    def test_btc_kraken_sans_bougie_en_formation_alerte_sur_la_derniere_cloturee(self):
        # Kraken retire la bougie en cours : la dernière bougie de la liste EST la dernière clôturée (indice -1, pas -2)
        etat = {}
        evs = self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8, en_formation=False))
        self.assertEqual(self.kinds(evs), ["cassure"])
        self.assertEqual(evs[0]["d"], -1)
        self.assertEqual(self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8, en_formation=False), NOW + 30), [])

    def test_meme_resultat_avec_ou_sans_bougie_en_formation(self):
        avec = ab.cassure_en_cours(self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8), NOW)
        sans = ab.cassure_en_cours(self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8, en_formation=False), NOW)
        self.assertEqual(avec, sans)
        self.assertIsNotNone(avec)

    def test_bougie_manquante_dans_la_fenetre_pas_d_alerte(self):
        b15 = self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8)
        del b15[-8]                                     # un trou de 15 min dans les 3 h : données incomplètes, on ne devine rien
        self.assertIsNone(ab.cassure_en_cours(b15, NOW))

    def test_dans_le_range_rien(self):
        self.assertEqual(self.lance({}, self.barres(NOW, cloture=99.4, bas=99.0, haut=100.8, ouverture=100.0)), [])

    def test_une_seule_fois_par_bougie(self):
        etat, b15 = {}, self.barres(NOW, cloture=98.0, bas=97.5, haut=100.2, ouverture=99.8)
        self.assertEqual(self.kinds(self.lance(etat, b15)), ["cassure"])
        self.assertEqual(self.lance(etat, b15, NOW + 20), [])
        self.assertEqual(self.lance(etat, b15, NOW + 40), [])

    def test_une_baisse_qui_continue_ne_repete_pas_a_chaque_bougie(self):
        etat = {}
        self.assertEqual(self.kinds(self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8))), ["cassure"])
        # bougie suivante, encore plus bas : même sens, moins de 3 h → rien
        self.assertEqual(self.lance(etat, self.barres(NOW + 900, cloture=97.0, bas=96.5, ouverture=98.0), NOW + 900), [])
        self.assertEqual(self.lance(etat, self.barres(NOW + 1800, cloture=96.0, bas=95.5, ouverture=97.0), NOW + 1800), [])
        self.assertEqual(self.lance(etat, self.barres(NOW + 10700, cloture=95.5, bas=95.0, ouverture=96.5), NOW + 10700), [])   # pas encore 3 h
        # 3 h plus tard : de nouveau possible
        self.assertEqual(self.kinds(self.lance(etat, self.barres(NOW + 10900, cloture=95.0, bas=94.5, ouverture=96.0), NOW + 10900)), ["cassure"])

    def test_sens_oppose_independant(self):
        etat = {}
        self.assertEqual(self.kinds(self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8))), ["cassure"])
        hausse = self.lance(etat, self.barres(NOW + 900, cloture=102.0, bas=99.9, haut=102.3, ouverture=100.2), NOW + 900)
        self.assertEqual(self.kinds(hausse), ["cassure"])
        self.assertEqual(hausse[0]["d"], 1)

    def test_bougie_perimee_apres_redemarrage_pas_d_alerte(self):
        # clôturée il y a 11 min : un message n'est plus d'actualité
        self.assertEqual(self.lance({}, self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8, age_cloture=660)), [])
        # clôturée il y a 9 min : encore valable
        self.assertEqual(self.kinds(self.lance({}, self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8, age_cloture=540))), ["cassure"])

    def test_position_suivie_pas_d_alerte(self):
        etat = {"BTC": {"trade": {"d": 1}}}
        self.assertEqual(self.lance(etat, self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8), cle=etat["BTC"]), [])

    def test_une_grosse_bougie_deja_annoncee_impulsion_ne_double_pas(self):
        etat = {}
        evs = self.lance(etat, self.barres(NOW, cloture=96.0, bas=95.8, haut=100.2, ouverture=100.0))
        self.assertEqual(self.kinds(evs), ["impulsion"])           # un seul message pour cette bougie
        # le délai du sens est tout de même armé : la bougie suivante, plus bas, ne relance pas « baisse en cours »
        self.assertEqual(self.lance(etat, self.barres(NOW + 900, cloture=95.0, bas=94.5, ouverture=96.0), NOW + 900), [])

    def test_fonction_pure_donnees_insuffisantes_ou_invalides(self):
        self.assertIsNone(ab.cassure_en_cours(self.barres(NOW)[:10], NOW))
        mauvais = self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8)
        mauvais[-2]["c"] = "n/a"
        self.assertIsNone(ab.cassure_en_cours(mauvais, NOW))
        mauvais[-2]["c"] = float("nan")
        self.assertIsNone(ab.cassure_en_cours(mauvais, NOW))

    def test_gold_ferme_aucune_alerte(self):
        with patch.object(ab, "cme_ouvert", return_value=False):
            etat = {}
            r = self.etat_r(self.barres(NOW, cloture=98.0, bas=97.5, ouverture=99.8))
            self.assertEqual(ab.evenements_pine(etat, "GOLD", r, etat.setdefault("GOLD", {}), NOW), [])

    def test_gabarits_fr_et_en_et_priorite_presents(self):
        self.assertIn("cassure", ab._PINE_TEXTES)
        self.assertIn("cassure", ab._PINE_TEXTES_EN)
        self.assertIn("cassure", ab._PINE_PRIO)


if __name__ == "__main__":
    unittest.main()
