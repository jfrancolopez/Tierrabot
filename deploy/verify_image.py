"""Verify new GHCR pins or recheck a previously admitted local ID offline."""

import argparse
import hashlib
import json
import re
import subprocess
import sys

REPO = "ghcr.io/jfrancolopez/tierrabot"
SHA = re.compile("sha256:[0-9a-f]{64}")
FORMATS = {
    "application/vnd.docker.distribution.manifest.v2+json": "application/vnd.docker.container.image.v1+json",
    "application/vnd.oci.image.manifest.v1+json": "application/vnd.oci.image.config.v1+json",
}


def reference(revision, digest):
    if not re.fullmatch("[0-9a-f]{40}", revision) or not SHA.fullmatch(digest):
        raise ValueError("Supply the full reviewed commit and manifest digest")
    return REPO + "@" + digest


def descriptor(value, digest):
    if not (
        isinstance(value, dict)
        and value.get("digest") == digest
        and value.get("mediaType") in FORMATS
        and type(value.get("size")) is int
        and value["size"] > 0
    ):
        raise ValueError(
            "Conflicting descriptor: require the pinned single image manifest"
        )
    platform = value.get("platform")
    if platform is not None and (
        platform.get("os") != "linux" or platform.get("architecture") != "amd64"
    ):
        raise ValueError("Conflicting manifest platform; require linux/amd64")


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field in image evidence")
    return result


def manifest(raw, digest, expected, desc):
    # Preserve original bytes, including significant trailing whitespace. Some
    # CLI versions append one line ending; only the pinned hash can select it.
    for data in (raw, raw.removesuffix(b"\n"), raw.removesuffix(b"\r\n")):
        if "sha256:" + hashlib.sha256(data).hexdigest() == digest:
            break
    else:
        raise ValueError(
            "Raw manifest SHA256 mismatch; check Buildx and the reviewed pin"
        )
    doc = json.loads(data.decode("utf-8"), object_pairs_hook=unique_fields)
    media = doc.get("mediaType")
    if (
        doc.get("schemaVersion") != 2
        or media not in FORMATS
        or "manifests" in doc
        or "artifactType" in doc
        or not isinstance(doc.get("layers"), list)
        or not doc["layers"]
    ):
        raise ValueError(
            "Require a single Docker v2 or OCI image manifest; indexes unsupported"
        )
    if desc and (desc["mediaType"] != media or desc["size"] != len(data)):
        raise ValueError(
            "Docker Descriptor disagrees with verified manifest type or size"
        )
    cfg = doc.get("config")
    if not (
        isinstance(cfg, dict)
        and cfg.get("mediaType") == FORMATS[media]
        and type(cfg.get("size")) is int
        and cfg["size"] > 0
        and cfg.get("digest") == expected
    ):
        raise ValueError("Missing or conflicting pinned configuration descriptor")


def verify(info, revision, digest, *, expected=None, recorded=None):
    ref = reference(revision, digest)
    if (expected is None) == (recorded is None) or not SHA.fullmatch(
        expected or recorded or ""
    ):
        raise ValueError(
            "Supply one reviewed configuration digest or recorded local ID"
        )
    desc = info.get("Descriptor")
    if "Descriptor" in info:
        descriptor(desc, digest)
    config = info["Config"]
    if not (
        isinstance(info["RepoDigests"], list)
        and ref in info["RepoDigests"]
        and SHA.fullmatch(info["Id"])
        and info["Os"] == "linux"
        and info["Architecture"] == "amd64"
        and config["Labels"]["org.opencontainers.image.revision"] == revision
        and [v for v in config["Env"] if v.startswith("TIERRA_VERSION=")]
        == ["TIERRA_VERSION=" + revision]
        and not config.get("Entrypoint")
        and config["WorkingDir"] == "/app"
        and config["Cmd"]
        == [
            "python",
            "-m",
            "uvicorn",
            "apps.server.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--ws-max-size",
            "32768",
        ]
    ):
        raise ValueError("Unexpected image identity or runtime settings")
    local = info["Id"]
    if local == digest and not desc:
        raise ValueError("Manifest-based local ID requires Docker Descriptor evidence")
    if recorded is not None:
        if local != recorded:
            raise ValueError("Local image differs from the saved release record")
        return local
    if local != digest and local != expected:
        raise ValueError(
            "Local ID matches neither the manifest nor its pinned configuration"
        )
    try:
        raw = subprocess.check_output(
            ["docker", "buildx", "imagetools", "inspect", "--raw", ref], timeout=60
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Cannot retrieve pinned manifest; check GHCR and Docker Buildx"
        ) from exc
    manifest(raw, digest, expected, desc)
    return local


def runtime(info, revision, local, reference_name):
    if not (
        SHA.fullmatch(local)
        and info["Image"] == local
        and info["Config"]["Image"] == reference_name
        and info["Config"]["Labels"]["org.opencontainers.image.revision"] == revision
    ):
        raise ValueError("Container image, reference or revision differs from release")
    if "@" in reference_name:
        digest = reference_name.split("@", 1)[1]
        if reference(revision, digest) != reference_name:
            raise ValueError("Unexpected registry repository")
        if info.get("ImageManifestDescriptor") is not None:
            descriptor(info["ImageManifestDescriptor"], digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("manifest_digest")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--config", help="reviewed configuration digest; fetch raw manifest"
    )
    group.add_argument("--recorded-id", help="offline: trusted release record line 3")
    args = parser.parse_args()
    try:
        ref = reference(args.revision, args.manifest_digest)
        (info,) = json.loads(
            subprocess.check_output(["docker", "image", "inspect", ref], timeout=15),
            object_pairs_hook=unique_fields,
        )
        print(
            verify(
                info,
                args.revision,
                args.manifest_digest,
                expected=args.config,
                recorded=args.recorded_id,
            )
        )
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OSError,
        subprocess.SubprocessError,
    ) as exc:
        sys.exit(f"Image verification failed: {exc}")
