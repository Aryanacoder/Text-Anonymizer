# Sourced by serve.sh and batch.sh: where the app is, and its settings.
#
# Settings are TEXTANON_* variables (see README). They come from the environment, or from the
# first env file found: $TEXTANON_ENV_FILE, then <app>/.env.
# Building your own version? Put your own mapping here, e.g. reuse the model your other apps use:
#   export TEXTANON_LLM_URL=${TEXTANON_LLM_URL:-$MY_APP_LLM_URL}
APP=${TEXTANON_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
for _f in "${TEXTANON_ENV_FILE:-}" "$APP/.env"; do
  if [ -n "$_f" ] && [ -f "$_f" ]; then set -a; . "$_f"; set +a; break; fi
done
export TEXTANON_JOBS=${TEXTANON_JOBS:-$APP/jobs}
export PYTHONUNBUFFERED=1
PY=${TEXTANON_PYTHON:-$APP/.venv/bin/python}
[ -x "$PY" ] || PY=$(command -v python3)
mkdir -p "$APP/logs" "$TEXTANON_JOBS"
