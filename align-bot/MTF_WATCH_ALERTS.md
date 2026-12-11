# ALIGN — Préalertes MTF Telegram

## États visibles dans Telegram

Une préalerte MTF est une **lecture de contexte**, jamais un signal d'achat ou de vente. Le RSI n'est pas affiché : le bouton « Savoir plus » explique la direction et l'activité des échanges avec des mots courants.

- **Surveillance MTF — pas d'entrée** : le compteur décrit les dernières bougies clôturées sur 12 unités (seuil global 8/12) ou sur M1/M3/M5 (seuil micro 2/3). Il ne décrit pas le sens du prix en direct.
- **Plan M15 confirmé — pas encore d'entrée** : Pine v25 a confirmé le plan directeur. Le bot attend encore la clôture de l'unité de déclenchement correspondant à la stratégie.
- **Entrée LONG / SHORT** : message distinct envoyé uniquement si le plan reste frais, si le déclencheur clôturé est valide, si le prix respecte la zone et si ROBOT V12 accepte les contrôles. Son titre affiche explicitement **ENTRÉE LONGUE 🟢** en vert ou **ENTRÉE SHORT 🔴** en rouge. Le message porte Entry, SL, TP1 et TP2.

## Ce qui déclenche la suite

Le plan directeur est calculé sur **M15**. L'unité de déclenchement dépend de la stratégie canonique :

| Stratégie | Bougie de déclenchement attendue |
|---|---|
| SCALPING | M1 |
| DAY / INTRADAY | M5 |
| SWING | H1 |

La clôture de la bougie déclencheuse n'autorise pas à elle seule une entrée : retest, niveau de décision, prix dans la zone, fraîcheur du plan et validation ROBOT V12 restent obligatoires.

Le bot ne notifie pas chaque clôture de bougie ordinaire, afin de ne pas encombrer Telegram. Il notifie les changements utiles : préalerte de confluence, passage du plan M15 à confirmé, puis entrée seulement lorsque toutes les conditions sont réunies.

## Règle de diffusion

Lorsque le plan Pine M15 n'est pas encore confirmé, le bot peut publier une préalerte dans deux cas :

- **Confluence globale** : les 12 snapshots TradingView sont présents et frais et au moins `MIN_ALIGN` unités (actuellement 8) convergent dans le même sens.
- **Confluence micro** : M1, M3 et M5 sont tous frais ; au moins 2/3 convergent et aucune des trois unités ne s'oppose au sens observé.

La vue détaillée « Savoir plus » doit expliquer en langage courant, sans valeurs RSI ni ratios de volume :
- ce que mesure le compteur de bougies clôturées ;
- pourquoi le prix en direct peut temporairement évoluer dans l'autre sens ;
- pourquoi aucune entrée n'est autorisée à ce stade ;
- quelle unité de déclenchement est attendue après confirmation M15.

## Garde-fous conservés

- Une préalerte MTF n'est jamais convertie en `ENTRY_READY`.
- Les niveaux Entry/SL/TP restent réservés au plan canonique Pine v25 confirmé et aux contrôles ROBOT V12 existants.
- Un snapshot manquant ou périmé bloque la préalerte.
- Les messages sont routés vers le canal du marché configuré ; le canal VIP sert de repli uniquement si aucun canal spécifique n'existe pour ce marché.
- Le mode Telegram sur demande reste actif : seule la route temporaire ALIGN FAST autorise ce message sans niveau.
- Aucun ordre broker réel n'est émis par ces messages ou par les boutons de recherche.

## Vérification de livraison

Les tests automatisés valident le texte, le routage et les transitions d'état. Ils ne remplacent pas une vérification d'envoi réel sur une destination Telegram de test autorisée. Aucun message de test ne doit être envoyé aux groupes ou abonnés réels.
