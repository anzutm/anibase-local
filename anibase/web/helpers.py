# anibase/web/helpers.py
"""Web helper functions, decorators, context processors, and query utilities."""

import os
import sys
import re
import json
import gzip
import time
import shutil
import sqlite3
import secrets
import subprocess
import functools
import ipaddress
import threading
from urllib.parse import unquote
from pathlib import Path

from flask import request, jsonify, redirect, url_for, render_template
from werkzeug.exceptions import RequestEntityTooLarge

import anibase.constants as constants
from anibase.constants import (
    RESOURCE_DIR,
    MAX_REQUEST_BODY_BYTES,
    THEME_PRESETS,
    SHORTCUT_DEFINITIONS,
    DEFAULT_PLAYER_SHORTCUTS,
    CHARACTER_CACHE,
    DEFAULT_MAL_CLIENT_ID,
    VIDEO_EXTENSIONS,
)
from anibase.logging import app_log
from anibase.utils import (
    is_shutdown_requested,
    is_resolved_path_inside,
    safe_cache_name,
    clean_movie_title,
    safe_join_media_path,
    sanitize_anilist_description_text,
)
from anibase.settings import (
    load_settings,
    get_default_settings,
    get_settings_library_paths,
    get_action_token,
    get_lan_action_token,
    get_submitted_action_token,
    validate_action_token,
    validate_lan_action_token,
    is_setup_complete,
    get_effective_mal_client_id,
    apply_settings as core_apply_settings,
)
from anibase.db import db_connection, search_anime_fts
from anibase.watch import (
    load_watch_status,
    get_episode_watch_status,
)
_DEFAULT_GET_EPISODE_WATCH_STATUS = get_episode_watch_status
from anibase.ffmpeg import get_media_dependency_diagnostics
from anibase.metadata import (
    get_cached_metadata_only,
    get_cached_anilist_info,
)
_DEFAULT_GET_CACHED_ANILIST_INFO = get_cached_anilist_info
_BG_META_LOCK = threading.Lock()
_BG_META_LAST_ATTEMPT = {}
_BG_META_COOLDOWN_SECONDS = 300.0
from anibase.integrations.mal import load_mal_auth
from anibase.integrations.discord import reset_discord_rpc
from anibase.scanner import is_configured_movie_folder_name

_app = None


def set_app(app):
    global _app
    _app = app


def json_error(error, message, status_code):
    return jsonify({
        "ok": False,
        "error": error,
        "message": message
    }), status_code


def handle_request_entity_too_large(_error):
    return json_error(
        "payload_too_large",
        "Request body is too large.",
        413
    )


def get_json_body():
    try:
        data = request.get_json(silent=False)
    except RequestEntityTooLarge:
        raise
    except Exception:
        return None, json_error(
            "invalid_json",
            "Request body must be valid JSON.",
            400
        )

    if not isinstance(data, dict):
        return None, json_error(
            "invalid_json",
            "Request body must be a JSON object.",
            400
        )

    return data, None


def require_action_token(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if not validate_action_token():
            return json_error(
                "invalid_action_token",
                "Invalid or missing action token.",
                403
            )

        return func(*args, **kwargs)

    return wrapper


def require_playback_action_token(func):
    """Allow host action_token everywhere and scoped LAN playback token on non-local requests."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if validate_action_token():
            return func(*args, **kwargs)
        if not is_local_request() and validate_lan_action_token():
            return func(*args, **kwargs)
        return json_error(
            "invalid_action_token",
            "Invalid or missing action token.",
            403
        )

    return wrapper


def inject_action_token():
    if is_local_request():
        return {
            "action_token": get_action_token()
        }
    return {
        "action_token": get_lan_action_token()
    }


def internal_url_for(endpoint, **values):
    try:
        return url_for(endpoint, **values)
    except RuntimeError:
        target_app = _app
        if target_app is not None:
            with target_app.test_request_context():
                return url_for(endpoint, **values)
        raise


def is_local_client_address(address):
    if not address:
        return False

    normalized_address = address.split("%", 1)[0]
    if normalized_address.lower() == "localhost":
        return True

    try:
        ip = ipaddress.ip_address(normalized_address)
    except ValueError:
        return False

    if ip.is_loopback:
        return True

    mapped_ip = getattr(ip, "ipv4_mapped", None)
    return bool(mapped_ip and mapped_ip.is_loopback)


def is_local_request():
    return is_local_client_address(request.remote_addr)


def host_only(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if is_local_request():
            return func(*args, **kwargs)

        if request.accept_mimetypes.accept_html and not request.accept_mimetypes.accept_json:
            return "This action is only available on the server device.", 403

        return json_error(
            "host_only",
            "This action is only available on the server device.",
            403
        )

    return wrapper


def is_lan_client_address(address):
    if is_local_client_address(address):
        return True

    if not address:
        return False

    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False

    return bool(ip.is_private or ip.is_link_local)


def reject_new_work_during_shutdown():
    if is_shutdown_requested():
        return json_error(
            "shutting_down",
            "AniBase is shutting down.",
            503
        )

    return None


def _extract_host_without_port(host_header):
    raw = str(host_header or "").strip().lower()
    if not raw:
        return ""
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end] if end != -1 else raw
    if raw.count(":") == 1:
        return raw.split(":", 1)[0]
    return raw


def is_trusted_host_header(host_header):
    hostname = _extract_host_without_port(host_header)
    if not hostname:
        return False
    if hostname in {"localhost", "127.0.0.1", "::1", "anibase.local"}:
        return True
    if load_settings().get("lan_access_enabled") and is_lan_client_address(hostname):
        return True
    return False


def block_untrusted_host_header():
    if is_trusted_host_header(request.host):
        return None
    return json_error(
        "untrusted_host",
        "Untrusted Host header.",
        403
    )


def block_lan_access_when_disabled():
    if is_local_client_address(request.remote_addr):
        return None

    if load_settings().get("lan_access_enabled") and is_lan_client_address(request.remote_addr):
        return None

    return json_error(
        "lan_access_disabled",
        "LAN access is disabled on this server.",
        403
    )


def redirect_to_setup_when_needed():
    allowed_endpoints = {
        "static",
        "favicon",
        "setup_page",
        "setup_sync",
        "pick_settings_folder",
        "pick_settings_file",
        "api_desktop_activate",
        "api_desktop_reset_window",
        "api_desktop_shutdown",
        "api_desktop_status",
        "api_desktop_check_update",
    }

    if request.endpoint in allowed_endpoints:
        return None

    if not is_setup_complete():
        return redirect(url_for("setup_page"))

    return None


def apply_settings(settings):
    core_apply_settings(settings, reset_discord_rpc_fn=reset_discord_rpc)


def get_current_theme():
    theme = load_settings().get("theme_preset", "dark-blue")
    if theme not in THEME_PRESETS:
        return "dark-blue"
    return theme


def inject_theme():
    return {
        "current_theme": get_current_theme()
    }


def inject_shortcuts():
    settings = load_settings()
    return {
        "player_shortcuts": settings.get("shortcuts", DEFAULT_PLAYER_SHORTCUTS),
        "shortcut_definitions": SHORTCUT_DEFINITIONS,
    }


def inject_mal_user():
    auth = load_mal_auth()
    is_authed = bool(auth.get("access_token"))
    return {
        "mal_authenticated": is_authed,
        "mal_username": auth.get("username", "") if is_authed else "",
        "mal_picture": auth.get("picture", "") if is_authed else "",
    }


def inject_platform():
    return {
        "os_platform": "windows" if os.name == "nt" else "linux",
        "is_windows": os.name == "nt",
        "is_linux": os.name != "nt",
    }


def get_character_image_cache_path(anime_name, filename):
    safe_anime = safe_cache_name(anime_name)
    if not safe_anime or safe_anime in {".", ".."}:
        return None

    try:
        decoded_filename = unquote(str(filename or ""))
    except Exception:
        return None

    if (
        not decoded_filename
        or "\x00" in decoded_filename
        or decoded_filename in {".", ".."}
        or "/" in decoded_filename
        or "\\" in decoded_filename
        or os.path.isabs(decoded_filename)
        or re.match(r"^[a-zA-Z]:", decoded_filename)
    ):
        return None

    character_root = os.path.realpath(os.path.abspath(CHARACTER_CACHE))
    anime_dir = os.path.realpath(os.path.abspath(os.path.join(character_root, safe_anime)))
    if (
        not is_resolved_path_inside(character_root, anime_dir)
        or os.path.normcase(character_root) == os.path.normcase(anime_dir)
    ):
        return None

    candidate = os.path.realpath(os.path.abspath(os.path.join(anime_dir, decoded_filename)))
    if (
        not is_resolved_path_inside(character_root, candidate)
        or not is_resolved_path_inside(anime_dir, candidate)
    ):
        return None

    return candidate


def dependency_card_state(result):
    if result.get("available"):
        return "valid"

    if result.get("status") in {"not_configured", "not_found"}:
        return "off"

    return "invalid"


def dependency_card_text(result, available_label="Available"):
    if result.get("available"):
        return available_label

    status = result.get("status")
    if status == "not_configured":
        return "Not configured"
    if status == "not_found":
        return "Not found"
    if status == "path_invalid":
        return "Path invalid"

    return "Error"


def build_settings_status_cards(settings, media_diagnostics=None):
    anime_paths = get_settings_library_paths(settings)
    movie_path = constants.MOVIE_PATH
    media_diagnostics = media_diagnostics or get_media_dependency_diagnostics(settings)
    vlc_status = media_diagnostics["vlc"]

    valid_anime_paths = [
        path
        for path in anime_paths
        if os.path.isdir(path)
    ]

    if valid_anime_paths:
        anime_state = "valid"
        anime_text = "Valid"
        anime_detail = f"{len(valid_anime_paths)} of {len(anime_paths)} folder configured"
    else:
        anime_state = "invalid"
        anime_text = "Invalid"
        anime_detail = "Set at least one anime folder"

    if movie_path:
        movie_valid = os.path.isdir(movie_path)
        movie_state = "valid" if movie_valid else "invalid"
        movie_text = "Valid" if movie_valid else "Invalid"
        movie_detail = "Movie folder found" if movie_valid else "Movie folder not found"
    else:
        movie_state = "off"
        movie_text = "Not set"
        movie_detail = "Movies page will stay empty"

    auto_import_enabled = bool(settings.get("auto_import_enabled"))
    lan_access_enabled = bool(settings.get("lan_access_enabled"))
    discord_enabled = bool(settings.get("discord_rpc_enabled"))
    discord_client_id = str(
        settings.get("discord_client_id") or constants.DEFAULT_DISCORD_CLIENT_ID
    ).strip()

    if discord_enabled and discord_client_id:
        discord_state = "valid" if constants.rpc_connected else "off"
        if constants.Presence is None:
            discord_state, discord_text, discord_detail = "invalid", "Update required", "Install the project dependencies to enable Discord Presence."
        elif not discord_client_id.isdigit() or constants.RPC_CONNECTION_STATUS == "invalid_id":
            discord_state, discord_text, discord_detail = "invalid", "Invalid Client ID", "Copy the Application ID from the Discord Developer Portal."
        elif constants.rpc_connected:
            discord_text, discord_detail = "Connected", "Discord is connected; playback updates are enabled."
        elif constants.RPC_CONNECTION_STATUS == "unavailable":
            discord_text, discord_detail = "Discord not available", "Open Discord Desktop on this computer. AniBase retries automatically during playback."
        elif constants.RPC_CONNECTION_STATUS in {"connecting", "retrying"}:
            discord_text, discord_detail = "Reconnecting", "Trying to connect to Discord again automatically."
        else:
            discord_text, discord_detail = "Ready", "Start playback on this computer to connect to Discord."
    elif discord_enabled:
        discord_state = "invalid"
        discord_text = "Needs Client ID"
        discord_detail = "Add a Discord Client ID to connect"
    else:
        discord_state = "off"
        discord_text = "Off"
        discord_detail = "Rich Presence is disabled"

    mal_auth = load_mal_auth()
    mal_enabled = bool(settings.get("mal_scrobble_enabled"))
    mal_client_id = get_effective_mal_client_id(settings)
    if mal_enabled and mal_auth.get("access_token"):
        mal_state = "valid"
        mal_text = f"Connected ({mal_auth.get('username', 'User')})"
        mal_detail = f"Auto-scrobbles when {settings.get('mal_scrobble_threshold', 90)}% watched"
    elif mal_enabled and mal_client_id:
        mal_state = "invalid"
        mal_text = "Not Connected"
        mal_detail = "Click 'Connect MyAnimeList Account' in Settings"
    elif mal_enabled:
        mal_state = "invalid"
        mal_text = "Needs Client ID"
        mal_detail = "Configure MAL Client ID to connect"
    else:
        mal_state = "off"
        mal_text = "Off"
        mal_detail = "Auto-scrobble is disabled"

    return [
        {
            "label": "Anime Library",
            "state": anime_state,
            "text": anime_text,
            "detail": anime_detail,
            "target_id": "settings-library",
            "action_hint": "Manage Paths"
        },
        {
            "label": "Movie Path",
            "state": movie_state,
            "text": movie_text,
            "detail": movie_detail,
            "target_id": "movie_path",
            "action_hint": "Configure Movies"
        },
        {
            "label": "Player",
            "state": dependency_card_state(vlc_status),
            "text": dependency_card_text(vlc_status, "Available"),
            "detail": vlc_status["message"],
            "target_id": "settings-playback",
            "action_hint": "Configure Player"
        },
        {
            "label": "Discord",
            "state": discord_state,
            "text": discord_text,
            "detail": discord_detail,
            "target_id": "settings-integrations",
            "action_hint": "Configure RPC"
        },
        {
            "label": "MyAnimeList",
            "state": mal_state,
            "text": mal_text,
            "detail": mal_detail,
            "target_id": "settings-myanimelist",
            "action_hint": "Connect Account" if mal_state != "valid" else "View Sync"
        },
        {
            "label": "Auto Import",
            "state": "valid" if auto_import_enabled else "off",
            "text": "Active" if auto_import_enabled else "Off",
            "detail": "Download folder scan is active" if auto_import_enabled else "Manual scan still available",
            "target_id": "settings-automation",
            "action_hint": "Open Auto Import"
        },
        {
            "label": "LAN Access",
            "state": "valid" if lan_access_enabled else "off",
            "text": "On" if lan_access_enabled else "Off",
            "detail": "Same-network devices can open the app" if lan_access_enabled else "Only this device can open the app",
            "target_id": "settings-integrations",
            "action_hint": "Network Settings"
        }
    ]


def is_localhost_request():
    return is_local_request()


def _pick_path_linux(picker_type: str) -> str:
    """
    Opens a native Linux file/folder picker via Zenity or kdialog (GTK / KDE).
    Falls back to Tkinter if neither CLI dialog tool is installed.
    Returns the selected path as a string, or '' if cancelled / unavailable.
    """
    is_folder = picker_type != "file"

    # -- Zenity (GNOME / GTK / Project-Bundled) --
    if not shutil.which("zenity") and not shutil.which("kdialog"):
        project_root = Path(__file__).resolve().parent.parent.parent
        bundled_tools = project_root / "tools"
        if (bundled_tools / "zenity").is_file():
            os.environ["PATH"] = f"{bundled_tools}{os.pathsep}{os.environ.get('PATH', '')}"

    if shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", "--title=Select Path"]
        if is_folder:
            cmd.append("--directory")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode == 0:
                return result.stdout.strip()
            # User cancelled or closed Zenity window
            return ""
        except Exception as e:
            app_log(f"Zenity picker failed: {e}", "WARN")

    # -- kdialog (KDE / Qt) --
    if shutil.which("kdialog"):
        if is_folder:
            cmd = ["kdialog", "--getexistingdirectory", "."]
        else:
            cmd = ["kdialog", "--getopenfilename", "."]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode == 0:
                return result.stdout.strip()
            # User cancelled or closed kdialog window
            return ""
        except Exception as e:
            app_log(f"kdialog picker failed: {e}", "WARN")

    # -- Fallback to Tkinter (if graphical session is active) --
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            root.update()
            try:
                if is_folder:
                    return filedialog.askdirectory(parent=root) or ""
                return filedialog.askopenfilename(
                    parent=root,
                    filetypes=[("All files", "*.*")]
                ) or ""
            finally:
                try:
                    root.destroy()
                except Exception:
                    pass
        except Exception as e:
            app_log(f"Tkinter Linux fallback picker failed: {e}", "WARN")

    # -- Fallback to PySide6 QFileDialog (Qt Desktop Portal picker) --
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        try:
            picker_code = (
                "import sys\n"
                "from PySide6.QtWidgets import QApplication, QFileDialog\n"
                "app = QApplication(sys.argv)\n"
                "if sys.argv[1] == 'folder':\n"
                "    path = QFileDialog.getExistingDirectory(None, 'Select Anime Folder', '')\n"
                "else:\n"
                "    path, _ = QFileDialog.getOpenFileName(None, 'Select File', '')\n"
                "if path:\n"
                "    print(path)\n"
            )
            res = subprocess.run(
                [sys.executable, "-c", picker_code, "folder" if is_folder else "file"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if res.returncode == 0:
                return res.stdout.strip()
        except Exception as e:
            app_log(f"PySide6 Linux picker fallback failed: {e}", "WARN")

    return ""


def _pick_path_windows(picker_type: str) -> str:
    """Opens a native Windows file/folder picker safely from a background thread.

    Tries in order:
    1. Isolated PySide6 QFileDialog subprocess (modern Win10/11 Explorer dialog, when not frozen).
    2. PowerShell STA System.Windows.Forms dialog (built into Windows, works in frozen & portable builds).
    3. tkinter fallback (if available).
    """
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    # 1. Isolated PySide6 QFileDialog subprocess (modern Windows Explorer picker, zero tkinter)
    if not getattr(sys, "frozen", False):
        py_exec = sys.executable or ""
        # pythonw.exe suppresses stdout on Windows; prefer sibling python.exe with CREATE_NO_WINDOW
        if py_exec.lower().endswith("pythonw.exe"):
            sibling_py = os.path.join(os.path.dirname(py_exec), "python.exe")
            if os.path.isfile(sibling_py):
                py_exec = sibling_py
        if py_exec and os.path.isfile(py_exec):
            if picker_type == "file":
                qt_script = (
                    "import sys; from PySide6.QtWidgets import QApplication, QFileDialog; "
                    "from PySide6.QtCore import Qt; "
                    "app = QApplication(sys.argv); "
                    "p, _ = QFileDialog.getOpenFileName(None, 'Select Player Executable', '', "
                    "'Executable files (*.exe);;All files (*.*)'); "
                    "sys.stdout.buffer.write((p or '').encode('utf-8'))"
                )
            else:
                qt_script = (
                    "import sys; from PySide6.QtWidgets import QApplication, QFileDialog; "
                    "app = QApplication(sys.argv); "
                    "p = QFileDialog.getExistingDirectory(None, 'Select Anime Library Folder'); "
                    "sys.stdout.buffer.write((p or '').encode('utf-8'))"
                )
            try:
                res = subprocess.run(
                    [py_exec, "-c", qt_script],
                    capture_output=True,
                    timeout=180,
                    creationflags=creationflags,
                )
                if res.returncode == 0:
                    return res.stdout.decode("utf-8", errors="replace").strip()
            except Exception as e:
                app_log(f"PySide6 Windows picker failed, falling back to PowerShell: {e}", "WARN")

    # 2. PowerShell STA native Windows Forms dialog (built-in on all Windows 10/11 PCs)
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if powershell:
        if picker_type == "file":
            ps_script = (
                "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$owner = New-Object System.Windows.Forms.Form; "
                "$owner.TopMost = $true; $owner.StartPosition = 'CenterScreen'; "
                "$dlg = New-Object System.Windows.Forms.OpenFileDialog; "
                "$dlg.Title = 'Select Player Executable'; "
                "$dlg.Filter = 'Executable files (*.exe)|*.exe|All files (*.*)|*.*'; "
                "if ($dlg.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { "
                "[Console]::Write($dlg.FileName) }; "
                "$owner.Dispose()"
            )
        else:
            ps_script = (
                "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$owner = New-Object System.Windows.Forms.Form; "
                "$owner.TopMost = $true; $owner.StartPosition = 'CenterScreen'; "
                "$dlg = New-Object System.Windows.Forms.FolderBrowserDialog; "
                "$dlg.Description = 'Select Anime Library Folder'; "
                "$dlg.UseDescriptionForTitle = $true; "
                "$dlg.ShowNewFolderButton = $true; "
                "if ($dlg.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { "
                "[Console]::Write($dlg.SelectedPath) }; "
                "$owner.Dispose()"
            )
        try:
            res = subprocess.run(
                [powershell, "-NoProfile", "-STA", "-WindowStyle", "Hidden", "-Command", ps_script],
                capture_output=True,
                timeout=180,
                creationflags=creationflags,
            )
            if res.returncode == 0:
                return res.stdout.decode("utf-8", errors="replace").strip()
        except Exception as e:
            app_log(f"PowerShell Windows picker failed, falling back to tkinter: {e}", "WARN")

    # 3. Last-resort tkinter fallback
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    root.update()
    try:
        if picker_type == "file":
            return filedialog.askopenfilename(
                parent=root,
                filetypes=[
                    ("Executable files", "*.exe"),
                    ("All files", "*.*"),
                ]
            ) or ""
        else:
            return filedialog.askdirectory(parent=root) or ""
    finally:
        try:
            root.destroy()
        except Exception:
            pass


def pick_native_path(picker_type: str):
    """
    Cross-platform native path picker (file or folder).
    Uses tkinter on Windows, Zenity/kdialog on Linux/macOS.
    """
    if not is_localhost_request():
        return jsonify({
            "ok": False,
            "path": "",
            "error": "host_only",
            "message": "Browse picker is only available on the server device. Type the path manually from LAN."
        }), 403

    try:
        if os.name == "nt":
            selected_path = _pick_path_windows(picker_type)
        else:
            selected_path = _pick_path_linux(picker_type)

        return jsonify({"ok": True, "path": selected_path})

    except Exception as e:
        app_log(f"Path picker failed: {e}", "ERROR")
        return jsonify({
            "ok": False,
            "path": "",
            "error": "picker_failed",
            "message": "Unable to open picker. Type the path manually."
        }), 500


def pick_windows_path(picker_type: str):
    """Backward-compatibility alias for pick_native_path."""
    return pick_native_path(picker_type)


def get_anime_watch_summary(anime_name, total_episodes, anime_status=None, status_data=None):
    status_data = status_data if isinstance(status_data, dict) else load_watch_status()
    anime_status_data = status_data.get(anime_name, {})
    if not isinstance(anime_status_data, dict):
        anime_status_data = {}

    watched_count = sum(
        1
        for episode_status in anime_status_data.values()
        if isinstance(episode_status, dict) and episode_status.get("watched")
    )
    total_count = max(0, int(total_episodes or 0))
    watched_count = min(watched_count, total_count) if total_count else watched_count
    progress_percent = round((watched_count / total_count) * 100) if total_count else 0

    status_name = (anime_status or "").strip().upper()
    is_all_watched = bool(total_count and watched_count >= total_count)

    if total_count and watched_count == 0:
        watch_status_label = "NOT STARTED"
        watch_status_kind = "not_started"
    elif is_all_watched and status_name == "RELEASING":
        watch_status_label = "UP TO DATE"
        watch_status_kind = "up_to_date"
    elif is_all_watched and status_name == "FINISHED":
        watch_status_label = "COMPLETED"
        watch_status_kind = "completed"
    elif is_all_watched:
        watch_status_label = "COMPLETED"
        watch_status_kind = "completed"
    else:
        watch_status_label = "WATCHING"
        watch_status_kind = "watching"

    return {
        "watched_episodes": watched_count,
        "total_episodes": total_count,
        "watch_progress_percent": progress_percent,
        "watch_progress_label": f"{watched_count}/{total_count}" if total_count else "0/0",
        "watch_status_label": watch_status_label,
        "watch_status_kind": watch_status_kind,
        "all_watched": is_all_watched
    }


def _schedule_metadata_refresh(anime_name):
    """Refresh cached metadata off request threads, with bounded admission and retry history."""
    from anibase.background import start_background_job
    if not anime_name or is_shutdown_requested():
        return False
    now = time.monotonic()
    with _BG_META_LOCK:
        if now - _BG_META_LAST_ATTEMPT.get(anime_name, float("-inf")) < _BG_META_COOLDOWN_SECONDS:
            return False

        def worker():
            try:
                get_cached_anilist_info(anime_name)
            except Exception as err:
                app_log(f"Background metadata refresh failed for {anime_name}: {err}", "DEBUG")

        if not start_background_job("bg-meta-refresh", anime_name, 4, worker):
            return False
        _BG_META_LAST_ATTEMPT.pop(anime_name, None)
        if len(_BG_META_LAST_ATTEMPT) >= 1024:
            _BG_META_LAST_ATTEMPT.pop(next(iter(_BG_META_LAST_ATTEMPT)))
        _BG_META_LAST_ATTEMPT[anime_name] = now
        return True


def get_title_language(title):
    """Return the HTML language tag for a media title (Japanese only when CJK is present)."""
    if re.search(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f]", str(title or "")):
        return "ja"
    return "en"


def get_anime(return_error=False):
    """Mengambil daftar anime dari database SQLite (Instan)."""
    anime_list = []
    status_data = load_watch_status()
    rows = []
    try:
        with db_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT * FROM anime_library ORDER BY name COLLATE NOCASE")
            rows = [dict(row) for row in cursor]
    except Exception as e:
        app_log(f"Database query error: {e}", "ERROR")
        if return_error:
            return anime_list, str(e)
        return anime_list

    async_refresh = (get_cached_anilist_info is _DEFAULT_GET_CACHED_ANILIST_INFO)
    for item in rows:
        if is_configured_movie_folder_name(item["name"]):
            continue

        watch_summary = get_anime_watch_summary(
            item["name"],
            item["episodes"],
            anime_status=item.get("status"),
            status_data=status_data
        )
        metadata = get_cached_metadata_only(item["name"]) or {}
        if (
            (item.get("status") or "").upper() == "RELEASING"
            and not metadata.get("next_airing")
        ):
            if async_refresh:
                _schedule_metadata_refresh(item["name"])
            else:
                metadata = get_cached_anilist_info(item["name"]) or metadata

        anime_list.append({
            "name": item["name"],
            "episodes": item["episodes"],
            "score": item["score"],
            "year": item["year"],
            "season": item["season"],
            "status": item["status"],
            "format": metadata.get("format"),
            "next_airing": metadata.get("next_airing"),
            "title_lang": get_title_language(item["name"]),
            **watch_summary
        })
    if return_error:
        return anime_list, None
    return anime_list


def get_movies():
    movie_path = constants.MOVIE_PATH
    movies = []

    if not movie_path or not os.path.isdir(movie_path):
        return movies

    use_bulk_status = (get_episode_watch_status is _DEFAULT_GET_EPISODE_WATCH_STATUS)
    async_refresh = (get_cached_anilist_info is _DEFAULT_GET_CACHED_ANILIST_INFO)
    movies_status = {}
    if use_bulk_status:
        all_status = load_watch_status()
        raw_movies_status = all_status.get("Movies", {}) if isinstance(all_status, dict) else {}
        if isinstance(raw_movies_status, dict):
            movies_status = raw_movies_status

    for file in os.listdir(movie_path):
        if file.lower().endswith(VIDEO_EXTENSIONS):
            clean_title = clean_movie_title(file)
            if async_refresh:
                movie_info = get_cached_metadata_only(clean_title)
                if not movie_info:
                    _schedule_metadata_refresh(clean_title)
            else:
                movie_info = get_cached_anilist_info(clean_title)
            if use_bulk_status:
                episode_status = movies_status.get(file, {})
                if not isinstance(episode_status, dict):
                    episode_status = {}
            else:
                episode_status = get_episode_watch_status("Movies", file)
            try:
                progress = float(episode_status.get("progress", 0) or 0)
            except (TypeError, ValueError):
                progress = 0.0
            watched = bool(
                episode_status.get("watched")
                or progress >= 90
            )
            watch_progress_percent = 100 if watched else max(0, min(100, round(progress)))
            watch_progress_label = "1/1" if watched else "0/1"
            if watched:
                watch_status_label = "COMPLETED"
                watch_status_kind = "completed"
            elif progress > 0:
                watch_status_label = "WATCHING"
                watch_status_kind = "watching"
            else:
                watch_status_label = "NOT STARTED"
                watch_status_kind = "not_started"

            movies.append({
                "title": clean_title,
                "file": file,
                "poster": internal_url_for("poster", anime_name=clean_title),
                "banner": movie_info.get("banner") if movie_info else None,
                "score": movie_info.get("score") if movie_info else None,
                "year": movie_info.get("year") if movie_info else None,
                "description": sanitize_anilist_description_text(movie_info.get("description")) if movie_info else None,
                "duration": movie_info.get("duration") if movie_info else None,
                "genres": (movie_info.get("genres") or []) if movie_info else [],
                "title_lang": get_title_language(clean_title),
                "watch_progress_percent": watch_progress_percent,
                "watch_progress_label": watch_progress_label,
                "watch_status_label": watch_status_label,
                "watch_status_kind": watch_status_kind
            })

    movies.sort(key=lambda item: item["title"].casefold())
    return movies


def get_watch_status_payload():
    data, error_response = get_json_body()
    if error_response:
        return None, None, None, error_response

    anime_name = data.get("anime_name")
    episode = data.get("episode")

    if not anime_name or not episode:
        return None, None, data, None
    if (
        not isinstance(anime_name, str) or len(anime_name) > 255
        or not isinstance(episode, str) or len(episode) > 4096
        or any(part in ("", ".", "..") for part in episode.replace("\\", "/").split("/"))
    ):
        return None, None, data, json_error("invalid_media", "Invalid media identity.", 400)

    from anibase.web.api._compat import routes_api
    api = routes_api()
    video_path = api.safe_join_media_path(api.find_media_path(anime_name), episode)
    if not video_path or not video_path.lower().endswith(VIDEO_EXTENSIONS) or not os.path.isfile(video_path):
        return None, None, data, json_error("media_not_found", "Media file not found.", 404)
    return anime_name, episode.replace("\\", "/"), data, None


def get_spotlight_results(query="", limit=20):
    """Search anime, movies, and quick navigation actions for Spotlight Command Palette (Ctrl+K)."""
    norm_query = str(query or "").strip().casefold()

    actions = [
        {
            "type": "action",
            "id": "action_home",
            "title": "Home",
            "subtitle": "Go to Home page and continue watching",
            "url": internal_url_for("index"),
            "icon": "home",
            "keywords": ["home", "main", "dashboard", "index", "catalog"]
        },
        {
            "type": "action",
            "id": "action_movies",
            "title": "Movies",
            "subtitle": "Browse anime movie collection",
            "url": internal_url_for("movies"),
            "icon": "film",
            "keywords": ["movies", "movie", "films", "cinema", "theatrical"]
        },
        {
            "type": "action",
            "id": "action_schedule",
            "title": "Airing Schedule",
            "subtitle": "View anime release calendar and upcoming countdowns",
            "url": internal_url_for("schedule"),
            "icon": "calendar",
            "keywords": ["schedule", "airing", "calendar", "releases", "episodes"]
        },
        {
            "type": "action",
            "id": "action_settings",
            "title": "Settings",
            "subtitle": "Configure libraries, MAL connection, shortcuts, and cache",
            "url": internal_url_for("settings_page"),
            "icon": "gear",
            "keywords": ["settings", "preferences", "config", "configuration", "mal", "shortcuts", "options"]
        },
        {
            "type": "action",
            "id": "action_mal_profile",
            "title": "MyAnimeList Profile",
            "subtitle": "View your MAL statistics and watch profile",
            "url": internal_url_for("mal_profile_page"),
            "icon": "user",
            "keywords": ["mal", "profile", "myanimelist", "account", "stats", "statistics", "user"]
        },
        {
            "type": "action",
            "id": "action_refresh_library",
            "title": "Refresh Library Sync",
            "subtitle": "Scan local directories and synchronize newly added anime",
            "url": "#action:refresh_library",
            "icon": "refresh",
            "keywords": ["refresh", "sync", "rescan", "scan", "update", "library"]
        },
    ]

    matched_actions = []
    for action in actions:
        if not norm_query:
            matched_actions.append(action)
        else:
            words = [action["title"].casefold(), action["subtitle"].casefold()] + action["keywords"]
            if any(norm_query in w for w in words):
                matched_actions.append(action)

    all_anime = get_anime()
    matched_anime = []

    fts_rank_map = {}
    if norm_query:
        fts_matches = search_anime_fts(norm_query, limit=limit * 3)
        for m in fts_matches:
            if m.get("name"):
                fts_rank_map[m["name"]] = m.get("rank")

    for item in all_anime:
        name = item["name"]
        metadata = get_cached_metadata_only(name) or {}
        display_title = metadata.get("title") or name
        score = item.get("score")
        genres = metadata.get("genres") or []
        if isinstance(genres, str):
            try:
                genres = json.loads(genres)
            except Exception:
                genres = [g.strip() for g in genres.split(",") if g.strip()]

        poster_url = internal_url_for("poster", anime_name=name)
        detail_url = internal_url_for("anime_detail", anime_name=name)

        if not norm_query:
            # Query kosong: prioritaskan anime yang sedang ditonton
            relevance = 10 if item.get("watch_status_kind") == "watching" else 5
            matched_anime.append({
                "type": "anime",
                "name": name,
                "title": display_title,
                "folder_name": name,
                "url": detail_url,
                "poster": poster_url,
                "year": item.get("year"),
                "score": f"{score:.1f}" if score else None,
                "episodes": item.get("episodes"),
                "genres": genres[:3],
                "watch_status_label": item.get("watch_status_label"),
                "watch_status_kind": item.get("watch_status_kind"),
                "watch_progress_label": item.get("watch_progress_label"),
                "relevance": relevance
            })
        else:
            searchable_text = f"{name} {display_title} {' '.join(genres)}".casefold()
            synonyms = metadata.get("synonyms") or []
            if isinstance(synonyms, list):
                searchable_text += " " + " ".join(str(s).casefold() for s in synonyms)

            is_fts_match = name in fts_rank_map
            is_substring_match = norm_query in searchable_text

            if is_substring_match or is_fts_match:
                relevance = 0
                if name.casefold().startswith(norm_query) or display_title.casefold().startswith(norm_query):
                    relevance += 100
                elif norm_query in display_title.casefold() or norm_query in name.casefold():
                    relevance += 50
                if any(norm_query in g.casefold() for g in genres):
                    relevance += 20
                if item.get("watch_status_kind") == "watching":
                    relevance += 10

                if is_fts_match:
                    fts_rank = fts_rank_map.get(name)
                    relevance += 25
                    if fts_rank is not None and fts_rank < -1.0:
                        relevance += 15

                matched_anime.append({
                    "type": "anime",
                    "name": name,
                    "title": display_title,
                    "folder_name": name,
                    "url": detail_url,
                    "poster": poster_url,
                    "year": item.get("year"),
                    "score": f"{score:.1f}" if score else None,
                    "episodes": item.get("episodes"),
                    "genres": genres[:3],
                    "watch_status_label": item.get("watch_status_label"),
                    "watch_status_kind": item.get("watch_status_kind"),
                    "watch_progress_label": item.get("watch_progress_label"),
                    "relevance": relevance
                })

    matched_anime.sort(key=lambda x: x["relevance"], reverse=True)

    all_movies = get_movies()
    matched_movies = []
    for m in all_movies:
        m_title = m.get("title", "")
        m_genres = m.get("genres") or []
        m_file = m.get("file", "")
        player_url = internal_url_for("player", anime_name="Movies", episode=m_file) if m_file else internal_url_for("movies")
        if not norm_query:
            matched_movies.append({
                "type": "movie",
                "title": m_title,
                "file": m_file,
                "url": player_url,
                "detail_url": internal_url_for("movies"),
                "poster": m.get("poster"),
                "year": m.get("year"),
                "score": f"{m['score']:.1f}" if m.get("score") else None,
                "genres": m_genres[:3],
                "watch_status_label": m.get("watch_status_label"),
                "watch_status_kind": m.get("watch_status_kind"),
                "relevance": 5
            })
        else:
            m_text = f"{m_title} {m_file} {' '.join(m_genres)}".casefold()
            if norm_query in m_text:
                relevance = 50 if m_title.casefold().startswith(norm_query) else 25
                matched_movies.append({
                    "type": "movie",
                    "title": m_title,
                    "file": m_file,
                    "url": player_url,
                    "detail_url": internal_url_for("movies"),
                    "poster": m.get("poster"),
                    "year": m.get("year"),
                    "score": f"{m['score']:.1f}" if m.get("score") else None,
                    "genres": m_genres[:3],
                    "watch_status_label": m.get("watch_status_label"),
                    "watch_status_kind": m.get("watch_status_kind"),
                    "relevance": relevance
                })

    matched_movies.sort(key=lambda x: x["relevance"], reverse=True)

    return {
        "ok": True,
        "query": query,
        "results": {
            "anime": matched_anime[:limit],
            "movies": matched_movies[:5],
            "actions": matched_actions[:6]
        },
        "total": len(matched_anime[:limit]) + len(matched_movies[:5]) + len(matched_actions[:6])
    }


COMPRESSIBLE_MIMETYPES = (
    "text/html",
    "text/css",
    "text/plain",
    "text/xml",
    "application/javascript",
    "application/x-javascript",
    "application/json",
    "application/xml",
    "application/xhtml+xml",
    "image/svg+xml",
)


def apply_security_headers(response):
    """Apply baseline HTTP security headers across all responses."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https: http:; "
        "media-src 'self' blob: data:; "
        "connect-src 'self' https: http:; "
        "font-src 'self' data:; "
        "frame-src 'self' https://www.youtube.com https://www.youtube-nocookie.com; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'self'"
    )
    return response


def apply_cache_headers(response):
    """Apply optimized Cache-Control headers for static assets and media."""
    if response.status_code < 200 or response.status_code >= 300:
        return response

    path = request.path
    if response.headers.get("X-AniBase-Placeholder") == "1":
        response.headers.pop("X-AniBase-Placeholder", None)
        response.headers["Cache-Control"] = "no-store"
        return response

    if path.startswith("/static/"):
        if "v" in request.args:
            response.headers["Cache-Control"] = "public, max-age=2592000, immutable"
        else:
            response.headers["Cache-Control"] = "public, max-age=86400"
    elif path.startswith(("/poster/", "/banner/", "/thumbnail/", "/hero-frame/", "/character_img/", "/image-proxy", "/seek-preview/")):
        response.headers["Cache-Control"] = "public, max-age=86400, stale-while-revalidate=604800"
    elif (response.mimetype or "").lower() == "text/html" or path.startswith(("/api/mal/", "/settings")):
        response.headers.setdefault("Cache-Control", "no-store")

    return response


def compress_response(response):
    """Compress compressible HTTP responses using gzip when supported by client."""
    accept_encoding = request.headers.get("Accept-Encoding", "").lower()
    if "gzip" not in accept_encoding:
        return response

    if (
        response.status_code < 200
        or response.status_code >= 300
        or "Content-Encoding" in response.headers
    ):
        return response

    mimetype = (response.mimetype or "").lower()
    if not (
        mimetype.startswith("text/")
        or mimetype in COMPRESSIBLE_MIMETYPES
    ):
        return response

    # Don't buffer huge files (safety limit: 10MB)
    if response.content_length and response.content_length > 10 * 1024 * 1024:
        return response

    if getattr(response, "direct_passthrough", False):
        response.direct_passthrough = False

    try:
        data = response.get_data()
    except Exception:
        return response

    if len(data) < 500:
        return response

    compressed_data = gzip.compress(data, compresslevel=6)
    if len(compressed_data) >= len(data):
        return response

    response.set_data(compressed_data)
    response.headers["Content-Encoding"] = "gzip"
    response.headers["Content-Length"] = len(compressed_data)

    if "Accept-Ranges" in response.headers:
        del response.headers["Accept-Ranges"]

    vary = response.headers.get("Vary")
    if vary:
        if "Accept-Encoding" not in vary:
            response.headers["Vary"] = f"{vary}, Accept-Encoding"
    else:
        response.headers["Vary"] = "Accept-Encoding"

    return response

