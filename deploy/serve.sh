#!/usr/bin/env bash
# Run the review app + HTTP API in the foreground (systemd's ExecStart, or by hand).
# It listens on 127.0.0.1 by default. The app has no user accounts: before other people use
# it, put a reverse proxy with sign-in and HTTPS in front (Caddy, nginx, Traefik, ...), and
# set TEXTANON_API_TOKEN for the one-call API.
set -eu
. "$(dirname "$0")/env.sh"
cd "$APP"
exec "$PY" -m uvicorn textanon.server:app --host "${TEXTANON_HOST:-127.0.0.1}" --port "${TEXTANON_PORT:-8092}"
