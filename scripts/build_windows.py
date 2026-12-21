#!/usr/bin/env python3
"""Build a self-contained Windows Release ZIP with a native AniBase.exe locally from Linux.

Bundles:
  - Native 64-bit Windows GUI executable: AniBase.exe (with embedded AniBase icon & version info)
  - Official Python 3.12 Windows Embeddable runtime (python/pythonw.exe + python/python.exe)
  - All win_amd64 binary wheels unpacked into python/Lib/site-packages/
  - Windows ffmpeg.exe and ffprobe.exe in tools/
  - AniBase application code, templates, and static assets

End users on Windows simply extract the ZIP and double-click AniBase.exe.
"""

import argparse
import hashlib
import hmac
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

try:
    from scripts import build_arch_linux as base_build
except ImportError:
    import build_arch_linux as base_build


PYTHON_EMBED_VERSION = "3.12.10"
PYTHON_EMBED_URL = os.environ.get(
    "ANIBASE_PYTHON_EMBED_URL",
    f"https://www.python.org/ftp/python/{PYTHON_EMBED_VERSION}/"
    f"python-{PYTHON_EMBED_VERSION}-embed-amd64.zip",
)
PYTHON_EMBED_SHA256 = os.environ.get("ANIBASE_PYTHON_EMBED_SHA256", "").strip().lower()

FFMPEG_WIN_VERSION = "9.1"
FFMPEG_WIN_URL = os.environ.get(
    "ANIBASE_FFMPEG_WIN_URL",
    f"https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-{FFMPEG_WIN_VERSION}-essentials_build.zip",
)
FFMPEG_WIN_FALLBACK_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
FFMPEG_WIN_SHA256 = os.environ.get("ANIBASE_FFMPEG_WIN_SHA256", "").strip().lower()

PROJECT_ROOT = base_build.PROJECT_ROOT
CACHE_DIR = PROJECT_ROOT / ".cache" / "win_portable_build"
RELEASES_DIR = base_build.RELEASES_DIR
APP_VERSION_ASSIGNMENT = re.compile(r'^APP_VERSION\s*=\s*"([^"\r\n]+)"[ \t]*\r?$', re.MULTILINE)


def verify_file_sha256(file_path: Path, expected_sha256: str, label: str = "") -> str:
    """Compute SHA-256 of file_path and verify it matches expected_sha256 if provided."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(64 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
    actual = hasher.hexdigest().lower()
    expected = str(expected_sha256 or "").strip().lower()
    if expected and not hmac.compare_digest(actual, expected):
        name = label or file_path.name
        raise ValueError(
            f"SHA-256 mismatch for {name}: expected {expected[:12]}..., got {actual[:12]}..."
        )
    return actual


def safe_extract_zip(archive_path: Path, dest_dir: Path) -> None:
    """Safely extract a ZIP archive into dest_dir, blocking Zip-Slip and symlink entries."""
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path, "r") as zf:
        for member in zf.infolist():
            member_name = member.filename.replace("\\", "/")
            if (
                not member_name
                or member_name.startswith("/")
                or member_name.startswith("../")
                or "/../" in member_name
                or member_name == ".."
                or member_name.endswith("/..")
            ):
                raise ValueError(f"Unsafe ZIP entry: {member.filename}")
            unix_mode = (member.external_attr >> 16) & 0o170000
            if unix_mode == stat.S_IFLNK:
                raise ValueError(f"Symlink entry not allowed in ZIP: {member.filename}")
            target = (dest_root / member_name).resolve()
            if not target.is_relative_to(dest_root):
                raise ValueError(f"Zip-Slip path detected in ZIP: {member.filename}")
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst, length=256 * 1024)


def download_cached(url: str, dest: Path, label: str, expected_sha256: str = "") -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 0:
        if expected_sha256:
            try:
                verify_file_sha256(dest, expected_sha256, label=label)
                print(f"Using verified cached {label}: {dest.name}")
                return dest
            except ValueError:
                print(f"Cached {label} failed SHA-256 check; re-downloading...")
                dest.unlink(missing_ok=True)
        else:
            print(f"Using cached {label}: {dest.name}")
            return dest
    print(f"Downloading {label} from {url}...")
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AniBase-Builder/1.0"})
        with urllib.request.urlopen(req, timeout=180) as resp, tmp_path.open("wb") as out:
            shutil.copyfileobj(resp, out, length=1024 * 256)
        if expected_sha256:
            verify_file_sha256(tmp_path, expected_sha256, label=label)
        tmp_path.replace(dest)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return dest


WIN_BINARY_PACKAGES = (
    "Flask>=3.0,<4.0",
    "requests>=2.31,<3.0",
    "tzdata>=2024.1",
    "watchdog>=4.0,<7.0",
    "pypresence>=4.5,<5.0",
    "PySide6_Essentials>=6.7,<7.0",
    "qrcode>=8.0,<9.0",
    "pythonnet>=3.0,<4.0",
    "clr_loader>=0.2,<1.0",
    "bottle>=0.12,<1.0",
    "colorama>=0.4,<1.0",
    "typing_extensions>=4.10,<5.0",
)
WIN_PYWEBVIEW_SPEC = "pywebview>=5.0,<7.0"
WIN_PROXY_TOOLS_SPEC = "proxy-tools>=0.1,<1.0"
REQUIRED_WINDOWS_SITE_PACKAGES = (
    "flask",
    "requests",
    "watchdog",
    "pypresence",
    "qrcode",
    "webview",
    "PySide6",
    "pythonnet",
    "clr_loader",
    "proxy_tools",
    "tzdata",
)


def _windows_wheels_spec_hash() -> str:
    payload = {
        "python": PYTHON_EMBED_VERSION,
        "platform": "win_amd64",
        "binary_packages": list(WIN_BINARY_PACKAGES),
        "pywebview": WIN_PYWEBVIEW_SPEC,
        "proxy_tools": WIN_PROXY_TOOLS_SPEC,
    }
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest().lower()


def fetch_windows_wheels(wheels_dir: Path, refresh: bool = False) -> None:
    wheels_dir.mkdir(parents=True, exist_ok=True)
    spec_hash = _windows_wheels_spec_hash()
    manifest_file = wheels_dir / "wheels-manifest.json"
    existing_wheels = sorted(wheels_dir.glob("*.whl"))
    if not refresh and existing_wheels and manifest_file.is_file():
        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            if manifest.get("spec_hash") == spec_hash and manifest.get("wheel_count") == len(existing_wheels):
                print(f"Using cached win_amd64 wheels ({len(existing_wheels)} .whl files, pass --refresh-wheels to redownload).")
                return
        except (OSError, ValueError):
            pass

    if existing_wheels or manifest_file.exists():
        shutil.rmtree(wheels_dir, ignore_errors=True)
        wheels_dir.mkdir(parents=True, exist_ok=True)

    # 1. Binary & pure-Python wheels for Windows x64 Python 3.12
    #    Use PySide6_Essentials directly to avoid downloading 250+ MB of unused QtWebEngine/Addons.
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--platform", "win_amd64",
        "--python-version", "312",
        "--only-binary=:all:",
        "--dest", str(wheels_dir),
        *WIN_BINARY_PACKAGES,
    ]
    print("Downloading win_amd64 binary wheels...")
    subprocess.run(cmd, cwd=PROJECT_ROOT, check=True)

    # 2. Download pywebview itself (--no-deps) so pip doesn't choke on sdist-only proxy-tools
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--platform", "win_amd64",
            "--python-version", "312",
            "--only-binary=:all:",
            "--no-deps",
            "--dest", str(wheels_dir),
            WIN_PYWEBVIEW_SPEC,
        ],
        cwd=PROJECT_ROOT,
        check=True,
    )

    # 3. Build pure-Python proxy-tools into a universal py3-none-any wheel
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            "--no-deps",
            "--wheel-dir", str(wheels_dir),
            WIN_PROXY_TOOLS_SPEC,
        ],
        cwd=PROJECT_ROOT,
        check=True,
    )

    final_wheels = sorted(wheels_dir.glob("*.whl"))
    manifest_file.write_text(
        json.dumps({"spec_hash": spec_hash, "wheel_count": len(final_wheels)}, indent=2),
        encoding="utf-8",
    )


def unpack_wheels(wheels_dir: Path, site_packages: Path) -> None:
    site_packages.mkdir(parents=True, exist_ok=True)
    wheels = sorted(wheels_dir.glob("*.whl"))
    if not wheels:
        raise RuntimeError(f"No .whl files found in {wheels_dir}")
    print(f"Unpacking {len(wheels)} Windows wheels into {site_packages.name}...")
    for whl in wheels:
        safe_extract_zip(whl, site_packages)


def verify_windows_site_packages(site_packages: Path) -> None:
    """Verify all required runtime packages exist in Windows site-packages."""
    missing = []
    for pkg in REQUIRED_WINDOWS_SITE_PACKAGES:
        if not ((site_packages / pkg).is_dir() or (site_packages / f"{pkg}.py").is_file()):
            missing.append(pkg)
    if missing:
        raise RuntimeError(
            "Windows site-packages missing required runtime package(s): " + ", ".join(missing)
        )


def prune_windows_pyside6(site_packages: Path) -> None:
    """Trim confirmed unused PySide6/QML/WebEngine bloat and non-x64 binaries while keeping opengl32sw.dll."""
    pyside = site_packages / "PySide6"
    if pyside.is_dir():
        unused_prefixes = (
            "QtWebEngine", "QtWebChannel", "QtWebSockets", "QtQuick", "QtQml",
            "Qt3D", "QtCharts", "QtDataVisualization", "QtGraphs", "QtMultimedia",
            "QtSpatialAudio", "QtDesigner", "QtUiTools", "QtHelp", "QtPdf",
            "QtPositioning", "QtLocation", "QtSensors", "QtSql", "QtTest",
            "QtTextToSpeech", "QtNetworkAuth", "QtBluetooth", "QtNfc",
            "QtRemoteObjects", "QtScxml", "QtSerialPort", "QtSerialBus",
            "QtStateMachine", "QtSvgWidgets", "QtConcurrent", "QtPrintSupport",
            "QtXml", "QtHttpServer", "QtOpenGL", "QtShaderTools",
            "Qt6WebEngine", "Qt6WebChannel", "Qt6WebSockets", "Qt6Quick", "Qt6Qml",
            "Qt63D", "Qt6Charts", "Qt6DataVisualization", "Qt6Graphs", "Qt6Multimedia",
            "Qt6SpatialAudio", "Qt6Designer", "Qt6UiTools", "Qt6Help", "Qt6Pdf",
            "Qt6Positioning", "Qt6Location", "Qt6Sensors", "Qt6Sql", "Qt6Test",
            "Qt6TextToSpeech", "Qt6NetworkAuth", "Qt6Bluetooth", "Qt6Nfc",
            "Qt6RemoteObjects", "Qt6Scxml", "Qt6SerialPort", "Qt6SerialBus",
            "Qt6StateMachine", "Qt6SvgWidgets", "Qt6Concurrent", "Qt6PrintSupport",
            "Qt6Xml", "Qt6HttpServer", "Qt6OpenGL", "Qt6ShaderTools",
            "Qt6Labs", "QtLabs",
            "QtWebEngineProcess", "designer.exe", "linguist.exe", "assistant.exe",
            "lrelease.exe", "lupdate.exe", "qmllint.exe", "qmlformat.exe", "qmlls.exe",
            "pyside6-",
        )
        for item in list(pyside.iterdir()):
            if item.name.startswith(unused_prefixes):
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)

        for subdir_name in ("qml", "examples", "include", "typesystems", "glue", "metatypes"):
            sub = pyside / subdir_name
            if sub.is_dir():
                shutil.rmtree(sub, ignore_errors=True)

        # icudtl.dat (~10 MB) is Chromium WebEngine ICU data; safe to remove when QtWebEngine is pruned
        icudtl = pyside / "resources" / "icudtl.dat"
        if icudtl.is_file():
            icudtl.unlink(missing_ok=True)

        for pyi in pyside.rglob("*.pyi"):
            pyi.unlink(missing_ok=True)

        translations = pyside / "translations"
        if translations.is_dir():
            for qm in translations.glob("*.qm"):
                if not (qm.name.endswith("_en.qm") or "_en_" in qm.name):
                    qm.unlink(missing_ok=True)

        plugins = pyside / "plugins"
        if plugins.is_dir():
            for unused_plugin in ("qmltooling", "qmllint", "multimedia", "geoservices", "position", "sensors", "sqldrivers", "texttospeech"):
                p = plugins / unused_plugin
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
            for pdf_plugin in plugins.glob("imageformats/*pdf*"):
                pdf_plugin.unlink(missing_ok=True)

    shiboken = site_packages / "shiboken6"
    if shiboken.is_dir():
        for pyi in shiboken.rglob("*.pyi"):
            pyi.unlink(missing_ok=True)

    # Remove non-x64 native binaries and debug PDB symbols from Windows x64 site-packages.
    # Keep webview/lib/runtimes/{win-arm64,win-x86} because pywebview edgechromium.py
    # calls interop_dll_path() for all three architectures unconditionally at import time.
    for non_x64_rel in (
        Path("clr_loader") / "ffi" / "dlls" / "x86",
    ):
        target = site_packages / non_x64_rel
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)

    for pdb_file in site_packages.rglob("*.pdb"):
        pdb_file.unlink(missing_ok=True)


def extract_windows_ffmpeg(ffmpeg_zip: Path, tools_dir: Path) -> None:
    tools_dir.mkdir(parents=True, exist_ok=True)
    found = set()
    license_written = False
    build_info = tools_dir / "FFMPEG_BUILD_INFO.txt"
    with zipfile.ZipFile(ffmpeg_zip, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            member_name = member.filename.replace("\\", "/")
            if member_name.startswith("/") or ".." in Path(member_name).parts:
                continue
            name = Path(member_name).name.lower()
            if name in ("ffmpeg.exe", "ffprobe.exe") and name not in found:
                dest = tools_dir / name
                with zf.open(member) as src, dest.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                found.add(name)
            elif not license_written and name in ("license", "license.txt", "copying.gplv3"):
                dest_lic = tools_dir / "FFMPEG_LICENSE.txt"
                with zf.open(member) as src, dest_lic.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                license_written = True
            elif name in ("readme.txt", "readme.md", "readme") and not build_info.exists():
                with zf.open(member) as src, build_info.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
    missing = {"ffmpeg.exe", "ffprobe.exe"} - found
    if missing:
        raise RuntimeError(f"Failed to extract from FFmpeg archive: {', '.join(sorted(missing))}")
    if not license_written:
        (tools_dir / "FFMPEG_LICENSE.txt").write_text(
            "FFmpeg licensing information: https://ffmpeg.org/legal.html\r\n",
            encoding="utf-8",
        )


_WINDOWS_LAUNCHER_C = r'''
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

static void show_error(const wchar_t *msg) {
    MessageBoxW(NULL, msg, L"AniBase", MB_OK | MB_ICONERROR);
}

static BOOL append_wstr(wchar_t *dst, size_t cap, const wchar_t *src) {
    if (!dst || !src || cap == 0) {
        return FALSE;
    }
    size_t cur = 0;
    while (cur < cap && dst[cur] != L'\0') {
        ++cur;
    }
    if (cur >= cap) {
        dst[cap - 1] = L'\0';
        return FALSE;
    }
    size_t i = 0;
    while (src[i] != L'\0') {
        if (cur + 1 >= cap) {
            dst[cur] = L'\0';
            return FALSE;
        }
        dst[cur++] = src[i++];
    }
    dst[cur] = L'\0';
    return TRUE;
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, LPWSTR lpCmdLine, int nShowCmd) {
    (void)hInst;
    (void)hPrev;
    (void)nShowCmd;

    wchar_t exe_path[32768];
    DWORD len = GetModuleFileNameW(NULL, exe_path, 32768);
    if (len == 0 || len >= 32768) {
        show_error(L"Unable to determine AniBase installation directory.");
        return 1;
    }

    wchar_t base_dir[32768];
    lstrcpynW(base_dir, exe_path, 32768);
    wchar_t *last_sep = NULL;
    for (wchar_t *p = base_dir; *p; ++p) {
        if (*p == L'\\' || *p == L'/') {
            last_sep = p;
        }
    }
    if (last_sep) {
        *last_sep = L'\0';
    }
    SetCurrentDirectoryW(base_dir);

    /* Prepend bundled tools and python directories to PATH safely */
    static wchar_t old_path[32768];
    static wchar_t new_path[32768];
    DWORD old_len = GetEnvironmentVariableW(L"PATH", old_path, 32768);
    new_path[0] = L'\0';
    if (append_wstr(new_path, 32768, base_dir)
        && append_wstr(new_path, 32768, L"\\tools;")
        && append_wstr(new_path, 32768, base_dir)
        && append_wstr(new_path, 32768, L"\\python;")) {
        if (old_len > 0 && old_len < 32768) {
            append_wstr(new_path, 32768, old_path);
        }
        SetEnvironmentVariableW(L"PATH", new_path);
    }
    SetEnvironmentVariableW(L"PYTHONUTF8", L"1");
    SetEnvironmentVariableW(L"ANIBASE_PORTABLE_EXE", exe_path);

    static wchar_t pythonw[32768];
    pythonw[0] = L'\0';
    if (!append_wstr(pythonw, 32768, base_dir)
        || !append_wstr(pythonw, 32768, L"\\python\\pythonw.exe")) {
        show_error(L"AniBase installation path is too long.");
        return 1;
    }

    if (GetFileAttributesW(pythonw) == INVALID_FILE_ATTRIBUTES) {
        show_error(L"Bundled runtime python\\pythonw.exe was not found. Please re-extract AniBase.");
        return 1;
    }

    static wchar_t cmdline[32768];
    cmdline[0] = L'\0';
    BOOL cmd_ok = append_wstr(cmdline, 32768, L"\"")
        && append_wstr(cmdline, 32768, pythonw)
        && append_wstr(cmdline, 32768, L"\" \"")
        && append_wstr(cmdline, 32768, base_dir)
        && append_wstr(cmdline, 32768, L"\\tray_ui.py\"");
    if (cmd_ok && lpCmdLine && lpCmdLine[0] != L'\0') {
        cmd_ok = append_wstr(cmdline, 32768, L" ")
            && append_wstr(cmdline, 32768, lpCmdLine);
    }
    if (!cmd_ok) {
        show_error(L"Command line exceeds maximum supported length.");
        return 1;
    }

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);

    BOOL ok = CreateProcessW(
        pythonw,
        cmdline,
        NULL,
        NULL,
        FALSE,
        CREATE_NO_WINDOW,
        NULL,
        base_dir,
        &si,
        &pi
    );
    if (!ok) {
        DWORD err_code = GetLastError();
        wchar_t err_buf[256];
        wsprintfW(
            err_buf,
            L"Failed to launch AniBase runtime (python\\pythonw.exe). Windows error code: %lu",
            (unsigned long)err_code
        );
        show_error(err_buf);
        return 1;
    }

    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return 0;
}
'''


def _find_windows_cross_toolchain():
    """Return ('mingw', gcc, windres) or ('zig', zig_cmd_list, None)."""
    mingw_gcc = shutil.which("x86_64-w64-mingw32-gcc")
    if mingw_gcc:
        return "mingw", [mingw_gcc], shutil.which("x86_64-w64-mingw32-windres")

    zig_bin = shutil.which("zig")
    if zig_bin:
        return "zig", [zig_bin], None

    try:
        import ziglang  # noqa: F401
        return "zig", [sys.executable, "-m", "ziglang"], None
    except ImportError:
        pass

    raise RuntimeError(
        "No Windows cross-compiler found. Install 'ziglang' (pip install ziglang) "
        "or 'mingw-w64-gcc' (sudo pacman -S mingw-w64-gcc) to compile AniBase.exe locally."
    )


def compile_windows_launcher_exe(dest_exe: Path, version: str) -> Path:
    """Cross-compile a native 64-bit Windows GUI AniBase.exe with embedded icon and version info."""
    kind, toolchain, windres = _find_windows_cross_toolchain()
    numeric = base_build.parse_version_tuple(str(version).lstrip("vV"))
    numeric = (numeric + (0, 0, 0))[:3]
    ver_commas = f"{numeric[0]},{numeric[1]},{numeric[2]},0"
    ver_dots = f"{numeric[0]}.{numeric[1]}.{numeric[2]}.0"

    with tempfile.TemporaryDirectory(prefix="anibase-exe-build-") as build_tmp:
        tmp_dir = Path(build_tmp)
        c_file = tmp_dir / "launcher.c"
        c_file.write_text(_WINDOWS_LAUNCHER_C, encoding="utf-8")

        res_inputs = []
        icon_src = PROJECT_ROOT / "static" / "favicon.ico"
        rc_lines = []
        if icon_src.is_file():
            shutil.copy2(icon_src, tmp_dir / "anibase.ico")
            rc_lines.append('1 ICON "anibase.ico"')
        rc_lines.append(
            f"""
1 VERSIONINFO
FILEVERSION {ver_commas}
PRODUCTVERSION {ver_commas}
FILEFLAGSMASK 0x3fL
FILEFLAGS 0x0L
FILEOS 0x40004L
FILETYPE 0x1L
FILESUBTYPE 0x0L
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904B0"
    BEGIN
      VALUE "CompanyName", "{base_build.APP_PUBLISHER}"
      VALUE "FileDescription", "AniBase Desktop Application"
      VALUE "FileVersion", "{ver_dots}"
      VALUE "InternalName", "AniBase.exe"
      VALUE "OriginalFilename", "AniBase.exe"
      VALUE "ProductName", "AniBase"
      VALUE "ProductVersion", "{ver_dots}"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x409, 1200
  END
END
"""
        )
        rc_file = tmp_dir / "anibase.rc"
        rc_file.write_text("\n".join(rc_lines), encoding="utf-8")

        if kind == "mingw":
            if windres:
                res_obj = tmp_dir / "anibase.res.o"
                subprocess.run(
                    [windres, str(rc_file), "-O", "coff", "-o", str(res_obj)],
                    cwd=tmp_dir,
                    check=True,
                )
                res_inputs.append(str(res_obj))
            cmd = [
                *toolchain,
                "-Os",
                "-s",
                "-municode",
                "-mwindows",
                str(c_file),
                *res_inputs,
                "-o", str(dest_exe),
                "-luser32",
                "-lkernel32",
            ]
        else:
            res_file = tmp_dir / "anibase.res"
            subprocess.run(
                [*toolchain, "rc", str(rc_file), str(res_file)],
                cwd=tmp_dir,
                check=True,
            )
            res_inputs.append(str(res_file))
            cmd = [
                *toolchain,
                "cc",
                "-target", "x86_64-windows-gnu",
                "-Os",
                "-s",
                "-municode",
                "-Wl,--subsystem,windows",
                str(c_file),
                *res_inputs,
                "-o", str(dest_exe),
                "-luser32",
                "-lkernel32",
            ]

        print(f"Cross-compiling native Windows AniBase.exe ({kind})...")
        subprocess.run(cmd, cwd=tmp_dir, check=True)

    if not dest_exe.is_file() or dest_exe.stat().st_size == 0:
        raise RuntimeError("Failed to produce AniBase.exe.")
    return dest_exe


def validate_windows_release_zip(zip_path: Path) -> None:
    """Validate Windows standalone ZIP integrity, PE header, required runtime files, and absence of secrets/pyc/symlinks."""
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
    required_suffixes = (
        "anibase.exe",
        "tray_ui.py",
        "main.py",
        "python/pythonw.exe",
        "tools/ffmpeg.exe",
        "tools/ffprobe.exe",
        "tools/ffmpeg_license.txt",
    )

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]
        if not infos:
            raise ValueError(f"Windows release archive is empty: {zip_path}")

        names = []
        pth_entry = None
        exe_entry = None
        for info in infos:
            unix_type = (info.external_attr >> 16) & 0o170000
            if unix_type == stat.S_IFLNK:
                raise ValueError(f"Symlink entry not allowed in Windows release ZIP: {info.filename}")
            norm = info.filename.replace("\\", "/")
            parts = norm.split("/")
            if norm.startswith("/") or ".." in parts:
                raise ValueError(f"Unsafe path in Windows release ZIP: {info.filename}")
            low = norm.lower()
            base_low = os.path.basename(low)
            if base_low in forbidden_names:
                raise RuntimeError(f"Windows release ZIP contains private runtime file: {norm}")
            if "__pycache__" in parts or low.endswith((".pyc", ".pyo")):
                raise RuntimeError(f"Windows release ZIP contains Python bytecode: {norm}")
            names.append(low)
            if low.endswith("/anibase.exe") or low == "anibase.exe":
                exe_entry = info
            if "/python/python" in low and low.endswith("._pth"):
                pth_entry = info

        for suffix in required_suffixes:
            if not any(n == suffix or n.endswith(f"/{suffix}") for n in names):
                raise RuntimeError(f"Windows release ZIP missing required entry: {suffix}")

        if exe_entry is None or zf.read(exe_entry)[:2] != b"MZ":
            raise RuntimeError("Windows release ZIP AniBase.exe does not have a valid PE (MZ) header.")

        if pth_entry is None:
            raise RuntimeError("Windows release ZIP missing python*._pth configuration.")
        pth_text = zf.read(pth_entry).decode("utf-8", errors="replace")
        if "site-packages" not in pth_text or "import site" not in pth_text:
            raise RuntimeError("Windows release ZIP python*._pth is missing site-packages or import site.")

        release_root = exe_entry.filename.rpartition("/")[0]
        prefix = f"{base_build.APP_NAME} "
        if not release_root.startswith(prefix):
            raise RuntimeError("Windows release ZIP is missing its versioned root folder.")
        release_version = release_root[len(prefix):].removeprefix("v").removeprefix("V")
        try:
            constants = zf.read(f"{release_root}/anibase/constants.py").decode("utf-8")
        except KeyError as error:
            raise RuntimeError("Windows release ZIP is missing anibase/constants.py.") from error
        versions = APP_VERSION_ASSIGNMENT.findall(constants)
        if versions != [release_version]:
            raise RuntimeError(f"Windows package runtime version {versions!r} does not match {release_version}.")


def build_windows_portable(version: str, refresh_wheels: bool = False) -> Path:
    normalized_ver = base_build.normalize_version(version)
    # Windows portable always bundles official Python 3.12.10 embeddable + cp312 wheels,
    # independent of the Linux host Python version.
    base_build.preflight(source_only=True, allow_python=True)

    python_zip = download_cached(
        PYTHON_EMBED_URL,
        CACHE_DIR / f"python-{PYTHON_EMBED_VERSION}-embed-amd64.zip",
        f"Python {PYTHON_EMBED_VERSION} Windows Embeddable",
        expected_sha256=PYTHON_EMBED_SHA256,
    )
    try:
        ffmpeg_zip = download_cached(
            FFMPEG_WIN_URL,
            CACHE_DIR / f"ffmpeg-{FFMPEG_WIN_VERSION}-essentials_build.zip",
            f"FFmpeg {FFMPEG_WIN_VERSION} Windows Essentials",
            expected_sha256=FFMPEG_WIN_SHA256,
        )
    except urllib.error.HTTPError as err:
        if (
            err.code == 404
            and not os.environ.get("ANIBASE_FFMPEG_WIN_URL")
            and not FFMPEG_WIN_SHA256
            and FFMPEG_WIN_URL != FFMPEG_WIN_FALLBACK_URL
        ):
            print(
                f"Pinned FFmpeg {FFMPEG_WIN_VERSION} returned 404; "
                f"falling back to {FFMPEG_WIN_FALLBACK_URL}..."
            )
            ffmpeg_zip = download_cached(
                FFMPEG_WIN_FALLBACK_URL,
                CACHE_DIR / "ffmpeg-release-essentials.zip",
                "FFmpeg Windows Release Essentials",
            )
        else:
            raise
    wheels_dir = CACHE_DIR / "wheels-py312-win64"
    fetch_windows_wheels(wheels_dir, refresh=refresh_wheels)

    RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    out_zip = RELEASES_DIR / f"{base_build.APP_NAME}-{normalized_ver}-win64.zip"

    _ignore_bytecode = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
    with tempfile.TemporaryDirectory(prefix=".anibase-win-portable-", dir=RELEASES_DIR) as tmp_root:
        stage_dir = Path(tmp_root) / f"{base_build.APP_NAME} {normalized_ver}"
        stage_dir.mkdir(parents=True, exist_ok=True)

        # 1. Copy AniBase application files
        for filename in base_build.SOURCE_RELEASE_FILES:
            src = PROJECT_ROOT / filename
            if src.is_file():
                shutil.copy2(src, stage_dir / filename)

        for dirname in base_build.SOURCE_RELEASE_DIRS:
            shutil.copytree(PROJECT_ROOT / dirname, stage_dir / dirname, ignore=_ignore_bytecode)

        for pkg in base_build.SOURCE_RELEASE_PACKAGES:
            shutil.copytree(PROJECT_ROOT / pkg, stage_dir / pkg, ignore=_ignore_bytecode)

        constants_path = stage_dir / "anibase" / "constants.py"
        runtime_version = normalized_ver[1:]
        constants, replacements = APP_VERSION_ASSIGNMENT.subn(
            lambda _match: f"APP_VERSION = {json.dumps(runtime_version, ensure_ascii=False)}",
            constants_path.read_text(encoding="utf-8"),
        )
        if replacements != 1:
            raise RuntimeError("Expected exactly one APP_VERSION assignment in anibase/constants.py.")
        constants_path.write_text(constants, encoding="utf-8", newline="\n")

        # 2. Unpack Windows Embeddable Python safely (anti Zip-Slip & symlink)
        py_dir = stage_dir / "python"
        safe_extract_zip(python_zip, py_dir)

        # Configure python312._pth so pythonw.exe finds app root (..) and Lib\site-packages
        pth_files = list(py_dir.glob("python*._pth"))
        if not pth_files:
            raise RuntimeError("python*._pth not found in embeddable Python archive.")
        pth_file = pth_files[0]
        zip_name = pth_file.stem.replace("._pth", "") + ".zip"
        pth_content = f"{zip_name}\r\n.\r\n..\r\nLib\\site-packages\r\nimport site\r\n"
        pth_file.write_text(pth_content, encoding="utf-8")

        # 3. Unpack win_amd64 wheels, prune dead Qt/non-x64 bloat, and verify core runtime modules
        site_packages = py_dir / "Lib" / "site-packages"
        unpack_wheels(wheels_dir, site_packages)
        prune_windows_pyside6(site_packages)
        verify_windows_site_packages(site_packages)

        # 4. Extract Windows ffmpeg.exe, ffprobe.exe, and FFMPEG_LICENSE.txt
        extract_windows_ffmpeg(ffmpeg_zip, stage_dir / "tools")

        # 5. Cross-compile native Windows AniBase.exe (with embedded icon & version info)
        compile_windows_launcher_exe(stage_dir / "AniBase.exe", normalized_ver)
        (stage_dir / "README-WINDOWS.txt").write_text(
            f"AniBase {normalized_ver} - Windows Standalone Release\r\n"
            "=====================================================\r\n\r\n"
            "No Python or FFmpeg installation required.\r\n"
            "1. Extract the full contents of this ZIP archive to any folder.\r\n"
            "2. Double-click 'AniBase.exe' to launch AniBase.\r\n"
            "The desktop window uses Microsoft Edge WebView2 Runtime. If WebView2 is "
            "unavailable, AniBase opens in your default web browser.\r\n",
            encoding="utf-8",
        )

        # 6. Validate assets, pack ZIP, and validate final archive
        base_build.validate_packaged_assets(stage_dir, executable=False)
        print(f"Packing Windows Portable ZIP: {out_zip.name}...")
        # Write candidate ZIP directly inside RELEASES_DIR (not TemporaryDirectory)
        # so NTFS inherits RELEASES_DIR ACLs instead of keeping restricted temp ACLs.
        candidate_zip = RELEASES_DIR / f".{out_zip.name}.{os.getpid()}.tmp"
        try:
            with zipfile.ZipFile(candidate_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                for item in sorted(stage_dir.rglob("*")):
                    if item.is_file():
                        arcname = item.relative_to(stage_dir.parent).as_posix()
                        zf.write(item, arcname)

            validate_windows_release_zip(candidate_zip)
            candidate_zip.replace(out_zip)
        finally:
            candidate_zip.unlink(missing_ok=True)
    base_build.write_release_sha256_manifest(out_zip)
    size_mb = out_zip.stat().st_size / (1024 * 1024)
    print(f"Windows Portable Release complete: {out_zip} ({size_mb:.1f} MB)")
    return out_zip


def main():
    parser = argparse.ArgumentParser(description="Build standalone Windows Release ZIP with native AniBase.exe locally from Linux.")
    parser.add_argument("version", nargs="?", default=None, help="Release version (e.g. v1.5.7)")
    parser.add_argument("--check", action="store_true", help="Validate Windows build prerequisites and cross-compiler without building.")
    parser.add_argument("--refresh-wheels", action="store_true", help="Force re-downloading win_amd64 wheels instead of reusing cached wheels.")
    args = parser.parse_args()
    version = base_build.normalize_version(args.version or base_build.default_version())
    if args.check:
        base_build.preflight(source_only=True, allow_python=True)
        kind, toolchain, _ = _find_windows_cross_toolchain()
        print(f"Checks passed ({kind}: {' '.join(toolchain)}). Target: {base_build.APP_NAME}-{version}-win64.zip. No output modified.")
        return 0
    build_windows_portable(version, refresh_wheels=args.refresh_wheels)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
