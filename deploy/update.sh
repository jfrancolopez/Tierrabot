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
production=false
if [[ $(pwd -P) == /opt/tierrabot ]]; then
  production=true
  [[ $EUID == 0 && $repo == ghcr.io/jfrancolopez/tierrabot ]] || exit 1
  [[ $(realpath -e .env) == /srv/tierrabot/config/server.env ]] || exit 1
  export DOCKER_HOST=unix:///var/run/docker.sock
  unset DOCKER_CONTEXT TIERRA_IMAGE
  case ${1:-} in
    pinned) [[ $# == 4 && $2 =~ ^[0-9a-f]{40}$ && $3 =~ ^sha256:[0-9a-f]{64}$ && $4 =~ ^sha256:[0-9a-f]{64}$ ]] || exit 1;;
    rollback) [[ $# == 1 ]] || exit 1;;
    *) echo "Use pinned FULL_COMMIT sha256:MANIFEST sha256:CONFIG or rollback" >&2; exit 1;;
  esac
elif [[ ${1:-} == pinned ]]; then
  exit 1
fi
config=$(docker compose config --format json)
port=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["server"]["ports"][0]["published"])' <<<"$config")
data=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["server"]["volumes"][0]["source"])' <<<"$config")
if [[ $data == /srv/tierrabot/data ]] && ! $production; then exit 1; fi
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
  if $production; then
    [[ $(docker inspect -f '{{.Config.Image}}' "$running") == "$1" ]] || return 1
    local want=$revision
    if [[ $1 != "$candidate" ]]; then want=${installed[0]}; fi
    curl --noproxy '*' -fsS --max-time 3 "http://127.0.0.1:$port/health" |
      python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)["version"] != sys.argv[1])' "$want" || return 1
  fi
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
if $production; then
  stage=installed-release
  [[ $mode == simulation && $data == /srv/tierrabot/data && $port == 8000 ]] || exit 1
  record=/srv/tierrabot/config/release
  envfile=/srv/tierrabot/config/server.env
  mapfile -t installed < "$record"
  [[ ${#installed[@]} == 3 && ${installed[1]} =~ ^[0-9a-f]{64}$ ]] || exit 1
  python3 deploy/postcheck.py "${installed[0]}"
  running=$(docker inspect -f '{{.Config.Image}}' "$cid")
  [[ $running == "$repo"@sha256:* ]] || exit 1
  python3 deploy/verify_image.py "${installed[0]}" "${running#*@}" --recorded-id "${installed[2]}"
  grep -qxF "TIERRA_IMAGE=$running" "$envfile"
  grep -qxF "VERSION=${installed[0]}" "$envfile"
  if [[ $1 == rollback ]]; then
    (cd backups && sha256sum previous.release previous.digest previous.db | cmp - previous.sha256)
    candidate=$(cat backups/previous.digest)
    revision=$(head -1 backups/previous.release)
    [[ $candidate == "$repo"@sha256:* && $candidate != "$running" ]] || exit 1
    python3 deploy/verify_image.py "$revision" "${candidate#*@}" --recorded-id "$(tail -1 backups/previous.release)"
    [[ $(docker image inspect -f '{{.Id}}' "$candidate") == "$(tail -1 backups/previous.release)" ]] || exit 1
  else
    revision=$2
    candidate=$repo@$3
  fi
fi
if [[ ${1:-} != rollback ]]; then
  stage=pull
  if $production; then
    next=$candidate
    docker pull --platform linux/amd64 "$next"
    verified=$(python3 deploy/verify_image.py "$revision" "$3" --config "$4")
  else
    if [[ ${1:-} != offline ]]; then docker pull "$repo:main"; fi
    stage=candidate-repository-digest
    next=$(digest "$repo:main")
  fi
  stage=running-image
  current=$(docker inspect -f '{{.Image}}' "$cid")
  target=$(docker image inspect -f '{{.Id}}' "$next")
  if $production; then [[ $target == "$verified" ]] || exit 1; fi
  [[ $current =~ ^sha256:[0-9a-f]{64}$ && $target =~ ^sha256:[0-9a-f]{64}$ ]] || exit 1
  [[ $target != "$current" ]] || exit 0
  stage=previous-repository-digest
  running_ref=$(docker inspect -f '{{.Config.Image}}' "$cid")
  if ! previous=$(digest "$running_ref") || [[ $(docker image inspect -f '{{.Id}}' "$previous") != "$current" ]]; then
    previous=$(digest "$current")
  fi
  [[ $(docker image inspect -f '{{.Id}}' "$previous") == "$current" ]] || exit 1
  if $production; then
    [[ $current == "${installed[2]}" ]] || exit 1
    previous=$running
  fi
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
  if $production; then
    cp "$record" backups/previous.release
    (cd backups && sha256sum previous.release previous.digest previous.db > previous.sha256)
  fi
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
if $production; then
  stage=record-release
  [[ $(health) == simulation ]] || exit 1
  new_id=$(docker image inspect -f '{{.Id}}' "$candidate")
  [[ $new_id =~ ^sha256:[0-9a-f]{64}$ ]] || exit 1
  sed -i -e "s|^TIERRA_IMAGE=.*|TIERRA_IMAGE=$candidate|" -e "s|^VERSION=.*|VERSION=$revision|" "$envfile"
  printf '%s\n' "$revision" "${installed[1]}" "$new_id" > "$record.next"
  mv "$record.next" "$record"
fi
rm "$data/maintenance"
if $production; then python3 deploy/postcheck.py "$revision"; fi
