#!/usr/bin/env bash
# Opt-in, host only. Never mount the Docker socket into the server.
set -euo pipefail
umask 077
mkdir -p backups
exec 9>backups/update.lock
flock -n 9 || exit 0
repo=${TIERRA_REPO:-ghcr.io/jfrancolopez/tierrabot}
config=$(docker compose config --format json)
port=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["server"]["ports"][0]["published"])' <<<"$config")
data=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["server"]["volumes"][0]["source"])' <<<"$config")
[[ -d "$data" && ! -L "$data" ]] || exit 1
health() {
  curl --noproxy '*' -fsS --max-time 3 "http://127.0.0.1:$port/health" |
    python3 -c 'import json,sys
h=json.load(sys.stdin)
if h.get("v")!=1 or h.get("maintenance") is not True or h.get("idle") is not True or h.get("mode") not in ("simulation","bench") or any(h.get(k) is not False for k in ("armed","moving","actuation")):
    sys.exit(1)
print(h["mode"])'
}
digest() {
  docker image inspect -f '{{range .RepoDigests}}{{println .}}{{end}}' "$1" |
    awk -v repo="$repo" 'index($0,repo "@sha256:")==1 { print; found=1; exit } END {if(!found)exit 1}'
}
start() {
  TIERRA_IMAGE="$1" docker compose up -d --no-build --pull never --wait --wait-timeout 60 &&
    [[ "$(health)" == "$mode" ]] &&
    [[ $(docker inspect -f '{{.Image}}' "$(docker compose ps -q server)") == "$(docker image inspect -f '{{.Id}}' "$1")" ]] &&
    printf '%s\n' "$1" > backups/current.digest
}
restore() {
  local prior
  prior=$(cat backups/previous.digest)
  [[ "$prior" == "$repo"@sha256:* && "${prior##*:}" =~ ^[0-9a-f]{64}$ ]] || exit 1
  docker image inspect "$prior" >/dev/null
  if [[ -f backups/previous.db ]]; then
    [[ $(sqlite3 -readonly backups/previous.db 'pragma integrity_check;') == ok ]] || exit 1
  fi
  docker compose down
  if [[ -f backups/previous.db ]]; then
    local saved
    saved=$(mktemp -d backups/pre-restore-XXXXXXXX)
    for file in "$data"/simulation.db{,-journal,-wal,-shm}; do
      if [[ -f "$file" ]]; then mv "$file" "$saved/"; fi
    done
    cp backups/previous.db "$data/simulation.db"
    if [[ $EUID == 0 ]]; then chown --reference="$data" "$data/simulation.db"; fi
  fi
  start "$prior"
}
[[ ! -e "$data/maintenance" && ! -L "$data/maintenance" ]] || exit 1
if [[ ${1:-} != rollback ]]; then
  if [[ ${1:-} != offline ]]; then docker pull "$repo:main"; fi
  next=$(digest "$repo:main")
  cid=$(docker compose ps -q server)
  [[ -n "$cid" ]] || exit 1
  current=$(docker inspect -f '{{.Image}}' "$cid")
  [[ $(docker image inspect -f '{{.Id}}' "$next") != "$current" ]] || exit 0
  previous=$(digest "$current")
fi
(set -C; : > "$data/maintenance")
if ! mode=$(health); then
  rm "$data/maintenance"
  echo "Deferred: active, unavailable or incompatible status" >&2
  exit 75
fi
if [[ ${1:-} == rollback ]]; then
  restore
else
  if [[ -f "$data/simulation.db" ]]; then
    sqlite3 -readonly "$data/simulation.db" ".backup backups/pending.db"
    [[ $(sqlite3 backups/pending.db 'pragma integrity_check;') == ok ]]
    mv backups/pending.db backups/previous.db
  else
    rm -f backups/previous.db
  fi
  printf '%s\n' "$previous" > backups/previous.digest
  if ! start "$next"; then
    restore
    rm "$data/maintenance"
    exit 1
  fi
fi
rm "$data/maintenance"
