# Référence historique retirée

Ce document ne définit plus l'architecture ni la source de vérité d'ALIGN.
Il contenait des consignes héritées de l'ancien flux V25/BridgeStore.

Référence unique actuelle : ALIGN_ARCHITECTURE.md.

La source des plans, entrées, Entry/SL/TP et suivis officiels est exclusivement
l'indicateur ALIGN TABLEAU (align-bot/pine/ALIGN_TABLEAU.pine), puis son flux
ALIGN_TABLEAU vers TableauStore et diffuser_tableau().

Ne pas utiliser ce fichier pour configurer TradingView, le Worker, le bridge ou le bot.
