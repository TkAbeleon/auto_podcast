#!/usr/bin/env bash
# Démarre Auto Podcast (backend FastAPI + interface sous /app).
# Suppose que l'environnement virtuel est DÉJÀ ACTIVÉ.
# (Pour créer/activer le venv automatiquement : ./start-with-venv.sh)
# Usage : ./start.sh [--install] [--open] [--help]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REQUIREMENTS_FILE="${REQUIREMENTS_FILE:-$ROOT/requirements.txt}"
HOST="${AUTO_PODCAST_HOST:-127.0.0.1}"
PORT="${AUTO_PODCAST_PORT:-8765}"
INSTALL=0; OPEN=0

for arg in "$@"; do
  case "$arg" in
    --install) INSTALL=1 ;;
    --open) OPEN=1 ;;
    -h|--help)
      sed -n '2,5p' "$0"
      echo "  --install  installer requirements.txt dans le venv actif avant de lancer"
      echo "  --open     ouvrir le navigateur après le démarrage"
      echo "Variables : AUTO_PODCAST_HOST (défaut 127.0.0.1), AUTO_PODCAST_PORT (défaut 8765)"
      exit 0 ;;
    *) echo "Option inconnue : $arg (voir --help)" >&2; exit 2 ;;
  esac
done

if [ -z "${VIRTUAL_ENV:-}" ] && [ -z "${CONDA_PREFIX:-}" ]; then
  echo "Aucun environnement virtuel actif." >&2
  echo "Activez-le (source .venv/bin/activate) ou utilisez ./start-with-venv.sh" >&2
  exit 1
fi

PYTHON="${PYTHON:-python}"
command -v "$PYTHON" >/dev/null || PYTHON=python3
command -v "$PYTHON" >/dev/null || { echo "Python introuvable dans l'environnement actif." >&2; exit 1; }
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
  || { echo "Python 3.11 ou supérieur est requis." >&2; exit 1; }

if [ "$INSTALL" = 1 ]; then
  echo "Installation des dépendances ($(basename "$REQUIREMENTS_FILE"))…"
  "$PYTHON" -m pip install -r "$REQUIREMENTS_FILE"
fi

"$PYTHON" -c 'import fastapi, uvicorn, soundfile, numpy' 2>/dev/null \
  || { echo "Dépendances manquantes dans l'environnement actif. Relancez avec : ./start.sh --install" >&2; exit 1; }

URL="http://$HOST:$PORT"
echo "Backend : $URL/api/v1   |   Interface : $URL/app/   |   Docs : $URL/api/v1/docs"
echo "Ctrl+C pour arrêter."

if [ "$OPEN" = 1 ]; then
  ( sleep 2; { xdg-open "$URL/app/" || open "$URL/app/"; } >/dev/null 2>&1 || true ) &
fi

cd "$ROOT/backend"
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" -m autopodcast
