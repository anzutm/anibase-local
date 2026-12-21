import argparse
import datetime as dt
import hashlib
import hmac
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path


APP_NAME = "AniBase"
APP_PUBLISHER = "Anzutm"
ENTRYPOINT = "tray_ui.py"
MIN_PYINSTALLER_VERSION = (6, 11, 0)
REQUIRED_BUILD_PYTHON_SERIES = (3, 12)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RELEASES_DIR = PROJECT_ROOT / "releases"
BUILD_DIR = PROJECT_ROOT / "build"
DIST_DIR = PROJECT_ROOT / "dist"
LINUX_CACHE_DIR = PROJECT_ROOT / ".cache" / "linux_build"
FFMPEG_LINUX_STATIC_VERSION = "7.1"
FFMPEG_LINUX_STATIC_URL = os.environ.get(
    "ANIBASE_FFMPEG_LINUX_URL",
    f"https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
    f"ffmpeg-n{FFMPEG_LINUX_STATIC_VERSION}-latest-linux64-gpl-{FFMPEG_LINUX_STATIC_VERSION}.tar.xz",
)
FFMPEG_LINUX_STATIC_SHA256 = os.environ.get("ANIBASE_FFMPEG_LINUX_SHA256", "").strip().lower()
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
    'templates/base.html', 'templates/index.html', 'templates/anime.html', 'templates/player.html',
    'templates/movies.html', 'templates/schedule.html', 'templates/settings.html',
    'templates/studio.html', 'templates/seiyuu.html', 'templates/mal_profile.html',
    'templates/external_anime.html', 'templates/external_anime_error.html',
    'templates/project-overview.html', 'templates/_topbar_notifications.html',
    'templates/setup.html', 'templates/setup_loading.html', 'templates/_spotlight.html', 'templates/anime_not_found.html',
    'static/css/setup.css', 'static/js/setup.js', 'static/css/setup-loading.css', 'static/js/setup-loading.js',
    'static/css/core.css', 'static/css/topbar.css', 'static/css/about.css', 'static/js/about.js',
    'static/css/anime-not-found.css', 'static/css/seiyuu.css', 'static/css/studio-redesign.css',
    'static/js/home.js', 'static/js/home-motion.js', 'static/js/home-scatter.js', 'static/css/home.css', 'static/js/player.js',
    'static/js/movies.js', 'static/js/movie-detail.js', 'static/js/schedule.js', 'static/js/settings.js',
    'static/js/seiyuu.js', 'static/js/studio.js', 'static/js/studio-canvas.js',
    'static/js/page-transitions.js', 'static/js/topbar-notifications.js', 'static/js/metadata-match.js',
    'static/css/anime-redesign.css', 'static/js/anime-detail.js', 'static/js/anime-hero-motion.js', 'static/css/player-redesign.css', 'static/css/settings.css',
    'static/css/movies-redesign.css', 'static/css/movie-detail.css', 'static/css/schedule-redesign.css',
    'static/css/external-anime.css', 'static/js/external-anime.js', 'static/css/mal-profile.css', 'static/js/mal-profile.js',
    'static/js/discord-presence.js', 'static/js/episode-thumbnails.js',
    'templates/_global_mini_player.html',
    'static/js/spotlight.js', 'static/css/spotlight.css',
    'static/js/global-mini-player.js', 'static/css/global-mini-player.css',
    'static/js/desktop-shell.js',
    'static/js/subtitles.js', 'static/css/subtitles.css',
    'static/js/plyr.js', 'static/css/plyr.css', 'static/img/plyr.svg',
    'static/vendor/subtitles-octopus/subtitles-octopus.js',
    'static/vendor/subtitles-octopus/subtitles-octopus-worker.js',
    'static/vendor/subtitles-octopus/subtitles-octopus-worker.wasm',
    'static/vendor/subtitles-octopus/InterVariable.woff2',
    'static/fonts/neue-montreal/NeueMontreal-Light.otf',
    'static/fonts/neue-montreal/NeueMontreal-LightItalic.otf',
    'static/fonts/neue-montreal/NeueMontreal-Regular.otf',
    'static/fonts/neue-montreal/NeueMontreal-Italic.otf',
    'static/fonts/neue-montreal/NeueMontreal-Medium.otf',
    'static/fonts/neue-montreal/NeueMontreal-MediumItalic.otf',
    'static/fonts/neue-montreal/NeueMontreal-Bold.otf',
    'static/fonts/neue-montreal/NeueMontreal-BoldItalic.otf',
    'static/vendor/subtitles-octopus/default.woff2',
    'static/vendor/subtitles-octopus/LICENSE',
    'static/vendor/subtitles-octopus/COPYRIGHT',
    'static/vendor/subtitles-octopus/INTER-OFL.txt',
    'static/vendor/licenses/GPL-2.0.txt', 'static/vendor/licenses/GPL-3.0.txt',
    'static/vendor/licenses/LGPL-2.1.txt', 'static/vendor/licenses/LGPL-3.0.txt',
    'static/vendor/licenses/WebView2-LICENSE.txt', 'static/vendor/licenses/WebView2-NOTICE.txt',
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


def preflight(source_only=False, allow_python=False):
    ensure_supported_build_python(allow_current=allow_python)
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
        if str(PROJECT_ROOT) not in sys.path:
            sys.path.insert(0, str(PROJECT_ROOT))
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

    if allow_current or os.environ.get("ANIBASE_ALLOW_BUILD_PYTHON", "0").strip().lower() in ("1", "true", "yes"):
        return

    raise RuntimeError(
        f"AniBase build requires Python 3.12.x; active version is "
        f"{format_version(version)}. Recreate .venv with Python 3.12, "
        "then reinstall requirements (or set ANIBASE_ALLOW_BUILD_PYTHON=1 to override)."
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


def is_binary_dynamically_linked_to_ffmpeg(binary_path):
    """Return True if a Linux binary dynamically links against host libav* shared libraries."""
    if os.name == "nt":
        return False
    ldd_bin = shutil.which("ldd")
    if not ldd_bin or not Path(binary_path).is_file():
        return False
    try:
        res = subprocess.run([ldd_bin, str(binary_path)], capture_output=True, text=True, timeout=10, check=False)
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        return any(lib in out for lib in ("libavcodec.so", "libavformat.so", "libavutil.so", "libavfilter.so"))
    except Exception:
        return False


def download_static_linux_ffmpeg(cache_dir=None, url=None, expected_sha256=None):
    """Download & cache portable static Linux x86_64 FFmpeg tarball with optional SHA-256 check."""
    target_cache = Path(cache_dir) if cache_dir is not None else LINUX_CACHE_DIR
    target_url = str(url or FFMPEG_LINUX_STATIC_URL).strip()
    expected = str(FFMPEG_LINUX_STATIC_SHA256 if expected_sha256 is None else expected_sha256).strip().lower()
    target_cache.mkdir(parents=True, exist_ok=True)
    archive_name = os.path.basename(target_url.split("?", 1)[0]) or f"ffmpeg-linux64-{FFMPEG_LINUX_STATIC_VERSION}.tar.xz"
    dest = target_cache / archive_name

    if dest.is_file() and dest.stat().st_size > 0:
        if expected:
            actual = compute_file_sha256(dest)
            if hmac.compare_digest(actual, expected):
                print(f"Using verified cached static Linux FFmpeg: {dest.name}")
                return dest
            print(f"Cached {dest.name} failed SHA-256 check; re-downloading...")
            dest.unlink(missing_ok=True)
        else:
            print(f"Using cached static Linux FFmpeg: {dest.name}")
            return dest

    print(f"Downloading static Linux FFmpeg from {target_url}...")
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    try:
        req = urllib.request.Request(target_url, headers={"User-Agent": "AniBase-Linux-Builder/1.0"})
        with urllib.request.urlopen(req, timeout=180) as resp, tmp_path.open("wb") as out:
            shutil.copyfileobj(resp, out, length=256 * 1024)
        if expected:
            actual = compute_file_sha256(tmp_path)
            if not hmac.compare_digest(actual, expected):
                raise ValueError(
                    f"SHA-256 mismatch for static Linux FFmpeg: expected {expected[:12]}..., got {actual[:12]}..."
                )
        tmp_path.replace(dest)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return dest


def extract_linux_ffmpeg_tarball(archive_path, tools_dir):
    """Safely extract static ffmpeg/ffprobe (and optional ffplay + LICENSE) into tools_dir."""
    tools_dir = Path(tools_dir)
    tools_dir.mkdir(parents=True, exist_ok=True)
    extracted = set()
    license_written = False
    build_info = tools_dir / "FFMPEG_BUILD_INFO.txt"

    with tarfile.open(archive_path, "r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            member_name = member.name.replace("\\", "/")
            if member_name.startswith("/") or ".." in Path(member_name).parts:
                continue
            base = os.path.basename(member_name)
            base_low = base.lower()
            if base_low in ("ffmpeg", "ffprobe", "ffplay") and base_low not in extracted:
                src = tf.extractfile(member)
                if src is None:
                    continue
                target = tools_dir / base_low
                with src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst, length=256 * 1024)
                try:
                    os.chmod(target, 0o755)
                except OSError:
                    pass
                extracted.add(base_low)
            elif not license_written and base_low in ("license", "license.txt", "copying.gplv3"):
                src = tf.extractfile(member)
                if src is not None:
                    with src, (tools_dir / "FFMPEG_LICENSE.txt").open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                    license_written = True
            elif base_low in ("readme.txt", "readme.md", "readme") and not build_info.exists():
                src = tf.extractfile(member)
                if src is not None:
                    with src, build_info.open("wb") as dst:
                        shutil.copyfileobj(src, dst)

    missing = {"ffmpeg", "ffprobe"} - extracted
    if missing:
        raise RuntimeError(f"Static Linux FFmpeg archive missing required binaries: {', '.join(sorted(missing))}")
    if not license_written:
        write_text(
            tools_dir / "FFMPEG_LICENSE.txt",
            "FFmpeg licensing information: https://ffmpeg.org/legal.html\n",
        )


def write_system_ffmpeg_build_info(ffmpeg, tools_dir):
    """Record the actual system FFmpeg build and identify its reported license."""
    try:
        result = subprocess.run(
            [str(ffmpeg), "-L"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=10, check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        print(f"[WARN] Could not read the system FFmpeg build information: {error}", file=sys.stderr)
        return None

    if not result.stdout.strip():
        return None
    write_text(tools_dir / "FFMPEG_BUILD_INFO.txt", result.stdout)
    notice = re.search(
        r"under the terms of the GNU (Lesser )?General Public License"
        r"[^.]*?version (2\.1|2|3)\b",
        result.stdout, re.IGNORECASE | re.DOTALL,
    )
    if not notice:
        return None

    family = "LGPL" if notice.group(1) else "GPL"
    version = notice.group(2)
    if version.isdigit():
        version += ".0"
    license_path = PROJECT_ROOT / "static" / "vendor" / "licenses" / f"{family}-{version}.txt"
    return license_path if license_path.is_file() else None


def bundle_media_tools(release_dir, use_system_ffmpeg=False):
    tools_dir = release_dir / "tools"
    tools_dir.mkdir(exist_ok=True)

    use_sys = bool(use_system_ffmpeg) or os.environ.get("ANIBASE_USE_SYSTEM_FFMPEG", "0").strip().lower() in {"1", "true", "yes"}
    if os.name != "nt" and not use_sys and platform.machine().lower() in ("x86_64", "amd64"):
        try:
            static_tar = download_static_linux_ffmpeg()
            extract_linux_ffmpeg_tarball(static_tar, tools_dir)
            return
        except Exception as err:
            print(
                f"[WARN] Could not bundle portable static Linux FFmpeg ({err}); "
                "falling back to local system FFmpeg.",
                file=sys.stderr,
            )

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
        if is_binary_dynamically_linked_to_ffmpeg(ffmpeg_target):
            print(
                "[WARN] Bundled tools/ffmpeg is dynamically linked against host libav* libraries; "
                "AniBase will automatically fall back to system ffmpeg if host libraries change.",
                file=sys.stderr,
            )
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
    reported_license = write_system_ffmpeg_build_info(ffmpeg_target, tools_dir) if os.name != "nt" else None
    license_path = reported_license or next((path for path in license_candidates if path.is_file()), None)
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


def make_desktop_installer_script():
    """Generate install-desktop.sh that writes ~/.local/share/applications/anibase.desktop with absolute paths."""
    return (
        "#!/usr/bin/env bash\n"
        "set -e\n"
        'INSTALL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        'APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"\n'
        'mkdir -p "$APPS_DIR"\n'
        'cat > "$APPS_DIR/anibase.desktop" <<EOF\n'
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Private Anime Streaming & Library Management\n"
        f'Exec="$INSTALL_DIR/{APP_NAME}"\n'
        'Icon=$INSTALL_DIR/anibase.png\n'
        "Terminal=false\n"
        "Categories=Utility;\n"
        "Keywords=anime;streaming;player;video;\n"
        "StartupWMClass=chrome-127.0.0.1___-Default\n"
        "EOF\n"
        'rm -f "$APPS_DIR/chrome-127.0.0.1___-Default.desktop"\n'
        'chmod 644 "$APPS_DIR/anibase.desktop"\n'
        'if command -v update-desktop-database >/dev/null 2>&1; then\n'
        '  update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true\n'
        "fi\n"
        'echo "Installed AniBase launcher to $APPS_DIR/anibase.desktop"\n'
    )


def make_desktop_uninstaller_script():
    """Generate uninstall-desktop.sh that removes ~/.local/share/applications/anibase.desktop."""
    return (
        "#!/usr/bin/env bash\n"
        "set -e\n"
        'APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"\n'
        'rm -f "$APPS_DIR/anibase.desktop" "$APPS_DIR/chrome-127.0.0.1___-Default.desktop"\n'
        'if command -v update-desktop-database >/dev/null 2>&1; then\n'
        '  update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true\n'
        "fi\n"
        'echo "Removed AniBase desktop launcher."\n'
    )


def copy_exe_release_files(source_dir, release_dir):
    remove_path(release_dir)
    release_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_dir, release_dir, symlinks=True)
    prune_unused_qt_artifacts(release_dir)

    for filename in ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "requirements.txt"):
        source = PROJECT_ROOT / filename
        if source.exists():
            shutil.copy2(source, release_dir / filename)

    # Linux desktop entry, application icon & installer scripts
    if not _is_windows_host():
        write_text(release_dir / "anibase.desktop", make_desktop_entry(executable=True), newline="\n")
        write_text(release_dir / "install-desktop.sh", make_desktop_installer_script(), newline="\n")
        write_text(release_dir / "uninstall-desktop.sh", make_desktop_uninstaller_script(), newline="\n")
        _write_release_desktop_icon(release_dir)

        for exec_rel in (APP_NAME, "install-desktop.sh", "uninstall-desktop.sh"):
            exe_file = release_dir / exec_rel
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

    _ignore_bytecode = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")

    for dirname in SOURCE_RELEASE_DIRS:
        source = PROJECT_ROOT / dirname
        if source.exists():
            shutil.copytree(source, release_dir / dirname, ignore=_ignore_bytecode)

    for pkgname in SOURCE_RELEASE_PACKAGES:
        source = PROJECT_ROOT / pkgname
        if source.exists():
            shutil.copytree(source, release_dir / pkgname, ignore=_ignore_bytecode)

    tools_dir = release_dir / "tools"
    tools_dir.mkdir(exist_ok=True)
    src_tools = PROJECT_ROOT / "tools"
    if src_tools.is_dir():
        win_suffixes = {".exe", ".dll", ".bat", ".cmd", ".txt", ".md"}
        for tool_file in src_tools.iterdir():
            if not tool_file.is_file():
                continue
            ext = tool_file.suffix.lower()
            # Exclude internal developer probe/helper scripts from release packages
            if ext in {".py", ".pyc", ".pyo"}:
                continue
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
        script_path = PROJECT_ROOT / "scripts" / dev_script
        if not script_path.is_file():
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
        # Linux shell launcher scripts (use --system-site-packages for system PyGObject/WebKitGTK)
        server_sh = (
            "#!/usr/bin/env bash\n"
            "set -e\n"
            'cd "$(dirname "$0")"\n'
            'if [ ! -d ".venv" ]; then\n'
            '  python3 -m venv --system-site-packages .venv\n'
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
            '  python3 -m venv --system-site-packages .venv\n'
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


def verify_linux_release_binaries(release_dir):
    """Verify Linux release executable, bundled tools/ffmpeg & tools/ffprobe, and shared library linkage."""
    release_dir = Path(release_dir)
    if os.name == "nt":
        return "skipped on Windows host"

    exe_path = release_dir / APP_NAME
    if not exe_path.is_file():
        raise FileNotFoundError(f"Missing Linux executable: {exe_path}")
    if not os.access(exe_path, os.X_OK):
        raise PermissionError(f"Linux executable is not marked executable (+x): {exe_path}")

    for stray_script in ("tools/zenity", "tools/vlc"):
        stray_path = release_dir / stray_script
        if stray_path.is_file():
            head = stray_path.read_bytes()[:64]
            if b"python" in head.lower():
                raise RuntimeError(f"Python wrapper script must not be bundled in frozen release: {stray_script}")

    clean_env = dict(os.environ)
    clean_env.pop("LD_LIBRARY_PATH", None)
    for tool_name in ("ffmpeg", "ffprobe"):
        tool_path = release_dir / "tools" / tool_name
        if not tool_path.is_file():
            raise FileNotFoundError(f"Missing bundled media tool: {tool_path}")
        if not os.access(tool_path, os.X_OK):
            raise PermissionError(f"Bundled media tool is not executable (+x): {tool_path}")
        res = subprocess.run(
            [str(tool_path), "-version"],
            capture_output=True,
            text=True,
            timeout=10,
            env=clean_env,
            check=False,
        )
        if res.returncode != 0:
            detail = (res.stderr or res.stdout or "").strip().splitlines()[:2]
            raise RuntimeError(f"Bundled {tool_name} failed to execute: {' '.join(detail)}")

    ldd_bin = shutil.which("ldd")
    internal_dir = release_dir / "_internal"
    if ldd_bin and internal_dir.is_dir():
        ldd_env = dict(clean_env)
        ldd_env["LD_LIBRARY_PATH"] = str(internal_dir)
        ldd_res = subprocess.run(
            [ldd_bin, str(exe_path)],
            capture_output=True,
            text=True,
            timeout=15,
            env=ldd_env,
            check=False,
        )
        missing_libs = [
            line.strip()
            for line in (ldd_res.stdout or "").splitlines()
            if "not found" in line
        ]
        if missing_libs:
            raise RuntimeError(
                f"{APP_NAME} has unresolved shared libraries: {'; '.join(missing_libs[:5])}"
            )
    return "AniBase (+x), tools/ffmpeg, tools/ffprobe, and shared libs verified"


def build_exe_release(release_dir, version="0.0.0", allow_python=False, use_system_ffmpeg=False):
    if allow_python:
        preflight(allow_python=True)
    else:
        preflight()

    remove_path(BUILD_DIR / APP_NAME)
    remove_path(DIST_DIR / APP_NAME)

    run_pyinstaller(version)

    built_app_dir = DIST_DIR / APP_NAME
    if not built_app_dir.exists():
        raise FileNotFoundError(f"Build output not found: {built_app_dir}")

    copy_exe_release_files(built_app_dir, release_dir)
    bundle_media_tools(release_dir, use_system_ffmpeg=use_system_ffmpeg)
    validate_packaged_assets(release_dir)
    if os.name != "nt":
        verify_linux_release_binaries(release_dir)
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


def compute_file_sha256(file_path):
    hasher = hashlib.sha256()
    with open(file_path, "rb") as handle:
        while True:
            chunk = handle.read(64 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest().lower()


def write_release_sha256_manifest(archive_path):
    """Write <archive>.sha256 and update SHA256SUMS.txt in archive_path.parent."""
    archive_path = Path(archive_path)
    digest = compute_file_sha256(archive_path)
    entry_line = f"{digest}  {archive_path.name}\n"

    sidecar_path = Path(f"{archive_path}.sha256")
    write_text(sidecar_path, entry_line, newline="\n")

    manifest_path = archive_path.parent / "SHA256SUMS.txt"
    entries = {}
    if manifest_path.is_file():
        for raw_line in manifest_path.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = raw_line.strip().split(None, 1)
            if len(parts) == 2 and re.match(r"^[0-9a-fA-F]{64}$", parts[0]):
                entries[parts[1].lstrip("*").strip()] = parts[0].lower()
    entries[archive_path.name] = digest
    manifest_text = "".join(f"{entries[name]}  {name}\n" for name in sorted(entries))
    write_text(manifest_path, manifest_text, newline="\n")
    return manifest_path


def _write_release_zip_preserving_modes(release_dir, archive_path):
    """Write a release ZIP preserving POSIX executable bits while dereferencing symlinks safely (no S_IFLNK entries)."""
    release_dir = Path(release_dir)
    base_parent = release_dir.parent
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for item in sorted(release_dir.rglob("*")):
            if item.is_dir():
                continue
            if not item.is_file():
                continue
            arcname = item.relative_to(base_parent).as_posix()
            st = item.stat()
            zinfo = zipfile.ZipInfo(arcname)
            zinfo.date_time = time.localtime(st.st_mtime)[:6]
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            mode = stat.S_IMODE(st.st_mode)
            if os.name == "nt":
                mode = 0o755 if item.suffix.lower() in {".exe", ".sh", ".bat"} else 0o644
            else:
                mode = 0o755 if (mode & 0o111) else 0o644
            zinfo.external_attr = (stat.S_IFREG | mode) << 16
            with item.open("rb") as handle:
                zf.writestr(zinfo, handle.read())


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
        _write_release_zip_preserving_modes(release_dir, archive_path)
    write_release_sha256_manifest(archive_path)
    return archive_path


def validate_remote_zip_archive(archive_path, target_platform):
    """Verify a downloaded release ZIP contains expected OS binaries and no runtime secrets."""
    forbidden_names = {
        "settings.json",
        "library.db",
        "library.db-wal",
        "library.db-shm",
        "watch_history.json",
        "watch_status.json",
        "anibase.log",
        ".vault_key",
        "mal_auth.json",
        "version_state.json",
        "mal_scrobble_cache.json",
        "mal_profile_cache.json",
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


def build_local_windows_zip(version):
    """Build the standalone Windows Release ZIP 100% locally via scripts/build_windows.py."""
    if os.name == "nt":
        raise RuntimeError(
            "Local cross-build for Linux from Windows is not supported. "
            "Run build_arch_linux.py on Arch Linux or pass --source-only."
        )
    try:
        from scripts import build_windows as win_builder
    except ImportError:
        import build_windows as win_builder

    return win_builder.build_windows_portable(version)


def main():
    parser = argparse.ArgumentParser(
        description="Build AniBase locally and store output in the releases folder."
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
        help="Build .zip release packages for BOTH Arch Linux and Windows locally (calls build_windows.py locally for Windows).",
    )
    parser.add_argument(
        "--single-platform",
        action="store_true",
        help="Only build the archive for the current host OS instead of producing both Arch Linux and Windows ZIPs.",
    )
    parser.add_argument(
        "--system-ffmpeg",
        action="store_true",
        help="Copy local system ffmpeg/ffprobe instead of bundling portable static Linux FFmpeg.",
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

    def _run_preflight(source_only=False):
        if args.allow_python:
            preflight(source_only=source_only, allow_python=True)
        else:
            preflight(source_only=source_only)

    if args.check:
        _run_preflight(source_only=args.source_only or args.package_existing)
        if args.package_existing:
            validate_existing_build()
        print('Checks passed. No build or output modified.')
        return 0

    # Validate shared inputs before starting a build or replacing an existing release.
    _run_preflight(source_only=True)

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
            bundle_media_tools(staged_release, use_system_ffmpeg=args.system_ffmpeg)
            built_exe = True
        else:
            try:
                if args.allow_python or args.system_ffmpeg:
                    built_exe = build_exe_release(
                        staged_release,
                        version,
                        allow_python=args.allow_python,
                        use_system_ffmpeg=args.system_ffmpeg,
                    )
                else:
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

        win_archive = build_local_windows_zip(version)
        print(f"Windows Local Zip Archive complete: {win_archive}")
        outputs.append(("Windows ZIP", win_archive))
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
        # Default Arch Linux release build (2 outputs):
        # 1. Build folder (releases/AniBase v<ver>/)
        # 2. Arch Linux ZIP (releases/AniBase-v<ver>-arch-linux-x86_64.zip)
        # Windows standalone AniBase.exe builds are handled separately by build_windows.py.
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

    print(f"\n=== Build Summary ({len(outputs)} outputs) ===")
    for idx, (label, path) in enumerate(outputs, 1):
        print(f"  {idx}. {label:<14}: {path}")

    if not args.keep_temp and not args.package_existing:
        cleanup_output(BUILD_DIR / APP_NAME)
        cleanup_output(DIST_DIR / APP_NAME)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
