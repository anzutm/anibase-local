import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import platform
import hashlib
import tempfile
import time
import zipfile
from pathlib import Path


APP_NAME = "AniBase"
APP_PUBLISHER = "Anzutm"
ENTRYPOINT = "tray_ui.py"
MIN_PYINSTALLER_VERSION = (6, 11, 0)
REQUIRED_BUILD_PYTHON_SERIES = (3, 12)
PROJECT_ROOT = Path(__file__).resolve().parent
RELEASES_DIR = PROJECT_ROOT / "releases"
BUILD_DIR = PROJECT_ROOT / "build"
DIST_DIR = PROJECT_ROOT / "dist"
SOURCE_RELEASE_FILES = (
    "main.py",
    "tray_ui.py",
    "requirements.txt",
    "README.md",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
)
SOURCE_RELEASE_DIRS = ("templates", "static")
SOURCE_RELEASE_PACKAGES = ("anibase",)
REQUIRED_ASSETS = (
    'templates/index.html', 'templates/anime.html', 'templates/player.html',
    'templates/setup.html', 'templates/setup_loading.html', 'templates/_spotlight.html', 'templates/anime_not_found.html',
    'static/style.css', 'static/topbar.css', 'static/footer.css',
    'static/home-motion.js', 'static/home.css', 'static/player.js',
    'static/anime-redesign.css', 'static/player-redesign.css', 'static/settings.css',
    'static/movies-redesign.css', 'static/movie-detail.css', 'static/schedule-redesign.css',
    'static/external-anime.css', 'static/mal-profile.css',
    'static/samehadaku-downloader.css', 'static/samehadaku-downloader.js',
    'static/discord-presence.js', 'static/episode-thumbnails.js',
    'templates/_global_mini_player.html',
    'static/spotlight.js', 'static/spotlight.css',
    'static/global-mini-player.js', 'static/global-mini-player.css',
    'templates/_desktop_titlebar.html',
    'static/desktop-titlebar.css', 'static/desktop-titlebar.js',
    'static/subtitles.js', 'static/subtitles.css',
    'static/plyr.js', 'static/plyr.css', 'static/plyr.svg',
    'static/vendor/subtitles-octopus/subtitles-octopus.js',
    'static/vendor/subtitles-octopus/subtitles-octopus-worker.js',
    'static/vendor/subtitles-octopus/subtitles-octopus-worker.wasm',
    'static/vendor/subtitles-octopus/InterVariable.woff2',
    'static/vendor/subtitles-octopus/default.woff2',
    'static/vendor/subtitles-octopus/LICENSE',
    'static/vendor/subtitles-octopus/COPYRIGHT',
    'static/vendor/subtitles-octopus/INTER-OFL.txt',
)


def validate_assets(resource_dir):
    missing = [name for name in REQUIRED_ASSETS
               if not (resource_dir / name).is_file() or (resource_dir / name).stat().st_size == 0]
    if missing:
        raise FileNotFoundError('Missing or empty application assets: ' + ', '.join(missing))
    # Catch failed downloads (HTML error pages saved with a binary extension).
    for name, signature in (
        ('static/vendor/subtitles-octopus/subtitles-octopus-worker.wasm', b'\x00asm'),
        ('static/vendor/subtitles-octopus/InterVariable.woff2', b'wOF2'),
        ('static/vendor/subtitles-octopus/default.woff2', b'wOF2'),
    ):
        with (resource_dir / name).open('rb') as handle:
            if handle.read(4) != signature:
                raise ValueError(f'Invalid asset format: {name}')


def validate_packaged_assets(release_dir, executable=True):
    resource_dir = release_dir / '_internal' if executable else release_dir
    validate_assets(resource_dir)
    for dirname in SOURCE_RELEASE_DIRS:
        for source in (PROJECT_ROOT / dirname).rglob('*'):
            if not source.is_file():
                continue
            target = resource_dir / source.relative_to(PROJECT_ROOT)
            if not target.is_file():
                raise FileNotFoundError(f'Asset omitted from package: {source.relative_to(PROJECT_ROOT)}')
            with source.open('rb') as original, target.open('rb') as bundled:
                if hashlib.file_digest(original, 'sha256').digest() != hashlib.file_digest(bundled, 'sha256').digest():
                    raise ValueError(f'Packaged asset differs from source: {source.relative_to(PROJECT_ROOT)}')


def preflight(source_only=False):
    ensure_supported_build_python()
    for filename in SOURCE_RELEASE_FILES:
        if not (PROJECT_ROOT / filename).is_file():
            raise FileNotFoundError(f'Required project file missing: {filename}')
    validate_assets(PROJECT_ROOT)
    if not source_only:
        ensure_pyinstaller()
        find_media_tool('ffmpeg')
        find_media_tool('ffprobe')


def default_version():
    try:
        from anibase.constants import APP_VERSION
        clean = str(APP_VERSION or "").strip()
        if clean:
            return clean if clean.lower().startswith("v") else f"v{clean}"
    except Exception:
        pass
    today = dt.date.today()
    return f"v{today:%Y.%m.%d}"


def normalize_version(version):
    version = (version or "").strip()
    if not version:
        return default_version()
    normalized = version if version.lower().startswith("v") else f"v{version}"
    if (
        normalized in {".", ".."}
        or ".." in normalized
        or re.search(r'[<>:"/\\|?*]', normalized)
        or any(ord(char) < 32 for char in normalized)
        or normalized.endswith('.')
    ):
        raise ValueError("Release version contains unsafe Windows path characters.")
    return normalized


def remove_path(path):
    path = Path(path)
    resolved = path.resolve()
    roots = [root.resolve() for root in (BUILD_DIR, DIST_DIR, RELEASES_DIR)]
    if resolved in roots or not any(resolved.is_relative_to(root) for root in roots):
        raise ValueError(f'Refusing to delete path outside AniBase build output: {path}')
    if path.exists():
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


def rename_with_retry(source, target):
    for attempt in range(4):
        try:
            source.rename(target)
            return
        except PermissionError:
            if attempt == 3:
                raise
            time.sleep(.25 * (attempt + 1))


def cleanup_output(path):
    try:
        remove_path(path)
    except OSError as error:
        print(f'Temporary output could not be cleaned up yet: {path} ({error})', file=sys.stderr)


def publish_release(staged_release, release_dir):
    """Publish validated output, retaining staging and restoring the old release on failure."""
    root = RELEASES_DIR.resolve()
    for path in (staged_release, release_dir):
        resolved = path.resolve()
        if resolved == root or not resolved.is_relative_to(root):
            raise ValueError(f'Publish path is outside the releases folder: {path}')
    if staged_release.resolve() == release_dir.resolve():
        raise ValueError('Staging and release folders must be different.')
    backup_root = None
    backup = None
    if release_dir.exists():
        backup_root = Path(tempfile.mkdtemp(prefix='.anibase-backup-', dir=RELEASES_DIR))
        backup = backup_root / APP_NAME
        try:
            rename_with_retry(release_dir, backup)
        except OSError:
            cleanup_output(backup_root)
            raise
    try:
        try:
            rename_with_retry(staged_release, release_dir)
        except PermissionError:
            # Windows may deny renaming a scanned directory while its files remain readable.
            print('Windows denied directory rename; copying validated package to release folder...')
            shutil.copytree(staged_release, release_dir)
    except Exception:
        try:
            if release_dir.exists():
                remove_path(release_dir)
            if backup is not None:
                rename_with_retry(backup, release_dir)
        except OSError as rollback_error:
            raise RuntimeError(
                f'Publish failed. New package remains at {staged_release}; '
                f'previous release backup: {backup}. Automatic rollback failed: {rollback_error}'
            ) from rollback_error
        if backup_root is not None:
            cleanup_output(backup_root)
        raise
    if backup_root is not None:
        cleanup_output(backup_root)


def parse_version_tuple(version):
    match = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", version or "")
    if not match:
        return ()
    return tuple(int(part or 0) for part in match.groups())


def format_version(version_tuple):
    return ".".join(str(part) for part in version_tuple)


def make_version_info(version):
    """Return a PyInstaller version-resource with AniBase publisher metadata.

    This populates the executable's Details/Properties fields. It does not
    replace Authenticode signing; Windows will still show ``Publisher:
    Unknown`` in security dialogs until the executable is signed.
    """
    numeric = parse_version_tuple(str(version).lstrip("v"))
    numeric = (numeric + (0, 0, 0))[:3]
    version_text = format_version(numeric)
    return f'''VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({numeric[0]}, {numeric[1]}, {numeric[2]}, 0),
    prodvers=({numeric[0]}, {numeric[1]}, {numeric[2]}, 0),
    mask=0x3f,
    flags=0x0,
    OS=0x4,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', '{APP_PUBLISHER}'),
        StringStruct('FileDescription', 'AniBase desktop application'),
        StringStruct('FileVersion', '{version_text}'),
        StringStruct('InternalName', '{APP_NAME}.exe'),
        StringStruct('OriginalFilename', '{APP_NAME}.exe'),
        StringStruct('ProductName', '{APP_NAME}'),
        StringStruct('ProductVersion', '{version_text}'),
        StringStruct('LegalCopyright', 'Copyright (C) {APP_PUBLISHER}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)'''


def write_version_info(version):
    version_file = BUILD_DIR / APP_NAME / "version_info.txt"
    version_file.parent.mkdir(parents=True, exist_ok=True)
    write_text(version_file, make_version_info(version))
    return version_file


def ensure_supported_build_python(version_info=None, allow_current=False):
    if version_info is not None:
        version = tuple(version_info)
        if version[:2] == REQUIRED_BUILD_PYTHON_SERIES:
            return
        raise RuntimeError(
            f"AniBase build requires Python 3.12.x; active version is "
            f"{format_version(version)}. Recreate .venv with Python 3.12, "
            "then reinstall requirements."
        )

    version = tuple(sys.version_info[:3])
    if version[:2] == REQUIRED_BUILD_PYTHON_SERIES:
        return

    if allow_current or os.environ.get("ANIBASE_ALLOW_BUILD_PYTHON", "1") in ("1", "true", "True"):
        return

    raise RuntimeError(
        f"AniBase build requires Python 3.12.x; active version is "
        f"{format_version(version)}. Recreate .venv with Python 3.12, "
        "then reinstall requirements."
    )


def ensure_pyinstaller():
    try:
        import PyInstaller
    except ImportError as error:
        raise RuntimeError(
            "PyInstaller is not installed. "
            "Install it with: python -m pip install -U "
            f"\"PyInstaller>={format_version(MIN_PYINSTALLER_VERSION)},<7.0\""
        ) from error

    installed_version = getattr(PyInstaller, "__version__", "")
    if parse_version_tuple(installed_version) < MIN_PYINSTALLER_VERSION:
        raise RuntimeError(
            f"PyInstaller {installed_version or 'unknown'} is too old to build PySide6. "
            "Upgrade it with: python -m pip install -U "
            f"\"PyInstaller>={format_version(MIN_PYINSTALLER_VERSION)},<7.0\""
        )


COMMON_EXCLUDED_MODULES = (
    "PyQt5",
    "PyQt6",
    "PySide2",
    "numpy",
    "scipy",
    "matplotlib",
    "pandas",
    "lxml",
    "pytest",
    "playwright",
    "IPython",
    "jupyter",
    "contourpy",
)

QT_EXCLUDED_MODULES = (
    "qtpy",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2",
    "PySide6.QtQml",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtSpatialAudio",
    "PySide6.QtDesigner",
    "PySide6.QtUiTools",
    "PySide6.QtHelp",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtNetworkAuth",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSerialPort",
    "PySide6.QtSerialBus",
    "PySide6.QtStateMachine",
    "PySide6.QtSvgWidgets",
    "PySide6.QtConcurrent",
    "PySide6.QtPrintSupport",
    "PySide6.QtXml",
    "PySide6.QtHttpServer",
)


def prepare_linux_pyinstaller_hooks():
    """Write slim GI/GTK/WebKit2 PyInstaller hooks that skip multi-GB host icon/cursor themes."""
    hooks_dir = BUILD_DIR / APP_NAME / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    gtk_hook = hooks_dir / "hook-gi.repository.Gtk.py"
    write_text(
        gtk_hook,
        """import os
from PyInstaller.utils.hooks.gi import GiModuleInfo, collect_glib_share_files, collect_glib_translations


def hook(hook_api):
    module_info = GiModuleInfo("Gtk", "3.0", hook_api=hook_api)
    if not module_info.available:
        return

    binaries, datas, hiddenimports = module_info.collect_typelib_data()
    datas += collect_glib_share_files("fontconfig")
    for icon_theme in ("hicolor", "Adwaita"):
        datas += collect_glib_share_files(os.path.join("icons", icon_theme))
    for gtk_theme in ("Adwaita", "Default"):
        datas += collect_glib_share_files(os.path.join("themes", gtk_theme))
    datas += collect_glib_translations(f"gtk{module_info.version[0]}0", ["en"])

    hook_api.add_datas(datas)
    hook_api.add_binaries(binaries)
    hook_api.add_imports(*hiddenimports)
""",
    )
    webkit_hook = hooks_dir / "hook-gi.repository.WebKit2.py"
    write_text(
        webkit_hook,
        """from PyInstaller.utils.hooks.gi import GiModuleInfo


def hook(hook_api):
    for api_ver in ("4.1", "4.0"):
        module_info = GiModuleInfo("WebKit2", api_ver, hook_api=hook_api)
        if module_info.available:
            binaries, datas, hiddenimports = module_info.collect_typelib_data()
            hook_api.add_datas(datas)
            hook_api.add_binaries(binaries)
            hook_api.add_imports(*hiddenimports)
            return
""",
    )
    soup_hook = hooks_dir / "hook-gi.repository.Soup.py"
    write_text(
        soup_hook,
        """from PyInstaller.utils.hooks.gi import GiModuleInfo


def hook(hook_api):
    for api_ver in ("3.0", "2.4"):
        module_info = GiModuleInfo("Soup", api_ver, hook_api=hook_api)
        if module_info.available:
            binaries, datas, hiddenimports = module_info.collect_typelib_data()
            hook_api.add_datas(datas)
            hook_api.add_binaries(binaries)
            hook_api.add_imports(*hiddenimports)
            return
""",
    )
    for ns in ("AyatanaAppIndicator3", "AppIndicator3"):
        ind_hook = hooks_dir / f"hook-gi.repository.{ns}.py"
        write_text(
            ind_hook,
            f"""from PyInstaller.utils.hooks.gi import GiModuleInfo


def hook(hook_api):
    module_info = GiModuleInfo({ns!r}, "0.1", hook_api=hook_api)
    if module_info.available:
        binaries, datas, hiddenimports = module_info.collect_typelib_data()
        hook_api.add_datas(datas)
        hook_api.add_binaries(binaries)
        hook_api.add_imports(*hiddenimports)
""",
        )
    return hooks_dir


def run_pyinstaller(version="0.0.0"):
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--contents-directory", "_internal",
        "--workpath", str(BUILD_DIR / APP_NAME),
        "--specpath", str(BUILD_DIR / APP_NAME),
        "--distpath", str(DIST_DIR),
        "--name",
        APP_NAME,
        "--add-data",
        f"{PROJECT_ROOT / 'templates'}{os.pathsep}templates",
        "--add-data",
        f"{PROJECT_ROOT / 'static'}{os.pathsep}static",
        "--collect-all",
        "anibase",
        "--collect-all",
        "webview",
        "--hidden-import",
        "main",
        str(PROJECT_ROOT / ENTRYPOINT),
    ]
    for mod in COMMON_EXCLUDED_MODULES + QT_EXCLUDED_MODULES:
        command[-1:-1] = ["--exclude-module", mod]

    foreign_webview_modules = [
        "webview.platforms.cocoa",
        "webview.platforms.android",
        "webview.platforms.qt",
    ]
    if os.name == "nt":
        foreign_webview_modules.append("webview.platforms.gtk")
    else:
        foreign_webview_modules.extend([
            "webview.platforms.edgechromium",
            "webview.platforms.mshtml",
            "webview.platforms.winforms",
        ])
    for mod in foreign_webview_modules:
        command[-1:-1] = ["--exclude-module", mod]

    command[-1:-1] = [
        "--hidden-import",
        "PySide6",
        "--hidden-import",
        "PySide6.QtCore",
        "--hidden-import",
        "PySide6.QtGui",
        "--hidden-import",
        "PySide6.QtWidgets",
    ]

    if os.name == "nt":
        version_file = write_version_info(version)
        command[-1:-1] = [
            "--version-file",
            str(version_file),
            "--collect-all",
            "pythonnet",
            "--collect-all",
            "clr_loader",
        ]
        icon_path = PROJECT_ROOT / "static" / "favicon.ico"
        if icon_path.exists():
            command[-1:-1] = [
                "--icon",
                str(icon_path),
            ]
    else:
        # Linux packaging options: bundle only the Qt modules needed for the tray/file dialogs
        # and avoid copying multi-GB host icon/cursor themes or unused QtWebEngine binaries.
        hooks_dir = prepare_linux_pyinstaller_hooks()
        command[-1:-1] = [
            "--additional-hooks-dir",
            str(hooks_dir),
        ]
        icon_path = PROJECT_ROOT / "static" / "favicon.ico"
        if not icon_path.exists():
            icon_path = PROJECT_ROOT / "static" / "logo_transparent_cropped.png"
        if icon_path.exists():
            command[-1:-1] = [
                "--icon",
                str(icon_path),
            ]

    build_env = dict(os.environ)
    build_env["QT_API"] = "pyside6"
    subprocess.run(command, cwd=PROJECT_ROOT, check=True, env=build_env)


def find_media_tool(name):
    path = shutil.which(name)
    if path:
        return Path(path).resolve()

    if os.name == "nt":
        suffix = ".exe"
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        if local_appdata:
            winget_pkg_dir = Path(local_appdata) / "Microsoft" / "WinGet" / "Packages"
            if winget_pkg_dir.is_dir():
                matches = list(winget_pkg_dir.rglob(f"{name}{suffix}"))
                if matches:
                    return matches[0].resolve()

        repo_tool = PROJECT_ROOT / "tools" / f"{name}{suffix}"
        if repo_tool.is_file():
            return repo_tool.resolve()

        if RELEASES_DIR.is_dir():
            for rel_dir in RELEASES_DIR.iterdir():
                if rel_dir.is_dir() and rel_dir.name.startswith(f"{APP_NAME} v"):
                    candidate = rel_dir / "tools" / f"{name}{suffix}"
                    if candidate.is_file():
                        return candidate.resolve()
    else:
        # Linux fallback locations
        suffix = ""
        for candidate_path in (
            PROJECT_ROOT / "tools" / f"{name}",
            Path(f"/usr/bin/{name}"),
            Path(f"/usr/local/bin/{name}"),
        ):
            if candidate_path.is_file():
                return candidate_path.resolve()

    raise FileNotFoundError(
        f"{name} was not found on PATH on the build machine. "
        "Install FFmpeg on the build machine before creating a portable release."
    )


def bundle_media_tools(release_dir):
    tools_dir = release_dir / "tools"
    tools_dir.mkdir(exist_ok=True)

    ffmpeg = find_media_tool("ffmpeg")
    ffprobe = find_media_tool("ffprobe")
    suffix = ".exe" if os.name == "nt" else ""
    ffmpeg_target = tools_dir / f"ffmpeg{suffix}"
    ffprobe_target = tools_dir / f"ffprobe{suffix}"
    shutil.copy2(ffmpeg, ffmpeg_target)
    shutil.copy2(ffprobe, ffprobe_target)
    if os.name != "nt":
        try:
            os.chmod(ffmpeg_target, 0o755)
            os.chmod(ffprobe_target, 0o755)
        except OSError:
            pass
        zenity_src = PROJECT_ROOT / "tools" / "zenity"
        if zenity_src.is_file():
            zenity_target = tools_dir / "zenity"
            shutil.copy2(zenity_src, zenity_target)
            try:
                os.chmod(zenity_target, 0o755)
            except OSError:
                pass
        vlc_src = PROJECT_ROOT / "tools" / "vlc"
        if vlc_src.is_file():
            vlc_target = tools_dir / "vlc"
            shutil.copy2(vlc_src, vlc_target)
            try:
                os.chmod(vlc_target, 0o755)
            except OSError:
                pass
        try:
            ffplay_bin = find_media_tool("ffplay")
            ffplay_target = tools_dir / f"ffplay{suffix}"
            shutil.copy2(ffplay_bin, ffplay_target)
            os.chmod(ffplay_target, 0o755)
        except Exception:
            pass
    # Shared Windows FFmpeg builds need the DLLs shipped alongside their executables.
    if os.name == 'nt':
        for directory in {ffmpeg.parent, ffprobe.parent}:
            for library in directory.glob('*.dll'):
                target = tools_dir / library.name
                if target.exists() and target.read_bytes() != library.read_bytes():
                    raise RuntimeError(f'FFmpeg/FFprobe DLL mismatch: {library.name}')
                shutil.copy2(library, target)

    license_candidates = (
        ffmpeg.parent.parent / "LICENSE",
        ffmpeg.parent / "LICENSE",
        ffmpeg.parent.parent / "LICENSE.txt",
        ffmpeg.parent / "LICENSE.txt",
        ffmpeg.parent.parent / "COPYING.GPLv3",
        Path("/usr/share/doc/ffmpeg/copyright"),
    )
    license_path = next((path for path in license_candidates if path.is_file()), None)
    if license_path:
        shutil.copy2(license_path, tools_dir / "FFMPEG_LICENSE.txt")
    else:
        write_text(
            tools_dir / "FFMPEG_LICENSE.txt",
            "FFmpeg licensing information: https://ffmpeg.org/legal.html\n",
        )


def _write_release_desktop_icon(release_dir):
    """Export static/favicon.ico as release_dir/anibase.png for desktop entries."""
    from anibase.utils import export_ico_to_png

    dest_icon = release_dir / "anibase.png"
    ico_source = PROJECT_ROOT / "static" / "favicon.ico"
    if ico_source.is_file() and export_ico_to_png(ico_source, dest_icon):
        return
    fallback = PROJECT_ROOT / "static" / "logo_transparent_cropped.png"
    if fallback.is_file():
        shutil.copy2(fallback, dest_icon)


def _is_windows_host():
    """Return True when building on a Windows host."""
    return os.name == "nt"


def prune_unused_qt_artifacts(release_dir):
    """Trim unused Qt translations and excluded QML/Quick/PDF plugins from onedir output."""
    internal_dir = release_dir / "_internal"
    if not internal_dir.is_dir():
        return

    translations_dir = internal_dir / "PySide6" / "Qt" / "translations"
    if translations_dir.is_dir():
        for qm_file in translations_dir.glob("*.qm"):
            if not (qm_file.name.endswith("_en.qm") or "_en_" in qm_file.name):
                try:
                    qm_file.unlink()
                except OSError:
                    pass

    plugins_dir = internal_dir / "PySide6" / "Qt" / "plugins"
    if plugins_dir.is_dir():
        for unused_dir in ("qmltooling", "qmllint", "multimedia", "geoservices", "position", "sensors"):
            target = plugins_dir / unused_dir
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
        for pattern in ("imageformats/*qpdf*", "imageformats/*pdf*"):
            for match in plugins_dir.glob(pattern):
                if match.is_file():
                    try:
                        match.unlink()
                    except OSError:
                        pass

    for lib_root in (internal_dir, internal_dir / "PySide6" / "Qt" / "lib"):
        if not lib_root.is_dir():
            continue
        for pattern in ("libQt6Pdf*", "libQt6Qml*", "libQt6Quick*", "Qt6Pdf*.dll", "Qt6Qml*.dll", "Qt6Quick*.dll"):
            for match in lib_root.glob(pattern):
                if match.is_file() or match.is_symlink():
                    try:
                        match.unlink()
                    except OSError:
                        pass


def copy_exe_release_files(source_dir, release_dir):
    remove_path(release_dir)
    release_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_dir, release_dir)
    prune_unused_qt_artifacts(release_dir)

    for filename in ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "requirements.txt"):
        source = PROJECT_ROOT / filename
        if source.exists():
            shutil.copy2(source, release_dir / filename)

    # Linux desktop entry & application icon
    if not _is_windows_host():
        write_text(release_dir / "anibase.desktop", make_desktop_entry(executable=True), newline="\n")
        _write_release_desktop_icon(release_dir)

        exe_file = release_dir / APP_NAME
        if exe_file.is_file():
            try:
                os.chmod(exe_file, 0o755)
            except OSError:
                pass


def write_text(path, content, newline=None):
    if newline is None:
        newline = "\r\n" if os.name == "nt" and not str(path).endswith((".sh", ".desktop")) else "\n"
    path.write_text(content, encoding="utf-8", newline=newline)


def make_desktop_entry(executable=True):
    """Generates Freedesktop standard .desktop entry for Linux desktop environments (GNOME, KDE, etc.)."""
    exec_target = f'"{APP_NAME}"' if executable else './run_tray.sh'
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Private Anime Streaming & Library Management\n"
        f"Exec={exec_target}\n"
        "Icon=anibase\n"
        "Terminal=false\n"
        "Categories=AudioVideo;Video;Player;\n"
        "Keywords=anime;streaming;player;video;\n"
        "StartupWMClass=anibase\n"
    )


def create_platform_source_release(release_dir, target_os="all"):
    """Create a runnable source release tailored for target_os ('windows', 'linux', or 'all')."""
    remove_path(release_dir)
    release_dir.mkdir(parents=True, exist_ok=True)

    include_windows = target_os in ("windows", "all")
    include_linux = target_os in ("linux", "all")

    for filename in SOURCE_RELEASE_FILES:
        source = PROJECT_ROOT / filename
        if source.exists():
            shutil.copy2(source, release_dir / filename)

    for dirname in SOURCE_RELEASE_DIRS:
        source = PROJECT_ROOT / dirname
        if source.exists():
            shutil.copytree(source, release_dir / dirname)

    for pkgname in SOURCE_RELEASE_PACKAGES:
        source = PROJECT_ROOT / pkgname
        if source.exists():
            shutil.copytree(source, release_dir / pkgname)

    docs_dir = PROJECT_ROOT / "docs"
    if docs_dir.is_dir():
        shutil.copytree(docs_dir, release_dir / "docs")

    tools_dir = release_dir / "tools"
    tools_dir.mkdir(exist_ok=True)
    src_tools = PROJECT_ROOT / "tools"
    if src_tools.is_dir():
        win_suffixes = {".exe", ".dll", ".bat", ".cmd", ".txt", ".md"}
        for tool_file in src_tools.iterdir():
            if not tool_file.is_file():
                continue
            ext = tool_file.suffix.lower()
            if target_os == "windows" and ext not in win_suffixes:
                continue
            if target_os == "linux" and ext in {".exe", ".dll", ".bat", ".cmd"}:
                continue
            dest_file = tools_dir / tool_file.name
            shutil.copy2(tool_file, dest_file)
            if include_linux and os.name != "nt" and ext not in {".txt", ".md"}:
                try:
                    dest_file.chmod(0o755)
                except OSError:
                    pass

    dev_scripts = []
    if include_linux:
        dev_scripts.append("setup_dev.sh")
    if include_windows:
        dev_scripts.append("setup_dev.ps1")
    for dev_script in dev_scripts:
        script_path = PROJECT_ROOT / dev_script
        if script_path.is_file():
            dest_script = release_dir / dev_script
            shutil.copy2(script_path, dest_script)
            if dev_script.endswith(".sh") and os.name != "nt":
                try:
                    dest_script.chmod(0o755)
                except OSError:
                    pass

    cache_dir = release_dir / "cache"
    cache_dir.mkdir(exist_ok=True)
    write_text(cache_dir / ".gitkeep", "")

    if include_windows:
        # Windows launcher batch files
        write_text(
            release_dir / "run_server.bat",
            "@echo off\r\n"
            "setlocal\r\n"
            "cd /d \"%~dp0\"\r\n"
            "if not exist .venv (\r\n"
            "  py -3.12 -m venv .venv 2>nul || python -m venv .venv\r\n"
            "  if errorlevel 1 exit /b 1\r\n"
            ")\r\n"
            "call .venv\\Scripts\\activate.bat\r\n"
            "if errorlevel 1 exit /b 1\r\n"
            "python -m pip install -r requirements.txt\r\n"
            "if errorlevel 1 exit /b 1\r\n"
            "python main.py\r\n",
            newline="\r\n",
        )

        write_text(
            release_dir / "run_tray.bat",
            "@echo off\r\n"
            "setlocal\r\n"
            "cd /d \"%~dp0\"\r\n"
            "if not exist .venv (\r\n"
            "  py -3.12 -m venv .venv 2>nul || python -m venv .venv\r\n"
            "  if errorlevel 1 exit /b 1\r\n"
            ")\r\n"
            "call .venv\\Scripts\\activate.bat\r\n"
            "if errorlevel 1 exit /b 1\r\n"
            "python -m pip install -r requirements.txt\r\n"
            "if errorlevel 1 exit /b 1\r\n"
            "pythonw tray_ui.py 2>nul || python tray_ui.py\r\n",
            newline="\r\n",
        )

    if include_linux:
        # Linux shell launcher scripts
        server_sh = (
            "#!/usr/bin/env bash\n"
            "set -e\n"
            'cd "$(dirname "$0")"\n'
            'if [ ! -d ".venv" ]; then\n'
            '  python3 -m venv .venv\n'
            'fi\n'
            'source .venv/bin/activate\n'
            'pip install -r requirements.txt\n'
            'python main.py\n'
        )
        tray_sh = (
            "#!/usr/bin/env bash\n"
            "set -e\n"
            'cd "$(dirname "$0")"\n'
            'if [ ! -d ".venv" ]; then\n'
            '  python3 -m venv .venv\n'
            'fi\n'
            'source .venv/bin/activate\n'
            'pip install -r requirements.txt\n'
            'python tray_ui.py\n'
        )
        write_text(release_dir / "run_server.sh", server_sh, newline="\n")
        write_text(release_dir / "run_tray.sh", tray_sh, newline="\n")
        if os.name != "nt":
            try:
                os.chmod(release_dir / "run_server.sh", 0o755)
                os.chmod(release_dir / "run_tray.sh", 0o755)
            except OSError:
                pass

        # Linux desktop entry & application icon
        write_text(release_dir / "anibase.desktop", make_desktop_entry(executable=False), newline="\n")
        _write_release_desktop_icon(release_dir)


def create_source_release(release_dir):
    create_platform_source_release(release_dir, target_os="all")


def build_exe_release(release_dir, version="0.0.0"):
    preflight()

    remove_path(BUILD_DIR / APP_NAME)
    remove_path(DIST_DIR / APP_NAME)

    run_pyinstaller(version)

    built_app_dir = DIST_DIR / APP_NAME
    if not built_app_dir.exists():
        raise FileNotFoundError(f"Build output not found: {built_app_dir}")

    copy_exe_release_files(built_app_dir, release_dir)
    bundle_media_tools(release_dir)
    validate_packaged_assets(release_dir)
    return True


def validate_existing_build():
    executable = DIST_DIR / APP_NAME / (f'{APP_NAME}.exe' if os.name == 'nt' else APP_NAME)
    if not executable.is_file():
        raise FileNotFoundError(f'Compiled output not found: {executable}')
    validate_packaged_assets(DIST_DIR / APP_NAME)
    find_media_tool('ffmpeg')
    find_media_tool('ffprobe')


def is_arch_linux():
    """Return True when building on an Arch-based Linux distribution (Arch, CachyOS, EndeavourOS, etc.)."""
    if os.name == "nt":
        return False
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        try:
            text = os_release.read_text(encoding="utf-8", errors="ignore").lower()
            if "id=arch" in text or "id_like=arch" in text or "cachyos" in text:
                return True
        except OSError:
            pass
    return shutil.which("pacman") is not None


def linux_platform_tag():
    machine = platform.machine().lower()
    arch = "x86_64" if machine in {"amd64", "x86_64"} else machine
    prefix = "arch-linux" if is_arch_linux() else "linux"
    return f"{prefix}-{arch}"


def platform_tag():
    machine = platform.machine().lower()
    arch = "x86_64" if machine in {"amd64", "x86_64"} else machine
    if os.name == "nt":
        return "win64" if arch == "x86_64" else f"win-{arch}"
    return linux_platform_tag()


def build_local_companion_zip(version, target_os, platform_name):
    """Build an offline companion source ZIP for another OS without leaving extra folders in releases/."""
    staging = Path(tempfile.mkdtemp(prefix=f".anibase-{target_os}-staging-", dir=RELEASES_DIR))
    staged_dir = staging / f"{APP_NAME} {version}"
    try:
        create_platform_source_release(staged_dir, target_os=target_os)
        validate_packaged_assets(staged_dir, executable=False)
        return create_release_archive(
            staged_dir,
            version,
            archive_format="zip",
            platform_name=platform_name,
        )
    finally:
        cleanup_output(staging)


def create_release_archive(release_dir, version, archive_format=None, platform_name=None):
    tag = platform_name or platform_tag()
    base = RELEASES_DIR / f"{APP_NAME}-{version}-{tag}"
    fmt = archive_format or "zip"
    if fmt in {"gztar", "tar.gz", "tgz"}:
        archive_path = Path(f"{base}.tar.gz")
        remove_path(archive_path)
        shutil.make_archive(str(base), "gztar", root_dir=release_dir.parent, base_dir=release_dir.name)
    else:
        archive_path = Path(f"{base}.zip")
        remove_path(archive_path)
        shutil.make_archive(str(base), "zip", root_dir=release_dir.parent, base_dir=release_dir.name)
    return archive_path


def validate_remote_zip_archive(archive_path, target_platform):
    """Verify a downloaded release ZIP contains expected OS binaries and no runtime secrets."""
    forbidden_names = {
        "settings.json",
        "library.db",
        "watch_history.json",
        "watch_status.json",
        "anibase.log",
        ".vault_key",
        "mal_auth.json",
    }
    if str(target_platform).startswith("win"):
        required_suffixes = ("AniBase.exe", "tools/ffmpeg.exe", "tools/ffprobe.exe")
    else:
        required_suffixes = ("AniBase", "tools/ffmpeg", "tools/ffprobe")

    with zipfile.ZipFile(archive_path, "r") as zf:
        names = [info.filename.replace("\\", "/") for info in zf.infolist() if not info.is_dir()]
    if not names:
        raise ValueError(f"Downloaded archive is empty: {archive_path}")

    lower_names = [n.lower() for n in names]
    leaked = [n for n in names if os.path.basename(n).lower() in forbidden_names]
    if leaked:
        raise RuntimeError(f"Archive contains private runtime files: {', '.join(leaked)}")

    for suffix in required_suffixes:
        target_lower = suffix.lower()
        if not any(n == target_lower or n.endswith(f"/{target_lower}") for n in lower_names):
            raise RuntimeError(f"Archive {archive_path.name} missing required entry: {suffix}")


def extract_zip_safely(archive_path, dest_dir):
    """Safely extract a release ZIP into dest_dir, stripping a single outer wrapper folder if present."""
    temp_dir = Path(tempfile.mkdtemp(prefix=".anibase-extract-", dir=RELEASES_DIR))
    staged_extract = temp_dir / "extracted"
    staged_extract.mkdir(parents=True, exist_ok=True)
    staged_root = staged_extract.resolve()
    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            members = [info for info in zf.infolist() if not info.is_dir()]
            top_segments = {
                info.filename.replace("\\", "/").split("/", 1)[0]
                for info in members
                if "/" in info.filename.replace("\\", "/")
            }
            strip_prefix = ""
            if len(top_segments) == 1:
                candidate = next(iter(top_segments))
                if all(info.filename.replace("\\", "/").startswith(f"{candidate}/") for info in members):
                    strip_prefix = f"{candidate}/"

            for info in members:
                rel = info.filename.replace("\\", "/")
                if strip_prefix and rel.startswith(strip_prefix):
                    rel = rel[len(strip_prefix):]
                if not rel or rel.startswith("/") or ".." in Path(rel).parts:
                    raise ValueError(f"Unsafe path in ZIP archive: {info.filename}")
                target = (staged_extract / rel).resolve()
                if not target.is_relative_to(staged_root):
                    raise ValueError(f"Zip-slip path rejected: {info.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)

        publish_release(staged_extract, dest_dir)
    finally:
        cleanup_output(temp_dir)


def _run_cmd(cmd):
    return subprocess.run(cmd, cwd=PROJECT_ROOT, capture_output=True, text=True, check=False)


def _find_matching_ci_run(gh_bin, workflows, head_sha, artifact_name):
    for wf in workflows:
        res = _run_cmd([
            gh_bin, "run", "list",
            "--workflow", wf,
            "--status", "success",
            "-L", "10",
            "--json", "databaseId,headSha,createdAt",
        ])
        if res.returncode != 0 or not res.stdout.strip():
            continue
        try:
            runs = json.loads(res.stdout)
        except json.JSONDecodeError:
            continue
        for run in runs:
            if run.get("headSha") != head_sha:
                continue
            run_id = run.get("databaseId")
            art_res = _run_cmd([
                gh_bin, "api",
                f"repos/{{owner}}/{{repo}}/actions/runs/{run_id}/artifacts",
                "--jq", ".artifacts[].name",
            ])
            if art_res.returncode == 0 and artifact_name in {line.strip() for line in art_res.stdout.splitlines()}:
                return run_id
    return None


def build_remote_platform_zip(version, target_platform, workflow="build-release.yml", force_remote=False, remote_ref=None, extract_dir=None):
    """Build or fetch the real compiled ZIP for the remote OS via GitHub Actions (`gh`)."""
    gh_bin = shutil.which("gh")
    if not gh_bin:
        raise RuntimeError(
            "GitHub CLI ('gh') not found. Install and authenticate 'gh' to produce a real "
            f"{target_platform} executable ZIP alongside the local build, or pass --source-only."
        )

    auth_res = _run_cmd([gh_bin, "auth", "status"])
    if auth_res.returncode != 0:
        raise RuntimeError(
            "GitHub CLI ('gh') is not authenticated. Run 'gh auth login' first."
        )

    sha_res = _run_cmd(["git", "rev-parse", "HEAD"])
    if sha_res.returncode != 0 or not sha_res.stdout.strip():
        raise RuntimeError("Could not determine current git HEAD commit for remote CI build.")
    head_sha = sha_res.stdout.strip()

    artifact_name = f"{APP_NAME}-{version}-{target_platform}"
    workflows_to_check = (workflow, "build-windows.yml") if str(target_platform).startswith("win") else (workflow,)
    run_id = None if force_remote else _find_matching_ci_run(gh_bin, workflows_to_check, head_sha, artifact_name)

    if run_id:
        print(f"Reusing existing green GitHub Actions artifact '{artifact_name}' (run {run_id}, commit {head_sha[:7]})...")
    else:
        if not remote_ref:
            dirty_res = _run_cmd(["git", "status", "--porcelain"])
            if dirty_res.stdout.strip():
                raise RuntimeError(
                    "Working tree has uncommitted changes. Commit and push to GitHub before running "
                    "--all-platforms so the remote build matches your local build."
                )
            branch_res = _run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"])
            ref = branch_res.stdout.strip() or "main"
            if ref == "HEAD":
                raise RuntimeError("Detached HEAD; pass --remote-ref <branch-or-tag> for remote CI build.")
            unpushed = _run_cmd(["git", "rev-list", "--count", f"@{{u}}..HEAD"])
            if unpushed.returncode == 0 and unpushed.stdout.strip().isdigit() and int(unpushed.stdout.strip()) > 0:
                raise RuntimeError(
                    f"Local branch '{ref}' has {unpushed.stdout.strip()} unpushed commit(s). Push first before running --all-platforms."
                )
        else:
            ref = remote_ref

        build_linux_flag = "false" if str(target_platform).startswith("win") else "true"
        build_win_flag = "true" if str(target_platform).startswith("win") else "false"
        print(f"Triggering GitHub Actions workflow '{workflow}' on '{ref}' for {target_platform} ({version})...")
        trigger_res = _run_cmd([
            gh_bin, "workflow", "run", workflow,
            "--ref", ref,
            "-f", f"version={version}",
            "-f", f"build_linux={build_linux_flag}",
            "-f", f"build_windows={build_win_flag}",
        ])
        if trigger_res.returncode != 0:
            raise RuntimeError(f"Failed to trigger workflow '{workflow}': {trigger_res.stderr.strip() or trigger_res.stdout.strip()}")

        deadline = time.time() + 30
        while time.time() < deadline:
            time.sleep(3)
            list_res = _run_cmd([
                gh_bin, "run", "list",
                "--workflow", workflow,
                "-L", "5",
                "--json", "databaseId,headSha,status,event",
            ])
            if list_res.returncode == 0 and list_res.stdout.strip():
                runs = json.loads(list_res.stdout)
                for r in runs:
                    if r.get("event") == "workflow_dispatch" and (remote_ref or r.get("headSha") == head_sha):
                        run_id = r.get("databaseId")
                        break
            if run_id:
                break

        if not run_id:
            raise RuntimeError("Triggered GitHub Actions workflow, but could not locate the created run ID.")

        print(f"Watching GitHub Actions run {run_id} (https://github.com) until {target_platform} ZIP completes...")
        watch_res = subprocess.run([gh_bin, "run", "watch", str(run_id), "--exit-status", "--interval", "15"], cwd=PROJECT_ROOT)
        if watch_res.returncode != 0:
            raise RuntimeError(f"Remote build failed (run {run_id}). Inspect with: gh run view {run_id} --log-failed")

    dl_dir = Path(tempfile.mkdtemp(prefix=".anibase-remote-dl-", dir=RELEASES_DIR))
    try:
        dl_res = subprocess.run([gh_bin, "run", "download", str(run_id), "-n", artifact_name, "-D", str(dl_dir)], cwd=PROJECT_ROOT)
        if dl_res.returncode != 0:
            raise RuntimeError(f"Failed to download artifact '{artifact_name}' from run {run_id}.")

        zips = list(dl_dir.rglob("*.zip"))
        if not zips:
            raise FileNotFoundError(f"No .zip file found inside downloaded artifact '{artifact_name}'.")
        downloaded_zip = zips[0]
        validate_remote_zip_archive(downloaded_zip, target_platform)

        dest_zip = RELEASES_DIR / f"{artifact_name}.zip"
        remove_path(dest_zip)
        shutil.move(str(downloaded_zip), str(dest_zip))
        if extract_dir is not None:
            extract_zip_safely(dest_zip, extract_dir)
        return dest_zip
    finally:
        cleanup_output(dl_dir)


def main():
    parser = argparse.ArgumentParser(
        description="Build AniBase and store output in the releases folder."
    )
    parser.add_argument(
        "version",
        nargs="?",
        help="Release version, e.g. 1.0.0 or v1.0.0. Default: APP_VERSION from anibase/constants.py.",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Retain temporary build/dist output after completion.",
    )
    parser.add_argument(
        "--tar",
        action="store_true",
        help="Also package output as .tar.gz archive (with --zip) or only .tar.gz for single-OS builds.",
    )
    parser.add_argument(
        "--zip",
        action="store_true",
        help="Package output as .zip archive (default for executable and --all-platforms builds).",
    )
    parser.add_argument(
        "--all-platforms",
        action="store_true",
        help="Build .zip release packages for BOTH Arch Linux and Windows (with --exe-only, uses GitHub Actions via 'gh' for the remote OS EXE).",
    )
    parser.add_argument(
        "--single-platform",
        action="store_true",
        help="Only build the archive for the current host OS instead of producing both Arch Linux and Windows ZIPs.",
    )
    parser.add_argument(
        "--force-remote",
        action="store_true",
        help="With --all-platforms, force triggering a new remote GitHub Actions build instead of reusing a matching green run.",
    )
    parser.add_argument(
        "--remote-ref",
        default="",
        help="Git branch or tag ref to pass to GitHub Actions when triggering a remote build.",
    )
    parser.add_argument(
        "--allow-python",
        action="store_true",
        help="Allow running the build on current Python series without raising version check error.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--source-only",
        action="store_true",
        help="Create a runnable source release without PyInstaller.",
    )
    mode.add_argument(
        "--exe-only",
        action="store_true",
        help="Require an executable build; do not fall back to source release.",
    )
    mode.add_argument('--package-existing', action='store_true',
                      help='Repackage existing dist/AniBase without re-running PyInstaller.')
    parser.add_argument('--check', action='store_true',
                        help='Validate build prerequisites and assets only; do not create or delete outputs.')
    args = parser.parse_args()

    ensure_supported_build_python(allow_current=args.allow_python)
    version = normalize_version(args.version)
    release_dir = RELEASES_DIR / f"{APP_NAME} {version}"

    if args.check:
        preflight(source_only=args.source_only or args.package_existing)
        if args.package_existing:
            validate_existing_build()
        print('Checks passed. No build or output modified.')
        return 0

    # Validate shared inputs before starting a build or replacing an existing release.
    preflight(source_only=True)

    if not (PROJECT_ROOT / ENTRYPOINT).exists():
        raise FileNotFoundError(f"Entry point not found: {ENTRYPOINT}")

    print(f"Building {APP_NAME} {version}...")
    built_exe = False
    RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.anibase-staging-', dir=RELEASES_DIR))
    staged_release = staging / APP_NAME
    try:
        if args.source_only:
            create_source_release(staged_release)
        elif args.package_existing:
            validate_existing_build()
            copy_exe_release_files(DIST_DIR / APP_NAME, staged_release)
            bundle_media_tools(staged_release)
            built_exe = True
        else:
            try:
                built_exe = build_exe_release(staged_release, version)
            except Exception as error:
                print(f"Executable build failed: {error}", file=sys.stderr)
                if args.exe_only:
                    print(f'Temporary output retained at {staging}', file=sys.stderr)
                    return 1
                print("Creating source release as fallback...")
                create_source_release(staged_release)
        validate_packaged_assets(staged_release, executable=built_exe)
        publish_release(staged_release, release_dir)
    except Exception as error:
        print(f'Packaging failed: {error}', file=sys.stderr)
        print(f'Temporary output retained at {staging}. Dist output not removed.', file=sys.stderr)
        return 1
    cleanup_output(staging)

    release_type = "executable" if built_exe else "source"
    print(f"{release_type.capitalize()} build complete: {release_dir}")

    arch_linux_tag = linux_platform_tag()
    win_tag = "win64"
    outputs = [("Build Folder", release_dir)]

    if args.all_platforms and args.exe_only and built_exe:
        local_tag = platform_tag()
        local_archive = create_release_archive(
            release_dir, version, archive_format="zip", platform_name=local_tag
        )
        print(f"Local Zip Archive complete: {local_archive}")
        outputs.append(("Local ZIP", local_archive))
        if args.tar:
            local_tar = create_release_archive(
                release_dir, version, archive_format="gztar", platform_name=local_tag
            )
            print(f"Local Tarball complete: {local_tar}")

        remote_tag = win_tag if os.name != "nt" else "linux-x86_64"
        remote_archive = build_remote_platform_zip(
            version,
            remote_tag,
            force_remote=args.force_remote,
            remote_ref=args.remote_ref.strip() or None,
            extract_dir=None,
        )
        print(f"Remote Zip Archive complete: {remote_archive}")
        outputs.append(("Remote ZIP", remote_archive))
    elif args.all_platforms and (args.source_only or not built_exe):
        linux_archive = create_release_archive(
            release_dir, version, archive_format="zip", platform_name=f"{arch_linux_tag}-source"
        )
        print(f"Arch Linux Source Zip Archive complete: {linux_archive}")
        outputs.append(("Arch Linux ZIP", linux_archive))
        if args.tar:
            linux_tar = create_release_archive(
                release_dir, version, archive_format="gztar", platform_name=f"{arch_linux_tag}-source"
            )
            print(f"Arch Linux Source Tarball complete: {linux_tar}")

        win_archive = build_local_companion_zip(version, target_os="windows", platform_name=f"{win_tag}-source")
        print(f"Windows Source Zip Archive complete: {win_archive}")
        outputs.append(("Windows ZIP", win_archive))
    elif args.single_platform:
        should_archive = built_exe or args.tar or args.zip
        if should_archive:
            if args.zip and args.tar:
                zip_path = create_release_archive(release_dir, version, archive_format="zip")
                tar_path = create_release_archive(release_dir, version, archive_format="gztar")
                print(f"Archive complete: {zip_path}, {tar_path}")
                outputs.append(("Host ZIP", zip_path))
            else:
                archive_format = "gztar" if args.tar else "zip"
                archive_path = create_release_archive(release_dir, version, archive_format=archive_format)
                print(f"Archive complete: {archive_path}")
                outputs.append(("Host Archive", archive_path))
    else:
        # Default 3-output build:
        # 1. Host build folder (releases/AniBase v<ver>/)
        # 2. Arch Linux ZIP (compiled executable on Arch Linux host, or source package on Windows host)
        # 3. Windows ZIP (compiled executable on Windows host, or offline Windows source package on Linux host)
        if os.name == "nt":
            win_archive = create_release_archive(
                release_dir, version, archive_format="zip", platform_name=win_tag
            )
            print(f"Windows Zip Archive complete: {win_archive}")
            outputs.append(("Windows ZIP", win_archive))

            arch_archive = build_local_companion_zip(
                version, target_os="linux", platform_name="arch-linux-x86_64"
            )
            print(f"Arch Linux Zip Archive complete: {arch_archive}")
            outputs.append(("Arch Linux ZIP", arch_archive))
        else:
            arch_archive = create_release_archive(
                release_dir, version, archive_format="zip", platform_name=arch_linux_tag
            )
            print(f"Arch Linux Zip Archive complete: {arch_archive}")
            outputs.append(("Arch Linux ZIP", arch_archive))
            if args.tar:
                arch_tar = create_release_archive(
                    release_dir, version, archive_format="gztar", platform_name=arch_linux_tag
                )
                print(f"Arch Linux Tarball complete: {arch_tar}")

            win_archive = build_local_companion_zip(
                version, target_os="windows", platform_name=win_tag
            )
            print(f"Windows Zip Archive complete: {win_archive}")
            outputs.append(("Windows ZIP", win_archive))

    print(f"\n=== Build Summary ({len(outputs)} outputs) ===")
    for idx, (label, path) in enumerate(outputs, 1):
        print(f"  {idx}. {label:<14}: {path}")

    if not args.keep_temp and not args.package_existing:
        cleanup_output(BUILD_DIR / APP_NAME)
        cleanup_output(DIST_DIR / APP_NAME)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
