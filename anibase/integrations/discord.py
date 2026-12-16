# anibase/integrations/discord.py
"""Integrasi Discord Rich Presence untuk AniBase."""

import asyncio
from collections import deque
from concurrent.futures import Future
import os
import json
import struct
import sys
import tempfile
import re
import math
import time
import threading
from urllib.parse import urlparse
import anibase.constants as _constants
from anibase.logging import app_log, debug_log
from anibase.utils import (
    safe_join_media_path,
    wait_for_shutdown,
    is_shutdown_requested,
    load_json_dict_if_exists,
)
from anibase.media import (
    format_episode_number,
    get_episode_number,
    get_episode_default_display_name,
)
from anibase.watch import get_watch_history_display_name


_IPC_TIMEOUT = 1.5
_RPC_REQUEST_TIMEOUT = 4.0
_RPC_WAKE = threading.Condition(_constants.RPC_DISPATCH_LOCK)
_RPC_COMMANDS = deque()


def _is_pypresence_client(client):
    try:
        from pypresence.baseclient import BaseClient
    except ImportError:
        return False
    return isinstance(client, BaseClient)


async def _read_ipc_frame(reader):
    header = await reader.readexactly(8)
    _op, length = struct.unpack("<II", header)
    if length > 1024 * 1024:
        raise ValueError("Discord IPC frame exceeds the size limit.")
    result = json.loads(await reader.readexactly(length))
    if not isinstance(result, dict):
        raise ValueError("Unexpected Discord IPC response.")
    return result


def _ipc_paths():
    if sys.platform == "win32":
        return [rf"\\?\pipe\discord-ipc-{idx}" for idx in range(10)]
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        user_runtime = f"/run/user/{os.getuid()}"
        runtime = user_runtime if os.path.isdir(user_runtime) else tempfile.gettempdir()
    roots = (runtime, os.path.dirname(runtime), os.path.join(runtime, "snap.discord"),
             os.path.join(runtime, "app", "com.discordapp.Discord"),
             os.path.join(runtime, "app", "com.discordapp.DiscordCanary"))
    return [os.path.join(root, f"discord-ipc-{idx}") for root in roots for idx in range(10)]


async def _connect_ipc(client):
    from pypresence.exceptions import DiscordNotFound, InvalidID, InvalidPipe, ServerError

    for path in _ipc_paths():
        try:
            await client.create_reader_writer(path)
        except (OSError, InvalidPipe):
            continue
        if client.sock_reader is None or client.sock_writer is None:
            continue
        client.send_data(0, {"v": 1, "client_id": client.client_id})
        response = await _read_ipc_frame(client.sock_reader)
        if "code" in response:
            message = str(response.get("message", "Discord rejected the connection."))
            if response["code"] == 4000 or message == "Invalid Client ID":
                raise InvalidID
            raise ServerError(message)
        if response.get("evt") != "READY":
            raise InvalidPipe
        return
    raise DiscordNotFound


def _new_client(client_id):
    if _constants.Presence is None or not client_id:
        return None
    client = _constants.Presence(client_id)
    if _is_pypresence_client(client):
        from pypresence.exceptions import ServerError

        async def read_response():
            payload = await asyncio.wait_for(_read_ipc_frame(client.sock_reader), _IPC_TIMEOUT)
            if payload.get("evt") == "ERROR":
                raise ServerError((payload.get("data") or {}).get("message", "Discord RPC failed."))
            return payload

        client.connection_timeout = _IPC_TIMEOUT
        client.response_timeout = _IPC_TIMEOUT
        client.read_output = read_response
    return client


def _connect_client(client):
    if _is_pypresence_client(client):
        # Stay on the loop allocated by the constructor. Library connect()
        # replaces it and its pipe discovery uses synchronous socket probes.
        client.loop.run_until_complete(asyncio.wait_for(_connect_ipc(client), _IPC_TIMEOUT))
    else:
        client.connect()


def _close_client(client, *, clear=False):
    if client is None:
        return
    try:
        if clear:
            client.clear()
    except Exception as error:
        debug_log(f"Discord RPC clear failed: {error}")
    finally:
        try:
            if _is_pypresence_client(client):
                writer = client.sock_writer
                try:
                    if isinstance(writer, asyncio.StreamWriter):
                        writer.transport.abort()
                        client.loop.run_until_complete(asyncio.sleep(0))
                    elif writer is not None:
                        writer.close()
                        client.loop.run_until_complete(asyncio.sleep(0))
                finally:
                    if not client.loop.is_closed():
                        client.loop.close()
            else:
                client.close()
        except Exception as error:
            debug_log(f"Discord RPC close failed: {error}")


def _reset_client():
    client, connected = _constants.rpc, _constants.rpc_connected
    _constants.rpc = None
    _constants.rpc_connected = False
    _constants.RPC_START_TIME = None
    _constants.CURRENT_RPC_ANIME = None
    _constants.CURRENT_RPC_OWNER = None
    _constants.RPC_LAST_PAYLOAD = None
    _constants.RPC_RETRY_AT = 0.0
    _constants.RPC_RETRY_DELAY = 2.0
    _constants.RPC_CONNECTION_STATUS = "idle"
    _close_client(client, clear=connected)


def _in_rpc_worker():
    return threading.current_thread() is _constants.RPC_WORKER_THREAD


def _start_rpc_worker_locked():
    worker = _constants.RPC_WORKER_THREAD
    if worker is not None and worker.is_alive():
        return True
    worker = threading.Thread(target=run_discord_rpc_worker, daemon=True, name="discord-rpc-worker")
    _constants.RPC_WORKER_THREAD = worker
    try:
        worker.start()
    except RuntimeError:
        _constants.RPC_WORKER_THREAD = None
        return False
    return True


def _call_rpc_worker(action, *args):
    future = Future()
    with _RPC_WAKE:
        if is_shutdown_requested() or len(_RPC_COMMANDS) >= 4 or not _start_rpc_worker_locked():
            raise TimeoutError("Discord IPC worker is unavailable.")
        _RPC_COMMANDS.append((action, args, future))
        _RPC_WAKE.notify()
    try:
        return future.result(timeout=_RPC_REQUEST_TIMEOUT)
    except TimeoutError:
        future.cancel()
        raise


def reset_discord_rpc():
    with _constants.RPC_STATE_LOCK:
        _constants.RPC_DESIRED = None
    if _in_rpc_worker():
        _reset_client()
        return
    with _RPC_WAKE:
        _constants.RPC_PENDING_TASK = None
        if _constants.RPC_WORKER_THREAD is None:
            return
    try:
        _call_rpc_worker("reset")
    except TimeoutError as error:
        debug_log(str(error))


def get_discord_rpc_client():
    """Legacy accessor for the active client. IPC belongs to the worker."""
    if _in_rpc_worker() and _constants.rpc is None:
        _constants.rpc = _new_client(_constants.DISCORD_CLIENT_ID)
    return _constants.rpc


def update_discord_rpc(anime_name, episode_num, time_str=None, owner_id=None, payload=None):
    """Legacy synchronous wrapper over the same worker used by the presence endpoint."""
    if not _in_rpc_worker():
        try:
            return _call_rpc_worker("update", anime_name, episode_num, time_str, owner_id, payload)
        except TimeoutError:
            return None
    if not _constants.DISCORD_RPC_ENABLED or time.monotonic() < _constants.RPC_RETRY_AT:
        return

    rpc_client = None
    try:
        rpc_client = get_discord_rpc_client()
        if rpc_client is None:
            return
        if _constants.CURRENT_RPC_ANIME != anime_name or _constants.CURRENT_RPC_OWNER != owner_id:
            _constants.RPC_START_TIME = int(time.time())
        _constants.CURRENT_RPC_ANIME = anime_name
        _constants.CURRENT_RPC_OWNER = owner_id

        if not _constants.rpc_connected:
            _constants.RPC_CONNECTION_STATUS = "connecting"
            _connect_client(rpc_client)
            _constants.rpc_connected = True

        episode_label = format_episode_number(episode_num) or str(episode_num)
        state_text = f"Episode {episode_label}"
        if time_str:
            state_text += f" ({time_str})"
        presence = dict(payload) if payload else dict(
            details=str(anime_name)[:128], state=state_text[:128],
            start=_constants.RPC_START_TIME, large_image="anibase_logo",
        )
        if _constants.ActivityType is not None:
            presence["activity_type"] = _constants.ActivityType.WATCHING
        if _constants.StatusDisplayType is not None:
            presence["status_display_type"] = _constants.StatusDisplayType.DETAILS

        now = time.monotonic()
        if presence != _constants.RPC_LAST_PAYLOAD or now - _constants.RPC_LAST_SENT_AT >= 30:
            rpc_client.update(**presence)
            _constants.RPC_LAST_PAYLOAD = dict(presence)
            _constants.RPC_LAST_SENT_AT = time.monotonic()
        _constants.RPC_RETRY_AT = 0.0
        _constants.RPC_RETRY_DELAY = 2.0
        _constants.RPC_CONNECTION_STATUS = "connected"
    except Exception as error:
        kind = type(error).__name__
        _constants.RPC_CONNECTION_STATUS = (
            "unavailable" if kind in {"DiscordNotFound", "InvalidPipe", "FileNotFoundError"}
            else "invalid_id" if kind == "InvalidID" else "retrying"
        )
        app_log(f"Discord RPC error: {error}", "WARN")
        _close_client(rpc_client)
        _constants.rpc = None
        _constants.rpc_connected = False
        _constants.RPC_LAST_PAYLOAD = None
        _constants.RPC_RETRY_AT = time.monotonic() + _constants.RPC_RETRY_DELAY
        _constants.RPC_RETRY_DELAY = min(60.0, _constants.RPC_RETRY_DELAY * 2)


def clear_discord_rpc(owner_id=None):
    """Legacy synchronous wrapper for clearing one session's presence."""
    if not _in_rpc_worker():
        try:
            return _call_rpc_worker("clear", owner_id)
        except TimeoutError:
            return False
    if owner_id is not None and owner_id != _constants.CURRENT_RPC_OWNER:
        return False
    if _constants.rpc is not None and _constants.rpc_connected and _constants.CURRENT_RPC_OWNER is not None:
        try:
            _constants.rpc.clear()
        except Exception as error:
            app_log(f"Discord RPC clear error: {error}", "WARN")
            _reset_client()
    _constants.RPC_START_TIME = None
    _constants.CURRENT_RPC_ANIME = None
    _constants.CURRENT_RPC_OWNER = None
    _constants.RPC_LAST_PAYLOAD = None
    return True


def probe_discord_connection(client_id):
    """Run a temporary connection on the IPC worker, using presence deadlines."""
    if not _in_rpc_worker():
        return _call_rpc_worker("probe", client_id)
    # Presence.connect() uses the worker thread's current event loop. Keep the
    # existing presence loop independent from this temporary connection.
    previous_loop = getattr(_constants.rpc, "loop", None)
    client = None
    try:
        client = _new_client(client_id)
        if client is None:
            raise RuntimeError("Discord IPC is unavailable.")
        _connect_client(client)
        return True
    finally:
        _close_client(client)
        if isinstance(previous_loop, asyncio.AbstractEventLoop) and not previous_loop.is_closed():
            asyncio.set_event_loop(previous_loop)


def run_discord_rpc_worker():
    """Own the live IPC connection until shutdown and coalesce presence tasks."""
    try:
        while True:
            with _RPC_WAKE:
                if is_shutdown_requested():
                    break
                future = None
                if _RPC_COMMANDS:
                    action, args, future = _RPC_COMMANDS.popleft()
                elif _constants.RPC_PENDING_TASK is not None:
                    action, args = _constants.RPC_PENDING_TASK
                    _constants.RPC_PENDING_TASK = None
                else:
                    _RPC_WAKE.wait(0.2)
                    continue
            if future is not None and not future.set_running_or_notify_cancel():
                continue
            try:
                handler = {
                    "update": update_discord_rpc, "clear": clear_discord_rpc, "reset": _reset_client,
                    "probe": probe_discord_connection, "reconcile": reconcile_discord_presence,
                }[action]
                result = handler(*args)
                if future is not None:
                    future.set_result(result)
            except Exception as error:
                if future is not None:
                    future.set_exception(error)
                else:
                    app_log(f"Discord IPC worker error: {error}", "WARN")
    finally:
        _reset_client()
        with _RPC_WAKE:
            _constants.RPC_PENDING_TASK = None
            while _RPC_COMMANDS:
                _RPC_COMMANDS.popleft()[2].cancel()
            if _constants.RPC_WORKER_THREAD is threading.current_thread():
                _constants.RPC_WORKER_THREAD = None


def reconcile_discord_presence():
    if not _in_rpc_worker():
        try:
            return _call_rpc_worker("reconcile")
        except TimeoutError:
            return None
    with _constants.RPC_STATE_LOCK:
        desired = dict(_constants.RPC_DESIRED) if _constants.RPC_DESIRED else None
        if desired is not None:
            desired["payload"] = dict(desired["payload"])
    if desired is None:
        clear_discord_rpc()
    else:
        update_discord_rpc(desired["title"], desired["episode_num"],
                           owner_id=desired["session"], payload=desired["payload"])


def discord_media_metadata(anime_name, episode):
    """Use only the selected media's cache; presence never fetches metadata."""
    from anibase.metadata import get_season_metadata_name
    movie = anime_name == "Movies"
    season = os.path.dirname(str(episode).replace("\\", "/"))
    title = get_watch_history_display_name(anime_name, episode)
    identity = title if movie else get_season_metadata_name(anime_name, season)
    path = safe_join_media_path(_constants.METADATA_CACHE, identity + ".json")
    return load_json_dict_if_exists(path) if path else {}


def discord_media_description(anime_name, episode, label=""):
    from anibase.metadata import get_episode_display_override
    movie = anime_name == "Movies"
    season = os.path.dirname(str(episode).replace("\\", "/"))
    title = get_watch_history_display_name(anime_name, episode)
    metadata = discord_media_metadata(anime_name, episode)
    title = metadata.get("title") or title
    filename = os.path.basename(str(episode).replace("\\", "/"))
    label = "Movie" if movie else (label or get_episode_default_display_name(filename))
    if not movie:
        number = format_episode_number(get_episode_number(filename))
        episode_title = get_episode_display_override(anime_name, episode) or label
        label = f"Episode {number}" if number else label
        if episode_title and episode_title != label:
            label += f" · {episode_title}"
    if season and not movie:
        match = re.fullmatch(r"(?:season\s*|s)(\d+)", os.path.basename(season), re.I)
        season_label = f"Season {int(match.group(1))}" if match else season.replace("/", " · ")
        label = f"{season_label} · {label}"
    return str(title)[:128], str(label)[:128]


def discord_media_artwork(anime_name, episode, title):
    from anibase.metadata import normalize_provider_id
    metadata = discord_media_metadata(anime_name, episode) if anime_name and episode else {}
    artwork = dict(large_image="anibase_logo", large_text=str(title)[:128])
    poster = metadata.get("poster")
    if isinstance(poster, str) and len(poster) <= 256:
        try:
            url = urlparse(poster)
            if (url.scheme == "https" and url.hostname in {
                    "s4.anilist.co", "s3.anilist.co", "cdn.myanimelist.net"}
                    and not url.username and not url.password and url.port in (None, 443)):
                artwork.update(large_image=poster, small_image="anibase_logo",
                               small_text="AniBase · Your private cinema")
        except ValueError:
            pass
    anilist_id = normalize_provider_id(metadata.get("anilist_id"))
    mal_id = normalize_provider_id(metadata.get("mal_id"))
    if anilist_id:
        artwork["buttons"] = [{"label": "View on AniList", "url": f"https://anilist.co/anime/{anilist_id}"}]
    elif mal_id:
        artwork["buttons"] = [{"label": "View on MyAnimeList", "url": f"https://myanimelist.net/anime/{mal_id}"}]
    return artwork


def start_external_discord_presence(anime_name, episode, owner):
    if not _constants.DISCORD_RPC_ENABLED:
        return
    title, label = discord_media_description(anime_name, episode)
    with _constants.RPC_STATE_LOCK:
        _constants.RPC_DESIRED = dict(session=owner, title=title, episode_num=0,
                           payload=dict(details=title, state=(label + " · External player")[:128],
                                        **discord_media_artwork(anime_name, episode, title), start=int(time.time())))
    dispatch_discord_rpc_task("reconcile")
    start_discord_presence_monitor()


def monitor_discord_presence():
    try:
        while not wait_for_shutdown(5):
            with _constants.RPC_STATE_LOCK:
                if _constants.RPC_DESIRED and _constants.RPC_DESIRED.get("expires", float("inf")) < time.monotonic():
                    _constants.RPC_DESIRED = None
                needs_work = _constants.RPC_DESIRED is not None or _constants.CURRENT_RPC_OWNER is not None
            if needs_work:
                dispatch_discord_rpc_task("reconcile")
    finally:
        with _RPC_WAKE:
            if _constants.RPC_MONITOR_THREAD is threading.current_thread():
                _constants.RPC_MONITOR_THREAD = None
            _RPC_WAKE.notify_all()


def start_discord_presence_monitor():
    with _RPC_WAKE:
        if is_shutdown_requested():
            return
        if _constants.RPC_MONITOR_THREAD is None or not _constants.RPC_MONITOR_THREAD.is_alive():
            _constants.RPC_MONITOR_THREAD = threading.Thread(
                target=monitor_discord_presence, daemon=True, name="discord-presence-monitor",
            )
            try:
                _constants.RPC_MONITOR_THREAD.start()
            except RuntimeError:
                _constants.RPC_MONITOR_THREAD = None


def discord_threads_for_shutdown():
    with _RPC_WAKE:
        _RPC_WAKE.notify_all()
        return (_constants.RPC_MONITOR_THREAD, _constants.RPC_WORKER_THREAD)


def accept_discord_presence_event(data):
    """Ordered session events; only an explicit playback start can take ownership."""
    session = str(data.get("session", ""))[:128]
    sequence = data.get("sequence")
    event = data.get("event")
    if not session or not isinstance(sequence, int) or sequence < 1 or event not in {
        "playing", "heartbeat", "sync", "pause", "ended", "waiting", "stop"
    }:
        raise ValueError("Invalid presence event")
    position = float(data.get("position", 0))
    duration = float(data.get("duration", 0))
    speed = float(data.get("speed", 1))
    if not all(math.isfinite(x) for x in (position, duration, speed)) or speed <= 0:
        raise ValueError("Invalid playback timing")
    with _constants.RPC_STATE_LOCK:
        if sequence <= _constants.RPC_SESSION_VERSIONS.get(session, 0):
            return False
        if session not in _constants.RPC_SESSION_VERSIONS and len(_constants.RPC_SESSION_VERSIONS) >= 512:
            _constants.RPC_SESSION_VERSIONS.pop(next(iter(_constants.RPC_SESSION_VERSIONS)))
        _constants.RPC_SESSION_VERSIONS[session] = sequence
        owner = _constants.RPC_DESIRED.get("session") if _constants.RPC_DESIRED else None
        if event == "pause":
            if owner != session:
                return False
            _constants.RPC_DESIRED["paused"] = True
            presence = _constants.RPC_DESIRED["payload"]
            presence["state"] = ("Paused · " + _constants.RPC_DESIRED.get("label", presence["state"]))[:128]
            presence.pop("start", None)
            presence.pop("end", None)
            _constants.RPC_DESIRED["expires"] = time.monotonic() + 90
        elif event == "heartbeat" and owner == session and _constants.RPC_DESIRED.get("paused"):
            _constants.RPC_DESIRED["expires"] = time.monotonic() + 90
        elif event in {"ended", "waiting", "stop"}:
            if owner != session:
                return False
            _constants.RPC_DESIRED = None
        else:
            if event != "playing" and owner not in (None, session):
                return False
            title = str(data.get("title") or data.get("anime_name") or "AniBase")[:128]
            label = str(data.get("label") or "Watching anime")[:128]
            if data.get("anime_name") and data.get("episode"):
                title, label = discord_media_description(str(data["anime_name"]),
                                                         str(data["episode"]), label)
            now = time.time()
            if label == "Movie":
                label = "Movie · Watching"
            payload = dict(details=title, state=label,
                           **discord_media_artwork(data.get("anime_name"), data.get("episode"), title))
            if duration > 0:
                position = min(duration, max(0, position))
                payload["start"] = int(now - position / speed)
                if _constants.DISCORD_TIMER_MODE == "remaining":
                    payload["end"] = int(now + (duration - position) / speed)
            previous = _constants.RPC_DESIRED.get("payload", {}) if _constants.RPC_DESIRED else {}
            if event == "heartbeat" and previous.get("state") == label and previous.get("details") == title:
                if abs(previous.get("start", 0) - payload.get("start", 0)) <= 2:
                    for key in ("start", "end"):
                        if key in previous and key in payload:
                            payload[key] = previous[key]
            _constants.RPC_DESIRED = dict(session=session, title=title, episode_num=0, label=label,
                                payload=payload, expires=time.monotonic() + 90)
    dispatch_discord_rpc_task("reconcile")
    start_discord_presence_monitor()
    return True


def dispatch_discord_rpc_task(action, *args):
    """Queue the latest presence update without making the request wait for Discord."""
    if action not in {"update", "clear", "reconcile"}:
        return False
    with _RPC_WAKE:
        if is_shutdown_requested() or not _constants.DISCORD_RPC_ENABLED or not _start_rpc_worker_locked():
            return False
        _constants.RPC_PENDING_TASK = (action, args)
        _RPC_WAKE.notify()
        return True


def dispatch_discord_rpc_update(anime_name, episode_num, time_str=None, owner_id=None):
    """Compatibility entry point for callers predating /api/discord/presence."""
    return dispatch_discord_rpc_task(
        "update",
        anime_name,
        episode_num,
        time_str,
        owner_id,
    )


def dispatch_discord_rpc_clear(owner_id=None):
    with _constants.RPC_STATE_LOCK:
        if _constants.RPC_DESIRED and _constants.RPC_DESIRED["session"] != owner_id:
            return False
    return dispatch_discord_rpc_task("clear", owner_id)


def clear_discord_rpc_when_process_exits(process, owner_id):
    started = time.monotonic()
    try:
        process.wait()
    except Exception as e:
        app_log(f"Media player monitor error: {e}", "WARN")
    finally:
        external_player_finished(owner_id, started)


def external_player_finished(owner_id, started):
    with _constants.RPC_STATE_LOCK:
        if _constants.RPC_DESIRED and _constants.RPC_DESIRED["session"] == owner_id:
            if time.monotonic() - started < 2:
                _constants.RPC_DESIRED["expires"] = time.monotonic() + 90
                _constants.RPC_DESIRED["payload"]["state"] = "Opened in external player"
            else:
                _constants.RPC_DESIRED = None
            dispatch_discord_rpc_task("reconcile")
        else:
            dispatch_discord_rpc_clear(owner_id)
