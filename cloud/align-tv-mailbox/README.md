# ALIGN TV Worker — transport de la source unique

## Rôle

Ce Worker transporte exclusivement les événements de **ALIGN TABLEAU** vers le bridge local du bot. Il ne calcule aucun signal, prix, Entry, SL ou TP.

**Indicateur officiel unique :** `align-bot/pine/ALIGN_TABLEAU.pine` (TradingView : **ALIGN TABLEAU**, Pine v6).

## Chaîne active

```
TradingView · ALIGN TABLEAU · graphique M1 BTCUSD / XAUUSD
    → POST /ingest/tradingview
    → Durable Object · événements TABLEAU par symbole
    → GET /tableau?symbol=BTCUSD ou XAUUSD
    → align_tv_mailbox_feeder.py
    → align_tv_bridge.py · TableauStore
    → align_bot.lire_tableau() / diffuser_tableau()
    → Telegram + live-data/live.json
```

Le Worker conserve le JSON reconnu, contrôle le ticker réel, le marché et l'intervalle M1. Le feeder transmet les événements ; le bridge et le bot appliquent leurs propres validations. Aucun maillon ne remplace les niveaux du graphique par un calcul local.

## Verrou de source unique

La configuration de déploiement définit `ALIGN_TABLEAU_CANONICAL_ONLY = "1"` dans `wrangler.toml`. Le Worker est également fermé par défaut si cette variable est absente.

En mode canonique :
- seuls les événements avec `source: "ALIGN_TABLEAU"` sont acceptés ;
- les événements des anciens flux sont ignorés avec `202 / canonical_source_only` ;
- les anciennes routes de lecture `/mailbox`, `/micropulse`, `/stats` et `/debug` répondent `410` ;
- `/tableau` reste la seule lecture du flux de signaux ;
- `/health` annonce `canonicalSource: "ALIGN_TABLEAU"` et la seule source active.

Le seul mode de compatibilité local exige simultanément `ALIGN_TABLEAU_CANONICAL_ONLY="0"` et `ALIGN_TABLEAU_TEST_ALLOW_LEGACY="1"`. La configuration de production `ALIGN_TABLEAU_CANONICAL_ONLY="1"` est prioritaire et ne peut pas être neutralisée par le drapeau de test. **Ne jamais définir le drapeau de test dans Cloudflare.** Le bot, le feeder et le bridge forcent également le verrou au démarrage.

## Routes actives

| Méthode / route | Fonction |
|---|---|
| `POST /ingest/tradingview` | Webhook TradingView ; accepté depuis les IP officielles TradingView |
| `POST /ingest/<ALIGN_TV_INGEST_TOKEN>` | Ingestion autorisée pour tests/outils |
| `GET /tableau?symbol=BTCUSD` | Lecture des événements TABLEAU, authentification Bearer |
| `GET /tableau?symbol=XAUUSD` | Lecture des événements TABLEAU, authentification Bearer |
| `GET /historique` | Relecture paginée de l'historique officiel, authentification Bearer |
| `POST /historique` | Ajout idempotent des lignes officielles, authentification Bearer |
| `GET /health` | Santé et identité de la source, sans secret |

Le Worker accepte uniquement `BTCUSD` et `XAUUSD`. Une alerte doit provenir du graphique M1. Les autres unités sont refusées.

## Stockage et données

La file TABLEAU garde les événements de position jusqu'à 24 heures afin qu'une interruption du bot ou du bridge ne fasse pas perdre un suivi. Les événements de contexte expirent plus tôt. Le coffre `HISTORIQUE` conserve les événements et positions officiels déjà copiés ; il est append-only et n'est pas une boîte de signaux concurrente.

Ce changement ferme l'ingestion et la lecture des anciens flux en production. **Il ne supprime pas physiquement les anciens enregistrements déjà présents dans leurs Durable Objects.** Une purge persistante est une opération distincte, à effectuer et vérifier par le propriétaire après contrôle des positions encore ouvertes. Les boîtes de données officielles TABLEAU et le coffre `HISTORIQUE` ne doivent pas être effacés.

## Scène ALIGN LIVE

Les routes `/show/*` restent un canal de présentation séparé (TikTok LIVE Studio / overlay). Elles ne sont pas une source de signaux et ne modifient jamais les événements, niveaux ou positions TABLEAU.

## Secrets

Les noms de variables attendus sont `ALIGN_TV_INGEST_TOKEN`, `ALIGN_TV_MAILBOX_TOKEN` et, pour la scène, `ALIGN_PRESENCE_TOKEN`. Leurs valeurs restent dans Cloudflare Secrets / GitHub Secrets ; elles ne doivent jamais apparaître dans le dépôt ou les logs.

## Validation

- `node cloud/align-tv-mailbox/test_worker.mjs` : ingestion TABLEAU, rejet des sources retirées en mode canonique, authentification, isolation BTC/GOLD, file durable, historique et scène.
- `python -m unittest discover -s align-bot -p "test_tableau_only_runtime_lock.py" -v` : verrouillage du bot, du feeder, du bridge et de Wrangler.
- Les tests locaux/CI ne prouvent pas à eux seuls le fonctionnement live de TradingView, les alertes serveur ou la livraison Telegram.
