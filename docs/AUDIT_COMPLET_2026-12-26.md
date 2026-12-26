# ALIGN TABLEAU — audit complet du 26 décembre 2026

Lecture seule. Lignes : branche `fix/dxy-consultatif-gold-20261226`, code `e631b174`. Fichiers : **P** = `align-bot/pine/ALIGN_TABLEAU.pine`, **S** = `align-bot/align_tableau_source.py`, **B** = `align-bot/align_bot.py`, **A** = `align-bot/align_agenda.py`, **W** = `cloud/align-tv-mailbox/worker.js`.
Le moteur d'entrée du Pine est identique en -16 et -17, sauf la priorité de la ligne « Zone ».
Preuve : **PROD** = observé en réel, **TEST** = test automatique, **CODE** = lu dans le code.

## Comment une entrée est décidée aujourd'hui
| | BTC | Or |
|---|---|---|
| Déclencheur | Retournement confirmé en **5 min** | Retournement confirmé en **1 min**, ou contact de zone, ou retest d'une ligne 5 min cassée |
| Sens | Celui du retournement lui-même | Idem ; pour le contact de zone : H1 + H4 + M5 d'accord |
| Blocages | 4 h contre ; M15 + H1 + H4 tous contre ; note < 50/100 ; départ hors zone de la bonne couleur ; stop > 2 ATR ; gain TP 1 < risque | 4 h ou 1 h contre ; M15 non confirmée ; jour contre sans la 1 h ; stop < 1 ATR ou dans une zone ; obstacle juste devant ; note < 50 ; gain < risque ; fermeture |
| Autorisation finale | Le prix **revient toucher** l'entrée, constaté à la clôture d'une bougie 1 min | Idem |

## Tableau
| Fonction | Fichier et lignes | Version réelle | Résultat | Défaut constaté | Preuve | Correction nécessaire | Risque de régression |
|---|---|---|---|---|---|---|---|
| RSI | P 276, 843-847, 870-873 | -16 et -17 | Période 14, clôture. Lu sur M5 et M15 : achat bloqué > 70, vente bloquée < 30 | **Ne filtre que l'entrée « contact de zone ». Aucun effet sur les entrées BTC ni sur les retournements M1 de l'or.** H1, H4, jour, semaine calculés mais inutilisés | CODE : 998, 1112-1118, 1146 ne lisent pas `sensFiltre` ; 650 refuse tout autre déclencheur BTC | Décision d'Adel : l'appliquer ou non au retournement, après mesure | Élevé : moins d'entrées |
| RSI M1 | aucun | — | **N'existe pas** | L'autorisation finale en M1 est un retour du prix, pas un RSI | CODE | Décision d'Adel | Élevé |
| RCI | aucun | — | N'existe pas | — | CODE | Aucune | — |
| Volumes | aucun | — | Absents de l'indicateur | — | CODE | Aucune (essais précédents négatifs) | Élevé |
| Entrée BTC au contact de zone (#1658) | P 111, 650, 742 | -16 | **Sans effet sur BTC** : toujours refusée ligne 650 | Gain annoncé sans objet réel | CODE | Retirer ou assumer | Faible |
| M1 | P 904, 952, 1246 | -16 | Déclencheur de l'or ; exécution des deux marchés | — | CODE, PROD | — | — |
| M3 | P 905, 982, 1364 | -16 | +12 à la note ; repousse les TP | — | CODE | — | — |
| M5 | P 843, 906, 952 | -16 | Déclencheur BTC ; +12 à la note | — | CODE, PROD | — | — |
| M10, M45 | aucun | — | Non utilisés | — | CODE | — | — |
| M15 | P 844, 849, 896 | -16 | Volatilité, sens, confirmation or | — | CODE | — | — |
| M30 | P 890 | -16 | Sert seulement à construire les zones | — | CODE | — | — |
| H1, H4, jour | P 845-847, 648-655, 723, 984 | -16 | Blocages et note | — | CODE | — | — |
| Bougies en cours | P 843-847 | -16 | Déclencheur : bougies clôturées | Les tendances M5 à jour se lisent sur la bougie **en cours** : elles peuvent changer avant clôture, et l'historique du graphique ne montre pas exactement ce que le direct a vu | CODE | À mesurer avant tout changement | Élevé |
| Décision d'entrée unique | P 1242-1273, 1611 | -16 | Une seule porte vers ENTRY READY | Deux exceptions voulues : retest de ligne cassée sur l'or (« non mesuré »), position saisie à la main | CODE | Aucune | — |
| Redondances | P 723 / S `controler` ; P 1242 / 1146 | -16 | Le robot revérifie jour et stop de l'or | Doublon identique, sans effet contraire | CODE, TEST | Aucune | — |
| Zones, pivots | P 465, 1016-1071 | -16 | Pivots M5 à jour (+ semaine sur BTC), largeur 1 ATR, 2 jours ou 3 touches | — | CODE, PROD | — | — |
| Order blocks | P 560, 979, 982 | -16 | +15 à la note, stop, retest | — | CODE | — | — |
| FVG, liquidités | P 277, 324, 1683-1684 | -16 | **Affichage et informations seulement** | Ne participent pas à l'entrée | CODE | Décision d'Adel | Élevé |
| Zone visée et tableau | P 1740-1770, 2025 | -16 | Zone grise = zone de la pré-alerte | **La ligne « Zone » montre la zone où est le prix, pas la zone grise.** À 13 h 00 : ligne 49179-49313, zone grise plus bas (support 49028-49168) | PROD (écran) | Afficher la zone grise quand il n'y a pas de plan | Faible, affichage |
| Zone du plan | P 1078-1103, 2004 | -17 | Priorité à la zone du plan | Une entrée par retournement garde une zone qui n'est pas forcément la sienne | CODE | Transmettre la zone de départ du retournement | Moyen |
| Pré-alerte sur le graphique | P 2025-2100 | -16 | 1 à 2 ATR, 3 rebonds, 10 min | Aucune pré-alerte depuis 11 h 53 : **en réel, non vérifié** | CODE | Observer | — |
| NEUTRE | S 121-126 | **Production : rejeté** | Réparé sur la branche | Défaut introduit par #1660 | TEST | Fusion | Faible |
| Anti-spam | S 236-260, 296 | Production : ancienne version | 10 min, 30 min en sens contraire, 4 h par zone | — | TEST (rejeu des 14 : 4 envoyées) | Fusion | Moyen : 4 h est un choix |
| Expiration de la préparation | P 54, 1248 | -16 | Annulée après **60 min**, au TP 1 ou à la fermeture | Le message dit « 15 min » : faux. Le contexte n'est **pas revérifié** au moment du contact | CODE | Corriger le texte ; revérification = décision d'Adel | Texte nul ; règle élevé |
| ENTRY READY, Entry, SL, TP | P 1991-2010, S `normaliser` | Production | Recopiés sans calcul. Un plan de plus de 3 min n'est jamais envoyé | — | PROD : 2 entrées BTC le 25 ; TEST | — | — |
| Bougie d'entrée | P 1327 | -16 | Stop surveillé dès la bougie **suivante** | Un stop touché dans la même minute que l'entrée passe inaperçu | CODE | À traiter après mesure | Moyen |
| Stop suiveur | P 1336-1361 | -16 | Entrée protégée après une fois le risque, puis structure ; ne recule jamais | Annoncé au plus toutes les 5 min sur Telegram | PROD (2 le 25) | — | — |
| Refus d'une entrée | P 1444-1449 | -16 | Raison écrite dans l'indicateur | **Jamais envoyée à Telegram** | CODE | Ajouter un envoi | Faible |
| Relais | W 100-115 | Déployé le 26 à 10 h 33 (UTC), même code que `main` | Marchés, IP et niveaux contrôlés | Référence de scénario ignorée avant fusion | PROD (`/health`), TEST | Fusion | Faible |
| Référence de scénario | P 1972-1988 | **Nulle part en réel** | De la pré-alerte à la sortie | Il faut -17 dans les alertes, ou la solution ci-dessous | TEST | Voir ci-dessous | Moyen |
| Rattachement TP, stop, sortie | A `suivre`, `position_de` | Production : ancienne version | Rattachés à la position réelle | — | TEST | Fusion | Moyen |
| Reprise après panne ou redémarrage | B `diffuser_tableau`, A `marquer` | idem | Nouvelle tentative, rien de perdu | Au-delà de 10 min de panne, le message est perdu, pas la position | TEST | Fusion | Moyen |
| Commentateur | B `commenter_positions`, A `commentaire` | **Ne démarre jamais en production** | Branché sur la position réelle | — | TEST | Fusion | Moyen |
| Prix du commentateur | B `prix_actuel` | — | Kraken (BTC), Swissquote (or) | Pas TradingView. Écart mesuré : environ 5 points sur BTC. Or non mesuré, marché fermé | PROD | Aucun prix en continu ne vient des alertes | — |
| Dollar | B `dollar_avis_or` | Production : ancienne version | Consultatif | N'a jamais été sur le chemin du TABLEAU | CODE, TEST | Fusion | Faible |

## Le blocage -16 / -17 sans toucher aux alertes
Une alerte garde une copie figée de l'indicateur : recoller le Pine ne la change pas.

**Possible sans aucune alerte modifiée**
1. Fusionner : tout ce qui est dans le robot marche avec les alertes -16 (pré-alerte complète, anti-spam, NEUTRE, suivi, commentateur).
2. Donner la référence depuis le robot : chaque message -16 contient déjà l'heure de sa bougie, et la référence du Pine est « marché + heure de la bougie de la pré-alerte ». Le robot peut produire **la même**, puis rattacher l'entrée par recouvrement de zone et sens. À développer.
3. Déclarer -16 et -17 compatibles pour supprimer l'avertissement, puisque les niveaux sont identiques. À développer.

**Impossible sans toucher aux alertes** : recevoir le JSON de -17, donc la zone du plan prioritaire dans le message d'entrée.
**Impossible sans recoller l'indicateur** : voir la référence sur la zone grise.
À savoir : les deux alertes expirent le **11 février 2027**. Il faudra y revenir avant.

## Production
| Élément | État à 13 h 00 |
|---|---|
| `main` | `482483f5`, rien de fusionné |
| Robot | exécution n° 1434, commit `482483f5` |
| Relais | exécution n° 21, `/health` répond |
| `live-data` | mis à jour à 12 h 59 |
| Alertes | BTC et or actives. Version -16 **déduite** des réglages affichés, jamais lue dans un message reçu |
| Entrées réelles | 2 BTC le 25 décembre à 13 h 36 et 17 h 01, avec l'ancienne version. **Aucune depuis -16, aucune sur l'or** |

## Rectifications
- « Le RSI décide des entrées » : faux pour le BTC et pour les retournements de l'or.
- Les taux de réussite donnés (19, 21, 56, 78 %) viennent d'une règle simplifiée (moyennes mobiles M5/M15) qui **n'est pas** le déclencheur réel. Ils ne décrivent pas ALIGN TABLEAU, le gain de #1658 non plus.
- Préparation annulée après 60 min, pas 15.
