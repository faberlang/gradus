#!/usr/bin/env python3
"""Build deterministic release artifacts and catalog metadata for @faberlang/gradus.

Produces:
  - gradus-v<version>.tar.gz         (deterministic source package archive)
  - gradus-v<version>.tar.gz.sha256  (SHA-256 checksum sidecar)
  - gradus-v<version>.identity.json  (package release identity manifest)
  - catalog/gradus.json              (merged package catalog sorted descending by SemVer)
"""

from __future__ import annotations

import argparse
import functools
import gzip
import hashlib
import json
import re
import subprocess
import sys
import tarfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

try:
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11 fallback
    tomllib = None

SCHEMA_VERSION = 1
PACKAGE_NAME = "@faberlang/gradus"
COMPONENT_NAME = "gradus"
PACKAGE_ROLE = "library"
DEFAULT_FABER_COMPAT = ">=1.36.0, <2.0.0"

SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class ReleaseArtifacts:
    version: str
    tag: str
    commit: str
    faber_compat: str
    archive_path: Path
    sha256_path: Path
    identity_path: Path
    catalog_path: Path
    archive_sha256: str
    included_files: tuple[str, ...]


def compiler_floor(constraint: str) -> str:
    """Resolve the stable compiler release to check before publication."""
    match = re.fullmatch(r">=([0-9]+[.][0-9]+[.][0-9]+)(?:, *<([0-9]+[.][0-9]+[.][0-9]+))?", constraint)
    if not match:
        raise ValueError("expected >=X.Y.Z with an optional , <X.Y.Z upper bound")
    floor, ceiling = match.groups()
    lower = parse_semver(floor)
    if ceiling and lower >= parse_semver(ceiling):
        raise ValueError("empty Faber compatibility interval")
    return floor


def normalize_version(raw: str) -> str:
    """Strip an optional leading 'v' and validate SemVer 2.0.0 format."""
    version = raw.strip()
    if version.startswith("v"):
        version = version[1:]
    if not SEMVER_RE.match(version):
        raise ValueError(f"invalid semantic version: {raw!r}")
    return version


def parse_semver(version: str) -> tuple[int, int, int, tuple[str, ...]]:
    """Parse a SemVer 2.0.0 string into (major, minor, patch, prerelease_parts)."""
    match = SEMVER_RE.match(version)
    if not match:
        raise ValueError(f"invalid semantic version: {version!r}")
    major, minor, patch = int(match.group(1)), int(match.group(2)), int(match.group(3))
    prerelease = tuple(match.group(4).split(".")) if match.group(4) else ()
    return major, minor, patch, prerelease


def compare_semver(left: str, right: str) -> int:
    """Compare two SemVer 2.0.0 strings. Returns -1, 0, or 1."""
    lmaj, lmin, lpat, lpre = parse_semver(left)
    rmaj, rmin, rpat, rpre = parse_semver(right)

    if (lmaj, lmin, lpat) != (rmaj, rmin, rpat):
        return -1 if (lmaj, lmin, lpat) < (rmaj, rmin, rpat) else 1

    # A normal version has higher precedence than a pre-release version.
    if not lpre and not rpre:
        return 0
    if not lpre:
        return 1
    if not rpre:
        return -1

    for lpart, rpart in zip(lpre, rpre):
        if lpart == rpart:
            continue
        lnum = lpart.isdigit()
        rnum = rpart.isdigit()
        if lnum and rnum:
            li, ri = int(lpart), int(rpart)
            if li != ri:
                return -1 if li < ri else 1
        elif lnum != rnum:
            # Numeric identifiers always have lower precedence than non-numeric.
            return -1 if lnum else 1
        else:
            return -1 if lpart < rpart else 1

    if len(lpre) != len(rpre):
        return -1 if len(lpre) < len(rpre) else 1
    return 0


def read_manifest_version(repo_root: Path) -> str:
    """Read [package].version from faber.toml."""
    manifest_path = repo_root / "faber.toml"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing manifest: {manifest_path}")
    raw_bytes = manifest_path.read_bytes()
    if tomllib is not None:
        data = tomllib.loads(raw_bytes.decode("utf-8"))
        package = data.get("package")
        if not isinstance(package, dict) or not isinstance(package.get("version"), str):
            raise ValueError(f"{manifest_path} is missing [package].version")
        return normalize_version(package["version"])

    # Fallback parser for Python < 3.11 without tomllib.
    in_package = False
    for line in raw_bytes.decode("utf-8").splitlines():
        stripped = line.split("#", 1)[0].strip()
        if not stripped:
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            in_package = stripped == "[package]"
            continue
        if in_package:
            match = re.match(r'^version\s*=\s*"([^"]+)"$', stripped)
            if match:
                return normalize_version(match.group(1))
    raise ValueError(f"{manifest_path} is missing [package].version")


def resolve_commit_sha(repo_root: Path, commit: str | None = None) -> str:
    """Return a validated 40-char lowercase git commit SHA."""
    if commit is None:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        sha = proc.stdout.strip().lower()
    else:
        sha = commit.strip().lower()
    if not COMMIT_SHA_RE.match(sha):
        raise ValueError(f"invalid 40-char git commit SHA: {sha!r}")
    return sha


def is_package_file(rel_posix: str) -> bool:
    """Return True if a tracked relative POSIX path belongs in the release archive."""
    path = PurePosixPath(rel_posix)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        return False
    if any(part.startswith(".") for part in path.parts):
        return False

    if len(path.parts) == 1:
        name = path.parts[0]
        return name in {"faber.toml", "README.md"} or name.startswith("LICENSE")

    return path.parts[0] == "src"


def collect_package_files(repo_root: Path) -> list[str]:
    """List sorted git-tracked files included in the release package."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z"],
        check=True,
        capture_output=True,
    )
    tracked = [
        entry.decode("utf-8")
        for entry in proc.stdout.split(b"\0")
        if entry
    ]
    selected = sorted(p for p in tracked if is_package_file(p))

    if "faber.toml" not in selected:
        raise ValueError("release package must include tracked faber.toml")
    if "README.md" not in selected:
        raise ValueError("release package must include tracked README.md")
    if not any(PurePosixPath(p).parent == PurePosixPath(".") and p.startswith("LICENSE") for p in selected):
        raise ValueError("release package must include at least one tracked LICENSE* file")
    if not any(p.startswith("src/") and p.endswith(".fab") for p in selected):
        raise ValueError("release package must include tracked src/**/*.fab modules")

    for rel in selected:
        full_path = repo_root / rel
        if full_path.is_symlink():
            raise ValueError(f"symlinks are not allowed in release package: {rel}")
        if not full_path.is_file():
            raise FileNotFoundError(f"tracked package file missing on disk: {rel}")

    return selected


def compute_sha256(path: Path) -> str:
    """Compute lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256_file(archive_path: Path, sha256_path: Path) -> bool:
    """Verify a `<hex>  <filename>` checksum sidecar against the archive."""
    content = sha256_path.read_text(encoding="utf-8").strip()
    parts = content.split("  ")
    if len(parts) != 2:
        return False
    expected_hex, expected_name = parts
    if expected_name != archive_path.name:
        return False
    return compute_sha256(archive_path) == expected_hex.lower()


def build_deterministic_tar_gz(repo_root: Path, files: list[str], archive_path: Path) -> str:
    """Write a deterministic gzip-compressed ustar tarball and return its SHA-256."""
    archive_path.parent.mkdir(parents=True, exist_ok=True)

    # Collect unique parent directories in sorted order so directory entries are deterministic.
    directories: set[str] = set()
    for rel in files:
        parent = PurePosixPath(rel).parent
        while str(parent) not in {".", ""}:
            directories.add(str(parent))
            parent = parent.parent

    with archive_path.open("wb") as raw_out:
        with gzip.GzipFile(
            filename="",
            mode="wb",
            fileobj=raw_out,
            compresslevel=9,
            mtime=0,
        ) as gz_out:
            with tarfile.open(fileobj=gz_out, mode="w", format=tarfile.USTAR_FORMAT) as tar:
                for rel_dir in sorted(directories):
                    dir_info = tarfile.TarInfo(name=rel_dir)
                    dir_info.type = tarfile.DIRTYPE
                    dir_info.mode = 0o755
                    dir_info.uid = 0
                    dir_info.gid = 0
                    dir_info.uname = ""
                    dir_info.gname = ""
                    dir_info.mtime = 0
                    tar.addfile(dir_info)

                for rel in files:
                    disk_path = repo_root / rel
                    data = disk_path.read_bytes()
                    info = tarfile.TarInfo(name=rel)
                    info.type = tarfile.REGTYPE
                    info.size = len(data)
                    info.mode = 0o644
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    info.mtime = 0
                    with disk_path.open("rb") as src_file:
                        tar.addfile(info, fileobj=src_file)

    return compute_sha256(archive_path)


def build_identity_document(
    version: str,
    faber_compat: str,
    commit: str,
    archive_name: str,
    archive_sha256: str,
) -> dict[str, Any]:
    """Construct the release identity JSON document."""
    return {
        "schemaVersion": SCHEMA_VERSION,
        "package": PACKAGE_NAME,
        "component": COMPONENT_NAME,
        "version": version,
        "role": PACKAGE_ROLE,
        "faber": faber_compat,
        "commit": commit,
        "archive": archive_name,
        "archiveSha256": archive_sha256,
    }


def build_catalog_entry(version: str, faber_compat: str) -> dict[str, Any]:
    """Construct a single release entry for catalog/gradus.json."""
    tag = f"{COMPONENT_NAME}-v{version}"
    archive = f"{tag}.tar.gz"
    return {
        "version": version,
        "tag": tag,
        "faber": faber_compat,
        "assets": {
            "any": {
                "archive": archive,
                "sha256": f"{archive}.sha256",
                "identity": f"{tag}.identity.json",
            }
        },
    }


def merge_catalog(
    existing: dict[str, Any] | None,
    version: str,
    faber_compat: str,
) -> dict[str, Any]:
    """Merge a release entry into an existing catalog, deduplicated and sorted descending."""
    by_version: dict[str, dict[str, Any]] = {}

    if existing is not None:
        if existing.get("schemaVersion") != SCHEMA_VERSION:
            raise ValueError(f"unsupported catalog schemaVersion: {existing.get('schemaVersion')!r}")
        if existing.get("package") != PACKAGE_NAME:
            raise ValueError(f"catalog package mismatch: {existing.get('package')!r}")
        if existing.get("component") != COMPONENT_NAME:
            raise ValueError(f"catalog component mismatch: {existing.get('component')!r}")
        if existing.get("role") != PACKAGE_ROLE:
            raise ValueError(f"catalog role mismatch: {existing.get('role')!r}")
        existing_releases = existing.get("releases")
        if not isinstance(existing_releases, list):
            raise ValueError("catalog 'releases' field must be a list")

        for item in existing_releases:
            if not isinstance(item, dict) or not isinstance(item.get("version"), str):
                raise ValueError(f"invalid catalog release entry: {item!r}")
            item_version = normalize_version(item["version"])
            by_version[item_version] = item

    new_entry = build_catalog_entry(version=version, faber_compat=faber_compat)
    by_version[version] = new_entry

    sorted_versions = sorted(
        by_version.keys(),
        key=functools.cmp_to_key(compare_semver),
        reverse=True,
    )

    return {
        "schemaVersion": SCHEMA_VERSION,
        "package": PACKAGE_NAME,
        "component": COMPONENT_NAME,
        "role": PACKAGE_ROLE,
        "releases": [by_version[ver] for ver in sorted_versions],
    }


def package_release(
    repo_root: Path,
    output_dir: Path,
    version: str | None = None,
    faber_compat: str = DEFAULT_FABER_COMPAT,
    commit: str | None = None,
    existing_catalog_path: Path | None = None,
    catalog_out_path: Path | None = None,
) -> ReleaseArtifacts:
    """Validate version, build release archive/checksum/identity, and write merged catalog."""
    manifest_version = read_manifest_version(repo_root)
    if version is None:
        resolved_version = manifest_version
    else:
        resolved_version = normalize_version(version)
        if resolved_version != manifest_version:
            raise ValueError(
                f"version mismatch: requested {resolved_version!r} "
                f"does not match faber.toml version {manifest_version!r}"
            )

    if not faber_compat.strip():
        raise ValueError("faber compatibility constraint must not be empty")

    resolved_commit = resolve_commit_sha(repo_root, commit=commit)
    included_files = collect_package_files(repo_root)

    tag = f"{COMPONENT_NAME}-v{resolved_version}"
    archive_name = f"{tag}.tar.gz"
    sha256_name = f"{archive_name}.sha256"
    identity_name = f"{tag}.identity.json"

    output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = output_dir / archive_name
    sha256_path = output_dir / sha256_name
    identity_path = output_dir / identity_name
    resolved_catalog_path = (
        catalog_out_path
        if catalog_out_path is not None
        else output_dir / "catalog" / f"{COMPONENT_NAME}.json"
    )

    archive_sha256 = build_deterministic_tar_gz(repo_root, included_files, archive_path)
    sha256_path.write_text(f"{archive_sha256}  {archive_name}\n", encoding="utf-8")

    if not verify_sha256_file(archive_path, sha256_path):
        raise RuntimeError(f"SHA-256 self-verification failed for {archive_path}")

    identity_doc = build_identity_document(
        version=resolved_version,
        faber_compat=faber_compat.strip(),
        commit=resolved_commit,
        archive_name=archive_name,
        archive_sha256=archive_sha256,
    )
    identity_path.write_text(json.dumps(identity_doc, indent=2) + "\n", encoding="utf-8")

    existing_catalog: dict[str, Any] | None = None
    if existing_catalog_path is not None and existing_catalog_path.is_file():
        existing_catalog = json.loads(existing_catalog_path.read_text(encoding="utf-8"))

    catalog_doc = merge_catalog(
        existing=existing_catalog,
        version=resolved_version,
        faber_compat=faber_compat.strip(),
    )
    resolved_catalog_path.parent.mkdir(parents=True, exist_ok=True)
    resolved_catalog_path.write_text(json.dumps(catalog_doc, indent=2) + "\n", encoding="utf-8")

    return ReleaseArtifacts(
        version=resolved_version,
        tag=tag,
        commit=resolved_commit,
        faber_compat=faber_compat.strip(),
        archive_path=archive_path,
        sha256_path=sha256_path,
        identity_path=identity_path,
        catalog_path=resolved_catalog_path,
        archive_sha256=archive_sha256,
        included_files=tuple(included_files),
    )


def build_arg_parser() -> argparse.ArgumentParser:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Package @faberlang/gradus release archive, checksum, identity, and catalog.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=default_root,
        help="Path to the gradus git repository root (default: repository containing this script).",
    )
    parser.add_argument(
        "--version",
        default=None,
        help="Expected release version (with or without leading 'v'); validated against faber.toml.",
    )
    parser.add_argument(
        "--faber-compat",
        default=DEFAULT_FABER_COMPAT,
        help=f"Faber compiler compatibility range (default: {DEFAULT_FABER_COMPAT!r}).",
    )
    parser.add_argument(
        "--commit",
        default=None,
        help="40-character git commit SHA (default: HEAD of --repo-root).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_root / "dist",
        help="Directory to write release artifacts into (default: <repo-root>/dist).",
    )
    parser.add_argument(
        "--existing-catalog",
        type=Path,
        default=None,
        help="Optional existing gradus.json catalog to merge prior releases from.",
    )
    parser.add_argument(
        "--catalog-out",
        type=Path,
        default=None,
        help="Optional explicit output path for gradus.json (default: <output-dir>/catalog/gradus.json).",
    )
    parser.add_argument(
        "--print-version",
        action="store_true",
        help="Print [package].version from faber.toml and exit.",
    )
    parser.add_argument(
        "--check-version",
        metavar="VERSION",
        default=None,
        help="Validate that VERSION matches [package].version in faber.toml and exit.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Build and verify all artifacts locally without publishing.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    repo_root = args.repo_root.resolve()

    try:
        if args.print_version:
            print(read_manifest_version(repo_root))
            return 0

        if args.check_version is not None:
            manifest_ver = read_manifest_version(repo_root)
            expected_ver = normalize_version(args.check_version)
            if manifest_ver != expected_ver:
                raise ValueError(
                    f"version mismatch: {expected_ver!r} != faber.toml {manifest_ver!r}"
                )
            print(f"ok: faber.toml version matches {expected_ver}")
            return 0

        artifacts = package_release(
            repo_root=repo_root,
            output_dir=args.output_dir.resolve(),
            version=args.version,
            faber_compat=args.faber_compat,
            commit=args.commit,
            existing_catalog_path=(
                args.existing_catalog.resolve() if args.existing_catalog is not None else None
            ),
            catalog_out_path=(
                args.catalog_out.resolve() if args.catalog_out is not None else None
            ),
        )
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1

    mode = "dry-run" if args.dry_run else "packaged"
    summary = {
        "mode": mode,
        "package": PACKAGE_NAME,
        "version": artifacts.version,
        "tag": artifacts.tag,
        "commit": artifacts.commit,
        "faber": artifacts.faber_compat,
        "fileCount": len(artifacts.included_files),
        "archive": str(artifacts.archive_path),
        "archiveSha256": artifacts.archive_sha256,
        "sha256File": str(artifacts.sha256_path),
        "identityFile": str(artifacts.identity_path),
        "catalogFile": str(artifacts.catalog_path),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
