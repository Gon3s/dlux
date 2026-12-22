---
name: verify
description: Vérifie un changement DLux dans l'application réelle, avec des captures headless des pages sur un backend isolé, sans toucher la production. À utiliser dès qu'une page, un composant ou un style du frontend change, ou quand l'utilisateur demande de voir ou de vérifier une page.
---

# verify

Les tests passent même quand une page est mal rendue. Seule une capture relue le
montre. Les autres contrôles ont leur propre skill :

| Changement | Skill |
|---|---|
| Logique backend | `run-tests` |
| Avant un commit ou une PR | `quality-gate` |
| Endpoint | `api-smoke`, uniquement sur le backend isolé ci-dessous, jamais `--env server` : la collection crée des téléchargements et modifie les réglages. Elle n'envoie pas de jeton : attendre des 401 sur les routes protégées. |
| Page, composant ou style | la suite de ce document |

## 1. Démarrer un backend isolé

Construire le frontend (`cd frontend && npm ci && npm run build`), puis lancer en
arrière-plan, avec le dossier temporaire de la session pour `<dossier>` :

```bash
cd backend && env API_TOKEN=verify DATABASE_URL=sqlite+aiosqlite:///<dossier>/verify.db \
  DOWNLOAD_PATH=<dossier>/media ALLDEBRID_API_KEY= REALDEBRID_API_TOKEN= \
  BOT_NOTIFY_URL= NOTIFICATION_ENABLED=false \
  uv run uvicorn app.main:app --host 127.0.0.1 --port 8010
```

- `<dossier>` est un chemin absolu existant : l'URL contient alors quatre `/`.
- Ces variables priment sur le `.env` de la racine. N'en retirer aucune : sans elles,
  le backend utilise la vraie base, les clés debrid et les notifications.
- La base est vide. Si le changement dépend de données, insérer des lignes de test
  dans `verify.db`, jamais avec le statut `queued` : la file les traiterait.
- `/search` peut interroger la vraie source : c'est une lecture, sans téléchargement.

## 2. Capturer

Depuis la racine :

```bash
API_TOKEN=verify python3 scripts/capture_ui.py /downloads /settings --out <dossier>
```

Une capture bureau (1280 px) et une mobile (390 px) par page. Le script passe la
connexion et ne relaie que les lectures. Il affiche les réponses en erreur.

Routes : `/login`, `/search`, `/downloads`, `/history`, `/favorites`,
`/notifications`, `/settings`.

## 3. Relire

Ouvrir chaque image et vérifier que le changement est visible, que les styles sont
appliqués et que rien n'est coupé ou superposé, en bureau comme en mobile.

Une capture montre l'état au chargement : modales, formulaires ouverts et progression
en temps réel (WebSocket) ne sont pas couverts. Le dire dans le compte rendu.

Corriger ce que la tâche a cassé, en deux tours au maximum. Un défaut antérieur est
signalé, pas corrigé. Arrêter le backend isolé à la fin.
