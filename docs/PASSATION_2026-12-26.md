# ALIGN — passation du 26 décembre 2026

> **Mise à jour 13 h 25** : lire d'abord `RAPPORT_CAUSAL_2026-12-26.md` (code `17015baf`). Il remplace ce qui est dit ici du commentateur, du DXY et de la fermeture de l'or.

## État
| Élément | Valeur |
|---|---|
| Branche | `fix/dxy-consultatif-gold-20261226` (demande de fusion #1663, **non fusionnée**) |
| Départ / `main` | `482483f5cd1061f63bd511bb3846b0d1f9c3c91b` |
| Dernier commit | la tête de la branche (code Pine identique à `e631b174`, compilé sans erreur) |
| `live-data` | données publiques réécrites en continu par le robot ; ne jamais y toucher |
| Pine sur le graphique et dans les alertes BTC / or | `M1-20261226-16` |
| Pine de la branche | `M1-20261226-17` |

**Rien de cette branche n'est actif en production.**

## Corrections de la branche
1. **Dollar consultatif** : les 4 appels ne bloquent plus. Ils se trouvent dans le moteur v25 et dans Micropulse, tous deux coupés ; le chemin TABLEAU → Telegram n'a jamais consulté le dollar.
2. **Pré-alerte** : sens, distance, rebonds lus dans le texte du graphique. « Marché indécis » n'est plus rejeté (régression de #1660, active sur `main`).
3. **Anti-spam** : 10 min entre deux pré-alertes, 30 min avant un sens contraire, même zone = recouvrement d'au moins 50 %, oubli après 4 h.
4. **Suivi** : TP, stop et sortie rattachés à la position réelle (`etat["agenda_positions"]`), pas aux messages envoyés. Envoi raté = nouvelle tentative ; entrée jamais livrée = signalée avec ses niveaux.
5. **Commentateur** : `commenter_positions` suit la position du TABLEAU. L'ancien attendait `cle["trade"]`, créé seulement par le v25 retiré.
6. **Référence de scénario** : créée par le Pine, transmise telle quelle par le Worker et le robot.
7. **Ligne « Zone »** : la zone du plan est prioritaire. Attention : `zone_low` / `zone_high` du plan envoyé suivent ce changement.

## Mise en service, dans cet ordre
1. Accord d'Adel, puis fusion de #1663 (vérifier que `main` est toujours `482483f5`).
2. Le Worker se déploie seul (`align-mailbox-secrets.yml`, sur `main`). Vérifier qu'il est vert.
3. Le robot ne prend le nouveau code qu'à son prochain démarrage : toutes les 6 h, ou lancement manuel de `align-bot.yml`. Contrôler `WORKER_CHECKOUT_SHA`.
4. **Accord séparé d'Adel requis** : recoller le Pine -17, puis recréer les alertes BTC et or (1 min, « Any alert() function call », même webhook) avant d'effacer les anciennes. Effacer une alerte efface son journal.
5. Contrôler en réel : une pré-alerte, une entrée, un commentaire, une sortie, avec la même référence sur le graphique et sur Telegram.

Sans l'étape 4 : pas de référence, et l'avertissement « Alerte TradingView pas à jour » sur les entrées et préparations du propriétaire.

## Actif ou pas
| Moment | Ce qui devient actif |
|---|---|
| Aujourd'hui | Pré-alertes, préparations, entrées, stops et sorties de l'ancien code ; Pine -16 |
| Dès la fusion | Relais : accepte la référence de scénario. Robot : **rien** tant qu'il n'a pas redémarré |
| Après redémarrage du robot | Pré-alerte complète, anti-spam, suivi sur position réelle, commentateur, marché indécis |
| Après recollage du Pine et nouvelles alertes | Référence partout, zone visée prioritaire, fin de l'avertissement de version |

Lancer `align-bot.yml` à la main suffit : l'ancien robot détecte la relève, sauvegarde et s'arrête.

## Entrées : ce qui est prouvé
- Journaux réels du 7 au 26 décembre : **2 entrées BTC**, le 25 à 13 h 36 et 17 h 01 (Paris), chacune précédée d'une préparation environ 40 s plus tôt et suivie d'une sortie. Aucune entrée or dans ces journaux.
- `test_parcours_entree.py` : vrais relais, pont, transmetteur et robot, BTC et or, niveaux au centime.
- Aucun ancien moteur n'est sur ce chemin : `diffuser_tableau` ne lit que `/bridge/tableau`.

## Pourquoi une pré-alerte peut rester sans entrée (règles du Pine, inchangées)
1. Pas de retournement M1 confirmé, ou contre la tendance du jour, ou stop trop serré, ou pas parti d'une bonne zone.
2. Unités de temps en désaccord ; gain au TP 1 inférieur au risque.
3. Préparation annulée : prix non revenu à l'entrée en 60 min (le message du graphique dit 15, à tort), ou TP 1 atteint sans y revenir, ou marché fermé.
4. Or seulement : le robot refuse encore une entrée contre le jour si la 1 h ne la confirme pas.

## Tests
```
cd align-bot && PYTHONPATH=.. python3 -m pytest -q -p no:randomly
cd cloud/align-tv-mailbox && node test_worker.mjs
```
2743 réussis, 1 ignoré, 83 contrôles Worker. Ignoré : `test_parite_pine.py:511`, il exige le réseau (`ALIGN_PARITE_RESEAU=1`).

## Ouvert
- Audit complet et défauts restants : `docs/AUDIT_COMPLET_2026-12-26.md`.
- Aucun cycle réel complet observé depuis les corrections.
- Le prix du commentateur vient de Kraken (BTC) et du flux or du robot : progression indicative, jamais un niveau.
- L'alerte DXY est refusée par le Worker : elle n'alimente rien.
- Rentabilité non démontrée. Frais FundedNext réels inconnus.

## À ne pas faire
- Relier `agenda_positions` à `cle["trade"]` : cela atteindrait `auto_entree`, donc des ordres réels.
- Remettre le filtre dollar en condition, ou recalculer Entry, SL ou TP dans le robot.
- Lire l'étape « validate » d'un journal comme de la production : ce sont les tests. La production est l'étape « Analyse BTC + Gold et envoi Telegram ».
- Modifier la branche de #1652.
