# Debian 13 · M2.8.1 first installation and retry

Dedicated `tierrabot` amd64 VM, account `jfranco`, address `10.0.0.120`. Administrator procedure for a separately approved **empty-site** installation. Use the reviewed M2.8.1 checkout for the host tools. The unchanged [pin](../../deploy/m27.pin) gives the M2.7 application commit, registry manifest digest and configuration digest in that order. Check them against independent release evidence. Both routes need outbound access for the local Docker test build. Leave Docker and Compose installed as they are.

## Interrupted installation on VM 120

Host `c89eda6` compared the Docker ID directly to the configuration digest. The administrator reported 131 tests passed before that comparison stopped installation before `useradd`. The [OCI ImageID notes](https://github.com/opencontainers/image-spec/blob/main/config.md#imageid) explain why stores differ. Classic Docker uses the configuration ID. [Docker 29.10.2 with containerd](https://github.com/moby/moby/blob/docker-v29.10.2/daemon/containerd/image_inspect.go) reports the target digest. For this single-platform pull it is the manifest. [Container inspect](https://github.com/moby/moby/blob/docker-v29.10.2/daemon/inspect.go) reports Docker's local image identity in `.Image`. The three-line release record remains application revision, host archive SHA-256 and verified **local ID**. No record migration. A change of image store requires separate review; never rewrite the record to silence a mismatch.

Keep snapshot `pre-tierrabot-m28`, old staging files, test image, cached layers and all state. Leave the preview stopped. Recheck both ports (8000 and 18000), absence of all containers on this dedicated VM, service account/group and empty real directories. If any check changes, preserve the site and stop. Never resume the old script or reuse its archive checksum. The new installer creates a unique stage, builds the tests under the new host tag, reuses Docker's cache and repeats inventory before creating the account.

### Diagnose the existing pull before retrying

On the system Docker daemon, from the reviewed checkout:

```bash
read -r rev digest config < deploy/m27.pin
image="ghcr.io/jfrancolopez/tierrabot@$digest"
sudo docker image inspect --format '{{.Id}} {{json .RepoDigests}} {{json .Descriptor}} {{.Os}}/{{.Architecture}}' "$image"
sudo docker buildx imagetools inspect --raw "$image"
sudo python3 deploy/verify_image.py "$rev" "$digest" --config "$config"
```

Expect the exact repository digest and `linux/amd64`. On this VM the last command should print `sha256:6b40661738478408ec6b9a93a594c630a9a2c2afd71e3c78530a16a450a49e44`. Older clients without `.Descriptor` can use `sudo docker image inspect "$image"` privately. New admissions require Buildx and GHCR. The verifier hashes raw bytes first, allowing only one CLI line ending if removing it recovers the pinned hash. For M2.7 expect 2,410 manifest bytes and an 8,053-byte configuration descriptor. A manifest ID requires matching Docker descriptor evidence. Only single Docker v2 schema 2 and OCI image manifests are supported. For an index, obtain independently reviewed platform-specific pins. On retrieval failure check Buildx and registry access. Stop on any hash, label, descriptor, platform or command discrepancy. Never fall back to `main`.

## Read-only review

On the VM, inspect the checkout, especially scripts executed through sudo. Select the full reviewed host commit. Keep the same Bash session for the commands below. Stop on any error, unexpected file, another service, missing backup or uncertain recovery access.

```bash
cd ~/Projects/Tierrabot
git status -sb
host=$(git rev-parse HEAD)
git show "$host:deploy/m27.pin"
bash deploy/release.sh preflight
python3 deploy/check_release.py
bash deploy/release.sh dry-run-pinned "$host"
sudo env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash deploy/install-debian.sh preflight
sudo nft list ruleset
```

Check the system Docker socket, service boot policy, disk space, listeners, firewall, timers, accounts and ownership. The privileged inventory exits before staging, locking, pulling or creating accounts. An inaccessible directory in the ordinary preflight is an outstanding check. Preserve any existing data, including preview data and private credentials. This procedure initializes a separate site. It does not import or replace a preview. Release control, confirm idle/disarmed, close clients and retire the preview separately before installation. No public listeners or hardware.

## Install once, after approval

Compare the dry-run archive SHA-256 to the reviewed **host** archive and the printed runtime identity to the pin. Use the exact values for this snapshot:

```bash
read -rp 'Reviewed host archive SHA256: ' sum
bash deploy/release.sh install-pinned "$host" "$sum"
```

This command takes the installation lock, repeats inventory, verifies the archive, pulls only the Linux amd64 digest and checks its labels, command, working directory, version and ID. Mandatory isolated tests include WebKit. The installer creates a non-login service account, root-owned `/opt/tierrabot` and `/srv/tierrabot/config/{server.env,release}`. Only `/srv/tierrabot/data` is mounted writable for SQLite and the distinct `operator` and `robot` keys. Keep the first backup, matching host tar and cached image. No boot-time build or pull. Docker `unless-stopped` starts the container when the engine starts unless explicitly stopped.

Expect `Verified manifest …, configuration …, local ID …` **before** the tests, then 131 passing application tests, `Verified idle simulator`, `Integrity OK`, another verified idle check after restart and `Loopback simulator ready`. If failure occurs after account creation, stop; this first-install retry no longer applies.

If GHCR access fails, stop and inspect the stage and site. Never retry over partial state. For a **fresh** source installation follow [the source guide](02-linux-server.md) with `bash deploy/release.sh dry-run "$host"` then `bash deploy/release.sh install "$host" "$sum"` after review. It builds locally and reports the host revision. The pinned updater requires a GHCR-backed installation.

## Acceptance and backups

```bash
cd /opt/tierrabot
sudo docker compose ps
curl --noproxy '*' -fsS http://127.0.0.1:8000/health
sudo python3 deploy/postcheck.py 41957a35365649e26476d05b21639c8bfa39133e
sudo sqlite3 -readonly /srv/tierrabot/data/simulation.db 'PRAGMA integrity_check;'
sudo make backup
```

For a source build or later release substitute the reviewed running revision. Require healthy simulation, idle true, armed/moving/maintenance/actuation false, loopback 8000 only, nonzero service UID/GID, saved maps and fresh observer authentication. Installer checks restart, key continuity, SQLite integrity and a backup. Recheck after a supervised reboot and rehearse restore independently. Store verified SQLite snapshots, keys, configuration, host archive and CA material encrypted off-host. Keep the robot key private. Follow [private login](02-linux-server.md#login-and-acceptance).

## Future compatible image update or rollback

Use only after an isolated rehearsal with matching host tools, known compatible database and reviewed successful CI. Close all clients, isolate access, disable any updater timer, require idle and take a separate verified backup before **either** operation. Never enable the checkout timer here. From `/opt/tierrabot`:

```bash
sudo make backup
read -rp 'Reviewed new application commit: ' next
read -rp 'Verified new manifest digest including sha256: ' digest
read -rp 'Independently reviewed configuration digest including sha256: ' config
sudo env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash deploy/update.sh pinned "$next" "$digest" "$config"
```

An update keeps the prior image cached and records its digest, release identity and database under `/srv/tierrabot/backups`. The candidate starts under maintenance. Failed startup triggers a restore attempt. Exit 75 means deferred; investigate any remaining lock before retrying. On failure keep access isolated, inspect health and records, and never blindly clear maintenance. For a separately approved reversal of a successful update, **later edits will be displaced**:

```bash
sudo make backup
sudo env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash deploy/update.sh rollback
```

Verify the restored revision, health, permissions, application libraries and fresh login before reopening access. For an interrupted update, incompatible host changes or unavailable health use [offline recovery](04-backup-rollback.md). To back out the first installation after confirming idle, stop Caddy if enabled and run `sudo docker compose down` without deleting any files.

Offline rollback checks the cached immutable reference and previously admitted local ID against the saved release, with no registry lookup. Retain the previous image, checksummed database and release files. Recheck the acceptance commands after controlled recreation (`sudo docker compose up -d --no-build --pull never --wait --force-recreate`), Docker restart and authorized reboot, each with access isolated and idle confirmed. Verify saved data and credentials each time.

## Optional cleanup after acceptance only

Default: retain both interrupted artifacts. Only after installation, reboot, backup and restore verification, confirm the paths are root-owned, inactive, free of mounts and symlinks, distinct from the successful stage, and backed up securely. Compare `sudo sha256sum /opt/.tierra-build-ihCIUNyz.tar` with `31cd2664faf5cb149b049bf7d71b99e6ba6170732b7c765bfea74143cc87ac5a`. If separately approved, an administrator may remove just these two paths interactively:

```bash
sudo rm -rI --one-file-system -- /opt/.tierra-build-ihCIUNyz
sudo rm -i -- /opt/.tierra-build-ihCIUNyz.tar
```

Keep Docker cache, the successful archive, credentials and backups intact.

## Private network and phone

Only after loopback acceptance and separate network approval, follow [Caddy, local DNS and iPhone trust](03-network-access.md). Local A record `tierrabot.ladomum.com` → `10.0.0.120`; no public records or port forwarding. The included [Caddyfile](../../deploy/Caddyfile) uses internal TLS; bind only that LAN address on 443, proxy to loopback 8000 and match the exact HTTPS Origin. Verify denied guest, cellular and direct port access. Transfer only the fingerprint-verified public CA certificate. In Safari open `https://tierrabot.ladomum.com/drive`, verify authenticated WSS, then Share → Add to Home Screen. Test locking, Wi-Fi interruption and observer STOP on the physical device in simulation.

Retrieve the private synthetic review from a trusted SSH client without opening a new listener:

```sh
scp jfranco@10.0.0.120:Projects/Tierrabot/.local/m27/operator-review.html .
```
