# ALIGN — Worker Cloudflare (transport)

**Autorité de signal :** le Worker ne décide pas. L'unique source des nouvelles décisions, plans, Entry/SL/TP et événements de position est **ALIGN TABLEAU**, dans `align-bot/pine/ALIGN_TABLEAU.pine`. L'architecture de bout en bout est maintenue dans [docs/ALIGN_ARCHITECTURE.md](../../docs/ALIGN_ARCHITECTURE.md).

## Responsabilité du Worker

Le Worker `align-tv-mailbox` est une couche de transport isolée :
- accepte les événements TradingView pour BTCUSD et XAUUSD ;
- valide la source, le symbole réel (`tickerid`), l'unité M1 et les champs attendus ;
- conserve et sert les événements TABLEAU via la boîte distincte du marché ;
- transmet les champs et niveaux du graphique sans recalculer Entry, SL ou TP ;
- conserve les routes historiques séparées pour compatibilité ; elles ne sont jamais une autorité pour un nouveau plan ALIGN.

## Routes utiles

- `POST /ingest/tradingview` : webhook TradingView.
- `GET /tableau?symbol=BTCUSD` et `GET /tableau?symbol=XAUUSD` : événements ALIGN TABLEAU pour le feeder.
- `GET /health` : état du Worker sans secret.
- `POST /historique` et `GET /historique` : persistance et relecture historiques.
- `GET /show/*` : synchronisation de présentation LIVE_SHOW ; cette voie ne participe jamais aux décisions.

La route `/mailbox` dessert le flux V25 historique et reste hors du chemin canonique. La route `/micropulse` est un flux séparé ; le bot la désactive pour les notifications officielles en mode canonique (`MICROPULSE_TELEGRAM_ACTIF=False`). Aucune de ces voies ne peut créer ou remplacer une position ALIGN officielle. Le mode canonique production doit garder `ALIGN_TABLEAU_CANONICAL_ONLY=1`.

## Sécurité et invariants

- Marchés autorisés : BTCUSD et XAUUSD.
- Aucun secret dans les URLs, les journaux, le dépôt ou les réponses.
- Le Worker ne fabrique aucun niveau ni aucune direction.
- Données absentes, mal formées ou appartenant à un autre marché : rejet.
- Aucun ordre broker n'est envoyé par ce composant.

## Références

- [Architecture unique](../../docs/ALIGN_ARCHITECTURE.md)
- [Règles de maintenance et de livraison](../../AGENTS.md)
- [Ancienne documentation Worker](../../docs/archive/legacy-2026-12-29/WORKER_README_OLD.md) — historique uniquement.
