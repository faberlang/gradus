#!/usr/bin/env python3
"""Unit tests for scripts/release.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release  # noqa: E402


def _init_sample_repo(root: Path, version: str = "1.0.0") -> str:
    """Create a minimal git repository matching gradus's layout and return HEAD SHA."""
    (root / "faber.toml").write_text(
        f'[package]\nname = "gradus"\nversion = "{version}"\nedition = "balbus"\n\n'
        '[library]\nprovider = "gradus"\n\n[paths]\nsource = "src"\n',
        encoding="utf-8",
    )
    (root / "README.md").write_text("# Gradus\n", encoding="utf-8")
    (root / "LICENSE-APACHE").write_text("Apache-2.0\n", encoding="utf-8")
    (root / "LICENSE-MIT").write_text("MIT\n", encoding="utf-8")

    (root / "src" / "cache").mkdir(parents=True)
    (root / "src" / "gradus.fab").write_text("pub fn ok() → bool { return true }\n", encoding="utf-8")
    (root / "src" / "cache" / "kv.fab").write_text("pub fn kv() → int { return 1 }\n", encoding="utf-8")

    # Non-package files that must be excluded from the release archive.
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "ci.yml").write_text("name: CI\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "suite.fab").write_text("# test\n", encoding="utf-8")
    (root / "exempla").mkdir()
    (root / "exempla" / "demo.fab").write_text("# demo\n", encoding="utf-8")
    (root / "bench").mkdir()
    (root / "bench" / "baseline.json").write_text("{}\n", encoding="utf-8")
    (root / "scripts").mkdir()
    (root / "scripts" / "release.py").write_text("# helper\n", encoding="utf-8")

    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "initial"], check=True)

    # Untracked scratch inside src/ must also be excluded.
    (root / "src" / "scratch_untracked.fab").write_text("# untracked\n", encoding="utf-8")

    sha = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return sha


class ReleasePackagingTests(unittest.TestCase):
    def test_compiler_floor(self) -> None:
        self.assertEqual(release.compiler_floor(release.DEFAULT_FABER_COMPAT), "1.36.0")
        self.assertEqual(release.compiler_floor(">=1.37.0"), "1.37.0")
        self.assertEqual(release.compiler_floor(">=1.38.0,<2.0.0"), "1.38.0")
        for bad in (">=1.36", ">=2.0.0, <2.0.0", ">=1.36.0\nEXTRA=value", ">=1.36.0, <1.0.0"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                release.compiler_floor(bad)

    def test_deterministic_tar_gz_and_strict_file_filtering(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gradus-release-test-") as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            commit = _init_sample_repo(repo, version="1.0.0")

            out1 = tmp_path / "out1"
            out2 = tmp_path / "out2"

            art1 = release.package_release(repo_root=repo, output_dir=out1, version="v1.0.0")

            # Mutate file mtimes between runs to prove archive bytes do not depend on wall clock.
            for rel in ("faber.toml", "README.md", "src/gradus.fab", "src/cache/kv.fab"):
                os.utime(repo / rel, (1_700_000_000, 1_700_000_000))

            art2 = release.package_release(repo_root=repo, output_dir=out2, version="1.0.0")

            self.assertEqual(art1.archive_sha256, art2.archive_sha256)
            self.assertEqual(art1.archive_path.read_bytes(), art2.archive_path.read_bytes())
            self.assertEqual(art1.commit, commit)

            with tarfile.open(art1.archive_path, "r:gz") as tar:
                members = tar.getmembers()
                names = [m.name for m in members]
                file_names = [m.name for m in members if m.isfile()]

                for member in members:
                    self.assertEqual(member.mtime, 0)
                    self.assertEqual(member.uid, 0)
                    self.assertEqual(member.gid, 0)
                    self.assertEqual(member.uname, "")
                    self.assertEqual(member.gname, "")

            self.assertEqual(
                file_names,
                [
                    "LICENSE-APACHE",
                    "LICENSE-MIT",
                    "README.md",
                    "faber.toml",
                    "src/cache/kv.fab",
                    "src/gradus.fab",
                ],
            )
            self.assertIn("src", names)
            self.assertIn("src/cache", names)
            for excluded in (
                ".github/workflows/ci.yml",
                "tests/suite.fab",
                "exempla/demo.fab",
                "bench/baseline.json",
                "scripts/release.py",
                "src/scratch_untracked.fab",
            ):
                self.assertNotIn(excluded, names)

    def test_sha256_sidecar_verification(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gradus-sha-test-") as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            _init_sample_repo(repo, version="1.0.0")

            art = release.package_release(repo_root=repo, output_dir=tmp_path / "out")

            sha_line = art.sha256_path.read_text(encoding="utf-8")
            self.assertEqual(sha_line, f"{art.archive_sha256}  gradus-v1.0.0.tar.gz\n")
            self.assertEqual(len(art.archive_sha256), 64)
            self.assertEqual(art.archive_sha256, art.archive_sha256.lower())
            self.assertTrue(release.verify_sha256_file(art.archive_path, art.sha256_path))

            # Tampering with archive fails verification.
            tampered = tmp_path / "out" / "gradus-v1.0.0.tar.gz"
            tampered.write_bytes(tampered.read_bytes() + b"\x00")
            self.assertFalse(release.verify_sha256_file(art.archive_path, art.sha256_path))

    def test_identity_json_exact_schema(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gradus-id-test-") as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            commit = _init_sample_repo(repo, version="1.0.0")

            art = release.package_release(
                repo_root=repo,
                output_dir=tmp_path / "out",
                faber_compat=">=1.35.0, <2.0.0",
            )
            identity = json.loads(art.identity_path.read_text(encoding="utf-8"))

            self.assertEqual(
                identity,
                {
                    "schemaVersion": 1,
                    "package": "@faberlang/gradus",
                    "component": "gradus",
                    "version": "1.0.0",
                    "role": "library",
                    "faber": ">=1.35.0, <2.0.0",
                    "commit": commit,
                    "archive": "gradus-v1.0.0.tar.gz",
                    "archiveSha256": art.archive_sha256,
                },
            )

    def test_catalog_merge_dedup_and_semver_descending_order(self) -> None:
        existing = {
            "schemaVersion": 1,
            "package": "@faberlang/gradus",
            "component": "gradus",
            "role": "library",
            "releases": [
                release.build_catalog_entry("0.9.0", ">=1.30.0, <2.0.0"),
                release.build_catalog_entry("1.0.0-rc.1", ">=1.35.0, <2.0.0"),
                release.build_catalog_entry("1.10.0", ">=1.35.0, <2.0.0"),
                release.build_catalog_entry("1.2.0", ">=1.35.0, <2.0.0"),
                release.build_catalog_entry("1.0.0", ">=1.34.0, <2.0.0"),
                release.build_catalog_entry("1.0.0-beta.2", ">=1.35.0, <2.0.0"),
                release.build_catalog_entry("1.0.0-rc.2", ">=1.35.0, <2.0.0"),
            ],
        }

        merged = release.merge_catalog(
            existing=existing,
            version="1.0.0",
            faber_compat=">=1.35.0, <2.0.0",
        )

        self.assertEqual(merged["schemaVersion"], 1)
        self.assertEqual(merged["package"], "@faberlang/gradus")
        self.assertEqual(merged["component"], "gradus")
        self.assertEqual(merged["role"], "library")

        versions = [item["version"] for item in merged["releases"]]
        self.assertEqual(
            versions,
            [
                "1.10.0",
                "1.2.0",
                "1.0.0",
                "1.0.0-rc.2",
                "1.0.0-rc.1",
                "1.0.0-beta.2",
                "0.9.0",
            ],
        )

        # Deduplicated 1.0.0 entry should carry the updated faber compatibility string.
        v1 = next(item for item in merged["releases"] if item["version"] == "1.0.0")
        self.assertEqual(
            v1,
            {
                "version": "1.0.0",
                "tag": "gradus-v1.0.0",
                "faber": ">=1.35.0, <2.0.0",
                "assets": {
                    "any": {
                        "archive": "gradus-v1.0.0.tar.gz",
                        "sha256": "gradus-v1.0.0.tar.gz.sha256",
                        "identity": "gradus-v1.0.0.identity.json",
                    }
                },
            },
        )

    def test_catalog_rejects_mismatched_package(self) -> None:
        bad = {
            "schemaVersion": 1,
            "package": "@faberlang/other",
            "component": "other",
            "role": "library",
            "releases": [],
        }
        with self.assertRaises(ValueError):
            release.merge_catalog(existing=bad, version="1.0.0", faber_compat=">=1.35.0, <2.0.0")

    def test_version_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gradus-ver-test-") as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            _init_sample_repo(repo, version="1.0.0")

            with self.assertRaises(ValueError):
                release.package_release(
                    repo_root=repo,
                    output_dir=tmp_path / "out",
                    version="2.0.0",
                )

    def test_cli_dry_run_and_version_helpers(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gradus-cli-test-") as tmp:
            tmp_path = Path(tmp)
            repo = tmp_path / "repo"
            repo.mkdir()
            _init_sample_repo(repo, version="1.0.0")

            out_dir = tmp_path / "dist"
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                rc = release.main(
                    [
                        "--repo-root",
                        str(repo),
                        "--output-dir",
                        str(out_dir),
                        "--version",
                        "v1.0.0",
                        "--dry-run",
                    ]
                )
            self.assertEqual(rc, 0)
            summary = json.loads(stdout.getvalue())
            self.assertEqual(summary["mode"], "dry-run")
            self.assertEqual(summary["version"], "1.0.0")
            self.assertTrue((out_dir / "gradus-v1.0.0.tar.gz").is_file())
            self.assertTrue((out_dir / "gradus-v1.0.0.tar.gz.sha256").is_file())
            self.assertTrue((out_dir / "gradus-v1.0.0.identity.json").is_file())
            self.assertTrue((out_dir / "catalog" / "gradus.json").is_file())

            ver_out = io.StringIO()
            with contextlib.redirect_stdout(ver_out):
                self.assertEqual(
                    release.main(["--repo-root", str(repo), "--print-version"]),
                    0,
                )
            self.assertEqual(ver_out.getvalue().strip(), "1.0.0")

            check_out = io.StringIO()
            with contextlib.redirect_stdout(check_out):
                self.assertEqual(
                    release.main(["--repo-root", str(repo), "--check-version", "v1.0.0"]),
                    0,
                )
            self.assertIn("1.0.0", check_out.getvalue())

            err_out = io.StringIO()
            with contextlib.redirect_stderr(err_out):
                self.assertEqual(
                    release.main(["--repo-root", str(repo), "--check-version", "9.9.9"]),
                    1,
                )
            self.assertIn("version mismatch", err_out.getvalue())


if __name__ == "__main__":
    unittest.main()
