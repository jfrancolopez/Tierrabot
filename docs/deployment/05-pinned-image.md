# Reviewed GHCR images · administrator preparation

For M2.7 use the [M2.8 administrator rehearsal](06-debian-release.md) or the [source installer](02-linux-server.md). The older M2.6 example below is for verification only. Do not substitute a tag or change a running site. No timer or automatic pull is required.

## Published reference

On 2026-12-26 the public registry served a single Linux amd64 manifest for M2.6 [run 52039947876](https://github.com/jfrancolopez/Tierrabot/actions/runs/52039947876). Independent SHA-256 checks of manifest and configuration matched the descriptors. The revision label matched `1e446a54fd0f4866b712717a7d4df370b124c079`. The command starts Uvicorn on container port 8000 with a 32,768-byte WebSocket limit. Host binding must still be loopback only. This reference contains **M2.6**, not the local M2.7 changes.

```sh
rev=1e446a54fd0f4866b712717a7d4df370b124c079
digest=sha256:ebfab4ac15be19926928063a97d2c7b9a70e26a09f2bf40d72e9e819cacb34ce
image="ghcr.io/jfrancolopez/tierrabot@$digest"
```

## Future staging on a trusted administrator host

1. For each release independently check the successful workflow, full reviewed source revision and publisher's manifest digest. Verify the release review and origin separately: matching hashes and labels do not authenticate a publisher. A Docker image ID can differ from the registry manifest digest.
2. Run `bash deploy/release.sh preflight`, `python3 deploy/check_release.py` and `bash deploy/release.sh dry-run "$rev"` from the reviewed checkout. Resolve every administrator-only check in the first-install guide, including existing services, data, port ownership, daemon context, backups and reboot access. Stop on mismatch. Rehearse the Docker tests and rollback with disposable data.
3. After separate approval, obtain the independently reviewed configuration digest as `config` for the same release. On the isolated staging host use `docker pull --platform linux/amd64 "$image"` and `python3 deploy/verify_image.py "$rev" "$digest" --config "$config"`. The verifier inspects the local image and checks the raw immutable registry manifest via Buildx. Record the verified local ID, both registry digests, source archive checksum and revision together. Never use the M2.7 configuration for the M2.6 example.
4. Require the source installer's empty-site lock, archive checks, local tests, non-root UID/GID, permissions, read-only filesystem, limits and `validate_compose.py` gate. Resolve `TIERRA_IMAGE` to the exact repository and digest, with `pull_policy: never`, no build or pull at startup. Require a matching release record and `postcheck.py` with the same revision. A successful image inspection alone grants no authority to start a service.
5. Validate all four routes, version in Settings, authenticated observer, idle/disarmed simulation, no actuation, persistent libraries, backup integrity and restart before any LAN access. Follow [private HTTPS and iPhone certificate trust](03-network-access.md) and [backup and rollback](04-backup-rollback.md). Retain both verified images and matching configuration, keys and SQLite snapshots outside the checkout. Never restore onto a live instance.
6. After a VM reboot verify the mount, Docker status, restart policy, container identity and loopback binding before opening a client. Check `/health` and repeat `postcheck.py`; require idle simulation, no existing lease, movement, maintenance or arming. Verify saved scenarios and missions as an observer. Missing data, a stale maintenance lock, a different image or any unexpected listener requires investigation with access isolated. Never generate replacement credentials or auto-resume a mission.
