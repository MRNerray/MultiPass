#!/usr/bin/env bash
# Запуск MultiPass by Critica (Linux) из исходников
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/src/multipass.py" "$@"
