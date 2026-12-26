> ## ⚠️ DOCUMENT PÉRIMÉ
>
> Ce document décrit l'ancien moteur **ALIGN_MTF_PRO_v25**, qui est **abandonné**.
> L'indicateur unique du projet est **ALIGN TABLEAU**.
>
> **➡️ Architecture réelle : [docs/ALIGN_ARCHITECTURE.md](../docs/ALIGN_ARCHITECTURE.md)**
>
> Rien n'a été supprimé ici : le contenu est conservé pour l'historique des décisions.
> Mais **ne suis aucune de ses instructions d'installation ou d'alertes** : elles
> renvoient à v25 et créeraient une configuration périmée.

# ALIGN — Préalertes MTF Telegram

## Règle de diffusion

Lorsque le plan Pine M15 n'est pas encore confirmé, le bot peut publier une préalerte de contexte dans deux cas :\n\n- **Confluence globale** : les 12 snapshots TradingView sont présents et frais et au moins `MIN_ALIGN` unités (actuellement 8) convergent dans le même sens.\n- **Confluence micro** : M1, M3 et M5 sont tous frais ; au moins 2/3 convergent et aucune des trois unités ne s'oppose au sens observé.

La préalerte indique explicitement :

- le biais LONG ou SHORT observé sur les unités de temps (12 UT ou M1/M3/M5 selon le cas) ;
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

Le canal VIP a déjà reçu un message de test confirmé par la réponse Telegram `sendMessage`. Le workflow `.github/workflows/align-telegram-delivery-probe.yml` est désormais réservé à un lancement manuel de la suite de régression ; il ne renvoie aucun message Telegram.
