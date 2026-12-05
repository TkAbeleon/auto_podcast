#!/usr/bin/env bash
# Démarre Auto Podcast : backend FastAPI + frontend (servi sous /app).
# Usage : ./start.sh [--no-install] [--no-venv] [--open] [--help]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"
HOST="${AUTO_PODCAST_HOST:-127.0.0.1}"
PORT="${AUTO_PODCAST_PORT:-8765}"
INSTALL=1; USE_VENV=1; OPEN=0

for arg in "$@"; do
  case "$arg" in
    --no-install) INSTALL=0 ;;
    --no-venv) USE_VENV=0 ;;
    --open) OPEN=1 ;;
    -h|--help)
      sed -n '2,3p' "$0"
      echo "  --no-install  ne pas installer les dépendances"
      echo "  --no-venv     utiliser le Python courant (pas de .venv)"
      echo "  --open        ouvrir le navigateur après le démarrage"
      echo "Variables : AUTO_PODCAST_HOST (défaut 127.0.0.1), AUTO_PODCAST_PORT (défaut 8765)"
      exit 0 ;;
    *) echo "Option inconnue : $arg (voir --help)" >&2; exit 2 ;;
  esac
done

PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null || { echo "Python 3.11+ introuvable (installez python3)." >&2; exit 1; }
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
  || { echo "Python 3.11 ou supérieur est requis." >&2; exit 1; }

if [ "$USE_VENV" = 1 ]; then
  [ -d "$VENV" ] || { echo "Création de l'environnement virtuel .venv…"; "$PYTHON" -m venv "$VENV"; }
  PYTHON="$VENV/bin/python"
fi

if [ "$INSTALL" = 1 ]; then
  STAMP="$ROOT/.venv/.requirements.sha256"
  CURRENT="$(sha256sum "$ROOT/requirements.txt" | cut -d' ' -f1)"
  if [ "$USE_VENV" = 0 ] || [ ! -f "$STAMP" ] || [ "$(cat "$STAMP")" != "$CURRENT" ]; then
    echo "Installation des dépendances (requirements.txt)…"
    "$PYTHON" -m pip install -r "$ROOT/requirements.txt"
    [ "$USE_VENV" = 1 ] && echo "$CURRENT" > "$STAMP"
  fi
fi

URL="http://$HOST:$PORT"
echo "Backend : $URL/api/v1   |   Interface : $URL/app/   |   Docs : $URL/api/v1/docs"
echo "Ctrl+C pour arrêter."

if [ "$OPEN" = 1 ]; then
  ( sleep 2; { xdg-open "$URL/app/" || open "$URL/app/"; } >/dev/null 2>&1 || true ) &
fi

cd "$ROOT/backend"
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
exec "$PYTHON" -m autopodcast
