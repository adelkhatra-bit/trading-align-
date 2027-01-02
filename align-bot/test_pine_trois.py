"""Adel, 1er janvier 2027 : trois indicateurs identiques (GOLD, BTC, DOLLAR), reglages separes, rien de perdu, moteur inchange."""
import hashlib
import random
import random
import re
import unittest
from pathlib import Path

import pine_trois as p
from pine_construire import nu
from test_script_taille import mots

V64 = p.OFFICIEL.read_text(encoding="utf-8")

MOTEURS = {'GOLD': 'db98049109c45dc6', 'BTC': '9130836b8edd15e6', 'DOLLAR': '6e93c9f546e84b7d'}


class TroisTableaux(unittest.TestCase):
    def test_sans_les_dessins_c_est_l_officielle_au_caractere_pres(self):
        for m in p.MARCHES:
            self.assertEqual(p.sans_ajouts(p.complet(m), m), p.court(V64))

    def test_l_ecriture_courte_ne_change_aucun_texte(self):
        """f_deux et f_de, redeplies par leur definition, redonnent la v64 (un double espace entre deux operations mis a part)."""
        s = p.court(V64).replace(p.COURT, "").replace(p.ENVOI, "")
        s = re.sub(r'(?m)^( *)f_info\((\w+), ((?:[^",()]|"[^"]*"|\([^()]*\))+), (.*)\)$', r"\1alert(f_bip(\2, f_jbase(\3) + \4 + f_jtexte(\2)), alert.freq_once_per_bar_close)", s)
        s = re.sub(r"f_deux\((\w+)\)", r"f_px(\1) + f_bipTop(\1)", s)
        s = re.sub(r"f_de\(([\w.]+), ([\w.]+)\)", r'f_px(\1) + " - " + f_px(\2)', s)
        s = re.sub(r"f_jsuivi\(scenSuivi, (\w+)\)", r"f_jscen(scenSuivi) + f_jsens(\1) + f_jpos()", s)
        s = re.sub(r"f_jss\((\w+), (\w+)\)", r"f_jscen(\1) + f_jsens(\2)", s)
        for nom, a, v in p.COTES:
            s = re.sub(rf"{nom}\((\w+)\)", rf'(\1 == 1 ? "{a}" : "{v}")', s)
        self.assertEqual(s, V64.replace("f_px(aEnt)  + f_bipTop(aEnt)", "f_px(aEnt) + f_bipTop(aEnt)"))

    def test_les_trois_sont_identiques_sauf_nom_et_marche(self):
        def neutre(m):
            return p.complet(m).replace(f"TABLEAU {m}", "TABLEAU X").replace(f'"{p.MARCHES[m]}")\n    runtime.error', '"X")\n    runtime.error')
        self.assertEqual(neutre("GOLD"), neutre("BTC"))
        self.assertEqual(neutre("GOLD"), neutre("DOLLAR"))

    def test_le_robot_reconnait_la_version_installee(self):
        v = (Path(p.__file__).parent / "pine" / "VERSION_INSTALLEE").read_text().strip()
        for m in p.MARCHES:
            self.assertIn(f'VERSION_MOTEUR = "{v}"', p.complet(m))

    def test_les_ajouts_n_annoncent_jamais_une_entree_ni_une_sortie(self):
        """Le scenario attendu est une pre-alerte, le direct un commentaire : PLAN, TP, stop et sortie restent au moteur."""
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        self.assertEqual(sorted(re.findall(r'f_jbase\("(\w+)"\)', ajoute)), ["PREPARATION", "PREPARATION", "PROGRESSION"])
        self.assertEqual(ajoute.count("alert("), 3)
        self.assertNotIn("attends", "".join(re.findall(r'"[^"]*"', ajoute)))      # le robot ajoute alors lui-meme sa phrase de securite

    def test_le_moteur_ne_lit_aucune_variable_du_scenario(self):
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        noms = set(re.findall(r"(?m)^(?:var )?(?:int|float|bool|string) +(\w+)", ajoute))
        noms |= {n.strip() for ligne in re.findall(r"(?m)^\[([^\]]+)\] = ", ajoute) for n in ligne.split(",") if n.strip() != "_"}
        self.assertIn("scE", noms)
        code = nu(V64)      # ni commentaires ni textes
        for nom in noms:
            self.assertIsNone(re.search(rf"\b{nom}\b", code), nom)

    def test_topstep_dans_le_scenario_et_dans_tout_le_suivi(self):
        s = p.complet("BTC")
        for x in ('b += array.get(array.from("entrée ", ", SL ", ", TP ", " / ", " / "), i) + f_top(v)', 'f_deux(float v) => f_px(v) + f_bipTop(v)', 'f_deux(cible)', '"\\nStop en place  " + f_deux(stopEff)'):
            self.assertIn(x, s)

    def test_un_seul_tableau_et_le_repli_est_anticipe(self):
        """Adel, 1er janvier 2027, 12 h 34 : « pourquoi tu as cree un tableau supplementaire ? »."""
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        self.assertNotIn("table.new", ajoute)
        for x in ("POSSIBLE", "EN COURS", "mvPret", "mvCasse", "table.cell_set_text(t, 0, 1, entV"):
            self.assertIn(x, ajoute)

    def test_un_seul_niveau_affiche_attendu_touche_et_annonce(self):
        """13 h 47 : « une notification sur retest short et il n'est meme pas venu le toucher »."""
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        for x in ("high >= rtS[1] - 0.05 * atr15 and close <= rtS[1] + slMax ? -1 : low <= rtL[1] + 0.05 * atr15 and close >= rtL[1] - slMax ? 1 : 0", "scP := scS == 1 ? rtL[a] : rtS[a]", "array.from(scP, scSL", "f_marque(rtS,", "f_marque(rtL,"):
            self.assertIn(x, ajoute)

    def test_le_declencheur_est_sur_la_zone(self):
        """13 h 31 : le declencheur SHORT etait dessine sous le prix, loin de la zone."""
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        self.assertIn('string scCl = "cloture 1 min " + (scS == 1 ? "au-dessus de " : "sous ") + f_px(scTv)', ajoute)
        self.assertIn("math.min(scP, nz(cP, scP)) : math.max(scP, nz(cQ, scP))", ajoute)
        self.assertIsNone(re.search(r"\bscV\b", ajoute))

    def test_retest_du_bon_cote_de_la_bougie_et_fige_a_sa_zone(self):
        """13 h 36 : « c'est pas normal que le retest short soit en dessous des bougies » ; 19 h 07 : « j'ai l'impression qu'il suit la bougie, il faut
        le garder au bon endroit ». Meme regle que f_cible, rejouee sur des zones et un prix au hasard, long et short."""
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        for x in ("float lim = ref - s * avance", "float v = s == 1 ? (hx < lim ? hx : bx < lim ? bx : na) : bx > lim ? bx : hx > lim ? hx : na", "(v - nz(r, v - s)) * s > 0",
                  "if na(k.r) or (k.r - ref) * s > 0 or math.abs(close - k.r) > 1.5 * atr15 or not array.includes(bb, k.b)\n        k := Niv.new(b, h, n, u, r + s * avance, q + s * avance)",
                  "rtL, rtL2] = f_cible(1, math.min(low, low[1]))", "rtS, rtS2] = f_cible(-1, math.max(high, high[1]))", "(r - v) * s >= avance and (v - nz(q, v - s)) * s > 0"):
            self.assertIn(x, ajoute)
        hasard, atr, avance, changements, bougies = random.Random(1), 10.0, 2.5, 0, 0
        for _ in range(60):
            zones = [(b, b + hasard.uniform(0.5, 12)) for b in (hasard.uniform(20, 180) for _ in range(14))]
            prix, fige, avant = 100.0, {1: None, -1: None}, None
            for _ in range(200):
                prix += hasard.gauss(0, 1.5)
                bas, haut = prix - hasard.uniform(0, 1), prix + hasard.uniform(0, 1)
                for s in (1, -1):
                    extreme = (bas, haut)[s == -1]
                    ref = extreme if avant is None else (min if s == 1 else max)(extreme, avant[s == -1])
                    lim = ref - s * avance
                    bords = [pres if (lim - pres) * s > 0 else loin for b, h in zones for pres, loin in [(h, b) if s == 1 else (b, h)] if (lim - loin) * s > 0 or (lim - pres) * s > 0]
                    k = fige[s]
                    if k is None or (k - ref) * s > 0 or abs(prix - k) > 1.5 * atr:
                        fige[s] = (max if s == 1 else min)(bords) + s * avance if bords else None
                        changements += k is not None and fige[s] != k
                    else:
                        self.assertEqual(fige[s], k)
                    if fige[s] is not None:
                        self.assertLessEqual((fige[s] - ref) * s, 1e-9)      # long sous la bougie, short au-dessus, toujours
                    bougies += 1
                avant = (bas, haut)
        self.assertLess(changements / bougies, 0.1)

    def test_prix_attendu_avec_le_sens_et_dollar_en_information(self):
        """14 h 30 : « mettre le prix attendu, un long ou un short, a cote du prix » ; le dollar « sert uniquement a avoir des confirmations pour le Gold »."""
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        for x in ('"Prix, " + (scAs == 0 ? scMot : scAs == 1 ? "LONG" : "SHORT") + " attendu"', 'f_px(close) + " → " + f_px(array.get(scPx, 0))', 'request.security(estOr ? "TVC:DXY" : syminfo.tickerid, "15", [close, 100 * (close / close[4] - 1), time])'):
            self.assertIn(x, ajoute)
        for m in p.MARCHES:
            s = p.final(m)
            self.assertLessEqual(s.count("request.security("), 40)
            self.assertEqual(len([l for l in s.split("\n") if "dxS" in l and not l.startswith(("int dxS", "string dol", "string scDol"))]), 0)      # aucun filtre ne le lit

    def test_la_zone_suivante_touchee_pendant_la_pause_est_donnee(self):
        """1er janvier, 13 h 47 - 13 h 48 : 49312.90 casse, 49199.06 touche a 49205.65 ; le long etait cache par la pause de 3 minutes."""
        ajoute = "".join(texte for _, texte, _ in p.AJOUTS)
        self.assertIn("        if scE <= 1 or tch != 0 and (scE == 5 or tch != scS or (scP - (tch == 1 ? rtL[1] : rtS[1])) * scS > 0.25 * atr15)", ajoute)
        self.assertNotIn("if scE != 5 and (tch", ajoute)
        self.assertIn("scBip := na", ajoute)
        self.assertIn("scP != scP[1]", ajoute)

    def test_pas_de_retest_annonce_quand_les_trois_rsi_poussent(self):
        self.assertIn("bool scNeuve = scK < 3 and (scE == 1 and", p.complet("BTC"))

    def test_un_seul_plan_a_la_fois(self):
        """15 h 18 : « pourquoi il y a des doubles SL, des deux cotes ? »."""
        for m in ("BTC", "GOLD"):
            t = p.complet(m)
            self.assertNotIn("scLibre", t)
            self.assertEqual(t.count("scAs := cote"), 1)
            self.assertIn("if teO or scVif and scAs == 0 and scPres", t)      # trace
            self.assertIn("            if scAs == 0 and scPres\n                table.cell_set_text", t)      # tableau
            self.assertIn('scAs != -scS ? nivTx : "📌 Plan ALIGN : "', t)      # Telegram : memes niveaux, jamais ceux du sens contraire
            self.assertIn("scPs = scAs == 0 ? array.from(scP, scSL, scT1, scT2, scT3) : scAn", t)

    def test_entree_test_breaker_block_a_part(self):
        """17 h 49 : order block casse, structure cassee, retest, RSI. Or jamais contre la 4 h ; comptee a part, jamais un PLAN ; un seul trace."""
        for m in ("BTC", "GOLD"):
            t = p.complet(m)
            i = t.index("// ═══ ENTREES TEST ═══")
            bloc = t[i:t.index("string teNom", i)]
            for x in ("time >= debutTest and teD != 0 and vSens == 0 and not gOn and not ferme and (estBtc or d240 != -teD)",
                      "z.m := z.m or z.c > 0 and ms == -z.s and bN - z.c <= 20",      # cassure puis structure
                      "if (s == 1 ? suB : suH) >= z.t - 5",      # RSI en surcharge au contact
                      "if (close - pres) * s > 0 and (close - open) * s > 0"):      # bougie de confirmation
                self.assertIn(x, bloc)
            self.assertLess(bloc.index("if st or ferme"), bloc.index("teL := teS == 1 ? math.max(teL, teE, teQb)"))      # stop juge avant d'etre deplace
            self.assertNotIn("alert(", bloc)
            self.assertIn("if not teO and not (scCote == -cote and math.abs(close - scNiv) < math.abs(close - (cote == 1 ? ph : pb))) and not na(pr) and nz(d240) != -cote", t)
            self.assertIn('barstate.isconfirmed and (not teO or scInv) and teM == ""', t)
            self.assertLess(t.index("var bool  teO"), t.index("if not teO and not (scCote"))

    def test_les_trois_tableaux_ne_portent_aucune_entree_test(self):
        """17 h 37 : « que tu me laisses mon visuel a moi, comme c'etait avant ». Les TEST vivent dans ALIGN ESSAIS, le reglage de mesure restait ; retire le 2 janvier avec son accord."""
        for m in p.MARCHES:
            s = p.final(m)
            self.assertIsNone(re.search(r"\bte[A-Z]\w*|🧪|Entrees TEST", s))

    def test_le_sens_attendu_suit_le_niveau_qui_arrive(self):
        """17 h 08 : « il met long attendu alors qu'on arrive dans une zone de retest short ». Regle symetrique, une pre-alerte par sens et par 20 minutes."""
        for m in p.MARCHES:
            t = p.complet(m)
            self.assertIn("float autre = scS == 1 ? rtS : rtL", t)
            self.assertIn("scOk and mvV == scS and loinS > atr15 and math.abs(close - autre) < atr15 ? 0", t)
            self.assertIn("time - (scS == 1 ? scPreL : scPreS) >= 1200000", t)
            self.assertIn('in teM == "" ? scPs : scPx', t)      # le message du sens contraire porte SES niveaux, pas ceux du TEST ouvert

    def test_rejet_confirme_et_repli_rassurant(self):
        """17 h 41 a 17 h 44 : le rejet short garde la main sur un long tout proche, le retournement est annonce, le repli est explique sans promesse."""
        for m in p.MARCHES:
            t = p.complet(m)
            self.assertIn("if scOk and scE < 4 and tch == -scS and time - scT < 3600000 and math.abs(scP - (tch == 1 ? rtL[1] : rtS[1])) < atr15\n            tch := 0", t)
            self.assertIn('"Le marche se retourne a la " + (scS == 1 ? "HAUSSE" : "BAISSE")', t)
            self.assertIn('"CONSERVE, SIMPLE REPLI"', t)
            self.assertIn("tant que le SL n'est pas touche", t)
            self.assertNotIn("teJ", t)      # la mesure vit dans la page d'essais
            for interdit in ("il va aller", "ira au TP", "garanti"):
                self.assertNotIn(interdit, "".join(x for _, x, _ in p.AJOUTS).lower())

    def test_couleurs_et_cote_de_la_bougie(self):
        """18 h 29 : LONG en vert, SHORT en rouge, jamais melanges ; retest short au-dessus de la bougie, retest long en dessous."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertIn("= f_cible(1, math.min(low, low[1]))", t)
            self.assertIn("= f_cible(-1, math.max(high, high[1]))", t)
            self.assertIn("table.cell_set_bgcolor(t, 0, 2 + DECAL, scS == 1 ? #1b8f5a : #c0392b)", t)
            self.assertIn("color cP2 = i == 5 ? color.aqua : i == 6 ? color.orange : i == 1 ? #b8560b : i == 0 and scE > 1", t)
            self.assertNotIn("mvC ? #b8560b", t)

    def test_repli_probable_dessine_sans_rien_toucher(self):
        """19 h 34 : « juste le voir visuellement, sans toucher ce qu'il y a deja ». Ni entree, ni alerte, ni message ne le lisent, long comme short."""
        for m in p.MARCHES:
            t = p.final(m)
            i = t.index("float rpH = ta.highest(90)"); j = t.index("// Alerte et Telegram : un scenario est annonce une fois", i)
            self.assertNotIn("alert(", t[i:j])
            self.assertNotIn("f_info(", t[i:j])
            self.assertIsNone(re.search(r"\brp[HLNESXMKRDY]\b", t[:i] + t[j:]))
            self.assertIn("rpM := (rpH + rpL) / 2", t[i:j])
            self.assertIn("(rpK >= 2 or scE % 4 > 1 and rpN == -scS and scK > 0 and math.max(rpA, rpB) >= -5 or rpN == vSens and rpK > 0) and rpH - rpL >= atr15", t[i:j])      # surcharge, retest touche, position
            self.assertIn("line.new(bar_index + 1, rpM, bar_index + 44, rpM", t[i:j])      # 19 h 57 : au bord, jamais sur les bougies

    def test_un_plan_loin_du_prix_n_est_plus_montre(self):
        """18 h 51, 19 h 34 et 19 h 48 : le point d'entree et les TP se voient a l'approche, pas quand le prix est loin ou reparti."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            self.assertIn("bool  scPres = scVu\n", t)
            self.assertIn("if scFix and (scE == 1 or scPres)\n", t)
            self.assertIn("scVu := scFix and (scVu or scE < 3 and math.abs(lo) <= scLoin and (close - array.get(gel, 2)) * scS < 0) and (scE == 1 or lo <= (scOk ? 2 * avance : scLoin))", t)
            self.assertIn("int   pP = (close - pC) * pS > atr15 or time - pCas > 3600000 ? 0 : pS", t)

    def test_le_moteur_ne_change_pas_sans_le_dire(self):
        """Empreinte du moteur. Dollar : celle d'avant. BTC et or : celle du 1er janvier 2027, 22 h, avec le breaker block voulu par Adel."""
        for m, attendu in MOTEURS.items():
            s = p.final(m)
            bloc = re.sub(r"(?m)^voirTour +=.*\n", "", s[:s.index("\nEtat lu = ")])      # un reglage d'affichage, pas le moteur
            self.assertEqual(hashlib.sha256(bloc.encode()).hexdigest()[:16], attendu, m)

    def test_le_plan_du_retest_a_le_dessin_du_plan_de_l_or(self):
        """20 h 14 et 21 h 04 : l'entree donnee par le tableau est tracee, avec le meme dessin que le plan prevu de l'or ."""
        for m in p.MARCHES:
            t = p.final(m)
            trace = t[t.index("\n    if scPres\n") + 1:t.index("if barstate.islast and bonneUT and voirScen\n")]
            self.assertIn('"A SURVEILLER", "SL", "TP 1", "TP 2", "TP 3")', t)
            self.assertIn("color cP2 = i == 5 ? color.aqua : i == 6 ? color.orange : i == 1 ? #b8560b : i == 0 and scE > 1", trace)
            self.assertIn("line.new(bar_index - 50, v, bar_index + 30, v, color=cP2, width=i == 1 ? 3 : i == 0 ? (scE > 1", trace)
            self.assertIn('" prevu\\n" + ' + ("calc.f_px(v)" if m == "DOLLAR" else "f_trio(v)"), trace)
            self.assertNotIn("RETEST", "".join(re.findall(r'"[^"]*"', trace)))
            self.assertIn("            if scPres\n                table.cell_set_text(t, 0, i + 3 + DECAL, array.get(scMots, i) + \" prevu\")", t)
            self.assertIn("f_loin(float v) => na(v) or math.abs(v - scP) > 6 * atr15", t)
            self.assertIn("    for [i, v] in scPx\n        if scFix and not na(v)\n            a += ", t)      # Telegram : les memes TP, pas plus

    def test_un_seul_sl_serre_pre_alerte_et_entree(self):
        """21 h 21 et 21 h 25 : « resserre a fond les SL », « max 50 EUR ». 50 points sur le BTC, 5 sur l'or, jamais plus d'un demi ATR 15 min."""
        for m, n in (("BTC", 50), ("GOLD", 5), ("DOLLAR", 50)):
            t = p.final(m)
            self.assertIn(f"float slMax  = math.min({n}, 2 * avance)", t)
            self.assertIn("float scSL = scP - scS * slMax\n", t)
            self.assertIn("(close - array.get(gel, 1)) * scS < 0 or", t)
            self.assertEqual('etat.bk ? ",\\"ob\\":true"' in t, m != "DOLLAR")      # le robot refuse sinon un SL de moins d'un ATR sur l'or

    def test_aucune_entree_btc_a_plus_de_50_points(self):
        """22 h 18 : plan LONG 48026 avec un SL a 755 points. Toute entree du moteur BTC, et son plan prevu, passent par la meme limite."""
        b, g = p.final("BTC"), p.final("GOLD")
        cap = "        gStop := pEnt - pSens * math.min(math.abs(pEnt - pStop), 50, 0.5 * atr15)\n"      # des la pre-alerte : a l'entree, le SL est deja celui annonce
        self.assertIn(cap, b)
        self.assertIn("array.push(prS, ex - sx * math.min(math.abs(ex - sl), 50, 0.5 * atr15))", b)
        self.assertNotIn("math.min(math.abs(pEnt - pStop)", g)
        self.assertIn("array.push(prS, sl)", g)

    def test_pas_d_entree_tant_que_3_et_5_min_sont_contre(self):
        """22 h 42 : « regarde le point d'entree si tu es d'accord ». LONG valide a 47997 pendant que 3 et 5 min baissaient."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            self.assertIn("            if cE == 2 and d3 != -cS and d5 != -cS and bon == cS and (cBloc or", t)
            self.assertIn("if mN >= 2 and rsiOk and d3 != -zs and d5 != -zs and", t)
            self.assertLess(t.index("[d3, rsi3, rt3, bg3, m3, fg3] = request"), t.index("if cE == 2 and d3"))      # lu avant d'etre utilise

    def test_long_jamais_en_haut_short_jamais_en_bas_et_macd(self):
        """23 h 20 : « que le point d'entree se valide jamais au-dessus des bougies, surtout pour un long ». Les trois portes d'entree du moteur."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            self.assertIn("int bon = mcd > mcd[1] and close <= mil ? 1 : mcd < mcd[1] and close >= mil ? -1 : 0", t)
            for porte in ("d5 != -cS and bon == cS and", "d5 != -zs and bon == zs and", "if pris and bon == s and"):
                self.assertEqual(t.count(porte), 1, porte)
            self.assertLess(t.index("int bon = "), t.index("bon == cS"))
        self.assertNotIn("bon ==", p.final("DOLLAR"))

    def test_un_niveau_traverse_au_dela_du_sl_n_est_pas_touche(self):
        """23 h 43 : « a surveiller LONG 47648 » au-dessus des bougies, prix 47258. Meme calcul que le script, sur la vraie bougie de 23 h 42."""
        ligne = "int tch = high >= rtS[1] - 0.05 * atr15 and close <= rtS[1] + slMax ? -1 : low <= rtL[1] + 0.05 * atr15 and close >= rtL[1] - slMax ? 1 : 0"
        moteur = ligne.replace("rtS[1] - 0.05 * atr15", "rtS[1] - (rsU[1] < 0 ? 0 : 0.05 * atr15)").replace("rtL[1] + 0.05 * atr15", "rtL[1] + (rlU[1] < 0 ? 0 : 0.05 * atr15)")
        for m in p.MARCHES:      # niveau du moteur : touche au point pres, comme lui
            self.assertEqual(p.final(m).count(ligne if m == "DOLLAR" else moteur), 1, m)
        tch = lambda h, l, c, rs, rl, sl=50, a=180: -1 if h >= rs - 0.05 * a and c <= rs + sl else 1 if l <= rl + 0.05 * a and c >= rl - sl else 0
        self.assertEqual(tch(47683, 47257, 47258, 48006.8, 47648.22), 0)      # traverse : casse
        self.assertEqual(tch(47738, 47605, 47732, 48006.8, 47648.22), 1)      # 23 h 38 : vrai retest
        self.assertEqual(tch(48300, 47990, 48290, 48006.8, 47648.22), 0)      # meme chose vers le haut

    def test_tp_jamais_colles_a_l_entree(self):
        """23 h 47 : TP 1 a 50 points pour un SL de 50, TP 3 a 1504. Retest d'en face 48053 : TP 47607, 47830, 48053."""
        for m in p.MARCHES:
            self.assertIn("    but := scP + scS * math.max(nz(math.abs(but - scP)), 3 * slMax)\n", p.final(m))
        def tp(e, sens, face, sl):
            but = e + sens * max(abs(face - e), 3 * sl); t1 = (e + but) / 2; return t1, (t1 + but) / 2, but
        self.assertEqual([round(x) for x in tp(47160.67, 1, 48053.07, 50)], [47607, 47830, 48053])
        self.assertEqual(tp(100, -1, 99, 5), (92.5, 88.75, 85))      # retest d'en face trop proche : trois fois le SL

    def test_l_entree_dit_pourquoi(self):
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            for x in ('"\\n🔎 Pourquoi : " + (etat.bk ? etat.bkN : (aSens == 1 ? "support " : "resistance ")', '"\\n🧭 3m " + calc.f_fleche(d3brut) + "  " + ligneSens + "\\n" + rsiX'):
                self.assertEqual(t.count(x), 1, x)
            self.assertEqual(t.count("rsiX"), 3)
            self.assertLess(t.index("string rsiX"), t.index('+ "\\n" + rsiX'))

    def test_vt_markets_sur_le_graphique_et_ecart_dans_le_message(self):
        """2 janvier, 21 h 21 : « sur le Telegram il manque le VT Market, rajoute ca » (annule le refus de 0 h 15) : le BTC envoie son ecart ; l'or cote comme le graphique, rien a envoyer. 0 h 08 : etiquettes, prix puis TopStep a la ligne puis VT Markets a la ligne."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertEqual(t.count("Ecart VT Markets"), 1 if m == "BTC" else 0)
            self.assertEqual(t.count("f_jtexte(f_vtx(t"), 2 if m == "BTC" else 0)      # tous les messages : f_info et ENTRY READY
            self.assertEqual(t.count("f_trio("), 0 if m == "DOLLAR" else 9)      # definition, 2 retests, 50 %, entrees prevues, SL, TP, CONFIRME et ANNULE ; les zones le disent dans leur bande (21 h 46)
            self.assertEqual(t.count("TopStep entree ") + t.count(" + eZ)"), 0 if m == "DOLLAR" else 5)      # 21 h 16 : meme prix TopStep de la pre-alerte au contact
            for doublon in ('"ACHAT · zone "', '"SHORT · "', '"50 %  "', 'text="👆 ZONE TOUCHEE', "⛔ PAS D'ENTREE \" + motT"):      # 21 h 46 : « quand c'est marque sur la bande, tu l'enleves »
                self.assertNotIn(doublon, t)
            self.assertEqual(t.count("table.cell_set_text(t, 5, "), 0 if m == "DOLLAR" else 1)
            self.assertFalse([l for l in t.split("\n") if "f_trio(" in l and "f_eti" not in l and "f_plan" not in l and "f_marque" not in l and "=>" not in l])
        self.assertIn('float vtE = request.security("BINANCE:BTCUSDT", "1", close, ignore_invalid_symbol=true) - close', p.final("BTC"))

    def test_rectangles_de_meme_longueur_noms_au_bord(self):
        """2 janvier, 21 h 51 : « assure-toi qu'ils font tous la meme grandeur, en longueur », couleurs claires, ecritures en extremite."""
        for m in p.MARCHES:
            t = p.final(m)
            boites = [l for l in t.split("\n") if "box.new(" in l and not l.lstrip().startswith("//")]
            self.assertEqual(len(boites), 4 if m == "DOLLAR" else 5)
            for l in boites:
                self.assertIn("box.new(bar_index - 60, ", l)
                self.assertIn(", bar_index + 48, ", l)
                self.assertNotIn("text=", l)
            self.assertEqual(t.count("  f_nom("), 4)
            self.assertNotIn(" f_boite(box", t)

    def test_un_seul_sens_de_plan_affiche(self):
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            self.assertIn("bool oppose = not gOn and tS != 0 and scDir == -tS\n", t)
            self.assertEqual(t.count("and not oppose\n"), 2)

    def test_entree_prevue_jamais_du_mauvais_cote_du_prix(self):
        """Or, 2 janvier 0 h 20 : SHORT prevu 3565.43 pour un prix a 3576.95. BTC, 0 h 19 : ACHAT vise 48026 pour un prix a 47278."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            self.assertEqual(t.count("(close - array.get(zP, 0)) * arrSens >= -0.1 * atr15\n"), 1)
            self.assertEqual(t.count("if pTouchee and (close - (pS == 1 ? pH : pB)) * pS >= -0.25 * atr15"), 1)
        ok = lambda prix, bord, s, a, k: (prix - bord) * s >= -k * a
        self.assertFalse(ok(3576.95, 3565.43, -1, 7.5, 0.1))
        self.assertFalse(ok(47278, 48026.45, 1, 170, 0.25))
        self.assertTrue(ok(47610, 47620.97, 1, 170, 0.1))

    def test_trait_annule_efface_une_fois_franchi(self):
        for m in ("BTC", "GOLD"):
            self.assertEqual(p.final(m).count("if tS != 0 and (close - tN) * tS >= 0"), 1)

    def test_outil_de_mesure_retire(self):
        for m in p.MARCHES:
            self.assertNotIn("joursMesure", p.final(m))

    def test_toujours_trois_tp_et_plan_abandonne_une_fois_le_sl_franchi(self):
        """21 h 25 : « que ca mette bien l'entree, le TP 1, TP 2, TP 3 » ; 21 h 27 : l'entree restait affichee apres une cloture sous le SL."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertIn("    scT1 := (scP + but) / 2\n    scT2 := (scT1 + but) / 2\n    scT3 := but\n", t)

    def test_marques_de_confirmation_et_d_annulation_comme_l_or(self):
        """21 h 38 : « je veux la copie conforme du Gold ». Prix dans la zone : CONFIRME et ANNULE, une seule fois a l'ecran."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertIn("if scE > 1 and not scOk and scTr == 0", t)
            self.assertEqual(t.count('"✔ " + scMot + " CONFIRME\\nsi cloture 1 min " + f_cote(scS) + '), 1)
            self.assertEqual(t.count(': i == 6 ? "✖ " + scMot + " ANNULE avant entree\\nsi cloture 1 min au-dela de "'), 1)
            self.assertEqual(t.count("scTr := oppose ? 0 : tS\n"), 0 if m == "DOLLAR" else 1)      # le dollar n'a pas de moteur

    def test_lecture_du_2_janvier(self):
        """11 h 57 a 12 h 53 : MACD en pourcentage, Aligne, cloture toujours a la fin, TP fixes, trois plateformes. Les trois tableaux pareils."""
        for m in p.MARCHES:
            t = p.final(m)
            for x in ('f_titre(t, tx, FOND_DUREE, 5, "MACD")', 'f_titre(t, tx, FOND_DUREE, 6, "Fibonacci  " + fbM)', 'f_titre(t, tx, FOND_DUREE, 7, "Aligne")', 'f_titre(t, tx, FOND_DUREE, 8, "Cloture")', "f_cloture(t, tx, FOND_DUREE, r, rs, int(math.abs(g) / 1600), nb > 2)", "[_, _, h] = ta.macd(close, 12, 26, 9)", "table.new(position.bottom_left, 9,",
                      'calc.f_px(array.get(scPx, 0)) + " ← " + calc.f_px(close)', "enPos ? 5 : 3)",
                      "int al = v > 50 ? -1 : 1\n"):
                self.assertEqual(t.count(x), 1, (m, x))
            self.assertEqual(t.count("f_dirM()"), 2, m)
            self.assertEqual(t.count("f_dirF()"), 10, m)      # definition, huit unites, et le Jour affiche sur 300 bougies
            self.assertEqual(t.count("array<float> scPx = gel"), 1)
        for x in ("ferieUS", "minChicago", "sensReel", "FERMETURE TOPSTEP"):      # code de l'or, toujours faux sur le BTC
            self.assertNotIn(x, p.final("BTC"))
            self.assertIn(x, p.final("GOLD"))
        self.assertIn("monEntree > 0 and niveauxLa", p.final("BTC"))      # « TopStep (ton prix) » reste

    def test_pre_alerte_figee_jusqu_a_l_entree_ou_l_annulation(self):
        """15 h 33 : « une fois qu'elles ont ete en prealerte, elles restent fixes, il n'y a que le prix du marche qui bouge »."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            moteur = t[t.index("f_moteur() =>"):t.index("Etat lu = ")]
            self.assertLess(moteur.index("bool tenue = gSens != 0"), moteur.index("        if gSens != 0\n"))      # lu avant toute annulation : la suivante attend une minute
            self.assertIn("pret := pret and not tenue\n", moteur)
            self.assertIn("and libre and not tenue", moteur)
            self.assertNotIn("pStop :=", moteur[moteur.index("    if ouvrir\n"):moteur.index("    if ouvrir\n") + 300])
            self.assertEqual(t.count("ecF := ecartTop"), 3)
            self.assertEqual(t.count("if not auMoteur\n                ecF := ecartTop"), 2)
            self.assertNotIn("nz(vSui) != nz(vSui[1])", t[t.index("bool majE"):t.index("bool majE") + 200])

    def test_ecart_topstep_vivant_malgre_dix_minutes_de_retard(self):
        """CME et COMEX arrivent avec 10 minutes de retard : comparer la minute en cours ne trouvait jamais rien en direct."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            self.assertRegex(t, r'request\.security\("(?:CME:MBT1!|COMEX:GC1!)", "1", \[time\[1\], close\[1\]\]')
            self.assertIn("if tF[k] == time[15]", t)
            self.assertNotIn("nz(tFut) == time", t)

    def test_retests_toujours_affiches(self):
        """15 h 40 : « ne enleve plus jamais quelque chose ». Ni pre-alerte ni position ne les cachent."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertIn("if barstate.islast and bonneUT and voirScen\n    f_marque(rtS, ", t)
            self.assertEqual(t.count("    f_marque(rtL, "), 1)

    def test_etiquettes_jamais_l_une_sur_l_autre(self):
        """15 h 43. Meme calcul que f_eti, sur des etiquettes tirees au hasard autour du prix."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertEqual(t.count("label.new("), 2, m)      # f_eti, et f_plan pour entree, SL et TP
            self.assertIn("    if p != x or dy != 0\n        array.push(fils, line.new(x, y, p, y + dy, ", t)      # 16 h 10 : deplacee, elle reste reliee a son prix par un trait de sa couleur
        rng, libre, total = random.Random(4), 0, 0
        for _ in range(3000):
            pris = []
            for _ in range(rng.randint(2, 7)):
                x, h, y = rng.choice((10, 44, 44, 74)), rng.uniform(.05, .25), rng.uniform(0, 1)
                for k in range(16):
                    n = k // 2
                    q, dy = x if k % 2 == 0 or x > 60 else 54 - x, (1 if n % 2 else -1) * ((n + 1) // 2) * .5 * h
                    if not any(abs(a - q) < 30 and y + dy < d and y + dy + h > c for a, c, d in pris):
                        break
                libre += not any(abs(a - q) < 30 and y + dy < d and y + dy + h > c for a, c, d in pris)
                total += 1
                pris.append((q, y + dy, y + dy + h))
        self.assertGreater(libre / total, 0.985)      # sept etiquettes au hasard dans le meme ecran : le cas extreme

    def test_aligne_annonce_le_retournement_avant_qu_il_ait_lieu(self):
        """16 h 31 : il monte et sature = SHORT PRET ; il baisse et sature = LONG PRET. Jamais SHORT quand le marche baisse deja. Affichage seul."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertNotIn("nz(rt) < 99.5 and fe < 6", t)      # l'ancienne regle disait SHORT pendant la baisse
            self.assertIn('nb < 2 ? "-" : (al == 1 ? "LONG " : "SHORT ") + (nb == 4 ? "PRET" : str.tostring(nb) + "/4")', t)
            self.assertIsNone(re.search(r"\bnb\b.*(?:alert|f_info)\(", t))
        def aligne(v, rt, q, g):      # RSI, retournement %, MACD signe de 1 a 100, Fibonacci
            s, pc, fe = -1 if v > 50 else 1, abs(q), abs(g) % 100 // 10
            return s, (rt >= 90) + (abs(v - 50) >= 16) + (q * s < 0 and pc >= 50 or q * s > 0 and pc > 99) + (g * s > 0 and fe % 6 > 0 or g * s < 0 and abs(g) > 99)
        self.assertEqual(aligne(74, 100, 60, 101), (-1, 4))       # monte, sature, MACD qui s'essouffle, sommet provisoire : SHORT PRET
        self.assertEqual(aligne(26, 100, -60, -101), (1, 4))      # miroir : LONG PRET
        self.assertEqual(aligne(38, 60, -5, -1), (1, 0))          # baisse deja en cours : rien, surtout pas SHORT
        self.assertEqual(aligne(70, 100, 3, 101)[1], 3)           # le MACD accelere encore : 3/4

    def test_fibonacci_est_un_repere_et_rien_d_autre(self):
        """13 h 57 et 14 h 26 : huit unites, sans prix dans la colonne. Aucune entree, aucune alerte, aucun message ne lit le Fibonacci."""
        for m in p.MARCHES:
            t = p.final(m)
            lues = [x for x in t.split("\n") if re.search(r"\bfg(?:1|3|5|15|60|240|D|W|Jo)\b|\bfbC\b|\bfbA\b|\bfbT\b|\bdxG\b", x)]
            for x in lues:
                self.assertRegex(x, r"f_dirF\(\)|Etat\.new|array<int> fb|f_fibC|f_fibL|array\.push\(fbA|fbT|f_dx\(\)", (m, x[:120]))
            for x in re.findall(r"alert\(.*", t):
                self.assertNotIn("fib", x.lower())
            self.assertIn("if barstate.isconfirmed\n            if cf == 0 and reagit", t)      # une confirmation ne vient que d'une bougie fermee
            self.assertEqual(re.findall(r"for \w+ = (?!0|1|3)\w+ to \d", t[t.index("f_fib() =>"):t.index("f_dirF() =>")]), [])      # Pine compte a l'envers si le depart depasse l'arrivee

    def test_un_seul_plan_fige_jusqu_a_son_annulation(self):
        """13 h 30 : « il doit rester fixe jusqu'a ce que le plan est annule et recalcule tres rapidement ». Mesure reelle sur 3 jours de BTC : 113 plans, aucun prix modifie en cours de plan."""
        for m in p.MARCHES:
            t = p.final(m)
            code = "\n".join(re.sub(r"//.*", "", l) for l in t.split("\n"))
            self.assertEqual(re.findall(r"(?m)^ *gel := (.*)$", code), (["zP"] if m != "DOLLAR" else []) + ["array.from(scP, scSL, scT1, scT2, scT3)"], m)      # a la naissance du plan, nulle part ailleurs
            self.assertIn("if bonneUT and barstate.isconfirmed\n    if scN == time and not scZo\n        gel := ", t)
            self.assertEqual(len(re.findall(r"(?m)^ *scP +:= ", code)), 2 if m != "DOLLAR" else 1)
            self.assertRegex(t, r"else if tenu \? tch != 0(?: and not scDit)? : scE <= 1 or tch != 0 and \(scE == 5 or tch != scS(?: and not scDit)?\)")
            self.assertNotIn("scAs", t)      # un seul plan : celui de la zone annoncee devient celui du scenario
            if m != "DOLLAR":
                self.assertEqual(re.findall(r"(?m)^ *ecF := (.*)$", code), ["ecartTop"] * 3)
                self.assertIn("bool majE = na(ecF) or not scFix and vSens == 0 and gSens == 0 or", t)
                self.assertNotIn("v + ecartTop", t)      # jamais l'ecart de la seconde
                self.assertEqual(t.count("f_plates("), 8)      # 13 h 35 : VT Markets sur l'entree validee, le SL, les TP et le SL suiveur
            self.assertNotIn("v + vtE)", t)

    def test_macd_en_pourcentage_et_alignement(self):
        """12 h 44 : « a 100 %, le marche se retourne ». Meme calcul que le script."""
        signe = lambda x: (x > 0) - (x < 0)
        def suite(hs):
            pic, avant, out = None, None, []
            for h in hs:
                cr = avant is not None and h * avant < 0
                pic = abs(h) if cr or pic is None else max(pic, abs(h))
                q = signe(h) * (50 if cr else 1 + round(48 * (1 - abs(h) / pic)))
                out.append((signe(q), round((abs(q) - 1) / 0.49)))
                avant = h
            return out
        self.assertEqual(suite([2, 10, 5, 0.1, -1, -4, -2]), [(1, 0), (1, 0), (1, 49), (1, 98), (-1, 100), (-1, 0), (-1, 49)])      # 100 % seulement au croisement, fleche deja tournee
        al = lambda d, v, rt, b, q: d if abs(v - 50) < 20 and rt < 99.5 and abs(d + b + (1 if v > 50 else -1) + signe(q)) == 4 else 0
        self.assertEqual([al(1, 60, 20, 1, 9), al(-1, 40, 20, -1, -9), al(-1, 36, 100, -1, -9), al(1, 75, 20, 1, 9), al(1, 60, 20, -1, 9), al(-1, 60, 20, -1, -9)], [1, -1, 0, 0, 0, 0])

    def test_entree_seulement_au_retour_sur_la_ligne(self):
        """12 h 44 : confirme, attends le retour sur la ligne, puis entree si tendance, RSI et surcharge sont d'accord. BTC et or ; le dollar n'entre jamais."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            moteur = t[:t.index("\nEtat lu = ")]
            self.assertEqual(moteur.count("ouvrir := true"), 1)      # une seule porte : le retour
            porte = moteur[moteur.index("            bool touche = gSens"):moteur.index("ouvrir := true")]
            self.assertIn("touche := touche and d5 != -gSens and not f_surchauffe(gSens, rsi5, rsi15)", porte)
            self.assertIn("else if touche", porte)
            self.assertIn("bool casG = (close - gStop) * gSens < 0", porte)
            self.assertEqual(moteur.count("gSens := int(pSens)"), 1)      # une seule pose de l'attente, pour les deux chemins
            self.assertLess(moteur.index("gSens := int(pSens)"), moteur.index("    if ouvrir\n        vSens := int(pSens)"))
            self.assertIn('timestamp("Europe/Paris", 2027, 1, 2, 13, 0)', t)      # rien d'ancien n'est rejoue
            self.assertIn("attends qu'il \" + (tS == 1 ? \"redescende\" : \"remonte\") + \"\\nsur la ligne = entree", t)
            self.assertIn("int(timenow / 1000) % 2 == 0 ? color.lime : color.yellow", t)      # la ligne clignote
            self.assertNotIn("au prix du marche", t)
            self.assertIn("gBk, bAb,", t)
        # SHORT : cloture de confirmation 46892, niveau 46928. Entree a mi-chemin, SL 50 points au plus.
        entree = (46892 + 46928) / 2
        self.assertEqual((entree, entree + min(50, 0.5 * 180)), (46910, 46960))

    def test_les_retests_short_et_long_sont_affiches(self):
        """21 h 08 : « pourquoi t'as enleve les retests, pour le long et le short ? remets-moi comme c'etait »."""
        for m in p.MARCHES:
            t = p.final(m)
            self.assertIn("voirRetest = input.bool(true,", t)
            self.assertIn('\n    f_marque(rtS, "👆 RETEST SHORT', t)
            self.assertIn('\n    f_marque(rtL, "👆 RETEST LONG', t)

    def test_breaker_block_dans_le_moteur_unique(self):
        """17 h 49 et 18 h 36 : order block casse, structure cassee, retest, RSI ; une seule entree, un seul suivi. Or jamais contre la 4 h, dollar jamais."""
        for m in ("BTC", "GOLD"):
            t = p.final(m)
            i = t.index("    var array<Bloc>  bks")
            bloc = t[i:t.index("    if ouvrir\n        vSens := int(pSens)", i)]
            for x in ("z.m := z.m or z.c > 0 and ms == -z.s and bN - z.c <= 20",      # cassure puis structure
                      "(s == 1 ? suB : suH) >= z.t - 5",      # RSI en surcharge au contact
                      "bool pris = w > 0 and (close - open) * s > 0",      # bougie de confirmation
                      "pStop := pEnt - bkS * math.min(" + ("50" if m == "BTC" else "5") + ", 0.5 * atr15)", "ob ? d3 != -s and d5 != -s :", "if ob and (close - z.p) * s < 0\n                z.t := -2", "pObj3 := pEnt + kD", "pEnt  := (close + bkP) / 2", "gSens := int(pSens)"):
                self.assertIn(x, bloc)
            self.assertNotIn("alert(", bloc)
            self.assertEqual("d240 != -bkS" in bloc, m == "GOLD")
            self.assertEqual(t.count('f_jbase("PLAN")'), 1)
            self.assertEqual(len(re.findall(r'request\.security\(syminfo\.tickerid, "3", (?:calc\.f_dir|f_dirM|f_dirF)\(', t)), 1)      # le RSI 3 min est lu une seule fois
            self.assertIn('"support casse", "%s 15 min")' % "bloc", t[t.index("f_cible("):])      # annonce et trace avant son retest
        self.assertNotIn("parBk", p.final("DOLLAR"))

    def test_pre_alerte_au_niveau_ou_le_moteur_peut_entrer(self):
        """2 janvier, 1 h 09 : pre-alerte et entree sur le meme niveau, ce qui manque au moteur, « confirme » seulement quand il entre. La lecture des blocs ne change pas."""
        for m in ("BTC", "GOLD"):
            t, avant = p.final(m), p.avec_strategie(p.sans_test(p.complet(m)))
            i = t.index("    var array<Bloc>  bks")
            bloc = t[i:t.index("    bool parBk = ", i)]
            for x in ("if z.t == -1 and not fini and (ob or z.m)" + (" and d240 != -s" if m == "GOLD" else "") + "\n", "if s == 1 and n > nz(bAh)", "if s == -1 and n < nz(bVb, 1e10)",
                      "moR := s * (not pris ? 4 : (mcd - mcd[1]) * s <= 0 ? 1 : bon != s ? 2 : ob ? 3 : 5)"):
                self.assertIn(x, bloc)
            # les lignes ajoutees ne font qu'ecrire mo* : aucune condition, aucun etat du moteur ne les relit
            regle = [l for l in bloc.split("\n") if not re.search(r"\b(?:moL|moS|moR|bAb|bAh|bVb|bVh)\b|if z\.t == -1 and not fini|if \(pris or bar_index - z\.t > 30\) and bkS == 0|bkP := n$", l)]
            nu = lambda l: re.sub(r"\bcalc\.", "", re.sub(r"//.*", "", l)).strip()
            k = avant.index("    var array<Bloc>  bks")
            self.assertEqual([nu(l) for l in regle if nu(l)], [nu(l) for l in avant[k:avant.index("    bool parBk = ", k)].split("\n") if nu(l) and not re.search(r"\bb[AV][bh]\b", l)])
            self.assertIn("rtL := etat.bAh", t)
            self.assertIn("rtS := etat.bVb", t)
            self.assertIn("float scLoin = atr15 ", t)
            self.assertIn("bool scNeuve = not scZo and (scU < 0 or scU > 0 and scZe and d240 != -scS) and scK < 3", t)
            self.assertNotIn("RETEST CONFIRME, ", t)
            self.assertIn("(scE == 2 and scU < 0 or (time - nz(scBip) >= 1200000", t)      # contact d'un bloc du moteur : toujours dit
            self.assertNotIn("time - scBip >= 14400000", t)      # scBip efface : le meme niveau etait muet pour toujours
            self.assertIn('scSuite = not scDit or scU >= 0 and math.abs(scP * scS - nz(scBipB)) > 0.25 * atr15 ? "" :', t)      # zone repere : aucun message
            self.assertNotIn('"FAIBLE", "BON"', t)

    def test_tp_avances_sans_changer_l_ordre_ni_le_gain_minimum(self):
        """16 h 46 : TP un quart d'ATR avant le bord, meme decalage pour les trois, TP 1 jamais sous 1 fois le risque."""
        for m in p.MARCHES:
            t = p.complet(m)
            self.assertIn("float e = sens * math.min(m, (a - ent) * sens - 1.01 * r)\n    [a - e, b - e, (na(o3) ? b + sens * r * 1.5 : o3) - e]", t)
            self.assertEqual(len(re.findall(r"f_objectifs\([^\n]*, (?:0\.25 \* atr15|avance)\)", t)), 3)      # position, plan prevu, scenario
            self.assertEqual(t.count("vSens, pas, zb, zh) - vSens * 0.25 * atr15"), 3)
        for ent, r, a, b, c, sens, marge in ((100, 10, 130, 131, 150, 1, 5), (100, 10, 110, 110.5, 111, 1, 5), (100, 10, 88, 80, 60, -1, 5)):
            e = sens * min(marge, (a - ent) * sens - 1.01 * r)
            x = [(v - e - ent) * sens for v in (a, b, c)]
            self.assertEqual(x, sorted(x))
            self.assertGreaterEqual(round(x[0], 6), 1.01 * r)

    def test_figer_ne_retire_que_le_code_des_autres_marches(self):
        for l, m, attendu in (
            ("x = estBtc ? 5.0 : gainMini", "GOLD", "x = gainMini"),
            ("x = estOr ? 1 : estBtc ? 2 : f(a, b)", "BTC", "x = 2"),
            ('f(a, estBtc ? "x : y" : g(1, 2), c)', "GOLD", "f(a, g(1, 2), c)"),
            ("x = (solide ? a and b : c) + 1", "GOLD", "x = (a and b) + 1"),
            ("x = (solide ? a : b ? c : d) + 1", "DOLLAR", "x = (b ? c : d) + 1"),
            ("x = ok and solide", "GOLD", "x = ok"),
            ("x = solide ? a\n     : b", "GOLD", "x = solide ? a\n     : b"),
            ("if a and not solide\n    b := 1\nc = 2", "GOLD", "c = 2"),
            ("if a and not solide\n    b := 1\nc = 2", "DOLLAR", "if a\n    b := 1\nc = 2"),
            ("if a or estDollar\n    b := 1", "GOLD", "if a or estDollar\n    b := 1"),
            ("if moteurActif\n    b := 1\nelse\n    b := 2", "DOLLAR", "if moteurActif\n    b := 1\nelse\n    b := 2"),
        ):
            self.assertEqual(p.figer(l, m), attendu)

    def test_aucune_valeur_retiree_n_est_encore_lue(self):
        for m in p.MARCHES:
            avant, apres = p.complet(m), nu(p.figer(p.complet(m), m))
            noms = lambda s: set(re.findall(r"(?m)^(?:    (?:var float|float) +(?=pivot|phS|plS|vExtSL)|(?:bool|float|int) +)(\w+) *=", s))
            for nom in noms(avant) - noms(apres):
                self.assertIsNone(re.search(rf"\b{nom}\b", apres), (m, nom))

    def test_taille_et_fichiers_a_jour(self):
        for m in p.MARCHES:
            s = p.final(m)
            self.assertLessEqual(mots(s), 36000 if m == "GOLD" else 35500)      # avant la bibliotheque ; le vrai plafond est celui de TradingView, verifie a l'enregistrement
            self.assertEqual((Path(p.__file__).parent / "pine" / "trois" / f"TABLEAU_{m}.pine").read_text(encoding="utf-8"), s)

class FinDePreAlerte(unittest.TestCase):
    """2 janvier 2027, 16 h 51 : VENTE 46669.35 annoncée, zone traversée par une seule bougie 1 min, aucune annulation envoyée."""
    def test_chaque_pre_alerte_de_zone_garde_sa_reference_jusqu_a_sa_fin(self):
        for m in p.MARCHES:
            s = p.final(m)
            bloc = s.split("string caZ = scenZone\n")[1].split("float suivB")[0]
            self.assertIn("(anS == 1 ? close < anB : close > anH)", bloc)
            self.assertIn("caZ := anZ\n", bloc)
            self.assertEqual(s.count("f_jss(caZ, pCassee)"), 1)
            self.assertLess(s.index("anZ := scenZone"), s.index("string caZ = scenZone"))

    def test_un_retest_annonce_dont_le_sl_est_franchi_est_invalide(self):
        for m in p.MARCHES:
            s = p.final(m)
            self.assertEqual(s.count("bool perdu = (close - array.get(gel, 1)) * scS < 0"), 1)
            self.assertIn("scE := perdu or scVu and not autreN ? 5 : 0", s)

    def test_le_moteur_ne_lit_rien_de_ce_suivi(self):
        for m in p.MARCHES:
            moteur = p.final(m).split("f_moteur() =>")[1].split("Etat lu =")[0]
            for x in ("anS", "anZ", "perdu", "caZ"):
                self.assertNotRegex(moteur, rf"\b{x}\b")

class DernierGrandSommet(unittest.TestCase):
    """2 janvier 2027, 16 h 58 : « le dernier plus haut et le dernier plus bas, pas des dernières bougies » ; le marché monte : zone de VENTE ; il baisse : zone d'ACHAT."""
    def test_le_sens_suit_le_mouvement_et_la_zone_va_de_50_a_100(self):
        f = p.FIBO
        self.assertIn("int x = r > 50 ? -1 : 1", f)
        self.assertIn("x == 1 ? achat : vente", f)
        self.assertIn("int vente = f_jambe(-1)", f)
        self.assertIn("hi - ba >= 3 * a", f)      # un vrai sommet ou creux : 3 ATR, comme l'outil automatique de TradingView
        self.assertIn("bool zone = re <= (p0 + p1) / 2", f)
        self.assertIn('"zone" + m', f)

    def test_pret_veut_les_quatre_dans_le_meme_sens(self):
        self.assertIn("int f = g * al > 0 ? int(math.abs(g) / 200) : 0", p.PRET)
        self.assertIn("(k == 0 or pres)", p.FIBO)      # la memoire s'efface des que le prix s'eloigne
        self.assertIn("q * al < 0 and pc >= 15", p.PRET)

class ClotureEtPlan(unittest.TestCase):
    """2 janvier 2027, 17 h 45 et 17 h 47 : clôture qui clignote puis verte ou rouge ; TP 1 devant la zone qui barre la route, étiquettes dans l'ordre des prix. Les trois tableaux pareils."""
    def test_une_cloture_validee_est_toujours_une_bougie_fermee(self):
        self.assertIn("nz(v[1]) == 1 ? 1600 : nz(v[1]) == -1 ? 3200 : 0", p.FIBO)
        for m in p.MARCHES:
            s = p.final(m)
            self.assertEqual(s.count("f_cloture("), 3, m)      # definition, les 8 unites, la ligne 1 min du scenario
            self.assertIn('rs != "ferme" and timenow % 2000 < 1000', s)

    def test_tp1_se_pose_avant_la_zone_et_le_moteur_n_en_lit_rien(self):
        for m in p.MARCHES:
            s = p.final(m)
            self.assertEqual(s.count("scT1 := f_devant(scT1, scP, scS, "), 1)
            self.assertIn("avance, 1.5 * slMax)", s)
            self.assertGreaterEqual(s.count("f_plan(etR, etF, plE, plF, plD, etU, "), 3)
            moteur = s.split("f_moteur() =>")[1].split("Etat lu =")[0]
            for x in ("f_plan", "f_cloture", "f_devant", "scT1"):
                self.assertNotIn(x, moteur)

    def test_ligne_d_entree_clignote_toujours_et_annulation_du_moteur(self):
        """2 janvier 2027, 18 h 40 : pre-alerte en attente, la ligne clignote meme 4 h contraire, et l'annulation affichee est celle du moteur."""
        for m in ("BTC", "GOLD"):
            s = p.final(m)
            self.assertIn("float tN = gOn ? gStop :", s)
            self.assertIn("bool contre = not gOn and nz(d240) == -tS", s)
            self.assertIn("int   tS = gOn ? gSens :", s)
            self.assertIn("bool casG = (close - gStop) * gSens < 0", s)

    def test_un_plan_annonce_reste_trace_et_un_repere_se_dit(self):
        """2 janvier 2027, 19 h 47 : « on recoit une prealerte et je vois pas le pre-tracage »."""
        self.assertIn("? (int(timenow / 1000) % 2 == 0 ? color.lime : color.yellow) : color.gray", p.final("DOLLAR"))
        for m in ("BTC", "GOLD"):
            s = p.final(m)
            self.assertIn("bool autreN = not scDit and", s)
            self.assertIn("else if tenu ? tch != 0 and not scDit :", s)
            self.assertIn("REPERE, pas d'entree", s.replace("\\'", "'"))
            self.assertIn("? (int(timenow / 1000) % 2 == 0 ? color.lime : color.yellow) : color.gray", s)


if __name__ == "__main__":
    unittest.main()
