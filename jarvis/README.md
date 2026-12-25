# JARVIS — assistant autonome local pour ALIGN

Ce dossier prépare une extension isolée de JARVIS. Il ne remplace ni `align-bot/align_bot.py`, ni ROBOT V12, ni le bridge, ni les alertes Pine, ni Telegram existant.

## Objectif

Construire un assistant personnel qui peut :
- converser depuis Telegram et une interface web ;
- utiliser un navigateur dédié, lire des pages, cliquer, remplir des formulaires et télécharger des documents ;
- utiliser des outils et des compétences spécialisées ;
- conserver une mémoire locale structurée ;
- exécuter des tâches planifiées et produire un rapport quotidien ;
- choisir un modèle local ou une API gratuite autorisée selon disponibilité ;
- mesurer les tokens réellement consommés/générés par fournisseur et modèle.

## Architecture retenue

- **OpenClaw** : passerelle agent, sessions, outils, navigateur dédié, canaux et tâches planifiées.
- **Ollama** : exécution de modèles ouverts sur la machine de l'utilisateur, sans facturation au token.
- **Fournisseurs API** : uniquement comme secours facultatifs, dans leurs quotas officiels.
- **SQLite local** : journal d'usage des tokens, agrégats journaliers et historique des modèles.
- **Mémoire / compétences** : notes et procédures validées ; aucune modification autonome du code de production.

OpenClaw est une dépendance externe installée depuis son projet officiel ; elle n'est pas copiée ni forkée ici.

## Réalité des tokens

JARVIS ne peut pas fabriquer des crédits Claude, OpenAI ou Groq. Il peut générer un volume croissant de tokens **avec un modèle ouvert qu'il exécute lui-même**. Le volume dépend du matériel, du temps de calcul, de la taille du modèle et du débit. Les offres API gratuites restent soumises à des quotas qui peuvent changer.

Le compteur de ce dossier enregistre les compteurs d'usage retournés par les fournisseurs. Il ne fabrique pas de chiffres et ne stocke ni prompts, ni réponses, ni clés API.

## Navigateurs et sécurité

Le navigateur doit utiliser un profil distinct de celui de l'utilisateur. Ne pas réutiliser les cookies, mots de passe ou sessions du navigateur personnel par défaut. Ne pas exposer le Gateway ou les ports de contrôle sur Internet. Les actions sensibles (paiement, publication, envoi, suppression, modification de compte, trading) doivent exiger une confirmation humaine.

## Installation — à faire sur le PC autorisé

Prérequis à relever avant de choisir le modèle : version Windows, RAM, GPU et VRAM disponibles, espace disque, disponibilité de WSL2/Docker si requis. Aucun modèle n'est sélectionné automatiquement avant cette vérification.

1. Installer Ollama depuis https://ollama.com/download.
2. Vérifier la détection GPU et choisir un modèle compatible avec la VRAM/RAM réelle.
3. Installer OpenClaw depuis https://docs.openclaw.ai/ en suivant la procédure Windows/WSL2 officielle.
4. Activer le navigateur géré et isolé, jamais le profil personnel au premier démarrage.
5. Connecter Telegram par appairage explicite ; ne pas réutiliser le token du bot ALIGN sans décision distincte.
6. Activer une tâche quotidienne de bilan (tokens générés, tâches réalisées, erreurs, mémoire proposée). Les changements de code et les actions sensibles restent soumis à validation.

Les installations locales ne sont pas exécutées par une modification GitHub : elles nécessitent un accès au PC et une validation de l'environnement matériel.

## Compteur d'usage

`token_ledger.py` accepte les champs `usage` normalisés ou les noms courants OpenAI/Groq et Anthropic. Exemple :

```powershell
python .\jarvis\token_ledger.py record --db .\jarvis-data\usage.sqlite --provider ollama --model gemma4:e2b --input-tokens 1200 --output-tokens 850
python .\jarvis\token_ledger.py report --db .\jarvis-data\usage.sqlite
```

Le rapport quotidien additionne les tokens réellement signalés. Pour un modèle local, le compteur mesure les tokens annoncés par l'adaptateur ; la compatibilité des champs dépend du backend utilisé.

## Hors périmètre de cette première base

- aucun merge vers `main` ;
- aucun déploiement ;
- aucune connexion broker ni ordre réel ;
- aucune modification du moteur de signaux ou des scripts Pine ;
- aucune promesse de tokens commerciaux gratuits illimités ;
- aucune installation ou connexion à un compte personnel sans accord explicite.
