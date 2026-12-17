import hashlib
import io
import os
import stat
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from anibase.desktop import updater
from scripts import build_arch_linux as build_linux
from scripts import build_windows
from scripts import release_check


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


class TestUpdaterHardeningB7(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.root = Path(self.tmp_dir.name)
        self.patcher_data_dir = patch(
            "anibase.desktop.updater.get_user_data_dir",
            return_value=str(self.root / "userdata"),
        )
        self.patcher_data_dir.start()
        self.addCleanup(self.patcher_data_dir.stop)
        updater._set_auto_update_state(state="idle", error="", message="", version="", asset_name="")

    def test_parse_sha256_manifest_and_select_checksum_asset(self):
        digest_a = "a" * 64
        digest_b = "b" * 64
        manifest = (
            f"# checksums\n"
            f"{digest_a}  AniBase-v1.6.0-arch-linux-x86_64.zip\n"
            f"{digest_b} *AniBase-v1.6.0-win64.zip\n"
        )
        self.assertEqual(
            updater.parse_sha256_manifest(manifest, "AniBase-v1.6.0-arch-linux-x86_64.zip"),
            digest_a,
        )
        self.assertEqual(
            updater.parse_sha256_manifest(manifest, "AniBase-v1.6.0-win64.zip"),
            digest_b,
        )
        self.assertEqual(
            updater.parse_sha256_manifest(f"SHA256 (AniBase-v1.6.0-win64.zip): {digest_b}", "AniBase-v1.6.0-win64.zip"),
            digest_b,
        )
        self.assertEqual(
            updater.parse_sha256_manifest(f"{digest_a}\n", "any.zip", allow_bare=True),
            digest_a,
        )
        self.assertEqual(
            updater.parse_sha256_manifest(f"{digest_a}\n", "any.zip", allow_bare=False),
            "",
        )

        assets = [
            {
                "name": "SHA256SUMS.txt",
                "browser_download_url": "https://github.com/anzutm/anibase-local/releases/download/v1.6.0/SHA256SUMS.txt",
            },
            {
                "name": "AniBase-v1.6.0-win64.zip.sha256",
                "browser_download_url": "https://github.com/anzutm/anibase-local/releases/download/v1.6.0/AniBase-v1.6.0-win64.zip.sha256",
            },
            {
                "name": "AniBase-v1.6.0-arch-linux-x86_64.zip.sha256",
                "browser_download_url": "https://evil.example.com/fake.sha256",
            },
        ]
        win_cs = updater.select_checksum_asset(assets, "AniBase-v1.6.0-win64.zip")
        self.assertEqual(win_cs["name"], "AniBase-v1.6.0-win64.zip.sha256")
        linux_cs = updater.select_checksum_asset(assets, "AniBase-v1.6.0-arch-linux-x86_64.zip")
        self.assertEqual(linux_cs["name"], "SHA256SUMS.txt")

    def test_select_release_asset_reads_github_digest_field(self):
        digest = "c" * 64
        assets = [
            {
                "name": "AniBase-v1.7.0-arch-linux-x86_64.zip",
                "browser_download_url": "https://github.com/anzutm/anibase-local/releases/download/v1.7.0/AniBase-v1.7.0-arch-linux-x86_64.zip",
                "size": 1000,
                "digest": f"sha256:{digest}",
            }
        ]
        selected = updater.select_release_asset(assets, target_os="linux")
        self.assertEqual(selected.get("sha256"), digest)

    def test_verify_archive_sha256_pass_and_fail(self):
        payload = b"anibase-test-archive-bytes"
        archive = self.root / "pkg.zip"
        archive.write_bytes(payload)
        expected = _sha256_bytes(payload)

        self.assertEqual(updater.verify_archive_sha256(archive, expected), expected)
        self.assertEqual(updater.verify_archive_sha256(archive, f"sha256:{expected}"), expected)
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            updater.verify_archive_sha256(archive, "0" * 64)

    @patch("requests.get")
    def test_download_release_archive_blocks_redirect_outside_github_allowlist(self, mock_get):
        redirect_resp = MagicMock()
        redirect_resp.status_code = 302
        redirect_resp.headers = {"Location": "https://evil.example.com/trojan.zip"}
        mock_get.return_value = redirect_resp

        dest = self.root / "out.zip"
        with self.assertRaises(ValueError):
            updater._download_release_archive(
                "https://github.com/anzutm/anibase-local/releases/download/v1.7.0/AniBase-v1.7.0-arch-linux-x86_64.zip",
                dest,
            )
        self.assertFalse(dest.exists())

    @patch("requests.get")
    def test_download_release_archive_verifies_redirect_size_and_sha256(self, mock_get):
        payload = b"verified-zip-payload-content"
        good_digest = _sha256_bytes(payload)

        def make_responses(data: bytes, content_len: int | None = None):
            r1 = MagicMock()
            r1.status_code = 302
            r1.headers = {
                "Location": "https://objects.githubusercontent.com/github-production-release-asset/pkg.zip"
            }
            r2 = MagicMock()
            r2.status_code = 200
            r2.headers = {"Content-Length": str(len(data) if content_len is None else content_len)}
            r2.iter_content.return_value = [data[:10], data[10:]]
            return [r1, r2]

        # 1. Valid redirect + matching size + matching SHA-256 succeeds
        mock_get.side_effect = make_responses(payload)
        dest_ok = self.root / "ok.zip"
        with patch("anibase.desktop.updater.validate_external_provider_url", side_effect=lambda u, allowed_hosts=None: (
            (True, u, "") if any(h in u for h in (allowed_hosts or ())) else (False, "", "blocked")
        )):
            updater._download_release_archive(
                "https://github.com/anzutm/anibase-local/releases/download/v1.7.0/pkg.zip",
                dest_ok,
                expected_size=len(payload),
                expected_sha256=good_digest,
            )
        self.assertEqual(dest_ok.read_bytes(), payload)

        # 2. Size mismatch raises and cleans .part
        mock_get.side_effect = make_responses(payload)
        dest_bad_size = self.root / "bad_size.zip"
        with patch("anibase.desktop.updater.validate_external_provider_url", return_value=(True, "https://objects.githubusercontent.com/pkg.zip", "")):
            with self.assertRaisesRegex(RuntimeError, "size mismatch"):
                updater._download_release_archive(
                    "https://github.com/anzutm/anibase-local/releases/download/v1.7.0/pkg.zip",
                    dest_bad_size,
                    expected_size=len(payload) + 99,
                    expected_sha256=good_digest,
                )
        self.assertFalse(dest_bad_size.exists())
        self.assertFalse(dest_bad_size.with_suffix(".zip.part").exists())

        # 3. SHA-256 mismatch raises and cleans .part
        mock_get.side_effect = make_responses(payload)
        dest_bad_hash = self.root / "bad_hash.zip"
        with patch("anibase.desktop.updater.validate_external_provider_url", return_value=(True, "https://objects.githubusercontent.com/pkg.zip", "")):
            with self.assertRaisesRegex(ValueError, "SHA-256 checksum mismatch"):
                updater._download_release_archive(
                    "https://github.com/anzutm/anibase-local/releases/download/v1.7.0/pkg.zip",
                    dest_bad_hash,
                    expected_size=len(payload),
                    expected_sha256="f" * 64,
                )
        self.assertFalse(dest_bad_hash.exists())
        self.assertFalse(dest_bad_hash.with_suffix(".zip.part").exists())

    def test_safe_extract_update_zip_blocks_zip_bomb_entry_limit_and_symlinks(self):
        # 1. Exceeds max_uncompressed_bytes
        big_zip = self.root / "big.zip"
        with zipfile.ZipFile(big_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("AniBase v1.7.0/AniBase", b"A" * 2048)
        with self.assertRaisesRegex(ValueError, "maximum uncompressed size"):
            updater.safe_extract_update_zip(
                str(big_zip),
                str(self.root / "extract_big"),
                is_windows=False,
                max_uncompressed_bytes=512,
            )

        # 2. Exceeds max_entries
        many_zip = self.root / "many.zip"
        with zipfile.ZipFile(many_zip, "w") as zf:
            zf.writestr("AniBase v1.7.0/AniBase", b"bin")
            for idx in range(5):
                zf.writestr(f"AniBase v1.7.0/f{idx}.txt", b"x")
        with self.assertRaisesRegex(ValueError, "maximum entry limit"):
            updater.safe_extract_update_zip(
                str(many_zip),
                str(self.root / "extract_many"),
                is_windows=False,
                max_entries=3,
            )

        # 3. Symlink entry blocked
        sym_zip = self.root / "sym.zip"
        with zipfile.ZipFile(sym_zip, "w") as zf:
            zf.writestr("AniBase v1.7.0/AniBase", b"bin")
            info = zipfile.ZipInfo("AniBase v1.7.0/evil_link")
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(info, "/etc/passwd")
        with self.assertRaisesRegex(ValueError, "Symlink entry"):
            updater.safe_extract_update_zip(
                str(sym_zip),
                str(self.root / "extract_sym"),
                is_windows=False,
            )

    def test_helper_scripts_include_rollback_user_data_exclusions_and_bat_validation(self):
        payload = self.root / "payload"
        install = self.root / "install"
        staging = self.root / "staging"
        archive = self.root / "update.zip"
        payload.mkdir()
        install.mkdir()
        staging.mkdir()

        # Linux helper script
        sh_path = updater._write_and_launch_update_helper(
            payload, install, staging, archive, pid=12345, launch=False, target_os="linux"
        )
        sh_text = sh_path.read_text(encoding="utf-8")
        self.assertIn("rollback_update()", sh_text)
        self.assertIn("_rollback_backup", sh_text)
        self.assertIn("mal_auth.json", sh_text)
        self.assertIn(".vault_key", sh_text)
        self.assertIn("version_state.json", sh_text)
        # Non-rsync fallback must NOT run blind `cp -a <src>/. <dst>/`
        self.assertNotIn("/.' ", sh_text)
        self.assertNotIn("/. ", sh_text)

        # Windows helper script
        bat_path = updater._write_and_launch_update_helper(
            payload, install, staging, archive, pid=12345, launch=False, target_os="windows"
        )
        bat_text = bat_path.read_text(encoding="utf-8")
        self.assertIn("_rollback_backup", bat_text)
        self.assertIn("APPLY_FAILED", bat_text)
        self.assertIn("mal_auth.json", bat_text)
        self.assertIn("version_state.json", bat_text)

        # Unsafe cmd metacharacters rejected in Windows path
        with self.assertRaises(ValueError):
            updater._write_and_launch_update_helper(
                payload,
                Path(str(install) + "&calc.exe"),
                staging,
                archive,
                pid=12345,
                launch=False,
                target_os="windows",
            )

    def test_start_auto_update_blocks_unverified_and_prevents_toctou_race(self):
        rel_dir = self.root / "rel_install"
        rel_dir.mkdir()
        bin_name = "AniBase.exe" if os.name == "nt" else "AniBase"
        (rel_dir / bin_name).write_bytes(b"binary")

        # 1. Blocks update when release has no SHA-256 and env override is not set
        no_hash_status = {
            "update_available": True,
            "latest_version": "99.0.0",
            "download_asset_name": "AniBase-v99.0.0-arch-linux-x86_64.zip",
            "download_asset_url": "https://github.com/anzutm/anibase-local/releases/download/v99.0.0/AniBase-v99.0.0-arch-linux-x86_64.zip",
            "download_asset_size": 1024,
            "download_asset_sha256": "",
            "download_checksum_url": "",
        }
        with patch.object(updater, "detect_install_directory", return_value=(str(rel_dir), True, "")), \
             patch.object(updater, "get_cached_update_status", return_value=no_hash_status), \
             patch.dict(os.environ, {"ANIBASE_ALLOW_UNVERIFIED_UPDATE": "0"}):
            res = updater.start_auto_update()
            self.assertFalse(res["ok"])
            self.assertIn("SHA-256", res["error"])

        # 2. TOCTOU race guard: second concurrent call sees already_running=True while first is in preflight
        updater._set_auto_update_state(state="idle", error="", message="")
        entered = threading.Event()
        release_gate = threading.Event()

        def slow_detect():
            entered.set()
            release_gate.wait(timeout=3.0)
            return (str(rel_dir), False, "blocked for test")

        results = {}
        with patch.object(updater, "detect_install_directory", side_effect=slow_detect):
            t1 = threading.Thread(target=lambda: results.setdefault("first", updater.start_auto_update()))
            t1.start()
            self.assertTrue(entered.wait(timeout=2.0))
            second = updater.start_auto_update()
            release_gate.set()
            t1.join(timeout=3.0)

        self.assertTrue(second["ok"])
        self.assertTrue(second.get("already_running"))
        self.assertEqual(second.get("state"), "checking")
        self.assertFalse(results["first"]["ok"])


class TestBuildAndReleaseHardeningB7(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.root = Path(self.tmp_dir.name)

    def test_build_python_guard_default_rejects_non_312_and_allows_explicit_override(self):
        fake_ver = (3, 14, 0)
        with patch.object(build_linux.sys, "version_info", fake_ver):
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("ANIBASE_ALLOW_BUILD_PYTHON", None)
                with self.assertRaisesRegex(RuntimeError, r"Python 3\.12\.x"):
                    build_linux.ensure_supported_build_python()
            with patch.dict(os.environ, {"ANIBASE_ALLOW_BUILD_PYTHON": "1"}):
                build_linux.ensure_supported_build_python()

    def test_source_release_excludes_pycache_docs_dev_tools_and_uses_system_site_packages(self):
        fake_proj = self.root / "proj"
        (fake_proj / "anibase" / "__pycache__").mkdir(parents=True)
        (fake_proj / "anibase" / "__init__.py").write_text("", encoding="utf-8")
        (fake_proj / "anibase" / "__pycache__" / "mod.cpython-312.pyc").write_bytes(b"pyc")
        (fake_proj / "docs").mkdir()
        (fake_proj / "docs" / "m0-backend-audit.md").write_text("internal", encoding="utf-8")
        (fake_proj / "tools").mkdir()
        (fake_proj / "tools" / "probe_tenrai.py").write_text("print('dev')", encoding="utf-8")
        (fake_proj / "tools" / "FFMPEG_LICENSE.txt").write_text("GPL", encoding="utf-8")
        (fake_proj / "static").mkdir()
        (fake_proj / "templates").mkdir()
        (fake_proj / "main.py").write_text("print('hi')", encoding="utf-8")

        rel_dir = self.root / "releases" / "source_rel"
        with patch.object(build_linux, "PROJECT_ROOT", fake_proj), \
             patch.object(build_linux, "RELEASES_DIR", self.root / "releases"), \
             patch.object(build_linux, "_write_release_desktop_icon"):
            build_linux.create_platform_source_release(rel_dir, target_os="linux")

        self.assertFalse((rel_dir / "docs").exists())
        self.assertFalse((rel_dir / "anibase" / "__pycache__").exists())
        self.assertFalse((rel_dir / "tools" / "probe_tenrai.py").exists())
        self.assertTrue((rel_dir / "tools" / "FFMPEG_LICENSE.txt").is_file())
        self.assertIn("--system-site-packages", (rel_dir / "run_server.sh").read_text(encoding="utf-8"))
        self.assertIn("--system-site-packages", (rel_dir / "run_tray.sh").read_text(encoding="utf-8"))

    def test_create_release_archive_writes_verifiable_sha256_manifest(self):
        rel_dir = self.root / "AniBase v1.7.0"
        rel_dir.mkdir()
        (rel_dir / "app.txt").write_text("hello", encoding="utf-8")
        with patch.object(build_linux, "RELEASES_DIR", self.root):
            archive_path = build_linux.create_release_archive(rel_dir, "v1.7.0", archive_format="zip", platform_name="win64")

        manifest = self.root / "SHA256SUMS.txt"
        sidecar = Path(f"{archive_path}.sha256")
        self.assertTrue(manifest.is_file())
        self.assertTrue(sidecar.is_file())
        parsed = updater.parse_sha256_manifest(manifest.read_text(encoding="utf-8"), archive_path.name)
        self.assertEqual(updater.verify_archive_sha256(archive_path, parsed), parsed)

    def test_windows_build_hardening_sha256_safe_extract_and_bounded_launcher(self):
        # 1. download_cached SHA-256 verification
        data = b"embed-python-bytes"
        good_hash = _sha256_bytes(data)
        dest = self.root / "embed.zip"

        class _FakeResp(io.BytesIO):
            def __enter__(self):
                return self
            def __exit__(self, *a):
                self.close()

        with patch("urllib.request.urlopen", side_effect=lambda *a, **k: _FakeResp(data)):
            build_windows.download_cached("https://example.invalid/embed.zip", dest, "Test", expected_sha256=good_hash)
            self.assertEqual(dest.read_bytes(), data)

        # Bad SHA-256 rejects and deletes .part
        bad_dest = self.root / "bad_embed.zip"
        with patch("urllib.request.urlopen", side_effect=lambda *a, **k: _FakeResp(data)):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                build_windows.download_cached("https://example.invalid/embed.zip", bad_dest, "Test", expected_sha256="1" * 64)
        self.assertFalse(bad_dest.exists())
        self.assertFalse(bad_dest.with_suffix(".zip.part").exists())

        # 2. safe_extract_zip blocks Zip-Slip
        evil_zip = self.root / "evil_py.zip"
        with zipfile.ZipFile(evil_zip, "w") as zf:
            zf.writestr("../escape.dll", b"bad")
        with self.assertRaises(ValueError):
            build_windows.safe_extract_zip(evil_zip, self.root / "py_out")

        # 3. launcher.c uses bounded append_wstr, no unbounded lstrcatW
        self.assertNotIn("lstrcatW", build_windows._WINDOWS_LAUNCHER_C)
        self.assertIn("append_wstr", build_windows._WINDOWS_LAUNCHER_C)
        self.assertNotIn("master-latest", build_windows.FFMPEG_WIN_URL)

    def test_requirements_split_build_tools_out_of_runtime(self):
        proj = build_linux.PROJECT_ROOT
        runtime_req = (proj / "requirements.txt").read_text(encoding="utf-8")
        build_req = (proj / "requirements-build.txt").read_text(encoding="utf-8")
        self.assertNotIn("PyInstaller", runtime_req)
        self.assertNotIn("ziglang", runtime_req)
        self.assertIn("-r requirements.txt", build_req)
        self.assertIn("PyInstaller", build_req)
        self.assertIn("ziglang", build_req)

    def test_release_check_detects_new_private_files_and_stray_bytecode(self):
        rel = self.root / "AniBase v1.7.0"
        rel.mkdir()
        (rel / release_check.EXE_NAME).write_bytes(b"ok")

        with patch.object(release_check, "RELEASES_DIR", self.root):
            msg = release_check.check_no_private_runtime_files()
            self.assertIn("no private runtime files", msg)

            for leaked_name in ("mal_auth.json", ".vault_key", "library.db-wal", "version_state.json"):
                leaked = rel / leaked_name
                leaked.write_text("secret", encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, leaked_name.replace(".", r"\.")):
                    release_check.check_no_private_runtime_files()
                leaked.unlink()

            pyc_dir = rel / "anibase" / "__pycache__"
            pyc_dir.mkdir(parents=True)
            (pyc_dir / "x.pyc").write_bytes(b"pyc")
            with self.assertRaisesRegex(RuntimeError, "bytecode"):
                release_check.check_no_private_runtime_files()


if __name__ == "__main__":
    unittest.main()
