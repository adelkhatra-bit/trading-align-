"""Adel, 27 décembre 19 h 53 : « sur le graphique, on a tout eu, et comment ça se fait que Telegram n'a pas eu de message »."""
import sys
import unittest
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
    def test_annoncee_a_l_approche_puis_au_contact_btc_et_or(self):
        for tk, sym, sens, mot, bas, haut, zone, ent, val, sl, tps, top in (
                ("CRYPTO:BTCUSD", "BTCUSD", "SHORT", "VENTE (short)", 50029.09, 50200.99, "50029.09 - 50200.99", "50029.09", "50077.25", "50206.02", ("49762.16", "49623.21", "49460.55"), "entree 50370, SL 50500, TP 50060 / 49920 / 49755"),
                ("FOREXCOM:XAUUSD", "XAUUSD", "SHORT", "VENTE (short)", 3656.77, 3668.48, "3656.77 - 3668.48", "3656.77", "3657.90", "3669.60", ("3640.00", "3630.00", "3620.00"), "entree 3672.4, SL 3684.1, TP 3654.5 / 3644.5 / 3634.5")):
            avant = len(self.envois)
            self.alerte("ZONE_APPROCHEE", tk, self.T0 + 60_000, sens=sens, scenario="BTC-261227-1647", zone_low=bas, zone_high=haut, texte=texte(sym, mot, "", zone, ent, "bord de la zone", sl, tps, top))
            for fiche in self.etat["tableau_source"]["BTC" if "BTC" in tk else "GOLD"]["setups_arrivee"]:
                fiche[3] -= 31 * 60_000      # l'horloge du robot est réelle : la première annonce date de 31 minutes
            self.alerte("ZONE_APPROCHEE", tk, self.T0 + 60_000 + 31 * 60_000, sens=sens, scenario="BTC-261227-1900", zone_low=bas, zone_high=haut,
                        texte=texte(sym, mot, " · Etat  zone touchee", zone, val, "trait de validation", sl, tps, top))
            self.assertEqual(len(self.envois), avant + 2, self.envois[avant:])
            premier, second = self.envois[-2:]
            self.assertIn("le prix se rapproche d’une zone de vente", premier)
            self.assertIn("le prix a touché une zone de vente", second)
            self.assertIn(f"📍 Entrée visée : {val} (trait de validation)", second)
            self.assertNotIn("Entrée possible seulement si le prix touche", second)
            self.assertIn("N'entre pas encore", second)
            rendu = src.rendu_telegram(second)
            self.assertIn("📈 <b>TradingView</b>", rendu)
            self.assertIn("🏦 <b>TopStep</b>", rendu)
            self.assertIn("price has touched a sell zone", src.en_anglais(second))


class Graphique(unittest.TestCase):
    def test_un_seul_message_par_contact_jamais_juste_apres_une_annonce(self):
        self.assertIn("if not pContact and not zoneApprochee and (na(dejaDit) or time - dejaDit >= 1800000)", PINE)
        self.assertEqual(PINE.count("f_texteZone("), 3)      # la definition, l'approche, le contact
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertNotIn("pTouchee", moteur)


if __name__ == "__main__":
    unittest.main()
