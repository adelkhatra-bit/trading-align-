# Carte système historique retirée

Cette carte décrivait l'ancien flux V25 / ROBOT V12 / BridgeStore MTF.
Elle ne doit plus servir à configurer ou diagnostiquer la production.

Référence unique actuelle : ALIGN_ARCHITECTURE.md.

La chaîne officielle est :

ALIGN TABLEAU (Pine) → Worker TABLEAU_SOURCE → relais /tableau →
TableauStore → /bridge/tableau → lire_tableau() →
diffuser_tableau() → Telegram.

Les anciens flux MTF et Micropulse sont désactivés dans le relais et le bot
lorsque ALIGN_TABLEAU_CANONICAL_ONLY=1.
