#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

spin build
exec spin dashboard "$@" -- --listen "127.0.0.1:${SPIN_HTTP_PORT:-3002}"
