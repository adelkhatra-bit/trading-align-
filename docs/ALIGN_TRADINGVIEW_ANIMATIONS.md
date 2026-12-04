# ALIGN — animations et coach vocal sur TradingView

## Règle d'interprétation

Pour toute demande du propriétaire mentionnant les animations ALIGN, les bulles, la bande live ou le coach vocal **sur TradingView**, la cible est l'overlay Tampermonkey `docs/live/align-bande-live.user.js`. Il s'exécute sur les pages `https://*.tradingview.com/chart/*` et superpose directement le rendu au graphique TradingView.

Le propriétaire utilise l'indicateur ALIGN et la plateforme TradingView. La page HTTPS `/live/` n'est pas son interface d'animation ni son panneau de commande quotidien. Ne pas la confondre avec l'overlay.

## Rôles des composants

| Composant | Rôle | Règle |
|---|---|---|
| `docs/live/align-bande-live.user.js` | Overlay Tampermonkey TradingView : bande, duo Thomas/Leïla, boutons, commentaires IA et voix navigateur | Surface principale à vérifier et préserver |
| `docs/live/index.html` | Scène transparente ALIGN LIVE, prévue pour TikTok LIVE Studio, avec Thomas/Leïla et animation des avatars | Auxiliaire ; pas l'overlay TradingView |
| `cloud/align-tv-mailbox/worker.js` | Worker et Durable Object `LIVE_SHOW` : relais de dialogues, état du coach et événements START/STOP | Dépendance technique à préserver tant que le producteur de dialogues l'utilise |
| `live-data/live.json` sur `live-data` | Résumé public de marché lu par la scène auxiliaire | Ne pas confondre avec les données privées de signal ni avec le script d'animation |

## Animations retenues (v12.2.41)

Décision écrite du propriétaire (4 décembre 2026) : **seules les deux animations Thomas et Leïla restent**. Les petites fenêtres qui s'ouvraient une à une sont retirées.

- Thomas (gauche, bleu) et Leïla (droite, rose) apparaissent seulement quand `COACH VOCAL ON` et `ANIMATIONS ON` sont actifs. La bouche du locuteur s'anime pendant la synthèse.
- Chaque nouveau commentaire FR passe à l'autre présentateur. Sa version EN parle avec lui. Une relecture garde le même présentateur. Une réplique de la scène ALIGN LIVE garde le locuteur qu'elle indique.
- Les popups animées sont masquées par `html.align-seuls-presentateurs` : feu d'artifice, billets, argent, flash or, panneau, fenêtre show, cadre, chrono, cœurs, bulles au prix, pings, ennui.
- Les caches de prix `align-masque` et `align-etiq` ne sont **jamais** retirés : ce sont des règles produit (v8.2 et v8.3, prix remplacés par « ❓ + lien en bio »). Le test `align-bot/test_bande_presentateurs_popups.py` le verrouille.
- Sous 700 px de large, le duo se retire pour ne jamais recouvrir le texte de la bande.

## Chemin vocal réel

1. Le script Tampermonkey s'exécute sur le graphique TradingView.
2. L'utilisateur active explicitement `COACH VOCAL ON` dans les commandes de l'overlay.
3. Le navigateur prononce les commentaires avec `window.speechSynthesis` et les voix système compatibles, après activation utilisateur.
4. Le script publie les événements vocaux START/STOP vers `LIVE_SHOW` ; la scène auxiliaire lit ces événements pour synchroniser l'animation de la bouche des avatars.
5. La scène `/live/` n'envoie pas le son vers TradingView : l'audio est produit localement par le navigateur qui exécute le userscript.

## Contrôles obligatoires

- Vérifier le dépôt `adelkhatra-bit/trading-align-`, la branche `main`, le SHA, la version du userscript publié et la version réellement installée dans Tampermonkey.
- Vérifier que le script est activé pour `https://*.tradingview.com/chart/*`, que le graphique affiche l'overlay et que le bouton d'animations est ON.
- Vérifier les voix réellement exposées par `speechSynthesis.getVoices()` dans le navigateur, pour `fr-FR` et `en-US` et pour les deux locuteurs. La présence d'une voix Windows dans System.Speech ne prouve pas qu'elle est exposée par Chrome.
- Vérifier l'activation ON/OFF, la réception d'un commentaire IA pour le symbole affiché, la lecture complète de la phrase, puis la séquence Thomas/Leïla si un dialogue est disponible.
- Vérifier `/show/state`, l'état `voiceEnabled` et la fraîcheur de `LIVE_SHOW`. Un état ON sans événement START ne prouve pas que la synthèse a commencé.
- Distinguer explicitement : tests de code, santé du Worker, version Tampermonkey installée, synthèse vocale démarrée et son effectivement entendu. Ne jamais déclarer la voix fonctionnelle sur la seule base d'un endpoint HTTP 200.

## Interdictions

- Ne pas supprimer `/live/`, son producteur de dialogues ou `LIVE_SHOW` simplement parce que le propriétaire n'utilise pas la page comme interface.
- Ne pas détourner une demande « animations sur TradingView » vers la page `/live/`.
- Ne pas remplacer, simplifier, renommer ou repositionner les animations et contrôles existants sans autorisation explicite. L'autorisation du 4 décembre 2026 ne vise que le retrait des petites fenêtres animées : elle ne couvre pas les caches de prix.
- Ne pas substituer une voix robot ou une voix d'un autre locuteur si la voix naturelle attendue manque ; signaler la voix manquante et corriger à la source.
- Ne pas fusionner ni déployer tant que les tests concernés et le contrôle réel TradingView ne sont pas concluants.
