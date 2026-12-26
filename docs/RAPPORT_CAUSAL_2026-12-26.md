# ALIGN TABLEAU — rapport complet du 26 décembre 2026

TEST MODE RÉEL pour ce qui est marqué « production ». Tout le reste est testé en local avec les vrais programmes.

- Code de départ examiné : `098594f5` (production et `main` : `482483f5`)
- Code corrigé : `17015baf`, demande #1663, **non fusionnée, non déployée**
- Aucune alerte TradingView touchée, aucun ordre passé

## 1. Ce qui n'allait pas, et ce qui est corrigé

| # | Problème | Cause exacte | Où | Conséquence BTC / OR | Correction | Gravité |
|---|---|---|---|---|---|---|
| 1 | Des événements disparaissaient | Le relais gardait une seule case par type : un 2e PLAN, TP1, stop ou sortie effaçait le 1er s'il n'était pas encore lu | `worker.js` 128, 213, 421 | Sortie ou entrée perdue pendant une coupure | Une case par événement et par bougie, gardée 24 h pour les positions | Critique |
| 2 | Redémarrage du pont | Mémoire du pont vide, et le relais ne resservait que 10 min | `align_tableau_source.py` 198 | Sortie perdue après une coupure de plus de 10 min | Le pont se reconstruit depuis le relais ; le robot reconnaît ce qu'il a déjà traité | Critique |
| 3 | Position OR effacée à la fermeture | `purger()` vidait la position dès que la séance fermait | `align_agenda.py` 281 | OR seulement : plus de suivi à la réouverture | La position reste. Le temps fermé ne compte pas dans la limite de 72 h sans nouvelle | Critique |
| 4 | Sortie OR reçue après la cloche ignorée | Le robot sautait tous les événements OR hors séance | `align_bot.py` 5103 | OR : sortie jamais annoncée | Les événements de position passent ; les annonces d'entrée non | Critique |
| 5 | Sortie trop vieille supprimée | Limite de 15 min appliquée aussi aux sorties | `align_tableau_source.py` 234 | Entrée annoncée, sortie jamais dite | La sortie est dite, avec son retard en minutes. Une vieille entrée n'est jamais annoncée | Élevée |
| 6 | Ancien événement sur une nouvelle position | Rattachement au marché, sans vérifier l'identité | `align_agenda.py` 172, 209, 223 | Risque de fausse sortie ou de faux TP | Identité = heure d'ouverture donnée par le graphique. Avec la -16 : bougie, sens et Entry au centime. Dans le doute : refus | Critique |
| 7 | Commentateur sur un autre prix | Kraken pour BTC, Swissquote pour l'or | ancien `commenter_positions()` | Pourcentages faux | Fonction retirée. La progression est calculée par le graphique (`PROGRESSION`) ; au-delà de 3 min, silence | Élevée |
| 8 | « 15 min » contre 60 min | Durée passée à 60 le 25/12, texte resté à 15 | Pine 54 et bloc de préparation | Message faux, règle juste | Le texte lit la durée réelle. **La durée n'est pas changée** | Moyenne |
| 9 | Zones contradictoires | La couleur vient de la dernière clôture 1 h, le sens de la pré-alerte venait de la position du prix ; et une seule ligne « Zone » montrait des zones différentes | Pine 681, 1747, ligne « Zone » | Zone verte annoncée en vente, et l'inverse | « Zone du prix », « Zone visée », « Zone du plan » nommées. Sens donné seulement si position et couleur sont d'accord | Élevée |
| 10 | Refus invisibles | Le motif n'était envoyé que pour une annulation | Pine 1466 | Impossible de savoir pourquoi rien ne part | Événement `REFUS` avec raison, écrit au journal, sans message Telegram | Moyenne |
| 11 | Référence absente en -16 | Le champ n'existe pas dans ces alertes | `align_tableau_source.py` 289 | Messages non reliés | Préparation et entrée reliées si le sens et l'Entry sont identiques. Pré-alerte jamais reliée de force | Moyenne |
| 12 | « Chaîne OK » trop optimiste | Un pont qui répond suffisait | `align_bot.py` 4974 | Fausse confiance | 5 lignes : relais, alerte reçue, pont lu, lue par le robot, message livré | Moyenne |

**Non-régression du moteur** : comparé ligne à ligne avec la production, seuls changent la zone affichée, le texte de durée et la trace des refus. RSI, MTF, déclenchement, Entry, SL, TP et stop suiveur sont identiques.

## 2. Rôle de chaque unité de temps (inchangé, expliqué)

| Unité | BTC | OR |
|---|---|---|
| M1 | Contact avec l'entrée et suivi | **Déclenche** le retournement, puis contact et suivi |
| M3 | +12 à la note | +12 à la note |
| M5 | **Déclenche** le retournement, +12 | +12 à la note |
| M15 | Veto si M15, H1 et H4 sont tous contre ; taille du stop | Doit confirmer (sens ou bougie) |
| H1 | ±5 à la note, couleur des zones | Bloque si contre ; autorise contre le jour |
| H4 | **Bloque si contre** | **Bloque si contre** |
| Jour | ±5 | Bloque si contre, sauf accord H1 |

- **RSI M1** : il n'a jamais été écrit. Seuls M5 et M15 (période 14, seuils 70/30) comptent.
- **RSI M5/M15** : il agit sur le sens de fond (Pine 881-884). Un retournement passe par une autre porte (Pine 1161) qui ne le lit pas. BTC n'accepte que les retournements (Pine 650), donc ce RSI n'y filtre rien.
- **Une entrée est refusée si** : note sous le minimum, stop trop loin (2 ATR), M15+H1+H4 contre, mauvaise zone, H4 contre. OR en plus : H1 contre, M15 sans confirmation, stop trop serré, obstacle juste devant.

## 3. Pré-alertes sans entrée

- Après la préparation, seuls quatre faits comptent : prix touché, TP 1 déjà atteint, durée dépassée, marché fermé. Le contexte n'est pas relu au retour du prix.
- Mesure sur ma copie du moteur BTC, 33 jours : le relire n'aurait annulé **aucune** entrée ; ajouter le RSI aux retournements n'en aurait retiré **aucune**.
- 842 pré-alertes de zone, 65 suivies d'une entrée (8 %). Une pré-alerte est un repère, pas une annonce d'entrée.
- **Limite** : cette copie trouve les deux retournements réels du 25/12 à la bonne minute, mais les refuse ensuite. Elle n'est donc **pas validée**. Ces chiffres sont indicatifs et je ne change aucune règle dessus. L'or n'est pas mesuré.

## 4. Parcours de chaque événement

Tous passent relais → pont → robot.

| Événement | Gardé | Suivi | Toi | Abonnés |
|---|---|---|---|---|
| PLAN | 24 h | ouvre | oui, moins de 3 min | oui |
| PLAN_EFFACE | 24 h | ferme | oui, même en retard | oui |
| TP1, TP2, TP3 | 24 h | oui | oui | oui |
| STOP_DEPLACE | 24 h | oui | oui | oui |
| OBJECTIF_DEPLACE | 24 h | oui | oui | oui |
| RETOURNEMENT (contre la position) | 24 h | oui | oui | oui |
| PROGRESSION (nouveau) | 10 min | oui | oui, moins de 3 min | oui |
| PREPARATION | 10 min | référence | oui, moins de 3 min | oui |
| ZONE_APPROCHEE | 10 min | non | oui, espacées | oui |
| TENDANCE, ZONE, CASSURE_ZONE | 10 min | non | interne | non |
| CASSURE_HAUT, CASSURE_BAS | 10 min | non | interne, ancien mode seulement | non |
| REFUS (nouveau) | 10 min | non | journal seulement | non |

- **`prepareNeuf`** : texte seul, sans JSON. Il est réservé au réglage « Ancien » (Pine, `if not nouveau`). Tes graphiques sont sur « Nouveau (M1) » : il ne peut pas partir. Rien à transmettre, laissé tel quel, protégé par un test.
- **Accusé de réception** : c'est la mémoire sauvegardée du robot. Un effacement côté relais dès la lecture aurait été moins sûr : si le robot perd sa sauvegarde, il doit pouvoir tout relire.

## 5. Dollar (DXY)

- Dans le parcours ALIGN TABLEAU : **totalement absent**. Il ne bloque rien, ne déclenche rien, n'est pas affiché dans les messages d'entrée.
- `dollar_avis_or()` n'est appelée que par Micropulse (éteint) et l'ancien moteur. J'avais tort de le présenter comme une confirmation affichée.

## 6. Anciens moteurs

| Module | État | Peut toucher ALIGN TABLEAU ? |
|---|---|---|
| `diffuser_tableau()` | **Actif, seul chemin des entrées** | — |
| `agent()` (align_bot 19071) | Encore appelé, son plan est indisponible | Non |
| `plan_indicateur()` (354) | Encore appelée pour les écrans à boutons | Non |
| BridgeStore | Encore exécuté dans le pont, boîte séparée | Non |
| Micropulse | Reçu, envoi Telegram éteint | Non |
| `auto_entree()`, `auto_trade`, `topstep_trade` | Appelables, réel verrouillé à Faux dans le code | Non |
| Détecteur rapide | Éteint par défaut | Non |

Un test analyse tout le code : seul `diffuser_tableau()` écrit une position, seul ce chemin alimente les statistiques, et aucune fonction liée à un ancien moteur ou à un prix externe ne touche ces mémoires. **Limite** : un écran ouvert avec un bouton peut encore afficher une analyse d'un ancien module. Rien n'est supprimé.

## 7. Production, observé aujourd'hui

- **Version -16 maintenant prouvée pour BTC** : 4 événements lus dans le journal TradingView, champ `moteur` = `M1-20261226-16`, `CRYPTO:BTCUSD`, 1 minute. **OR non vérifié** : marché fermé, aucun événement.
- **Écart de prix Kraken / graphique** : -9,73 et -6,50 points sur deux bougies BTC. OR non mesurable aujourd'hui.
- **Anomalie trouvée à 13 h 14** : l'alerte BTC a envoyé « STOP TOUCHE, SORS — ACHAT », sortie 49179.21, **+276,37 points**, donc une entrée vers 48902.84. Or :
  - aucune entrée n'est dans les journaux du robot de la matinée ;
  - à 13 h 07, ton graphique n'affichait aucune position.
  - Cause établie : cette position était déjà ouverte dans l'historique de l'alerte quand elle a été créée à 11 h 54. Une alerte n'annonce que ce qui arrive après sa création. C'est une conséquence du remplacement des alertes que j'ai fait ce matin.
  - Non établi : pourquoi le graphique et l'alerte n'ont pas le même historique avec la même version. L'état dépend du point de départ du calcul ; je n'ai pas prouvé l'écart exact.
  - Le code en production n'a pas de filtre sur les sorties orphelines : tu as sans doute reçu cette sortie seule sur Telegram. **Non vérifié**, le journal de l'exécution en cours n'est pas lisible.

## 8. Tests

| Type | Ce que cela prouve | Résultat |
|---|---|---|
| Unitaires et bout en bout (Python) | Règles du robot, puis vrais relais, pont et robot reliés en local | 2 762 réussis, 1 ignoré (réseau), 0 échec |
| Worker | File, doublons, durées, sécurité | tous réussis |
| Avant / après | Les nouveaux tests sur l'ancien code | 14 échecs avant, 0 après |
| Pine | Compilation TradingView en lecture seule, avec un témoin fautif bien rejeté | 0 erreur, 0 avertissement |
| Production | Fonctionnement réel | **Non fait pour cette version** : elle n'est pas déployée |

Scénarios de bout en bout : cycle complet BTC, cycle complet OR, deux positions pendant une coupure, pont relancé, robot relancé en position, Telegram en panne puis revenu, événements en désordre et doublons, fermeture OR de 49 h, sortie 5 h en retard, alertes -16.

Le test ignoré est `test_parite_pine.py`, qui demande un accès réseau.

## 9. Impossible à vérifier en simulation

- Un cycle réel complet après déploiement, BTC puis OR
- Une vraie nuit de fermeture CME avec une position OR
- La livraison Telegram réelle de cette version
- Le délai exact entre TradingView et Telegram

## 10. Ce qui attend ton accord

1. **Fusionner #1663** et relancer le robot et le relais : active les corrections 1 à 6, 11 et 12, avec tes alertes actuelles.
2. **Recoller l'indicateur et refaire les alertes** : active 7 (progression), 8, 9 et 10. À faire **sans position ouverte**, pour ne pas revivre le cas de 13 h 14.
3. RSI sur les retournements et relecture du contexte : aucune décision tant que la mesure n'est pas validée.
