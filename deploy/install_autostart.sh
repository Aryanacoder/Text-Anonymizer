#!/usr/bin/env bash
# Start the app at boot as a systemd user service:   deploy/install_autostart.sh
set -eu
APP=$(cd "$(dirname "$0")/.." && pwd)
PORT=${TEXTANON_PORT:-8092}
mkdir -p "$HOME/.config/systemd/user" "$APP/logs"
chmod +x "$APP/deploy/"*.sh
sed "s|@APP@|$APP|g" "$APP/deploy/textanon.service" > "$HOME/.config/systemd/user/textanon.service"
systemctl --user daemon-reload
systemctl --user enable textanon.service >/dev/null
pkill -f "textanon[.]server:app .*--port ${PORT}( |$)" 2>/dev/null || true   # one started by hand
sleep 1
systemctl --user restart textanon.service
[ "$(loginctl show-user "$USER" -p Linger --value 2>/dev/null)" = yes ] \
  || echo "note: run 'sudo loginctl enable-linger $USER' so it starts without a login"
systemctl --user --no-pager status textanon.service | head -5
