# ALIGN — passation du 26 décembre 2026

## État
| Élément | Valeur |
|---|---|
| Branche | `fix/dxy-consultatif-gold-20261226` (demande de fusion #1663, **non fusionnée**) |
| Départ / `main` | `482483f5cd1061f63bd511bb3846b0d1f9c3c91b` |
| Dernier commit de code | `e631b17465f9023f3ff2166916c7ab9e8f5ed633` |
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

## Tests
```
cd align-bot && PYTHONPATH=.. python3 -m pytest -q -p no:randomly
cd cloud/align-tv-mailbox && node test_worker.mjs
```
2741 réussis, 1 ignoré, 83 contrôles Worker. Ignoré : `test_parite_pine.py:511`, il exige le réseau (`ALIGN_PARITE_RESEAU=1`).

## Ouvert
- Aucun cycle réel complet observé depuis les corrections.
- Le prix du commentateur vient de Kraken (BTC) et du flux or du robot : progression indicative, jamais un niveau.
- L'alerte DXY est refusée par le Worker : elle n'alimente rien.
- Rentabilité non démontrée. Frais FundedNext réels inconnus.

## À ne pas faire
- Relier `agenda_positions` à `cle["trade"]` : cela atteindrait `auto_entree`, donc des ordres réels.
- Remettre le filtre dollar en condition, ou recalculer Entry, SL ou TP dans le robot.
- Lire l'étape « validate » d'un journal comme de la production : ce sont les tests. La production est l'étape « Analyse BTC + Gold et envoi Telegram ».
- Modifier la branche de #1652.
