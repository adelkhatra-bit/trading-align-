# ALIGN — Préalertes MTF Telegram

## Règle de diffusion

Lorsque le plan Pine M15 n'est pas encore confirmé, le bot peut publier une préalerte de contexte si les 12 snapshots TradingView sont présents et frais et si au moins `MIN_ALIGN` unités (actuellement 8) convergent dans le même sens.

La préalerte indique explicitement :

- le biais LONG ou SHORT observé sur les unités de temps ;
- les unités favorables, contraires et neutres ;
- que le plan Pine M15 n'est pas confirmé ;
- qu'aucun Entry, SL ou TP n'est fourni et qu'aucune entrée n'est autorisée.

## Garde-fous conservés

- Une préalerte MTF n'est jamais convertie en `ENTRY_READY`.
- Les niveaux Entry/SL/TP restent réservés au plan canonique Pine v25 confirmé et aux contrôles ROBOT V12 existants.
- Un snapshot manquant ou périmé bloque la préalerte.
- Les messages sont routés vers le canal du marché configuré ; le canal VIP sert de repli uniquement si aucun canal spécifique n'existe pour ce marché.
- Le mode Telegram sur demande reste actif : seule la route temporaire ALIGN FAST autorise ce message sans niveau.

## Test de livraison

Le workflow ponctuel `.github/workflows/align-telegram-delivery-probe.yml` vérifie les canaux BTC/GOLD réellement configurés. Le canal VIP a déjà reçu un message de test confirmé par la réponse Telegram `sendMessage`.
