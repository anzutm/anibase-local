import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from scripts import build_arch_linux as build


class BuildPythonVersionTests(unittest.TestCase):
    def test_python_312_is_supported(self):
        build.ensure_supported_build_python((3, 12, 0))
        build.ensure_supported_build_python((3, 12, 9))

    def test_older_python_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, r"Python 3\.12\.x"):
            build.ensure_supported_build_python((3, 11, 9))

    def test_newer_unvalidated_python_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, r"Python 3\.12\.x"):
            build.ensure_supported_build_python((3, 13, 0))


class BuildPackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def make_assets(self, root):
        for name in build.REQUIRED_ASSETS:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            content = b'\x00asm\x01\x00\x00\x00' if path.suffix == '.wasm' else b'wOF2font' if path.suffix == '.woff2' else b'asset'
            path.write_bytes(content)

    def test_missing_renderer_fails_before_build(self):
        self.make_assets(self.root)
        (self.root / 'static/vendor/subtitles-octopus/subtitles-octopus-worker.wasm').unlink()
        with self.assertRaisesRegex(FileNotFoundError, 'worker.wasm'):
            build.validate_assets(self.root)

    def test_html_download_instead_of_font_is_rejected(self):
        self.make_assets(self.root)
        (self.root / 'static/vendor/subtitles-octopus/InterVariable.woff2').write_bytes(b'<html>Error</html>')
        with self.assertRaisesRegex(ValueError, 'InterVariable'):
            build.validate_assets(self.root)

    def test_stale_packaged_asset_is_rejected(self):
        source = self.root / 'source'
        release = self.root / 'release'
        self.make_assets(source)
        self.make_assets(release / '_internal')
        with patch.object(build, 'PROJECT_ROOT', source):
            build.validate_packaged_assets(release)
            (release / '_internal/static/js/home-motion.js').write_bytes(b'old script')
            with self.assertRaisesRegex(ValueError, 'home-motion.js'):
                build.validate_packaged_assets(release)

    def test_source_package_assets_use_root_directory(self):
        self.make_assets(self.root)
        with patch.object(build, 'PROJECT_ROOT', self.root):
            build.validate_packaged_assets(self.root, executable=False)

    def test_source_release_includes_dev_setup_scripts_from_scripts_dir(self):
        scripts_dir = self.root / 'scripts'
        scripts_dir.mkdir()
        (scripts_dir / 'setup_dev.sh').write_text('#!/usr/bin/env bash\n', encoding='utf-8')
        (scripts_dir / 'setup_dev.ps1').write_text('# setup\n', encoding='utf-8')
        release = self.root / 'releases' / 'test'
        with patch.object(build, 'PROJECT_ROOT', self.root), \
             patch.object(build, 'RELEASES_DIR', self.root / 'releases'):
            build.create_platform_source_release(release, target_os='all')
        self.assertTrue((release / 'setup_dev.sh').is_file())
        self.assertTrue((release / 'setup_dev.ps1').is_file())

    def test_preflight_failure_does_not_clean_outputs(self):
        with patch.object(build, 'preflight', side_effect=FileNotFoundError('ffprobe')), \
             patch.object(build, 'remove_path') as remove, \
             patch.object(build, 'run_pyinstaller') as compile_app:
            with self.assertRaises(FileNotFoundError):
                build.build_exe_release(self.root / 'release')
            remove.assert_not_called()
            compile_app.assert_not_called()

    def test_output_cleanup_rejects_root_and_outside_paths(self):
        output = self.root / 'build'
        child = output / 'AniBase'
        child.mkdir(parents=True)
        with patch.object(build, 'BUILD_DIR', output):
            for forbidden in (output, self.root):
                with self.assertRaises(ValueError):
                    build.remove_path(forbidden)
            build.remove_path(child)
            self.assertTrue(output.is_dir())

    def test_pyinstaller_command_has_explicit_resource_and_work_paths(self):
        # No compiler or build process is executed.
        with patch.object(build, "BUILD_DIR", self.root / "build"), \
             patch.object(build.subprocess, 'run') as run:
            build.run_pyinstaller('v1.4.0')
        command = run.call_args.args[0]
        self.assertEqual(command[command.index('--contents-directory') + 1], '_internal')
        self.assertEqual(command[command.index('--workpath') + 1], str(self.root / 'build' / build.APP_NAME))
        self.assertEqual(command[command.index('--specpath') + 1], str(self.root / 'build' / build.APP_NAME))
        self.assertIn(f"{build.PROJECT_ROOT / 'static'}{build.os.pathsep}static", command)
        self.assertIn("webview", command)
        if build.os.name == "nt":
            self.assertIn("pythonnet", command)
            self.assertIn("clr_loader", command)
            version_file = Path(command[command.index('--version-file') + 1])
            self.assertIn("StringStruct('CompanyName', 'Anzutm')", version_file.read_text(encoding='utf-8'))
            self.assertIn("StringStruct('ProductVersion', '1.4.0')", version_file.read_text(encoding='utf-8'))
        else:
            self.assertIn("PySide6", command)
            self.assertIn("PySide6.QtWebEngineCore", command)
        self.assertEqual(command[-1], str(build.PROJECT_ROOT / build.ENTRYPOINT))

    def test_check_mode_never_builds_or_cleans(self):
        with patch.object(build.sys, 'argv', ['build.py', '--check']), \
             patch.object(build, 'ensure_supported_build_python'), \
             patch.object(build, 'preflight') as preflight, \
             patch.object(build, 'build_exe_release') as compile_app, \
             patch.object(build, 'create_source_release') as source, \
             patch.object(build, 'remove_path') as remove:
            self.assertEqual(build.main(), 0)
            preflight.assert_called_once_with(source_only=False)
            compile_app.assert_not_called()
            source.assert_not_called()
            remove.assert_not_called()

    def test_release_modes_are_mutually_exclusive(self):
        with patch.object(build.sys, 'argv', ['build.py', '--source-only', '--exe-only']):
            with self.assertRaises(SystemExit) as result:
                build.main()
            self.assertEqual(result.exception.code, 2)

    def test_version_rejects_windows_trailing_dot_and_control_characters(self):
        for version in ('1.2.', '1.2\n3', '../outside'):
            with self.assertRaises(ValueError):
                build.normalize_version(version)

    def test_windows_rename_denied_falls_back_to_copy(self):
        staged = self.root / '.staging' / 'AniBase'
        target = self.root / 'AniBase v1.3.4'
        staged.mkdir(parents=True)
        (staged / 'app.txt').write_bytes(b'new release')
        with patch.object(build, 'RELEASES_DIR', self.root), \
             patch.object(Path, 'rename', side_effect=PermissionError(13, 'Access is denied')) as rename, \
             patch.object(build.time, 'sleep'):
            build.publish_release(staged, target)
        self.assertEqual(rename.call_count, 4)
        self.assertEqual((target / 'app.txt').read_bytes(), b'new release')
        self.assertEqual((staged / 'app.txt').read_bytes(), b'new release')

    def test_failed_copy_restores_previous_release_and_preserves_staging(self):
        staged = self.root / '.staging' / 'AniBase'
        target = self.root / 'AniBase v1.3.4'
        staged.mkdir(parents=True)
        target.mkdir()
        (staged / 'app.txt').write_bytes(b'new release')
        (target / 'app.txt').write_bytes(b'previous release')
        original_rename = Path.rename
        def rename(path, destination):
            if path == staged:
                raise PermissionError(13, 'Access is denied')
            return original_rename(path, destination)
        def failed_copy(source, destination):
            destination.mkdir()
            (destination / 'partial.txt').write_bytes(b'incomplete')
            raise OSError('Copy failed')
        with patch.object(build, 'RELEASES_DIR', self.root), \
             patch.object(Path, 'rename', rename), \
             patch.object(build.time, 'sleep'), \
             patch.object(build.shutil, 'copytree', side_effect=failed_copy):
            with self.assertRaisesRegex(OSError, 'Copy failed'):
                build.publish_release(staged, target)
        self.assertEqual((target / 'app.txt').read_bytes(), b'previous release')
        self.assertFalse((target / 'partial.txt').exists())
        self.assertTrue((staged / 'app.txt').is_file())

    def test_locked_existing_release_is_not_deleted(self):
        staged = self.root / '.staging' / 'AniBase'
        target = self.root / 'AniBase v1.3.4'
        staged.mkdir(parents=True)
        target.mkdir()
        (target / 'app.txt').write_bytes(b'previous release')
        with patch.object(build, 'RELEASES_DIR', self.root), \
             patch.object(Path, 'rename', side_effect=PermissionError(13, 'Access is denied')), \
             patch.object(build.time, 'sleep'):
            with self.assertRaises(PermissionError):
                build.publish_release(staged, target)
        self.assertEqual((target / 'app.txt').read_bytes(), b'previous release')
        self.assertTrue(staged.is_dir())

    def test_publication_rejects_paths_outside_releases(self):
        with patch.object(build, 'RELEASES_DIR', self.root / 'releases'):
            with self.assertRaises(ValueError):
                build.publish_release(self.root / 'staged', self.root / 'releases' / 'target')

    def test_package_existing_check_does_not_compile_or_copy(self):
        with patch.object(build.sys, 'argv', ['build.py', '--package-existing', '--check']), \
             patch.object(build, 'ensure_supported_build_python'), \
             patch.object(build, 'preflight') as preflight, \
             patch.object(build, 'validate_existing_build') as validate, \
             patch.object(build, 'run_pyinstaller') as compile_app, \
             patch.object(build, 'copy_exe_release_files') as copy:
            self.assertEqual(build.main(), 0)
            preflight.assert_called_once_with(source_only=True)
            validate.assert_called_once_with()
            compile_app.assert_not_called()
            copy.assert_not_called()

    def test_make_desktop_entry_format(self):
        entry_exe = build.make_desktop_entry(executable=True)
        self.assertIn("[Desktop Entry]", entry_exe)
        self.assertIn("Name=AniBase", entry_exe)
        self.assertIn('Exec="AniBase"', entry_exe)
        self.assertIn("Categories=AudioVideo;Video;Player;", entry_exe)
        self.assertIn("StartupWMClass=anibase", entry_exe)

        entry_src = build.make_desktop_entry(executable=False)
        self.assertIn("Exec=./run_tray.sh", entry_src)

    def test_create_source_release_includes_linux_launchers_and_desktop_entry(self):
        from anibase.utils import ico_to_png_bytes

        rel_dir = self.root / "source_release"
        with patch.object(build, "RELEASES_DIR", self.root):
            build.create_source_release(rel_dir)
        self.assertTrue((rel_dir / "run_server.bat").is_file())
        self.assertTrue((rel_dir / "run_tray.bat").is_file())
        self.assertTrue((rel_dir / "run_server.sh").is_file())
        self.assertTrue((rel_dir / "run_tray.sh").is_file())
        self.assertTrue((rel_dir / "anibase.desktop").is_file())
        self.assertTrue((rel_dir / "anibase.png").is_file())
        self.assertEqual(
            (rel_dir / "anibase.png").read_bytes(),
            ico_to_png_bytes(build.PROJECT_ROOT / "static" / "favicon.ico"),
        )

        sh_content = (rel_dir / "run_tray.sh").read_text(encoding="utf-8")
        self.assertIn("#!/usr/bin/env bash", sh_content)
        self.assertIn("python tray_ui.py", sh_content)

    def test_copy_exe_release_files_includes_desktop_entry(self):
        from anibase.utils import ico_to_png_bytes

        source = self.root / "source"
        source.mkdir()
        (source / "AniBase.exe").write_bytes(b"mock exe")
        rel_dir = self.root / "exe_release"
        with patch.object(build, "RELEASES_DIR", self.root), \
             patch.object(build, "_is_windows_host", return_value=False):
            build.copy_exe_release_files(source, rel_dir)
        self.assertTrue((rel_dir / "anibase.desktop").is_file())
        self.assertTrue((rel_dir / "anibase.png").is_file())
        self.assertEqual(
            (rel_dir / "anibase.png").read_bytes(),
            ico_to_png_bytes(build.PROJECT_ROOT / "static" / "favicon.ico"),
        )

        win_rel_dir = self.root / "win_exe_release"
        with patch.object(build, "RELEASES_DIR", self.root), \
             patch.object(build, "_is_windows_host", return_value=True):
            build.copy_exe_release_files(source, win_rel_dir)
        self.assertFalse((win_rel_dir / "anibase.desktop").exists())
        self.assertFalse((win_rel_dir / "anibase.png").exists())

    def test_pyinstaller_command_windows_options(self):
        with patch("scripts.build_arch_linux.os.name", "nt"), \
             patch.object(build, "BUILD_DIR", self.root / "build"), \
             patch.object(build.subprocess, "run") as run:
            build.run_pyinstaller("v1.5.5")
        command = run.call_args.args[0]
        self.assertIn("pythonnet", command)
        self.assertIn("clr_loader", command)
        self.assertIn("PySide6.QtWidgets", command)
        self.assertIn("PySide6.QtWebEngineCore", command)
        self.assertIn("numpy", command)
        self.assertNotIn("--additional-hooks-dir", command)
        self.assertEqual(
            command[command.index("--icon") + 1],
            str(build.PROJECT_ROOT / "static" / "favicon.ico"),
        )

    def test_pyinstaller_command_linux_options(self):
        with patch("scripts.build_arch_linux.os.name", "posix"), \
             patch.object(build, "BUILD_DIR", self.root / "build"), \
             patch.object(build.subprocess, "run") as run:
            build.run_pyinstaller("v1.5.3")
        command = run.call_args.args[0]
        self.assertNotIn("--version-file", command)
        self.assertNotIn("pythonnet", command)
        self.assertNotIn("clr_loader", command)
        self.assertNotIn("--collect-all", [c for i, c in enumerate(command[:-1]) if command[i + 1] == "PySide6"])
        self.assertIn("PySide6", command)
        self.assertIn("PySide6.QtWidgets", command)
        self.assertIn("PySide6.QtWebEngineCore", command)
        self.assertIn("numpy", command)
        self.assertIn("--additional-hooks-dir", command)
        hooks_dir = Path(command[command.index("--additional-hooks-dir") + 1])
        gtk_hook = hooks_dir / "hook-gi.repository.Gtk.py"
        webkit_hook = hooks_dir / "hook-gi.repository.WebKit2.py"
        soup_hook = hooks_dir / "hook-gi.repository.Soup.py"
        self.assertTrue(gtk_hook.is_file())
        self.assertTrue(webkit_hook.is_file())
        self.assertTrue(soup_hook.is_file())
        hook_src = gtk_hook.read_text(encoding="utf-8")
        self.assertIn("hicolor", hook_src)
        self.assertIn("Adwaita", hook_src)
        self.assertIn("WebKit2", webkit_hook.read_text(encoding="utf-8"))
        self.assertIn("webview", command)
        self.assertIn("anibase", command)
        self.assertEqual(
            command[command.index("--icon") + 1],
            str(build.PROJECT_ROOT / "static" / "favicon.ico"),
        )

    def test_default_version_uses_app_version(self):
        from anibase.constants import APP_VERSION
        self.assertEqual(build.default_version(), f"v{APP_VERSION}")

    def test_create_release_archive_gztar(self):
        import tarfile

        rel_dir = self.root / "AniBase v1.5.3"
        rel_dir.mkdir()
        (rel_dir / "test.txt").write_text("content", encoding="utf-8")
        with patch.object(build, "RELEASES_DIR", self.root):
            archive_path = build.create_release_archive(rel_dir, "v1.5.3", archive_format="gztar")
            self.assertTrue(archive_path.is_file())
            self.assertTrue(str(archive_path).endswith(".tar.gz"))
            with tarfile.open(archive_path, "r:gz") as tf:
                self.assertIn("AniBase v1.5.3/test.txt", tf.getnames())

    def test_create_release_archive_zip(self):
        import zipfile

        rel_dir = self.root / "AniBase v1.5.5"
        rel_dir.mkdir()
        (rel_dir / "test.txt").write_text("content", encoding="utf-8")
        with patch.object(build, "RELEASES_DIR", self.root):
            archive_path = build.create_release_archive(rel_dir, "v1.5.5", archive_format="zip", platform_name="win64")
            self.assertTrue(archive_path.is_file())
            self.assertTrue(str(archive_path).endswith("AniBase-v1.5.5-win64.zip"))
            with zipfile.ZipFile(archive_path, "r") as zf:
                self.assertIn("AniBase v1.5.5/test.txt", zf.namelist())

    def test_validate_remote_zip_archive_checks_binaries_and_secrets(self):
        import zipfile

        good_zip = self.root / "AniBase-v1.5.5-win64.zip"
        with zipfile.ZipFile(good_zip, "w") as zf:
            zf.writestr("AniBase v1.5.5/AniBase.exe", b"mz")
            zf.writestr("AniBase v1.5.5/tools/ffmpeg.exe", b"ff")
            zf.writestr("AniBase v1.5.5/tools/ffprobe.exe", b"fp")
        build.validate_remote_zip_archive(good_zip, "win64")

        missing_zip = self.root / "missing-win64.zip"
        with zipfile.ZipFile(missing_zip, "w") as zf:
            zf.writestr("AniBase v1.5.5/main.py", b"src")
        with self.assertRaisesRegex(RuntimeError, "AniBase.exe"):
            build.validate_remote_zip_archive(missing_zip, "win64")

        secret_zip = self.root / "secret-win64.zip"
        with zipfile.ZipFile(secret_zip, "w") as zf:
            zf.writestr("AniBase v1.5.5/AniBase.exe", b"mz")
            zf.writestr("AniBase v1.5.5/tools/ffmpeg.exe", b"ff")
            zf.writestr("AniBase v1.5.5/tools/ffprobe.exe", b"fp")
            zf.writestr("AniBase v1.5.5/settings.json", b"{}")
        with self.assertRaisesRegex(RuntimeError, "private runtime"):
            build.validate_remote_zip_archive(secret_zip, "win64")

    def test_extract_zip_safely_strips_wrapper_and_blocks_zip_slip(self):
        import zipfile

        rel_zip = self.root / "wrapped.zip"
        with zipfile.ZipFile(rel_zip, "w") as zf:
            zf.writestr("AniBase v1.5.5/AniBase.exe", b"exe-bytes")
            zf.writestr("AniBase v1.5.5/tools/ffmpeg.exe", b"ff-bytes")
        dest_dir = self.root / "Windows-AniBase-v1.5.5"
        with patch.object(build, "RELEASES_DIR", self.root):
            build.extract_zip_safely(rel_zip, dest_dir)
        self.assertEqual((dest_dir / "AniBase.exe").read_bytes(), b"exe-bytes")
        self.assertEqual((dest_dir / "tools" / "ffmpeg.exe").read_bytes(), b"ff-bytes")

        evil_zip = self.root / "evil.zip"
        with zipfile.ZipFile(evil_zip, "w") as zf:
            zf.writestr("AniBase v1.5.5/../../escape.txt", b"bad")
        with patch.object(build, "RELEASES_DIR", self.root):
            with self.assertRaises(ValueError):
                build.extract_zip_safely(evil_zip, self.root / "out")

    def test_all_platforms_argument(self):
        with patch.object(build.sys, "argv", ["build.py", "v1.5.5", "--all-platforms", "--source-only"]), \
             patch.object(build, "ensure_supported_build_python"), \
             patch.object(build, "preflight"), \
             patch.object(build, "create_source_release"), \
             patch.object(build, "validate_packaged_assets"), \
             patch.object(build, "publish_release"), \
             patch.object(build, "create_release_archive") as mock_archive:
            mock_archive.return_value = Path("dummy.zip")
            self.assertEqual(build.main(), 0)
            self.assertEqual(mock_archive.call_count, 2)
            tags = [call.kwargs.get("platform_name") for call in mock_archive.call_args_list]
            self.assertTrue(all(tag and tag.endswith("-source") for tag in tags))

    def test_all_platforms_exe_mode_creates_local_and_builds_local_windows_zip(self):
        with patch.object(build.sys, "argv", ["build.py", "v1.5.5", "--all-platforms", "--exe-only"]), \
             patch.object(build, "ensure_supported_build_python"), \
             patch.object(build, "preflight"), \
             patch.object(build, "build_exe_release", return_value=True), \
             patch.object(build, "validate_packaged_assets"), \
             patch.object(build, "publish_release"), \
             patch.object(build, "create_release_archive", return_value=Path("local.zip")) as mock_archive, \
             patch.object(build, "build_local_windows_zip", return_value=Path("win64.zip")) as mock_win_local:
            self.assertEqual(build.main(), 0)
            mock_archive.assert_called_once()
            mock_win_local.assert_called_once_with("v1.5.5")

    @unittest.skipUnless(os.name == "posix", "POSIX Path instantiation test")
    def test_default_build_produces_arch_linux_folder_and_zip(self):
        with patch("scripts.build_arch_linux.os.name", "posix"), \
             patch.object(build, "is_arch_linux", return_value=True), \
             patch.object(build.platform, "machine", return_value="x86_64"), \
             patch.object(build.sys, "argv", ["build.py", "v1.5.7"]), \
             patch.object(build, "RELEASES_DIR", self.root), \
             patch.object(build, "ensure_supported_build_python"), \
             patch.object(build, "preflight"), \
             patch.object(build, "build_exe_release", return_value=True), \
             patch.object(build, "validate_packaged_assets"), \
             patch.object(build, "publish_release") as mock_publish, \
             patch.object(build, "create_release_archive", return_value=self.root / "AniBase-v1.5.7-arch-linux-x86_64.zip") as mock_archive, \
             patch.object(build, "create_platform_source_release") as mock_companion, \
             patch.object(build, "build_local_windows_zip") as mock_win_local:
            self.assertEqual(build.main(), 0)
            mock_publish.assert_called_once()
            mock_archive.assert_called_once()
            self.assertEqual(mock_archive.call_args.kwargs.get("platform_name"), "arch-linux-x86_64")
            mock_companion.assert_not_called()
            mock_win_local.assert_not_called()

    def test_windows_platform_source_release_excludes_linux_only_files(self):
        rel_dir = self.root / "win_source"
        with patch.object(build, "RELEASES_DIR", self.root):
            build.create_platform_source_release(rel_dir, target_os="windows")
        self.assertTrue((rel_dir / "run_server.bat").is_file())
        self.assertTrue((rel_dir / "run_tray.bat").is_file())
        self.assertFalse((rel_dir / "run_server.sh").exists())
        self.assertFalse((rel_dir / "run_tray.sh").exists())
        self.assertFalse((rel_dir / "anibase.desktop").exists())
        self.assertFalse((rel_dir / "anibase.png").exists())


if __name__ == "__main__":
    unittest.main()
