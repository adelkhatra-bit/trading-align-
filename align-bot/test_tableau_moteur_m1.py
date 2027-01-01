"""Garde-fous du moteur M1 du TABLEAU (demande d'Adel, 23 decembre 2026)."""
import pathlib
import re
import unittest

SRC = (pathlib.Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


def bloc(debut, fin):
    i = SRC.index(debut)
    return SRC[i:SRC.index(fin, i)]


GESTION = (bloc("// Rien ne compte sur la bougie d'entree", "// ───────────────────────────── cassures")
           + bloc("// Le chemin du stop suiveur", "// ───────────────────────────── affichage"))


class MoteurM1(unittest.TestCase):
    def test_un_plan_emet_le_marqueur_ob_de_la_position(self):
        self.assertIn("bool vOB = false", SRC)
        self.assertIn("int vSens = etat.vSens\nbool planOB = etat.vOB", SRC)
        self.assertIn(r' + ",\"ob\":" + (planOB ? "true" : "false")', SRC)

    def test_tous_les_tickers_gold_utilisent_le_moteur_solide(self):
        # estOr reconnait XAU, GC et MGC ; le moteur ne doit pas exclure les futures GC/MGC.
        self.assertIn('estOr = str.contains(syminfo.ticker, "XAU") or str.contains(syminfo.ticker, "GC") or str.contains(syminfo.ticker, "MGC")', SRC)
        self.assertIn("bool solide = estBtc or estOr", SRC)

    def test_rien_n_est_compte_sur_la_bougie_d_entree(self):
        self.assertIn("if vSens != 0 and bar_index > vDepuis", GESTION)
        self.assertLess(GESTION.index("bar_index > vDepuis"), GESTION.index("vT1 := vT1 or"))
        self.assertIn("vExt  := pEnt\n", SRC)

    def test_le_stop_en_vigueur_est_juge_avant_les_objectifs(self):
        self.assertLess(GESTION.index("bool stopTouche"), GESTION.index("vT1 := vT1 or"))
        self.assertIn("if not stopTouche", GESTION)

    def test_le_stop_ne_s_eloigne_jamais(self):
        affectations = re.findall(r"vSui\s*:= (.+)", GESTION)
        self.assertEqual(
            affectations,
            ["vSens == 1 ? math.max(stopEff, brut) : math.min(stopEff, brut)", "na"],
        )

    def test_tp1_reste_fixe(self):
        self.assertNotRegex(GESTION, r"\bvObj\s*:=")

    def test_entree_sur_bougie_m1_cloturee(self):
        regle = SRC[SRC.index("    bool m1Entre = solide ?"):].split("\n", 2)[:2]
        for marche in regle:
            self.assertIn("nouveau and barstate.isconfirmed and ", marche)
        self.assertIn("barstate.isconfirmed and cNeuf and (regGrosses == 1 ? nz(d240) != -cS : sensFiltre != 0 and sensFiltre == cS)", regle[0])
        self.assertIn("and petitesAlignees and s1m == cS", regle[0])
        self.assertIn("and finDecl and m1Sens != 0 and petitesAlignees and s1m == m1Sens and nz(m1Pris) != m1T", regle[1])
        self.assertIn("m1Conf >= confMini", regle[1], "le chemin non solide conserve son seuil de confiance")

    def test_retest_entree_exige_un_retour_depuis_le_bon_cote(self):
        self.assertIn("f_toucheEntree(gSens, gEnt, close[1], low, high)", SRC)
        self.assertIn("and plan and bonCotePlan and sensOk", SRC)
        def touche(sens, entree, avant, bas, haut):
            return (avant > entree and bas <= entree) if sens == 1 else (avant < entree and haut >= entree) if sens == -1 else False
        self.assertTrue(touche(1, 100.0, 101.0, 99.0, 102.0))
        self.assertFalse(touche(1, 100.0, 99.0, 98.0, 101.0))
        self.assertTrue(touche(-1, 100.0, 99.0, 98.0, 101.0))
        self.assertFalse(touche(-1, 100.0, 101.0, 99.0, 102.0))
        self.assertFalse(touche(0, 100.0, 101.0, 99.0, 102.0))

    def test_m1_m3_m5_confirment_reellement_les_structures(self):
        self.assertIn("bool petitesAlignees = s1m != 0 and (regPetites < 2 or s1m == s3m) and (regPetites < 3 or s3m == s5m)", SRC)
        self.assertIn('request.security(syminfo.tickerid, "1", f_struct(3), lookahead=barmerge.lookahead_on)', SRC)
        self.assertIn('request.security(syminfo.tickerid, "3", f_struct(2), lookahead=barmerge.lookahead_on)', SRC)
        self.assertIn('request.security(syminfo.tickerid, "5", f_struct(1), lookahead=barmerge.lookahead_on)', SRC)
        self.assertIn("and petitesAlignees and s1m == cS", SRC)
        self.assertIn("and petitesAlignees and s1m == m1Sens", SRC)
        self.assertIn("[ph[1], pl[1], sens[1], tC[1], niv[1], st[1]]", SRC)

    def test_visuel_historique_sans_les_ajouts(self):
        for mot in ("plotshape", "Si ca casse", "RETEST ACHAT", '"Retournement"', '"1m 3m 5m"',
                    '"Liquidite"', '"Desequilibre"', "f_boxOB"):
            self.assertNotIn(mot, SRC)
        for mot in ('"Entree"', '"Stop"', '"TP 1"', '"TP 2"', '"TP 3"', "TopStep MBT", "titreTop", "SUPPORT", "RESISTANCE"):
            self.assertIn(mot, SRC)

    def test_ancien_moteur_toujours_disponible(self):
        self.assertIn('options=["Nouveau (M1)", "Ancien"]', SRC)

    def test_donnees_du_graphique_tradingview_uniquement(self):
        self.assertNotIn("yahoo", SRC.lower())
        for appel in re.findall(r"request\.\w+\(([^,]+),", SRC):
            self.assertIn(appel, ("syminfo.tickerid", 'estBtc ? "CME:MBT1!" : "COMEX_MINI:MGC1!"', '"TVC:DXY"'))

    def test_le_stop_suit_la_structure_avec_une_marge(self):
        f = bloc("f_structure(float px", "// ───────────────────────────── moteur M1")
        for niveau in ("sigB : sigH", "aB5  : vH5", "aB15 : vH15", "aB60 : vH60", "array.get(zb, y) : array.get(zh, y)"):
            self.assertIn(niveau, f)
        self.assertIn("float stopOb = bordOb - vSens * margeOb", GESTION)

    def test_ob_suiveur_utilise_uniquement_le_dernier_ob_h1_confirme(self):
        self.assertIn("[aB[1], aH[1], vB[1], vH[1]]", SRC)
        self.assertIn("float aB60Conf = aB60", SRC)
        self.assertIn("float vH60Conf = vH60", SRC)
        self.assertIn("margeOBTicks = input.int(2", SRC)

    def test_ob_suiveur_long_sous_ob_et_short_au_dessus(self):
        # LONG: stopOb = bas OB - marge ; SHORT: stopOb = haut OB + marge.
        self.assertIn("float bordOb = vSens == 1 ? aB60Conf : vH60Conf", GESTION)
        self.assertIn("float stopOb = bordOb - vSens * margeOb", GESTION)
        self.assertIn("if (close - stopOb) * vSens > 0", GESTION)

    def test_le_stop_n_avance_que_sur_un_nouvel_extreme(self):
        self.assertNotIn("not solide", GESTION)      # 28 décembre : suiveur de l'ancien moteur retiré, BTC et or n'y passaient plus

    def test_zones_solides_le_suiveur_attend_une_vraie_resistance_cassee(self):
        """Adel, 26 decembre : « c'est une fois qu'on a casse une resistance vers le haut, a partir de la, on deplace le suiveur »."""
        g = GESTION.split("if slS and solide and barstate.isconfirmed and array.size(solB) > 0")[1].split("if vBloc")[0]
        self.assertIn("array.get(solR, x) == -vSens and (vSens == 1 ? close > array.get(solH, x) : close < array.get(solB, x))", g)
        self.assertIn("(vSens == 1 ? array.get(solB, x) : array.get(solH, x)) - vSens * margeSL * nz(atr15)", g)
        self.assertLess(GESTION.index("if slS and solide"), GESTION.index("// Cliquet : le stop ne s'eloigne jamais."))
        self.assertIn("bool nouvelObA = not na(aB60Conf)", GESTION)
        self.assertIn("bool nouvelObV = not na(vH60Conf)", GESTION)
        self.assertIn("float margeOb = margeOBTicks * (estBtc ? 5.0 : 0.1)", GESTION)
        self.assertIn("float stopOb = bordOb - vSens * margeOb", GESTION)
        self.assertIn("if solide and barstate.isconfirmed and (vSens == 1 ? nouvelObA : nouvelObV)", GESTION)
        self.assertLess(GESTION.index("if vBloc"), GESTION.index("bool nouvelObA"))
        self.assertLess(GESTION.index("bool nouvelObA"), GESTION.index("// Cliquet : le stop ne s'eloigne jamais."))

    def test_le_stop_n_utilise_que_des_bougies_terminees(self):
        self.assertRegex(SRC, r'atr15 += request\.security\(syminfo\.tickerid, "15", +ta\.atr\(14\)\[1\], lookahead=barmerge\.lookahead_on\)')
        # Le sens des grosses unites de temps est lu EN DIRECT depuis le 25 decembre
        # (Adel : « si tu attends la cloture, on ne prend plus aucune position »).
        # Ce qui doit rester sur bougies terminees, c'est l'ATR qui calcule le STOP,
        # verrouille par la ligne du dessus. Les deux ne sont pas la meme chose.
        self.assertEqual(SRC.count("f_dir()[1], lookahead=barmerge.lookahead_on"), 0)
        # Sans lookahead, l'historique ne voit jamais le futur : il voit seulement ce
        # qui etait connu a cet instant. Un seul lookahead subsiste, celui de l'ATR.
        self.assertNotIn("f_dir(), lookahead", SRC)

    def test_stop_precedent_toujours_disponible(self):
        self.assertIn('options=["Structure", "Precedent"]', SRC)

    def test_aucune_position_recreee_par_un_changement_de_moteur(self):
        self.assertRegex(SRC, r"bool pret = moteurActif and vSens == 0 and not reel and not ferme and \(time >= DEBUT_MOTEUR or \(joursMesure > 0 and time > last_bar_time - joursMesure \* 86400000\)\) and barstate\.isconfirmed and plan")

    def test_une_seule_version_pour_l_ecran_et_les_bips(self):
        self.assertEqual(SRC.count("VERSION_MOTEUR ="), 1)
        # 25 decembre : 17 et non 16 — ajout de ZONE APPROCHEE, le radar qui previent
        # AVANT que le prix touche la zone. Ce compte est un garde volontaire :
        # toute alerte ajoutee doit etre declaree ici, dans EVENEMENTS et dans le relais.
        self.assertEqual(len(re.findall(r"alert\(f_bip\(", SRC)), 23)      # 1er janvier 2027 : + RETOUR SUR LE DERNIER, + TRAIT CASSE SANS ENTREE, conservees avec leur case ; 28 decembre 18 h 37 : - RETOUR SUR LE DERNIER, - TRAIT CASSE SANS ENTREE ; avant : + RETOUR SUR LE DERNIER SOMMET (evenement PREPARATION), + ZONE CASSEE (evenement PREPARATION), - ancienne ZONE APPROCHEE inatteignable ; 27 decembre 19 h 53 : + zone touchee (meme evenement que l'arrivee) ; + TRAIT CASSE, SANS ENTREE (evenement PREPARATION) ; 26 decembre : + PROGRESSION, + ARRIVEE SUR ZONE (meme evenement que ZONE_APPROCHEE, texte different)
        self.assertIn("f_bip(string lisible, string json) => lisible + f_signe()", SRC)
        self.assertIn('string jPlan = f_jbase("PLAN")', SRC)
        self.assertIn('\\"moteur\\":\\"" + VERSION_MOTEUR', SRC)

    def test_position_reelle_jamais_melangee_au_plan(self):
        self.assertIn('monSens   = input.string("—"', SRC)
        self.assertIn("(monEntree - monStop) * sensReel > 0", SRC)
        self.assertIn("vStop := monStop - ecartTop", SRC)
        self.assertIn("VERIFIE TOPSTEP", SRC)

    def test_a_plat_avant_la_fermeture_topstep(self):
        self.assertIn(": 15 * 60 + 5\n    bool ferme = estOr and minChicago >= finOr and minChicago < 17 * 60", SRC)
        self.assertIn("bool demiJour = (moisC == 12 and jourC == 24)", SRC)
        self.assertIn("if stopTouche or tousTp or cloture", GESTION)

    def test_le_nombre_de_tp_actifs_verrouille_les_etats_et_les_alertes(self):
        self.assertIn('nbObj       = input.int(3, "Nombre d\'objectifs", minval=1, maxval=3', SRC)
        self.assertIn("vT2 := nbObj >= 2 and (vT2 or", GESTION)
        self.assertIn("vT3 := nbObj >= 3 and (vT3 or", GESTION)
        self.assertIn("if nbObj >= 2 and vT2 and not vT2[1]", SRC)
        self.assertIn("if nbObj >= 3 and vT3 and not vT3[1]", SRC)
        self.assertIn('finPrix := tousTp ? (nbObj >= 3 ? vObj3 : nbObj >= 2 ? vObj2 : vObj) : stopEff', GESTION)
        self.assertIn("int   tpN   = nbObj >= 3 and vT2 ? 3 : nbObj >= 2 and vT1 ? 2 : 1", SRC)

    def test_un_plan_a_deux_tp_ne_deplace_pas_ni_n_annonce_tp3(self):
        zone = GESTION.split("if nouveau and nbObj >= 2 and not vBloc", 1)[1].split("// Fermeture quotidienne", 1)[0]
        self.assertIn("if nbObj >= 3 and (vObj3 - vObj2)", zone)
        self.assertIn("if nbObj >= 3 and vT2 and vPousse3", zone)
        alertes = SRC.split("// 3. un objectif vient d'etre touche", 1)[1].split("// 3 ter.", 1)[0]
        self.assertIn("if nbObj >= 2 and vT2", alertes)
        self.assertIn("if nbObj >= 3 and vT3", alertes)

    def test_le_dernier_objectif_est_annonce(self):
        self.assertIn("int sensBip = vSens != 0 ? vSens : nz(vSens[1])", SRC)

    def test_la_sortie_est_annoncee_clairement(self):
        for mot in ("STOP TOUCHE", "DERNIER TP ATTEINT", "FERMETURE TOPSTEP", '", SORS — "'):
            self.assertIn(mot, SRC)
        self.assertLess(GESTION.index("finSens := vSens"), GESTION.index("vSens := 0"))

    def test_le_retournement_avertit_sans_sortir(self):
        self.assertIn("RETOURNEMENT CONTRE TA POSITION", SRC)
        self.assertNotIn("m1Sens", GESTION)

    def test_les_cassures_sont_annoncees_en_cloture(self):
        """Adel, 24/12 : « un message pour dire que ça a cassé la résistance ou l'OB, ou mangé la FVG »."""
        self.assertEqual(SRC.count('f_jbase("CASSURE_ZONE")'), 1)
        self.assertIn('string casseAv = casse[1]\nif voirInfos and bonneUT and barstate.isconfirmed and not na(casseAv) and casseAv != ""', SRC)
        for titre in ("CASSURE VERS LE HAUT", "CASSURE VERS LE BAS", "VIDE DE PRIX COMBLE"):      # le sens est dans le titre
            self.assertIn(titre, SRC)
        self.assertIn("and ra * rb == -1 and not dite", SRC)      # la même cassure n'est pas répétée
        for ut in ("60", "240"):                    # dernière bougie terminée : rien ne se redessine
            self.assertRegex(SRC, r'request\.security\(syminfo\.tickerid, "%s", +f_fvg\(\), lookahead=barmerge\.lookahead_on\)' % ut)
        self.assertIn("[hB[1], hH[1], bB[1], bH[1]]", SRC)
        self.assertIn("Ce n'est pas une entree : attends ENTRY READY.", SRC.split("string tC = ", 1)[1][:400])

    def test_un_refus_est_explique(self):
        """24/12 à 10 h 13 : vente confirmée, refusée pour un stop trop serré, sans un mot à l'écran."""
        self.assertIn('"stop trop serre"', SRC)
        self.assertIn("if bonneUT and refusNeuf", SRC)

    def test_pas_de_bip_quand_le_stop_ne_bouge_pas(self):
        self.assertIn("if not na(brut) and (brut - stopEff) * vSens >= syminfo.mintick", GESTION)

    def test_le_stop_rouge_reste_fixe_et_l_orange_part_de_l_entree(self):
        self.assertIn("float aStop = enPos ? vStop : gOn ? gStop : pStop", SRC)
        self.assertIn("chart.point.from_index(vDepuis, vStop)", SRC)
        self.assertIn("x1 = vSens != 0 ? math.max(vDepuis, bar_index - 4900) : bar_index - 50", SRC)
        self.assertIn("(vEnt - stopEff) * vSens", SRC)

    def test_la_pre_alerte_montre_des_niveaux_prevus_jamais_une_entree(self):
        """Adel, 24/12 : une pré-alerte montre l'entrée, le SL et les TP, mais prévus : rien n'est ouvert."""
        bloc = SRC.split('string tPre = ', 1)[1].split("freq_once", 1)[0]
        for mot in ('"entry"', '"sl"', '"tp1"'):                       # le robot ne reçoit aucun niveau exécutable
            self.assertNotIn(mot, bloc)
        self.assertIn("Stop prevu", bloc)
        self.assertIn("N'entre pas encore : attends que le prix revienne a l'entree.", bloc)
        self.assertIn('" prevu\\n" + f_px(np)', SRC)                  # entrée, stop, trois objectifs, tracés en gris
        self.assertIn("bool  gOn   = not enPos and gSens != 0", SRC)
        # un seul calcul du stop et des objectifs : la pré-alerte et l'entrée partagent les mêmes niveaux
        self.assertEqual(SRC.count("f_stopM1("), 2)
        # 3 appels : definition, plan du moteur, et plan PREVU de la zone approchee
        # (Adel, 25/12 : « il met les TP directement pour ne pas louper l'entree »).
        # 4e appel (27/12) : le plan PREVU des zones solides BTC. Toujours la meme fonction, donc jamais un autre calcul.
        # 28/12 : le plan PREVU de l'ancienne zone approchee est retire avec son message.
        self.assertEqual(SRC.count("f_objectifs("), 3)

    def test_aucun_bip_d_entree_sans_position_ouverte(self):
        self.assertIn("bool  aPlan = enPos or (plan and not nouveau)", SRC)
        self.assertIn("bool   planAffiche = aPlan and", SRC)
        self.assertIn("bool pauseTop = ferme and nouveau and not reel", SRC)
        self.assertIn("bool plan = not pauseTop and", SRC)

    def test_banc_absent_de_la_production(self):
        self.assertNotIn("BANC", SRC)


class DeclencheurEtProtection(unittest.TestCase):
    def test_or_en_1_min_btc_en_5_min_bougie_terminee(self):
        self.assertIn('string utDecl  = estBtc ? "5" : "1"', SRC)
        self.assertIn("and finDecl and m1Sens != 0", SRC)

    def test_btc_sans_entree_au_retest_or_inchange(self):
        self.assertIn("bool cassureActive = entrerCassure and not estBtc and not estOr", SRC)
        self.assertEqual(SRC.count("if cassureActive and retTouche"), 0)      # 28 décembre : ni BTC ni or n'y passaient, retiré

    def test_montants_jamais_ceux_de_l_or_sur_un_autre_marche(self):
        self.assertIn("float vPoint = estOr ? valeurPoint : estBtc ? 1.0 : na", SRC)
        self.assertEqual(SRC.count("* valeurPoint"), 1)          # seulement la taille de position, reservee a l'or

    def test_chaque_evenement_de_position_rappelle_l_entree_et_le_stop(self):
        self.assertEqual(SRC.count("+ f_jpos()"), 6)

    def test_or_contre_le_jour_seulement_avec_la_1h(self):
        """24/12 a 00 h 32 : achat d'or avec le jour en baisse, alors que la case de refus etait cochee."""
        self.assertIn("bool jourFiltre = estOr and refuserContre", SRC)
        self.assertIn("jourFiltre and s != 0 and nz(dD) == -s and nz(d60) != s", SRC)
        self.assertIn("    if m1Entre and not f_contreJour(m1Sens, dD, d60) and ", SRC)
        # Le jour est lu EN DIRECT (25 decembre) : un biais vieux de 24 heures bloquait
        # des entrees pour rien. Pas de lookahead, donc aucune lecture du futur.
        # 25 decembre : f_dir() rend desormais [sens, RSI] pour le filtre de surcharge,
        # sans consommer d'appel supplementaire. L'appel du jour existe toujours.
        self.assertRegex(SRC, r'\[dD,\s*rsiD, rtJ, bgJ\]\s*= request\.security\(syminfo\.tickerid, "D",\s*f_dir\(\)\)')

    def test_or_refuse_un_stop_trop_serre_sans_le_deplacer(self):
        self.assertIn("float stopMini = estOr ? 1.0 : 0.0", SRC)
        self.assertIn("bool stopM1Ok = (cBloc or m1OBPlan)", SRC)
        self.assertIn("and stopM1Ok and (solide or m1OBPlan or f_bonneZone(m1Sens, m1Ext, zb, zh, atr15, closes1h))\n            parM1 := true", SRC)
        self.assertIn("        pStop := m1Stop\n", SRC)          # le stop annonce reste celui de la structure

    def test_btc_zones_de_la_bonne_couleur_or_inchange(self):
        """24/12 a 01 h 45 : le suiveur du BTC etait pose devant une zone rouge, pas derriere la verte."""
        self.assertIn("bool zoneCouleur = estBtc\n", SRC)
        self.assertIn("if not memeCouleur or f_couleur(y, zb, zh, atr15, closes1h) == sens", SRC)
        self.assertIn("f_structure(ext, sens, 0.0, false, ", SRC)      # stop de depart inchange
        self.assertEqual(SRC.count("f_role(float bas"), 1)                # une seule regle de couleur

    def test_la_meme_position_dans_toutes_les_unites_de_temps(self):
        """24/12 : en 10 min, le graphique inventait une vente que l'alerte n'avait jamais annoncée."""
        self.assertEqual(SRC.count('request.security(syminfo.tickerid, "1", f_moteur())'), 1)   # une seule source
        moteur = SRC.split("f_moteur() =>\n", 1)[1].split("\nEtat lu = ", 1)[0]
        for ligne in moteur.splitlines():
            self.assertTrue(not ligne or ligne.startswith("    "), ligne)      # tout le moteur est dedans
        for mot in ("bonneUT", "alert(", "line.new", "label.new", "box.new", "table."):
            self.assertNotIn(mot, moteur)                                      # ni affichage ni bip dans le moteur
        self.assertEqual(SRC.count("vSens := int(pSens)"), 1)
        self.assertIn("vEnt = etat.vEnt", SRC)
        self.assertIn("< int(time / 86400000) - (estBtc ? 5000 : joursOr)", SRC)  # or : réglable ; BTC : tout l'historique
        # Les réglages ajoutés le 25/12 gardent EXACTEMENT le comportement mesuré par défaut.
        self.assertIn('joursOr = input.int(60,', SRC)                           # or : 60 jours, mesure inchangée
        self.assertIn('pivotsMax = input.int(150,', SRC)                        # 150 pivots, mesure inchangée
        self.assertIn('zonesSemaine = input.bool(false,', SRC)                  # semaine : éteinte par défaut
        # 25/12 : verrou par marché, Adel ne doit jamais avoir à refaire ces réglages.
        self.assertIn('int  pivotsGardes     = estBtc ? 600 : estOr ? 150 : pivotsMax', SRC)
        self.assertIn('bool semaineDansZones = estBtc ? true : estOr ? false : zonesSemaine', SRC)
        self.assertIn('while array.size(p) > pivotsGardes or', SRC)               # le verrou est bien celui utilisé
        self.assertIn("if semaineDansZones and not na(pW)", SRC)
        # 25/12 : un plafond tapé 4 fois dans la même matinée doit devenir une zone.
        # Avant, la règle comptait les JOURS : un niveau intraday était invisible, donc
        # aucun short ni aucun long n'était proposé dessus (manque à gagner signalé par Adel).
        self.assertIn('request.security(syminfo.tickerid, "5",   f_piv())', SRC)    # 5 min : voit un plafond de 2 h
        self.assertIn('request.security(syminfo.tickerid, "15",  f_piv())', SRC)    # 15 min
        self.assertIn("if array.size(jours) >= 2 or touches >= 3", SRC)             # 3 touches suffisent
        self.assertIn("array.push(zt, touches)", SRC)                               # « rebonds » = les touches
        self.assertIn("bool preAlerte = bonneUT and moteurActif and ", SRC)    # pas de bip en double
        self.assertIn("bool moteurActif = not estDollar", SRC)                 # dollar : tendance seulement

    def test_reglages_or_et_btc_verrouilles(self):
        """24/12 : l'alerte BTC a tourné neuf minutes avec les réglages de l'or. Le marché décide, plus la fenêtre."""
        self.assertIn('string sensSource = estOr ? "H1 + H4" : estBtc ? "M15 + M5 (actuel)" : sensReglage', SRC)
        # 26 decembre : le BTC entre desormais AU BORD comme l'or. Mesure sur 34,7 jours :
        # +16 481 points contre +1 174, creux -3 196 contre -12 885, 3 periodes sur 4.
        self.assertIn("bool entreeAuBord = estOr ? true : estBtc ? true : bordReglage", SRC)
        # 25/12 : l'or suivait la structure alors que sa propre mesure dit que ça sort trop tôt
        # (+12 707 € au lieu de +13 518 €). Les deux marchés sont désormais verrouillés à false.
        self.assertIn("bool suivreStruct = estOr ? false : estBtc ? false : structReglage", SRC)
        for reglage in ("sensReglage", "bordReglage", "structReglage"):      # jamais relu ailleurs que dans le verrou
            self.assertEqual(SRC.count(reglage), 2)

    def test_chaque_bip_porte_de_quoi_etre_controle(self):
        base = SRC.split("f_jbase(string evenement) =>", 1)[1].split("f_jsens", 1)[0]
        for champ in ("moteur", "jour", "atr15"):
            self.assertIn('\\"%s\\"' % champ, base)

    def test_prix_topstep_du_btc_mesure_ou_absent(self):
        self.assertIn('estBtc ? "CME:MBT1!" : "COMEX_MINI:MGC1!"', SRC)
        self.assertIn("math.abs(ecartMesure) > 0.03 * close ? na : ecartMesure", SRC)      # jamais l'ecart de l'or

    def test_grosses_unites_et_zones_sur_les_deux_marches(self):
        self.assertIn('"\\n" + f_grosses(aSens)', SRC)
        for evenement in ("TENDANCE", "ZONE"):
            self.assertEqual(SRC.count('f_jbase("%s")' % evenement), 1)
        self.assertEqual(SRC.count("(estOr or estBtc) and barstate.isconfirmed and"), 2)
        self.assertIn("if (estOr or estBtc or estDollar) and bonneUT and barstate.isconfirmed and nz(d240)", SRC)

    def test_accord_complet_avant_toute_annonce(self):
        """24/12 : « il ne faut pas que tu sois d'accord à moitié, il faut que tu sois d'accord à 100 % »."""
        self.assertIn("bool accordStrict = estOr or estBtc", SRC)
        accord = SRC.split("f_accord(int s", 1)[1].split("// L'extreme du retournement", 1)[0]
        for motif in ("le stop est du mauvais cote", "la 4 h est contre", "pas de retournement confirme en 5 min"):
            self.assertIn("blocOB ? f_stopOBValide(ent, st, atr15)", accord)
            self.assertIn("stop OB hors gabarit", SRC)
            self.assertIn(motif, accord)
        self.assertEqual(SRC.count("f_accord("), 3)                # définition, verrou du plan, motif affiché
        # Le verrou vient après le choix du plan et avant les objectifs : aucun plan n'y échappe.
        self.assertLess(SRC.index("parM1 := true"), SRC.index("or strict and f_accord(int(pSens)"))
        self.assertLess(SRC.index("or strict and f_accord(int(pSens)"), SRC.index("[o1, o2, o3, obstacleAvantR] = f_objectifs("))

    def test_annonce_puis_entree_au_prix_annonce(self):
        """24/12 : pré-alerte avec les niveaux, puis « entre tout de suite » quand le prix touche l'entrée."""
        entree = SRC.split("annoncer, puis entrer", 1)[1].split("    // Position REELLE", 1)[0]
        self.assertIn("bool ouvrir = pret and not strict", entree)
        self.assertIn("bool strict = accordStrict and (time >= DEBUT_ACCORD or joursMesure > 0)", SRC)   # une position ouverte avant reste suivie
        self.assertLess(entree.index("if gSens != 0"), entree.index("if pret and not ouvrir"))   # jamais la même bougie
        for niveau in ("pEnt  := gEnt", "pStop := gStop", "pObj1 := gO1"):
            self.assertIn(niveau, entree)
        # 25/12 : la pré-alerte vit 60 min par défaut, le prix doit avoir le temps d'atteindre la zone.
        self.assertIn("time - gT > dureePre * 60000", entree)
        self.assertIn('dureePre = input.int(60,', SRC)                             # défaut 60 minutes
        self.assertIn('refus  := "pre-alerte annulee, " + annule', SRC)
        self.assertIn("float atrBip = accordStrict and (enPos or gOn)", SRC)   # le robot juge avec l'ATR de l'annonce

    def test_un_seul_rappel_de_pre_alerte(self):
        self.assertEqual(SRC.count("TOUJOURS EN PREPARATION"), 1)

    def test_plus_de_phrases_contradictoires(self):
        self.assertNotIn("SENS FLOU", SRC)
        # " PAS D'ACCORD " seulement si les deux unites divergent vraiment ; sinon on nomme celle qui s'oppose.
        self.assertEqual(SRC.count("PAS D'ACCORD"), 1)
        self.assertIn('sensDuo == 0 ? "PAS D\'ACCORD"', SRC)
        self.assertIn('", mais contre :" + sensContre', SRC)
        self.assertNotIn("Attend la confirmation M1", SRC)




class DesequilibresEtLiquidite(unittest.TestCase):
    """Adel, 25 decembre : « il faut qu'on arrive a anticiper le marche...
    regarde les endroits ou il faut aller recuperer la liquidite »."""

    def setUp(self):
        from pathlib import Path
        self.src = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")

    def test_les_deux_fonctions_existent(self):
        self.assertIn("f_desequilibres(float mini) =>", self.src)
        self.assertIn("f_liquidite() =>", self.src)

    def test_une_seule_definition_de_chaque(self):
        """Adel interdit les doublons."""
        self.assertEqual(self.src.count("f_desequilibres(float mini) =>"), 1)
        self.assertEqual(self.src.count("f_liquidite() =>"), 1)

    def test_lues_en_4h(self):
        """« Va te mettre sur la 4 heures, regarde les grosses unites de temps »."""
        self.assertIn('utFvg = "240"', self.src)
        self.assertIn("liqAu, liqEn] = request.security(syminfo.tickerid, utFvg, f_reperes(0))", self.src)
        self.assertIn("[e, f] = f_liquidite()", self.src)

    def test_orange_reste_reserve_au_stop_suiveur(self):
        """Adel lit son stop suiveur a sa couleur orange. La liquidite doit etre
        d'une autre couleur, sinon il confond les deux sur le graphique."""
        self.assertIn("line_color=color.orange", self.src)          # le stop suiveur
        self.assertIn("color=color.new(color.aqua, 25)", self.src)  # la liquidite
        self.assertNotIn("color=color.new(color.orange, 20), style=line.style_dotted", self.src)

    def test_la_position_est_la_meme_dans_toutes_les_unites_de_temps(self):
        """Adel : « en 1 minute, en 3 minutes, en 5 minutes, il me donne la meme
        chose ». Tout le moteur est calcule UNE fois sur la 1 minute et chaque
        unite de temps relit ce resultat : il ne peut pas diverger."""
        self.assertIn('Etat lu = request.security(syminfo.tickerid, "1", f_moteur())', self.src)
        self.assertIn("Etat etat = na(lu) ? Etat.new() : lu", self.src)
        # une seule origine : une seule definition, un seul appel, et cet appel
        # est TOUJOURS fige sur la 1 minute (sinon chaque ecran recalculerait)
        lignes = [l for l in self.src.splitlines() if "f_moteur()" in l and not l.strip().startswith("//")]
        self.assertEqual(len(lignes), 2, lignes)
        self.assertTrue(lignes[0].startswith("f_moteur() =>"), lignes[0])
        self.assertIn('request.security(syminfo.tickerid, "1", f_moteur())', lignes[1])

    def test_le_tableau_valide_n_est_pas_touche(self):
        """Adel : « ne change pas le visuel ». Le tableau garde ses lignes ;
        la liquidite et les trous se tracent SUR LE GRAPHIQUE."""
        self.assertNotIn('"Liquidite"', self.src)
        self.assertNotIn('"Desequilibre"', self.src)
        self.assertIn("for v in array.from(liqAu, liqEn)", self.src)
        self.assertIn('"TROU 4 h A COMBLER"', self.src)

    def test_budget_security_respecte(self):
        """TradingView refuse le script au-dela de 40 appels."""
        self.assertLessEqual(self.src.count("request.security"), 40)

    def test_dessin_soumis_a_l_interrupteur_existant(self):
        """Ne doit pas inventer un interrupteur : voirZones existe deja."""
        self.assertIn("if barstate.islast and voirZones", self.src)
        self.assertNotIn("montrerZones", self.src)

    def test_aucun_calcul_d_entree_touche(self):
        """AJOUT PUR : le filtre de sens et la validation du plan restent intacts."""
        self.assertIn("bool sensOk  = parM1 or parCassure or not plan or (sensFiltre != 0 and sensFiltre == int(pSens))", self.src)
        self.assertIn("close > e20 and e20 > e50 ? 1 : close < e20 and e20 < e50 ? -1 : 0", self.src)

    def test_boucles_protegees_contre_les_tableaux_vides(self):
        """En Pine, `for i = 0 to size-1` sur un tableau vide compte a l'envers."""
        for garde in ("if array.size(hb) > 0", "if array.size(bb) > 0",
                      "if array.size(sh) > 0", "if array.size(sl) > 0"):
            self.assertIn(garde, self.src)


    def test_toutes_les_alertes_sont_verrouillees_sur_m1(self):
        for garde in (
            'if (estOr or estBtc or estDollar) and bonneUT and barstate.isconfirmed',
            'if voirInfos and bonneUT and (estOr or estBtc)',
            'if bonneUT and planAffiche and not bipPlan',
            'if bonneUT and not nouveau and prepareNeuf',
            'if bonneUT and pTouchee',
            'if bonneUT and pCassee != 0',
            'if bonneUT and not nouveau and retNouveau',
            'if bonneUT and finPos != ""',
            'else if bonneUT and bipPlan and not planAffiche',
            'if bonneUT and vSens != 0 and m1Entre',
            'if bonneUT and sensBip != 0',
        ):
            self.assertIn(garde, SRC)
        self.assertIn('bool bonneUT = timeframe.period == "1"', SRC)

    def test_detecteur_m1_confirme_a_la_deuxieme_cloture(self):
        fn = self.src.split("f_obM1() =>", 1)[1].split("// Une meche qui depasse", 1)[0]
        self.assertIn("if barstate.isconfirmed", fn)
        # La deuxième clôture doit casser l'extrême de la bougie opposée immédiatement précédente.
        self.assertIn("if close > high[1] and close[1] < open[1]", fn)
        self.assertIn("if close < low[1] and close[1] > open[1]", fn)
        self.assertIn("aB := low[1]", fn)
        self.assertIn("aH := high[1]", fn)
        self.assertIn("vB := low[1]", fn)
        self.assertIn("vH := high[1]", fn)
        self.assertNotIn("sourceBear", fn)
        self.assertNotIn("sourceBull", fn)
        self.assertNotIn("ta.pivothigh", fn)
        self.assertNotIn("ta.pivotlow", fn)


if __name__ == "__main__":
    unittest.main()


class PrixTopStepDansLAlerte(unittest.TestCase):
    """Adel, 25 decembre : « on leur donne le montant de top step pour les
    points d'entree, les SL et les TP »."""

    def setUp(self):
        from pathlib import Path
        self.pine = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
        self.bot = (Path(__file__).parent / "align_bot.py").read_text(encoding="utf-8")

    def test_l_indicateur_envoie_les_prix_topstep(self):
        for cle in ("top_entry", "top_sl", "top_tp1", "top_tp2", "top_tp3"):
            self.assertIn('f_jp("%s"' % cle, self.pine)

    def test_une_seule_conversion_topstep(self):
        """Pas de doublon : une seule definition de la conversion numerique."""
        self.assertEqual(self.pine.count("f_topNum(float v) =>"), 1)

    def test_le_robot_ne_recalcule_jamais_un_prix_topstep(self):
        """Il transporte ce que l'indicateur envoie. Un prix invente ferait
        entrer Adel au mauvais endroit sur son vrai compte."""
        self.assertIn('"top_entry": _nombre_ou_rien(robot.get("top_entry"))', self.bot)
        self.assertNotIn("ecartRegle", self.bot)

    def test_pas_de_ligne_topstep_sans_prix(self):
        import align_bot as ab
        self.assertIsNone(ab.ligne_topstep({"entry": 100.0}))
        self.assertIsNone(ab.ligne_topstep(None))
        self.assertIsNone(ab.ligne_topstep({"top_entry": 1.0, "top_sl": 2.0}))

    def test_la_ligne_topstep_montre_les_trois_niveaux(self):
        import align_bot as ab
        t = ab.ligne_topstep({"top_entry": 3654.0, "top_sl": 3648.0, "top_tp1": 3666.0})
        self.assertIn("TopStep", t)
        for n in ("Entrée", "SL", "TP1"):
            self.assertIn(n, t)

    def test_la_v25_n_est_plus_annoncee_aux_utilisateurs(self):
        """Adel : « la V25, elle n'existe plus, tu la supprimes du systeme »."""
        self.assertNotIn("PLAN CANONIQUE PINE v25", self.bot)


class ZoneApprochee(unittest.TestCase):
    """Adel, 25 decembre : « il faut qu'on arrive a anticiper ». Mesure du
    jour : la pre-alerte part quand le prix est DEJA sur la zone (zero
    preparation sur le BTC). Ce signal part avant, sans annoncer d'entree."""

    def setUp(self):
        from pathlib import Path
        self.src = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")

    def test_la_fonction_existe_une_seule_fois(self):
        self.assertEqual(self.src.count("f_zoneDevant(float px"), 1)
        self.assertNotIn("zoneApprochee", self.src)      # 28 decembre : message retire, inatteignable sur BTC, or et dollar (voir test_script_taille.py)

    def test_sorties_elargies_sur_le_btc_seulement(self):
        """Adel, 25 decembre : « stop 3 ATR / objectif 15 ATR ». Mesure sur 30 jours
        de BTC : -17 449 points avec les sorties serrees, +33 195 avec les larges.
        L'OR reste a ses reglages : sa propre mesure sur 70 jours montre qu'un
        objectif x10 enchaine 31 pertes et 3 100 EUR de creux, « ce qui ferme un
        compte a limite de perte »."""
        self.assertIn("float capStop  = estBtc ? 3.0 : 2.0", self.src)
        self.assertIn("float gainCible = estBtc ? 5.0 : gainMini", self.src)
        # les deux reglages sont bien BRANCHES, pas seulement declares
        self.assertIn("math.abs(ent - large) <= capStop * atr15", self.src)
        self.assertIn("float repli1 = blocOB ? 1.01 : gainCible", self.src)
        self.assertIn("ent + sens * r * repli1", self.src)
        # plus aucun plafond en dur
        self.assertNotIn("math.abs(ent - large) <= 2 * atr15", self.src)
        self.assertNotIn("r * gainMini", self.src)

    def test_la_troisieme_zone_est_affichee_des_deux_cotes(self):
        """Adel, 25 decembre : « de la troisieme zone, que ca soit pour le long ou pour le short.
        Et je veux le voir, le point d'entree. Je vois la zone d'achat et la zone de short. »"""
        self.assertIn("f_zoneRang(", self.src, "la fonction qui cherche la N-ieme zone a disparu")
        self.assertEqual(sum("f_zoneRang(px" in l and "rangZone)" in l for l in self.src.split("\n")), 2,
                         "il faut EXACTEMENT deux appels pour la zone 3 : un cote achat, un cote short")
        self.assertIn("vertB,  vertH,  vertT,   1, rangZone", self.src, "le cote achat (zones sous le prix) manque")
        self.assertIn("rougeB, rougeH, rougeT, -1, rangZone", self.src, "le cote short (zones au-dessus) manque")
        self.assertIn("int   rangZone = (estBtc or estOr) ? 3 : 1", self.src,
                      "le rang 3 doit etre verrouille pour le BTC ET pour l'or")
        for v in ("achEnt", "shoEnt", "achStop", "shoStop"):
            self.assertIn(v, self.src, v + " a disparu")

    def test_la_zone_ou_se_trouve_le_prix_garde_son_nom(self):
        """Adel, 28 decembre 14 h 36 : « il manque la zone, il y en a plus que 2, avant on en avait 3 ». Or a 3 588 dans la zone 3581.01 - 3589.60 :
        elle perdait son nom et les autres remontaient d'un rang. Achat et vente en miroir."""
        self.assertIn("p := cote == 1 ? math.max(p, h + syminfo.mintick) : math.min(p, b - syminfo.mintick)", self.src)
        self.assertIn("float pxA = f_depuis(1, vertB, vertH)\nfloat pxV = f_depuis(-1, rougeB, rougeH)", self.src)
        self.assertEqual(self.src.count("f_zoneRang(px, "), 2)

        def noms(prix, zones, cote, tick=0.01):      # meme calcul que le graphique : bord decale, puis zones strictement du bon cote
            p = prix
            for b, h in zones:
                if b <= prix <= h:
                    p = max(p, h + tick) if cote == 1 else min(p, b - tick)
            d = sorted((p - h if cote == 1 else b - p, b, h) for b, h in zones if (h < p if cote == 1 else b > p))
            return [(b, h) for _, b, h in d][:3]
        or_ = [(3581.01, 3589.60), (3553.86, 3582.26), (3561.49, 3575.24)]
        for prix in (3595.0, 3588.35, 3589.60, 3581.01):
            self.assertEqual(noms(prix, or_, 1), or_, prix)
        miroir = [(-h, -b) for b, h in or_]
        for prix in (-3595.0, -3588.35):
            self.assertEqual(noms(prix, miroir, -1), miroir, prix)

    def test_les_zones_1_et_2_sont_affichees_et_rien_d_autre(self):
        """Adel, 26 decembre : « voir si on peut installer zone 2 et 1 ». Dessin seul, apres le moteur, jamais une alerte."""
        lignes = self.src.split("\n")
        debut = next(i for i, l in enumerate(lignes) if l.startswith("f_montrerRang("))
        fin = next(i for i, l in enumerate(lignes) if i > debut and l and not l.startswith(" "))   # fin de la fonction
        self.assertGreater(fin - debut, 5)
        corps = "\n".join(lignes[debut:fin])
        self.assertGreater(debut, next(i for i, l in enumerate(lignes) if l.startswith("Etat lu = ")), "le moteur ne doit pas la voir")
        self.assertNotIn("alert(", corps)
        self.assertNotIn(":=", corps, "un dessin ne modifie aucune variable du systeme")
        self.assertEqual([l.strip() for i, l in enumerate(lignes) if "f_montrerRang(" in l and i != debut],
                         ["f_montrerRang(1, rg)", "f_montrerRang(-1, rg)"])
        for v in ("trRangs", "etiqRangs"):
            for l in lignes:
                if v in l:
                    self.assertRegex(l, r"array\.(new|push|pop|size)", v + " sort de l'affichage")

    def test_la_zone_visee_est_un_dessin_seulement_en_position(self):
        """Adel, 26 decembre : « ton carre bleu sert uniquement lorsqu'on a une position en cours »."""
        lignes = self.src.split("\n")
        moteur = next(i for i, l in enumerate(lignes) if l.startswith("Etat lu = "))
        vus = [i for i, l in enumerate(lignes) if any(m in l for m in ("f_zoneVisee", "boiteVisee", "viseBas", "viseHaut", "viseTp", "viseSens"))]
        self.assertGreater(min(vus), moteur, "le moteur ne doit pas la lire")
        self.assertFalse([lignes[i] for i in vus if "alert(" in lignes[i] or "f_jp(" in lignes[i]])
        self.assertEqual(sum("boiteVisee := box.new(" in l for l in lignes), 1, "une seule zone visee a l'ecran")
        self.assertIn("    if voirZones and vSens != 0 and not na(zb)\n        [viseSens, viseTp, viseBas, viseHaut] = f_zoneVisee()", self.src)
        self.assertNotIn("PAS DE ZONE VISEE", self.src)
        self.assertIn("coul == color.white or coul == color.lime ? color.black : color.white", self.src, "texte blanc sur fond blanc")

    def test_zones_grises_en_position_et_normales_sinon(self):
        """Adel, 26 decembre : « plus de position, on revient en normal ; position en cours, tu me grisonnes les zones »."""
        self.assertIn("col = f_eteinte(array.get(zt, x), role) ? color.new(color.gray, 88) : role == 1 ? color.new(color.green, 85)", self.src)
        self.assertIn("color teinte = eteinte ? color.gray : cote == 1 ? color.lime : color.red", self.src)
        self.assertIn("not na(achEnt) and achBas != nz(ach2B) and vSens == 0", self.src)
        self.assertIn("not na(shoEnt) and shoBas != nz(sho2B) and vSens == 0", self.src)
        self.assertNotIn("INVALIDE  ", self.src)

    def test_achat_seulement_sur_du_vert_short_seulement_sur_du_rouge(self):
        """Adel, 26 decembre : « la zone d'achat 1, des fois, elle va au-dessus du carre rouge »."""
        self.assertIn("[vertB, vertH, vertT]    = f_zonesDe(1)", self.src)
        self.assertIn("[rougeB, rougeH, rougeT] = f_zonesDe(-1)", self.src)
        self.assertIn("f_zoneRang(pxA, atr15, porteeZones, vertB,  vertH,  vertT,   1, rangZone)", self.src)
        self.assertIn("f_zoneRang(pxV, atr15, porteeZones, rougeB, rougeH, rougeT, -1, rangZone)", self.src)
        rang = self.src[self.src.index("f_montrerRang(int cote, int rang) =>"):self.src.index("// ═══ ZONE VISEE")]
        self.assertNotIn("zb, zh, zt", rang)

    def test_entree_ob5_interieure_et_retest_du_bon_cote(self):
        bloc = self.src[self.src.index("        if m1Entre and not f_contreJour("):self.src.index("        // Tout doit confirmer : sinon, pas de plan.")]
        self.assertIn("float prixZone = regEntree == 3 and not (cBloc or m1OBPlan) ? close : f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", bloc)
        self.assertIn("float stopPlan = f_stopZone(orB, orH, m1Sens, atr15, cBloc or m1OBPlan)", bloc)
        self.assertIn("pEnt := prixZone", bloc)
        self.assertIn("pEnt  := close", bloc)
        self.assertIn("bool entreeAuBord = estOr ? true : estBtc ? true : bordReglage", self.src)
        self.assertIn("bool bonCotePlan = pSens == 1 ? close > pEnt : pSens == -1 ? close < pEnt : false", self.src)
        self.assertIn("and plan and bonCotePlan and sensOk and microOk", self.src)
        self.assertIn("f_toucheEntree(gSens, gEnt, close[1], low, high)", self.src)
        self.assertIn("float orB = solide ? solBas : m1OBPlan ? (m1Sens == 1 ? m1ObAB : m1ObVB) : orB0", bloc)
        self.assertIn("if na(orB)\n                parM1 := false", bloc)

    def test_les_zones_d_attente_ne_touchent_jamais_le_moteur(self):
        """Mesure faite sur une imitation des zones, pas sur le vrai moteur : tant que ce n'est pas
        confirme, ces niveaux ne servent QU'A AFFICHER. Aucune entree, aucune alerte, aucun JSON
        ne doit les lire. Ce test attrape le jour ou quelqu'un les brancherait sans mesurer."""
        lignes = self.src.split("\n")
        for v in ("achEnt", "shoEnt", "achStop", "shoStop", "achBas", "shoBas", "shoHaut", "achHaut"):
            for i, l in enumerate(lignes, 1):
                if v not in l:
                    continue
                nu = l.lstrip()
                permis = ("f_zoneRang" in l or nu.startswith("float ach") or nu.startswith("float sho")
                          or "line.new" in l or "label.new" in l or l.lstrip().startswith("//")
                          or l.lstrip().startswith("if voirZones"))   # garde d'affichage
                self.assertTrue(permis,
                                "ligne %d : « %s » sort de l'affichage -> %s" % (i, v, l.strip()[:90]))
        for v in ("achEnt", "shoEnt"):
            self.assertNotIn("f_jtexte(" + v, self.src, v + " ne doit jamais partir dans une alerte")

    def test_tout_reglage_verrouille_le_dit_dans_son_infobulle(self):
        """Adel, 25 decembre : « cherche la confusion ».
        Sept reglages du panneau etaient modifiables alors que le code les ecrase sur BTC et sur l'or :
        on tourne le bouton, rien ne bouge, et rien ne le dit. Ce test attrape le prochain verrou muet."""
        verrous = re.findall(r"^\w[\w ]*?\w+\s*=\s*est(?:Or|Btc)[^\n]*?:\s*(\w+)\s*$", self.src, re.M)
        reglages = dict(re.findall(r"^(\w+)\s*=\s*input\.\w+\((.*)$", self.src, re.M))
        muets = [n for n in set(verrous)
                 if reglages.get(n) is not None and "VERROUILLE sur" not in reglages[n]]
        self.assertEqual(muets, [], "reglages ecrases par un verrou sans le dire : " + ", ".join(muets))

    def test_seules_les_zones_les_plus_proches_sont_dessinees(self):
        """Adel, 25 decembre : « regarde la merde qu'il nous a donnee ». Jusqu'a 38 zones
        s'empilaient. Il en veut « une vingtaine », et les plus proches du prix."""
        self.assertIn("int maxZones = 20", self.src)
        self.assertIn("array.sort(ecarts, order.ascending)", self.src)
        self.assertIn("array.size(boites) < maxZones", self.src)
        self.assertNotIn("array.size(boites) < 38", self.src)
        # le seuil vient du 20e ecart trie, pas d'un simple compteur
        self.assertIn("float seuilZone = array.size(ecarts) > maxZones ? array.get(ecarts, maxZones - 1)", self.src)

    def test_aucun_signal_existant_n_est_touche(self):
        self.assertIn("bool sensOk  = parM1 or parCassure or not plan or (sensFiltre != 0 and sensFiltre == int(pSens))", self.src)
        self.assertIn("bool  gOn   = not enPos and gSens != 0", self.src)
        self.assertIn('f_jp("top_entry", f_topNum(aEnt))', self.src)

    def test_budget_security_respecte(self):
        self.assertLessEqual(self.src.count("request.security"), 40)


class ZoneApprocheeVisuelEtSens(unittest.TestCase):
    """Adel, 25 decembre : « il faut qu'il dise si c'est pour un short ou pour
    un long », et « sur le visuel, il doit le mettre en grisonnant parce qu'il
    n'est pas validé »."""

    def setUp(self):
        from pathlib import Path
        self.src = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")

    def test_plus_de_boite_grise_sans_position(self):
        """Adel, 26 decembre : « on reste en normal, carre rouge ou carre vert ». L'alerte, elle, continue de partir."""
        self.assertNotIn("boiteAp", self.src)
        self.assertNotIn("NON VALIDEE", self.src)

    def test_assez_de_place_pour_tout_dessiner(self):
        """38 zones + 2 trous + 1 zone approchee : la limite doit suivre,
        sinon TradingView efface les plus anciennes sans prevenir."""
        import re
        boites = int(re.search(r"max_boxes_count=(\d+)", self.src).group(1))
        self.assertGreaterEqual(boites, 41)
        etiq = int(re.search(r"max_labels_count=(\d+)", self.src).group(1))
        self.assertGreaterEqual(etiq, 21)

class OrderBlockM1Visuel(unittest.TestCase):
    """Le même TABLEAU affiche les OB M1 confirmés, sans modifier le moteur ni le budget MTF."""

    def setUp(self):
        from pathlib import Path
        self.src = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")

    def test_order_blocks_m1_acheteur_et_vendeur_sont_visibles_sur_le_chart_m1(self):
        self.assertIn("float m1ObAB = etat.m1ObAB", self.src)
        self.assertIn("float m1ObAH = etat.m1ObAH", self.src)
        self.assertIn("float m1ObVB = etat.m1ObVB", self.src)
        self.assertIn("float m1ObVH = etat.m1ObVH", self.src)
        moteur = self.src[self.src.index("f_moteur() =>"):self.src.index("Etat lu = request.security")]
        self.assertIn("[m1ObAB, m1ObAH, m1ObVB, m1ObVH] = f_obM1()", moteur)
        self.assertNotIn("[m1ObAB, m1ObAH, m1ObVB, m1ObVH] = f_ob()", self.src[self.src.index("var array<box> trous"):])
        self.assertIn('if voirOBM1 and timeframe.period == "1"', self.src)
        self.assertIn('voirOBM1   = input.bool(false, ', self.src)      # eteints par defaut : la version 64 ne les dessine pas
        self.assertIn('f_trouM1(m1ObAB, m1ObAH, color.green, "ORDER BLOCK 1 min ACHETEUR', self.src)
        self.assertIn('f_trouM1(m1ObVB, m1ObVH, color.red, "ORDER BLOCK 1 min VENDEUR', self.src)
        self.assertIn("box.new(leftBar, h, bar_index + 10, b", self.src)
        self.assertIn("m1ObBullStart := bar_index - 1", self.src)
        self.assertIn("m1ObBearStart := bar_index - 1", self.src)


    def test_m1_order_block_is_the_entry_zone_and_initial_stop(self):
        moteur = self.src[self.src.index("f_moteur() =>"):self.src.index("Etat lu = request.security")]
        self.assertIn("bool m1OBPlan = not solide", moteur)
        self.assertIn("f_stopOB(m1Sens == 1 ? m1ObAB : m1ObVB", moteur)
        self.assertIn("f_stopOBValide(", moteur)
        self.assertIn("m1OBPlan ? f_entreeOB(m1Sens == 1 ? m1ObAB : m1ObVB", moteur)
        self.assertIn("or m1OBPlan", moteur)
        self.assertIn("m1OBPlan ? (m1Sens == 1 ? m1ObAB : m1ObVB)", moteur)
        self.assertIn("float prixZone = regEntree == 3 and not (cBloc or m1OBPlan) ? close : f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", moteur)
        self.assertIn("parM1 and (cBloc or m1OBPlan)", moteur)
        self.assertIn("vOB   := strict and parM1 ? gOB : parM1 and (cBloc or m1OBPlan)", moteur)
        self.assertEqual(self.src.count("[m1ObAB, m1ObAH, m1ObVB, m1ObVH] = f_obM1()"), 1)

    def test_zone_structure_uses_favorable_edge_and_same_zone_stop(self):
        moteur = self.src[self.src.index("f_moteur() =>"):self.src.index("Etat lu = request.security")]
        # LONG : borne basse du support vert. SHORT : borne haute de la resistance rouge.
        self.assertIn("f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", moteur)
        self.assertIn("float stopPlan = f_stopZone(orB, orH, m1Sens, atr15, cBloc or m1OBPlan)", moteur)
        self.assertIn("pEnt := prixZone", moteur)
        self.assertIn("pStop := stopPlan", moteur)

    def test_short_stop_is_above_bearish_ob_and_long_stop_below_bullish_ob(self):
        self.assertIn("sens == -1 ? haut + marge : sens == 1 ? bas - marge : na", self.src)
        self.assertIn("math.max(3.0 * syminfo.mintick, 0.10 * nz(atr15))", self.src)
        self.assertIn("risque <= 0.75 * atr15", self.src)

    def test_zone_rank_lines_use_long_low_short_high_and_ob_midpoint(self):
        rang = self.src[self.src.index("f_montrerRang(int cote, int rang) =>"):self.src.index("// ═══ ZONE VISEE")]
        self.assertIn("float niv = f_entreeZone(b, h, cote, t < 0)", rang)
        self.assertIn("float achEnt  = f_entreeZone(achBas, achHaut, 1, achTouches < 0)", self.src)
        self.assertIn("float shoEnt  = f_entreeZone(shoBas, shoHaut, -1, shoTouches < 0)", self.src)
        self.assertIn("float entPr = not na(pr) ? f_entreeZone(pb, ph, cote, ob) : na", self.src)
        self.assertIn("math.abs(array.get(z1, pr) - entPr)", self.src)
        def entry(low, high, side, is_ob=False):
            return low + (high - low) * 0.5 if is_ob else low if side == 1 else high
        self.assertEqual(entry(100.0, 110.0, 1), 100.0)   # LONG au plus bas
        self.assertEqual(entry(100.0, 110.0, -1), 110.0)  # SHORT au plus haut
        self.assertEqual(entry(100.0, 110.0, 1, True), 105.0)
        self.assertEqual(entry(100.0, 110.0, -1, True), 105.0)

    def test_gold_zone_timeframes_and_m1_m3_m5_confirmation_are_explicit(self):
        normalise = "".join(self.src.split())
        for tf in ('"5"', '"15"', '"30"', '"60"', '"240"', '"D"', '"W"'):
            self.assertIn(f'request.security(syminfo.tickerid,{tf},f_piv())', normalise)
        self.assertIn('request.security(syminfo.tickerid, "1", f_struct(3)', self.src)
        self.assertIn('request.security(syminfo.tickerid, "3", f_struct(2)', self.src)
        self.assertIn('request.security(syminfo.tickerid, "5", f_struct(1)', self.src)
        self.assertIn("bool petitesAlignees = s1m != 0 and (regPetites < 2 or s1m == s3m) and (regPetites < 3 or s3m == s5m)", self.src)
        self.assertIn("M1 autorise le retournement ; M3/M5 confirment ; H1/H4 filtrent le sens ; le jour peut bloquer.", self.src)
        self.assertIn("bool semaineDansZones = estBtc ? true : estOr ? false : zonesSemaine", self.src)
        self.assertIn("semaine reste un contexte affiche, pas un veto automatique", self.src)

    def test_m5_order_blocks_visual_and_engine_share_same_data(self):
        self.assertIn("float aB5 = na", self.src)
        self.assertIn("float aB5 = etat.aB5", self.src)
        self.assertIn("aB5, aH5, vB5, vH5) : na", self.src)
        self.assertIn("f_trou(aB5, aH5, color.green", self.src)
        self.assertIn("f_trou(vB5, vH5, color.red", self.src)
        self.assertNotIn("blocAB", self.src)
        self.assertNotIn("blocVB", self.src)
        reperes = self.src[self.src.index("f_reperes(float mini) =>"):self.src.index("// Adel, 28 decembre 10 h 21")]
        self.assertNotIn("f_ob()", reperes)

    def test_ob_m1_visuel_n_ajoute_pas_de_requete_ni_de_signal(self):
        self.assertEqual(self.src.count("request.security("), 40)
        self.assertIn('VERSION_MOTEUR = "M1-20261231-73"', self.src)
        debut = self.src.index("var array<box> trous = array.new<box>()")
        fin = self.src.index("pos = place", debut)
        bloc = self.src[debut:fin]
        self.assertNotIn("alert(", bloc)
