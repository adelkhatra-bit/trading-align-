# ALIGN — transport TradingView (Worker Cloudflare)

## Rôle

Le Worker `align-tv-mailbox` transporte les événements de l'indicateur canonique `ALIGN_TABLEAU` et de la source séparée `MICROPULSE_SIMPLE`. Il vérifie l'identité du marché et le schéma de transport, puis conserve les événements dans des Durable Objects séparés par source et marché. Il héberge également le canal de présentation ALIGN LIVE (`LIVE_SHOW`), isolé des données de trading.

Le Worker ne calcule aucun plan et ne modifie aucun niveau. Le bridge Python `align-bot/align_tv_bridge.py` valide les événements ALIGN TABLEAU via `TableauStore`. Les anciens snapshots MTF V25 ne sont plus un contrat actif : un payload `ALIGN_MTF_PRO_V25` est ignoré avec `reason: retired_source`.

## Chaîne runtime canonique

```
TradingView · ALIGN_TABLEAU · BTCUSD / XAUUSD
  → POST /ingest/tradingview sur ce Worker
  → Durable Object « TABLEAU:<symbole> » · événements + receivedAt
  → align_tv_mailbox_feeder.py dans le runner GitHub · GET /tableau
  → POST inchangé vers align_tv_bridge.py sur 127.0.0.1:4100
  → TableauStore · validation d'événement, marché, fraîcheur et niveaux
  → GET /bridge/tableau par align_bot.py
  → diffusion Telegram et publication live-data/live.json
```

Le bridge sur 4100 démarre dans le même runner GitHub que le BOT. Il est éphémère ; il n'exige ni PC allumé, ni service Node local, ni tunnel vers le port 4100. Les jetons du bridge local sont générés aléatoirement et masqués à chaque run.

## Routes du Worker

| Méthode / route | Appelant | Fonction |
|---|---|---|
| `POST /ingest/tradingview` | TradingView, depuis l'une des quatre IP officielles autorisées | Reçoit les événements ALIGN_TABLEAU et MICROPULSE_SIMPLE ; aucun jeton dans l'URL |
| `POST /ingest/<ALIGN_TV_INGEST_TOKEN>` | Envoi manuel ou tests autorisés | Route à jeton, pas l'URL webhook de production TradingView |
| `GET /tableau?symbol=BTCUSD` | Feeder GitHub Actions, Bearer `ALIGN_TV_MAILBOX_TOKEN` | Lit les événements `ALIGN_TABLEAU` de la boîte `TABLEAU:BTCUSD`. Idem pour XAUUSD |
| `GET /micropulse?symbol=BTCUSD` | Feeder GitHub Actions, Bearer `ALIGN_TV_MAILBOX_TOKEN` | Lit les événements `MICROPULSE_SIMPLE` de la boîte `MICRO:BTCUSD`, séparée de Tableau |
| `GET /health` | Contrôle technique | Retourne `source: ALIGN_TABLEAU` et les sources actives, sans exposer de secret |
| `GET /show/publish?message=<JSON>` | Page ALIGN LIVE, origine GitHub Pages autorisée | Publie une paire de répliques Thomas/Leïla ; validation stricte et cadence minimale |
| `GET /show/state` | Page ALIGN LIVE et userscript TradingView | Lit la dernière paire, l'état du bouton vocal et le dernier événement de voix |
| `GET /show/voice?message=<JSON>` | Userscript Tampermonkey | Publie le locuteur, la langue, le texte prononcé et la durée pour synchroniser la bouche |
| `GET /show/coach?enabled=1|0` | Userscript Tampermonkey | Propage l'état ON/OFF du coach vocal à la scène |

Webhook TradingView :

`https://align-tv-mailbox.adel-khatra.workers.dev/ingest/tradingview`

Les seuls symboles acceptés sont `BTCUSD` et `XAUUSD`. Le marché vient du `tickerid` réel du graphique, jamais d'un champ de symbole libre. BTC et GOLD restent strictement séparés.

## Stockage et fraîcheur

- `TABLEAU:<symbole>` stocke les événements ALIGN TABLEAU par type d'événement. Un nouveau TP ne remplace donc pas le plan ou les autres événements.
- `MICRO:<symbole>` stocke les événements Micropulse dans un namespace distinct ; aucune lecture ne mélange les sources.
- Chaque événement porte un `receivedAt` côté Worker. Les événements trop anciens ne sont pas servis.
- Le bridge `TableauStore` applique ses propres délais de validité : les événements d'information et les plans n'ont pas la même durée de vie.
- `LIVE_SHOW` utilise un ID distinct ; ses répliques et événements vocaux ne touchent jamais les boîtes de trading.
- KV n'est pas utilisé pour les événements actifs ; le namespace historique `align-tv-mailbox-kv` n'est pas une source de trading.

## Configuration runtime du relais

`align_tv_mailbox_feeder.py` utilise :

- `ALIGN_TV_MAILBOX_URL` : URL de ce Worker (valeur par défaut dans le feeder).
- `ALIGN_TV_MAILBOX_TOKEN` : jeton de lecture direct si fourni ; sinon le feeder dérive le jeton HMAC-SHA256 depuis `CLOUDFLARE_API_TOKEN`.
- `CLOUDFLARE_API_TOKEN` : secret racine utilisé pour dériver le jeton de lecture. Sa valeur n'est jamais journalisée.
- `ALIGN_TV_LOCAL_URL` : bridge Python local au runner, par défaut `http://127.0.0.1:4100`.
- `ALIGN_TV_INGEST_TOKEN` : jeton aléatoire propre au run, utilisé par le feeder pour poster dans le bridge Python local.

Le workflow `.github/workflows/align-bot.yml` démarre le bridge et le feeder lorsqu'aucun override externe `ALIGN_TV_API_URL` n'est fourni et que le secret Cloudflare requis est disponible. Il génère séparément les jetons locaux de lecture et d'ingestion. Ces jetons ne doivent jamais être copiés dans TradingView, un commit, un log public ou un message.

Si `ALIGN_TV_API_URL` / `ALIGN_TV_READ_TOKEN` sont configurés comme secrets du BOT, le bridge HTTPS externe doit implémenter `/bridge/tableau` et `/bridge/micropulse`. La seule route historique `/bridge/robot-v12/mtf` ne suffit plus.

## Contrat ALIGN TABLEAU

Le Worker n'accepte que les sources actives `ALIGN_TABLEAU` et `MICROPULSE_SIMPLE`. Les événements Tableau doivent appartenir à la liste autorisée, utiliser `interval = 1`, présenter un `tickerid` cohérent et contenir des champs de niveaux connus et numériques lorsque l'événement les exige.

Le Worker ne crée jamais de niveaux. `TableauStore` réalise la validation métier avant que le bot ne puisse annoncer un plan. Les événements `PREPARATION`, `ZONE`, `TENDANCE` et autres messages d'information ne sont jamais transformés en entrée.

Le flux V25 MTF et son ancienne route `/mailbox` sont retirés. Une requête vers `/mailbox` retourne 404 ; un ancien payload V25 est ignoré et ne remplit aucune boîte.

## Différence avec le serveur historique du port 4000

Le serveur Node `server.js` et l'extension `tradingview-analyzer` étaient un chemin historique distinct :

```
Extension TradingView · scrape du graphique
  → POST http://127.0.0.1:4000/tradingview/live
  → cache Node tradingview-mtf-cache.json
```

Ce chemin n'est ni le Worker Cloudflare ni le bridge Python du runner. Il ne doit pas être utilisé comme preuve que le BOT consomme les événements ALIGN TABLEAU.

## Tests

- `node cloud/align-tv-mailbox/test_worker.mjs` : routes, authentification, isolement des marchés/sources, rejet du V25, CORS GitHub Pages et canal vocal.
- `python -m unittest discover -s align-bot -p "test_align_tv_mailbox_feeder.py" -v` : tests historiques du relais MTF et tests actifs du relais d'événements.
- `python -m unittest discover -s align-bot -p "test_align_tableau_source.py" -v` : validation des événements et des plans ALIGN TABLEAU.
- `python -m unittest discover -s align-bot -p "test_align_tv_bridge.py" -v` : tests du bridge historique ; ne constituent pas une preuve du chemin Tableau à eux seuls.

Les tests locaux/CI valident le code et le contrat. Ils ne prouvent pas que les deux alertes TradingView sont configurées ou que les événements sont reçus en production ; cette vérification doit être faite séparément et en lecture seule.
