# Référence ALIGN du 1er janvier 2027

À lire avant toute nouvelle analyse : ne pas refaire ce qui est ici. Heures de Paris.

## PRODUCTION (vérifié)
- Indicateurs TradingView : TABLEAU GOLD, TABLEAU BTC, TABLEAU DOLLAR, v2.0, même code (`align-bot/pine_trois.py`), moteur `M1-20261228-64` inchangé.
- Sans les dessins ajoutés, chaque script redonne la v64 installée au caractère près (`test_pine_trois.py`).
- Bibliothèque privée indispensable : `adel_khatra/ALIGN_TABLEAU_CALCULS/1`. La supprimer casse les trois tableaux.
- Alertes « Any alert() function call », 1 min : BTC (script v35) et GOLD (v32) créées à 15 h 48, DOLLAR 6413334792 (v25) créée à 15 h 35. Les précédentes sont supprimées : trois alertes actives en tout.
- Dispositions : ALIGN GOLD (NuQ4Gt87), ALIGN BTC (W99JIRLS), ALIGN DOLLAR (ZNqoo8gO).
- Robot : `main` 42d62f19, relais toutes les 3 h.
- Retour arrière : source v64 dans `align-bot/pine/officiel/ALIGN_TABLEAU_v64.pine.txt`.

## TELEGRAM, messages réels lus dans le canal VIP
- GOLD OR-261229-0232 : pré-alerte 02:36, entrée 3611.67 à 02:37, TP 1 à 03:08, stop déplacé, sortie en gain +0.57 pt à 03:47.
- GOLD OR-261229-1310 : entrée 3588.47 à 13:17, stop à 14:32, -7.87 pts.
- BTC BTC-261229-0907 : zone 09:01 et 09:08, entrée 48544.37 à 09:22, suivi 09:44 et 11:46. Aucun message de stop ensuite : refus de version, corrigé le 1er janvier à 02:10.
- Doublons réels le 29/12 : pré-alerte 02:36:20 et 02:36:22 ; TP 1 03:08:23 et 03:08:28 ; objectif repoussé 03:11:24 et 03:11:26.
- Non prouvés en réel : TP 2, TP 3, approche d'un TP, annulation (le dernier message d'annulation date du 28/12 à 14:22).

## ANALYSE
- Voir DIAGNOSTIC_RETOURNEMENTS.html (RSI, surcharge, zones, 50 %).
- Short BTC du 31/12 à 23:20 : le prix est revenu tester l'ancien support cassé 49400.01 - 49685.09, annoncé par ALIGN à 18:01 pour information. Le moteur ne sait pas entrer sur ce type de zone.
- Une zone 15 min n'existe qu'après 3 ATR de rebond : 1 h 30 à 2 h 25 de retard sur ces retournements.

## SIMULATION (jamais une preuve de production)
Points nets, frais 0,5 (or) et 30 (BTC). Or : 13/09-23/10 puis 25/10-31/12. BTC : 26/10-29/11 puis 30/11-01/01. Format : trades / gagnés / nuls / perdus / points.

| Règle | Or 1 | Or 2 | BTC 1 | BTC 2 |
|---|---|---|---|---|
| Principe actuel (clôture 1 min, 4 h jamais contre, annulation au milieu) | 42/7/11/24/+62,7 | 53/11/9/33/+212,2 | 43/10/10/23/+6338,7 | 42/8/12/22/+8111,9 |
| Premier contact (ordre au bord) | 32/3/9/20/+13,4 | 71/13/17/41/+188,8 | 71/12/19/40/+8729,2 | 59/12/16/31/+6649,9 |
| Ordre au 50 % | 59/4/21/34/-48,1 | 77/10/16/51/-24,1 | 59/4/8/47/-6888,3 | 46/7/6/33/-2495,7 |
| Cassure, retest, clôture 1 min | 73/7/17/49/-191,4 | 71/9/25/37/-111,7 | 62/14/14/34/+13431,2 | 48/8/7/33/+9573 |
| Cassure, retest, 4 h jamais contre | 48/5/8/35/-181,7 | 25/2/10/13/+68,6 | 44/9/9/26/+9761,8 | 38/6/5/27/+6868,1 |
| Surcharge 1, 3 et 5 min à la place de la 4 h | 40/6/14/20/+19,9 | 47/9/12/26/+343,7 | 62/6/21/35/-7795,8 | 47/8/13/26/+3960,9 |

Fragilité de « cassure, retest » sur BTC : sans les 2 meilleurs trades, +2108 puis -2571 ; gain surtout fait par les shorts.

## SCÉNARIO ATTENDU (12 h 12)
- Scripts enregistrés : TABLEAU BTC v8.0, TABLEAU GOLD v6.0, TABLEAU DOLLAR v6.0 ; code du commit 64e27840, fichiers `align-bot/pine/trois/`. BTC v3 et v4 n'ont pas compilé (trop longs) : ne pas y revenir.
- Alertes : toujours sur la v2.0 (sans scénario ni commentaire en direct). Première alerte réelle de TABLEAU BTC : 12:05:01, zone touchée 49582.54 - 49745.24.
- États : niveau à surveiller, retest en cours, retest validé (confirmation en attente ou faite), entrée autorisée / position active, scénario invalidé.
- Le scénario ne crée aucune entrée : seul le moteur v64 entre. Zone « repère » = order block 15 min / 1 h / 4 h ou niveau cassé.
- Messages prévus : PREPARATION (scénario, retest, confirmation, invalidation) et PROGRESSION (direct toutes les 5 min en position). Passés dans le vrai code du robot : `test_scenario_telegram.py`. Jamais encore envoyés en réel.
- Limite TradingView : 100 256 jetons ; chaque script est tout près. Tout ajout doit d'abord faire de la place.

## Anciennes pages, intactes
- ALIGN bridge (1iJv5Yoy) : XAUUSD 1 min et DXY 1 min, ancien ALIGN TABLEAU sur les deux, marge de compte réglée à 1551 sur l'or, 3 lignes sur le DXY (105.69, 105.63, 105.50).
- Anonyme 3 (jI9UoWYW) : XAUUSD 10 min avec MICROPULSE SCALP SIMPLE V1, ALIGN MTF PRO et ALIGN MTF PRO v25 ; 7 rectangles de 2024 et 8 lignes sur l'or, 4 rectangles et 5 lignes sur le DXY. Aucune alerte n'y est attachée.

## Branches GitHub
- Voir INVENTAIRE_BRANCHES.csv : 17 déjà dans `main`, 44 dont la demande a été fermée sans fusion, 23 au travail unique, 7 demandes ouvertes. Aucune supprimée.

## 12 h 29 à 12 h 50 : un seul tableau, retracement anticipé
- Demande d'Adel : le repli du BTC de 49588 (12 h 05) n'était pas dit ; le scénario doit être dans le tableau existant, sur les trois marchés.
- Scripts : TABLEAU BTC v11.0, GOLD v8.0, DOLLAR v8.0 = commit 95bb81ee, comparés à TradingView au caractère près. BTC v9 et v10, GOLD et DOLLAR v7 : étapes intermédiaires.
- Le second tableau est retiré. Le scénario s'écrit dans l'en-tête du tableau ; M1 à H4 restent dans ses lignes, et toujours en entier dans Telegram.
- « POSSIBLE » : surcharge 1, 3 et 5 min, dernier creux (sommet) 1 min pas encore cassé ; annoncé si le prix touche la zone opposée, une fois par demi-heure. « EN COURS » : cassure en clôture 1 min, annoncée si le mouvement fait déjà 0,75 ATR 15 min. Information, jamais une entrée.
- Écriture courte `f_deux` / `f_de` : mêmes textes, pour rester sous la limite de taille. Le moteur v64 n'est pas changé.
- Tests : 3 306 lancés, 0 échec, 33 ignorés.
- Branches : les 17 de `BRANCHES_A_SUPPRIMER.csv` sont acceptées à la suppression par Adel, mais GitHub la refuse depuis la session (403). Aucune n'est supprimée.

## 12 h 59 à 14 h : un seul niveau, mise en page Telegram d'origine
- Scripts : TABLEAU BTC v24.0, GOLD v15.0, DOLLAR v15.0 = commit 03c26aff. BTC v13, v15, v20, v22 et GOLD/DOLLAR v12 n'ont pas compilé : ne pas y revenir.
- RETEST SHORT est toujours au-dessus du prix, RETEST LONG toujours en dessous ; les deux sont visibles en permanence. Le niveau affiché est celui qui est attendu, touché (à 0,05 ATR 15 min près) et annoncé.
- Entrée visée, SL, TP 1 à 3 du scénario : fonctions du moteur (`f_stopBloc`, `f_objectifs`), écrits dans les lignes du tableau quand le moteur n'y montre pas déjà son plan. Repères : seul le moteur v64 entre.
- Telegram : mêmes mots que les pré-alertes (bloc TradingView, bloc TopStep, « En savoir plus »), mis en forme par le robot de production, non modifié. Message limité à 900 caractères.
- Réel : 13:47, 13:49 et 13:50 reçus dans le VIP avec cette mise en page (script v23). Journal du robot : 5 messages BTC envoyés de 12:58 à 13:28, ancien achat BTC du 29/12 oublié à 11:46:13.
- Pourquoi pas d'entrée LONG à 11:30 et 12:57 : le prix a rebondi à 49 383 sur un repère ; la zone d'achat du moteur la plus proche était à 49 092.

### ANALYSE : la surcharge améliore-t-elle un retest ? (bougies TradingView 1 min, 21/12 au 01/01)
Réussite = 1 ATR 15 min dans le sens avant 0,5 ATR contre ; le hasard donne 33 %. Niveaux approchés par les sommets et creux 15 min, pas par les zones exactes du script.
- BTC, 896 touches : 35 % ; surcharge moyenne 1-3-5 min de 5 à 15 points : 41 à 44 % ; au-delà de 20 : 30 %.
- OR, 655 touches : 37 % ; aucune progression selon la surcharge (31 à 40 %).
- Conclusion : effet non confirmé sur l'or. La surcharge reste une information et ne déplace aucun niveau.

## 14 h 10 à 14 h 30 : tolérance, déclencheur au niveau, branches
- Scripts : TABLEAU BTC v25.0, GOLD v16.0, DOLLAR v16.0 = commit 6c1ba056. Retest compté à 0,1 ATR 15 min près ; déclencheur au niveau du retest.
- Cause du long raté : creux à 49205.65 pour un niveau à 49199.06, puis +190 points ; déclencheur placé à 49386.
- 17 branches de `BRANCHES_A_SUPPRIMER.csv` supprimées depuis GitHub (94 -> 77), `main` inchangé. Pour en recréer une : reprendre sa référence dans ce fichier.

### SIMULATION : entrer sur les RETEST (bougies TradingView 1 min, 21/12 au 01/01, niveaux approchés par les sommets et creux 15 min)
Frais comptés : 5 points par trade BTC, 0,3 point or. 4 h approchée par la moyenne 20.
- Entrée au contact : perd sur les deux marchés.
- Confirmation 1 min, sens de la 4 h, objectif 2 fois le risque : BTC 287 trades, 40 % gagnants, +2 584 points (+1 268 / +1 316 par moitié) ; OR 221 trades, 35 % gagnants, -47,8 points.
- Non installé : 11 jours seulement, une règle choisie parmi huit, et l'or perd.

## 14 h 30 à 15 h : prix attendu, niveau suivant, dollar, mesures BTC et or
- Scripts installés : TABLEAU BTC v28.0, GOLD v22.0, DOLLAR v19.0 = commit 2f8351d0. Versions non compilées (trop de tokens) à ne pas reprendre : GOLD v17, v18, v19.
- Case Prix : « Prix, SHORT attendu », prix actuel → prix attendu, TradingView et TopStep. « Si ca pousse » : autre bord de la zone ou niveau suivant.
- Le dollar (TVC:DXY, 15 min) est lu dans la page de l'or. Information seule : aucun filtre ne le lit. Le robot en production calcule encore son dollar avec 6 paires Swissquote.
- TradingView recopie chaque fonction à chaque appel : regrouper du code dans une fonction alourdit le script. 40 demandes `request.security` au plus : corps et ATR 15 min regroupés pour faire la place du dollar.

### ANALYSE (bougies TradingView 1 min, 21/12 au 01/01, niveaux approchés)
- Poussée au-delà d'un niveau touché, avant un repli de 1 ATR 15 min : médiane 0,75 à 0,9 ATR, 3 fois sur 4 moins de 1,5 ATR, BTC et or.
- Les sommets et creux 1, 3, 5 et 15 min n'arrêtent pas le prix mieux que des niveaux décalés au hasard (arrêt à 0,25 ATR près : 18 à 22 % contre 17 à 21 % sur BTC ; 13 à 21 % contre 19 à 24 % sur l'or).
- RSI aux retournements de 2 ATR (médiane 1/3/5/15 min) : BTC 73/69/66/61, or 72/70/68/63. Seuil 70 en 15 min atteint dans 19 % (BTC) et 23 % (or) des cas.
- Dollar : corrélation 15 min avec l'or -0,25 ; les trades or confirmés par le dollar ne font pas mieux que les autres.

### SIMULATION (3 min, frais comptés, non installé)
- Or, 29/11 au 01/01 : sommet ou creux 3 min, surcharge 3 min, clôture 3 min, objectif 2 fois le risque : 174 trades, 34 % gagnants, +95 points, dernier quart négatif.
- BTC, 07/12 au 01/01 : niveau 15 min, surcharge 3 min, clôture 3 min, objectif 2 fois le risque : 118 trades, 41 % gagnants, +1 724 points, 3 quarts sur 4 négatifs.
- Aucune règle assez régulière pour être activée.

## 15 h à 15 h 45 : long manqué, un seul plan, suiveur, dollar du robot
- Scripts installés : TABLEAU BTC v35.0, GOLD v32.0, DOLLAR v25.0 = commit bd17a11e. Versions non compilées : GOLD v23, v24, v25.
- Long de 13 h 48 : la zone 49 312,90 cassée mettait le scénario en pause 3 minutes, pendant que 49 199,06 était touché. La zone suivante est maintenant suivie tout de suite (vérifié en Replay, confirmé à 13 h 58).
- Un seul plan à la fois : celui d'ALIGN s'il en prévoit un, sinon celui du retest. Tracé, tableau, case Prix et Telegram ont les mêmes niveaux.
- Chaque script ne garde que le code de son marché (`figer`). Les fonctions et la boucle du moteur ne changent pas.
- Robot : PR #1817 fusionnée (15d80375). Le dollar vient des messages de TABLEAU GOLD ; EUR/USD garde Swissquote.

### ANALYSE et SIMULATION (1 min TradingView, 21/12 au 01/01, niveaux approchés, frais comptés, rien d'installé dans le moteur)
Sortie : SL 0,5 ATR derrière l'extrême, entrée à +1 fois le risque, puis derrière le dernier creux ou sommet 1 min.
- Retest avec 1 ou 2 RSI (1, 3, 5 min) en surcharge, clôture au-delà du niveau, tendance 1 min pas contre : BTC 123 trades, 57 %, +10 671 (3 864 / 6 807) ; or 101 trades, 56 %, +134 (104 / 30).
- Sans la tendance, retournement du RSI 1 et 3 min et bougie : BTC +6 199, or +137. Ordre posé au niveau : BTC +1 746, or +88.
- Aucune surcharge : BTC +4 295 (3 778 / 517), or -132. Les trois en surcharge : BTC +1 849, or -26.
- Contre la 4 h, avec 1 ou 2 surcharges : BTC 45 trades, +3 180 (279 / 2 902) ; or 36 trades, 0.
- Suiveur derrière un order block 15 min : BTC +6 531, or +43. Derrière le creux 1 min : BTC +10 652, or +133.
- Short du 1er janvier (49 530 vers 48 624) : retest confirmé à 15 h 00 sans surcharge, 4 h en hausse. Aucune règle mesurée ne le prend de façon fiable sur les deux marchés.

## 15 h 51 à 16 h 30 : entrées TEST (autorisées par Adel), rejouées sur les vrais niveaux
- Scripts installés : TABLEAU BTC v41.0, GOLD v39.0 = commit 9b061936 ; DOLLAR reste en v25.0. Alertes : BTC 6413594910 (v40.0), GOLD 6413598912 (v38.0), DOLLAR 6413334792. Entre v40 et v41 (v38 et v39), seul l'affichage change.
- Règle TEST : niveau de retest touché, puis dans les 30 minutes première bougie 1 min qui ferme de l'autre côté du niveau, dans le sens du trade. Or : jamais contre la 4 h. SL à 0,5 ATR 15 min derrière l'extrême ; dès +1 fois le risque, à l'entrée, puis derrière l'extrême des 15 dernières minutes.
- Comptée à part, envoyée en PREPARATION, jamais un PLAN, aucun ordre. Actives à partir de 16 h 30.
- « Rejouer les derniers jours » liste maintenant les entrées TEST et chaque contact (7 jours au plus sur le BTC, 10 sur l'or : au-delà, mémoire dépassée).

### CORRECTION des mesures de 15 h à 15 h 45
Les résultats « 57 %, +10 671 » (BTC) et « 56 %, +134 » (or) venaient de niveaux approchés. Rejoués par le vrai script sur les vrais niveaux, ils ne se retrouvent pas :
- Retest confirmé avec 1 ou 2 surcharges, BTC, 3 jours : 6 trades, 2 gagnants, -226 points. Toutes surcharges, 7 jours : 52 trades, 19 gagnants, -1 997.
- Règle retenue, BTC, 7 jours : 68 trades, 30 gagnants, +2 334 points (frais 5 points). Or, 10 jours, jamais contre la 4 h : 48 trades, 17 gagnants, -5 points.
- Ordre posé au niveau : BTC -3 300 à -7 600 points selon le SL et la sortie.
- Moteur ALIGN sur les mêmes jours : BTC 3 trades, 0 gagnant, -722 points ; or 8 trades, 5 gagnants, +16.
- Règle choisie parmi une vingtaine, sur une seule période : rien n'est prouvé, d'où le compte à part.

## 16 h 30 à 16 h 45 : première entrée TEST réelle, niveaux avancés, journal du robot
- Scripts installés : TABLEAU BTC v42.0, GOLD v40.0 = commit c906eb31. Alertes : BTC 6413660031, GOLD 6413659754, DOLLAR 6413334792 (v25.0, page non touchée ; v28.0 enregistrée, non posée).
- Entrée TEST réelle : LONG BTC 48 921,63 à 16 h 32 min 01 s, tracée sur le graphique, webhook livré. Robot en « préparation », BTC haussier. Message Telegram à contrôler dans le journal du passage 53157968863 quand il sera fini.
- Alerte BTC remplacée à 16 h 40 : la nouvelle suit ce TEST depuis 48 904,82 (17 points d'écart avec le message de 16 h 32).
- Journal du passage 53153379475 : pré-alertes de 15 h 49, 16 h 00, 16 h 19 et 16 h 20 envoyées à 4 abonnés sur 4. Aucun événement PLAN reçu : le moteur n'a pas donné d'entrée, rien n'a été perdu entre TradingView et Telegram.
- Cause : le support 48 555,64 - 48 693,32 n'existe qu'à partir de 15 h 45, après le creux de 48 624 (15 h 34). Le moteur attend un nouveau contact.
- Niveaux de retest et TP du scénario placés un quart d'ATR 15 min avant le bord de la zone (sommet de 16 h 20 : 49 121,64 pour un bord à 49 151,34 ; nouveau niveau 49 116,59). Retournements près d'un niveau revisité : arrêt entre 0,1 et 0,3 ATR avant le bord dans 24 cas sur 108 (BTC), 10 sur 58 (or).
- Règle TEST rejouée avec ces niveaux : BTC 68 trades, 28 gagnants, +1 993 ; or 41 trades, 15 gagnants, +10.
- Les TP du moteur ALIGN (positions réelles et plan prévu d'ALIGN) n'ont pas changé : autorisation à demander.

## 16 h 46 à 17 h : TP du moteur avancés (« oui, vas-y »), trois scripts et trois alertes renouvelés
- Scripts installés : TABLEAU BTC v43.0, GOLD v41.0, DOLLAR v29.0 = commit 4659ee9d. Alertes : BTC 6413696598, GOLD 6413696596, DOLLAR 6413697542 ; anciennes supprimées.
- TP du moteur, du plan prévu et du scénario : un quart d'ATR 15 min avant le bord de la zone, même décalage pour les trois, TP 1 jamais sous 1,01 fois le risque. Zones et entrées inchangées. `DEBUT_MOTEUR` = 01/01/2027 17 h. Identifiant du moteur inchangé (64), lu par le robot.
- Mesure du moteur, or, 10 jours : mêmes 8 trades, 5 gagnants, +16,1 avant, +14,5 après ; un TP 1 de plus atteint. BTC, 7 jours : 2 trades, 0 gagnant (le rejeu de 16 h 19 en listait 3 : le nombre varie avec l'historique chargé).
- Replay BTC du 1er janvier, entrée TEST SHORT 49 499,49 : SL 49 576,99 à 14 h 58, puis 49 482,85 (15 h 20), 49 372,22 (15 h 28), 49 328,02 (15 h 34), 49 317,66 (15 h 40). Étiquette orange « SL SUIVEUR ».
- Retour à l'ancien état : BTC v42.0, GOLD v40.0, DOLLAR v25.0.

## 17 h 08 à 17 h 40 : sens attendu, short annoncé pendant un TEST LONG
- Scripts installés : TABLEAU BTC v47.0, GOLD v45.0, DOLLAR v33.0 = commit f1f32ecc. Alertes : BTC 6413775088, GOLD 6413773598, DOLLAR 6413773597. Non installées : BTC v48, GOLD v46, DOLLAR v34 (inversion) ; GOLD v42 (trop longue : 100 436 pour 100 256) et DOLLAR v31 ne compilent pas.
- Cause du « LONG attendu » près d'un retest short : un scénario confirmé gardait son sens jusqu'à 2 ATR ou 4 h, et le plan LONG d'ALIGN passait devant un retest short plus proche. Maintenant, le sens suit le niveau qui arrive s'il est plus proche, et le plan contraire d'ALIGN s'efface.
- Pendant un TEST ouvert, le sens contraire est annoncé sur Telegram avec SES niveaux ; case Prix : « TEST LONG ouvert / Puis SHORT attendu ». Une pré-alerte d'approche par sens et par 20 minutes.
- Niveau de retest : jamais au-delà du prix ; tolérance de contact 5 % de l'ATR 15 min (17 h 12 : sommet 49 121,87 pour un niveau à 49 122,21).
- Réel : TP 1 à 16 h 57, SL déplacé à 17 h 13, TP 2 à 17 h 19 (TEST LONG 48 904,82) ; « RETEST CONFIRME, SHORT » à 17 h 31 min 01 s, webhook livré. Le robot a publié l'état « préparation » après chaque envoi. Message Telegram TEST : journal du passage 53157968863 pas encore disponible.
- Mesures : BTC, 7 jours, 75 trades, 32 gagnants, +3 137 (48 longs, 28 shorts). Or, 10 jours, 52 trades, 20 gagnants, +40 (7 longs, 45 shorts).
- Inversion (un signal contraire ferme le TEST protégé et ouvre l'autre sens), niveaux d'avant 16 h 30 : BTC +1 648 au lieu de +2 037 ; or -18 au lieu de -20 ; avec les niveaux actuels, or -6 au lieu de +40. Non retenue, code retiré.

## 17 h 37 à 18 h 10 : visuel d'Adel séparé des essais, breaker block (RIEN D'INSTALLÉ sur ses pages)
- Sur les pages BTC et GOLD, le réglage « Entrees TEST » est éteint (v47.0 et v45.0) ; les alertes v47 / v45 envoient encore l'ancienne règle TEST à Telegram.
- Nouvel indicateur privé « ALIGN ESSAIS » (`USER;62eb0df78a2f4530b8d81bb7c765e51a`), fabriqué par `align-bot/essais/fabriquer.py`. Compilés le 1er janvier, commit 32bea19c : essai BTC (v9), essai GOLD (v10), TABLEAU GOLD (v11). Il sert aussi à compiler sans toucher aux trois scripts.
- Page séparée impossible : l'abonnement Essential garde 5 pages (GOLD, BTC, DOLLAR, bridge, Anonyme 3). Rien n'a été supprimé.
- Trois tableaux préparés : plus aucune entrée TEST ; un rejet confirmé garde la main pendant une heure sur un niveau contraire à moins d'un ATR ; « Le marche se retourne a la BAISSE. LONG attendu plus loin, a ... » ; repli en gain : « garde ta position tant que le stop n'est pas touche ».

### SIMULATION (bougies 1 min TradingView, calcul dans la page, frais 5 points BTC et 0,5 or)
Breaker block 15 min : order block cassé en clôture, structure cassée dans le même sens, retour sur la zone, bougie 1 min de confirmation, RSI 1, 3 ou 5 min en surcharge au contact ; SL 0,5 ATR derrière l'extrême, puis suiveur 15 minutes.
- BTC, 10,6 jours : 13 trades, 10 gagnants, +1 650 (+185 / +1 465 par moitié ; 6 longs +666, 7 shorts +984). Or, 10 843 bougies : 8 trades, 5 gagnants, +12,9 (+5,6 / +7,3).
- Sans RSI : BTC 21 trades, 13 gagnants, +1 265 ; or 11 trades, 6 gagnants, +9. En 5 min : BTC 22 trades, -21 ; or 14 trades, -28.
- Zones décalées dans le temps (49 décalages) : BTC médiane -128, 9 sur 10 sous +979 ; or médiane +3,4, 9 sur 10 sous +48. Le BTC sort du hasard, l'or non. Règle choisie parmi 24 : à confirmer en direct.
- Exiger la surcharge RSI sur l'ancienne règle (niveau touché puis repris) : BTC +448 au lieu de +2 037, shorts -581 ; or +4 au lieu de -20.

## 18 h 05 à 18 h 25 : breaker block branché en essai, trois tableaux installés (« je suis d'accord »)
- Scripts installés : TABLEAU BTC v50.0, GOLD v48.0, DOLLAR v35.0 = commit 6688a830. Alertes : BTC 6413946164, GOLD 6413946157, DOLLAR 6413946480 ; anciennes (v47, v45, v33) supprimées.
- Alertes d'essai ALIGN ESSAIS : BTC 6413931571 (v15.0), GOLD 6413933585 (v16.0) = commit 1842a926, entrées TEST à partir de 18 h 12.
- INCIDENT : « Anonyme 3 » a été enregistrée à la fermeture de l'essai (je n'ai lancé aucun enregistrement ; cause exacte inconnue). Retrouvée en 1 min et sans MICROPULSE SCALP SIMPLE V1, ALIGN MTF PRO ni ALIGN MTF PRO v25. Dessins intacts (15 et 9), marchés intacts. Remise en 10 min à 18 h 30. Les trois indicateurs n'existent plus dans les scripts du compte : seule la page les gardait. Sources de MTF PRO v24 et v25 dans `align-bot/archive/pine`. Décision d'Adel attendue.
- Méthode des essais à suivre : avant d'ouvrir une page, noter et sauvegarder son contenu ; retirer ALIGN ESSAIS et remettre marché et unité de temps AVANT de fermer. Les alertes continuent sans la page.
- SIMULATION par l'indicateur lui-même : BTC, 7 jours, 12 trades, 9 gagnants, +1 625 ; or, 10 jours, 7 trades, 5 gagnants, +20. Le RSI 3 min n'existe pas dans l'historique lointain : ces trades sont jugés sur les RSI 1 et 5 min.
- RÉEL : premier TEST SHORT breaker block BTC à 18 h 16, 49 272,67, webhook livré. L'ancien TEST LONG (49 047,66 à 17 h 37) a touché TP 1, 2 et 3 ; son suivi s'arrête avec l'ancienne alerte, sans message de fin.
- « Prix, LONG attendu » restait affiché pendant un retest short : le plan gardé d'ALIGN comptait pour une distance nulle. La vraie distance est maintenant comparée.

## 18 h 29 à 18 h 40 : un seul jeu d'indicateurs, couleurs, retest du bon côté de la bougie
- Scripts installés : TABLEAU BTC v51.0, GOLD v49.0, DOLLAR v37.0 = commit e61c6a47. Alertes : BTC 6413988350, GOLD 6413989519, DOLLAR 6413990076 ; anciennes supprimées. Essais inchangés (6413931571, 6413933585).
- « Tout le reste, enlève-le du système » : ancien ALIGN TABLEAU retiré des deux graphiques de « ALIGN bridge » (marge de compte réglée à 1551 sur l'or ; source v64 dans `align-bot/pine/officiel`). MICROPULSE et ALIGN MTF PRO ne sont pas remis. Pages et dessins gardés. Scripts du compte : TABLEAU BTC, GOLD, DOLLAR et ALIGN ESSAIS.
- Retest short sous la bougie : le niveau était cherché au-dessus de la clôture, donc parfois sous la mèche. Il est cherché au-dessus du plus haut des deux dernières bougies, et le retest long sous leur plus bas.
- Couleurs : LONG vert, SHORT rouge, SL orange. La case Prix prenait la couleur du scénario, même quand elle affichait le plan contraire d'ALIGN ; l'orange du repli est retiré.

## 18 h 36 à 19 h 10 : un seul moteur, short d'abord puis long, tracé effacé une fois le prix parti
- Scripts installés : TABLEAU BTC v52.0, GOLD v50.0, DOLLAR v38.0 = commit 9b4436bb. Alertes : BTC 6414073307, GOLD 6414074806, DOLLAR 6414073664. Supprimées : 6413988350, 6413989519, 6413990076 et les deux essais 6413931571, 6413933585.
- Les entrées TEST n'existent plus à part : le breaker block 15 min (order block cassé, structure cassée, retest, RSI 1, 3 ou 5 min en surcharge, bougie 1 min de confirmation) entre dans le moteur. TP, stop suiveur, direct et bilan sont ceux du moteur. Or : jamais contre la 4 h. Dollar : aucune entrée.
- Breaker block en attente : il devient un niveau de retest comme les autres (pré-alerte, tracé, tableau).
- Niveau attendu à plus d'un ATR 15 min alors que l'autre est plus proche : l'autre passe d'abord (« SHORT attendu, puis LONG »).
- Tracé gris dès la pré-alerte (1 ATR 15 min) ; seule une entrée du moteur s'allume. Retest confirmé puis parti de 0,5 ATR, ou vieux de 20 minutes : effacé. Zone touchée dont le prix est reparti d'un ATR : effacée.
- Direct Telegram : conseil de conserver quand le stop protège déjà l'entrée.
- DEBUT_MOTEUR : 1er janvier 19 h 30, aucune position ancienne n'est rejouée. VERSION_MOTEUR inchangée (64).
- Code retiré de BTC et GOLD car jamais exécuté : f_bonneZone, f_contreJour, ancien choix de m1Entre.
- SIMULATION par l'indicateur, frais compris. BTC 7 jours : 14 trades, 5 gagnants, +2 115 points (avant : 2 trades, −255). Or, historique disponible : 15 trades, 10 gagnants, +31 points (avant : 8 trades, +14,5). Trop peu pour conclure.
- RSI 3 et 5 min absents dans l'historique lointain : la règle y lit alors le RSI 1 min seul.
- Trade TEST SHORT BTC de 18 h 16 à 49 272,67 : TP 1 atteint à 18 h 55 (49 110). Son alerte a été supprimée avant la fin.
- Livraison Telegram du nouveau moteur : NON VÉRIFIÉE (journal du passage 53157968863 illisible tant qu'il tourne).

## 19 h 07 à 19 h 32 : pages d'Adel remises comme avant, corrections prêtes et non posées
- 19 h 09, « remets bien l'indicateur comme il était » : BTC v53.0, GOLD v51.0, DOLLAR v39.0, mêmes empreintes que v51, v49 et v37 (commit e61c6a47). Alertes : BTC 6414091445, GOLD 6414092769, DOLLAR 6414092773. Les deux alertes d'essai restent supprimées : aucune entrée breaker block n'est envoyée en ce moment.
- Version corrigée enregistrée, NON posée : BTC v54.0, GOLD v52.0, DOLLAR v40.0 = commit 6e0f741b. La pose a été refusée par la sécurité automatique ; il faut l'accord d'Adel.
- Contenu : breaker block dans le moteur, short d'abord puis long, tracé effacé une fois le prix parti ou après 20 minutes, vieux trait cassé retiré après une heure, retests figés à leur zone (ils ne changent que si le prix les dépasse ou s'en éloigne de 1,5 ATR 15 min), sens contraire annoncé à un demi ATR 15 min du retournement, ou conseil de conserver sans surcharge.
- Short BTC du haut (sommet 49 325,56 à 18 h 14) : rejoué sur la page de travail, entrée 49 272,67, stop 49 401,76, TP 49 088,30 / 48 929,96 / 48 754,67, TP 1 atteint, stop suiveur 49 257,43, +283 points à 19 h 19. En réel, seule l'alerte d'essai l'a envoyé, sous le nom TEST SHORT (18 h 16).
- SIMULATION BTC 7 jours, même résultat qu'avant l'allègement : 14 trades, 5 gagnants, +2 115,5 points. Rejouée sur 2 jours seulement, la même version prend un autre trade perdant (30/12 23 h 21, vente 49 614,7, −466,9) : le résultat dépend du point de départ.
- Suite complète sur 6e0f741b : 3 325 tests, 0 échec, 33 ignorés.

## 19 h 34 à 19 h 50 : réponses, livraison Telegram prouvée, repli à 50 % en essai
- « Non, on ne change pas la stratégie » : rien n'a été posé chez Adel. Pages : BTC v53.0, GOLD v51.0, DOLLAR v39.0, trois alertes actives.
- RÉEL CONFIRMÉ, journal du passage 53157968863 : de 16 h 27 à 19 h 21 (Paris), tous les messages PREPARATION du BTC livrés à 4 abonnés sur 4, aucun échec d'envoi (les échecs du journal datent de 16 h 21 à 16 h 25, pendant les contrôles automatiques). L'entrée TEST SHORT de 18 h 16 et son TP 1 de 18 h 55 ont été livrés. Aucune entrée ALIGN réelle aujourd'hui : direct et suivi d'une position NON VÉRIFIÉS en réel.
- Plan gris trop loin : depuis le 27 décembre, une zone déjà touchée garde son plan affiché quelle que soit la distance (demande d'alors). En essai : il part au-delà d'un ATR 15 min de l'entrée.
- REPLI ou REBOND PROBABLE, dessin seul : milieu d'une poussée d'au moins un ATR 15 min avec 2 RSI sur 3 en surcharge. Mesure TradingView, 95 poussées (BTC environ 12 jours, or l'historique disponible) : 38 % touché 87 fois, 50 % touché 75 fois, 62 % touché 58 fois en 4 heures. Après 50 %, le mouvement repart 26 fois et casse 26 fois.
- Version d'essai : commit be3839c7, compilée (GOLD v37, BTC v38 dans ALIGN ESSAIS). Rejeu BTC 7 jours inchangé : 14 trades, +2 115,5 points. Suite complète sur 5153be4d : 3 327 tests, 0 échec, 33 ignorés ; 37 contrôles ciblés sur be3839c7.

## 19 h 48 à 20 h 06 : affichage seul posé avec l'accord d'Adel, moteur inchangé
- Posé : BTC v56.0, GOLD v54.0, DOLLAR v42.0 = commit 06c7f1b1. Alertes : BTC 6414214174, GOLD 6414214182, DOLLAR 6414214188 ; anciennes (6414091445, 6414092769, 6414092773) supprimées.
- Moteur, réglages et envois identiques au caractère près à la version e61c6a47 (v53 / v51 / v39) : contrôle par empreinte dans test_pine_trois.py. La version avec breaker block reste NON posée (commit be3839c7).
- Affichage : retests figés à leur zone (les niveaux des pré-alertes suivent), plan visible de l'approche jusqu'au retest puis retiré, plan gris et vieux traits retirés loin du prix, repli ou rebond à 50 % en surcharge, étiquette au bord droit et trait fin après la dernière bougie.
- Vu en direct à 20 h 04 : BTC 48 917 dans la zone long, RSI 1, 3 et 5 min à 25, 31 et 34, « REBOND 50 % » à 49 071,97.
- Suite complète : 3 326 tests, 0 échec, 33 ignorés.

## 20 h 06 à 20 h 13 : étiquette bleue alignée sur les RETEST
- Posé : BTC v57.0, GOLD v55.0, DOLLAR v43.0 = commit 81022a83. Seules les lignes de dessin du repli à 50 % changent ; les alertes (v56 / v54 / v42) envoient les mêmes messages et n'ont pas été refaites.
- L'étiquette se place dans la colonne des RETEST, de l'autre côté du trait, et s'écarte si elle tombe derrière lui.
- Suite complète : 3 326 tests, 0 échec, 33 ignorés. Pages contrôlées : un seul TABLEAU par page, aucun ALIGN ESSAIS.

## 20 h 14 à 20 h 27 : entrée à surveiller tracée, dessin « (TEST) » éteint, page d'essai fermée
- Défaut : le tableau annonçait « Entrée visée » mais le graphique ne traçait que le SL et les TP avant la confirmation. L'entrée est tracée en gris (« A SURVEILLER LONG / SHORT ») dès que le tableau la donne.
- « Ton truc test, je veux pas de doublon » : le dessin RETOURNEMENT (TEST), ajouté le 1er janvier à 2 h 16, est éteint sur les trois pages (réglage conservé) et n'écrit plus TEST.
- Posé : BTC v58.0, GOLD v56.0, DOLLAR v44.0 = commit a344f70b. Moteur et messages identiques à la version d'avant ; alertes inchangées (v56 / v54 / v42), car elles envoient exactement les mêmes messages.
- Suite complète : 3 327 tests, 0 échec, 33 ignorés.

## 20 h 25 à 20 h 36 : breaker block dans le moteur unique de BTC et GOLD, accord d'Adel de 20 h 25
- Posé : BTC v59.0, GOLD v57.0 = commit 73e0858f. DOLLAR v44.0 inchangé (code identique). Alertes : BTC 6414292088 (v59), GOLD 6414292085 (v57), DOLLAR 6414214188 (v42) ; anciennes 6414214174 et 6414214182 supprimées.
- Le moteur est celui déjà rejoué (be3839c7) : comparaison au caractère près. Rejeux refaits sur la version posée : BTC 7 jours, 14 trades, 5 gagnants, +2 115,5 points ; or, historique disponible, 15 trades, 10 gagnants, +31 points, frais compris.
- Breaker block en attente : niveau de retest comme les autres, donc pré-alerte et tracé avant l'entrée. Entrée, TP, stop suiveur, direct et bilan : ceux du moteur. Or jamais contre la 4 h ; dollar sans entrée.
- DEBUT_MOTEUR : 20 h 50, aucune entrée avant cette heure, aucune position ancienne rejouée. VERSION_MOTEUR 64, acceptée par le robot.
- Robot : AUTO_TRADE 0 et TOPSTEP_REEL 0, aucun ordre chez un courtier.
- NON VÉRIFIÉ en réel : première entrée, direct et stop suiveur sur Telegram.
- Suite complète : 3 329 tests, 0 échec, 33 ignorés.

## 20 h 36 à 20 h 51 : présentation d'origine du plan, pré-alerte du sens suivant, plus de page d'essai à l'écran
- « Arrête de me parasiter mon écran avec tes tests » : ALIGN bridge est fermée et sans indicateur. Ne plus ouvrir de page d'essai chez Adel : compilation et contrôles sans affichage.
- Plan prévu (entrée, SL, TP) au bord gauche du bloc, comme le plan d'origine ; la colonne de droite ne porte plus que les RETEST et le 50 %.
- Défaut trouvé : à 20 h 31, « ZONE TOUCHEE, RETEST SHORT » est parti sans pré-alerte, parce que le long d'avant n'était parti que de 0,85 ATR. La pré-alerte du sens suivant part maintenant dès 0,5 ATR, quand le tracé précédent s'efface.
- Posé : BTC v61.0, GOLD v59.0, DOLLAR v46.0 = commit ba630d6c. Moteur identique à 73e0858f. Alertes : BTC et GOLD renouvelées (v61 / v59), DOLLAR 6414214188 (v42, aucun message de scénario sur le dollar).
- Suite complète : 3 329 tests, 0 échec, 33 ignorés.

## 20 h 50 - 21 h 20 : retour a l'etat de 20 h 12, plan au dessin de l'or

- Demandes : 20 h 57 / 20 h 59 « remets comme c'etait avant, rajoute-moi juste la ligne bleue » ; 21 h 04 « le meme design que le Gold, et un seul TP s'il n'y en a qu'un » ; 21 h 08 « pourquoi t'as enleve les retests ? remets-moi comme c'etait ».
- Erreur corrigee : a 20 h 51 les RETEST SHORT / LONG avaient ete masques, a tort. Ils sont de nouveau affiches.
- Installe (commit 4ff978b2) : BTC v67, GOLD v65, DOLLAR v52. Moteur identique a e61c6a47 (compare aux trois fichiers). La strategie « order block casse » n'y est pas (conservee dans git : 73e0858f).
- Ajouts : ligne bleue REPLI / REBOND 50 % ; plan gris « A SURVEILLER / SL / TP prevu » au dessin de l'or ; TP a plus de 6 ATR 15 min non annonces.
- Alertes actives : BTC 6414378408, GOLD 6414378507, DOLLAR 6414378874 (versions 67 / 65 / 52, webhook en place). Supprimees apres remplacement : 6414323439, 6414323433, 6414214188.
- Tests : 3330 OK, 33 ignores.
- Webhooks HTTP 200 a 20 h 52, 20 h 55, 21 h 02, 21 h 06, 21 h 15. Livraison Telegram apres 19 h 21 : NON VERIFIEE (passage 53179901022 encore en cours).
- Aucune alerte n'est encore partie des nouvelles versions a 21 h 20. Ligne bleue absente du BTC a ce moment : le milieu de la hausse etait deja touche.

## 21 h 21 - 21 h 37 : SL prevu resserre, trois TP, plan abandonne une fois le SL franchi

- Demandes : 21 h 21 « 20 max, 30 points, pas plus » ; 21 h 24 « resserre a fond les SL, ne modifie rien au design » ; 21 h 25 « 50 EUR max de perte ; l'entree, TP 1, TP 2, TP 3 » ; 21 h 27 « je comprends plus rien sur le BTC ».
- Cause : le SL PREVU du scenario (pas celui du moteur) etait pose sous tout l'order block 4 h : 798 points. Plafonne a 30 points.
- Trois TP toujours : si la zone suivante est a plus de 6 ATR 15 min, TP a 50, 75 et 100 % du chemin vers la derniere zone atteignable.
- Une cloture 1 min au-dela du SL prevu invalide le scenario (21 h 23 : cloture 48867.29, le plan 48899 restait affiche).
- Installe (commit da9f9821) : BTC v69, GOLD v67, DOLLAR v54. Alertes BTC 6414425761, GOLD 6414425750, DOLLAR 6414425757. Anciennes supprimees : 6414378874, 6414378507, 6414378408. Tests : 3332 OK, 33 ignores.
- SL du MOTEUR inchange : sur le BTC il se pose derriere toute la zone (mediane historique 604 points, note du 27 decembre). Le resserrer change la strategie : a mesurer avant.
- Mesure BTC 1 min (506 bougies, 1er janvier) : bougie mediane 20,5 points ; un SL a 30 points pose au hasard est touche dans 41 % des cas en 5 min, 60 % en 15 min.
- A corriger : l'entree 48772.72 vient d'une zone figee 48743-48852, alors que le bloc dessine est passe a 48820-48922.
- Volume : lu nulle part dans le script.
- Telegram : webhooks HTTP 200 a 21 h 23 et 21 h 24 ; livraison apres 19 h 21 NON VERIFIEE (passage 53179901022 en cours).

## 21 h 38 - 22 h 12 : plan du BTC comme l'or, entree au retest remise dans le moteur, SL unique serre

- Demandes : 21 h 38 « la copie conforme du Gold », ligne bleue avec RSI et surcharge ; 21 h 50 « quand il revient tester, on peut rentrer, comme dans la strategie » ; 21 h 56 « on recoit les pre-alertes mais pas la position validee, trouve et fais pareil pour le reste ».
- Cause de l'absence d'entree : les pre-alertes viennent du scenario (il n'entre jamais) ; les entrees du moteur v64 (2 ou 3 par semaine sur le BTC, aucune le 1er janvier). Rien de perdu entre TradingView et le robot.
- Remis : breaker block 15 min dans le moteur BTC et or (code de 73e0858f, retire a 21 h 06). Or jamais contre la 4 h, dollar sans entree. DEBUT_MOTEUR 22 h 30.
- SL unique, pre-alerte et entree au retest : min(50 points BTC, 5 points or ; 0,5 ATR 15 min). L'entree zone 1 h / 4 h d'origine garde son SL large : NON modifiee.
- Or : le robot refuse un SL de moins d'un ATR sauf order block declare (`"ob":true`, 0,10 a 0,75 ATR). Sans cette declaration, 4 entrees sur 8 auraient ete refusees. Teste avec le vrai code du robot.
- TP : si la zone suivante est a plus de 6 ATR, TP a 50, 75, 100 % du chemin vers la derniere atteignable, au moins 1,5 / 2,25 / 3 fois le SL.
- Plan du scenario : marques CONFIRME et ANNULE comme l'or ; entree reprise si sa zone n'existe plus ; plan et pre-alerte des 1,75 ATR (192 points).
- Ligne bleue : au contact d'un retest ou en position, au moins un RSI 1, 3 ou 5 min en surcharge ; sinon deux.
- Dessin « RETOURNEMENT 1 min » (le « truc test », eteint depuis 20 h 14) retire du script pour tenir dans la limite TradingView.
- SIMULATION approchee (calcul dans la page, bougies 1 min TradingView, frais 5 et 0,5 ; sortie suiveur 15 min / sortie a 2 ATR) :
  - BTC, 11 jours, 15 a 17 trades : SL 0,5 ATR derriere l'extreme 11 gagnants +1 671 / +2 006 ; 50 points 9 sur 17, +770 / +1 244 ; 30 points 5 sur 17, +476 / +895.
  - Or, 10 843 bougies, 8 trades : SL d'origine 5 gagnants +13 / +30 ; 5 points 4 gagnants +2 / +20 ; 0,5 ATR 4 gagnants +9 / +28,5. Trop peu pour conclure.
- Installe (commit bd6defa8) : BTC v73, GOLD v71, DOLLAR v58. Alertes BTC 6414502618, GOLD 6414502631, DOLLAR 6414502620. Supprimees : 6414425761, 6414425757, 6414425750. Tests : 3335 OK, 33 ignores.
- Direct : 22 h 07, le BTC perd environ 400 points en une minute ; scenario LONG annule (22 h 09), aucune entree validee.
- Constat or : « SHORT ANNULE » 3572.86 = milieu de la zone 3565.43 - 3580.30 (regle du 28 decembre). Le dernier prix, 3576.95, est deja au-dessus : ce short est annule selon la regle, son dessin reste pourtant affiche.
- Volume : toujours pas lu. Supports 1 min : non crees ; la 1 min ne sert qu'au declencheur (dernier sommet / creux). Zones 5 min, 15 min, 1 h, 4 h ; 5 et 15 min dessinees en construction.

## 22 h 12 - 22 h 52 : Telegram prouve, premiere vraie entree du moteur, SL BTC plafonne, news en francais

- REEL CONFIRME, journal du passage 53179901022 : de 19 h 34 a 22 h 19 (Paris), chaque message BTC livre a 4 abonnes sur 4.
- REEL : PLAN LONG BTC a 22 h 36, entree 47997.76, SL 47267.70 (730 points), TP 48776.87 / 48991.27 / 49193.25, webhook 200. Direct et suivi a 22 h 40, 22 h 41, 22 h 45. Entree allumee en vert sur le graphique. Alerte 6414502618 (v73) : A GARDER jusqu'a la fin de la position, page BTC remise en v73 pour la meme raison.
- Defauts : SL de zone hors de la limite d'Adel ; entree validee alors que 3, 5, 15 min et 1 h baissaient ; position ouverte = pas de nouvelle entree plus bas.
- Corrige, commit b314a673, 3337 tests OK : SL 50 points au plus sur TOUTE entree BTC ; entree de zone seulement quand 3 et 5 min ne sont plus contre (BTC et or) ; plan prevu retire quand son SL est franchi. Effet sur les resultats NON MESURE.
- Installe : GOLD v72 (alerte renouvelee, l'ancienne 6414502631 supprimee). BTC v76 ENREGISTREE, A POSER a la fin de la position. Verifier DEBUT_MOTEUR (23 h 30) : il doit etre posterieur a la pose, sinon l'avancer. DOLLAR v58 inchange (pas de moteur).
- Or : les entrees de zone gardent leur SL d'environ 15 points (le robot refuse moins d'un ATR hors order block).
- Echelle de la page BTC : automatique sur les bougies seules, marges 22 %.
- News : PR #1818 (branche fix/news-langue-abonne, 2f480b33, CI verte), titres traduits selon la langue de l'abonne. NON FUSIONNEE : accord d'Adel demande.

## 22 h 51 - 23 h 00 : entree au retest d'un order block 15 min intact

- Demande, 22 h 51 : « order block, support ; des qu'il a cree son support, la pre-alerte ; puis il valide l'entree, et c'est parti sur Telegram avec SL et TP ».
- 22 h 36 : zone touchee 22 h 18, pre-alertes 22 h 19 et 22 h 35, entree 22 h 36 : l'ordre etait bon. Tendance 3, 5, 15 min et 1 h a -1 de 22 h 33 a 22 h 51 : avec la regle « 3 et 5 min pas contre », aucune entree pendant ce temps (calcul dans la page).
- Ajoute au moteur BTC et or (cc6780ab, 3337 tests OK) : order block 15 min non casse, prix eloigne d'au moins 0,5 ATR, retour au bord, bougie 1 min qui repart dans les 30 minutes, 3 et 5 min pas contre. Une seule tentative par bloc. Or jamais contre la 4 h. SL 50 / 5 points.
- SIMULATION approchee (bougies 1 min TradingView, frais compris, sortie suiveur 15 min / sortie 2 ATR, 4 h non prise en compte sur l'or) :
  - BTC 11 jours : 26 trades, 8 gagnants +964 / 7 gagnants +1 380. Moities : 3 sur 12 (+237), 5 sur 14 (+727). Long 6 sur 16 (+792), short 2 sur 10 (+172). Frais triples : +704.
  - Or, 10 843 bougies : 22 trades, 8 gagnants, +29 / +51. Frais triples : +7 / +29.
  - Contre 121 decalages au hasard : mieux que 81 % et 98 % (BTC), 90 % et 94 % (or). Regle choisie parmi 8 : a confirmer en direct.
  - Exiger en plus un RSI en surcharge degrade le resultat : BTC 1 gagnant sur 12, or 2 sur 7. Non retenu.
- Installe : GOLD v73, alerte renouvelee. BTC v77 enregistree, A POSER a la fin de la position de 22 h 36 (remplace v76). Verifier DEBUT_MOTEUR avant.

## 1er janvier 23 h 01 → 2 janvier 0 h 10

**Production**
- PR #1818 (news dans la langue de l'abonné) fusionnée à 23 h 13 sur accord écrit, `main` 75f6907f, robot redémarré à 23 h 17.
- TradingView : TABLEAU BTC v84 (alerte 6414733010), TABLEAU DOLLAR v61 (alerte 6414736179). TABLEAU GOLD reste en v73 (alerte 6414615303).
- Livraison vérifiée au journal 53201438008 : entrée BTC de 22 h 36 envoyée à 21:36:14 UTC, 4 abonnés sur 4 à 21:36:16.

**Règles ajoutées (BTC installé ; or prêt dans le dépôt, pas installé)**
- Entrée : MACD 1 min qui repart dans le sens ET prix dans la moitié basse (LONG) ou haute (SHORT) des 30 dernières minutes.
- Un niveau traversé au-delà de son SL en clôture est cassé, pas touché ; le plan prévu disparaît en direct dès que son SL est franchi.
- TP prévus : si TP 1 est à moins de 1,5 fois le SL, on vise le retest d'en face (50, 75, 100 %), trois fois le SL au moins.
- Panneau et trait : même déclencheur quand le moteur suit la zone. Raison de l'entrée dans « En savoir plus ».
- VT Markets : colonne du tableau et écart dans les messages. BTC via BINANCE:BTCUSDT (mesuré 47 à 59 points sur vtmarkets.com) ; or : même prix (3576,84 / 3576,95, marché fermé, à revérifier).

**Simulations (bougies 1 min TradingView, BTC 11 jours, frais compris, approchées)**
- Retest sans filtre : 42 trades, +428. MACD : 35, +658. MACD + moitié de 30 min : 32, +603. Or : 30, +19 ; avec : 21, +11.
- Surcharge RSI exigée : BTC -160. Retest simple d'un support : BTC -112 à -3 751, or -42 à -152. Retournement rapide (surcharge 1-3-5 + MACD) : BTC -446 à -1 481, or -6 à -67. Order block 5 min dans la tendance : BTC +55 à -250, or 0 à -26. Aucune de ces quatre règles n'est ajoutée.

**En attente d'un accord**
- PR #1819 (`feat/vt-markets-partenaires`) : bloc VT Markets sous TopStep, mise en page verrouillée par `test_design_telegram_verrouille.py`, page Topstep. Non fusionnée.
- Or : 101 186 unités compilées pour 100 256. Compile si l'outil interne « Mesure sur l'historique » (éteint) quitte le script.
- VT Markets : plusieurs sites sur la liste noire de l'AMF ; aucun lien d'affiliation publié. Topstep : pas de réponse à la demande du 24/12.

## 2 janvier 0 h 10 → 0 h 35

**Production**
- PR #1819 fusionnée à 0 h 24 (`main` c3358b91) après accord « Oui, sans VT Markets » ; robot relancé (run 53216280205). Design verrouillé, page Topstep, rappel du commentateur (18 h, 1 fois par semaine, 3 fois au plus).
- TradingView : TABLEAU BTC v87 (alerte 6414765203), GOLD v80 (6414766368), DOLLAR v63 (6414769728). Anciennes alertes supprimées. Moteur muet avant le 2 janvier 1 h 00 (`DEBUT_MOTEUR`).
- Outil « Mesure sur l'historique » retiré avec son accord (0 h 15). VT Markets : tableau et étiquettes seulement.
- Plan affiché et message « zone touchée » : jamais une entrée du mauvais côté du prix.

**Mesures** : surcharge 1 et 3 min exigée (30/30) BTC 6 trades, 3 gagnés, +185 (règle actuelle 32 trades, +603) ; or 2 trades, -7. Non ajoutée.

**À savoir**
- LONG du 1er janvier 22 h 36 (47 997,76, SL 47 267,70) : SL franchi à 23 h 42, sortie jamais annoncée sur Telegram, car l'alerte qui le suivait avait été remplacée à 23 h 17. Le robot le croit encore ouvert.
- SHORT de 0 h 22 : pré-alerte seulement (entrée visée 47 527,72). Le prix a plafonné à 47 441, jamais d'entrée validée ; la v87 posée à 0 h 25 a recalculé et affiché le scénario suivant.

## 2 janvier 2027, 0 h 35 à 1 h 15 : nettoyage, correction, diagnostic

### PRODUCTION
- Telegram : 28 messages périmés (depuis le 1er janvier 20 h) effacés dans ALIGN BTC, VIP et Gratuit, 84 au total. Or : rien à effacer.
- PR 1821 fusionnée (d4f2f434) : sortie du LONG de 22 h 36 annoncée à 01:01 (SL 47267.70, -730.06 points, vue dans ALIGN BTC), code Topstep ALIGNTRADINGLIVE, -50 % jusqu'au 31/01/2027 puis -15 %.
- Aucune règle d'entrée, aucun indicateur, aucune alerte TradingView touchés.

### ANALYSE
- La pré-alerte (`scP`, tiré de `f_cible`) et l'entrée (`bks` : order block / breaker block 15 min) ne regardent pas le même niveau. `scE` 1 à 3 est un affichage : il n'ouvre jamais de position.
- « RETEST CONFIRME » n'est donc pas une entrée. 0 h 42 à 0 h 50 : pré-alerte short 47288.80, touchée, « confirmée », invalidée à 47362.13. Moteur fermé jusqu'à 01:00 (DEBUT_MOTEUR).
- RSI 1, 3, 5, 15, 60, 240 min : une requête par unité. MACD : 1 min seulement. Volume : aucune utilisation dans les trois fichiers, alors que CRYPTO:BTCUSD le fournit.

### SIMULATION (BTC, 22 décembre au 2 janvier, données TradingView, rejeu approché, pas une validation en direct)
- 252 zones testées. RSI 1 ET 3 min en surcharge au contact : tient 19 % (3/20 puis 6/28). Aucun des deux : 45 % (16/34 puis 19/44).
- Règle d'entrée actuelle : 33 trades, 15 gagnants, +1028 points (frais 10). Attendre que 1 et 3 min se remplissent puis se vident : 9 trades, 3 gagnants, +60.
- Chasse de l'extrême 4 h avec volume x2 : 69 trades, 25 gagnants, +851, mais +161 avec 20 points de frais : trop fragile. Filtre de tendance 1 h : +728, moins bien.
- 84 contacts : 34 valides, 18 refusés par MACD ou moitié de range, 14 par la tendance 3/5 min, 8 par la surcharge, 10 sans réaction.

## 2 janvier 2027, 1 h 09 à 1 h 52 : pré-alerte au niveau du moteur (accord d'Adel à 1 h 09)

### PRODUCTION
- TABLEAU BTC version 88, posé et enregistré à 1 h 41, mêmes réglages. Alerte 6414957793 active, ancienne (6414765203) supprimée. Or v80 et dollar v63 non touchés.
- Règle d'entrée inchangée, contrôlée ligne par ligne (`test_pre_alerte_au_niveau_ou_le_moteur_peut_entrer`) ; DEBUT_MOTEUR inchangé (01:00), donc aucune coupure.
- La pré-alerte vise le bloc 15 min que le moteur attend, à un ATR 15 min. Message d'attente : MACD 1 min, 3 et 5 min ou surcharge, clôture. Refus : la raison est donnée.
- Au contact : surcharge 1, 3, 5 min, MACD, volume. Aucun verdict solide / fragile : sur les blocs du moteur la surcharge ne sépare rien (16/38, 15/37, 3/8).
- « RETEST CONFIRME » n'est plus envoyé sur Telegram. Robot : correction du LONG de 22 h 36 livrée 4 sur 4 (run 53219471146).
- NON VÉRIFIÉ : aucun message de la version 88 n'est encore parti à 1 h 50.

### SIMULATION
- 84 contacts en 10,6 jours : 69 annoncés avant (8,8 pré-alertes par jour, 25 min d'avance au milieu), 34 entrées, 6 sans pré-alerte.

### À FAIRE SUR L'OR (à la réouverture)
- Même code, 101 095 unités pour 100 256 permises : 839 à gagner avant installation. `avec_accord` et `regrouper` sont prêts, limités au BTC dans `final`.
- Comparer d'abord la surcharge de l'or à celle du BTC.

## 2 janvier 2027, 11 h 03 : relecture de la nuit (lecture seule)

### PRODUCTION
- Alertes BTC (6414957793), or et dollar présentes. Messages BTC de 1 h 43 à 10 h 04 livrés 4 sur 4 (runs 53223858708, 53241499751, 53260079530).
- Première chaîne complète : 10 h 01 pré-alerte du plan de zone, 10 h 02 entrée SHORT 46892.37, 10 h 03 suivi, 10 h 04 SL 46942.37, -50 points.

### ANALYSE
- Cette entrée vient du plan de ZONE (46927.89 - 46990.83), pas d'un bloc 15 min : vendue 35.52 points sous la zone, SL plafonné à 50 points, donc 14.48 points à l'intérieur de la zone. Le stop annoncé une minute avant était 47060.39, jamais atteint ensuite (plus haut 47034 à 10 h 41) ; aucun TP atteint à 11 h 04 (plus bas 46856).
- Blocs du moteur : SHORT 47061.19 annoncé à 5 h 47 et 6 h 54, manqué de 24 points (plus haut 47037 à 7 h 15).
- Défaut : « RETEST EN COURS » part encore sur Telegram pour une zone repère (6 h 02 et 7 h 19, LONG), car la suite n'est filtrée que par « une pré-alerte a été dite ». À corriger avec accord.

## 2 janvier 2027, 11 h 07 à 11 h 32 : messages de zone repère, puis rejeu du vrai moteur (accord d'Adel à 11 h 07)

### PRODUCTION
- TABLEAU BTC version 89, alerte 6416418812, ancienne (6414957793) supprimée, mêmes réglages. Seul changement : la suite d'un scénario ne part que pour le niveau annoncé ou un bloc du moteur. Règle d'entrée inchangée. Or v80 et dollar v63 non touchés.

### SIMULATION : `essais/rejeu_zone.py`, le VRAI moteur, 22 décembre au 2 janvier, 10 points de frais par trade
- Règle en service : 33 trades, 21 au-dessus des frais, +151 points (+400 puis -248). Avec 20 points de frais : -179.
- CORRECTION : les +1028 points annoncés la nuit étaient un rejeu approché (TP fixe à 3 fois le SL), pas la gestion réelle.
- Entrée par zone : 4 trades en 11 jours, rien à conclure. Ordre dans la zone : +137. Refus si le SL tombe dans la zone : +130. SL de la structure sans plafond : -700.
- Retour à l'entrée après 1 / 1,5 / 2 / 3 fois le risque / jamais : +151, +83, +223, +252, +184. Ce n'est pas la cause.
- TP 1 atteint 15 fois sur 33, TP 2 5 fois, TP 3 1 fois. Après TP 1, la position revient souvent à l'entrée. Tout sortir au TP 1 : +577 (+333 puis +244), +247 avec 20 points de frais. Moitié : +364. Un tiers : +293.
- Limites : 33 trades, une seule période, plusieurs réglages essayés sur les mêmes données.

### 11 h 16 : niveau annoncé, touché, aucun message (défaut trouvé, correction prête, PAS installée)
- 47061.19, annoncé à 6 h 54, touché à 11 h 16, cassé à 11 h 17 (clôture 47214). Rien sur Telegram.
- Cause : une annulation efface `scBip` ; « time - na >= 4 h » vaut faux, donc le même niveau n'était plus jamais annoncé. Correction : l'heure de la dernière pré-alerte du même côté, et le contact d'un bloc du moteur toujours dit. Cas de la matinée rejoué : avant muet, après annoncé. Règle d'entrée inchangée.
- Graphique BTC : la mise en page enregistrée était revenue à la version 87 (étude EDmGuO), sans doute réenregistrée par une autre page ouverte. Version 89 reposée, vérifiée après rechargement.

### 11 h 36 à 11 h 42 : correction des pré-alertes muettes installée (accord d'Adel à 11 h 36)
- TABLEAU BTC version 90, même indicateur, mêmes réglages ; une seule ligne change, celle de l'envoi. Alerte 6416477489, ancienne (6416418812) supprimée. Vérifié après rechargement du graphique.
- Texte installé identique à la référence du dépôt pour BTC v90, or v80 et dollar v63 ; même moteur M1-20261228-64. Trois alertes actives, sans erreur, avec webhook.

### 2 janvier 2027, 11 h 57 a 12 h 33 : lecture du tableau BTC (v91 installee, alerte 6416631278)

Affichage et textes seulement ; entrees et sorties inchangees (meme banc : 33 trades, +151 points avant et apres).
- Colonne MACD (12, 26, 9) par unite, a droite de « Cloture ». Case allumee = histogramme qui se retourne. Verifiee par un calcul independant sur 1, 3, 5, 15 min, 1 h et 4 h.
- TP fixes des l'annonce (avant : 46951 sur Telegram, 46986 puis 46913 sur le graphique pour la meme zone). Cellule « attendu ← prix » : niveau fixe d'abord, prix du marche ensuite.
- TradingView, TopStep et VT Markets sur SL, TP, CONFIRME et ANNULE. Jamais VT Markets dans Telegram.
- CONFIRME dit la suite exacte : contact de la zone, cloture 1 min au-dela du trait, entree si RSI et MACD suivent.
- Place : code propre a l'or (fermeture TopStep, jours feries, position saisie) retire du BTC, toujours faux sur ce marche.

Banc « revenir tester l'entree » (22 decembre au 2 janvier, 10 points de frais) :

| Regle | Trades | Net | Sans le meilleur trade |
|---|---|---|---|
| En service, entree a la confirmation | 33 | +151 | -374 |
| Retour complet au niveau | 21 | +146 | -386 |
| Retour a mi-chemin | 25 | +380 | -149 |

Un seul trade (+526) fait tout le resultat : aucune regle n'est prouvee, aucune n'est changee.
En attente de l'accord d'Adel : fusion de #1822 (news urgentes). CI verte sur 883e0c176.

### 2 janvier 2027, 12 h 44 a 13 h 25 : entree au retour sur la ligne (BTC v92, DOLLAR v64 installes ; or pret, pas installe)

Accord d'Adel a 12 h 44. Source installee : commit d4244bf48. Alertes : BTC 6416757460, DOLLAR 6416765672, GOLD 6414766368 (v80, inchangee). #1822 (news) fusionnee : main fdceb0300, robot relance a 12 h 47.
- Regle : a la confirmation, le moteur annonce l'entree a mi-chemin entre la cloture et le niveau de la zone, la ligne clignote, et il attend le retour (60 min). Au retour : 5 min pas contre, RSI 5 et 15 min pas en surcharge du mauvais cote. Cloture au-dela du SL ou TP 1 atteint : annule.
- Tableau : MACD en % (100 % = elle vient de croiser), colonne « Aligne » (tendance, RSI, bougie, MACD du meme cote, sans surcharge ni RSI a 100 %), cloture toujours a la fin.

Moteur exact, 22 decembre au 2 janvier, frais compris (10 points BTC, 0,5 or) :

| Marche | Avant | Apres | Sans les deux meilleurs trades |
|---|---|---|---|
| BTC | 33 trades, +151 | 19 trades, 12 gagnes, +664 | -218 |
| Or | 20 trades, -9 | 19 trades, 13 gagnes, +40 | +4 |

Variantes mesurees (BTC / or) : retour complet +146 / +14, avec filtre +250 / +14 ; mi-chemin +380 / +24, avec filtre +505 / +37. Regle choisie parmi huit : a suivre en direct.

Or : 103 213 jetons pour 100 256. Solution prete : bibliotheque privee v2 (`pine_bibliotheque.py`, `essais/biblio/`), v1 telle quelle plus 17 fonctions deplacees ; compilee sans erreur, PAS publiee (accord a demander). `pine/trois/TABLEAU_GOLD.pine` est la version visee, pas celle installee (v80 = commit 7c6901e34).

Chaine verifiee : 12 h 51 zone touchee et 13 h 10 zone cassee (v91), recues sur Telegram dans la meme minute. Aucun message v92 a 13 h 20.

### 2 janvier 2027, 13 h 22 a 14 h 05 : or v81, dollar v65, BTC v93 installes

Bibliotheque privee v2 publiee (accord de 13 h 22). Alertes : GOLD 6416896613, DOLLAR 6416892028, BTC 6416877471.
- Un seul plan, fige jusqu'a son annulation : entree, SL et TP identiques de 13 h 50 a 14 h 04, et apres rechargement de la page.
- VT Markets aussi sur l'entree validee.
- Premiere entree en direct avec la regle du retour : LONG BTC 46994,33 a 13 h 34, stop a 13 h 37, -50 points.

### 2 janvier 2027, 13 h 57 a 14 h 52 : module Fibonacci (sur la branche, PAS installe)

Repere seul : ni entree, ni alerte, ni message. Aucune demande de donnees en plus (39, 37 et 40, comme avant). Code : `avec_fibo` dans `pine_trois.py`.
- Huit unites, chacune sur sa propre impulsion (repli de 2 ATR pour confirmer un sommet ou un creux, impulsion d'au moins 4 ATR, sinon « - »).
- Avant cloture : approche, zone touchee, PRET. Apres cloture seulement : CONFIRME, invalide. « ~ » : sommet ou creux encore provisoire.
- 14 h 26, Adel : pas de prix dans la colonne. Il reste le sens, le niveau et l'etat.
- « Aligne » demande maintenant le Fibonacci dans le meme sens. Bandeau : une ligne, unites d'accord et unites contraires.

Controle par un calcul independant, 24 cas : BTC 8/8 ; or 7/8 et dollar 6/8 du premier coup, les trois ecarts venant de la derniere bougie d'un marche ferme (identiques une fois cette bougie traitee comme TradingView la traite).
Unite 1 min du BTC suivie en direct : 416 releves, 1 ecart (releve pendant un changement de prix).
Ce controle a trouve une vraie erreur : `for i = tj to 4` compte a l'envers quand tj vaut 5 et effacait la confirmation. Corrigee, avec un test.

Etude (`ETUDE_FIBONACCI.csv`, environ 250 000 bougies TradingView, sans regarder le futur) : rebond d'un ATR avant cassure d'un ATR.

| Marche | 23,6 | 38,2 | 50 | 61,8 | 78,6 | Niveaux temoins (30, 44, 56, 70) |
|---|---|---|---|---|---|---|
| BTC | 46,0 | 43,5 | 44,6 | 44,7 | 44,5 | 43,1 a 45,5 |
| Or | 44,9 | 48,3 | 45,7 | 49,8 | 45,2 | 48,1 a 49,6 |
| Dollar | 47,0 | 46,1 | 47,0 | 45,7 | 46,0 | non mesures |

Les niveaux Fibonacci ne font pas mieux que des niveaux pris au hasard. L'accord avec les grandes unites n'ajoute rien de regulier.

Place : l'or depasse la limite (102 712 pour 100 256). Bibliotheque v3 prete (`pine/bibliotheque/`), v2 telle quelle plus quatre fonctions, PAS publiee. Fichiers a installer : `pine/installes/`.

Telegram : news du meme evenement annoncee deux fois (14 h 04 et 14 h 34). Cause : seule l'IA jugeait « deja annonce ». Regle fixe ajoutee dans #1823, avec la lecture rapide du tableau. PAS fusionnee.

### 2 janvier 2027, 15 h 05 a 15 h 25 : Fibonacci installe, correction Telegram en service

Accord d'Adel a 15 h 05. Source installee : commit 80fbc8270.
- #1823 fusionnee (main e12184c7f), robot relance a 15 h 09, ancien arrete proprement a 15 h 14 avec sa memoire.
- Bibliotheque v3 publiee en prive (ef110241948e5bc6). L'or depassait encore de 197 jetons : trois calculs ecrits plusieurs fois ne le sont plus qu'une (zone retenue, pre-alerte, stop a l'entree). Meme resultat.
- BTC v94 (alerte 6417119421), GOLD v82 (6417120858), DOLLAR v66 (6417120792). Anciennes alertes supprimees apres creation des nouvelles.
- Ancien robot : 25, 18 et 18 secondes entre la cloture et Telegram (15 h 01, 15 h 08, 15 h 09).

A corriger (pas fait) :
1. 15 h 09 : SHORT annule avec « Zone cassee, ou marche reparti contre », alors que le marche etait parti dans le sens du short (46806 a 46582) sans revenir a l'entree. Le motif affiche est faux.
2. Le message de zone dit encore « entree a la cloture de cette bougie » ; la regle est « puis entree au retour sur la ligne ».
3. 15 h 05, samedi : le compte rendu de news donne une reaction de l'or alors que son marche est ferme.

### 2 janvier 2027, 15 h 33 a 17 h 32 : pre-alerte figee, etiquettes reliees, Aligne avant le retournement, Fibonacci du dernier grand sommet

PRODUCTION (TradingView, trois pages enregistrees)
- BTC v99 (alerte 6417497342), GOLD v87 (6417497341), DOLLAR v71 (6417497355), bibliotheque privee v9 (789f00e14e019e9b). Anciennes alertes supprimees. Sources exactes : `align-bot/pine/installes/`.
- Moteur (`f_moteur`) identique au caractere pres entre v97 et v99 : aucune regle d'entree, de SL ou de TP changee.
- Pre-alerte : entree, SL, TP, TopStep et VT Markets ne bougent plus jusqu'a l'entree ou l'annulation. Retests short et long toujours affiches. Etiquettes reliees a leur prix par un trait de leur couleur.
- CME et COMEX arrivent avec 10 minutes de retard sur cet abonnement : l'ecart TopStep compare la minute d'il y a un quart d'heure.
- 16 h 51 : VENTE 46669.35 annoncee sur Telegram, zone traversee par une seule bougie, aucune annulation envoyee. Corrige : chaque pre-alerte garde sa reference jusqu'a sa fin (`avec_fin_annoncee`).
- Preuve reelle v97 : pre-alerte 47104.98 a 16:55:00 sur TradingView, 16:55:15 sur Telegram, memes prix.

ANALYSE
- Fibonacci : partait d'un mouvement de 2 ATR. Maintenant le dernier vrai sommet encore au-dessus du prix (chute de 3 ATR), puis le plus bas depuis ; zone de vente de 50 a 100 %. L'inverse quand le marche baisse.
- Verifie contre un calcul separe a 17 h 14 : BTC 1, 3, 5 min 47098.34 > 46085.91 ; 15 min 47222.21 > 46085.91 ; 1 h et 4 h 44606.12 / 44473.88 > 51628.05 ; jour 40869.49 > 51628.05 ; semaine 38514.16 > 126230.09.
- Defaut trouve ensuite (15 min, 17 h 20) : la meche d'avant le sommet, sur la meme bougie, comptait comme un repli. Corrige en v9.
- Aligne : RSI a 90 % de ses derniers sommets, surcharge 80 %, MACD essouffle de 15 % (50 % avant : trop tard), prix dans la zone Fibonacci.

SIMULATION (10 000 bougies par unite, sans regarder le futur, frais non comptes ; 50 % = hasard)
- Grands retournements signales entre 5 bougies avant et 2 apres, niveau 3/4 : BTC 26 % > 44 %, or 30 % > 44 %. Signal donne trop tard : 5 a 10 % en general.
- Le prix part ensuite dans le sens annonce environ une fois sur deux : ce n'est toujours pas une entree.

### 2 janvier 2027, 17 h 38 a 18 h 33 : diagnostic des 8 unites, cloture qui clignote, TP 1 devant la zone

PRODUCTION
- #1824 fusionnee (accord d'Adel a 17 h 37), main 4b94cf06d ; robot relance a 17 h 42 (execution 53326433180).
- BTC v105 (alerte 6417637397), GOLD v93 (6417636692), DOLLAR v77 (6417639112), bibliotheque privee v13 (2fbfb2a9ea0ae168). Anciennes alertes supprimees.
- Moteur (`f_moteur`) inchange depuis v97.
- Cloture : orange qui clignote tant qu'on l'attend (Aligne 3/4 ou PRET), puis verte ou rouge quand la bougie de CETTE unite se ferme dans ce sens.
- Aligne : RSI, surcharge et zone gardent leur voyant 5 bougies, seulement si le prix est reste a 1,5 ATR de son extreme.
- TP 1 du plan prevu : pose avant la zone qui barre la route (46889 devenu 46816). Etiquettes entree, SL, TP : une colonne, dans l'ordre des prix.
- TopStep et VT Markets sur les etiquettes des zones d'achat et de vente (BTC et or).
- Telegram 18:29 : REPLI A LA BAISSE POSSIBLE, entree 46921.25, SL 46871.25, TP 47008.81 / 47052.60 / 47096.38, identiques au graphique.

ANALYSE
- Tableau contre calcul separe (bougies TradingView) : BTC 8 unites x 7 colonnes identiques ; or et dollar identiques a la derniere bougie close (marche ferme).
- Order blocks : BTC 1 h 47075.59 - 47210.49 ; or 15 min, 1 h et 4 h ; dollar 15 min : memes bornes au calcul separe.
- Journal du robot de 16 h 51 a 16 h 57 : aucun envoi rate, 5 a 15 secondes.

SIMULATION (vrai moteur, rejoue)
- BTC, 18 313 bougies 1 min : 38 pre-alertes, aucun prix modifie ; 20 positions ; entree touchee, ordre des TP, SL suiveur jamais en arriere, SL a l'entree apres TP 1 et a TP 1 apres TP 2 : aucun defaut.
- Or, 10 843 bougies : 22 pre-alertes, aucun prix modifie ; 19 positions, 14 gagnantes. Entrees sur order block 5 min : le SL attend TP 2, regle voulue du moteur.
- Aligne PRET : grands retournements vus BTC 17 % > 24 %, or 19 % > 27 %, sans plus de retard ; le prix part dans le sens annonce une fois sur deux.

## 2 janvier, 19 h à 20 h 30 : fusion, pré-alerte sans tracé, diagnostic des entrées

PRODUCTION
- PR #1825 fusionnée (2edcc4c6), robot relancé, nouveau passage actif à 19 h 14 sans coupure.
- Posés : BTC v109 (alerte 6417991828), GOLD v97 (6417997732), DOLLAR v78 (6417997729). Anciennes alertes supprimées. `f_moteur` identique au caractère près : aucune règle d'entrée, SL ou TP changée.
- Corrigé : un plan annoncé reste tracé jusqu'à sa fin ; un niveau repère est nommé « REPERE, pas d'entree » ; la ligne clignote au 1er contact ; pendant une pré-alerte du moteur la ligne clignote toujours et le trait
  d'annulation est au SL du moteur ; BTC, order block : ne dit plus à tort que la 4 h bloque.
- Réel confirmé : 20 h 20, contact 47098,34, ligne clignotante, « ZONE TOUCHEE » reçu sur Telegram (trois canaux). 20 h 21, refus « MACD 1 min contre ».

ANALYSE
- Aucune entrée refusée par le robot du 1er au 2 janvier : 3 entrées, 3 envoyées. Aucune règle « 3 contacts » : l'entrée se fait au 1er retour. Les 3 touches servent à créer une zone.
- BTC, 9 jours : 316 plans tracés, 208 étaient des repères sans entrée possible.
- Défaut du rejeu : sur l'historique, le moteur connaît la bougie 5 min à 1 j dès sa première minute (DIRECT_BTC.pine). Les rejeux antérieurs étaient trop favorables ; CLOS_*.pine corrige.
- Non expliqué : pré-alerte 16 h 55, TP 1 annoncé 46792,14 ; le rejeu donne 46682,27 (même entrée, même SL).

SIMULATION (vrai moteur, bougies fermées, 11 jours, frais 10 BTC et 0,5 or ; entrées / gagnants / points)
- Règle en service : BTC 19/11/+505 (moitiés -160 et +664) ; or 20/14/+36,6.
- 2e contact : BTC 6/2/-232 ; or 10/8/+29,4. 3e contact : BTC 2/0/-120 ; or 4/2/-6,4.
- Attendre la confirmation 30 min après le contact : BTC 24/13/+340 ; or 22/15/+36,5.
- Entrer sur les repères (9 jours, approché) : BTC 1er contact 111/11/-726 ; 2e contact 47/5/+57.

## 2 janvier, 21 h à 21 h 40 : retour à la présentation du Gold, CONFIRMÉ à gauche, pourquoi les entrées manquent

PRODUCTION
- Étiquettes des bibliothèques v14 à v16 abandonnées à la demande d'Adel (21 h 03). Posés : BTC v114, GOLD v103, DOLLAR v84 (bibliothèque v13), `f_moteur` identique. Alertes inchangées : 6417991828, 6417997732, 6417997729.
- Seul changement : CONFIRMÉ (et sa colonne ANNULÉ, entrée, SL, TP prévus) part de 62 bougies à gauche, à l'entrée des order blocks.
- Réel confirmé : préalerte short 47061.16 à 21 h 16, reçue dans les 3 canaux ; contact à 21 h 24, ligne et étiquette jaune / vert en alternance (21 h 27, 21 h 28, 21 h 31, 21 h 34).

ANALYSE, Telegram du 2 janvier, 9 h 08 à 21 h 24 (BTC)
- 10 préalertes de zone, 4 préalertes « tout est d'accord » (10 h 01, 13 h 33, 15 h 28, 16 h 56) : 2 entrées, toutes deux au SL ; 2 annulées, TP 1 atteint sans retour sur la ligne.
- Une entrée demande : contact, clôture 1 min au-delà du trait CONFIRMÉ, unités d'accord, puis RETOUR sur la ligne. Le trait se recale (47055.74 puis 46955.50 puis 46980.43).

SIMULATION (vrai moteur, bougies fermées, environ 11 jours, frais compris ; préalertes / entrées / gagnantes / points ; moitiés)
- BTC en service : 37 / 19 / 11 / +505 (-175 et +680). 18 annulées : 10 TP 1 sans retour, 7 SL dépassé, 1 délai.
- BTC, entrer à la préalerte, même SL : 37 / 26 / 17 / +393 ; même distance de SL : 38 / 27 / 15 / +298.
- Or en service : 23 / 20 / 14 / +36,6. Entrer à la préalerte : 20 / 20 / 14 / +94,8, dont +65,4 sur un seul trade ; même distance de SL : -8,8.
- Conclusion : attendre le retour fait manquer la moitié des départs sur le BTC, mais entrer tout de suite n'a pas rapporté plus. Rien ne justifie de changer la règle.

PRÊT, NON INSTALLÉ
- BTC : l'écart VT Markets part dans chaque message (`avec_vt_message`). Le robot doit le montrer (branche feat/telegram-vt-20270102).
