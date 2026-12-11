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
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

try:
    from scripts import build_arch_linux as base_build
except ImportError:
    import build_arch_linux as base_build


PYTHON_EMBED_VERSION = "3.12.10"
PYTHON_EMBED_URL = (
    f"https://www.python.org/ftp/python/{PYTHON_EMBED_VERSION}/"
    f"python-{PYTHON_EMBED_VERSION}-embed-amd64.zip"
)
FFMPEG_WIN_URL = (
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
    "ffmpeg-master-latest-win64-gpl.zip"
)

PROJECT_ROOT = base_build.PROJECT_ROOT
CACHE_DIR = PROJECT_ROOT / ".cache" / "win_portable_build"
RELEASES_DIR = base_build.RELEASES_DIR


def download_cached(url: str, dest: Path, label: str) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 0:
        print(f"Using cached {label}: {dest.name}")
        return dest
    print(f"Downloading {label} from {url}...")
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "AniBase-Builder/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp, tmp_path.open("wb") as out:
        shutil.copyfileobj(resp, out, length=1024 * 256)
    tmp_path.replace(dest)
    return dest


def fetch_windows_wheels(wheels_dir: Path) -> None:
    wheels_dir.mkdir(parents=True, exist_ok=True)
    if list(wheels_dir.glob("*.whl")):
        shutil.rmtree(wheels_dir, ignore_errors=True)
        wheels_dir.mkdir(parents=True, exist_ok=True)

    # 1. Binary & pure-Python wheels for Windows x64 Python 3.12
    #    Use PySide6_Essentials directly to avoid downloading 250+ MB of unused QtWebEngine/Addons.
    win_packages = [
        "Flask>=3.0,<4.0",
        "requests>=2.31,<3.0",
        "tzdata>=2024.1",
        "watchdog>=4.0,<7.0",
        "pypresence>=4.5,<5.0",
        "PySide6_Essentials>=6.7,<7.0",
        "qrcode>=8.0,<9.0",
        "pythonnet",
        "clr_loader",
        "bottle",
        "colorama",
        "typing_extensions",
    ]
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--platform", "win_amd64",
        "--python-version", "312",
        "--only-binary=:all:",
        "--dest", str(wheels_dir),
        *win_packages,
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
            "pywebview>=5.0,<7.0",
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
            "proxy-tools",
        ],
        cwd=PROJECT_ROOT,
        check=True,
    )


def unpack_wheels(wheels_dir: Path, site_packages: Path) -> None:
    site_packages.mkdir(parents=True, exist_ok=True)
    wheels = sorted(wheels_dir.glob("*.whl"))
    if not wheels:
        raise RuntimeError(f"No .whl files found in {wheels_dir}")
    print(f"Unpacking {len(wheels)} Windows wheels into {site_packages.name}...")
    for whl in wheels:
        with zipfile.ZipFile(whl, "r") as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                target = (site_packages / member.filename).resolve()
                if not target.is_relative_to(site_packages.resolve()):
                    raise ValueError(f"Unsafe wheel entry: {member.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)


def prune_windows_pyside6(site_packages: Path) -> None:
    """Trim unused heavy PySide6 modules (WebEngine, QML, Quick, 3D, PDF, non-EN translations)."""
    pyside = site_packages / "PySide6"
    if not pyside.is_dir():
        return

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
        "QtWebEngineProcess", "designer.exe", "linguist.exe", "assistant.exe",
        "lrelease.exe", "lupdate.exe", "qmllint.exe", "qmlformat.exe", "pyside6-",
    )
    for item in list(pyside.iterdir()):
        if item.name.startswith(unused_prefixes):
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
            else:
                item.unlink(missing_ok=True)

    for subdir_name in ("qml", "examples", "include", "typesystems", "glue"):
        sub = pyside / subdir_name
        if sub.is_dir():
            shutil.rmtree(sub, ignore_errors=True)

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


def extract_windows_ffmpeg(ffmpeg_zip: Path, tools_dir: Path) -> None:
    tools_dir.mkdir(parents=True, exist_ok=True)
    found = set()
    with zipfile.ZipFile(ffmpeg_zip, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            name = Path(member.filename).name.lower()
            if name in ("ffmpeg.exe", "ffprobe.exe"):
                dest = tools_dir / name
                with zf.open(member) as src, dest.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                found.add(name)
    missing = {"ffmpeg.exe", "ffprobe.exe"} - found
    if missing:
        raise RuntimeError(f"Failed to extract from FFmpeg archive: {', '.join(sorted(missing))}")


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

    /* Prepend bundled tools and python directories to PATH */
    static wchar_t old_path[32768];
    static wchar_t new_path[32768];
    DWORD old_len = GetEnvironmentVariableW(L"PATH", old_path, 32768);
    lstrcpynW(new_path, base_dir, 32768);
    lstrcatW(new_path, L"\\tools;");
    lstrcatW(new_path, base_dir);
    lstrcatW(new_path, L"\\python;");
    if (old_len > 0 && old_len < 30000) {
        lstrcatW(new_path, old_path);
    }
    SetEnvironmentVariableW(L"PATH", new_path);

    static wchar_t pythonw[32768];
    lstrcpynW(pythonw, base_dir, 32768);
    lstrcatW(pythonw, L"\\python\\pythonw.exe");

    if (GetFileAttributesW(pythonw) == INVALID_FILE_ATTRIBUTES) {
        show_error(L"Bundled runtime python\\pythonw.exe was not found. Please re-extract AniBase.");
        return 1;
    }

    static wchar_t cmdline[32768];
    lstrcpynW(cmdline, L"\"", 32768);
    lstrcatW(cmdline, pythonw);
    lstrcatW(cmdline, L"\" \"");
    lstrcatW(cmdline, base_dir);
    lstrcatW(cmdline, L"\\tray_ui.py\"");
    if (lpCmdLine && lpCmdLine[0] != L'\0') {
        lstrcatW(cmdline, L" ");
        lstrcatW(cmdline, lpCmdLine);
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
        show_error(L"Failed to launch AniBase runtime (python\\pythonw.exe).");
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


def build_windows_portable(version: str) -> Path:
    normalized_ver = base_build.normalize_version(version)
    base_build.preflight(source_only=True)

    python_zip = download_cached(
        PYTHON_EMBED_URL,
        CACHE_DIR / f"python-{PYTHON_EMBED_VERSION}-embed-amd64.zip",
        f"Python {PYTHON_EMBED_VERSION} Windows Embeddable",
    )
    ffmpeg_zip = download_cached(
        FFMPEG_WIN_URL,
        CACHE_DIR / "ffmpeg-release-essentials.zip",
        "FFmpeg Windows Essentials",
    )
    wheels_dir = CACHE_DIR / f"wheels-py312-win64"
    fetch_windows_wheels(wheels_dir)

    RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    out_zip = RELEASES_DIR / f"{base_build.APP_NAME}-{normalized_ver}-win64.zip"

    with tempfile.TemporaryDirectory(prefix="anibase-win-portable-") as tmp_root:
        stage_dir = Path(tmp_root) / f"{base_build.APP_NAME} {normalized_ver}"
        stage_dir.mkdir(parents=True, exist_ok=True)

        # 1. Copy AniBase application files
        for filename in base_build.SOURCE_RELEASE_FILES:
            src = PROJECT_ROOT / filename
            if src.is_file():
                shutil.copy2(src, stage_dir / filename)

        for dirname in base_build.SOURCE_RELEASE_DIRS:
            shutil.copytree(PROJECT_ROOT / dirname, stage_dir / dirname)

        for pkg in base_build.SOURCE_RELEASE_PACKAGES:
            shutil.copytree(
                PROJECT_ROOT / pkg,
                stage_dir / pkg,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
            )

        # 2. Unpack Windows Embeddable Python
        py_dir = stage_dir / "python"
        py_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(python_zip, "r") as zf:
            zf.extractall(py_dir)

        # Configure python312._pth so pythonw.exe finds app root (..) and Lib\site-packages
        pth_files = list(py_dir.glob("python*._pth"))
        if not pth_files:
            raise RuntimeError("python*._pth not found in embeddable Python archive.")
        pth_file = pth_files[0]
        zip_name = pth_file.stem.replace("._pth", "") + ".zip"
        pth_content = f"{zip_name}\r\n.\r\n..\r\nLib\\site-packages\r\nimport site\r\n"
        pth_file.write_text(pth_content, encoding="utf-8")

        # 3. Unpack win_amd64 wheels & prune unused Qt modules
        site_packages = py_dir / "Lib" / "site-packages"
        unpack_wheels(wheels_dir, site_packages)
        prune_windows_pyside6(site_packages)

        # 4. Extract Windows ffmpeg.exe and ffprobe.exe
        extract_windows_ffmpeg(ffmpeg_zip, stage_dir / "tools")

        # 5. Cross-compile native Windows AniBase.exe (with embedded icon & version info)
        compile_windows_launcher_exe(stage_dir / "AniBase.exe", normalized_ver)
        (stage_dir / "README-WINDOWS.txt").write_text(
            f"AniBase {normalized_ver} - Windows Standalone Release\r\n"
            "=====================================================\r\n\r\n"
            "Tidak perlu install Python atau FFmpeg!\r\n"
            "1. Ekstrak seluruh isi ZIP ini ke folder mana saja.\r\n"
            "2. Klik ganda 'AniBase.exe' untuk langsung menjalankan AniBase.\r\n",
            encoding="utf-8",
        )

        # 6. Validate assets and pack ZIP
        base_build.validate_packaged_assets(stage_dir, executable=False)
        if out_zip.exists():
            out_zip.unlink()

        print(f"Packing Windows Portable ZIP: {out_zip.name}...")
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for item in sorted(stage_dir.rglob("*")):
                if item.is_file():
                    arcname = item.relative_to(stage_dir.parent).as_posix()
                    zf.write(item, arcname)

    size_mb = out_zip.stat().st_size / (1024 * 1024)
    print(f"Windows Portable Release complete: {out_zip} ({size_mb:.1f} MB)")
    return out_zip


def main():
    parser = argparse.ArgumentParser(description="Build standalone Windows Release ZIP with native AniBase.exe locally from Linux.")
    parser.add_argument("version", nargs="?", default=None, help="Release version (e.g. v1.5.7)")
    parser.add_argument("--check", action="store_true", help="Validate Windows build prerequisites and cross-compiler without building.")
    args = parser.parse_args()
    version = base_build.normalize_version(args.version or base_build.default_version())
    if args.check:
        base_build.preflight(source_only=True)
        kind, toolchain, _ = _find_windows_cross_toolchain()
        print(f"Checks passed ({kind}: {' '.join(toolchain)}). Target: {base_build.APP_NAME}-{version}-win64.zip. No output modified.")
        return 0
    build_windows_portable(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
