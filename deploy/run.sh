#!/usr/bin/env bash
# (Re)start the app in the background. Log: <app>/logs/app.log
#
#   deploy/run.sh          restart
#   deploy/run.sh stop
#
# Once deploy/install_autostart.sh has been run, this goes through systemd (textanon.service),
# which also starts it at boot and restarts it if it crashes.
set -eu
APP=${TEXTANON_HOME:-$(cd "$(dirname "$0")/.." && pwd)}
PORT=${TEXTANON_PORT:-8092}
mkdir -p "$APP/logs"
# only the instance on this port (a second one, e.g. a demo on another port, keeps running)
mine="textanon[.]server:app .*--port ${PORT}( |$)"

if systemctl --user cat textanon.service >/dev/null 2>&1; then
  if [ "${1:-}" = stop ]; then systemctl --user stop textanon.service; echo stopped; exit 0; fi
  pkill -f "$mine" 2>/dev/null || true          # one started by hand earlier
  systemctl --user restart textanon.service
else
  pkill -f "$mine" 2>/dev/null || true
  sleep 1
  [ "${1:-}" = stop ] && { echo stopped; exit 0; }
  nohup "$APP/deploy/serve.sh" >> "$APP/logs/app.log" 2>&1 &
fi
for _ in $(seq 1 30); do
  curl -sf "http://127.0.0.1:$PORT/api/health" >/dev/null && { echo "anonymizer up on 127.0.0.1:$PORT"; exit 0; }
  sleep 1
done
echo "anonymizer did not start; see $APP/logs/app.log" >&2
exit 1
