#!/usr/bin/env bash
# Contrôle les prérequis du skill verify, sans rien installer.
# Code de sortie 1 si un prérequis manque.
cd "$(dirname "$0")/.." || exit 1
manque=0

controle() { # libellé, correction, commande...
  local libelle=$1 correction=$2
  shift 2
  if "$@" >/dev/null 2>&1; then
    echo "OK      $libelle"
  else
    echo "MANQUE  $libelle -> $correction"
    manque=1
  fi
}

# Versions acceptées par Angular 22 (engines de @angular/cli).
node_compatible() {
  node -e 'const [a, b, c] = process.versions.node.split(".").map(Number);
    process.exit(a >= 26 || (a === 24 && b >= 15) ||
      (a === 22 && (b > 22 || (b === 22 && c >= 3))) ? 0 : 1)'
}
npm_natif() { command -v npm && [[ $(command -v npm) != /mnt/* ]]; }
navigateur() {
  command -v google-chrome || command -v chromium || command -v chromium-browser
}
port_libre() { ! (exec 3<>/dev/tcp/127.0.0.1/8010); }

controle "uv" "installer uv" command -v uv
controle "python3" "installer python3" command -v python3
controle "Node compatible" "Node 22.22.3+, 24.15+ ou 26+" node_compatible
controle "npm (hors Windows)" "installer Node dans Linux ou WSL" npm_natif
controle "Chrome ou Chromium" "installer google-chrome ou chromium" navigateur
controle "dépendances backend" "cd backend && uv sync --all-groups" \
  test -x backend/.venv/bin/ruff -a -x backend/.venv/bin/pytest
controle "dépendances frontend" "cd frontend && npm ci" \
  test -x frontend/node_modules/.bin/ng
controle "port 8010 libre" "un processus l'utilise déjà" port_libre

exit $manque
