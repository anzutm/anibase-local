import json
import os
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from anibase import utils as _utils
from anibase.desktop import shell as _shell
from anibase.desktop import updater as _updater
from scripts import build_arch_linux as base_build
from scripts import build_windows


class TestWindowsBuildM7(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.root = Path(self.tmp_dir.name)
        _utils._BUNDLED_MEDIA_TOOL_PROBE_CACHE.clear()

    def test_windows_portable_runtime_detects_tools_and_registers_anibase_exe_startup(self):
        app_dir = self.root / "AniBase_Win"
        (app_dir / "python").mkdir(parents=True)
        (app_dir / "tools").mkdir(parents=True)
        anibase_exe = app_dir / "AniBase.exe"
        anibase_exe.write_bytes(b"MZ-fake")
        pythonw = app_dir / "python" / "pythonw.exe"
        pythonw.write_bytes(b"MZ-pyw")
        ffmpeg_exe = app_dir / "tools" / "ffmpeg.exe"
        ffmpeg_exe.write_bytes(b"MZ-ff")

        with patch.object(_utils.os, "name", "nt"), \
             patch.object(_utils.sys, "frozen", False, create=True), \
             patch.object(_utils, "get_application_dir", return_value=str(app_dir)), \
             patch.dict(os.environ, {"ANIBASE_PORTABLE_EXE": str(anibase_exe)}, clear=False):
            self.assertTrue(_utils.is_windows_portable_install())
            self.assertEqual(_utils.get_media_tool_path("ffmpeg"), str(ffmpeg_exe))
            self.assertEqual(_shell.get_windows_startup_command(), f'"{anibase_exe}"')

        # Even without ANIBASE_PORTABLE_EXE env, AniBase.exe + python/pythonw.exe still detected
        with patch.object(_utils.os, "name", "nt"), \
             patch.object(_utils.sys, "frozen", False, create=True), \
             patch.object(_utils, "get_application_dir", return_value=str(app_dir)), \
             patch.dict(os.environ, {"ANIBASE_PORTABLE_EXE": ""}, clear=False):
            self.assertTrue(_utils.is_windows_portable_install())
            self.assertEqual(_utils.get_media_tool_path("ffmpeg"), str(ffmpeg_exe))
            self.assertEqual(_shell.get_windows_startup_command(), f'"{anibase_exe}"')

    def test_launcher_c_sets_utf8_portable_env_and_compiles_valid_pe_with_zig(self):
        self.assertIn('SetEnvironmentVariableW(L"PYTHONUTF8", L"1")', build_windows._WINDOWS_LAUNCHER_C)
        self.assertIn('SetEnvironmentVariableW(L"ANIBASE_PORTABLE_EXE", exe_path)', build_windows._WINDOWS_LAUNCHER_C)
        self.assertIn("GetLastError()", build_windows._WINDOWS_LAUNCHER_C)
        self.assertNotIn("lstrcatW", build_windows._WINDOWS_LAUNCHER_C)

        # Actually cross-compile AniBase.exe into isolated temp dir to verify C syntax & linking!
        out_exe = self.root / "AniBase.exe"
        build_windows.compile_windows_launcher_exe(out_exe, "v1.6.0")
        self.assertTrue(out_exe.is_file())
        self.assertGreater(out_exe.stat().st_size, 4096)
        self.assertEqual(out_exe.read_bytes()[:2], b"MZ")

    def test_extract_windows_ffmpeg_includes_license_and_blocks_traversal(self):
        ff_zip = self.root / "ffmpeg-7.1.1-essentials_build.zip"
        with zipfile.ZipFile(ff_zip, "w") as zf:
            zf.writestr("ffmpeg-7.1.1/bin/ffmpeg.exe", b"MZ-ffmpeg")
            zf.writestr("ffmpeg-7.1.1/bin/ffprobe.exe", b"MZ-ffprobe")
            zf.writestr("ffmpeg-7.1.1/LICENSE", b"GNU GENERAL PUBLIC LICENSE Version 3")
            zf.writestr("../escape.exe", b"evil")

        tools_out = self.root / "tools"
        build_windows.extract_windows_ffmpeg(ff_zip, tools_out)
        self.assertEqual((tools_out / "ffmpeg.exe").read_bytes(), b"MZ-ffmpeg")
        self.assertEqual((tools_out / "ffprobe.exe").read_bytes(), b"MZ-ffprobe")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", (tools_out / "FFMPEG_LICENSE.txt").read_text(encoding="utf-8"))
        self.assertFalse((self.root / "escape.exe").exists())

    def test_prune_windows_pyside6_removes_dead_bloat_and_keeps_opengl32sw(self):
        sp = self.root / "site-packages"
        (sp / "PySide6" / "resources").mkdir(parents=True)
        (sp / "PySide6" / "metatypes").mkdir(parents=True)
        (sp / "shiboken6").mkdir(parents=True)
        (sp / "webview" / "lib" / "runtimes" / "win-x64" / "native").mkdir(parents=True)
        (sp / "webview" / "lib" / "runtimes" / "win-arm64" / "native").mkdir(parents=True)
        (sp / "webview" / "lib" / "runtimes" / "win-x86" / "native").mkdir(parents=True)
        (sp / "clr_loader" / "ffi" / "dlls" / "amd64").mkdir(parents=True)
        (sp / "clr_loader" / "ffi" / "dlls" / "x86").mkdir(parents=True)

        # Must be KEPT (pywebview edgechromium.py checks all 3 WebView2 runtime arches at import time)
        keep_files = [
            sp / "PySide6" / "opengl32sw.dll",
            sp / "PySide6" / "Qt6Core.dll",
            sp / "webview" / "lib" / "runtimes" / "win-x64" / "native" / "WebView2Loader.dll",
            sp / "webview" / "lib" / "runtimes" / "win-arm64" / "native" / "WebView2Loader.dll",
            sp / "webview" / "lib" / "runtimes" / "win-x86" / "native" / "WebView2Loader.dll",
            sp / "clr_loader" / "ffi" / "dlls" / "amd64" / "ClrLoader.dll",
        ]
        # Must be PRUNED
        drop_files = [
            sp / "PySide6" / "qmlls.exe",
            sp / "PySide6" / "Qt6LabsStyleKit.dll",
            sp / "PySide6" / "resources" / "icudtl.dat",
            sp / "PySide6" / "metatypes" / "qt6quick_metatypes.json",
            sp / "PySide6" / "QtCore.pyi",
            sp / "shiboken6" / "Shiboken.pyi",
            sp / "clr_loader" / "ffi" / "dlls" / "x86" / "ClrLoader.dll",
            sp / "clr_loader" / "ffi" / "dlls" / "amd64" / "ClrLoader.pdb",
        ]
        for f in keep_files + drop_files:
            f.write_bytes(b"data")

        build_windows.prune_windows_pyside6(sp)

        for f in keep_files:
            self.assertTrue(f.is_file(), f"Should keep {f}")
        for f in drop_files:
            self.assertFalse(f.exists(), f"Should prune {f}")

    def test_wheel_cache_manifest_reuses_matching_wheels_and_refresh_redownloads(self):
        wheels_dir = self.root / "wheels"
        wheels_dir.mkdir()
        (wheels_dir / "demo-1.0-py3-none-any.whl").write_bytes(b"whl")
        (wheels_dir / "wheels-manifest.json").write_text(
            json.dumps({"spec_hash": build_windows._windows_wheels_spec_hash(), "wheel_count": 1}),
            encoding="utf-8",
        )

        # Matching manifest skips pip calls
        with patch.object(build_windows.subprocess, "run") as mock_run:
            build_windows.fetch_windows_wheels(wheels_dir, refresh=False)
            mock_run.assert_not_called()

        # refresh=True invokes pip download/wheel
        with patch.object(build_windows.subprocess, "run") as mock_run:
            build_windows.fetch_windows_wheels(wheels_dir, refresh=True)
            self.assertEqual(mock_run.call_count, 3)

    def test_verify_windows_site_packages_and_safe_unpack_blocks_symlinks(self):
        sp = self.root / "sp"
        sp.mkdir()
        for pkg in build_windows.REQUIRED_WINDOWS_SITE_PACKAGES:
            (sp / pkg).mkdir()
        build_windows.verify_windows_site_packages(sp)

        (sp / "proxy_tools").rmdir()
        with self.assertRaisesRegex(RuntimeError, "proxy_tools"):
            build_windows.verify_windows_site_packages(sp)

        # Symlink wheel must be rejected by unpack_wheels -> safe_extract_zip
        wdir = self.root / "evil_wheels"
        wdir.mkdir()
        evil_whl = wdir / "evil-1.0-py3-none-any.whl"
        with zipfile.ZipFile(evil_whl, "w") as zf:
            info = zipfile.ZipInfo("evil/link.py")
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(info, "/etc/passwd")
        with self.assertRaisesRegex(ValueError, "Symlink"):
            build_windows.unpack_wheels(wdir, self.root / "sp_out")

    def test_validate_windows_release_zip_and_updater_end_to_end_compatibility(self):
        good_zip = self.root / "AniBase-v1.6.0-win64.zip"
        with zipfile.ZipFile(good_zip, "w") as zf:
            zf.writestr("AniBase v1.6.0/AniBase.exe", b"MZ-valid-pe")
            zf.writestr("AniBase v1.6.0/tray_ui.py", b"print('tray')")
            zf.writestr("AniBase v1.6.0/main.py", b"print('main')")
            zf.writestr("AniBase v1.6.0/anibase/constants.py", 'APP_VERSION = "1.6.0"\n')
            zf.writestr("AniBase v1.6.0/python/pythonw.exe", b"MZ-pyw")
            zf.writestr("AniBase v1.6.0/python/python312._pth", b"python312.zip\r\n.\r\n..\r\nLib\\site-packages\r\nimport site\r\n")
            zf.writestr("AniBase v1.6.0/tools/ffmpeg.exe", b"MZ-ff")
            zf.writestr("AniBase v1.6.0/tools/ffprobe.exe", b"MZ-fp")
            zf.writestr("AniBase v1.6.0/tools/FFMPEG_LICENSE.txt", b"GPLv3")

        build_windows.validate_windows_release_zip(good_zip)
        manifest_path = base_build.write_release_sha256_manifest(good_zip)
        expected_hash = _updater.parse_sha256_manifest(manifest_path.read_text(encoding="utf-8"), good_zip.name)
        self.assertEqual(_updater.verify_archive_sha256(good_zip, expected_hash), expected_hash)
        extracted = _updater.safe_extract_update_zip(str(good_zip), str(self.root / "win_stage"), is_windows=True)
        self.assertTrue((extracted / "AniBase.exe").is_file())

        mismatched_zip = self.root / "mismatched.zip"
        with zipfile.ZipFile(good_zip) as source, zipfile.ZipFile(mismatched_zip, "w") as target:
            for name in source.namelist():
                payload = b'APP_VERSION = "2.0.0"\n' if name.endswith("/constants.py") else source.read(name)
                target.writestr(name, payload)
        with self.assertRaisesRegex(RuntimeError, "runtime version"):
            build_windows.validate_windows_release_zip(mismatched_zip)

        # Missing FFMPEG_LICENSE.txt fails
        no_lic = self.root / "no_lic.zip"
        with zipfile.ZipFile(no_lic, "w") as zf:
            zf.writestr("AniBase v1.6.0/AniBase.exe", b"MZ")
            zf.writestr("AniBase v1.6.0/tray_ui.py", b"x")
            zf.writestr("AniBase v1.6.0/main.py", b"x")
            zf.writestr("AniBase v1.6.0/python/pythonw.exe", b"MZ")
            zf.writestr("AniBase v1.6.0/python/python312._pth", b"Lib\\site-packages\r\nimport site\r\n")
            zf.writestr("AniBase v1.6.0/tools/ffmpeg.exe", b"MZ")
            zf.writestr("AniBase v1.6.0/tools/ffprobe.exe", b"MZ")
        with self.assertRaisesRegex(RuntimeError, "ffmpeg_license.txt"):
            build_windows.validate_windows_release_zip(no_lic)

        # Invalid PE header fails
        bad_pe = self.root / "bad_pe.zip"
        with zipfile.ZipFile(bad_pe, "w") as zf:
            zf.writestr("AniBase v1.6.0/AniBase.exe", b"NOT-A-PE")
            zf.writestr("AniBase v1.6.0/tray_ui.py", b"x")
            zf.writestr("AniBase v1.6.0/main.py", b"x")
            zf.writestr("AniBase v1.6.0/python/pythonw.exe", b"MZ")
            zf.writestr("AniBase v1.6.0/python/python312._pth", b"Lib\\site-packages\r\nimport site\r\n")
            zf.writestr("AniBase v1.6.0/tools/ffmpeg.exe", b"MZ")
            zf.writestr("AniBase v1.6.0/tools/ffprobe.exe", b"MZ")
            zf.writestr("AniBase v1.6.0/tools/FFMPEG_LICENSE.txt", b"GPLv3")
        with self.assertRaisesRegex(RuntimeError, "PE"):
            build_windows.validate_windows_release_zip(bad_pe)

        # Verify README-WINDOWS.txt in build_windows.py is English-only (no Indonesian copy)
        src = (base_build.PROJECT_ROOT / "scripts" / "build_windows.py").read_text(encoding="utf-8")
        self.assertNotIn("Tidak perlu install Python", src)

    def test_validate_windows_release_zip_accepts_crlf_constants_version(self):
        crlf_zip = self.root / "AniBase-v2.0.0-win64.zip"
        with zipfile.ZipFile(crlf_zip, "w") as zf:
            zf.writestr("AniBase v2.0.0/AniBase.exe", b"MZ\x90\x00")
            zf.writestr("AniBase v2.0.0/tray_ui.py", b"print('tray')\n")
            zf.writestr("AniBase v2.0.0/main.py", b"print('main')\n")
            zf.writestr("AniBase v2.0.0/anibase/constants.py", b'APP_VERSION = "2.0.0"\r\n')
            zf.writestr("AniBase v2.0.0/python/pythonw.exe", b"MZ\x90\x00")
            zf.writestr("AniBase v2.0.0/python/python312._pth", b"python312.zip\r\nLib\\site-packages\r\nimport site\r\n")
            zf.writestr("AniBase v2.0.0/tools/ffmpeg.exe", b"MZ\x90\x00")
            zf.writestr("AniBase v2.0.0/tools/ffprobe.exe", b"MZ\x90\x00")
            zf.writestr("AniBase v2.0.0/tools/FFMPEG_LICENSE.txt", b"GPLv3\n")
        build_windows.validate_windows_release_zip(crlf_zip)


if __name__ == "__main__":
    unittest.main()
