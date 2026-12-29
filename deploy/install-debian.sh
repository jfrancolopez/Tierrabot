#!/bin/bash
# First install only. Invoke through release.sh with a reviewed commit and tar SHA.
set -euo pipefail
umask 077
snapshot=${1:-}
archive_sha=${2:-}
method=${3:-source}
rev=$snapshot
app=/opt/tierrabot
state=/srv/tierrabot
fail() { echo "Stopped: $*" >&2; exit 1; }
if [[ $snapshot != preflight ]]; then
    [[ $snapshot =~ ^[0-9a-f]{40}$ && $archive_sha =~ ^[0-9a-f]{64}$ ]] || fail "expected full commit and archive SHA256"
    [[ $method == source || $method == pinned ]] || fail "unknown installation method"
fi
[[ $EUID == 0 && $(hostname -s) == tierrabot && $(dpkg --print-architecture) == amd64 ]] ||
    fail "expected administrator on tierrabot amd64"
grep -qx 'VERSION_CODENAME=trixie' /etc/os-release || fail "expected Debian 13"
cd /
export DOCKER_HOST=unix:///var/run/docker.sock
unset DOCKER_CONTEXT
if [[ $snapshot != preflight ]]; then
    exec 9>/run/tierrabot-install.lock
    flock -n 9 || fail "installation already running"
fi
docker version --format 'Engine {{.Server.Version}}'
docker compose version
docker buildx version
systemctl is-enabled --quiet docker || fail "check Docker boot policy"
available() {
    local listeners existing
    listeners=$(ss -H -ltn '( sport = :8000 or sport = :18000 )')
    [[ -z $listeners ]] || fail "production or preview port occupied"
    existing=$(docker ps -aq)
    [[ -z $existing ]] || fail "containers exist on dedicated VM; preserve and review"
    for db in passwd group; do
        if getent "$db" tierra-server >/dev/null; then
            fail "review existing service $db entry"
        else
            [[ $? == 2 ]] || fail "cannot check service $db entry"
        fi
    done
}
available
for unit in tierra-update.service tierra-update.timer; do
    if systemctl is-active --quiet "$unit" || systemctl is-enabled --quiet "$unit"; then fail "disable updater before installation"; fi
done
empty_site() {
  local d entries
  for d in "$app" "$state" "$state"/{data,backups,config,secrets}; do
    [[ -d $d && $(realpath -e "$d") == "$d" ]] || fail "check directory $d"
    if [[ $d != "$state" ]]; then
        entries=$(find "$d" -mindepth 1 -maxdepth 1 -printf x -quit)
        [[ -z $entries ]] || fail "$d is not empty; preserve and review"
    fi
  done
}
empty_site

if [[ $snapshot == preflight ]]; then
    docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
    ss -lntup
    df -h /opt /srv
    echo "Read-only inventory complete. Review listeners, storage and firewall separately."
    exit 0
fi

# Build and test in a private directory before taking ownership of the empty site.
stage=$(mktemp -d /opt/.tierra-build-XXXXXXXX)
echo "Staging in $stage"
cat > "$stage.tar"
echo "$archive_sha  $stage.tar" | sha256sum --check -
[[ $(git get-tar-commit-id < "$stage.tar") == "$snapshot" ]] || fail "archive revision mismatch"
(umask 022; tar --no-same-owner -xf "$stage.tar" -C "$stage")
cd "$stage"
if [[ $method == pinned ]]; then
    read -r rev digest expected < deploy/m27.pin
    [[ $rev =~ ^[0-9a-f]{40}$ && $digest =~ ^sha256:[0-9a-f]{64}$ && $expected =~ ^sha256:[0-9a-f]{64}$ ]] || fail "invalid release pin"
    image=ghcr.io/jfrancolopez/tierrabot@$digest
    docker pull --platform linux/amd64 "$image"
    verified=$(python3 deploy/verify_image.py "$rev" "$digest" --config "$expected")
    echo "Verified manifest $digest, configuration $expected, local ID $verified"
else
    image=tierrabot-prod:$rev
    tags=$(docker image ls -q "$image")
    [[ -z $tags ]] || fail "image tag already present; review existing release"
fi
docker build --target tests -t "tierrabot-prod-tests:$snapshot" .
docker run --rm --network none --shm-size=512m "tierrabot-prod-tests:$snapshot"
if [[ $method == source ]]; then
    docker build --target server --build-arg VERSION="$rev" -t "$image" .
fi
image_id=$(docker image inspect --format '{{.Id}}' "$image")
[[ $image_id =~ ^sha256:[0-9a-f]{64}$ ]] || fail "invalid local image ID"
[[ $method == source || $image_id == "$verified" ]] || fail "local image changed during tests"

available
empty_site
useradd --system --user-group --no-create-home --shell /usr/sbin/nologin tierra-server
uid=$(id -u tierra-server)
gid=$(id -g tierra-server)
[[ $uid -gt 0 && $gid -gt 0 ]] || fail "invalid service identity"
chown root:root "$app" "$state" "$state"/{backups,config,secrets}
chmod 755 "$app"
chmod 711 "$state"
chmod 700 "$state"/{backups,config,secrets,data}
empty_site
chown tierra-server:tierra-server "$state/data"
runuser -u tierra-server -- test -w "$state/data"
cd "$app"
# Recheck after removing write access. Never merge with an existing checkout.
[[ -z $(find . -mindepth 1 -maxdepth 1 -printf x -quit) ]] || fail "site changed"
(umask 022; tar --no-same-owner --keep-old-files -xf "$stage.tar")
ln -s "$state/backups" backups
set -C
cat > "$state/config/server.env" <<EOF
COMPOSE_PROJECT_NAME=tierrabot-prod
TIERRA_IMAGE=$image
VERSION=$rev
MODE=simulation
HOST_PORT=8000
ORIGIN=http://127.0.0.1:8000
TIERRA_UID=$uid
TIERRA_GID=$gid
DATA_DIR=$state/data
EOF
ln -s "$state/config/server.env" .env
printf '%s\n' "$rev" "$archive_sha" "$image_id" > "$state/config/release"
set +C
docker compose config --format json | python3 deploy/validate_compose.py "$uid:$gid" "$image"
verify() {
    curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8000/health |
        python3 -c '
import json,sys
h=json.load(sys.stdin)
if (h.get("version") != sys.argv[1] or h.get("mode") != "simulation"
    or h.get("v") != 1 or h.get("idle") is not True
    or any(h.get(k) is not False for k in ("actuation","moving","armed","maintenance"))):
    sys.exit("Unexpected health")
print(h)' "$rev"
    docker compose exec -T server python - <<'PY'
import json, os
from pathlib import Path
from websockets.sync.client import connect
if not os.getuid() or not os.getgid():
    raise SystemExit("Unexpected runtime identity")
with connect("ws://127.0.0.1:8000/ws", origin=os.environ["ORIGIN"], proxy=None) as ws:
    ws.send(json.dumps(dict(type="hello", v=1, key=Path("data/operator").read_text().strip())))
    msg = json.loads(ws.recv(timeout=3))
    if msg["type"] != "telemetry" or msg["mode"] != "simulation" or msg["taken"]:
        raise SystemExit("Unexpected observer state")
PY
}
docker compose up -d --no-build --pull never --wait --wait-timeout 90
verify
python3 deploy/postcheck.py "$rev"
keys=$(sha256sum "$state/data/operator" "$state/data/robot")
python3 deploy/backup.py
docker compose restart server
docker compose up -d --no-build --pull never --wait --wait-timeout 90
verify
[[ $keys == "$(sha256sum "$state/data/operator" "$state/data/robot")" ]] || fail "credentials changed on restart"
[[ $(sqlite3 -readonly "$state/data/simulation.db" 'pragma integrity_check;') == ok ]] || fail "database integrity"
docker compose ps
python3 deploy/postcheck.py "$rev"
echo "Loopback simulator ready. Retain $stage.tar as the reviewed source archive."
