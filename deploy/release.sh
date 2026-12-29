#!/bin/bash
# Run as an ordinary operator. Only "install" explicitly invokes sudo.
set -euo pipefail
fail(){ echo "$*" >&2; exit 1; }
[[ $EUID != 0 ]] || fail "Run as your normal account"
case ${1:-} in
  preflight)
    grep -qx 'VERSION_CODENAME=trixie' /etc/os-release
    [[ $(dpkg --print-architecture) == amd64 ]]
    for binary in git docker python3 ss flock curl sqlite3 sha256sum tar; do command -v "$binary"; done
    docker compose version
    docker buildx version
    docker compose config -q
    systemctl is-active docker
    systemctl is-enabled docker
    for dir in /opt/tierrabot /srv/tierrabot/{data,backups,config,secrets}; do
        [[ -d $dir && $(realpath -e "$dir") == "$dir" ]] || fail "Review $dir"
        stat -c '%a %U:%G %n' "$dir"
        if [[ -r $dir ]]; then
            [[ -z $(find "$dir" -mindepth 1 -maxdepth 1 -printf x -quit) ]] || fail "Existing site: preserve $dir"
        else echo 'Contents require administrator inspection'; fi
    done
    df -h /opt /srv
    listeners=$(ss -Hltn '( sport = :8000 or sport = :18000 )')
    [[ -z $listeners ]] || fail 'Production or preview port occupied'
    if [[ ! -w /var/run/docker.sock ]]; then echo "Administrator Docker inspection required"; fi
    exit 0;;
  dry-run|dry-run-pinned) [[ $# == 2 ]] || fail "Expected full snapshot revision";;
  install|install-pinned) [[ $# == 3 ]] || fail "Expected snapshot revision and archive checksum";;
  *) fail "Usage: bash deploy/release.sh preflight | dry-run[-pinned] FULL_SHA | install[-pinned] FULL_SHA REVIEWED_ARCHIVE_SHA256";;
esac
rev=${2:-}
[[ $rev =~ ^[0-9a-f]{40}$ && $(git cat-file -t "$rev") == commit ]] || fail "Specify an existing full commit ID"
git merge-base --is-ancestor "$rev" main || fail "Commit outside local main"
for path in deploy/install-debian.sh deploy/postcheck.py deploy/validate_compose.py Dockerfile compose.yaml; do
    git cat-file -e "$rev:$path"
done
installer=$(git show "$rev:deploy/install-debian.sh")
bash -n <<< "$installer"
method=source
version=$rev
image=tierrabot-prod:$rev
if [[ $1 == *-pinned ]]; then
    method=pinned
    pin=$(git show "$rev:deploy/m27.pin")
    [[ $pin =~ ^[0-9a-f]{40}\ sha256:[0-9a-f]{64}\ sha256:[0-9a-f]{64}$ ]] || fail "Invalid release pin"
    read -r version digest config <<< "$pin"
    git cat-file -e "$rev:deploy/verify_image.py"
    git merge-base --is-ancestor "$version" "$rev" || fail "Unrelated application revision"
    git diff --quiet "$version" "$rev" -- apps protocol requirements.txt Dockerfile .dockerignore compose.yaml tests robot docs/hardware ||
        fail "Snapshot differs from the published application or its test inputs"
    image=ghcr.io/jfrancolopez/tierrabot@$digest
    echo "Published revision: $version; pinned configuration digest: $config"
fi
archive(){ git archive --format=tar "$rev"; }
sha=$(archive | sha256sum | cut -d' ' -f1)
[[ $(archive | { git get-tar-commit-id; cat >/dev/null; }) == "$rev" ]] || fail "Invalid archive"
echo "Reviewed source: $rev"
echo "Archive SHA256: $sha"
echo "First installation: $image, loopback 8000, /srv/tierrabot/data"
git show "$rev:compose.yaml" | env -i PATH="$PATH" HOME="$HOME" COMPOSE_DISABLE_ENV_FILE=1 \
    VERSION="$version" TIERRA_IMAGE="$image" DATA_DIR=/srv/tierrabot/data TIERRA_UID=65534 TIERRA_GID=65534 \
    docker compose -p tierrabot-prod -f - config --format json |
    python3 deploy/validate_compose.py 65534:65534 "$image"
if [[ $1 == dry-run* ]]; then
    echo "Dry run only. Administrator inventory, build and boot checks outstanding."
    exit 0
fi
[[ ${3:-} == "$sha" ]] || fail "Review and supply the exact dry-run archive SHA256"
sudo -v
archive | sudo -n env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    /bin/bash -c "$installer" install-debian "$rev" "$sha" "$method"
