"""
anibase.desktop.updater
Cross-platform update notifier and GitHub release checker for AniBase.
Specialized for Linux
"""
import hashlib
import hmac
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from anibase.constants import APP_DIR, APP_NAME, APP_VERSION
from anibase.utils import (
    app_log,
    atomic_write_json_file,
    get_user_data_dir,
    is_shutdown_requested,
    validate_external_provider_url,
    wait_for_shutdown,
)

GITHUB_REPO = "anzutm/anibase-local"
CHECK_INTERVAL_SECONDS = 4 * 3600  # 4 hours
MAX_UPDATE_ARCHIVE_BYTES = 650 * 1024 * 1024  # 650 MB safety cap
MAX_UPDATE_UNCOMPRESSED_BYTES = 1500 * 1024 * 1024  # 1.5 GiB decompressed cap
MAX_UPDATE_ZIP_ENTRIES = 25000
MAX_CHECKSUM_MANIFEST_BYTES = 1024 * 1024  # 1 MiB checksum manifest cap
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SHA256_LINE_RE = re.compile(r"(?i)^([0-9a-f]{64})\s+\*?(.+)$")
_SHA256_NAMED_RE = re.compile(r"(?i)sha-?256\s*\(([^)]+)\)\s*[:=]\s*([0-9a-f]{64})")
_ALLOWED_ASSET_DOWNLOAD_HOSTS = (
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "github-releases.githubusercontent.com",
)
_BAT_FORBIDDEN_CHARS = set('\r\n\x00"&|<>!^')
_VERSION_STATE_LOCK = threading.Lock()
_GITHUB_CHECK_LOCK = threading.Lock()
_UPDATE_CHECKER_LOCK = threading.Lock()
_UPDATE_CHECKER_THREAD = None
_AUTO_UPDATE_LOCK = threading.Lock()
_AUTO_UPDATE_STATE: Dict[str, Any] = {
    "state": "idle",
    "version": "",
    "asset_name": "",
    "downloaded_bytes": 0,
    "total_bytes": 0,
    "progress_percent": 0.0,
    "message": "",
    "error": "",
    "started_at": 0.0,
    "updated_at": 0.0,
}


def _safe_release_url(candidate: Any, repo: str = GITHUB_REPO) -> str:
    """Validates a GitHub release URL so only https:// links are exposed."""
    fallback = f"https://github.com/{repo}/releases"
    if not isinstance(candidate, str):
        return fallback
    cleaned = candidate.strip()
    if not cleaned:
        return fallback
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme != "https" or not parsed.netloc:
        return fallback
    return cleaned


def parse_version_tuple(version_str: str) -> Tuple[int, int, int]:
    """Parses a version string like 'v1.5.5' or '1.5.5-beta' into a comparable tuple of ints."""
    if not version_str or not isinstance(version_str, str):
        return (0, 0, 0)
    clean = version_str.strip().lstrip("vV")
    main_part = clean.split("-")[0]
    parts = []
    for chunk in main_part.split("."):
        digits = "".join(c for c in chunk if c.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_version_newer(candidate_ver: str, current_ver: str = APP_VERSION) -> bool:
    """Returns True if candidate_ver is strictly newer than current_ver."""
    return parse_version_tuple(candidate_ver) > parse_version_tuple(current_ver)


def get_version_state_path() -> str:
    """Returns absolute path to version_state.json in user data directory."""
    return os.path.join(get_user_data_dir(), "version_state.json")


def load_version_state() -> Dict[str, Any]:
    """Loads version state file or returns defaults."""
    path = get_version_state_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception as e:
            app_log(f"Failed to read version_state.json: {e}", "WARN")
    return {}


def save_version_state(state: Dict[str, Any]) -> bool:
    """Saves version state file atomically under a module lock."""
    path = get_version_state_path()
    try:
        with _VERSION_STATE_LOCK:
            atomic_write_json_file(path, state, "Version state")
        return True
    except Exception as e:
        app_log(f"Failed to write version_state.json: {e}", "WARN")
        return False


def _safe_asset_download_url(candidate: Any) -> str:
    """Validate that a GitHub release asset download URL uses HTTPS on an allowed GitHub host."""
    if not isinstance(candidate, str):
        return ""
    cleaned = candidate.strip()
    if not cleaned:
        return ""
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return ""
    ok, safe_url, _ = validate_external_provider_url(
        cleaned,
        allowed_hosts=_ALLOWED_ASSET_DOWNLOAD_HOSTS,
    )
    return safe_url if ok else ""


def normalize_sha256(value: Any) -> str:
    """Normalize a SHA-256 hex digest (accepting optional 'sha256:' prefix)."""
    if not isinstance(value, str):
        return ""
    cleaned = value.strip().lower()
    if cleaned.startswith("sha256:"):
        cleaned = cleaned[len("sha256:"):].strip()
    return cleaned if _SHA256_RE.match(cleaned) else ""


def parse_sha256_manifest(manifest_text: str, asset_name: str, allow_bare: bool = False) -> str:
    """Extract the expected SHA-256 hex digest for asset_name from a manifest or release body."""
    if not isinstance(manifest_text, str) or not manifest_text.strip():
        return ""
    target_base = os.path.basename(str(asset_name or "").strip()).lower()
    bare_candidates: List[str] = []

    for raw_line in manifest_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        named = _SHA256_NAMED_RE.search(line)
        if named and target_base:
            cand_name = os.path.basename(named.group(1).strip().strip("`\"'")).lower()
            if cand_name == target_base:
                return named.group(2).lower()
        match = _SHA256_LINE_RE.match(line)
        if match:
            digest = match.group(1).lower()
            cand_raw = match.group(2).strip().strip("`\"'")
            cand_base = os.path.basename(cand_raw.replace("\\", "/")).lower()
            if target_base and cand_base == target_base:
                return digest
            continue
        bare = normalize_sha256(line)
        if bare:
            bare_candidates.append(bare)

    if allow_bare and len(bare_candidates) == 1:
        return bare_candidates[0]
    return ""


def select_checksum_asset(assets: Any, target_asset_name: str) -> Dict[str, Any]:
    """Select a matching SHA-256 checksum manifest asset from GitHub release assets."""
    if not isinstance(assets, list) or not target_asset_name:
        return {}
    target_low = os.path.basename(str(target_asset_name).strip()).lower()
    exact_names = {
        f"{target_low}.sha256",
        f"{target_low}.sha256sum",
        f"{target_low}.sha256.txt",
    }
    manifest_names = {
        "sha256sums.txt",
        "sha256sums",
        "checksums.txt",
        "checksums.sha256",
        "sha256.txt",
    }
    candidates: List[Tuple[int, Dict[str, Any]]] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "").strip()
        low = name.lower()
        url = _safe_asset_download_url(asset.get("browser_download_url"))
        if not url:
            continue
        if low in exact_names:
            candidates.append((100, {"name": name, "url": url, "is_exact": True}))
        elif low in manifest_names:
            candidates.append((80, {"name": name, "url": url, "is_exact": False}))
    if not candidates:
        return {}
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def verify_archive_sha256(archive_path: str | Path, expected_sha256: str) -> str:
    """Compute SHA-256 of archive_path and verify constant-time equality with expected_sha256."""
    norm_expected = normalize_sha256(expected_sha256)
    if not norm_expected:
        raise ValueError("Invalid expected SHA-256 digest.")
    hasher = hashlib.sha256()
    with open(archive_path, "rb") as handle:
        while True:
            chunk = handle.read(64 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
    actual = hasher.hexdigest().lower()
    if not hmac.compare_digest(actual, norm_expected):
        raise ValueError(
            f"SHA-256 checksum mismatch for update archive (expected {norm_expected[:12]}..., got {actual[:12]}...)."
        )
    return actual


def select_release_asset(assets: Any, target_os: Optional[str] = None) -> Dict[str, Any]:
    """Select the matching standalone release ZIP asset for the current operating system."""
    if not isinstance(assets, list):
        return {}
    is_windows = (target_os == "windows") if target_os is not None else (os.name == "nt")

    candidates: List[Tuple[int, Dict[str, Any]]] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "").strip()
        low = name.lower()
        if not low.endswith(".zip") or "source" in low:
            continue
        url = _safe_asset_download_url(asset.get("browser_download_url"))
        if not url:
            continue
        size = int(asset.get("size") or 0)
        digest = normalize_sha256(asset.get("digest"))

        priority = 0
        if is_windows:
            if "win64" in low:
                priority = 100
            elif "windows" in low or "win-" in low or low.endswith("-win.zip"):
                priority = 80
        else:
            if "arch-linux" in low:
                priority = 100
            elif "linux" in low:
                priority = 80

        if priority > 0:
            entry: Dict[str, Any] = {"name": name, "url": url, "size": size}
            if digest:
                entry["sha256"] = digest
            candidates.append((priority, entry))

    if not candidates:
        return {}
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def detect_install_directory() -> Tuple[str, bool, str]:
    """Return (install_dir, can_auto_update, reason) for the running AniBase installation."""
    if getattr(sys, "frozen", False):
        install_dir = Path(sys.executable).resolve().parent
    else:
        install_dir = Path(APP_DIR).resolve()

    if (install_dir / ".git").exists():
        return (
            str(install_dir),
            False,
            "Running from a development repository (.git). Automatic updates are only available in release builds.",
        )

    expected_bin = "AniBase.exe" if os.name == "nt" else "AniBase"
    if not (install_dir / expected_bin).is_file():
        return (
            str(install_dir),
            False,
            f"Installation binary {expected_bin} was not found in the application directory.",
        )

    probe_file = install_dir / f".anibase-update-probe-{os.getpid()}"
    try:
        probe_file.write_text("ok", encoding="utf-8")
        probe_file.unlink(missing_ok=True)
    except OSError:
        return (
            str(install_dir),
            False,
            f"Installation directory ({install_dir}) is not writable. Please download manually from GitHub.",
        )

    return str(install_dir), True, ""


def get_cached_update_status(repo: str = GITHUB_REPO) -> Dict[str, Any]:
    """Returns cached release status without making any network requests."""
    state = load_version_state()
    latest_known = str(state.get("latest_known_release") or "").strip()
    update_available = bool(latest_known) and is_version_newer(latest_known, APP_VERSION)
    last_checked_at = float(state.get("last_check_timestamp") or 0)
    asset_url = _safe_asset_download_url(state.get("latest_asset_url"))
    asset_name = str(state.get("latest_asset_name") or "").strip() if asset_url else ""
    asset_size = int(state.get("latest_asset_size") or 0) if asset_url else 0
    asset_sha256 = normalize_sha256(state.get("latest_asset_sha256")) if asset_url else ""
    checksum_url = _safe_asset_download_url(state.get("latest_checksum_url")) if asset_url else ""
    install_dir, can_auto_update, auto_update_reason = detect_install_directory()
    if can_auto_update and update_available and not asset_url:
        can_auto_update = False
        auto_update_reason = "No automatic ZIP package for this OS is available in the GitHub release."
    return {
        "current_version": APP_VERSION,
        "latest_version": latest_known or APP_VERSION,
        "release_name": str(
            state.get("latest_release_name")
            or (f"v{latest_known}" if latest_known else f"v{APP_VERSION}")
        ),
        "published_at": str(state.get("latest_published_at") or ""),
        "update_available": update_available,
        "release_url": _safe_release_url(state.get("latest_release_url"), repo=repo),
        "release_notes": str(state.get("latest_release_notes") or ""),
        "download_asset_name": asset_name,
        "download_asset_url": asset_url,
        "download_asset_size": asset_size,
        "download_asset_sha256": asset_sha256,
        "download_checksum_url": checksum_url,
        "install_dir": install_dir,
        "can_auto_update": can_auto_update,
        "auto_update_reason": auto_update_reason,
        "last_checked_at": last_checked_at,
        "has_checked": last_checked_at > 0,
        "github_repo": repo,
    }


def get_default_icon_path() -> str:
    """Finds best available application icon path for notifications."""
    try:
        from anibase.desktop.shell import _get_linux_icon_path
        icon = _get_linux_icon_path()
        if icon and os.path.isfile(icon):
            return icon
    except Exception:
        pass
    home = os.path.expanduser("~")
    std_icon = os.path.join(home, ".local", "share", "icons", "hicolor", "512x512", "apps", "anibase.png")
    if os.path.isfile(std_icon):
        return std_icon
    return "anibase"


_DESKTOP_NOTIFICATION_HANDLER_LOCK = threading.Lock()
_desktop_notification_handler = None


def register_desktop_notification_handler(handler):
    """Registers (or clears with None) an in-process UI notification handler (e.g. Qt tray)."""
    global _desktop_notification_handler
    with _DESKTOP_NOTIFICATION_HANDLER_LOCK:
        _desktop_notification_handler = handler


def send_desktop_notification(
    title: str,
    message: str,
    icon_path: Optional[str] = None,
    urgency: str = "normal",
    expire_time_ms: int = 7000,
) -> bool:
    """
    Sends a native desktop notification on Linux or via the registered tray handler on Windows.
    Non-blocking, silent on failure.
    """
    with _DESKTOP_NOTIFICATION_HANDLER_LOCK:
        tray_handler = _desktop_notification_handler

    if os.name == "nt" and callable(tray_handler):
        try:
            accepted = tray_handler(title, message, int(expire_time_ms))
            if accepted is not False:
                return True
        except Exception as e:
            app_log(f"Windows tray notification handler failed: {e}", "DEBUG")

    def _deliver():
        icon = icon_path or get_default_icon_path()
        if os.name != "nt":
            # 1. Try notify-send
            notify_send = shutil.which("notify-send")
            if notify_send:
                cmd = [
                    notify_send,
                    f"--app-name={APP_NAME}",
                    f"--urgency={urgency}",
                    f"--expire-time={expire_time_ms}",
                    "--hint=string:desktop-entry:anibase",
                ]
                if icon and (os.path.isfile(icon) or icon.isalnum()):
                    cmd.append(f"--icon={icon}")
                cmd.extend([title, message])
                try:
                    subprocess.run(
                        cmd,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=5.0,
                    )
                    return True
                except Exception as e:
                    app_log(f"notify-send failed: {e}", "DEBUG")

            # 2. Try DBus org.freedesktop.Notifications via busctl
            busctl = shutil.which("busctl")
            if busctl:
                try:
                    subprocess.run(
                        [
                            busctl,
                            "--user",
                            "call",
                            "org.freedesktop.Notifications",
                            "/org/freedesktop/Notifications",
                            "org.freedesktop.Notifications",
                            "Notify",
                            "susssasa{sv}i",
                            APP_NAME,
                            "0",
                            icon if (icon and os.path.isfile(icon)) else "anibase",
                            title,
                            message,
                            "0",
                            "0",
                            str(expire_time_ms),
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=5.0,
                    )
                    return True
                except Exception as e:
                    app_log(f"busctl notification failed: {e}", "DEBUG")
        elif callable(tray_handler):
            try:
                if tray_handler(title, message, int(expire_time_ms)) is not False:
                    return True
            except Exception as e:
                app_log(f"Windows tray notification failed: {e}", "DEBUG")

        app_log(f"Notification: [{title}] {message}", "INFO")
        return False

    threading.Thread(target=_deliver, daemon=True, name="desktop-notif").start()
    return True


def check_post_update_notification(notify_on_upgrade: bool = True) -> Dict[str, Any]:
    """
    Checks if AniBase was upgraded since the last launch.
    If upgraded, fires a desktop notification confirming the new version.
    """
    state = load_version_state()
    last_version = state.get("last_run_version")
    current_version = APP_VERSION

    result = {
        "is_upgrade": False,
        "previous_version": last_version,
        "current_version": current_version,
        "notified": False,
    }

    if last_version is None:
        state["last_run_version"] = current_version
        state["first_installed_at"] = int(time.time())
        save_version_state(state)
        app_log(f"Version tracker initialized with AniBase v{current_version}", "INFO")
        if notify_on_upgrade and os.name != "nt":
            send_desktop_notification(
                f"{APP_NAME} v{current_version}",
                f"AniBase v{current_version} aktif dan siap digunakan di sistem Anda.",
            )
            result["notified"] = True
        return result

    if last_version != current_version:
        result["is_upgrade"] = True
        app_log(f"AniBase update detected: v{last_version} -> v{current_version}", "INFO")
        if notify_on_upgrade:
            send_desktop_notification(
                f"{APP_NAME} Updated",
                f"AniBase was updated to v{current_version}.",
            )
            result["notified"] = True

        state["last_run_version"] = current_version
        state["last_updated_at"] = int(time.time())
        save_version_state(state)
        return result

    return result


def check_github_release(
    force: bool = False,
    repo: str = GITHUB_REPO,
    notify: bool = True,
) -> Dict[str, Any]:
    """
    Checks GitHub Releases API for a newer version.
    Returns release information and triggers desktop notification if a newer version is found.
    """
    with _GITHUB_CHECK_LOCK:
        return _check_github_release_locked(force=force, repo=repo, notify=notify)


def _check_github_release_locked(
    force: bool = False,
    repo: str = GITHUB_REPO,
    notify: bool = True,
) -> Dict[str, Any]:
    state = load_version_state()
    now = time.time()
    last_check = float(state.get("last_check_timestamp") or 0)

    if not force and (now - last_check < CHECK_INTERVAL_SECONDS):
        return {
            "ok": True,
            "cached": True,
            **get_cached_update_status(repo=repo),
        }

    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"AniBase/{APP_VERSION}",
            "Accept": "application/vnd.github.v3+json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            if resp.status != 200:
                cached = get_cached_update_status(repo=repo)
                return {
                    **cached,
                    "ok": False,
                    "cached": False,
                    "error": f"GitHub API returned HTTP {resp.status}",
                }

            raw_data = resp.read().decode("utf-8")
            release = json.loads(raw_data)
            tag_name = str(release.get("tag_name") or "").strip()
            html_url = _safe_release_url(release.get("html_url"), repo=repo)
            body = str(release.get("body") or "")
            name = str(release.get("name") or tag_name or f"v{APP_VERSION}").strip()
            published_at = str(release.get("published_at") or "").strip()

            clean_ver = tag_name.lstrip("vV").strip() or APP_VERSION
            update_available = is_version_newer(clean_ver, APP_VERSION)
            release_assets = release.get("assets", [])
            selected_asset = select_release_asset(release_assets)
            checksum_asset = select_checksum_asset(release_assets, selected_asset.get("name", ""))
            inline_sha256 = (
                selected_asset.get("sha256")
                or parse_sha256_manifest(body, selected_asset.get("name", ""))
            )

            state["last_check_timestamp"] = now
            state["latest_known_release"] = clean_ver
            state["latest_release_name"] = name
            state["latest_published_at"] = published_at
            state["latest_release_url"] = html_url
            state["latest_release_notes"] = body[:2000] if body else ""
            state["latest_asset_name"] = selected_asset.get("name", "")
            state["latest_asset_url"] = selected_asset.get("url", "")
            state["latest_asset_size"] = int(selected_asset.get("size") or 0)
            state["latest_asset_sha256"] = inline_sha256
            state["latest_checksum_url"] = checksum_asset.get("url", "")

            notified = False
            if update_available and notify:
                last_notified = state.get("last_notified_release")
                if last_notified != clean_ver:
                    send_desktop_notification(
                        f"AniBase Update Available (v{clean_ver})",
                        f"Version v{clean_ver} is available on GitHub. Open Settings for 1-click update.",
                    )
                    state["last_notified_release"] = clean_ver
                    notified = True

            save_version_state(state)
            install_dir, can_auto_update, auto_update_reason = detect_install_directory()
            if can_auto_update and update_available and not selected_asset.get("url"):
                can_auto_update = False
                auto_update_reason = "No automatic ZIP package for this OS is available in the GitHub release."
            return {
                "ok": True,
                "cached": False,
                "current_version": APP_VERSION,
                "latest_version": clean_ver,
                "release_name": name,
                "published_at": published_at,
                "update_available": update_available,
                "release_url": html_url,
                "release_notes": body,
                "download_asset_name": selected_asset.get("name", ""),
                "download_asset_url": selected_asset.get("url", ""),
                "download_asset_size": int(selected_asset.get("size") or 0),
                "install_dir": install_dir,
                "can_auto_update": can_auto_update,
                "auto_update_reason": auto_update_reason,
                "last_checked_at": now,
                "has_checked": True,
                "github_repo": repo,
                "notified": notified,
            }
    except urllib.error.HTTPError as e:
        try:
            app_log(f"GitHub release check HTTP error: {e}", "DEBUG")
            err_msg = (
                "No releases have been published on GitHub yet (HTTP 404)."
                if e.code == 404
                else f"GitHub API error (HTTP {e.code}): {e.reason}"
            )
            cached = get_cached_update_status(repo=repo)
            return {
                **cached,
                "ok": False,
                "cached": False,
                "error": err_msg,
            }
        finally:
            try:
                e.close()
            except Exception:
                pass
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        app_log(f"GitHub release check failed: {e}", "DEBUG")
        cached = get_cached_update_status(repo=repo)
        return {
            **cached,
            "ok": False,
            "cached": False,
            "error": str(e),
        }
    except Exception as e:
        app_log(f"Unexpected error in GitHub release check: {e}", "WARN")
        cached = get_cached_update_status(repo=repo)
        return {
            **cached,
            "ok": False,
            "cached": False,
            "error": str(e),
        }


def start_update_checker_service(initial_delay_sec: float = 3.0, poll_interval_sec: float = 21600.0):
    """
    Starts a background daemon thread that:
    1. Delivers post-update notification if the app was just upgraded.
    2. Checks GitHub releases for new updates and notifies if available.
    3. Runs periodically in the background.
    """
    global _UPDATE_CHECKER_THREAD

    with _UPDATE_CHECKER_LOCK:
        if _UPDATE_CHECKER_THREAD is not None and _UPDATE_CHECKER_THREAD.is_alive():
            return _UPDATE_CHECKER_THREAD

        def _worker():
            if wait_for_shutdown(initial_delay_sec):
                return
            try:
                check_post_update_notification()
            except Exception as e:
                app_log(f"Error in post-update notification check: {e}", "WARN")

            while not is_shutdown_requested():
                try:
                    check_github_release(force=False, notify=True)
                except Exception as e:
                    app_log(f"Error checking GitHub release in background: {e}", "DEBUG")
                if wait_for_shutdown(poll_interval_sec):
                    break

        thread = threading.Thread(target=_worker, name="update-checker-service", daemon=True)
        _UPDATE_CHECKER_THREAD = thread
        thread.start()
        return thread


# =========================================================================
# 1-Click Self-Updater (Download, Safe Extract, Replace & Auto-Restart)
# =========================================================================

def _set_auto_update_state(**updates) -> Dict[str, Any]:
    with _AUTO_UPDATE_LOCK:
        _AUTO_UPDATE_STATE.update(updates)
        _AUTO_UPDATE_STATE["updated_at"] = time.time()
        return dict(_AUTO_UPDATE_STATE)


def get_auto_update_status() -> Dict[str, Any]:
    """Return a thread-safe snapshot of the current 1-click auto-update status."""
    with _AUTO_UPDATE_LOCK:
        return dict(_AUTO_UPDATE_STATE)


def safe_extract_update_zip(
    archive_path: str,
    dest_dir: str,
    is_windows: Optional[bool] = None,
    max_uncompressed_bytes: int = MAX_UPDATE_UNCOMPRESSED_BYTES,
    max_entries: int = MAX_UPDATE_ZIP_ENTRIES,
) -> Path:
    """Safely extract a release ZIP into dest_dir (anti Zip-Slip, anti zip-bomb, anti symlink)."""
    target_windows = (os.name == "nt") if is_windows is None else bool(is_windows)
    dest_root = Path(dest_dir).resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    raw_dir = dest_root / "_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_root = raw_dir.resolve()

    total_extracted = 0
    with zipfile.ZipFile(archive_path, "r") as zf:
        members = zf.infolist()
        if len(members) > max_entries:
            raise ValueError(
                f"Update archive exceeds maximum entry limit ({len(members)} > {max_entries})."
            )
        for member in members:
            member_name = member.filename.replace("\\", "/")
            if (
                not member_name
                or member_name.startswith("/")
                or member_name.startswith("../")
                or "/../" in member_name
                or member_name == ".."
                or member_name.endswith("/..")
            ):
                raise ValueError(f"Unsafe entry in update archive: {member.filename}")
            unix_mode = (member.external_attr >> 16) & 0o170000
            if unix_mode == stat.S_IFLNK:
                raise ValueError(f"Symlink entry not allowed in update archive: {member.filename}")
            target = (raw_root / member_name).resolve()
            if not target.is_relative_to(raw_root):
                raise ValueError(f"Zip-Slip path detected in update archive: {member.filename}")
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                if member.file_size < 0 or (total_extracted + member.file_size) > max_uncompressed_bytes:
                    raise ValueError(
                        f"Update archive exceeds maximum uncompressed size ({max_uncompressed_bytes} bytes)."
                    )
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, target.open("wb") as dst:
                    while True:
                        chunk = src.read(256 * 1024)
                        if not chunk:
                            break
                        total_extracted += len(chunk)
                        if total_extracted > max_uncompressed_bytes:
                            raise ValueError(
                                f"Update archive exceeds maximum uncompressed size ({max_uncompressed_bytes} bytes)."
                            )
                        dst.write(chunk)

    top_entries = list(raw_root.iterdir())
    if len(top_entries) == 1 and top_entries[0].is_dir():
        payload_root = top_entries[0]
    else:
        payload_root = raw_root

    expected_bin = "AniBase.exe" if target_windows else "AniBase"
    bin_path = payload_root / expected_bin
    if not bin_path.is_file():
        raise ValueError(f"Invalid update package: {expected_bin} not found.")

    if not target_windows:
        for rel_exec in ("AniBase", "tools/ffmpeg", "tools/ffprobe"):
            exe_candidate = payload_root / rel_exec
            if exe_candidate.is_file():
                try:
                    os.chmod(exe_candidate, 0o755)
                except OSError:
                    pass

    return payload_root


def _open_verified_github_stream(download_url: str, accept: str = "application/octet-stream", timeout: int = 30):
    """Open a streaming HTTP GET with per-hop HTTPS + GitHub host allowlist validation."""
    import requests

    current_url = _safe_asset_download_url(download_url)
    if not current_url:
        raise ValueError("Invalid or disallowed GitHub asset download URL.")

    headers = {
        "User-Agent": f"AniBase/{APP_VERSION}",
        "Accept": accept,
    }

    resp = None
    for _ in range(6):
        r = requests.get(current_url, headers=headers, stream=True, timeout=timeout, allow_redirects=False)
        if r.status_code in (301, 302, 303, 307, 308):
            location = r.headers.get("Location", "")
            r.close()
            if not location:
                raise RuntimeError("Empty redirect from GitHub download server.")
            next_url = urllib.parse.urljoin(current_url, location.strip())
            parsed_next = urllib.parse.urlparse(next_url)
            ok, safe_next, err = validate_external_provider_url(
                next_url,
                allowed_hosts=_ALLOWED_ASSET_DOWNLOAD_HOSTS,
            )
            if not ok or parsed_next.scheme.lower() != "https":
                raise ValueError(err or "Download redirect points to an unsafe or non-GitHub URL.")
            current_url = safe_next
            continue
        resp = r
        break

    if resp is None:
        raise RuntimeError("Too many redirects while downloading update.")
    return resp


def _fetch_expected_sha256(checksum_url: str, asset_name: str) -> str:
    """Download a GitHub checksum manifest asset and extract the SHA-256 digest for asset_name."""
    resp = _open_verified_github_stream(checksum_url, accept="text/plain,*/*", timeout=15)
    try:
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to download checksum manifest (HTTP {resp.status_code}).")
        chunks: List[bytes] = []
        total = 0
        for chunk in resp.iter_content(chunk_size=16 * 1024):
            if not chunk:
                continue
            total += len(chunk)
            if total > MAX_CHECKSUM_MANIFEST_BYTES:
                raise ValueError("Checksum manifest exceeds safety size limit.")
            chunks.append(chunk)
        text = b"".join(chunks).decode("utf-8", errors="replace")
    finally:
        resp.close()

    parsed_path = urllib.parse.urlparse(checksum_url).path.lower()
    allow_bare = parsed_path.endswith(".sha256") or parsed_path.endswith(".sha256sum")
    digest = parse_sha256_manifest(text, asset_name, allow_bare=allow_bare)
    if not digest:
        raise ValueError(f"Checksum manifest does not contain a valid SHA-256 entry for {asset_name}.")
    return digest


def _download_release_archive(
    download_url: str,
    dest_zip: Path,
    expected_size: int = 0,
    expected_sha256: str = "",
) -> Path:
    """Stream-download a GitHub release ZIP with per-hop allowlist validation, size check, and SHA-256 verification."""
    norm_expected_sha256 = normalize_sha256(expected_sha256)
    if expected_sha256 and not norm_expected_sha256:
        raise ValueError("Invalid expected SHA-256 digest.")

    resp = _open_verified_github_stream(download_url, accept="application/octet-stream", timeout=30)
    part_path = dest_zip.with_suffix(".zip.part")
    try:
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to download update (HTTP {resp.status_code}).")

        content_length_raw = resp.headers.get("Content-Length")
        content_length = int(content_length_raw) if (content_length_raw and str(content_length_raw).isdigit()) else 0
        expected_size_int = int(expected_size or 0)
        total_bytes = content_length or expected_size_int
        if total_bytes > MAX_UPDATE_ARCHIVE_BYTES:
            raise RuntimeError("Update archive exceeds the safe size limit (650 MB).")

        dest_zip.parent.mkdir(parents=True, exist_ok=True)
        downloaded = 0
        last_report = 0.0
        hasher = hashlib.sha256()

        with part_path.open("wb") as out:
            for chunk in resp.iter_content(chunk_size=256 * 1024):
                if not chunk:
                    continue
                downloaded += len(chunk)
                if downloaded > MAX_UPDATE_ARCHIVE_BYTES:
                    raise RuntimeError("Update archive exceeds the safe size limit (650 MB).")
                out.write(chunk)
                hasher.update(chunk)

                now = time.time()
                if now - last_report >= 0.2 or (total_bytes and downloaded >= total_bytes):
                    pct = round((downloaded / total_bytes) * 100.0, 1) if total_bytes > 0 else 0.0
                    _set_auto_update_state(
                        downloaded_bytes=downloaded,
                        total_bytes=total_bytes,
                        progress_percent=min(99.0, pct),
                        message=f"Downloading update... {pct:.0f}%" if total_bytes > 0 else "Downloading update...",
                    )
                    last_report = now

        if downloaded <= 0:
            raise RuntimeError("Downloaded update archive is empty.")
        if content_length > 0 and downloaded != content_length:
            raise RuntimeError(
                f"Incomplete update download (received {downloaded} bytes, Content-Length {content_length})."
            )
        if expected_size_int > 0 and downloaded != expected_size_int:
            raise RuntimeError(
                f"Update archive size mismatch (received {downloaded} bytes, expected {expected_size_int})."
            )
        if norm_expected_sha256:
            actual_sha256 = hasher.hexdigest().lower()
            if not hmac.compare_digest(actual_sha256, norm_expected_sha256):
                raise ValueError(
                    f"SHA-256 checksum mismatch for update archive "
                    f"(expected {norm_expected_sha256[:12]}..., got {actual_sha256[:12]}...)."
                )
        part_path.replace(dest_zip)
        return dest_zip
    except Exception:
        try:
            if part_path.exists():
                part_path.unlink()
        except OSError:
            pass
        raise
    finally:
        resp.close()


def _validate_bat_path(val: str) -> str:
    """Validate and escape a Windows path for safe inclusion in a generated .bat helper."""
    if not val or any(ch in _BAT_FORBIDDEN_CHARS for ch in val):
        raise ValueError(f"Unsafe character in update path for batch script: {val!r}")
    return val.replace("%", "%%")


def _write_and_launch_update_helper(
    payload_dir: Path,
    install_dir: Path,
    staging_root: Path,
    archive_path: Path,
    pid: int,
    launch: bool = True,
    target_os: Optional[str] = None,
) -> Path:
    """Create and launch a detached OS helper script that backs up, replaces install_dir (with rollback), and restarts AniBase."""
    updates_root = Path(get_user_data_dir()) / "updates"
    updates_root.mkdir(parents=True, exist_ok=True)
    is_windows = (target_os == "windows") if target_os is not None else (os.name == "nt")

    if is_windows:
        helper_path = updates_root / f"apply_update_{int(pid)}.bat"
        src = _validate_bat_path(str(payload_dir))
        dst = _validate_bat_path(str(install_dir))
        stg = _validate_bat_path(str(staging_root))
        bkp = _validate_bat_path(str(staging_root / "_rollback_backup"))
        arc = _validate_bat_path(str(archive_path))
        exe = _validate_bat_path(str(install_dir / "AniBase.exe"))
        script = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            "setlocal\r\n"
            f'set "TARGET_PID={int(pid)}"\r\n'
            f'set "SRC={src}"\r\n'
            f'set "DST={dst}"\r\n'
            f'set "STG={stg}"\r\n'
            f'set "BKP={bkp}"\r\n'
            f'set "ARC={arc}"\r\n'
            f'set "EXE={exe}"\r\n'
            "set /a TRIES=0\r\n"
            ":waitloop\r\n"
            'tasklist /FI "PID eq %TARGET_PID%" 2>nul | "%SystemRoot%\\System32\\find.exe" /I "%TARGET_PID%" >nul\r\n'
            "if errorlevel 1 goto apply\r\n"
            "set /a TRIES+=1\r\n"
            "if %TRIES% GEQ 25 goto apply\r\n"
            "ping -n 2 127.0.0.1 >nul\r\n"
            "goto waitloop\r\n"
            ":apply\r\n"
            "ping -n 2 127.0.0.1 >nul\r\n"
            'mkdir "%BKP%" >nul 2>&1\r\n'
            'if exist "%EXE%" copy /Y "%EXE%" "%BKP%\\AniBase.exe" >nul 2>&1\r\n'
            "for %%D in (_internal python anibase static templates tools) do (\r\n"
            '  if exist "%DST%\\%%D" (\r\n'
            '    robocopy "%DST%\\%%D" "%BKP%\\%%D" /E /R:2 /W:1 /NFL /NDL /NJH /NJS /NP >nul 2>&1\r\n'
            "  )\r\n"
            ")\r\n"
            "set APPLY_FAILED=0\r\n"
            "for %%D in (_internal python anibase static templates tools) do (\r\n"
            '  if exist "%SRC%\\%%D" (\r\n'
            '    robocopy "%SRC%\\%%D" "%DST%\\%%D" /MIR /R:5 /W:1 /NFL /NDL /NJH /NJS /NP >nul 2>&1\r\n'
            "    if errorlevel 8 set APPLY_FAILED=1\r\n"
            "  )\r\n"
            ")\r\n"
            'if "%APPLY_FAILED%"=="0" (\r\n'
            '  robocopy "%SRC%" "%DST%" /E /R:5 /W:1 /NFL /NDL /NJH /NJS /NP '
            '/XD cache logs /XF settings.json library.db library.db-wal library.db-shm '
            'mal_auth.json .vault_key watch_history.json watch_status.json version_state.json '
            'anibase.log mal_scrobble_cache.json mal_profile_cache.json >nul 2>&1\r\n'
            "  if errorlevel 8 set APPLY_FAILED=1\r\n"
            ")\r\n"
            'if not "%APPLY_FAILED%"=="0" (\r\n'
            '  robocopy "%BKP%" "%DST%" /E /R:2 /W:1 /NFL /NDL /NJH /NJS /NP >nul 2>&1\r\n'
            "  goto cleanup\r\n"
            ")\r\n"
            ":cleanup\r\n"
            'if exist "%EXE%" start "" /D "%DST%" "%EXE%"\r\n'
            'rmdir /S /Q "%STG%" >nul 2>&1\r\n'
            'del /F /Q "%ARC%" >nul 2>&1\r\n'
            '(goto) 2>nul & del /F /Q "%~f0"\r\n'
        )
        helper_path.write_text(script, encoding="utf-8")
        if launch:
            # CREATE_NO_WINDOW and DETACHED_PROCESS are mutually exclusive on Win32;
            # combining them causes Windows 11 Terminal to pop up visibly.
            flags = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            )
            subprocess.Popen(
                ["cmd.exe", "/c", str(helper_path)],
                creationflags=flags,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
        return helper_path

    import shlex
    helper_path = updates_root / f"apply_update_{int(pid)}.sh"
    src_q = shlex.quote(str(payload_dir))
    dst_q = shlex.quote(str(install_dir))
    stg_q = shlex.quote(str(staging_root))
    bkp_q = shlex.quote(str(staging_root / "_rollback_backup"))
    arc_q = shlex.quote(str(archive_path))
    exe_q = shlex.quote(str(install_dir / "AniBase"))
    self_q = shlex.quote(str(helper_path))
    script = (
        "#!/bin/sh\n"
        "if [ -n \"${LD_LIBRARY_PATH_ORIG+x}\" ]; then\n"
        "  if [ -n \"$LD_LIBRARY_PATH_ORIG\" ]; then\n"
        "    export LD_LIBRARY_PATH=\"$LD_LIBRARY_PATH_ORIG\"\n"
        "  else\n"
        "    unset LD_LIBRARY_PATH\n"
        "  fi\n"
        "else\n"
        "  unset LD_LIBRARY_PATH\n"
        "fi\n"
        f"TARGET_PID={int(pid)}\n"
        "TRIES=0\n"
        "while kill -0 \"$TARGET_PID\" 2>/dev/null; do\n"
        "  TRIES=$((TRIES + 1))\n"
        "  [ \"$TRIES\" -ge 25 ] && break\n"
        "  sleep 1\n"
        "done\n"
        "sleep 0.5\n"
        f"BKP={bkp_q}\n"
        "mkdir -p \"$BKP\"\n"
        f"if [ -f {exe_q} ]; then cp -a {exe_q} \"$BKP/AniBase\" 2>/dev/null || true; fi\n"
        "for SUB in _internal python anibase static templates tools; do\n"
        f"  if [ -d {dst_q}/\"$SUB\" ]; then\n"
        f"    cp -a {dst_q}/\"$SUB\" \"$BKP/$SUB\" 2>/dev/null || true\n"
        "  fi\n"
        "done\n"
        "rollback_update() {\n"
        f"  if [ -f \"$BKP/AniBase\" ]; then cp -a \"$BKP/AniBase\" {exe_q} 2>/dev/null || true; fi\n"
        "  for SUB in _internal python anibase static templates tools; do\n"
        "    if [ -d \"$BKP/$SUB\" ]; then\n"
        f"      rm -rf {dst_q}/\"$SUB\" 2>/dev/null || true\n"
        f"      cp -a \"$BKP/$SUB\" {dst_q}/\"$SUB\" 2>/dev/null || true\n"
        "    fi\n"
        "  done\n"
        "}\n"
        "APPLY_OK=1\n"
        "if command -v rsync >/dev/null 2>&1; then\n"
        "  for SUB in _internal python anibase static templates tools; do\n"
        f"    if [ -d {src_q}/\"$SUB\" ]; then\n"
        f"      mkdir -p {dst_q}/\"$SUB\" || APPLY_OK=0\n"
        f"      rsync -a --delete {src_q}/\"$SUB\"/ {dst_q}/\"$SUB\"/ || APPLY_OK=0\n"
        "    fi\n"
        "  done\n"
        "  if [ \"$APPLY_OK\" -eq 1 ]; then\n"
        "    rsync -a "
        "--exclude='cache' --exclude='logs' --exclude='settings.json' "
        "--exclude='library.db*' --exclude='mal_auth.json' "
        "--exclude='.vault_key' --exclude='watch_*.json' "
        "--exclude='version_state.json' --exclude='anibase.log' "
        "--exclude='mal_*_cache.json' "
        f"{src_q}/ {dst_q}/ || APPLY_OK=0\n"
        "  fi\n"
        "else\n"
        "  for SUB in _internal python anibase static templates tools; do\n"
        f"    if [ -d {src_q}/\"$SUB\" ]; then\n"
        f"      rm -rf {dst_q}/\"$SUB\" && cp -a {src_q}/\"$SUB\" {dst_q}/\"$SUB\" || APPLY_OK=0\n"
        "    fi\n"
        "  done\n"
        "  if [ \"$APPLY_OK\" -eq 1 ]; then\n"
        f"    for ENTRY in {src_q}/* {src_q}/.[!.]* {src_q}/..?*; do\n"
        "      [ -e \"$ENTRY\" ] || continue\n"
        "      BASE=$(basename \"$ENTRY\")\n"
        "      case \"$BASE\" in\n"
        "        _internal|python|anibase|static|templates|tools|cache|logs|settings.json|library.db|library.db-wal|library.db-shm|mal_auth.json|.vault_key|watch_*.json|version_state.json|anibase.log|mal_*_cache.json)\n"
        "          continue\n"
        "          ;;\n"
        "      esac\n"
        f"      cp -a \"$ENTRY\" {dst_q}/ || APPLY_OK=0\n"
        "    done\n"
        "  fi\n"
        "fi\n"
        "if [ \"$APPLY_OK\" -ne 1 ]; then\n"
        "  rollback_update\n"
        "fi\n"
        f"chmod +x {exe_q} 2>/dev/null || true\n"
        f"rm -rf {stg_q} {arc_q} 2>/dev/null || true\n"
        f"if [ -x {exe_q} ]; then\n"
        f"  nohup {exe_q} >/dev/null 2>&1 &\n"
        "fi\n"
        f"rm -f {self_q} 2>/dev/null || true\n"
    )
    helper_path.write_text(script, encoding="utf-8", newline="\n")
    os.chmod(helper_path, 0o700)

    if launch:
        from anibase.utils import build_clean_host_env
        helper_env = build_clean_host_env()

        subprocess.Popen(
            ["/bin/sh", str(helper_path)],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            env=helper_env,
        )
    return helper_path


def _trigger_graceful_exit_for_update() -> None:
    """Close desktop window and terminate current process cleanly so the helper can replace files."""
    try:
        from anibase.utils import request_shutdown
        request_shutdown()
    except Exception as err:
        app_log(f"Updater request_shutdown failed: {err}", "DEBUG")
    try:
        from anibase.desktop.shell import close_desktop_window_permanent
        close_desktop_window_permanent()
    except Exception as err:
        app_log(f"Updater close_desktop_window_permanent failed: {err}", "DEBUG")
    time.sleep(0.5)

    # On Windows, os.kill(pid, SIGTERM) calls hard TerminateProcess bypassing WAL checkpoint & graceful cleanup.
    tray_mod = sys.modules.get("tray_ui")
    if tray_mod is not None and hasattr(tray_mod, "request_tray_shutdown"):
        try:
            tray_mod.request_tray_shutdown()
            time.sleep(1.5)
        except Exception:
            pass
    elif os.name != "nt":
        try:
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(1.5)
        except Exception:
            pass
    else:
        try:
            from anibase.watcher import join_background_workers
            join_background_workers(timeout=3)
        except Exception as err:
            app_log(f"Updater join_background_workers failed: {err}", "DEBUG")
    os._exit(0)


def start_auto_update(repo: str = GITHUB_REPO) -> Dict[str, Any]:
    """Start the 1-click download, verify, replace, and auto-restart workflow in a background thread."""
    with _AUTO_UPDATE_LOCK:
        active_state = _AUTO_UPDATE_STATE.get("state")
        if active_state in {"checking", "downloading", "extracting", "verifying", "applying", "restarting"}:
            return {"ok": True, "already_running": True, **dict(_AUTO_UPDATE_STATE)}
        _AUTO_UPDATE_STATE.update(
            state="checking",
            message="Checking release metadata...",
            error="",
            started_at=time.time(),
            updated_at=time.time(),
        )

    def _abort_preflight(error_msg: str, next_state: str = "idle") -> Dict[str, Any]:
        _set_auto_update_state(state=next_state, error=error_msg if next_state == "error" else "", message="")
        return {"ok": False, "error": error_msg}

    try:
        install_dir_str, can_auto_update, reason = detect_install_directory()
        if not can_auto_update:
            return _abort_preflight(reason or "Auto-update is not available for this installation.")

        status = get_cached_update_status(repo=repo)
        if not status.get("update_available") or not status.get("download_asset_url"):
            status = check_github_release(force=True, repo=repo, notify=False)

        if not status.get("update_available"):
            return _abort_preflight(f"AniBase is already up to date (v{APP_VERSION}).")

        asset_url = status.get("download_asset_url") or ""
        asset_name = status.get("download_asset_name") or "update.zip"
        asset_size = int(status.get("download_asset_size") or 0)
        asset_sha256 = normalize_sha256(status.get("download_asset_sha256"))
        checksum_url = _safe_asset_download_url(status.get("download_checksum_url"))
        target_version = str(status.get("latest_version") or "").strip()

        if not asset_url:
            return _abort_preflight("No compatible release ZIP asset was found for this operating system.")

        allow_unverified = os.environ.get("ANIBASE_ALLOW_UNVERIFIED_UPDATE", "0").strip().lower() in {"1", "true", "yes"}
        if not asset_sha256 and not checksum_url and not allow_unverified:
            return _abort_preflight(
                "Update blocked: release archive has no SHA-256 checksum manifest. "
                "Download manually from GitHub or set ANIBASE_ALLOW_UNVERIFIED_UPDATE=1.",
                next_state="error",
            )

        started_state = _set_auto_update_state(
            state="downloading",
            version=target_version,
            asset_name=asset_name,
            downloaded_bytes=0,
            total_bytes=asset_size,
            progress_percent=0.0,
            message=f"Starting download of {asset_name}...",
            error="",
            started_at=time.time(),
        )
    except Exception as pre_err:
        return _abort_preflight(str(pre_err), next_state="error")

    def _run():
        updates_dir = Path(get_user_data_dir()) / "updates"
        updates_dir.mkdir(parents=True, exist_ok=True)
        archive_path = updates_dir / f"anibase-v{target_version}-{os.getpid()}.zip"
        staging_root = Path(tempfile.mkdtemp(prefix=f"staging-v{target_version}-", dir=updates_dir))
        try:
            expected_sha256 = asset_sha256
            if not expected_sha256 and checksum_url:
                _set_auto_update_state(
                    state="verifying",
                    message="Downloading SHA-256 checksum manifest...",
                )
                expected_sha256 = _fetch_expected_sha256(checksum_url, asset_name)

            _set_auto_update_state(
                state="downloading",
                message=f"Downloading {asset_name}...",
            )
            _download_release_archive(
                asset_url,
                archive_path,
                expected_size=asset_size,
                expected_sha256=expected_sha256,
            )

            _set_auto_update_state(
                state="extracting",
                progress_percent=100.0,
                message="Extracting and verifying update package...",
            )
            payload_dir = safe_extract_update_zip(str(archive_path), str(staging_root))

            _set_auto_update_state(
                state="applying",
                message="Preparing installation update...",
            )
            _write_and_launch_update_helper(
                payload_dir=payload_dir,
                install_dir=Path(install_dir_str),
                staging_root=staging_root,
                archive_path=archive_path,
                pid=os.getpid(),
            )

            _set_auto_update_state(
                state="restarting",
                message=f"Update v{target_version} ready. Restarting AniBase...",
            )
            app_log(f"Auto-update v{target_version} staged; restarting AniBase to apply.", "INFO")
            threading.Thread(
                target=_trigger_graceful_exit_for_update,
                name="auto-update-exit",
                daemon=True,
            ).start()
        except Exception as err:
            app_log(f"Auto-update failed: {err}", "ERROR")
            shutil.rmtree(staging_root, ignore_errors=True)
            try:
                if archive_path.exists():
                    archive_path.unlink()
            except OSError:
                pass
            _set_auto_update_state(
                state="error",
                error=str(err),
                message=f"Update failed: {err}",
            )

    threading.Thread(target=_run, name="auto-updater-worker", daemon=True).start()
    return {"ok": True, **started_state}
