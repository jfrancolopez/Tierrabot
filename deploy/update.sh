#!/usr/bin/env bash
# Opt-in, host only. Never mount the Docker socket into the server.
set -euo pipefail
umask 077
exec 9>data/update.lock
flock -n 9 || exit 0
repo=ghcr.io/jfrancolopez/tierrabot
health() {
  curl -fsS --max-time 3 http://127.0.0.1:8000/health |
    python3 -c 'import json,sys
h=json.load(sys.stdin)
if h.get("v")!=1 or h.get("maintenance") is not True or h.get("idle") is not True or h.get("mode") not in ("simulation","bench"):
    sys.exit(1)
print(h["mode"])'
}
digest() {
  docker image inspect -f '{{range .RepoDigests}}{{println .}}{{end}}' "$1" |
    grep -E "^$repo@sha256:[0-9a-f]{64}$" | head -1
}
start() {
  TIERRA_IMAGE="$1" docker compose up -d --no-build --pull never --wait --wait-timeout 60 &&
    [[ "$(health)" == "$mode" ]]
}
restore() {
  local prior
  prior=$(cat data/previous.digest)
  [[ "$prior" =~ ^ghcr\.io/jfrancolopez/tierrabot@sha256:[0-9a-f]{64}$ ]] || exit 1
  docker image inspect "$prior" >/dev/null
  docker compose down
  if [[ -f data/previous.db ]]; then
    cp data/previous.db data/simulation.db
    rm -f data/simulation.db-{journal,wal,shm}
  fi
  start "$prior"
}
[[ ! -e data/maintenance ]] || exit 1
if [[ ${1:-} != rollback ]]; then
  docker pull "$repo:main"
  next=$(digest "$repo:main")
  current=$(docker inspect -f '{{.Image}}' "$(docker compose ps -q server)")
  [[ $(docker image inspect -f '{{.Id}}' "$next") != "$current" ]] || exit 0
  previous=$(digest "$current")
fi
touch data/maintenance
if ! mode=$(health); then
  rm data/maintenance
  exit 0
fi
if [[ ${1:-} == rollback ]]; then
  restore
else
  rm -f data/previous.db
  if [[ -f data/simulation.db ]]; then
    sqlite3 data/simulation.db ".backup data/previous.db"
    [[ $(sqlite3 data/previous.db 'pragma integrity_check;') == ok ]]
  fi
  printf '%s\n' "$previous" > data/previous.digest
  if ! start "$next"; then
    restore
    rm data/maintenance
    exit 1
  fi
fi
rm data/maintenance
