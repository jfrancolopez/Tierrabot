#!/usr/bin/env bash
# Opt-in, host only. Never mount the Docker socket into the server.
set -euo pipefail
umask 077
mkdir -p backups
exec 9>backups/update.lock
flock -n 9 || { echo "Deferred: updater already running" >&2; exit 75; }
stage=inventory
trap 'rc=$?; if ((rc != 0 && rc != 75)); then echo "Update failed at $stage (exit $rc); inspect maintenance state" >&2; fi' EXIT
repo=${TIERRA_REPO:-ghcr.io/jfrancolopez/tierrabot}
config=$(docker compose config --format json)
port=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["server"]["ports"][0]["published"])' <<<"$config")
data=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["server"]["volumes"][0]["source"])' <<<"$config")
[[ -d "$data" && ! -L "$data" ]] || exit 1
health() {
  curl --noproxy '*' -fsS --max-time 3 "http://127.0.0.1:$port/health" |
    python3 -c 'import json,sys
h=json.load(sys.stdin)
if h.get("v")!=1 or h.get("maintenance") is not (sys.argv[1]=="locked") or h.get("idle") is not True or h.get("mode") not in ("simulation","bench") or any(h.get(k) is not False for k in ("armed","moving","actuation")):
    sys.exit(1)
print(h["mode"])' "${1:-locked}"
}
digest() {
  docker image inspect -f '{{range .RepoDigests}}{{println .}}{{end}}' "$1" |
    awk -v repo="$repo" 'index($0,repo "@sha256:")==1 && length($0)==length(repo)+72 && $0 ~ /@sha256:[0-9a-f]+$/ && !found { print; found=1 } END {if(!found)exit 1}'
}
start() {
  local id running
  id=$(docker image inspect -f '{{.Id}}' "$1") || return 1
  [[ $id =~ ^sha256:[0-9a-f]{64}$ ]] || return 1
  TIERRA_IMAGE="$1" docker compose up -d --no-build --pull never --wait --wait-timeout 60 || return 1
  [[ "$(health)" == "$mode" ]] || return 1
  running=$(docker compose ps -q server) || return 1
  [[ -n $running && $(docker inspect -f '{{.Image}}' "$running") == "$id" ]] || return 1
  printf '%s\n' "$1" > backups/current.digest
}
restore() {
  stage=rollback
  local prior
  prior=$(cat backups/previous.digest)
  [[ "$prior" == "$repo"@sha256:* && "${prior##*:}" =~ ^[0-9a-f]{64}$ ]] || exit 1
  docker image inspect "$prior" >/dev/null
  if [[ "$mode" == simulation && ! -f backups/previous.db ]]; then exit 1; fi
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
stage=maintenance-inventory
[[ ! -e "$data/maintenance" && ! -L "$data/maintenance" ]] || exit 1
stage=running-container
cid=$(docker compose ps -q server)
[[ -n "$cid" ]] || exit 1
if ! mode=$(health unlocked); then
  echo "Deferred: busy or unavailable before image resolution" >&2
  exit 75
fi
if [[ ${1:-} != rollback ]]; then
  stage=pull
  if [[ ${1:-} != offline ]]; then docker pull "$repo:main"; fi
  stage=candidate-repository-digest
  next=$(digest "$repo:main")
  stage=running-image
  current=$(docker inspect -f '{{.Image}}' "$cid")
  target=$(docker image inspect -f '{{.Id}}' "$next")
  [[ $current =~ ^sha256:[0-9a-f]{64}$ && $target =~ ^sha256:[0-9a-f]{64}$ ]] || exit 1
  [[ $target != "$current" ]] || exit 0
  stage=previous-repository-digest
  running_ref=$(docker inspect -f '{{.Config.Image}}' "$cid")
  if ! previous=$(digest "$running_ref") || [[ $(docker image inspect -f '{{.Id}}' "$previous") != "$current" ]]; then
    previous=$(digest "$current")
  fi
  [[ $(docker image inspect -f '{{.Id}}' "$previous") == "$current" ]] || exit 1
fi
stage=maintenance-acquisition
(set -C; : > "$data/maintenance")
if [[ $(health) != "$mode" || $(docker compose ps -q server) != "$cid" ]]; then
  rm "$data/maintenance"
  echo "Deferred: active, unavailable or incompatible status" >&2
  exit 75
fi
if [[ ${1:-} == rollback ]]; then
  restore
else
  stage=backup
  if [[ "$mode" == simulation && ! -f "$data/simulation.db" ]]; then exit 1; fi
  if [[ -f "$data/simulation.db" ]]; then
    sqlite3 -readonly "$data/simulation.db" ".backup backups/pending.db"
    [[ $(sqlite3 backups/pending.db 'pragma integrity_check;') == ok ]]
    mv backups/pending.db backups/previous.db
  else
    rm -f backups/previous.db
  fi
  printf '%s\n' "$previous" > backups/previous.digest
  stage=final-idle-check
  [[ $(health) == "$mode" && $(docker compose ps -q server) == "$cid" ]] || exit 75
  stage=start-candidate
  if ! start "$next"; then
    echo "Candidate failed validation; restoring previous release" >&2
    restore
    stage=candidate-rolled-back
    rm "$data/maintenance"
    exit 1
  fi
fi
rm "$data/maintenance"
