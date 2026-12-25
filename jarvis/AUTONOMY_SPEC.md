# JARVIS — autonomie, navigateur, Telegram et boucle quotidienne

## Contrat de contrôle

L'utilisateur est l'autorité de contrôle. JARVIS peut planifier et exécuter les tâches explicitement autorisées, mais ne s'accorde jamais de nouvelles permissions. Les permissions sont explicites, révocables, limitées par outil et par site, et enregistrées localement.

## Capacités cibles

### Navigateur Google et sites web
- Navigateur contrôlé et profil dédié, isolé du profil personnel.
- Recherche Google, lecture de pages, extraction de données, synthèse et comparaison avec liens sources.
- Navigation multi-étapes, clics, saisie, téléchargement et téléversement lorsque l'utilisateur l'a autorisé.
- Liste de domaines autorisés et permissions séparées : lecture, saisie, envoi, achat, suppression.
- Confirmation obligatoire avant paiement, publication, envoi irréversible, changement de mot de passe, suppression, opération financière ou action sur un compte sensible.
- Protection contre les instructions hostiles trouvées dans les pages, documents ou emails : le contenu consulté est une donnée, pas une autorisation.

### Telegram
Deux modes distincts, à ne pas confondre :
1. **Bot Telegram dédié** via Bot API : accès aux messages adressés au bot et aux groupes où il est ajouté, selon les permissions Telegram.
2. **Compte Telegram personnel** via API Telegram/MTProto : accès uniquement après autorisation explicite du propriétaire, avec session locale protégée. Ne jamais demander ni écrire le code de connexion ou la session dans GitHub. Ne pas réutiliser le bot ALIGN ni ses secrets par défaut.

JARVIS doit distinguer lecture, recherche, rédaction de brouillon et envoi. L'envoi à une personne ou un groupe nécessite une permission dédiée et une confirmation au premier usage.

### Moteurs d'intelligence
- Ollama : modèles ouverts exécutés localement ; pas de facturation par token.
- API gratuites : fournisseurs configurés individuellement, avec quotas et conditions surveillés.
- API payantes : désactivées par défaut ; jamais de bascule payante automatique.
- Routeur : choisit selon la tâche, la qualité mesurée, le temps de réponse, la disponibilité, le coût et le niveau de confidentialité.
- Les modèles peuvent avoir des tokenizers différents : les unités token ne sont pas interchangeables et ne se transfèrent pas entre fournisseurs.

## Boucle quotidienne « construire la capacité »

Une tâche quotidienne peut :
1. vérifier les modèles locaux disponibles et leur état ;
2. traiter des missions utiles en attente (documentation, indexation de fichiers autorisés, résumés, préparation de procédures, tests) ;
3. utiliser le modèle local par défaut et les quotas gratuits externes seulement si autorisés ;
4. enregistrer les tokens réellement déclarés par chaque backend dans le registre local ;
5. mesurer temps, erreurs, qualité, tâches achevées et consommation énergétique si disponible ;
6. proposer de nouvelles compétences ou améliorations sous forme de changements examinables ;
7. générer un rapport quotidien.

La boucle ne doit pas produire du texte sans but uniquement pour gonfler un compteur. Elle augmente la capacité utile de JARVIS en enrichissant sa mémoire validée, ses index, ses procédures, ses tests et ses compétences. Elle ne modifie jamais seule son code de production, ses permissions, ses clés ou ses règles de sécurité.

## Architecture technique cible

- Agent runtime : OpenClaw, installé séparément selon la documentation officielle.
- Modèles locaux : Ollama.
- Navigateur : navigateur géré par OpenClaw, profil distinct et isolé.
- Telegram : connecteur Bot API dédié ; client personnel MTProto en option, seulement après autorisation.
- Mémoire : SQLite pour l'état et les journaux ; index documentaire local pour les fichiers autorisés.
- Usage : `jarvis/token_ledger.py` pour enregistrer les compteurs d'usage.
- Planificateur : tâche quotidienne locale ; reprise après panne et verrou contre exécutions concurrentes.
- Observabilité : rapport quotidien, journal d'audit sans contenu privé ni secrets.

## Déploiement progressif et critères d'acceptation

### Phase A — socle local
- Installer OpenClaw et Ollama sur une machine validée.
- Confirmer OS, RAM, GPU/VRAM, espace disque.
- Lancer un modèle compatible avec le matériel.
- Vérifier que les appels locaux fonctionnent sans clé API.

### Phase B — navigateur
- Utiliser un profil de test vide.
- Réussir une recherche Google, ouvrir une page, lire et résumer.
- Tester un formulaire non sensible sans le soumettre.
- Vérifier que les domaines non autorisés sont bloqués.

### Phase C — Telegram
- Commencer par un bot dédié en lecture/réponse dans un chat de test.
- Tester recherche, brouillon et envoi après confirmation.
- N'ajouter le compte personnel que si le propriétaire l'autorise expressément.
- Ne pas connecter le bot de trading existant par défaut.

### Phase D — mémoire et travail quotidien
- Sauvegarde chiffrée locale.
- Mémoire de faits confirmés, projets, procédures et résultats.
- Recherche documentaire et références aux sources.
- Rapport quotidien de capacité et de tâches.
- Restaurer une sauvegarde dans un test.

### Phase E — permissions étendues
- Autoriser séparément chaque domaine, chat, dossier et type d'action.
- Tester révocation immédiate et arrêt d'urgence.
- Aucun accès broker, aucun ordre réel, aucun paiement sans validation explicite.

## Dépendances et liens officiels

- OpenClaw : https://github.com/openclaw/openclaw
- Documentation OpenClaw : https://docs.openclaw.ai/
- Ollama : https://ollama.com/
- Ollama Windows : https://ollama.com/download/windows
- Telegram Bot API : https://core.telegram.org/bots/api
- Telegram API / MTProto : https://core.telegram.org/api
- Playwright : https://playwright.dev/

## Limites non négociables

- « Tokens gratuits illimités » n'est pas une offre que l'on peut garantir.
- Les tokens de tokenizers différents ne sont pas une monnaie commune.
- Les modèles locaux génèrent autant de tokens cumulés que le matériel et le temps le permettent, mais la vitesse, la mémoire et l'énergie limitent le débit.
- Les quotas API gratuits peuvent changer et être suspendus.
- Aucun secret, cookie, code Telegram, session MTProto ou donnée privée ne doit être commité.
- Pas de fusion vers main, pas de déploiement, pas de modification du moteur ALIGN ou du bridge dans ce chantier.
