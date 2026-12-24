# CLAUDE.md - DLux v2

Application trois tiers pour rechercher et télécharger des films/séries/mangas
depuis Wawacity via un service debrid (AllDebrid ou Real-Debrid).

- **`backend/`** - FastAPI (Python 3.12) : toute la logique scraping, debrid, téléchargement, BDD
- **`frontend/`** - Angular 22 + Tailwind CSS v4 : interface web principale
- **`bot/`** - Discord Bot thin client : appelle le backend via HTTP

## Où trouver quoi

| Besoin | Source |
|---|---|
| Variables d'environnement, endpoints API | [README.md](README.md) (`.env.example` pour les valeurs) |
| Déploiement, mise à jour, rollback | [docs/deploiement.md](docs/deploiement.md) |
| Architecture et flux | [docs/architecture-v2.md](docs/architecture-v2.md), [docs/plan-v2.md](docs/plan-v2.md) |
| Priorités techniques | [TODO.md](TODO.md) |
| Procédures (tests, lint, migration, scraper, rendu) | `.claude/skills/<nom>/SKILL.md` |

## Principes de travail

Pour les tâches triviales, utiliser son jugement.

- **Réfléchir avant de coder** : expliciter les hypothèses importantes. Présenter
  les interprétations possibles et les compromis avant d'implémenter. Si un point
  bloque ou reste ambigu, le nommer et demander une précision.
- **Simplicité d'abord** : le minimum de code qui résout la demande. Pas de
  fonctionnalité, d'abstraction ou de configurabilité spéculative, ni de gestion
  d'erreurs pour des scénarios impossibles.
- **Changements chirurgicaux** : modifier uniquement les lignes nécessaires, dans
  le style existant. Supprimer seulement ce que ses propres changements rendent
  inutile. Mentionner le code mort ou les problèmes hors périmètre sans les corriger.
- **Critères vérifiables** : pour un bug, reproduire ou cibler le comportement
  attendu avant de corriger. Pour une refactorisation, tests verts avant et après.
  Pour une tâche multi-étapes, un plan court avec la vérification associée.

## Lancer en local

```bash
# Backend (sert aussi le frontend buildé sur :8000)
cd backend && uv run uvicorn app.main:app --reload --port 8000

# Frontend hot-reload (:4200, relaie /api et /ws vers :8000)
cd frontend && npm ci && npm run start -- --port 4200

# Bot Discord
cd bot && uv run python main.py
```

- Le backend lit le `.env` de la racine : avec de vraies clés, il lance la file de
  téléchargement et la veille des séries. Pour un simple contrôle, suivre le skill
  `verify`, qui l'isole.
- Sous WSL, ne pas utiliser le `npm` Windows. Installer Node 22.22.3 ou une version
  compatible plus récente dans WSL.

## Pièges

- **Portainer n'écrit pas de `.env`** : les variables passent par substitution
  `${VAR}`. Ne pas utiliser `env_file:` dans `docker-compose.yml`.
- **Selenium ne supporte pas la parallélisation** : sérialiser les sessions Chrome
  avec `_dl_protect_sem = asyncio.Semaphore(1)`, et wrapper ses appels (bloquants)
  dans `run_in_executor`.
- **Authentification** : `API_TOKEN` est obligatoire et identique pour le backend et
  le bot. L'interface l'échange contre un cookie HTTP-only ; les clients d'API et le
  bot envoient `Authorization: Bearer <API_TOKEN>`.
- **Modèles ORM** : tout changement de `backend/app/models/orm.py` demande une
  migration Alembic relue à la main (skill `db-migrate`).

## Conventions de code

### Python (backend + bot)
- `ruff format` et `ruff check`, dépendances dev du backend : `cd backend && uv run ruff check`
- **Type hints** obligatoires sur toutes les fonctions publiques
- Async partout dans le backend - pas de `requests` ni d'appels bloquants dans les coroutines
- Exceptions custom dans `app/core/exceptions.py` - pas de `assert False` ni de `print()`

### TypeScript (frontend)
- **Standalone components** uniquement - pas de NgModule
- **Tailwind CSS v4** avec le plugin PostCSS `@tailwindcss/postcss`
- `signal()` / `computed()` pour l'état local, `linkedSignal()` pour l'état dérivé mais modifiable
- `resource` ou RxJS selon le pattern déjà présent dans la feature
- `takeUntilDestroyed()` pour les subscriptions dans le constructeur - remplace `OnDestroy + Subscription`
- `inject()` à la place de l'injection par constructeur
- `ApiService` pour tous les appels HTTP - pas de `HttpClient` en direct dans les composants
- `WsService` pour toutes les connexions WebSocket

## Carte du code

- `backend/app/main.py` : factory FastAPI, lifespan (file, veille), service du frontend buildé
- `backend/app/core/queue.py`, `events.py` : file de téléchargement, bus d'événements WebSocket
- `backend/app/scrapers/` : `base.py` (contrat + registre), `wawacity.py` (seule source actuelle)
- `backend/app/services/` : `download_service.py` (debrid, progression), `notification_service.py` (veille séries, Discord)
- `backend/app/models/` : `orm.py`, `schemas.py` (Pydantic), `domain.py` (enums partagés)
- `frontend/src/app/core/` : `models/`, `services/` (API, WebSocket, états partagés)
- `frontend/src/app/features/<feature>/` : une page par dossier (composant + routes)
- `bot/client.py` : client HTTP vers le backend
