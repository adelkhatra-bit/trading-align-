"""Adel, 27 décembre 19 h 53 : « sur le graphique, on a tout eu, et comment ça se fait que Telegram n'a pas eu de message »."""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import align_tableau_source as src
import test_parcours_entree as parcours

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


def texte(sym, mot, etat, zone, ent, note, sl, tps, top):
    return (f"🎯 ARRIVEE SUR ZONE — {mot} — {sym}{etat} · Zone  {zone}   (15 min) · Entree visee  {ent}   ({note}) · SL prevu  {sl} · TP 1 prevu  {tps[0]} · TP 2 prevu  {tps[1]}"
            f" · TP 3 prevu  {tps[2]} · TopStep  {top} · Declencheur  valide si cloture 1 min sous {ent}, entree a la cloture de cette bougie · Prix  {ent}, a 0.00 de la zone"
            " · Unites  5m ▲ · RSI  5 min 58, 15 min 62 · Avis  la 4 h est CONTRE, pas d'entree tant qu'elle ne change pas · Ce n'est PAS une entree : attends ENTRY READY.")


class Touchee(parcours.ParcoursEntree):
    @mock.patch.object(src, "sans_entree_possible", return_value=False)      # le texte reste vérifié ; l'envoi est coupé (test_messages_utiles)
    def test_annoncee_a_l_approche_puis_au_contact_btc_et_or(self, _):
        for tk, sym, sens, mot, bas, haut, zone, ent, val, sl, tps, top in (
                ("CRYPTO:BTCUSD", "BTCUSD", "SHORT", "VENTE (short)", 50029.09, 50200.99, "50029.09 - 50200.99", "50029.09", "50077.25", "50206.02", ("49762.16", "49623.21", "49460.55"), "entree 50370, SL 50500, TP 50060 / 49920 / 49755"),
                ("FOREXCOM:XAUUSD", "XAUUSD", "SHORT", "VENTE (short)", 3656.77, 3668.48, "3656.77 - 3668.48", "3656.77", "3657.90", "3669.60", ("3640.00", "3630.00", "3620.00"), "entree 3672.4, SL 3684.1, TP 3654.5 / 3644.5 / 3634.5")):
            avant = len(self.envois)
            self.alerte("ZONE_APPROCHEE", tk, self.T0 + 60_000, sens=sens, scenario="BTC-261227-1647", zone_low=bas, zone_high=haut, texte=texte(sym, mot, "", zone, ent, "bord de la zone", sl, tps, top))
            self.alerte("ZONE_APPROCHEE", tk, self.T0 + 2 * 60_000, sens=sens, scenario="BTC-261227-1900", zone_low=bas, zone_high=haut,
                        texte=texte(sym, mot, " · Etat  zone touchee", zone, val, "trait de validation", sl, tps, top))
            self.assertEqual(len(self.envois), avant + 2, self.envois[avant:])
            premier, second = self.envois[-2:]
            self.alerte("ZONE_APPROCHEE", tk, self.T0 + 3 * 60_000, sens=sens, scenario="BTC-261227-1901", zone_low=bas, zone_high=haut,
                        texte=texte(sym, mot, " · Etat  zone touchee", zone, val, "trait de validation", sl, tps, top))
            self.assertEqual(len(self.envois), avant + 2, "le meme contact ne part pas deux fois")
            self.assertIn("le prix se rapproche d’une zone de vente", premier)
            self.assertIn("le prix a touché une zone de vente", second)
            self.assertIn(f"📍 Entrée visée : {val} (trait de validation)", second)
            self.assertNotIn("Entrée possible seulement si le prix touche", second)
            self.assertIn("N'entre pas encore", second)
            self.assertIn("ZONE TOUCHÉE", second.split("\n")[0])
            self.assertIn("PRÉ-ALERTE", premier.split("\n")[0])
            rendu = src.rendu_telegram(second)
            self.assertIn("📈 <b>TradingView</b>", rendu)
            self.assertIn("🏦 <b>TopStep</b>", rendu)
            self.assertIn("price has touched a sell zone", src.en_anglais(second))


class Graphique(unittest.TestCase):
    def test_un_seul_message_par_contact_jamais_juste_apres_une_annonce(self):
        self.assertIn("if allumee and (not pContact or pGris or time - pVuT > 1800000) and not pRedit", PINE)      # la pre-alerte ne fait plus taire le contact
        self.assertEqual(PINE.count("f_texteZone("), 3)      # la definition, l'approche, le contact
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertNotIn("pTouchee", moteur)

    def test_la_zone_touchee_s_allume_sans_toucher_aux_entrees(self):
        bloc = PINE.split("il touche la zone, il s'allume ». La zone touchee s'eclaire")[1].split("color  cTr")[0]
        self.assertIn("if not gOn and pS == tS and pContact and na(pCas)", bloc)
        dessin = PINE.split("s'il casse la zone, le trade est annule")[1].split("il touche la zone, il s'allume")[0]
        self.assertIn("if voirZones and solide and bonneUT and vSens == 0", dessin)      # jamais en position
        self.assertIn("if tS != 0 and not na(tN)", dessin)
        self.assertIn("ZONE TOUCHEE", bloc)
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        for nom in ("pTouT", "pContact"):
            self.assertNotIn(nom, moteur)

    def test_une_zone_suivie_ne_peut_pas_etre_remplacee_par_une_zone_plus_proche(self):
        bloc = PINE.split("// Une AUTRE zone :", 1)[1].split("if pS != 0 and (pS == 1 ? low <= pH", 1)[0]
        self.assertIn("if pS == 0 and pCote != 0", bloc)
        self.assertNotIn("if pCote != 0 and (pS != pCote", PINE)

    def test_la_prealerte_verrouille_immediatement_sa_zone_pour_le_contact(self):
        suivi = PINE.split("// La zone annoncee en PRE-ALERTE devient immediatement", 1)[1].split("// Zone touchee, puis cassee", 1)[0]
        self.assertIn("if pS == 0 and zoneArrivee", suivi)
        for champ in ("pS := arrSens", "pB := arrBas", "pH := arrHaut", "pT := time"):
            self.assertIn(champ, suivi)

    def test_l_entree_affichee_est_unique_et_alignee_sur_le_type_de_zone(self):
        """HTF utilise le bord favorable ; tout OB conserve le milieu du plan executable."""
        self.assertIn("bool ob = not na(pr) ? array.get(zt, pr) < 0 : false", PINE)
        self.assertIn("float entPr = not na(pr) ? f_entreeZone(pb, ph, cote, ob) : na", PINE)
        self.assertIn("float prixZone = regEntree == 3 and not (cBloc or m1OBPlan) ? close : f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", PINE)
        self.assertNotIn("float entPr = cote == 1 ? ph : pb", PINE)
        self.assertNotIn("(trait de validation)", PINE)

    def test_touchee_sans_blocage_dit_le_prix_qui_valide(self):
        import test_trait_trop_loin as t
        for m, sens, bas, haut, sl, tps, _, _, pres in t.CAS:
            x = t.message(sens, bas, haut, sl, tps, pres, t.LIBRE, m, etat="\nEtat  zone touchee")
            self.assertIn(f"⏳ Pas encore validée : il faut une clôture 1 min {'au-dessus de' if sens == 'LONG' else 'sous'} {pres}.", x)
            self.assertIn("Not validated yet: it needs a 1 min close", src.en_anglais(x))


class News(unittest.TestCase):
    def test_une_news_btc_et_or_nomme_les_deux(self):
        import align_bot
        t = align_bot.titre_notification("🚨 NEWS DE DERNIÈRE MINUTE\nIran\nMarchés : BTC + Gold")
        self.assertIn("BTC", t)
        self.assertIn("GOLD", t)


if __name__ == "__main__":
    unittest.main()
