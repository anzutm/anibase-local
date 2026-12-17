import hashlib
import io
import os
import stat
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from anibase import utils as _utils
from anibase.desktop import updater as _updater
from scripts import build_arch_linux as build
from scripts import release_check


class TestArchLinuxBuildM6(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.root = Path(self.tmp_dir.name)
        _utils._BUNDLED_MEDIA_TOOL_PROBE_CACHE.clear()

    def test_no_github_remote_ci_and_all_platforms_uses_local_windows_builder(self):
        self.assertFalse(hasattr(build, "build_remote_platform_zip"))
        self.assertFalse(hasattr(build, "_find_matching_ci_run"))
        src = (build.PROJECT_ROOT / "scripts" / "build_arch_linux.py").read_text(encoding="utf-8")
        self.assertNotIn("workflow_dispatch", src)
        self.assertNotIn("--force-remote", src)
        self.assertNotIn("build-release.yml", src)

        fake_win = self.root / "AniBase-v1.7.0-win64.zip"
        with patch("scripts.build_windows.build_windows_portable", return_value=fake_win) as mock_win, \
             patch("scripts.build_arch_linux.os.name", "posix"):
            result = build.build_local_windows_zip("v1.7.0")
        self.assertEqual(result, fake_win)
        mock_win.assert_called_once_with("v1.7.0")

    def test_allow_python_flag_propagates_through_preflight_on_python_314(self):
        with patch.object(build.sys, "version_info", (3, 14, 10)), \
             patch.dict(os.environ, {}, clear=False), \
             patch.object(build.sys, "argv", ["build.py", "--check", "--source-only", "--allow-python"]):
            os.environ.pop("ANIBASE_ALLOW_BUILD_PYTHON", None)
            self.assertEqual(build.main(), 0)

    def test_required_assets_covers_all_templates_css_and_js(self):
        req = set(build.REQUIRED_ASSETS)
        actual = set()
        for rel_root in ("templates", "static/css", "static/js"):
            for item in (build.PROJECT_ROOT / rel_root).rglob("*"):
                if item.is_file():
                    actual.add(item.relative_to(build.PROJECT_ROOT).as_posix())
        self.assertEqual(sorted(actual - req), [])

    def test_bundle_media_tools_excludes_python_zenity_and_vlc_wrappers(self):
        rel = self.root / "release"
        rel.mkdir()
        fake_ffmpeg = self.root / "sys_ffmpeg"
        fake_ffprobe = self.root / "sys_ffprobe"
        fake_ffmpeg.write_bytes(b"#!/bin/sh\necho ffmpeg\n")
        fake_ffprobe.write_bytes(b"#!/bin/sh\necho ffprobe\n")
        fake_ffmpeg.chmod(0o755)
        fake_ffprobe.chmod(0o755)

        def fake_find(name):
            if name == "ffmpeg":
                return fake_ffmpeg
            if name == "ffprobe":
                return fake_ffprobe
            raise FileNotFoundError(name)

        with patch.object(build, "find_media_tool", side_effect=fake_find), \
             patch.object(build, "is_binary_dynamically_linked_to_ffmpeg", return_value=False):
            build.bundle_media_tools(rel, use_system_ffmpeg=True)

        suffix = ".exe" if os.name == "nt" else ""
        self.assertTrue((rel / "tools" / f"ffmpeg{suffix}").is_file())
        self.assertTrue((rel / "tools" / f"ffprobe{suffix}").is_file())
        self.assertFalse((rel / "tools" / "zenity").exists())
        self.assertFalse((rel / "tools" / "vlc").exists())

    def test_static_linux_ffmpeg_download_sha256_and_safe_tar_extract(self):
        # Build a mock tar.gz containing ffmpeg, ffprobe, LICENSE, and a tar-slip entry
        tar_buf = io.BytesIO()
        with tarfile.open(fileobj=tar_buf, mode="w:gz") as tf:
            for arcname, content in (
                ("ffmpeg-7.1/bin/ffmpeg", b"#!/bin/sh\necho static-ffmpeg\n"),
                ("ffmpeg-7.1/bin/ffprobe", b"#!/bin/sh\necho static-ffprobe\n"),
                ("ffmpeg-7.1/LICENSE.txt", b"GPLv3"),
                ("../escape.sh", b"evil"),
            ):
                ti = tarfile.TarInfo(arcname)
                ti.size = len(content)
                tf.addfile(ti, io.BytesIO(content))
        tar_bytes = tar_buf.getvalue()
        good_sha = hashlib.sha256(tar_bytes).hexdigest().lower()

        class _FakeResp(io.BytesIO):
            def __enter__(self):
                return self
            def __exit__(self, *a):
                self.close()

        cache_dir = self.root / "linux_cache"
        with patch("urllib.request.urlopen", side_effect=lambda *a, **k: _FakeResp(tar_bytes)):
            # Bad hash fails and cleans .part
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                build.download_static_linux_ffmpeg(
                    cache_dir=cache_dir,
                    url="https://example.invalid/ffmpeg-n7.1.tar.gz",
                    expected_sha256="0" * 64,
                )
            self.assertFalse((cache_dir / "ffmpeg-n7.1.tar.gz").exists())
            self.assertFalse((cache_dir / "ffmpeg-n7.1.tar.gz.part").exists())

            # Good hash succeeds
            downloaded = build.download_static_linux_ffmpeg(
                cache_dir=cache_dir,
                url="https://example.invalid/ffmpeg-n7.1.tar.gz",
                expected_sha256=good_sha,
            )
            self.assertTrue(downloaded.is_file())

        tools_out = self.root / "extracted_tools"
        build.extract_linux_ffmpeg_tarball(downloaded, tools_out)
        self.assertTrue((tools_out / "ffmpeg").is_file())
        self.assertTrue((tools_out / "ffprobe").is_file())
        self.assertTrue((tools_out / "FFMPEG_LICENSE.txt").is_file())
        self.assertFalse((self.root / "escape.sh").exists())
        if os.name != "nt":
            self.assertTrue(os.access(tools_out / "ffmpeg", os.X_OK))

    def test_get_media_tool_path_falls_back_to_system_when_bundled_binary_fails(self):
        if os.name == "nt":
            self.skipTest("Linux-specific dynamic shared-library fallback test")
        app_dir = self.root / "frozen_app"
        tools_dir = app_dir / "tools"
        tools_dir.mkdir(parents=True)

        broken_ffmpeg = tools_dir / "ffmpeg"
        broken_ffmpeg.write_text("#!/bin/sh\nexit 127\n", encoding="utf-8")
        broken_ffmpeg.chmod(0o755)

        good_ffprobe = tools_dir / "ffprobe"
        good_ffprobe.write_text("#!/bin/sh\necho ok\nexit 0\n", encoding="utf-8")
        good_ffprobe.chmod(0o755)

        with patch.object(_utils.sys, "frozen", True, create=True), \
             patch.object(_utils, "get_application_dir", return_value=str(app_dir)), \
             patch.object(_utils.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"):
            self.assertEqual(_utils.get_media_tool_path("ffmpeg"), "/usr/bin/ffmpeg")
            self.assertEqual(_utils.get_media_tool_path("ffprobe"), str(good_ffprobe))

    def test_copy_exe_release_preserves_symlinks_creates_desktop_installers_and_updater_compatible_zip(self):
        if os.name == "nt":
            self.skipTest("Linux symlink & mode preservation test")
        src = self.root / "dist_anibase"
        (src / "_internal").mkdir(parents=True)
        exe = src / "AniBase"
        exe.write_bytes(b"#!/bin/sh\nexit 0\n")
        exe.chmod(0o755)
        real_so = src / "_internal" / "libdemo.so.1.0"
        real_so.write_bytes(b"ELF-mock")
        link_so = src / "_internal" / "libdemo.so.1"
        os.symlink("libdemo.so.1.0", link_so)

        rel = self.root / "AniBase v1.7.0"
        with patch.object(build, "RELEASES_DIR", self.root), \
             patch.object(build, "_is_windows_host", return_value=False):
            build.copy_exe_release_files(src, rel)

        # Symlink preserved on disk (saves ~65 MB of duplicate Qt/ICU .so copies)
        self.assertTrue((rel / "_internal" / "libdemo.so.1").is_symlink())
        # Desktop installer scripts created with +x and absolute path resolution
        installer = rel / "install-desktop.sh"
        uninstaller = rel / "uninstall-desktop.sh"
        self.assertTrue(installer.is_file() and os.access(installer, os.X_OK))
        self.assertTrue(uninstaller.is_file() and os.access(uninstaller, os.X_OK))
        inst_text = installer.read_text(encoding="utf-8")
        self.assertIn('Exec="$INSTALL_DIR/AniBase"', inst_text)
        self.assertIn("Icon=$INSTALL_DIR/anibase.png", inst_text)

        # Archive ZIP preserves +x on AniBase/install-desktop.sh and contains ZERO S_IFLNK entries
        with patch.object(build, "RELEASES_DIR", self.root):
            zip_path = build.create_release_archive(rel, "v1.7.0", archive_format="zip", platform_name="arch-linux-x86_64")

        with zipfile.ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                unix_type = (info.external_attr >> 16) & 0o170000
                self.assertNotEqual(unix_type, stat.S_IFLNK)
            anibase_info = zf.getinfo("AniBase v1.7.0/AniBase")
            self.assertTrue(((anibase_info.external_attr >> 16) & 0o111) != 0)

        # Must extract cleanly with hardened updater.safe_extract_update_zip()
        extracted = _updater.safe_extract_update_zip(str(zip_path), str(self.root / "upd_stage"), is_windows=False)
        self.assertTrue((extracted / "AniBase").is_file())

    def test_verify_linux_release_binaries_and_release_check_checksums(self):
        if os.name == "nt":
            self.skipTest("Linux binary verification test")
        rel = self.root / "AniBase v1.7.0"
        (rel / "tools").mkdir(parents=True)
        exe = rel / "AniBase"
        exe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        exe.chmod(0o755)
        for tool in ("ffmpeg", "ffprobe"):
            p = rel / "tools" / tool
            p.write_text("#!/bin/sh\necho ok\nexit 0\n", encoding="utf-8")
            p.chmod(0o755)

        summary = build.verify_linux_release_binaries(rel)
        self.assertIn("verified", summary)

        # Stray Python wrapper tools/zenity must fail verification
        stray = rel / "tools" / "zenity"
        stray.write_text("#!/usr/bin/env python3\nprint('hi')\n", encoding="utf-8")
        stray.chmod(0o755)
        with self.assertRaisesRegex(RuntimeError, "Python wrapper"):
            build.verify_linux_release_binaries(rel)
        stray.unlink()

        # Checksum verification in release_check.py
        with patch.object(build, "RELEASES_DIR", self.root), \
             patch.object(release_check, "RELEASES_DIR", self.root):
            zip_path = build.create_release_archive(rel, "v1.7.0", archive_format="zip", platform_name="arch-linux-x86_64")
            self.assertIn("SHA256SUMS.txt", release_check.check_release_checksums())
            (self.root / "SHA256SUMS.txt").unlink()
            with self.assertRaises(FileNotFoundError):
                release_check.check_release_checksums()
            self.assertTrue(zip_path.is_file())


if __name__ == "__main__":
    unittest.main()
