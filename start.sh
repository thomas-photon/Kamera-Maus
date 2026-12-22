#!/usr/bin/env bash
# ==============================================================================
# Startskript für Kamera-Maus (Linux)
#
# - prüft, ob die virtuelle Umgebung (.venv) existiert (sonst anlegen)
# - installiert bei Bedarf die Abhängigkeiten (pip install -e .)
# - startet das Programm (src/main.py)
#
# Optionen:
#   --reinstall   Abhängigkeiten neu installieren, auch wenn schon vorhanden
# ==============================================================================

set -euo pipefail

cd "$(dirname "$0")"

VENV_DIR=".venv"
VENV_PY="$VENV_DIR/bin/python"
DEPS_MARKER="$VENV_DIR/.deps_installed"
REINSTALL=false

for arg in "$@"; do
    case "$arg" in
        --reinstall) REINSTALL=true ;;
        *)
            echo "Unbekannte Option: $arg" >&2
            echo "Verwendung: $0 [--reinstall]" >&2
            exit 1
            ;;
    esac
done

# Python-Befehl bestimmen
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" >/dev/null 2>&1; then
        PYTHON="$cmd"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "Fehler: Kein Python gefunden. Bitte Python 3 installieren." >&2
    exit 1
fi

# Virtuelle Umgebung anlegen, falls nicht vorhanden (oder defekt)
if [ ! -x "$VENV_PY" ]; then
    echo "Virtual Environment nicht gefunden -> lege '$VENV_DIR' an ..."
    if ! "$PYTHON" -m venv "$VENV_DIR"; then
        echo "Fehler: venv konnte nicht erstellt werden." >&2
        echo "Unter Debian/Ubuntu hilft dazu: sudo apt install python3-venv" >&2
        exit 1
    fi
    echo "Virtual Environment erstellt."
fi

# Abhängigkeiten installieren, falls noch nicht geschehen (oder per --reinstall erzwungen)
if [ "$REINSTALL" = true ] || [ ! -f "$DEPS_MARKER" ]; then
    echo "Installiere Abhängigkeiten ..."
    "$VENV_PY" -m pip install --upgrade pip || true
    if ! "$VENV_PY" -m pip install -e .; then
        echo "Fehler: Abhängigkeiten konnten nicht installiert werden." >&2
        exit 1
    fi
    touch "$DEPS_MARKER"
    echo "Abhängigkeiten installiert."
fi

# Programm starten (exec: Signale wie STRG+C gehen direkt an main.py)
exec "$VENV_PY" src/main.py
