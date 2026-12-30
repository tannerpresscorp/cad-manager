#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
state="${XDG_STATE_HOME:-$HOME/.local/state}"
mkdir -p "$state/codespace-django"
exec 9>"$state/codespace-django/start.lock"
flock -n 9 || exit 0

# Only resume a gateway already provisioned by this user.
export OPENSHELL_LOCAL_TLS_DIR="$state/openshell/tls"
if command -v openshell-gateway >/dev/null && [[ -f "$OPENSHELL_LOCAL_TLS_DIR/ca.crt" ]]; then
    if ! pgrep -r R,S,D -u "$UID" -x openshell-gatew >/dev/null; then
        nohup openshell-gateway --compute-driver docker 9>&- </dev/null >>"$state/openshell/gateway.log" 2>&1 &
    fi
fi

python=python
if [[ -x .venv/bin/python ]]; then python=.venv/bin/python; fi
healthy() {
    curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:3000/ 2>/dev/null |
        grep -q '"service": "codespace-django"'
}
if healthy; then exit 0; fi
if [[ -z "${DJANGO_ENV_FILE:-}" && ( -e /workspace/.env || -L /workspace/.env ) ]]; then
    export DJANGO_ENV_FILE=/workspace/.env
fi
log="$state/codespace-django/server.log"
nohup "$python" manage.py runserver 0.0.0.0:3000 --noreload 9>&- </dev/null >>"$log" 2>&1 &
pid=$!
for attempt in {1..30}; do
    if healthy; then exit 0; fi
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
done
echo "Django unavailable. Check $log and any pending 1Password prompt." >&2
exit 1
