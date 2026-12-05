#!/usr/bin/env bash
# Démarre Auto Podcast SANS venv actif : crée .venv si besoin, l'ACTIVE,
# installe les dépendances si requirements.txt a changé, puis lance ./start.sh.
# Usage : ./start-with-venv.sh [--no-install] [--open] [--help]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="${VENV_DIR:-$ROOT/.venv}"
REQUIREMENTS_FILE="${REQUIREMENTS_FILE:-$ROOT/requirements.txt}"
INSTALL=1; PASSTHROUGH=()

for arg in "$@"; do
  case "$arg" in
    --no-install) INSTALL=0 ;;
    --open) PASSTHROUGH+=("$arg") ;;
    -h|--help)
      sed -n '2,4p' "$0"
      echo "  --no-install  ne pas installer les dépendances"
      echo "  --open        ouvrir le navigateur après le démarrage"
      exit 0 ;;
    *) echo "Option inconnue : $arg (voir --help)" >&2; exit 2 ;;
  esac
done

PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null || { echo "Python 3.11+ introuvable (installez python3)." >&2; exit 1; }
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
  || { echo "Python 3.11 ou supérieur est requis." >&2; exit 1; }

if [ ! -f "$VENV/bin/activate" ]; then
  echo "Création de l'environnement virtuel ($VENV)…"
  "$PYTHON" -m venv "$VENV"
fi

# shellcheck disable=SC1091
source "$VENV/bin/activate"
echo "Environnement virtuel activé : $VIRTUAL_ENV"

if [ "$INSTALL" = 1 ]; then
  STAMP="$VENV/.requirements.sha256"
  CURRENT="$(sha256sum "$REQUIREMENTS_FILE" | cut -d' ' -f1)"
  if [ ! -f "$STAMP" ] || [ "$(cat "$STAMP")" != "$CURRENT" ]; then
    echo "Installation des dépendances ($(basename "$REQUIREMENTS_FILE"))…"
    python -m pip install -r "$REQUIREMENTS_FILE"
    echo "$CURRENT" > "$STAMP"
  fi
fi

exec "$ROOT/start.sh" ${PASSTHROUGH[@]+"${PASSTHROUGH[@]}"}
