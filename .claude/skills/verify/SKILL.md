---
name: verify
description: Vérifie que DLux fonctionne, sans toucher la production - contrôle complet (lint, tests, build, API, pages) ou seulement des captures headless des pages sur un backend isolé. À utiliser dès qu'une page, un composant ou un style du frontend change, ou quand l'utilisateur demande de voir une page ou de vérifier que tout est ok.
---

# verify

Les tests passent même quand une page est mal rendue. Seule une capture relue le
montre. Les autres contrôles ont leur propre skill :

| Changement | Skill |
|---|---|
| Logique backend | `run-tests` |
| Avant un commit ou une PR | `quality-gate` |
| Endpoint | `api-smoke`, sur le backend isolé ci-dessous |
| Page, composant ou style | étapes 1 à 3 ci-dessous |
| « Vérifie que tout est ok » | Contrôle complet ci-dessous |

## Prérequis

Depuis la racine :

```bash
bash scripts/check_prerequis.sh
```

Chaque ligne `MANQUE` donne la correction. Lancer soi-même `uv sync` et `npm ci`. Pour
un outil système (Node, Chrome, uv), demander à l'utilisateur. Port 8010 occupé :
identifier le processus, ne jamais arrêter celui d'une autre session.

## Contrôle complet

1. Prérequis.
2. `quality-gate`, puis `run-tests` sans argument.
3. Backend isolé (étape 1, le frontend est déjà construit).
4. `api-smoke`, dossier `read`.
5. Captures de toutes les routes (étapes 2 et 3).

Aller au bout même si un contrôle échoue, sauf si le suivant en dépend. Ne rien
corriger sans demande. Rendre un tableau : contrôle, OK ou ÉCHEC, message exact. Dire
ce qui n'a pas été couvert : debrid, téléchargement réel, Discord, image Docker.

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
