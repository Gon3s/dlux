# Déploiement

Variables d'environnement : tableau complet dans le [README](../README.md#-all-environment-variables).

## Docker Compose

Les images sont buildées automatiquement par GitHub Actions et poussées sur
`ghcr.io` à chaque push sur `main`. Un tag Git `vX.Y.Z` publie aussi les images
immuables `X.Y.Z`. Le `docker-compose.yml` référence ces images - pas de `build:`
local.

### Publier une release

Les versions du backend, du bot et du frontend doivent correspondre au tag. Deux
façons de publier, au choix :

- **Pousser le tag** `vX.Y.Z` : une fois les images construites, GitHub Actions
  crée la release avec des notes générées.
- **Publier la release à la main** sur GitHub, ce qui crée le tag : GitHub Actions
  construit les images et laisse la release telle quelle (titre et notes
  conservés).

Les PR Dependabot mineures et patch (uv, npm) sont fusionnées automatiquement une
fois la CI verte. Faite avec le `GITHUB_TOKEN`, cette fusion ne déclenche aucun
workflow sur `main` : la mise à jour n'arrive dans les images qu'au prochain push
manuel ou tag `v*`.

### Déploiement via Portainer (méthode utilisée en prod)

Portainer → Stacks → Add stack → Repository → `docker-compose.yml`

Variables à configurer dans l'UI Portainer (section "Environment variables") :

```
DISCORD_TOKEN=...
DISCORD_GUILD=...
DLUX_VERSION=2.3.2 # tag de release sans le préfixe v
API_TOKEN=... # secret long et aléatoire, partagé par le backend et le bot
DEBRID_PROVIDER=alldebrid
ALLDEBRID_API_KEY=...
DOWNLOAD_PATH=/data/media
WAWACITY_URL=https://www.wawacity.city/
MAX_CONCURRENT_DOWNLOADS=2
# Optionnel :
DISCORD_CHANNEL_ID=...
BOT_NOTIFY_URL=http://bot:8766/notify
APP_PUBLIC_URL=http://<serveur>:8765
```

**Important** : Portainer n'écrit pas de `.env` sur disque - les variables sont injectées via substitution `${VAR}` dans le compose. Ne pas utiliser `env_file:` dans le compose pour Portainer.

Mise à jour après une release :
1. Attendre que GitHub Actions publie les images taguées (~10 min).
2. Remplacer `DLUX_VERSION` par le nouveau numéro sans préfixe `v`.
3. Portainer → Stack → **"Pull and redeploy"**.

Rollback : remettre `DLUX_VERSION` au numéro de release précédent, puis refaire
**"Pull and redeploy"**.

### Déploiement direct sur le serveur

```bash
cp .env.example .env  # remplir les variables
docker compose up -d
```

### Première migration (si DB existante à migrer)

```bash
# Copier l'ancienne DB dans le volume Docker
docker volume create dlux_backend_db
docker run --rm \
  -v dlux_backend_db:/app/data \
  -v "$(pwd)/backend":/src \
  alpine cp /src/dl_bot.db /app/data/dl_bot.db

# Appliquer les migrations après démarrage
docker compose exec backend uv run alembic upgrade head
```

Ports : **`:8765`** (externe) → `:8000` (interne container).
Volumes : `media` → `/data/media`, `backend_db` → `/app/data/dl_bot.db`.

## systemd (alternative)

```bash
# Première installation (build Angular + migrations + services)
bash deploy/install.sh

# Redémarrer après une mise à jour du backend
sudo systemctl restart dl_backend.service discord_bot.service

# Redémarrer après une mise à jour du frontend
cd frontend && npx ng build --configuration production
sudo systemctl restart dl_backend.service
```

> L'interface web est accessible sur **`http://<serveur>:8765`** - servie directement par FastAPI.
