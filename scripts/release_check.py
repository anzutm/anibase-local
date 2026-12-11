import py_compile
import subprocess
import sys
import os
import argparse
from pathlib import Path

try:
    from scripts.build_arch_linux import validate_assets
except ImportError:
    from build_arch_linux import validate_assets


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RELEASES_DIR = PROJECT_ROOT / "releases"
APP_NAME = "AniBase"
EXE_NAME = "AniBase.exe" if os.name == "nt" else "AniBase"
REQUIRED_PROJECT_FILES = ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md")
TOOL_SUFFIX = ".exe" if os.name == "nt" else ""
REQUIRED_PORTABLE_TOOLS = (
    f"tools/ffmpeg{TOOL_SUFFIX}",
    f"tools/ffprobe{TOOL_SUFFIX}",
    "tools/FFMPEG_LICENSE.txt",
)
COMPILE_TARGETS = ("main.py", "tray_ui.py", "scripts/build_arch_linux.py", "scripts/build_windows.py", "scripts/release_check.py")
PRIVATE_RUNTIME_FILES = {
    "settings.json",
    "library.db",
    "watch_history.json",
    "watch_status.json",
    "anibase.log",
}


def print_result(ok, label, detail=""):
    status = "PASS" if ok else "FAIL"
    suffix = f" - {detail}" if detail else ""
    print(f"[{status}] {label}{suffix}")


def run_step(label, func):
    try:
        detail = func()
    except Exception as error:
        print_result(False, label, str(error))
        return False

    print_result(True, label, detail)
    return True


def compile_targets():
    for filename in COMPILE_TARGETS:
        path = PROJECT_ROOT / filename
        if not path.exists():
            raise FileNotFoundError(f"{filename} not found")
        py_compile.compile(str(path), doraise=True)
    anibase_dir = PROJECT_ROOT / "anibase"
    if anibase_dir.is_dir():
        for py_file in anibase_dir.rglob("*.py"):
            py_compile.compile(str(py_file), doraise=True)
    return ", ".join(COMPILE_TARGETS) + ", anibase/**/*.py"


def run_unit_tests():
    tests_dir = PROJECT_ROOT / "tests"
    if not tests_dir.is_dir():
        raise FileNotFoundError("tests directory not found")

    command = [sys.executable, "-W", "error::ResourceWarning", "-m", "unittest", "discover", "-s", "tests", "-v"]
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if result.returncode != 0:
        output = (result.stdout or "").strip()
        if output:
            print(output)
        raise RuntimeError(f"unit tests failed with exit code {result.returncode}")
    return "unittest discover passed"


def release_dirs():
    if not RELEASES_DIR.exists():
        return []
    return [
        path
        for path in RELEASES_DIR.iterdir()
        if path.is_dir() and path.name.startswith(f"{APP_NAME} v")
    ]


def latest_release_dir():
    candidates = release_dirs()
    if not candidates:
        raise FileNotFoundError(f"release directory not found in {RELEASES_DIR}")
    return max(candidates, key=lambda path: path.stat().st_mtime)


def check_latest_release_folder():
    release_dir = latest_release_dir()
    return str(release_dir.relative_to(PROJECT_ROOT))


def check_executable():
    release_dir = latest_release_dir()
    exe_path = release_dir / EXE_NAME
    if not exe_path.is_file():
        raise FileNotFoundError(f"{exe_path.relative_to(PROJECT_ROOT)} not found")
    return str(exe_path.relative_to(PROJECT_ROOT))


def check_no_private_runtime_files():
    release_dir = latest_release_dir()
    found = []
    for path in release_dir.rglob("*"):
        if path.is_file() and path.name in PRIVATE_RUNTIME_FILES:
            found.append(str(path.relative_to(PROJECT_ROOT)))
    if found:
        raise RuntimeError("private runtime files found in release package: " + ", ".join(found))
    return "no private runtime files (settings/db/history/status/log) bundled"


def check_required_release_files():
    release_dir = latest_release_dir()
    missing = [
        filename
        for filename in REQUIRED_PROJECT_FILES
        if not (release_dir / filename).is_file()
    ]
    if missing:
        raise FileNotFoundError("required release files missing: " + ", ".join(missing))
    return ", ".join(REQUIRED_PROJECT_FILES)


def check_portable_media_tools():
    release_dir = latest_release_dir()
    missing = [
        filename for filename in REQUIRED_PORTABLE_TOOLS
        if not (release_dir / filename).is_file()
    ]
    if missing:
        raise FileNotFoundError("portable tools missing: " + ", ".join(missing))
    return ", ".join(REQUIRED_PORTABLE_TOOLS)


def check_project_assets():
    validate_assets(PROJECT_ROOT)
    return 'templates, Home motion, player ASS/WASM, Inter font, and licenses complete'


def check_release_assets():
    validate_assets(latest_release_dir() / '_internal')
    return '_internal runtime assets complete; valid WASM/WOFF2 headers'


def main():
    parser = argparse.ArgumentParser(description='Validate AniBase project or release package without running a build.')
    parser.add_argument('--project-only', action='store_true',
                        help='Validate source and unit tests without requiring a release folder.')
    args = parser.parse_args()
    print("AniBase release check")
    print("=" * 22)

    checks = [
        ("py_compile", compile_targets),
        ("unit tests", run_unit_tests),
        ("project runtime assets", check_project_assets),
    ]
    if not args.project_only:
        checks += [
            ("latest release folder", check_latest_release_folder),
            (f"{EXE_NAME} exists", check_executable),
            ("portable FFmpeg/FFprobe exist", check_portable_media_tools),
            ("no private runtime files bundled", check_no_private_runtime_files),
            ("release docs/licenses exist", check_required_release_files),
            ("release player/Home assets", check_release_assets),
        ]

    results = [run_step(label, func) for label, func in checks]
    passed = sum(1 for ok in results if ok)
    total = len(results)

    print("=" * 22)
    if all(results):
        detail = 'project source validated; release package not checked' if args.project_only else 'release package check succeeded'
        print(f"SUMMARY: PASS ({passed}/{total}) - {detail}.")
        return 0

    print(f"SUMMARY: FAIL ({passed}/{total}) - resolve FAIL items before creating a GitHub release.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
