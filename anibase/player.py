# anibase/player.py
"""Manajemen eksternal player (VLC dsb) dan diagnostik path eksekutabel."""

import os
import shutil
import threading
import time
from anibase.utils import is_shutdown_requested, normalize_library_path, wait_for_shutdown
from anibase.ffmpeg import make_dependency_result


def diagnose_vlc_path(vlc_path):
    path = normalize_library_path(vlc_path)
    if not path:
        return make_dependency_result(
            False,
            "",
            "",
            "not_configured",
            "Media Player path is not configured."
        )

    if os.path.isdir(path):
        return make_dependency_result(
            False,
            path,
            "",
            "path_invalid",
            "Media Player path points to a folder, not an executable file."
        )

    if not os.path.exists(path):
        return make_dependency_result(
            False,
            path,
            "",
            "path_invalid",
            "Media Player executable was not found."
        )

    if not os.path.isfile(path):
        return make_dependency_result(
            False,
            path,
            "",
            "path_invalid",
            "Media Player path is not a regular file."
        )

    ext = os.path.splitext(path)[1].lower()
    if ext in {".bat", ".cmd", ".ps1", ".vbs", ".js", ".jse", ".wsf", ".wsh", ".hta"}:
        return make_dependency_result(
            False,
            path,
            "",
            "path_invalid",
            "Script files (.bat, .cmd, etc.) are not allowed as a Media Player executable."
        )

    if os.name == "nt" and ext != ".exe":
        return make_dependency_result(
            False,
            path,
            "",
            "path_invalid",
            "Media Player path should point to a Windows executable (.exe)."
        )

    if os.name != "nt" and not os.access(path, os.X_OK):
        return make_dependency_result(
            False, path, "", "path_invalid", "The Media Player file is not executable."
        )

    return make_dependency_result(
        True,
        path,
        "",
        "available",
        "Media Player executable path is valid."
    )


def detect_installed_media_players():
    """Memindai lokasi instalasi standar media player di Windows/Linux/macOS untuk deteksi otomatis."""
    detected = []

    # --- Common Linux binary paths for VLC and MPV ---
    _app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _bundled_vlc = [
        os.path.join(_app_root, "tools", "vlc.exe" if os.name == "nt" else "vlc"),
    ]
    _vlc_linux = [
        "/usr/bin/vlc",
        "/usr/local/bin/vlc",
        "/snap/bin/vlc",
        "/var/lib/flatpak/exports/bin/org.videolan.VLC",
        os.path.join(os.path.expanduser("~"), ".local", "share", "flatpak", "exports", "bin", "org.videolan.VLC"),
    ]
    _mpv_linux = [
        "/usr/bin/mpv",
        "/usr/local/bin/mpv",
        "/snap/bin/mpv",
        "/var/lib/flatpak/exports/bin/io.mpv.Mpv",
        os.path.join(os.path.expanduser("~"), ".local", "share", "flatpak", "exports", "bin", "io.mpv.Mpv"),
    ]

    candidates = [
        ("AniBase Built-in Player (VLC Compatible)", _bundled_vlc),
        ("VLC Media Player", [
            # Windows
            os.path.expandvars(r"%ProgramFiles%\VideoLAN\VLC\vlc.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\VideoLAN\VLC\vlc.exe"),
            os.path.expandvars(r"%LocalAppData%\Programs\VideoLAN\VLC\vlc.exe"),
            # macOS
            "/Applications/VLC.app/Contents/MacOS/VLC",
        ] + _vlc_linux),
        ("MPV Player", [
            # Windows
            os.path.expandvars(r"%ProgramFiles%\mpv\mpv.exe"),
            os.path.expandvars(r"%LocalAppData%\Programs\mpv\mpv.exe"),
            r"C:\tools\mpv\mpv.exe",
            r"C:\mpv\mpv.exe",
            # macOS
            "/usr/local/bin/mpv",
            "/opt/homebrew/bin/mpv",
            "/Applications/mpv.app/Contents/MacOS/mpv",
        ] + _mpv_linux),
        ("MPC-HC / MPC-BE", [
            os.path.expandvars(r"%ProgramFiles%\MPC-HC\mpc-hc64.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\MPC-HC\mpc-hc.exe"),
            os.path.expandvars(r"%ProgramFiles%\MPC-BE x64\mpc-be64.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\MPC-BE\mpc-be.exe"),
        ]),
        ("PotPlayer", [
            os.path.expandvars(r"%ProgramFiles%\DAUM\PotPlayer\PotPlayer64.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\DAUM\PotPlayer\PotPlayer.exe"),
        ]),
        ("Celluloid (GNOME MPV)", [
            "/usr/bin/celluloid",
            "/usr/local/bin/celluloid",
            "/snap/bin/celluloid",
            "/var/lib/flatpak/exports/bin/io.github.celluloid_player.Celluloid",
            os.path.join(os.path.expanduser("~"), ".local", "share", "flatpak", "exports", "bin", "io.github.celluloid_player.Celluloid"),
        ]),
        ("Haruna (KDE)", [
            "/usr/bin/haruna",
            "/usr/local/bin/haruna",
        ]),
        ("SMPlayer", [
            "/usr/bin/smplayer",
            "/usr/local/bin/smplayer",
            os.path.expandvars(r"%ProgramFiles%\SMPlayer\smplayer.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\SMPlayer\smplayer.exe"),
        ]),
    ]

    # Also try PATH lookup for the main players on Linux/macOS
    if os.name != "nt":
        for player_name, cmd in [("VLC Media Player", "vlc"), ("MPV Player", "mpv"), ("Celluloid (GNOME MPV)", "celluloid")]:
            which_path = shutil.which(cmd)
            if which_path:
                # Prepend to the right candidate list
                for name, paths in candidates:
                    if name == player_name and which_path not in paths:
                        paths.insert(0, which_path)

    seen = set()
    for name, paths in candidates:
        for p in paths:
            diagnostic = diagnose_vlc_path(p)
            if not diagnostic["available"]:
                continue
            path = diagnostic["path"]
            key = os.path.normcase(os.path.realpath(path))
            if key in seen:
                continue
            seen.add(key)
            detected.append({"name": name, "path": path, "exists": True})
            break

    return detected

_PLAYER_LOCK = threading.Lock()
_PLAYERS = {}
_PLAYER_MONITOR = None
_MAX_PLAYERS = 32


class PlayerMonitorBusy(RuntimeError):
    pass


def launch_tracked_player(executable, media_path, owner, *, on_started=None):
    """Start a player with capacity reserved before launching it."""
    from anibase.utils import popen_gui_subprocess
    global _PLAYER_MONITOR
    with _PLAYER_LOCK:
        if is_shutdown_requested() or len(_PLAYERS) >= _MAX_PLAYERS:
            raise PlayerMonitorBusy
        # Validate again at launch, using the same rules as Settings detection.
        diagnostics = diagnose_vlc_path(executable)
        if not diagnostics["available"]:
            raise PermissionError(diagnostics["message"])
        if _PLAYER_MONITOR is None:
            _PLAYER_MONITOR = threading.Thread(target=_monitor_players, daemon=True, name="external-player-monitor")
            try:
                _PLAYER_MONITOR.start()
            except RuntimeError as error:
                _PLAYER_MONITOR = None
                raise PlayerMonitorBusy from error
        process = popen_gui_subprocess([diagnostics["path"], media_path])
        _PLAYERS[owner] = (process, time.monotonic())
        if on_started is not None:
            try:
                on_started()
            except Exception as error:
                from anibase.logging import debug_log
                debug_log(f"External player presence failed: {error}")


def _monitor_players():
    from anibase.integrations.discord import external_player_finished
    global _PLAYER_MONITOR
    current = threading.current_thread()
    try:
        while not is_shutdown_requested():
            with _PLAYER_LOCK:
                if not _PLAYERS:
                    _PLAYER_MONITOR = None
                    return
                done = []
                for owner, (process, started) in tuple(_PLAYERS.items()):
                    if process.poll() is not None:
                        _PLAYERS.pop(owner)
                        done.append((owner, started))
            for owner, started in done:
                external_player_finished(owner, started)
            if wait_for_shutdown(0.25):
                return
    finally:
        with _PLAYER_LOCK:
            if _PLAYER_MONITOR is current:
                _PLAYER_MONITOR = None
                _PLAYERS.clear()


def player_monitor_for_shutdown():
    with _PLAYER_LOCK:
        return _PLAYER_MONITOR
