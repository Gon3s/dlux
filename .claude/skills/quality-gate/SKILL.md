---
name: quality-gate
description: Lance le garde-fou qualité local avant un commit/PR sur DLux — format + lint Python (ruff) sur backend et bot, puis build et tests Angular du frontend. À utiliser avant de committer, d'ouvrir une PR, ou quand l'utilisateur demande de "vérifier que ça build / ça passe".
---

# quality-gate

Reproduit localement ce que la CI (`.github/workflows/ci.yml`) vérifiera, pour
attraper les régressions avant le push.

## Étapes

1. **Backend — format + lint**
   ```bash
   cd backend
   uv run ruff format
   uv run ruff check
   ```
   Config : `line-length = 88`, règles `E, F, I, UP`, `alembic/` exclu.

2. **Bot — lint** (`ruff` n'est installé que dans l'environnement du backend)
   ```bash
   cd backend
   uv run ruff check --config pyproject.toml ../bot
   ```
   La CI ne contrôle pas le bot, qui a des erreurs anciennes : seules celles des
   lignes modifiées bloquent, signaler le nombre des autres.

3. **Frontend — build + tests**
   ```bash
   cd frontend
   npm run build
   npm test -- --watch=false
   ```
   > WSL : ne pas utiliser le `npm` Windows.

## Critère de succès

`ruff check` sans erreur sur le backend, `ng build` et `ng test` terminés sans erreur. Si `ruff format` a
modifié des fichiers, les signaler (ils font partie du diff à committer).

Si une étape échoue, s'arrêter, rapporter l'erreur exacte, ne pas committer.
