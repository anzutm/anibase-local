import atexit
import ctypes
from ctypes import wintypes
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

if os.name != "nt":
    if getattr(sys, "frozen", False):
        lp_orig = os.environ.get("LD_LIBRARY_PATH_ORIG")
        if lp_orig is not None:
            if lp_orig:
                os.environ["LD_LIBRARY_PATH"] = lp_orig
            else:
                os.environ.pop("LD_LIBRARY_PATH", None)
        elif "LD_LIBRARY_PATH" in os.environ:
            cleaned = [p for p in os.environ["LD_LIBRARY_PATH"].split(":") if p and "_internal" not in p]
            if cleaned:
                os.environ["LD_LIBRARY_PATH"] = ":".join(cleaned)
            else:
                os.environ.pop("LD_LIBRARY_PATH", None)

    os.environ.setdefault("GTK_CSD", "1")
    os.environ.setdefault("__NV_DISABLE_EXPLICIT_SYNC", "1")
    os.environ.setdefault("GDK_BACKEND", "wayland,x11")
    if not os.environ.get("QT_QPA_PLATFORM"):
        os.environ.setdefault("QT_QPA_PLATFORM", "wayland;xcb")


APP_PORT = 5000
APP_URL = f"http://127.0.0.1:{APP_PORT}/"
INSTANCE_MUTEX_NAME = "Local\\AniBaseSingleInstance"
ERROR_ALREADY_EXISTS = 183
WAIT_ABANDONED = 0x00000080
WAIT_OBJECT_0 = 0x00000000
INFINITE = 0xFFFFFFFF
SHUTDOWN_JOIN_TIMEOUT_SECONDS = 5

INSTANCE_MUTEX_HANDLE = None
INSTANCE_LOCK_FILE = None

app = None
app_log = None
RESOURCE_DIR = None
load_settings = None
log_startup_summary = None
sync_all_library = None
start_scanner = None
periodic_sync_task = None
start_auto_import_worker = None
request_shutdown = None
stop_library_observer = None
join_background_workers = None

flask_server = None
flask_thread = None
scanner_thread = None
sync_thread = None
tray_proc = None


def get_fallback_log_file():
    if os.name != "nt":
        data_home = os.environ.get("XDG_DATA_HOME", "").strip()
        if not data_home:
            data_home = os.path.join(os.path.expanduser("~"), ".local", "share")
        log_dir = os.path.join(data_home, "AniBase", "logs")
        os.makedirs(log_dir, exist_ok=True)
        return os.path.join(log_dir, "anibase.log")

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if not local_app_data:
        local_app_data = os.path.join(os.path.expanduser("~"), "AppData", "Local")
    log_dir = os.path.join(local_app_data, "AniBase", "logs")
    os.makedirs(log_dir, exist_ok=True)
    return os.path.join(log_dir, "anibase.log")


def fallback_log(message):
    try:
        with open(get_fallback_log_file(), "a", encoding="utf-8") as handle:
            handle.write(f"{message}\n")
    except OSError:
        pass


def release_instance_mutex():
    global INSTANCE_MUTEX_HANDLE, INSTANCE_LOCK_FILE
    if INSTANCE_LOCK_FILE is not None:
        try:
            import fcntl
            fcntl.flock(INSTANCE_LOCK_FILE, fcntl.LOCK_UN)
            INSTANCE_LOCK_FILE.close()
        finally:
            INSTANCE_LOCK_FILE = None
    if not INSTANCE_MUTEX_HANDLE:
        return

    handle = INSTANCE_MUTEX_HANDLE
    INSTANCE_MUTEX_HANDLE = None
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.ReleaseMutex.argtypes = [ctypes.c_void_p]
        kernel32.ReleaseMutex.restype = ctypes.c_int
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_int
        try:
            kernel32.ReleaseMutex(handle)
        except Exception:
            pass
        try:
            kernel32.CloseHandle(handle)
        except Exception:
            pass
    except Exception:
        pass


def _get_local_action_headers():
    headers = {"Content-Type": "application/json"}
    try:
        from anibase.settings import get_action_token
        token = get_action_token()
        if token:
            headers["X-AniBase-Action-Token"] = token
            headers["X-Action-Token"] = token
    except Exception:
        pass
    return headers


def notify_running_instance_to_activate():
    try:
        import json
        import urllib.request
        req = urllib.request.Request(
            f"http://127.0.0.1:{APP_PORT}/api/desktop/activate",
            data=b"{}",
            headers=_get_local_action_headers(),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            if resp.status == 200:
                raw = resp.read().decode("utf-8", errors="ignore")
                try:
                    payload = json.loads(raw) if raw else {}
                except Exception:
                    payload = {}
                if isinstance(payload, dict) and "restored" in payload:
                    return bool(payload.get("restored"))
                return True
    except Exception:
        pass
    return False


def acquire_single_instance_guard():
    global INSTANCE_MUTEX_HANDLE, INSTANCE_LOCK_FILE

    if os.name != "nt":
        import fcntl
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "").strip()
        lock_path = Path(runtime_dir or Path.home() / ".cache") / "anibase.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        INSTANCE_LOCK_FILE = lock_path.open("a+")
        try:
            fcntl.flock(INSTANCE_LOCK_FILE, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            INSTANCE_LOCK_FILE.close()
            INSTANCE_LOCK_FILE = None
            if not notify_running_instance_to_activate():
                launch_app_window(APP_URL)
            return False
        atexit.register(release_instance_mutex)
        return True

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_bool,
        ctypes.c_wchar_p,
    ]
    kernel32.WaitForSingleObject.restype = ctypes.c_uint32
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]

    handle = kernel32.CreateMutexW(None, False, INSTANCE_MUTEX_NAME)
    error_code = ctypes.get_last_error() or kernel32.GetLastError()
    if not handle:
        fallback_log(f"Single-instance mutex could not be created. error={error_code}")
        return False

    if error_code == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        if not notify_running_instance_to_activate():
            webbrowser.open(APP_URL)
        return False

    wait_result = kernel32.WaitForSingleObject(handle, INFINITE)
    if wait_result not in {WAIT_OBJECT_0, WAIT_ABANDONED}:
        kernel32.CloseHandle(handle)
        fallback_log(f"Single-instance mutex could not be acquired. result={wait_result}")
        return False

    INSTANCE_MUTEX_HANDLE = handle
    atexit.register(release_instance_mutex)
    return True


def load_application_components():
    global app, app_log, RESOURCE_DIR, load_settings, log_startup_summary
    global sync_all_library, start_scanner, periodic_sync_task, start_auto_import_worker
    global request_shutdown, stop_library_observer, join_background_workers

    from main import (
        app as flask_app,
        initialize_runtime,
        app_log as main_app_log,
        RESOURCE_DIR as main_resource_dir,
        load_settings as main_load_settings,
        log_startup_summary as main_log_startup_summary,
        sync_all_library as main_sync_all_library,
        start_scanner as main_start_scanner,
        periodic_sync_task as main_periodic_sync_task,
        start_auto_import_worker as main_start_auto_import_worker,
        request_shutdown as main_request_shutdown,
        stop_library_observer as main_stop_library_observer,
        join_background_workers as main_join_background_workers,
    )

    initialize_runtime()
    app = flask_app
    app_log = main_app_log
    RESOURCE_DIR = main_resource_dir
    load_settings = main_load_settings
    log_startup_summary = main_log_startup_summary
    sync_all_library = main_sync_all_library
    start_scanner = main_start_scanner
    periodic_sync_task = main_periodic_sync_task
    start_auto_import_worker = main_start_auto_import_worker
    request_shutdown = main_request_shutdown
    stop_library_observer = main_stop_library_observer
    join_background_workers = main_join_background_workers


def load_tray_helper_components():
    """Lightweight component loader for --tray-helper without importing Flask or main.py."""
    global app_log, RESOURCE_DIR, load_settings

    from anibase.logging import app_log as _app_log
    from anibase.settings import load_settings as _load_settings
    from anibase.utils import get_resource_dir

    app_log = _app_log
    RESOURCE_DIR = get_resource_dir()
    load_settings = _load_settings


def get_bind_host():
    try:
        if callable(load_settings) and load_settings().get("lan_access_enabled"):
            return "0.0.0.0"
    except Exception:
        pass
    return "127.0.0.1"


flask_ready_event = threading.Event()
flask_startup_error = None


def request_tray_shutdown():
    """Signal the tray runtime to exit gracefully without hard TerminateProcess on Windows."""
    try:
        _sigterm_event.set()
    except Exception:
        pass


def run_flask():
    global flask_server, flask_startup_error
    from werkzeug.serving import make_server

    flask_startup_error = None
    try:
        flask_server = make_server(
            host=get_bind_host(),
            port=APP_PORT,
            app=app,
            threaded=True,
        )
        flask_ready_event.set()
        flask_server.serve_forever()
    except (Exception, SystemExit) as error:
        flask_startup_error = (
            f"Could not bind the local server on port {APP_PORT}. Check whether another program is using it."
            if isinstance(error, SystemExit)
            else str(error) or type(error).__name__
        )
        flask_ready_event.set()
        if callable(app_log):
            app_log(f"Flask server failed on port {APP_PORT}: {error}", "ERROR")
        fallback_log(f"Flask server failed on port {APP_PORT}: {error}")


def shutdown_flask_server():
    global flask_server
    server = flask_server
    if server is None:
        return

    try:
        server.shutdown()
    except Exception as error:
        app_log(f"Flask server shutdown failed: {error}", "ERROR")
    finally:
        try:
            server.server_close()
        except Exception:
            pass
        flask_server = None


def start_background_services():
    global flask_thread, scanner_thread, sync_thread, flask_startup_error

    flask_startup_error = None
    flask_ready_event.clear()
    flask_thread = threading.Thread(
        target=run_flask,
        name="tray-server",
        daemon=True,
    )
    flask_thread.start()
    if not flask_ready_event.wait(timeout=3.0):
        flask_startup_error = f"The local server did not start on port {APP_PORT} within 3 seconds."
    if flask_startup_error:
        show_startup_message(flask_startup_error, error=True)
        return False

    scanner_thread = threading.Thread(
        target=start_scanner,
        name="library-watchdog",
        daemon=True,
    )
    scanner_thread.start()

    sync_thread = threading.Thread(
        target=periodic_sync_task,
        name="periodic-sync",
        daemon=True,
    )
    sync_thread.start()
    start_auto_import_worker()
    log_startup_summary(
        mode="tray",
        host=get_bind_host(),
        port=APP_PORT,
        scanner_enabled=True,
        periodic_sync_enabled=True,
        auto_import_worker_enabled=True,
    )
    return True


def show_startup_message(message, *, error=False):
    fallback_log(message)
    if os.name == "nt":
        ctypes.windll.user32.MessageBoxW(None, message, "AniBase", 0x10 if error else 0x30)
    elif sys.stderr is not None:
        print(message, file=sys.stderr)


def verify_windows_webview_renderer(gui_engine):
    from webview.guilib import initialize

    if initialize(gui_engine).renderer == "mshtml":
        raise RuntimeError("Microsoft Edge WebView2 Runtime is required for the desktop window.")


def get_icon_path():
    for candidate in ("favicon.ico", "img/arcana.jpg"):
        candidate_path = os.path.join(RESOURCE_DIR, "static", candidate)
        if os.path.exists(candidate_path):
            return candidate_path
    return os.path.join(RESOURCE_DIR, "static", "favicon.ico")


def find_chromium_browser():
    """Mencari executable browser berbasis Chromium di sistem untuk mode standalone app window."""
    if os.name != "nt":
        candidates = [
            "google-chrome-stable",
            "google-chrome",
            "chromium",
            "chromium-browser",
            "brave-browser",
            "brave",
            "microsoft-edge-stable",
            "microsoft-edge",
            "vivaldi",
            "opera",
        ]
        for name in candidates:
            path = shutil.which(name)
            if path:
                return path

        # Check standard flatpak & snap paths
        home = os.path.expanduser("~")
        flatpak_snap_paths = [
            "/var/lib/flatpak/exports/bin/com.google.Chrome",
            "/var/lib/flatpak/exports/bin/org.chromium.Chromium",
            "/var/lib/flatpak/exports/bin/com.brave.Browser",
            "/var/lib/flatpak/exports/bin/com.microsoft.Edge",
            os.path.join(home, ".local", "share", "flatpak", "exports", "bin", "com.google.Chrome"),
            os.path.join(home, ".local", "share", "flatpak", "exports", "bin", "org.chromium.Chromium"),
            os.path.join(home, ".local", "share", "flatpak", "exports", "bin", "com.brave.Browser"),
            "/snap/bin/chromium",
            "/snap/bin/brave",
        ]
        for fp in flatpak_snap_paths:
            if os.path.isfile(fp):
                return fp
        return None

    # 1. Cek Windows Registry App Paths (mendukung instalasi custom drive/folder)
    try:
        import winreg

        for exe_name in ("chrome.exe", "brave.exe", "msedge.exe", "opera.exe", "vivaldi.exe"):
            for root_key in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(
                        root_key,
                        rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_name}",
                    ) as key:
                        app_path, _ = winreg.QueryValueEx(key, "")
                        if app_path and os.path.isfile(app_path):
                            return app_path
                except OSError:
                    pass
    except Exception:
        pass

    # 2. Cek lokasi standar instalasi
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Opera\launcher.exe"),
        r"C:\Program Files\Opera GX\launcher.exe",
        r"C:\Program Files\Vivaldi\Application\vivaldi.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Vivaldi\Application\vivaldi.exe"),
    ]
    for exe in candidates:
        if os.path.isfile(exe):
            return exe
    return None


def _get_chromium_app_profile_dir():
    """Return an isolated profile directory for AniBase Chromium --app windows."""
    base_dir = None
    try:
        from anibase.utils import get_user_data_dir
        base_dir = get_user_data_dir()
    except Exception:
        base_dir = None
    if not base_dir:
        if os.name == "nt":
            base_dir = os.path.join(
                os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local"),
                "AniBase",
            )
        else:
            xdg_data = os.environ.get("XDG_DATA_HOME", "").strip() or os.path.join(
                os.path.expanduser("~"), ".local", "share"
            )
            base_dir = os.path.join(xdg_data, "AniBase")
    profile_dir = os.path.join(base_dir, "chromium-app")
    try:
        os.makedirs(profile_dir, exist_ok=True)
    except OSError as err:
        fallback_log(f"Could not create Chromium app profile dir {profile_dir}: {err}")
    return profile_dir


def _get_chromium_app_window_size():
    """Return saved desktop window width/height clamped to safe bounds."""
    win_w, win_h = 1280, 800
    try:
        if callable(load_settings):
            saved = load_settings().get("desktop_window")
            if isinstance(saved, dict):
                w = int(saved.get("width", win_w))
                h = int(saved.get("height", win_h))
                win_w = max(960, min(3840, w))
                win_h = max(600, min(2160, h))
    except Exception as err:
        fallback_log(f"Could not read saved Chromium app window size: {err}")
    return win_w, win_h


def launch_app_window(url):
    """Open URL in a standalone Chromium --app window with an isolated AniBase profile."""
    browser_exe = find_chromium_browser()
    if browser_exe:
        try:
            profile_dir = _get_chromium_app_profile_dir()
            win_w, win_h = _get_chromium_app_window_size()
            cmd = [
                browser_exe,
                f"--app={url}",
                f"--user-data-dir={profile_dir}",
                f"--window-size={win_w},{win_h}",
                "--no-first-run",
                "--no-default-browser-check",
            ]
            if os.name != "nt":
                cmd.append("--class=anibase")
            subprocess.Popen(cmd)
            return True
        except Exception as err:
            fallback_log(f"Failed to launch browser app window: {err}")
    webbrowser.open(url)
    return False


def open_dashboard():
    try:
        from anibase.desktop.shell import restore_desktop_window
        if not restore_desktop_window():
            launch_app_window(APP_URL)
    except Exception:
        launch_app_window(APP_URL)


_shutdown_lock = threading.Lock()
_shutdown_completed = False
_sigterm_event = threading.Event()
_active_qt_app = None


def _terminate_tray_helper():
    global tray_proc
    proc = tray_proc
    if not proc or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=1)
        except Exception:
            pass
    except Exception:
        pass


def perform_graceful_shutdown():
    global tray_proc, _shutdown_completed
    with _shutdown_lock:
        if _shutdown_completed:
            return
        app_log("Tray exit requested.")
        _terminate_tray_helper()
        try:
            from anibase.desktop.shell import close_desktop_window_permanent
            close_desktop_window_permanent()
        except Exception:
            pass
        request_shutdown()
        stop_library_observer(timeout=SHUTDOWN_JOIN_TIMEOUT_SECONDS)
        shutdown_flask_server()
        join_background_workers(
            {
                "tray-server": flask_thread,
                "library-watchdog": scanner_thread,
                "periodic-sync": sync_thread,
            },
            timeout=SHUTDOWN_JOIN_TIMEOUT_SECONDS,
        )
        _shutdown_completed = True


def run_qt_tray(helper_mode=False):
    from PySide6.QtCore import QObject, QPoint, Qt, QThread, QTimer, Signal
    from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QPixmap
    from PySide6.QtWidgets import (
        QApplication,
        QFrame,
        QGraphicsDropShadowEffect,
        QHBoxLayout,
        QLabel,
        QMenu,
        QPushButton,
        QSystemTrayIcon,
        QVBoxLayout,
        QWidget,
    )

    class RefreshWorker(QObject):
        finished = Signal(str)

        def run(self):
            if helper_mode:
                import urllib.error
                import urllib.request
                try:
                    req = urllib.request.Request(
                        f"{APP_URL}api/library/refresh",
                        data=b"{}",
                        headers=_get_local_action_headers(),
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=5.0) as resp:
                        if resp.status == 200:
                            self.finished.emit("Completed")
                        elif resp.status == 409:
                            self.finished.emit("Sync already running.")
                        else:
                            self.finished.emit("Refresh failed.")
                except urllib.error.HTTPError as err:
                    if err.code == 409:
                        self.finished.emit("Sync already running.")
                    else:
                        self.finished.emit("Refresh failed.")
                except Exception:
                    self.finished.emit("Refresh failed.")
                return

            try:
                result = sync_all_library("Tray manual library sync")
                if isinstance(result, dict) and result.get("skipped"):
                    self.finished.emit("Sync already running.")
                    return
                self.finished.emit("Completed")
            except Exception as error:
                app_log(f"Tray refresh failed: {error}", "ERROR")
                self.finished.emit("Refresh failed.")

    class TrayPopup(QFrame):
        open_requested = Signal()
        refresh_requested = Signal()
        exit_requested = Signal()

        def __init__(self, icon_path):
            super().__init__(None)
            self.setWindowFlags(
                Qt.FramelessWindowHint
                | Qt.Tool
                | Qt.WindowStaysOnTopHint
            )
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setObjectName("TrayPopup")

            self.shell = QFrame(self)
            self.shell.setObjectName("PopupShell")
            shadow = QGraphicsDropShadowEffect(self.shell)
            shadow.setBlurRadius(28)
            shadow.setOffset(0, 10)
            shadow.setColor(QColor(0, 0, 0, 170))
            self.shell.setGraphicsEffect(shadow)

            root = QVBoxLayout(self)
            root.setContentsMargins(18, 18, 18, 18)
            root.addWidget(self.shell)

            layout = QVBoxLayout(self.shell)
            layout.setContentsMargins(18, 18, 18, 18)
            layout.setSpacing(12)

            header = QHBoxLayout()
            header.setSpacing(12)
            logo = QLabel()
            pixmap = QIcon(icon_path).pixmap(48, 48)
            if pixmap.isNull():
                pixmap = QPixmap(icon_path)
            logo.setPixmap(pixmap.scaled(42, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            logo.setFixedSize(42, 42)
            header.addWidget(logo)

            title_box = QVBoxLayout()
            title_box.setSpacing(2)
            title_row = QHBoxLayout()
            title_row.setSpacing(6)
            title = QLabel("AniBase")
            title.setObjectName("Title")
            from anibase.constants import APP_VERSION
            version_badge = QLabel(f"v{APP_VERSION}")
            version_badge.setObjectName("VersionBadge")
            title_row.addWidget(title)
            title_row.addWidget(version_badge)
            title_row.addStretch()
            title_box.addLayout(title_row)
            self.server_status = QLabel("Server Running")
            self.server_status.setObjectName("Running")
            title_box.addWidget(self.server_status)
            header.addLayout(title_box, 1)
            layout.addLayout(header)

            self.url_label = QLabel("127.0.0.1:5000")
            self.url_label.setObjectName("Muted")
            layout.addWidget(self.url_label)

            self.lan_status = QLabel("LAN Disabled")
            self.lan_status.setObjectName("StatusPill")
            layout.addWidget(self.lan_status)

            self.refresh_status = QLabel("")
            self.refresh_status.setObjectName("Muted")
            self.refresh_status.setMinimumHeight(18)
            layout.addWidget(self.refresh_status)

            self.open_button = QPushButton("Open Dashboard")
            self.refresh_button = QPushButton("Refresh Library")
            self.exit_button = QPushButton("Exit")
            self.exit_button.setObjectName("ExitButton")
            layout.addWidget(self.open_button)
            layout.addWidget(self.refresh_button)
            layout.addWidget(self.exit_button)

            self.open_button.clicked.connect(self.open_requested)
            self.refresh_button.clicked.connect(self.refresh_requested)
            self.exit_button.clicked.connect(self.exit_requested)

            self.setStyleSheet("""
                QFrame#PopupShell {
                    background: #141414;
                    border: 1px solid rgba(255, 255, 255, 0.10);
                    border-radius: 16px;
                }
                QLabel {
                    color: #eef3ff;
                    font-family: "Segoe UI";
                    font-size: 12px;
                }
                QLabel#Title {
                    font-size: 16px;
                    font-weight: 700;
                }
                QLabel#VersionBadge {
                    color: #8fa0c0;
                    font-size: 11px;
                    font-weight: 600;
                    padding: 1px 6px;
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 6px;
                }
                QLabel#Running {
                    color: #74f2a6;
                    font-weight: 600;
                }
                QLabel#Muted {
                    color: #9ba8c7;
                }
                QLabel#StatusPill {
                    background: rgba(87, 114, 255, 0.14);
                    color: #cbd5ff;
                    border: 1px solid rgba(124, 147, 255, 0.28);
                    border-radius: 10px;
                    padding: 8px 10px;
                }
                QPushButton {
                    background: #20283a;
                    color: #f4f7ff;
                    border: 1px solid rgba(255, 255, 255, 0.10);
                    border-radius: 10px;
                    padding: 10px 12px;
                    text-align: left;
                    font-family: "Segoe UI";
                    font-weight: 600;
                }
                QPushButton:hover {
                    background: #2a3650;
                }
                QPushButton:disabled {
                    color: #6f7890;
                    background: #1c1c1e;
                }
                QPushButton#ExitButton {
                    color: #ffd5d8;
                    background: #3a2028;
                }
                QPushButton#ExitButton:hover {
                    background: #4b2631;
                }
            """)
            self.setFixedWidth(300)

        def update_lan_status(self):
            settings = load_settings()
            enabled = bool(settings.get("lan_access_enabled"))
            self.lan_status.setText("LAN Enabled" if enabled else "LAN Disabled")

        def set_refresh_status(self, text):
            self.refresh_status.setText(text)

        def set_refreshing(self, refreshing):
            self.refresh_button.setDisabled(refreshing)
            if refreshing:
                self.set_refresh_status("Refreshing...")

        def event(self, event):
            if event.type() == event.Type.WindowDeactivate:
                self.hide()
            return super().event(event)

    class TrayController(QObject):
        notification_requested = Signal(str, str, int)

        helper_exit_requested = Signal()

        def __init__(self, qt_app):
            super().__init__()
            self.qt_app = qt_app
            self.icon = QIcon(get_icon_path())
            self.tray = QSystemTrayIcon(self.icon, self)
            self.tray.setToolTip("AniBase - Running")
            self.tray_available = QSystemTrayIcon.isSystemTrayAvailable()
            if not self.tray_available:
                fallback_log("QSystemTrayIcon is not available on this desktop environment (e.g. standard GNOME without AppIndicator).")
            try:
                from anibase.desktop.shell import set_system_tray_available
                set_system_tray_available(self.tray_available)
            except Exception:
                pass
            self.popup = TrayPopup(get_icon_path())
            self.refresh_thread = None
            self.refresh_worker = None
            self.shutting_down = False
            self.notification_requested.connect(self._show_tray_notification, Qt.ConnectionType.QueuedConnection)
            try:
                from anibase.desktop.updater import register_desktop_notification_handler
                if self.tray_available:
                    register_desktop_notification_handler(self._request_notification)
                    qt_app.aboutToQuit.connect(lambda: register_desktop_notification_handler(None))
            except Exception:
                pass

            if helper_mode:
                self.helper_exit_requested.connect(qt_app.quit, Qt.ConnectionType.QueuedConnection)
                self.parent_pid = os.getppid()
                self.parent_timer = QTimer(self)
                self.parent_timer.timeout.connect(self.check_parent_alive)
                self.parent_timer.start(1000)

            self.popup.open_requested.connect(self.handle_open_dashboard)
            self.popup.refresh_requested.connect(self.refresh_library)
            self.popup.exit_requested.connect(self.exit_application)
            self.tray.activated.connect(self.handle_tray_activated)

            # Native Win32 Context Menu for 100% reliable right-click behavior
            self.context_menu = QMenu()
            self.context_menu.setStyleSheet("""
                QMenu {
                    background-color: #141414;
                    color: #eef3ff;
                    border: 1px solid rgba(255, 255, 255, 0.15);
                    border-radius: 8px;
                    padding: 5px;
                    font-family: "Segoe UI", sans-serif;
                    font-size: 12px;
                }
                QMenu::item {
                    padding: 7px 22px 7px 10px;
                    border-radius: 5px;
                }
                QMenu::item:selected {
                    background-color: #20283a;
                    color: #74f2a6;
                }
                QMenu::separator {
                    height: 1px;
                    background: rgba(255, 255, 255, 0.12);
                    margin: 4px 6px;
                }
            """)

            action_open = self.context_menu.addAction("Open Desktop App")
            action_open.triggered.connect(self.handle_open_dashboard)

            action_browser = self.context_menu.addAction("Open in Web Browser")
            action_browser.triggered.connect(lambda: webbrowser.open(APP_URL))

            action_refresh = self.context_menu.addAction("Refresh Library")
            action_refresh.triggered.connect(self.refresh_library)

            action_update = self.context_menu.addAction("Check for Updates")
            action_update.triggered.connect(self.check_for_updates)

            self.context_menu.addSeparator()

            action_exit = self.context_menu.addAction("Exit AniBase")
            action_exit.triggered.connect(self.exit_application)

            self.tray.setContextMenu(self.context_menu)
            self.tray.show()
            if helper_mode:
                try:
                    sys.stdout.write(f"ANIBASE_TRAY_AVAILABLE={1 if self.tray_available else 0}\n")
                    sys.stdout.flush()
                except Exception:
                    pass

            # Start background update checker only in main process (avoid duplicate runner in --tray-helper)
            if not helper_mode:
                try:
                    from anibase.desktop.updater import start_update_checker_service
                    start_update_checker_service()
                except Exception as err:
                    fallback_log(f"Failed to start update checker service: {err}")

        def check_for_updates(self):
            def _check():
                from anibase.desktop.updater import check_github_release, send_desktop_notification
                from anibase.constants import APP_VERSION
                res = check_github_release(force=True, notify=True)
                if res.get("ok") and not res.get("update_available"):
                    send_desktop_notification(
                        "AniBase Update",
                        f"AniBase is already up to date (v{APP_VERSION}).",
                    )
            threading.Thread(target=_check, daemon=True, name="manual-update-check").start()

        def check_parent_alive(self):
            if not helper_mode:
                return
            try:
                cur_ppid = os.getppid()
                if cur_ppid != self.parent_pid:
                    self.qt_app.quit()
                    return
                if os.name == "nt":
                    if not _windows_process_running(self.parent_pid):
                        self.qt_app.quit()
                else:
                    os.kill(self.parent_pid, 0)
            except OSError:
                self.qt_app.quit()

        def handle_open_dashboard(self):
            if helper_mode:
                if not notify_running_instance_to_activate():
                    launch_app_window(APP_URL)
            else:
                open_dashboard()

        def handle_tray_activated(self, reason):
            if reason in {
                QSystemTrayIcon.ActivationReason.Trigger,
                QSystemTrayIcon.ActivationReason.DoubleClick,
            }:
                self.handle_open_dashboard()

        def toggle_popup(self):
            if self.popup.isVisible():
                self.popup.hide()
                return
            self.show_popup()

        def show_popup(self):
            self.popup.update_lan_status()
            self.popup.adjustSize()
            geometry = self.tray.geometry()
            anchor = geometry.center() if geometry.isValid() else QCursor.pos()
            screen = QApplication.screenAt(anchor) or QApplication.primaryScreen()
            available = screen.availableGeometry()
            size = self.popup.sizeHint()
            x = anchor.x() - size.width() + 24
            y = anchor.y() - size.height() - 12
            x = max(available.left() + 8, min(x, available.right() - size.width() - 8))
            y = max(available.top() + 8, min(y, available.bottom() - size.height() - 8))
            self.popup.move(QPoint(x, y))
            self.popup.show()
            self.popup.raise_()
            self.popup.activateWindow()

        def refresh_library(self):
            if self.refresh_thread and self.refresh_thread.isRunning():
                self.popup.set_refresh_status("Sync already running.")
                return

            self.popup.set_refreshing(True)
            self.refresh_thread = QThread(self)
            self.refresh_worker = RefreshWorker()
            self.refresh_worker.moveToThread(self.refresh_thread)
            self.refresh_thread.started.connect(self.refresh_worker.run)
            self.refresh_worker.finished.connect(self.on_refresh_finished)
            self.refresh_worker.finished.connect(self.refresh_thread.quit)
            self.refresh_worker.finished.connect(self.refresh_worker.deleteLater)
            self.refresh_thread.finished.connect(self.refresh_thread.deleteLater)
            self.refresh_thread.start()

        def on_refresh_finished(self, status):
            self.popup.set_refreshing(False)
            self.popup.set_refresh_status(status)
            self.refresh_thread = None
            self.refresh_worker = None
            QTimer.singleShot(3500, lambda: self.popup.set_refresh_status(""))

        def _request_notification(self, title, message, expire_ms=7000):
            if self.shutting_down or not self.tray_available:
                return False
            self.notification_requested.emit(str(title), str(message), int(expire_ms or 7000))
            return True

        def _show_tray_notification(self, title, message, expire_ms=7000):
            if self.shutting_down or not self.tray_available:
                return
            try:
                self.tray.showMessage(
                    str(title),
                    str(message),
                    self.icon,
                    max(1000, int(expire_ms or 7000)),
                )
            except Exception as err:
                fallback_log(f"Tray notification failed: {err}")

        def exit_application(self):
            if self.shutting_down:
                return
            self.shutting_down = True
            self.popup.hide()
            self.tray.hide()
            try:
                from anibase.desktop.updater import register_desktop_notification_handler
                register_desktop_notification_handler(None)
            except Exception:
                pass

            if self.refresh_thread and self.refresh_thread.isRunning():
                try:
                    self.refresh_thread.requestInterruption()
                    self.refresh_thread.quit()
                    self.refresh_thread.wait(3000)
                except Exception:
                    pass

            if helper_mode:
                parent_pid = self.parent_pid

                def _helper_exit():
                    import signal
                    import urllib.request
                    shutdown_ok = False
                    try:
                        req = urllib.request.Request(
                            f"{APP_URL}api/desktop/shutdown",
                            data=b"{}",
                            headers=_get_local_action_headers(),
                            method="POST",
                        )
                        with urllib.request.urlopen(req, timeout=1.5) as resp:
                            shutdown_ok = (200 <= getattr(resp, "status", 200) < 300)
                    except Exception:
                        pass
                    if os.name != "nt" and not shutdown_ok and parent_pid and os.getppid() == parent_pid:
                        try:
                            os.kill(parent_pid, signal.SIGTERM)
                        except OSError:
                            pass
                    self.helper_exit_requested.emit()

                threading.Thread(target=_helper_exit, name="qt-helper-exit", daemon=True).start()
                return

            threading.Thread(
                target=perform_graceful_shutdown,
                name="tray-shutdown",
                daemon=True,
            ).start()
            self.qt_app.quit()

    global _active_qt_app
    qt_app = QApplication(sys.argv)
    _active_qt_app = qt_app
    qt_app.setQuitOnLastWindowClosed(False)
    if os.name != "nt":
        qt_app.setDesktopFileName("anibase")
        qt_app.setApplicationName("AniBase")
        qt_app.setOrganizationName("AniBase")
    controller = TrayController(qt_app)
    try:
        return qt_app.exec()
    finally:
        _active_qt_app = None


_gtk_tray_indicator = None
_gtk_tray_menu = None
_gtk_quit_on_exit = False


def _load_appindicator_module():
    """Return AyatanaAppIndicator3 or AppIndicator3 GI module on Linux when available."""
    if os.name == "nt":
        return None
    if os.environ.get("ANIBASE_TRAY_BACKEND", "").strip().lower() == "qt":
        return None
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        for ns in ("AyatanaAppIndicator3", "AppIndicator3"):
            try:
                gi.require_version(ns, "0.1")
                mod = __import__(f"gi.repository.{ns}", fromlist=[ns])
                return mod
            except (ValueError, ImportError):
                continue
    except Exception:
        pass
    return None


def _get_tray_png_icon_path():
    """Return a PNG icon path exported from favicon.ico for Linux AppIndicator3 trays."""
    home = os.path.expanduser("~")
    installed_icon = os.path.join(home, ".local", "share", "icons", "hicolor", "512x512", "apps", "anibase.png")
    if os.path.isfile(installed_icon):
        return installed_icon

    res_dir = RESOURCE_DIR
    if not res_dir:
        try:
            from anibase.utils import get_resource_dir
            res_dir = get_resource_dir()
        except Exception:
            res_dir = ""

    if res_dir:
        ico_path = os.path.join(res_dir, "static", "favicon.ico")
        if os.path.isfile(ico_path):
            try:
                from anibase.utils import export_ico_to_png, get_user_data_dir
                cached_png = os.path.join(get_user_data_dir(), "anibase-tray.png")
                if os.path.isfile(cached_png) or export_ico_to_png(ico_path, cached_png):
                    return cached_png
            except Exception:
                pass
        for candidate in ("img/arcana.jpg",):
            candidate_path = os.path.join(res_dir, "static", candidate)
            if os.path.isfile(candidate_path):
                return candidate_path
    return "anibase"


def _notify_tray_message(title, message):
    try:
        from anibase.desktop.updater import send_desktop_notification
        send_desktop_notification(title, message)
    except Exception:
        pass


def _init_gtk_tray_indicator(helper_mode=False, quit_gtk_on_exit=False):
    """Initialize a lightweight GTK3 AppIndicator3 tray icon in the current GLib loop."""
    global _gtk_tray_indicator, _gtk_tray_menu, _gtk_quit_on_exit
    _gtk_quit_on_exit = bool(quit_gtk_on_exit)
    if _gtk_tray_indicator is not None:
        return True

    app_indicator_mod = _load_appindicator_module()
    if app_indicator_mod is None:
        return False

    initial_parent_pid = os.getppid() if helper_mode else None

    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk

        icon_path = _get_tray_png_icon_path()
        icon_dir = os.path.dirname(icon_path) if os.path.isabs(icon_path) else ""
        icon_name = os.path.splitext(os.path.basename(icon_path))[0] if icon_dir else icon_path
        indicator = app_indicator_mod.Indicator.new(
            "anibase-tray",
            icon_name,
            app_indicator_mod.IndicatorCategory.APPLICATION_STATUS,
        )
        if icon_dir and hasattr(indicator, "set_icon_theme_path"):
            indicator.set_icon_theme_path(icon_dir)
        if hasattr(indicator, "set_icon_full"):
            indicator.set_icon_full(icon_name, "AniBase")
        indicator.set_status(app_indicator_mod.IndicatorStatus.ACTIVE)
        if hasattr(indicator, "set_title"):
            indicator.set_title("AniBase")

        menu = Gtk.Menu()
        refreshing_state = {"busy": False}

        def _on_open(_item):
            if helper_mode:
                if not notify_running_instance_to_activate():
                    launch_app_window(APP_URL)
            else:
                threading.Thread(target=open_dashboard, daemon=True).start()

        def _on_open_browser(_item):
            webbrowser.open(APP_URL)

        def _on_refresh(_item):
            if refreshing_state["busy"]:
                _notify_tray_message("AniBase", "Sync already running.")
                return
            refreshing_state["busy"] = True

            def _worker():
                status_msg = "Completed"
                try:
                    if helper_mode:
                        import urllib.error
                        import urllib.request
                        req = urllib.request.Request(
                            f"{APP_URL}api/library/refresh",
                            data=b"{}",
                            headers=_get_local_action_headers(),
                            method="POST",
                        )
                        try:
                            with urllib.request.urlopen(req, timeout=5.0) as resp:
                                if resp.status == 409:
                                    status_msg = "Sync already running."
                                elif resp.status != 200:
                                    status_msg = "Refresh failed."
                        except urllib.error.HTTPError as err:
                            status_msg = "Sync already running." if err.code == 409 else "Refresh failed."
                        except Exception:
                            status_msg = "Refresh failed."
                    else:
                        result = sync_all_library("Tray manual library sync")
                        if isinstance(result, dict) and result.get("skipped"):
                            status_msg = "Sync already running."
                except Exception as err:
                    if callable(app_log):
                        app_log(f"Tray refresh failed: {err}", "ERROR")
                    status_msg = "Refresh failed."
                finally:
                    refreshing_state["busy"] = False
                    _notify_tray_message("AniBase Library", status_msg)

            threading.Thread(target=_worker, daemon=True, name="gtk-tray-refresh").start()

        def _on_check_updates(_item):
            def _worker():
                try:
                    from anibase.desktop.updater import check_github_release
                    from anibase.constants import APP_VERSION
                    res = check_github_release(force=True, notify=True)
                    if res.get("ok") and not res.get("update_available"):
                        _notify_tray_message(
                            "AniBase Update",
                            f"AniBase is already up to date (v{APP_VERSION}).",
                        )
                except Exception:
                    pass

            threading.Thread(target=_worker, daemon=True, name="gtk-tray-update").start()

        def _on_exit(_item):
            try:
                indicator.set_status(app_indicator_mod.IndicatorStatus.PASSIVE)
            except Exception:
                pass
            if helper_mode:
                def _helper_exit():
                    import signal
                    import urllib.request
                    shutdown_ok = False
                    try:
                        req = urllib.request.Request(
                            f"{APP_URL}api/desktop/shutdown",
                            data=b"{}",
                            headers=_get_local_action_headers(),
                            method="POST",
                        )
                        with urllib.request.urlopen(req, timeout=1.5) as resp:
                            shutdown_ok = (200 <= getattr(resp, "status", 200) < 300)
                    except Exception:
                        pass
                    if not shutdown_ok and initial_parent_pid and os.getppid() == initial_parent_pid:
                        try:
                            os.kill(initial_parent_pid, signal.SIGTERM)
                        except OSError:
                            pass
                    if _gtk_quit_on_exit:
                        GLib.idle_add(Gtk.main_quit)

                threading.Thread(target=_helper_exit, name="gtk-helper-exit", daemon=True).start()
            else:
                def _shutdown():
                    perform_graceful_shutdown()
                    if _gtk_quit_on_exit:
                        GLib.idle_add(Gtk.main_quit)

                threading.Thread(target=_shutdown, name="tray-shutdown", daemon=True).start()

        for label, callback in (
            ("Open Desktop App", _on_open),
            ("Open in Web Browser", _on_open_browser),
            ("Refresh Library", _on_refresh),
            ("Check for Updates", _on_check_updates),
        ):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", callback)
            menu.append(item)

        menu.append(Gtk.SeparatorMenuItem())
        exit_item = Gtk.MenuItem(label="Exit AniBase")
        exit_item.connect("activate", _on_exit)
        menu.append(exit_item)

        menu.show_all()
        indicator.set_menu(menu)
        _gtk_tray_indicator = indicator
        _gtk_tray_menu = menu

        if helper_mode and initial_parent_pid:
            def _check_parent_alive():
                try:
                    if os.getppid() != initial_parent_pid:
                        Gtk.main_quit()
                        return False
                    os.kill(initial_parent_pid, 0)
                    return True
                except OSError:
                    Gtk.main_quit()
                    return False

            GLib.timeout_add_seconds(1, _check_parent_alive)

        if not helper_mode:
            try:
                from anibase.desktop.updater import start_update_checker_service
                start_update_checker_service()
            except Exception as err:
                fallback_log(f"Failed to start update checker service: {err}")

        return True
    except Exception as err:
        fallback_log(f"GTK AppIndicator3 tray initialization failed: {err}")
        return False


def run_gtk_tray(helper_mode=False):
    """Run a standalone GTK3 AppIndicator3 tray loop (used in helper or --browser-app mode)."""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    Gtk.init(sys.argv)
    if not _init_gtk_tray_indicator(helper_mode=helper_mode, quit_gtk_on_exit=True):
        return 1

    if helper_mode:
        try:
            sys.stdout.write("ANIBASE_TRAY_AVAILABLE=1\n")
            sys.stdout.flush()
        except Exception:
            pass
    else:
        try:
            from anibase.desktop.shell import set_system_tray_available
            set_system_tray_available(True)
        except Exception:
            pass

    Gtk.main()
    return 0


def run_linux_tray_helper():
    """Run Linux --tray-helper using lightweight GTK AppIndicator3 if available, else Qt."""
    if _load_appindicator_module() is not None:
        result = run_gtk_tray(helper_mode=True)
        if result == 0:
            return 0
    return run_qt_tray(helper_mode=True)


def get_desktop_app_mode():
    """Determine desktop window mode: 'browser' (Chromium --app) or 'webview'.

    Priority: CLI flags -> ANIBASE_DESKTOP_MODE env -> desktop_app_mode setting -> platform default.
    On Linux, 'auto'/default prefers Chromium --app when available and falls back to WebKit2GTK ('webview').
    On Windows, 'auto'/default stays on Edge WebView2 ('webview').
    """
    if "--browser-app" in sys.argv:
        return "browser"
    if "--webview" in sys.argv:
        return "webview"
    env_mode = os.environ.get("ANIBASE_DESKTOP_MODE", "").strip().lower()
    if env_mode in {"browser", "chromium", "app"}:
        return "browser"
    if env_mode == "webview":
        return "webview"
    cfg_mode = ""
    if env_mode != "auto":
        try:
            if callable(load_settings):
                cfg_mode = str(load_settings().get("desktop_app_mode") or "").strip().lower()
                if cfg_mode in {"browser", "chromium", "app"}:
                    return "browser"
                if cfg_mode == "webview":
                    return "webview"
        except Exception:
            pass
    if os.name != "nt" and find_chromium_browser():
        return "browser"
    return "webview"


def _windows_process_running(pid):
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    process = kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not process:
        return False
    try:
        return kernel32.WaitForSingleObject(process, 0) == 258  # WAIT_TIMEOUT
    finally:
        kernel32.CloseHandle(process)


def _spawn_tray_helper():
    """Run the tray event loop on the main thread of its own process."""
    global tray_proc
    try:
        if getattr(sys, "frozen", False):
            tray_cmd = [sys.executable, "--tray-helper"]
        else:
            executable = Path(sys.executable)
            if os.name == "nt" and executable.name.lower() == "pythonw.exe":
                executable = executable.with_name("python.exe")
            tray_cmd = [str(executable), str(Path(__file__).resolve()), "--tray-helper"]
        tray_proc = subprocess.Popen(
            tray_cmd,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
        threading.Thread(
            target=_monitor_tray_helper_stream,
            args=(tray_proc.stdout,),
            name="tray-helper-monitor",
            daemon=True,
        ).start()
        atexit.register(_terminate_tray_helper)
        return True
    except Exception as err:
        try:
            from anibase.desktop.shell import set_system_tray_available
            set_system_tray_available(False)
        except Exception:
            pass
        fallback_log(f"Failed to launch tray helper process: {err}")
        return False


def _monitor_tray_helper_stream(stream):
    """Read Linux tray helper availability signals and sync them into desktop shell state."""
    from anibase.desktop.shell import set_system_tray_available

    confirmed = False
    try:
        if stream is not None:
            for raw_line in stream:
                line = raw_line.strip()
                if line == "ANIBASE_TRAY_AVAILABLE=1":
                    set_system_tray_available(True)
                    confirmed = True
                elif line == "ANIBASE_TRAY_AVAILABLE=0":
                    set_system_tray_available(False)
                    confirmed = True
    except Exception:
        pass
    finally:
        if stream is not None:
            try:
                stream.close()
            except Exception:
                pass
        if not confirmed:
            try:
                set_system_tray_available(False)
            except Exception:
                pass


def _start_sigterm_watcher():
    """Watch _sigterm_event off the signal handler so shutdown never deadlocks _shutdown_lock."""
    def _watcher():
        _sigterm_event.wait()
        try:
            request_shutdown()
        except Exception:
            pass
        try:
            from anibase.desktop.shell import close_desktop_window_permanent
            close_desktop_window_permanent()
        except Exception:
            pass
        if _gtk_tray_indicator is not None:
            try:
                from gi.repository import GLib, Gtk
                GLib.idle_add(Gtk.main_quit)
            except Exception:
                pass
        if _active_qt_app is not None:
            try:
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, _active_qt_app.quit)
            except Exception:
                pass
        perform_graceful_shutdown()

    threading.Thread(target=_watcher, name="sigterm-watcher", daemon=True).start()


def main():
    if "--tray-helper" in sys.argv:
        load_tray_helper_components()
        return run_qt_tray(helper_mode=True) if os.name == "nt" else run_linux_tray_helper()

    if not acquire_single_instance_guard():
        return 0

    try:
        import signal
        try:
            _sigterm_event.clear()
            _start_sigterm_watcher()
            signal.signal(signal.SIGTERM, lambda _signum, _frame: _sigterm_event.set())
        except Exception:
            pass

        load_application_components()
        if not start_background_services():
            return 1

        global tray_proc
        tray_proc = None
        desktop_mode = get_desktop_app_mode()

        if desktop_mode == "browser":
            if os.name != "nt":
                try:
                    from anibase.desktop.shell import ensure_linux_desktop_entry
                    ensure_linux_desktop_entry()
                except Exception:
                    pass
            start_minimized = False
            try:
                if callable(load_settings):
                    start_minimized = bool(load_settings().get("desktop_start_minimized", False))
            except Exception:
                start_minimized = False
            if not start_minimized:
                launch_app_window(APP_URL)
            if os.name != "nt" and _load_appindicator_module() is not None:
                run_gtk_tray(helper_mode=False)
            else:
                run_qt_tray(helper_mode=False)
            perform_graceful_shutdown()
            return 0

        from anibase.desktop.shell import (
            configure_webview2_environment,
            create_desktop_window,
            get_desktop_gui_engine,
            get_desktop_storage_path,
            set_system_tray_available,
        )

        gui_engine = get_desktop_gui_engine()
        use_inprocess_gtk_tray = os.name != "nt" and gui_engine == "gtk" and _load_appindicator_module() is not None

        if os.name != "nt":
            if not use_inprocess_gtk_tray:
                _spawn_tray_helper()
        else:
            set_system_tray_available(False)
            _spawn_tray_helper()
            try:
                from anibase.desktop.updater import start_update_checker_service
                start_update_checker_service()
            except Exception as err:
                fallback_log(f"Failed to start update checker service: {err}")

        try:
            storage_path = get_desktop_storage_path()
            configure_webview2_environment(storage_path)

            import webview
            if os.name == "nt":
                verify_windows_webview_renderer(gui_engine)
            create_desktop_window(APP_URL)
            icon_file = get_icon_path()
            if os.name != "nt":
                try:
                    from anibase.desktop.shell import ensure_linux_desktop_entry
                    threading.Thread(target=ensure_linux_desktop_entry, daemon=True).start()
                except Exception:
                    pass

            startup_hook = None
            if use_inprocess_gtk_tray:
                def _start_inprocess_gtk_tray():
                    try:
                        from gi.repository import GLib

                        def _init_on_main():
                            ok = _init_gtk_tray_indicator(helper_mode=False, quit_gtk_on_exit=False)
                            set_system_tray_available(ok)
                            if not ok:
                                _spawn_tray_helper()
                            return False

                        GLib.idle_add(_init_on_main)
                    except Exception:
                        set_system_tray_available(False)
                        _spawn_tray_helper()

                startup_hook = _start_inprocess_gtk_tray

            webview.start(
                func=startup_hook,
                gui=gui_engine,
                private_mode=False,
                storage_path=storage_path,
                icon=icon_file,
            )
            perform_graceful_shutdown()
            _terminate_tray_helper()
            return 0
        except Exception as error:
            error_msg = str(error)
            if os.name == "nt":
                show_startup_message(
                    f"The desktop window could not start. AniBase will open in your default browser.\n\n{error_msg}"
                )
                webbrowser.open(APP_URL)
            else:
                fallback_log(f"Desktop GUI launch failed: {error_msg}. Launching standalone app window mode.")
                launch_app_window(APP_URL)
            if tray_proc and tray_proc.poll() is None:
                tray_proc.wait()
            elif os.name != "nt":
                if _load_appindicator_module() is not None:
                    run_gtk_tray(helper_mode=False)
                else:
                    run_qt_tray(helper_mode=False)
            perform_graceful_shutdown()
            return 0
    finally:
        release_instance_mutex()


if __name__ == "__main__":
    if os.name == "nt":
        sys.modules.setdefault("tray_ui", sys.modules[__name__])
    raise SystemExit(main())
