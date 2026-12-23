#!/usr/bin/env bash
# Запуск консольной версии MultiPass by Critica (Linux)
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/src/multipass_cli.py" "$@"
