# anibase/utils.py
"""Fungsi pembantu murni (pure utility functions) untuk subprocess,
jalur berkas, normalisasi, penanganan JSON atomik, dan migrasi direktori."""

import os
import sys
import subprocess
import shutil
import json
import re
import html
import socket
import stat
import ipaddress
import threading
import time
from datetime import datetime
from urllib.parse import urlparse

import anibase.constants as constants
from anibase.logging import app_log, debug_log

def hidden_subprocess_kwargs():
    if os.name != "nt":
        return {}

    kwargs = {}
    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if create_no_window:
        kwargs["creationflags"] = create_no_window

    startupinfo_type = getattr(subprocess, "STARTUPINFO", None)
    if startupinfo_type is not None:
        startupinfo = startupinfo_type()
        startupinfo.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
        startupinfo.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
        kwargs["startupinfo"] = startupinfo

    return kwargs

def sanitize_log_text(text, max_len=240):
    """Sanitize untrusted/raw HTTP response text for single-line logging (prevents log injection & spam)."""
    if text is None:
        return ""
    cleaned = " ".join(str(text).replace("\r", " ").replace("\n", " ").split())
    if len(cleaned) > max_len:
        return cleaned[: max(0, max_len - 3)] + "..."
    return cleaned


def build_clean_host_env(base_env=None):
    """Return an env dict with PyInstaller _internal paths stripped from LD_LIBRARY_PATH on Linux."""
    env = dict(os.environ if base_env is None else base_env)
    if os.name == "nt":
        return env
    if "LD_LIBRARY_PATH_ORIG" in env:
        orig = env.get("LD_LIBRARY_PATH_ORIG") or ""
        if orig:
            env["LD_LIBRARY_PATH"] = orig
        else:
            env.pop("LD_LIBRARY_PATH", None)
    elif "LD_LIBRARY_PATH_ORIG" in os.environ:
        orig = os.environ["LD_LIBRARY_PATH_ORIG"]
        if orig:
            env["LD_LIBRARY_PATH"] = orig
        else:
            env.pop("LD_LIBRARY_PATH", None)
    elif "LD_LIBRARY_PATH" in env:
        cleaned = [p for p in env["LD_LIBRARY_PATH"].split(":") if p and "_internal" not in p]
        if cleaned:
            env["LD_LIBRARY_PATH"] = ":".join(cleaned)
        else:
            env.pop("LD_LIBRARY_PATH", None)
    return env


def with_hidden_subprocess_window(kwargs):
    merged = dict(kwargs)
    low_priority = merged.pop("low_priority", False)
    for key, value in hidden_subprocess_kwargs().items():
        if key == "creationflags":
            merged[key] = merged.get(key, 0) | value
        else:
            merged.setdefault(key, value)
    if os.name == "nt" and low_priority:
        # IDLE_PRIORITY_CLASS (0x00000040) ensures background tasks (FFmpeg thumbnails/previews)
        # only run when no other process/thread needs CPU or disk I/O, preventing media stream lag.
        merged["creationflags"] = merged.get("creationflags", 0) | 0x00000040
    elif os.name != "nt":
        # When running frozen under PyInstaller on Linux, LD_LIBRARY_PATH contains _internal.
        # This breaks external binaries like system ffmpeg/ffprobe/vlc due to library version mismatch.
        merged["env"] = build_clean_host_env(merged.get("env"))
    return merged

def run_hidden_subprocess(args, **kwargs):
    return subprocess.run(args, **with_hidden_subprocess_window(kwargs))

def popen_hidden_subprocess(args, **kwargs):
    return subprocess.Popen(args, **with_hidden_subprocess_window(kwargs))


def popen_gui_subprocess(args, **kwargs):
    """Launch a GUI subprocess without SW_HIDE on Windows, while keeping clean env/session on Linux."""
    merged = dict(kwargs)
    if os.name != "nt":
        merged.setdefault("start_new_session", True)
        merged["env"] = build_clean_host_env(merged.get("env"))
    return subprocess.Popen(args, **merged)

def get_application_dir():
    if getattr(sys, "frozen", False):
        return os.path.abspath(os.path.dirname(sys.executable))
    pkg_dir = os.path.abspath(os.path.dirname(__file__))
    return os.path.abspath(os.path.dirname(pkg_dir))

def get_resource_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.abspath(sys._MEIPASS)
    return get_application_dir()

_BUNDLED_MEDIA_TOOL_PROBE_CACHE = {}


def _is_bundled_media_tool_runnable(bundled_path):
    """Probe a bundled Linux media binary once to guard against broken dynamic shared-library linkage."""
    if os.name == "nt":
        return True
    cached = _BUNDLED_MEDIA_TOOL_PROBE_CACHE.get(bundled_path)
    if cached is not None:
        return cached
    ok = False
    try:
        res = subprocess.run(
            [bundled_path, "-version"],
            capture_output=True,
            timeout=3,
            env=build_clean_host_env(),
            check=False,
        )
        ok = res.returncode == 0
    except OSError:
        ok = False
    except subprocess.TimeoutExpired:
        ok = False
    _BUNDLED_MEDIA_TOOL_PROBE_CACHE[bundled_path] = ok
    return ok


def is_windows_portable_install():
    """Return True when running inside the AniBase Windows standalone portable bundle (AniBase.exe + python/pythonw.exe)."""
    if os.name != "nt":
        return False
    portable_exe = os.environ.get("ANIBASE_PORTABLE_EXE", "").strip()
    if portable_exe and os.path.isfile(portable_exe):
        return True
    app_dir = get_application_dir()
    return (
        os.path.isfile(os.path.join(app_dir, "AniBase.exe"))
        and os.path.isfile(os.path.join(app_dir, "python", "pythonw.exe"))
    )


def get_media_tool_path(name):
    executable = f"{name}.exe" if os.name == "nt" else name
    bundled_path = os.path.join(get_application_dir(), "tools", executable)
    is_bundled_runtime = getattr(sys, "frozen", False) or is_windows_portable_install()
    if is_bundled_runtime and os.path.isfile(bundled_path):
        if _is_bundled_media_tool_runnable(bundled_path):
            return bundled_path
        system_tool = shutil.which(name)
        if system_tool:
            return system_tool
        return bundled_path
    return shutil.which(name) or name

def get_local_app_data_dir(app_data_dir_name):
    if os.name != "nt":
        xdg_data_home = os.environ.get("XDG_DATA_HOME", "").strip()
        if not xdg_data_home:
            xdg_data_home = os.path.join(os.path.expanduser("~"), ".local", "share")
        return os.path.abspath(os.path.join(xdg_data_home, app_data_dir_name))

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        return os.path.abspath(os.path.join(local_app_data, app_data_dir_name))

    return os.path.abspath(
        os.path.join(os.path.expanduser("~"), "AppData", "Local", app_data_dir_name)
    )

def get_user_data_dir():
    enabled_values = {"1", "true", "yes", "on"}
    use_project_runtime = any(
        os.environ.get(env_name, "").strip().lower() in enabled_values
        for env_name in constants.PROJECT_RUNTIME_ENV_NAMES
    )
    if use_project_runtime and not getattr(sys, "frozen", False):
        return get_application_dir()

    return get_local_app_data_dir(constants.APP_DATA_DIR_NAME)

def get_protected_cache_files():
    return {
        os.path.abspath(constants.DB_PATH),
        os.path.abspath(constants.SETTINGS_FILE),
        os.path.abspath(constants.WATCH_HISTORY_FILE),
        os.path.abspath(constants.WATCH_STATUS_FILE),
        os.path.abspath(f"{constants.WATCH_HISTORY_FILE}.bak"),
        os.path.abspath(f"{constants.WATCH_STATUS_FILE}.bak"),
        os.path.abspath(constants.MAL_AUTH_FILE),
        os.path.abspath(constants.MAL_SCROBBLE_CACHE),
    }

def get_active_cache_dir():
    return os.path.abspath(os.path.dirname(constants.DB_PATH) or constants.CACHE_DIR)

def get_runtime_directories():
    return [
        constants.USER_DATA_DIR,
        constants.CACHE_DIR,
        constants.LOG_DIR,
        constants.RUNTIME_DIR,
        constants.TEMP_DIR,
        constants.POSTER_CACHE,
        constants.BANNER_CACHE,
        constants.THUMBNAIL_CACHE,
        constants.METADATA_CACHE,
        constants.CHARACTER_CACHE,
        constants.EPISODE_CACHE,
        constants.SUBTITLE_CACHE,
        constants.SEIYUU_CACHE,
    ]

def ensure_runtime_directories():
    for directory in get_runtime_directories():
        os.makedirs(directory, exist_ok=True)

def copy_file_if_missing(source, destination, label):
    if not os.path.isfile(source):
        return None
    if os.path.exists(destination):
        return None

    os.makedirs(os.path.dirname(destination), exist_ok=True)
    shutil.copy2(source, destination)
    return f"Migration copied {label}."

def copy_tree_missing(source_dir, destination_dir, label):
    if not os.path.isdir(source_dir):
        return None

    copied = 0
    skipped = 0
    for root, _dirs, files in os.walk(source_dir):
        relative_root = os.path.relpath(root, source_dir)
        target_root = (
            destination_dir
            if relative_root == "."
            else os.path.join(destination_dir, relative_root)
        )
        os.makedirs(target_root, exist_ok=True)

        for filename in files:
            source = os.path.join(root, filename)
            destination = os.path.join(target_root, filename)
            if os.path.exists(destination):
                skipped += 1
                continue
            shutil.copy2(source, destination)
            copied += 1

    if copied:
        return f"Migration processed {label}: copied={copied}; skipped_existing={skipped}."

    return None

def migrate_legacy_user_data_dirs():
    if os.path.abspath(constants.USER_DATA_DIR) == os.path.abspath(constants.APP_DIR):
        return []

    messages = []
    for legacy_name in constants.LEGACY_APP_DATA_DIR_NAMES:
        legacy_dir = get_local_app_data_dir(legacy_name)
        if os.path.abspath(legacy_dir) == os.path.abspath(constants.USER_DATA_DIR):
            continue

        message = copy_tree_missing(
            legacy_dir,
            constants.USER_DATA_DIR,
            f"legacy LocalAppData/{legacy_name}"
        )
        if message:
            messages.append(message)

    return messages

def migrate_legacy_runtime_data():
    legacy_cache_dir = os.path.join(constants.APP_DIR, "cache")
    legacy_log_dir = os.path.join(constants.APP_DIR, "logs")
    messages = []

    db_message = copy_file_if_missing(
        os.path.join(legacy_cache_dir, "library.db"),
        constants.DB_PATH,
        "library.db",
    )
    if db_message:
        messages.append(db_message)
        # Only copy WAL/SHM sidecars if library.db itself was migrated in this run;
        # copying stale WAL/SHM next to a newer existing DB causes SQLite corruption.
        for suffix in ("-wal", "-shm"):
            companion_msg = copy_file_if_missing(
                os.path.join(legacy_cache_dir, f"library.db{suffix}"),
                f"{constants.DB_PATH}{suffix}",
                f"library.db{suffix}",
            )
            if companion_msg:
                messages.append(companion_msg)

    file_migrations = (
        (os.path.join(legacy_cache_dir, "settings.json"), constants.SETTINGS_FILE, "settings.json", False),
        (os.path.join(legacy_cache_dir, "watch_history.json"), constants.WATCH_HISTORY_FILE, "watch_history.json", False),
        (os.path.join(legacy_cache_dir, "watch_history.json.bak"), f"{constants.WATCH_HISTORY_FILE}.bak", "watch_history.json.bak", False),
        (os.path.join(legacy_cache_dir, "watch_status.json"), constants.WATCH_STATUS_FILE, "watch_status.json", False),
        (os.path.join(legacy_cache_dir, "watch_status.json.bak"), f"{constants.WATCH_STATUS_FILE}.bak", "watch_status.json.bak", False),
        (os.path.join(legacy_cache_dir, "mal_auth.json"), constants.MAL_AUTH_FILE, "mal_auth.json", True),
        (os.path.join(legacy_cache_dir, "mal_scrobble_cache.json"), constants.MAL_SCROBBLE_CACHE, "mal_scrobble_cache.json", False),
        (os.path.join(legacy_cache_dir, "mal_profile_cache.json"), constants.MAL_PROFILE_CACHE, "mal_profile_cache.json", False),
    )

    for source, destination, label, is_private in file_migrations:
        message = copy_file_if_missing(source, destination, label)
        if message:
            if is_private and os.name != "nt" and os.path.isfile(destination):
                try:
                    os.chmod(destination, 0o600)
                except OSError:
                    pass
            messages.append(message)

    cache_migrations = (
        ("posters", constants.POSTER_CACHE),
        ("banners", constants.BANNER_CACHE),
        ("metadata", constants.METADATA_CACHE),
        ("characters", constants.CHARACTER_CACHE),
        ("thumbnails", constants.THUMBNAIL_CACHE),
        ("subtitles", constants.SUBTITLE_CACHE),
        ("episodes", constants.EPISODE_CACHE),
        ("seiyuu", constants.SEIYUU_CACHE),
        ("image_proxy", constants.IMAGE_PROXY_CACHE),
        ("aniskip", constants.ANISKIP_CACHE),
    )
    for dirname, destination in cache_migrations:
        message = copy_tree_missing(
            os.path.join(legacy_cache_dir, dirname),
            destination,
            f"cache/{dirname}"
        )
        if message:
            messages.append(message)

    message = copy_tree_missing(legacy_log_dir, constants.LOG_DIR, "logs")
    if message:
        messages.append(message)

    return messages

def request_shutdown():
    constants.SHUTDOWN_EVENT.set()

def is_shutdown_requested():
    return constants.SHUTDOWN_EVENT.is_set()

def wait_for_shutdown(timeout):
    return constants.SHUTDOWN_EVENT.wait(max(0, timeout or 0))

def normalize_bool_setting(value, default=False):
    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off", ""}:
            return False

    if value is None:
        return default

    return default

def normalize_int_setting(value, default, minimum, maximum):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default

    return max(minimum, min(maximum, number))

def normalize_screenshot_filename_prefix(value, default="vlcsnap"):
    prefix = str(value or "").strip()
    prefix = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", prefix)
    prefix = re.sub(r"\s+", " ", prefix).strip(" .")
    return prefix[:80] or default


_RELATIVE_TIME_ID_UNITS = {
    "detik": ("sec", "sec"),
    "menit": ("min", "mins"),
    "jam": ("hour", "hours"),
    "hari": ("day", "days"),
    "minggu": ("week", "weeks"),
    "bulan": ("month", "months"),
    "tahun": ("year", "years"),
}

_RELATIVE_TIME_ID_RE = re.compile(
    r"(?i)^\s*(\d+)\s+(detik|menit|jam|hari|minggu|bulan|tahun)(?:\s+yang\s+lalu)?\s*$"
)


def normalize_relative_time(text):
    """Normalize Indonesian relative time strings into natural English
    (e.g. '15 Jam yang lalu' -> '15 hours ago',
    '1 Hari yang lalu' -> '1 day ago', 'Baru saja' -> 'Just now')."""
    s = str(text or "").strip()
    if not s:
        return ""
    low = s.lower()
    if low in ("baru saja", "just now", "sekarang", "barusan"):
        return "Just now"
    if low == "kemarin":
        return "1 day ago"
    m = _RELATIVE_TIME_ID_RE.match(s)
    if m:
        num = int(m.group(1))
        singular, plural = _RELATIVE_TIME_ID_UNITS[m.group(2).lower()]
        unit = singular if num == 1 else plural
        return f"{num} {unit} ago"
    # Inline replacement fallback for mixed strings like "3 jam yang lalu"
    def _repl(match):
        num = int(match.group(1))
        singular, plural = _RELATIVE_TIME_ID_UNITS[match.group(2).lower()]
        return f"{num} {singular if num == 1 else plural} ago"

    s = re.sub(
        r"(?i)\b(\d+)\s+(detik|menit|jam|hari|minggu|bulan|tahun)\s+yang\s+lalu\b",
        _repl,
        s,
    )
    return s

_UDISKS_MOUNT_LOCK = threading.Lock()
_UDISKS_MOUNT_LAST_ATTEMPT = {}
_UDISKS_MOUNT_COOLDOWN_SECONDS = 60.0


def ensure_linux_path_mounted(path):
    """If a Linux path is on an unmounted removable/secondary partition under /run/media/ or /media/,
    attempt to auto-mount its backing device via udisksctl with per-device cooldown."""
    if os.name == "nt" or not path or os.path.isdir(path) or is_shutdown_requested():
        return

    try:
        from pathlib import Path
        parts = Path(path).parts
        uuid_or_label = None
        if len(parts) >= 5 and parts[1] == "run" and parts[2] == "media":
            uuid_or_label = parts[4]
        elif len(parts) >= 4 and parts[1] == "media":
            uuid_or_label = parts[3]

        if not uuid_or_label:
            return

        for by_dir in ("/dev/disk/by-uuid", "/dev/disk/by-label"):
            dev_link = os.path.join(by_dir, uuid_or_label)
            if os.path.exists(dev_link):
                now = time.monotonic()
                with _UDISKS_MOUNT_LOCK:
                    last_attempt = _UDISKS_MOUNT_LAST_ATTEMPT.get(dev_link, 0.0)
                    if last_attempt and (now - last_attempt) < _UDISKS_MOUNT_COOLDOWN_SECONDS:
                        return
                    if len(_UDISKS_MOUNT_LAST_ATTEMPT) >= 64:
                        _UDISKS_MOUNT_LAST_ATTEMPT.clear()
                    _UDISKS_MOUNT_LAST_ATTEMPT[dev_link] = now

                run_hidden_subprocess(
                    ["udisksctl", "mount", "-b", dev_link, "--no-user-interaction"],
                    capture_output=True,
                    timeout=2,
                )
                break
    except Exception:
        pass


def normalize_library_path(path):
    if not path:
        return ""

    path = str(path).strip()
    if not path:
        return ""

    normalized = os.path.abspath(os.path.expanduser(path))

    if normalized == constants.BASE_DIR:
        return ""

    ensure_linux_path_mounted(normalized)

    return normalized

def normalize_library_paths(paths):
    if isinstance(paths, str):
        raw_paths = [paths]
    elif isinstance(paths, (list, tuple)):
        raw_paths = paths
    else:
        raw_paths = []

    normalized_paths = []
    seen_paths = set()
    for path in raw_paths:
        normalized_path = normalize_library_path(path)
        if not normalized_path:
            continue

        path_key = os.path.normcase(normalized_path)
        if path_key in seen_paths:
            continue

        seen_paths.add(path_key)
        normalized_paths.append(normalized_path)

    return normalized_paths

def normalize_shortcuts(raw_shortcuts):
    if not isinstance(raw_shortcuts, dict):
        return constants.DEFAULT_PLAYER_SHORTCUTS.copy()
    normalized = constants.DEFAULT_PLAYER_SHORTCUTS.copy()
    for key, default_val in constants.DEFAULT_PLAYER_SHORTCUTS.items():
        val = raw_shortcuts.get(key)
        if isinstance(val, str) and val.strip():
            normalized[key] = val.strip()
    if normalized.get("previous_episode", "").strip().lower() == "shift+p":
        normalized["previous_episode"] = constants.DEFAULT_PLAYER_SHORTCUTS["previous_episode"]
    # Migrate legacy default collision where both Skip Intro and Screenshot were bound to "s"
    if (
        normalized.get("aniskip", "").lower() == "s"
        and normalized.get("screenshot", "").lower() == "s"
    ):
        normalized["aniskip"] = constants.DEFAULT_PLAYER_SHORTCUTS.get("aniskip", "Shift+S")
    return normalized

def normalize_episode_path_key(episode_path):
    return str(episode_path or "").replace("\\", "/").strip("/")

def normalize_episode_display_name(value):
    name = re.sub(r"[\x00-\x1f\x7f]", "", str(value or ""))
    name = re.sub(r"\s+", " ", name).strip()
    return name[:120]

def safe_cache_name(name):
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", str(name or ""))
    cleaned = re.sub(r'[<>:"/\\|?*]', "_", cleaned).strip()
    if not cleaned or cleaned in {".", ".."} or set(cleaned) == {"."}:
        return "_"
    return cleaned

def clean_movie_title(filename):
    base_name = os.path.basename(str(filename or ""))
    title = os.path.splitext(base_name)[0]
    title = re.sub(r"\[.*?\]", "", title)
    title = re.sub(r"\b1080p\b", "", title, flags=re.I)
    title = re.sub(r"\bBD\b", "", title, flags=re.I)
    return " ".join(title.split())

def safe_join_media_path(base_path, relative_path):
    if (
        not base_path
        or not isinstance(base_path, str)
        or "\x00" in base_path
        or not relative_path
        or not isinstance(relative_path, str)
        or "\x00" in relative_path
    ):
        return None

    base_abs = os.path.abspath(base_path)
    if os.name != "nt" and not os.path.isdir(base_abs):
        ensure_linux_path_mounted(base_abs)

    base_real = os.path.realpath(base_abs)
    candidate_real = os.path.realpath(
        os.path.abspath(
            os.path.normpath(
                os.path.join(
                    base_real,
                    relative_path
                )
            )
        )
    )

    norm_base = os.path.normcase(base_real)
    norm_candidate = os.path.normcase(candidate_real)
    try:
        if os.path.commonpath([norm_base, norm_candidate]) != norm_base:
            return None
    except ValueError:
        return None

    if norm_candidate == norm_base:
        return None

    return candidate_real

def _clear_media_resolution_cache():
    """Compatibility hook for callers of the former cached resolver."""


safe_join_media_path.cache_clear = _clear_media_resolution_cache


def open_directory_fd(path):
    """Open a canonical directory without following replaced path components."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(os.path.sep, flags)
    try:
        for component in path.strip(os.path.sep).split(os.path.sep):
            if component:
                child = os.open(component, flags, dir_fd=directory)
                os.close(directory)
                directory = child
        return directory
    except BaseException:
        os.close(directory)
        raise


def open_media_file(base_path, relative_path):
    """Open a regular file beneath the resolved root."""
    path = safe_join_media_path(base_path, relative_path)
    if path is None:
        raise FileNotFoundError(relative_path)

    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW"):
        handle = open(path, "rb")
        try:
            current = safe_join_media_path(base_path, relative_path)
            opened = os.fstat(handle.fileno())
            if not current or not os.path.samestat(opened, os.stat(current)):
                raise FileNotFoundError(relative_path)
            if not stat.S_ISREG(opened.st_mode):
                raise FileNotFoundError(relative_path)
            return handle
        except BaseException:
            handle.close()
            raise

    parent, filename = os.path.split(path)
    directory = open_directory_fd(parent)
    try:
        fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise FileNotFoundError(relative_path)
            return os.fdopen(fd, "rb")
        except BaseException:
            os.close(fd)
            raise
    finally:
        os.close(directory)


def is_valid_cache_file(path):
    try:
        return bool(path and os.path.isfile(path) and os.path.getsize(path) > 0)
    except OSError:
        return False

def read_json_dict_file(path, label):
    if not os.path.exists(path):
        return None, "missing"

    try:
        if os.path.getsize(path) == 0:
            return None, "empty"

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {e}"
    except OSError as e:
        return None, f"OS error: {e}"

    if not isinstance(data, dict):
        return None, "JSON root is not an object"

    return data, None

def atomic_write_json_file(path, data, label, ensure_ascii=True, private=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)

    tmp_path = os.path.join(
        os.path.dirname(path),
        f".{os.path.basename(path)}.tmp-{os.getpid()}-{threading.get_ident()}"
    )

    try:
        if private and os.name != "nt":
            fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            file_ctx = os.fdopen(fd, "w", encoding="utf-8")
        else:
            file_ctx = open(tmp_path, "w", encoding="utf-8")
        with file_ctx as f:
            json.dump(data, f, indent=4, ensure_ascii=ensure_ascii)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if private and os.name != "nt":
            try:
                os.chmod(tmp_path, 0o600)
            except OSError:
                pass

        os.replace(tmp_path, path)
        debug_log(f"{label} saved atomically: {path}")
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

def get_watch_backup_file(path):
    return f"{path}.bak"

def get_corrupt_watch_file(path):
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    corrupt_path = f"{path}.corrupt-{timestamp}"
    index = 1

    while os.path.exists(corrupt_path):
        corrupt_path = f"{path}.corrupt-{timestamp}-{index}"
        index += 1

    return corrupt_path

def preserve_corrupt_watch_file(path, label, reason):
    if not os.path.exists(path):
        return

    corrupt_path = get_corrupt_watch_file(path)

    try:
        os.replace(path, corrupt_path)
        app_log(f"{label} preserved as corrupt file: {corrupt_path} ({reason})", "WARN")
    except OSError as e:
        app_log(f"{label} could not preserve corrupt file {path}: {e}", "ERROR")

def is_resolved_path_inside(base_path, candidate_path):
    if not base_path or not candidate_path:
        return False

    base_real = os.path.normcase(os.path.realpath(os.path.abspath(base_path)))
    candidate_real = os.path.normcase(os.path.realpath(os.path.abspath(candidate_path)))

    try:
        return os.path.commonpath([base_real, candidate_real]) == base_real
    except ValueError:
        return False

def load_json_dict_if_exists(path):
    data, error = read_json_dict_file(path, os.path.basename(path))
    if error is not None:
        return {}
    return data

def remove_file_quietly(path):
    if not path:
        return
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def get_local_lan_ip():
    """Mengembalikan alamat IP lokal perangkat di jaringan LAN."""
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        hostname = socket.gethostname()
        ip = socket.gethostbyname(hostname)
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


_IPV4_ROUTE_CACHE = {"ts": 0.0, "has_ipv4": None}
_IPV4_ROUTE_LOCK = threading.Lock()
_URLLIB3_PATCHED = False


def _has_ipv4_route() -> bool:
    """Return True when the OS routing table has an outbound IPv4 route."""
    now = time.monotonic()
    with _IPV4_ROUTE_LOCK:
        if _IPV4_ROUTE_CACHE["has_ipv4"] is not None and (now - _IPV4_ROUTE_CACHE["ts"]) < 300.0:
            return bool(_IPV4_ROUTE_CACHE["has_ipv4"])
        has_v4 = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.2)
                s.connect(("8.8.8.8", 80))
                has_v4 = True
        except OSError:
            has_v4 = False
        _IPV4_ROUTE_CACHE["has_ipv4"] = has_v4
        _IPV4_ROUTE_CACHE["ts"] = now
        return has_v4


def configure_urllib3_ipv4_preference():
    """Prefer AF_INET in urllib3 when an IPv4 route exists, avoiding multi-15s IPv6 hangs."""
    global _URLLIB3_PATCHED
    if _URLLIB3_PATCHED:
        return
    try:
        import urllib3.util.connection as urllib3_cn
    except Exception:
        return

    original_allowed = getattr(urllib3_cn, "allowed_gai_family", None)

    def _preferred_gai_family():
        if _has_ipv4_route():
            return socket.AF_INET
        if callable(original_allowed):
            return original_allowed()
        return socket.AF_UNSPEC

    urllib3_cn.allowed_gai_family = _preferred_gai_family
    _URLLIB3_PATCHED = True


_ANILIST_SPOILER_RE = re.compile(r"~!.*?!~", flags=re.DOTALL)
_ANILIST_BREAK_RE = re.compile(r"(?:<br\s*/?>|</p\s*>|</div\s*>)", flags=re.IGNORECASE)
_ANILIST_ANY_TAG_RE = re.compile(r"<[^>]+>")
_ANILIST_TOKEN_RE = re.compile(r"(</?(?:i|b|em|strong)\b[^>]*>|<[^>]+>)", flags=re.IGNORECASE)


def sanitize_anilist_description_text(raw_text, max_len=None) -> str:
    """Clean AniList description into safe plain text without HTML tags or ~!spoiler!~ markers."""
    text = str(raw_text or "")
    if not text.strip():
        return ""
    text = _ANILIST_SPOILER_RE.sub("", text)
    text = _ANILIST_BREAK_RE.sub("\n", text)
    text = _ANILIST_ANY_TAG_RE.sub("", text)
    text = html.unescape(text)

    paragraphs = []
    for line in text.splitlines():
        cleaned = re.sub(r"[ \t\r]+", " ", line).strip()
        if cleaned:
            paragraphs.append(cleaned)

    if not paragraphs:
        return ""

    if max_len is not None and max_len > 0:
        flat = " ".join(paragraphs)
        if len(flat) <= max_len:
            return flat
        prefix = flat[:max_len]
        cut = prefix.rsplit(" ", 1)[0] if " " in prefix else prefix
        cut = cut.rstrip(".,;:- ")
        return f"{cut}..." if cut else f"{prefix.rstrip()}..."

    return "\n\n".join(paragraphs)


def sanitize_anilist_description_paragraphs(raw_text):
    """Return a list of safe Markup paragraphs from AniList description (preserves balanced <i>/<b> only)."""
    from markupsafe import Markup

    text = str(raw_text or "")
    if not text.strip():
        return []
    text = _ANILIST_SPOILER_RE.sub("", text)
    text = _ANILIST_BREAK_RE.sub("\n", text)

    result = []
    for chunk in re.split(r"\n+", text):
        if not chunk.strip():
            continue
        tokens = _ANILIST_TOKEN_RE.split(chunk)
        stack = []
        parts = []
        plain_chars = []
        for token in tokens:
            if not token:
                continue
            low = token.lower()
            if low.startswith("<i") and not low.startswith("</") and (len(low) == 3 or low[2] in " >/") or (low.startswith("<em") and not low.startswith("</") and (len(low) == 4 or low[3] in " >/")):
                stack.append("i")
                parts.append("<i>")
            elif low.startswith("</i") or low.startswith("</em"):
                if "i" in stack:
                    while stack:
                        top = stack.pop()
                        parts.append(f"</{top}>")
                        if top == "i":
                            break
            elif (low.startswith("<b") and not low.startswith("</") and (len(low) == 3 or low[2] in " >/")) or (low.startswith("<strong") and not low.startswith("</") and (len(low) == 8 or low[7] in " >/")):
                stack.append("b")
                parts.append("<b>")
            elif low.startswith("</b") or low.startswith("</strong"):
                if "b" in stack:
                    while stack:
                        top = stack.pop()
                        parts.append(f"</{top}>")
                        if top == "b":
                            break
            elif token.startswith("<") and token.endswith(">"):
                continue
            else:
                decoded = html.unescape(token)
                normalized = re.sub(r"[ \t\r]+", " ", decoded)
                plain_chars.append(normalized)
                parts.append(html.escape(normalized, quote=True))

        while stack:
            parts.append(f"</{stack.pop()}>")

        if "".join(plain_chars).strip():
            rendered = "".join(parts).strip()
            result.append(Markup(rendered))

    return result


def generate_qr_svg(data: str) -> str:
    """Menghasilkan representasi string SVG dari QR code untuk teks/URL data."""
    if not data:
        return ""
    try:
        import qrcode
        from qrcode.image.svg import SvgPathImage
        import io

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
            image_factory=SvgPathImage
        )
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(attrib={"class": "lan-qr-svg", "xmlns": "http://www.w3.org/2000/svg"})
        buf = io.BytesIO()
        img.save(buf)
        return buf.getvalue().decode("utf-8")
    except Exception as e:
        app_log(f"Gagal membuat QR SVG: {e}", "DEBUG")
        return ""


_DISALLOWED_HOSTNAMES = {"localhost", "localhost.localdomain"}
_DISALLOWED_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".arpa")


def _normalize_hostname(hostname: str) -> str:
    return str(hostname or "").strip().lower().rstrip(".").strip("[]")


def _resolve_public_addrinfo(hostname: str, port=None):
    """Resolve hostname via DNS and return addrinfo entries only if every IP is globally routable."""
    clean_host = _normalize_hostname(hostname)
    if not clean_host or any(ch.isspace() or ord(ch) < 32 for ch in clean_host):
        raise ValueError("Invalid or empty hostname.")

    if clean_host in _DISALLOWED_HOSTNAMES or any(
        clean_host.endswith(suffix) for suffix in _DISALLOWED_HOST_SUFFIXES
    ):
        raise ValueError("Local/private hostname is not allowed.")

    try:
        ip = ipaddress.ip_address(clean_host)
        if not ip.is_global:
            raise ValueError("Non-public IP address is not allowed.")
        af = socket.AF_INET6 if ip.version == 6 else socket.AF_INET
        sockaddr = (str(ip), int(port or 0), 0, 0) if af == socket.AF_INET6 else (str(ip), int(port or 0))
        return [(af, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr)]
    except ValueError as err:
        if "not allowed" in str(err):
            raise

    addr_info = socket.getaddrinfo(clean_host, port, type=socket.SOCK_STREAM)
    validated = []
    for entry in addr_info:
        sockaddr = entry[4]
        if not sockaddr:
            continue
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if not ip.is_global:
            raise ValueError("Resolved non-public IP address is not allowed.")
        validated.append(entry)

    if not validated:
        raise ValueError("No public IP addresses resolved for host.")
    return validated


def is_public_network_host(hostname: str, *, resolve_dns: bool = True, fail_closed: bool = True) -> bool:
    """Reject loopback, link-local, multicast, reserved, or private hosts/IPs."""
    clean_host = _normalize_hostname(hostname)
    if not clean_host or any(ch.isspace() or ord(ch) < 32 for ch in clean_host):
        return False

    if clean_host in _DISALLOWED_HOSTNAMES or any(
        clean_host.endswith(suffix) for suffix in _DISALLOWED_HOST_SUFFIXES
    ):
        return False

    try:
        ip = ipaddress.ip_address(clean_host)
        return bool(ip.is_global)
    except ValueError:
        pass

    if not resolve_dns:
        return True

    try:
        _resolve_public_addrinfo(clean_host, None)
        return True
    except socket.gaierror:
        return not fail_closed
    except (OSError, ValueError):
        return False


def host_matches_allowlist(hostname: str, allowed_hosts) -> bool:
    """Return True if hostname equals or is a subdomain of any allowed host."""
    clean_host = _normalize_hostname(hostname)
    if not clean_host:
        return False
    for entry in allowed_hosts or ():
        allowed = _normalize_hostname(entry)
        if allowed and (clean_host == allowed or clean_host.endswith(f".{allowed}")):
            return True
    return False


def validate_external_provider_url(
    url: str,
    allowed_hosts=None,
    *,
    resolve_dns: bool = True,
    fail_closed_dns: bool = True,
):
    """Validate an external HTTP(S) provider URL against SSRF and optional host allowlists."""
    clean_url = str(url or "").strip()
    if not clean_url or any(ord(ch) < 32 for ch in clean_url):
        return False, "", "URL is empty or contains invalid control characters."

    try:
        parsed = urlparse(clean_url)
    except ValueError:
        return False, "", "Invalid URL format."

    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return False, "", "URL must use a valid http:// or https:// protocol."

    if parsed.username is not None or parsed.password is not None:
        return False, "", "URLs with embedded credentials are not allowed."

    hostname = _normalize_hostname(parsed.hostname or "")
    if not is_public_network_host(hostname, resolve_dns=resolve_dns, fail_closed=fail_closed_dns):
        return False, "", "Local, private, or unresolvable host is not allowed."

    if allowed_hosts is not None and not host_matches_allowlist(hostname, allowed_hosts):
        return False, "", "URL domain is not in the allowed provider list."

    return True, clean_url, ""


_SAFE_PUBLIC_SESSION = None
_SAFE_PUBLIC_SESSION_LOCK = threading.Lock()


def _create_pinned_public_connection(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, socket_options=None):
    """Resolve DNS once, verify all IPs are public, and connect directly to a validated IP."""
    host, port = address
    entries = _resolve_public_addrinfo(host, port)
    last_err = None
    for af, socktype, proto, _canon, sockaddr in entries:
        sock = None
        try:
            sock = socket.socket(af, socktype, proto)
            if socket_options:
                for opt in socket_options:
                    sock.setsockopt(*opt)
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sockaddr)
            return sock
        except OSError as err:
            last_err = err
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
    if last_err is not None:
        raise last_err
    raise OSError("Unable to connect to any validated public IP address.")


def _get_safe_public_http_session():
    """Return a requests.Session that pins validated public IPs per connection (anti-DNS-rebinding)."""
    global _SAFE_PUBLIC_SESSION
    if _SAFE_PUBLIC_SESSION is not None:
        return _SAFE_PUBLIC_SESSION

    with _SAFE_PUBLIC_SESSION_LOCK:
        if _SAFE_PUBLIC_SESSION is not None:
            return _SAFE_PUBLIC_SESSION

        import requests
        from requests.adapters import HTTPAdapter
        from urllib3.connection import HTTPConnection, HTTPSConnection
        from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
        from urllib3.poolmanager import PoolManager

        class _PinnedHTTPConnection(HTTPConnection):
            def _new_conn(self):
                return _create_pinned_public_connection(
                    (self._dns_host, self.port),
                    self.timeout,
                    source_address=self.source_address,
                    socket_options=self.socket_options,
                )

        class _PinnedHTTPSConnection(HTTPSConnection):
            def _new_conn(self):
                return _create_pinned_public_connection(
                    (self._dns_host, self.port),
                    self.timeout,
                    source_address=self.source_address,
                    socket_options=self.socket_options,
                )

        class _PinnedHTTPPool(HTTPConnectionPool):
            ConnectionCls = _PinnedHTTPConnection

        class _PinnedHTTPSPool(HTTPSConnectionPool):
            ConnectionCls = _PinnedHTTPSConnection

        class _PinnedPublicAdapter(HTTPAdapter):
            def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
                pm = PoolManager(num_pools=connections, maxsize=maxsize, block=block, **pool_kwargs)
                pm.pool_classes_by_scheme = {
                    "http": _PinnedHTTPPool,
                    "https": _PinnedHTTPSPool,
                }
                self.poolmanager = pm

        session = requests.Session()
        adapter = _PinnedPublicAdapter()
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        _SAFE_PUBLIC_SESSION = session
        return _SAFE_PUBLIC_SESSION


def _is_unpatched_requests_get(func) -> bool:
    """Return True only when func is the real unmocked requests.api.get function."""
    import types
    return (
        isinstance(func, types.FunctionType)
        and getattr(func, "__module__", "") == "requests.api"
        and getattr(func, "__name__", "") == "get"
    )


def safe_provider_get(
    url: str,
    *,
    headers=None,
    timeout: int = 15,
    allowed_hosts=None,
    max_redirects: int = 4,
    stream: bool = False,
    requester=None,
    deadline=None,
):
    """Perform an external HTTP GET with per-hop SSRF validation, IP pinning, and cookie stripping."""
    from urllib.parse import urljoin
    import requests as _requests_mod

    target_requester = _requests_mod.get if requester is None else requester
    use_pinned_session = _is_unpatched_requests_get(target_requester)

    is_valid, current_url, err_msg = validate_external_provider_url(
        url,
        allowed_hosts=allowed_hosts,
        resolve_dns=True,
        fail_closed_dns=use_pinned_session,
    )
    if not is_valid:
        raise ValueError(err_msg or "External URL is not allowed.")

    http_get = _get_safe_public_http_session().get if use_pinned_session else target_requester

    current_headers = dict(headers or {})
    current_host = _normalize_hostname(urlparse(current_url).hostname or "")

    for _ in range(max_redirects + 1):
        request_timeout = timeout
        if deadline is not None:
            from urllib3.util import Timeout
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise _requests_mod.exceptions.Timeout("External fetch deadline expired")
            request_timeout = Timeout(total=remaining, connect=min(2.0, remaining), read=min(1.5, remaining))
        req_kwargs = {
            "headers": current_headers,
            "timeout": request_timeout,
            "allow_redirects": False,
        }
        if stream:
            req_kwargs["stream"] = True

        resp = http_get(current_url, **req_kwargs)
        if getattr(resp, "status_code", None) not in (301, 302, 303, 307, 308):
            return resp

        resp_headers = getattr(resp, "headers", None)
        location = resp_headers.get("Location") if hasattr(resp_headers, "get") else None
        if not isinstance(location, str) or not location.strip():
            return resp

        if hasattr(resp, "close"):
            try:
                resp.close()
            except Exception:
                pass

        next_url = urljoin(current_url, location.strip())
        hop_valid, safe_next_url, hop_err = validate_external_provider_url(
            next_url,
            allowed_hosts=allowed_hosts,
            resolve_dns=True,
            fail_closed_dns=use_pinned_session,
        )
        if not hop_valid:
            raise ValueError(hop_err or "Redirect to a disallowed host.")

        next_host = _normalize_hostname(urlparse(safe_next_url).hostname or "")
        if next_host != current_host:
            for key in list(current_headers.keys()):
                if key.lower() in {"cookie", "authorization"}:
                    current_headers.pop(key, None)
            current_host = next_host
        current_url = safe_next_url

    raise ValueError("Too many redirects on external URL.")


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    """Build a single PNG chunk with CRC-32."""
    import struct
    import zlib

    return (
        struct.pack(">I", len(payload))
        + tag
        + payload
        + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
    )


def _ico_dib_to_png_bytes(entry_bytes: bytes, fallback_width: int, fallback_height: int) -> bytes | None:
    """Convert an uncompressed 32-bit BGRA ICO DIB entry to PNG bytes without external deps."""
    import struct
    import zlib

    if len(entry_bytes) < 40:
        return None
    header_size, raw_w, raw_h, _planes, bpp, compression = struct.unpack_from("<IiiHHI", entry_bytes, 0)
    if header_size < 40 or bpp != 32 or compression not in (0, 3):
        return None

    width = abs(raw_w) or fallback_width
    # ICO DIB height stores combined XOR + AND mask height (2x visual height)
    height = (abs(raw_h) // 2) if abs(raw_h) == fallback_height * 2 else (abs(raw_h) or fallback_height)
    if width <= 0 or height <= 0:
        return None

    pixel_offset = header_size + (12 if compression == 3 and header_size == 40 else 0)
    row_bytes = width * 4
    expected_end = pixel_offset + (row_bytes * height)
    if len(entry_bytes) < expected_end:
        return None

    bottom_up = raw_h > 0
    rows = []
    for y in range(height):
        src_y = (height - 1 - y) if bottom_up else y
        start = pixel_offset + src_y * row_bytes
        row = bytearray(entry_bytes[start:start + row_bytes])
        # BGRA -> RGBA in place
        row[0::4], row[2::4] = row[2::4], row[0::4]
        rows.append(b"\x00" + bytes(row))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(b"".join(rows), level=6)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")


def ico_to_png_bytes(ico_path) -> bytes | None:
    """Render the highest-resolution frame of an .ico file to PNG bytes."""
    import io
    import struct

    try:
        from PIL import Image

        with Image.open(ico_path) as im:
            sizes = getattr(im, "ico", None) and im.ico.sizes()
            if sizes:
                best = max(sizes, key=lambda s: s[0] * s[1])
                frame = im.ico.getimage(best).convert("RGBA")
            else:
                frame = im.convert("RGBA")
            buf = io.BytesIO()
            frame.save(buf, format="PNG")
            return buf.getvalue()
    except Exception:
        pass

    try:
        with open(ico_path, "rb") as handle:
            data = handle.read()
        if len(data) < 6:
            return None
        reserved, kind, count = struct.unpack_from("<HHH", data, 0)
        if reserved != 0 or kind != 1 or count <= 0:
            return None

        best_entry = None
        best_area = -1
        for idx in range(count):
            pos = 6 + idx * 16
            if pos + 16 > len(data):
                break
            w, h, _colors, _res, _planes, _bpp, size, offset = struct.unpack_from("<BBBBHHII", data, pos)
            width = 256 if w == 0 else w
            height = 256 if h == 0 else h
            if offset + size > len(data):
                continue
            area = width * height
            if area > best_area:
                best_area = area
                best_entry = (width, height, data[offset:offset + size])

        if not best_entry:
            return None
        width, height, payload = best_entry
        if payload.startswith(b"\x89PNG\r\n\x1a\n"):
            return payload
        return _ico_dib_to_png_bytes(payload, width, height)
    except OSError:
        return None


def export_ico_to_png(ico_path, png_path) -> bool:
    """Export an .ico file to a .png file only when missing or content differs."""
    png_bytes = ico_to_png_bytes(ico_path)
    if not png_bytes:
        return False

    target = str(png_path)
    parent = os.path.dirname(os.path.abspath(target))
    if parent:
        os.makedirs(parent, exist_ok=True)
    try:
        if os.path.isfile(target):
            with open(target, "rb") as existing:
                if existing.read() == png_bytes:
                    return True
    except OSError:
        pass

    tmp_path = f"{target}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp_path, "wb") as out:
            out.write(png_bytes)
        os.replace(tmp_path, target)
    except Exception:
        remove_file_quietly(tmp_path)
        raise
    return True



