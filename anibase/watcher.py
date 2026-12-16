# anibase/watcher.py
"""Watchdog filesystem observer, debounced library sync, auto-import worker and background tasks."""

import os
import re
import time
import errno
import shutil
import threading
from datetime import datetime
from difflib import SequenceMatcher
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

import anibase.constants as _constants
from anibase.logging import app_log, debug_log
from anibase.settings import (
    load_settings,
    save_settings,
    get_configured_auto_import_destination,
)
from anibase.utils import (
    normalize_library_path,
    wait_for_shutdown,
    is_shutdown_requested,
    request_shutdown,
)
from anibase.scanner import (
    get_anime_folder_index,
    get_valid_anime_paths,
    sync_anime_to_db,
    sync_all_library,
    clear_media_path_cache,
)


def normalize_title_for_match(value):
    value = os.path.splitext(os.path.basename(value or ""))[0]
    value = re.sub(r'[\[\(【].*?[\]\)】]', ' ', value)
    value = re.sub(r'(?i)\b(?:dualsubs?|multi subs?|hevc|x264|x265|h264|h265|aac|flac|web-dl|webdl|bd|bluray|1080p|720p|480p|2160p|4k)\b', ' ', value)
    value = re.sub(r'(?i)\b(?:episode|episodes|eps?|e)\s*\d+(?:\.\d+)?(?:v\d+)?\b', ' ', value)
    # Strip trailing episode markers (e.g. " - 01", " - 05v2", " S02E03") without destroying numeric titles like "86" or "Steins;Gate 0"
    value = re.sub(r'(?i)\bs\d{1,2}e\d{1,3}(?:v\d+)?\b', ' ', value)
    value = re.sub(r'(?i)\s*[-–—]\s*\d{1,3}(?:\.\d+)?(?:v\d+)?\s*$', ' ', value)
    value = re.sub(r'[_\-.]+', ' ', value)
    value = re.sub(r'[^\w\s]', ' ', value, flags=re.UNICODE)
    return ' '.join(value.split())


def get_match_key(value):
    return re.sub(r'[\W_]+', '', (value or '').casefold(), flags=re.UNICODE)


def clean_auto_import_folder_name(clean_title):
    cleaned = re.sub(r'[\x00-\x1f\x7f]', '', str(clean_title or ''))
    cleaned = re.sub(r'[<>:"/\\|?*]', ' ', cleaned)
    cleaned = ' '.join(cleaned.split()).strip('. ')
    if not cleaned or cleaned in {'.', '..'} or set(cleaned) == {'.'}:
        return ''
    return cleaned


def get_title_similarity(short_title, folder_title):
    from anibase.metadata import titles_have_season_part_conflict
    if titles_have_season_part_conflict(short_title, folder_title):
        return 0

    short_key = get_match_key(short_title)
    folder_key = get_match_key(folder_title)
    if not short_key or not folder_key:
        return 0

    if short_key == folder_key:
        return 1

    # Guard against numeric sequel suffix collisions (e.g. "Steins;Gate" vs "Steins;Gate 0")
    short_norm_words = normalize_title_for_match(short_title).casefold().split()
    folder_norm_words = normalize_title_for_match(folder_title).casefold().split()
    if (
        short_norm_words
        and folder_norm_words
        and (short_norm_words[-1].isdigit() or folder_norm_words[-1].isdigit())
        and short_norm_words[-1] != folder_norm_words[-1]
    ):
        return 0

    if len(short_key) >= 4 and short_key in folder_key:
        return 0.94

    short_words = set(short_norm_words)
    folder_words = set(folder_norm_words)
    word_score = 0
    if short_words and folder_words:
        word_score = len(short_words & folder_words) / len(short_words)

    ratio = SequenceMatcher(None, short_key, folder_key).ratio()
    return max(ratio, word_score)


def get_auto_import_target_root(settings=None):
    settings = settings if isinstance(settings, dict) else load_settings()
    destination_root = get_configured_auto_import_destination(settings)
    if destination_root and os.path.isdir(destination_root):
        return destination_root
    return ""


def get_auto_import_candidate_folders(settings):
    target_root = get_auto_import_target_root(settings)
    if not target_root:
        return []

    target_key = os.path.normcase(os.path.realpath(os.path.abspath(target_root)))
    return [
        folder
        for folder in get_anime_folder_index()
        if os.path.normcase(
            os.path.realpath(os.path.abspath(folder.get("base_path", "")))
        ) == target_key
    ]


def resolve_auto_import_target(clean_title, settings):
    mappings = settings.get("auto_import_mappings", {})
    mapped_title = mappings.get(clean_title)
    if not mapped_title:
        clean_key = get_match_key(clean_title)
        for mapping_key, mapping_value in mappings.items():
            if get_match_key(mapping_key) == clean_key:
                mapped_title = mapping_value
                break

    folders = get_auto_import_candidate_folders(settings)
    if mapped_title:
        for folder in folders:
            if folder["name"] == mapped_title:
                return folder, 1, "manual_mapping"

    best_folder = None
    best_score = 0
    for folder in folders:
        score = get_title_similarity(clean_title, folder["name"])
        if score > best_score:
            best_score = score
            best_folder = folder

    if best_folder and best_score >= 0.72:
        return best_folder, best_score, "similarity"

    return None, best_score, "unmatched"


def create_auto_import_ongoing_target(clean_title, settings):
    if not settings.get("auto_import_create_ongoing_folders"):
        return None

    target_root = get_auto_import_target_root(settings)
    if not target_root:
        return None

    folder_name = clean_auto_import_folder_name(clean_title)
    if len(get_match_key(folder_name)) < 2:
        return None

    target_path = os.path.join(target_root, folder_name)
    os.makedirs(target_path, exist_ok=True)
    return {
        "name": folder_name,
        "path": target_path,
        "base_path": target_root
    }


def unique_destination_path(folder_path, filename):
    stem, ext = os.path.splitext(filename)
    destination = os.path.join(folder_path, filename)
    index = 2

    while os.path.exists(destination):
        destination = os.path.join(folder_path, f"{stem} ({index}){ext}")
        index += 1

    return destination


def update_auto_import_settings_state(recent=None, unmatched=None):
    with _constants.AUTO_IMPORT_STATE_LOCK:
        settings = load_settings()

        if recent:
            existing_recent = settings.get("auto_import_recent_imports", [])
            settings["auto_import_recent_imports"] = (recent + existing_recent)[:25]

        if unmatched:
            existing_unmatched = settings.get("auto_import_unmatched", [])
            unmatched_by_path = {
                item.get("source_path"): item
                for item in existing_unmatched
                if item.get("source_path")
            }
            for item in unmatched:
                source_path = item.get("source_path")
                if source_path:
                    unmatched_by_path[source_path] = item
            settings["auto_import_unmatched"] = list(unmatched_by_path.values())[-50:]

        save_settings(settings)


def remove_auto_import_unmatched(source_path):
    with _constants.AUTO_IMPORT_STATE_LOCK:
        settings = load_settings()
        settings["auto_import_unmatched"] = [
            item
            for item in settings.get("auto_import_unmatched", [])
            if item.get("source_path") != source_path
        ]
        save_settings(settings)


def clear_auto_import_unmatched():
    """Clear pending unmatched records without deleting their source files."""
    with _constants.AUTO_IMPORT_STATE_LOCK:
        settings = load_settings()
        unmatched = settings.get("auto_import_unmatched", [])
        removed_count = len(unmatched) if isinstance(unmatched, list) else 0
        settings["auto_import_unmatched"] = []
        save_settings(settings)
        for state in _constants.AUTO_IMPORT_FILE_STATE.values():
            if isinstance(state, dict):
                state.pop("unmatched_context", None)
    return removed_count


def is_download_temp_file(path):
    lowered = path.lower()
    return lowered.endswith(_constants.DOWNLOAD_TEMP_EXTENSIONS)


def should_log_auto_import(path, event_key, fingerprint=None):
    now = time.time()
    state_key = (path, event_key)
    with _constants.AUTO_IMPORT_STATE_LOCK:
        state = _constants.AUTO_IMPORT_LOG_STATE.get(state_key)

        if state and state.get("fingerprint") == fingerprint:
            return False

        _constants.AUTO_IMPORT_LOG_STATE[state_key] = {
            "fingerprint": fingerprint,
            "logged_at": now
        }

        for key, value in list(_constants.AUTO_IMPORT_LOG_STATE.items()):
            if now - value.get("logged_at", now) > _constants.AUTO_IMPORT_LOG_TTL_SECONDS:
                _constants.AUTO_IMPORT_LOG_STATE.pop(key, None)

        return True


def has_related_temp_download(path):
    directory = os.path.dirname(path)
    filename = os.path.basename(path)
    stem, _ = os.path.splitext(filename)

    try:
        for item in os.listdir(directory):
            item_lower = item.lower()
            if item.startswith(stem) and item_lower.endswith(_constants.DOWNLOAD_TEMP_EXTENSIONS):
                return True
    except OSError:
        return True

    return False


def is_file_stable_for_import(path, stable_seconds):
    try:
        size = os.path.getsize(path)
        modified_at = os.path.getmtime(path)
    except OSError:
        return False, "file is not readable yet"

    if size <= 0:
        with _constants.AUTO_IMPORT_STATE_LOCK:
            _constants.AUTO_IMPORT_FILE_STATE.pop(path, None)
        return False, "file is empty"

    now = time.time()
    with _constants.AUTO_IMPORT_STATE_LOCK:
        if len(_constants.AUTO_IMPORT_FILE_STATE) > 1024:
            stale_keys = [
                k for k, v in _constants.AUTO_IMPORT_FILE_STATE.items()
                if (now - float((v or {}).get("last_change") or 0)) > 3600 or not os.path.exists(k)
            ]
            for k in stale_keys:
                _constants.AUTO_IMPORT_FILE_STATE.pop(k, None)
        state = _constants.AUTO_IMPORT_FILE_STATE.get(path)
        if state and state.get("unlink_failed") and state.get("size") == size and state.get("modified_at") == modified_at:
            return False, "already copied; awaiting manual source removal"
        if not state or state.get("size") != size or state.get("modified_at") != modified_at:
            _constants.AUTO_IMPORT_FILE_STATE[path] = {
                "size": size,
                "modified_at": modified_at,
                "last_change": now,
            }
            return False, "waiting for file size and mtime to become stable"

        last_change = state.get("last_change", now)
        state_mtime = state.get("modified_at", modified_at)

    stable_for = min(now - last_change, max(0.0, now - state_mtime))
    if stable_for < stable_seconds:
        if should_log_auto_import(
            path,
            "stable_wait",
            (size, state_mtime, int(last_change))
        ):
            debug_log(f"Auto import waiting for stable file: {os.path.basename(path)}")
        return False, f"file stable for {int(stable_for)}s"

    try:
        with open(path, "rb"):
            pass
    except OSError as e:
        return False, f"file is locked: {e}"

    return True, "ready"


def _move_file_atomically(source_path, destination):
    """Move a file cleanly, staging cross-filesystem copies via a .part file."""
    try:
        os.rename(source_path, destination)
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV and getattr(exc, "winerror", None) != 17:
            raise

    temp_destination = f"{destination}.part"
    replaced = False
    try:
        shutil.copy2(source_path, temp_destination)
        os.replace(temp_destination, destination)
        replaced = True
        try:
            os.unlink(source_path)
        except OSError as unlink_err:
            # Destination already holds the verified file; avoid infinite re-copy loop on every 15s scan
            app_log(
                f"Auto import copied {os.path.basename(source_path)} to destination but could not remove source: {unlink_err}",
                "WARN",
            )
            with _constants.AUTO_IMPORT_STATE_LOCK:
                _constants.AUTO_IMPORT_FILE_STATE[source_path] = {
                    "size": os.path.getsize(destination) if os.path.isfile(destination) else 0,
                    "modified_at": os.path.getmtime(source_path) if os.path.exists(source_path) else time.time(),
                    "last_change": time.time(),
                    "unlink_failed": True,
                }
            return
    except Exception:
        if not replaced and os.path.exists(temp_destination):
            try:
                os.remove(temp_destination)
            except OSError:
                pass
        raise


def record_auto_import_unmatched(path, clean_title, reason):
    item = {
        "filename": os.path.basename(path),
        "source_path": path,
        "clean_title": clean_title,
        "reason": reason,
        "created_at": datetime.now().isoformat(timespec="seconds")
    }
    update_auto_import_settings_state(unmatched=[item])


def move_auto_import_file(source_path, target_folder, clean_title, match_score=None):
    with _constants.AUTO_IMPORT_SCAN_LOCK:
        os.makedirs(target_folder, exist_ok=True)
        destination = unique_destination_path(target_folder, os.path.basename(source_path))
        _move_file_atomically(source_path, destination)
        with _constants.AUTO_IMPORT_STATE_LOCK:
            _constants.AUTO_IMPORT_FILE_STATE.pop(source_path, None)
            for key in list(_constants.AUTO_IMPORT_LOG_STATE.keys()):
                if key[0] == source_path:
                    _constants.AUTO_IMPORT_LOG_STATE.pop(key, None)

        anime_name = os.path.basename(target_folder)
        recent_item = {
            "filename": os.path.basename(destination),
            "from": source_path,
            "to": destination,
            "anime": anime_name,
            "clean_title": clean_title,
            "match_score": match_score,
            "imported_at": datetime.now().isoformat(timespec="seconds")
        }
        update_auto_import_settings_state(recent=[recent_item])
        remove_auto_import_unmatched(source_path)
    sync_anime_to_db(anime_name, trigger_label=f"Auto import sync for {anime_name}")
    app_log(f"Auto import moved: {os.path.basename(destination)} -> {target_folder}")
    return destination


def move_auto_import_to_unmatched(source_path, clean_title, reason, unmatched_context=None):
    record_auto_import_unmatched(source_path, clean_title, reason)
    with _constants.AUTO_IMPORT_STATE_LOCK:
        state = _constants.AUTO_IMPORT_FILE_STATE.get(source_path)
        if isinstance(state, dict) and unmatched_context is not None:
            state["unmatched_context"] = unmatched_context
    app_log(f"Auto import left unmatched file in place: {os.path.basename(source_path)} ({reason})", "WARN")
    return source_path


def auto_import_candidate_files(downloads_path):
    try:
        names = os.listdir(downloads_path)
    except OSError as e:
        app_log(f"Auto import cannot read downloads folder: {e}", "ERROR")
        return []

    candidates = []
    for name in names:
        path = os.path.join(downloads_path, name)
        if not os.path.isfile(path):
            continue
        lowered = name.lower()
        if is_download_temp_file(path):
            continue
        if not lowered.endswith(_constants.VIDEO_EXTENSIONS):
            continue
        candidates.append(path)

    return candidates


def is_real_path_inside(base_path, candidate_path):
    if not base_path or not candidate_path:
        return False

    base_real = os.path.normcase(os.path.realpath(os.path.abspath(base_path)))
    candidate_real = os.path.normcase(os.path.realpath(os.path.abspath(candidate_path)))

    try:
        return os.path.commonpath([base_real, candidate_real]) == base_real
    except ValueError:
        return False


def is_valid_auto_import_resolve_source(source_path, settings):
    if not source_path:
        return False

    source_real = os.path.realpath(os.path.abspath(source_path))

    if not os.path.isfile(source_real):
        return False

    if not source_real.lower().endswith(_constants.VIDEO_EXTENSIONS):
        return False

    downloads_path = normalize_library_path(settings.get("auto_import_downloads_path"))
    if downloads_path and os.path.isdir(downloads_path):
        if is_real_path_inside(downloads_path, source_real):
            return True

    for item in settings.get("auto_import_unmatched", []):
        if not isinstance(item, dict):
            continue

        unmatched_path = item.get("source_path")
        if not unmatched_path:
            continue

        unmatched_real = os.path.realpath(os.path.abspath(unmatched_path))
        if os.path.normcase(unmatched_real) == os.path.normcase(source_real):
            return os.path.isfile(unmatched_real)

    return False


def auto_import_scan_once(force_enabled=False, blocking=None):
    if blocking is None:
        blocking = bool(force_enabled)
    if not _constants.AUTO_IMPORT_SCAN_LOCK.acquire(blocking=blocking):
        return {"processed": 0, "moved": 0, "unmatched": 0, "errors": 0}

    try:
        settings = load_settings()

        if not force_enabled and not settings.get("auto_import_enabled"):
            return {"processed": 0, "moved": 0, "unmatched": 0, "errors": 0}

        downloads_path = normalize_library_path(settings.get("auto_import_downloads_path"))
        if not downloads_path or not os.path.isdir(downloads_path):
            if should_log_auto_import(
                "auto_import_settings",
                "invalid_downloads_path",
                downloads_path
            ):
                app_log("Auto import inactive. Downloads folder is invalid.", "WARN")
                debug_log(f"Invalid auto-import downloads folder: {downloads_path}")
            return {"processed": 0, "moved": 0, "unmatched": 0, "errors": 1}

        stable_seconds = settings.get("auto_import_stable_seconds", 60)
        summary = {"processed": 0, "moved": 0, "unmatched": 0, "errors": 0}
        existing_unmatched_paths = {
            item.get("source_path")
            for item in settings.get("auto_import_unmatched", [])
            if isinstance(item, dict) and item.get("source_path")
        }
        mappings_key = tuple(sorted((settings.get("auto_import_mappings") or {}).items()))

        for path in auto_import_candidate_files(downloads_path):
            summary["processed"] += 1
            filename = os.path.basename(path)
            try:
                file_fingerprint = (os.path.getsize(path), os.path.getmtime(path))
            except OSError:
                file_fingerprint = None

            if should_log_auto_import(path, "detected", file_fingerprint):
                debug_log(f"Auto import detected: {filename}")

            if has_related_temp_download(path):
                if should_log_auto_import(path, "temp_wait", file_fingerprint):
                    debug_log(f"Auto import waiting for temp download to finish: {filename}")
                continue

            is_stable, _stable_reason = is_file_stable_for_import(path, stable_seconds)
            if not is_stable:
                continue

            clean_title = normalize_title_for_match(filename)
            target, score, _match_method = resolve_auto_import_target(clean_title, settings)

            try:
                if not target:
                    target = create_auto_import_ongoing_target(clean_title, settings)
                    if target:
                        score = 1

                if target:
                    move_auto_import_file(path, target["path"], clean_title, round(score, 3))
                    summary["moved"] += 1
                else:
                    unmatched_context = (
                        file_fingerprint,
                        clean_title,
                        round(score, 3),
                        bool(settings.get("auto_import_create_ongoing_folders")),
                        mappings_key,
                    )
                    with _constants.AUTO_IMPORT_STATE_LOCK:
                        already_unmatched = (
                            path in existing_unmatched_paths
                            and (_constants.AUTO_IMPORT_FILE_STATE.get(path) or {}).get("unmatched_context") == unmatched_context
                        )
                    if not already_unmatched:
                        reason = f"No confident match for '{clean_title}' (best score {score:.2f})."
                        move_auto_import_to_unmatched(path, clean_title, reason, unmatched_context=unmatched_context)
                        existing_unmatched_paths.add(path)
                        summary["unmatched"] += 1
            except OSError as e:
                summary["errors"] += 1
                record_auto_import_unmatched(path, clean_title, str(e))
                app_log(f"Auto import move error for {filename}: {e}", "ERROR")

        return summary
    finally:
        _constants.AUTO_IMPORT_SCAN_LOCK.release()


def auto_import_worker():
    last_enabled_state = None

    while not is_shutdown_requested():
        sleep_seconds = 5
        try:
            settings = load_settings()
            enabled = settings.get("auto_import_enabled", False)

            if enabled != last_enabled_state:
                state_label = "enabled" if enabled else "disabled"
                app_log(f"Auto import {state_label}.")
                last_enabled_state = enabled

            if enabled:
                auto_import_scan_once(force_enabled=False, blocking=False)
                sleep_seconds = settings.get("auto_import_interval_seconds", 15)
        except Exception as e:
            app_log(f"Auto import worker error: {e}", "ERROR")

        if wait_for_shutdown(max(5, sleep_seconds)):
            break


def start_auto_import_worker():
    if is_shutdown_requested():
        return

    with _constants.AUTO_IMPORT_THREAD_LOCK:
        if _constants.AUTO_IMPORT_THREAD is not None and _constants.AUTO_IMPORT_THREAD.is_alive():
            return

        _constants.AUTO_IMPORT_THREAD = threading.Thread(
            target=auto_import_worker,
            name="auto-import",
            daemon=True
        )
        _constants.AUTO_IMPORT_THREAD.start()


def build_auto_import_overview(settings, anime_folders):
    downloads_path = normalize_library_path(
        settings.get("auto_import_downloads_path", "")
    )
    recent_imports = settings.get("auto_import_recent_imports", [])
    unmatched_items = settings.get("auto_import_unmatched", [])

    overview = {
        "enabled": bool(settings.get("auto_import_enabled")),
        "downloads_path": downloads_path,
        "downloads_exists": bool(downloads_path and os.path.isdir(downloads_path)),
        "destination_root": get_auto_import_target_root(settings) if downloads_path else "",
        "interval_seconds": settings.get("auto_import_interval_seconds", 15),
        "stable_seconds": settings.get("auto_import_stable_seconds", 60),
        "recent_imports": [],
        "unmatched": []
    }

    if isinstance(recent_imports, list):
        for item in recent_imports[:2]:
            if not isinstance(item, dict):
                continue
            overview["recent_imports"].append({
                "filename": item.get("filename") or os.path.basename(item.get("to", "")),
                "source": item.get("from", ""),
                "target": item.get("to", ""),
                "anime": item.get("anime", ""),
                "imported_at": item.get("imported_at", ""),
                "match_score": item.get("match_score")
            })

    if isinstance(unmatched_items, list):
        for index, item in enumerate(unmatched_items[:8]):
            if not isinstance(item, dict):
                continue

            clean_title = item.get("clean_title", "")
            suggested_target, score, match_method = resolve_auto_import_target(clean_title, settings)
            source_path = item.get("source_path", "")
            overview["unmatched"].append({
                "index": index,
                "filename": item.get("filename") or os.path.basename(source_path),
                "source_path": source_path,
                "clean_title": clean_title,
                "reason": item.get("reason", "No confident match."),
                "created_at": item.get("created_at", ""),
                "exists": bool(source_path and os.path.isfile(source_path)),
                "suggested_anime": suggested_target["name"] if suggested_target else "",
                "suggested_path": suggested_target["path"] if suggested_target else "",
                "suggested_score": round(score * 100) if score else 0,
                "match_method": match_method
            })

    return overview


def build_auto_import_mappings_from_pairs(sources, targets):
    return {
        str(source).strip(): str(target).strip()
        for source, target in zip(sources or [], targets or [])
        if str(source).strip() and str(target).strip()
    }


def run_debounced_anime_sync(anime_name):
    current = threading.current_thread()
    with _constants.LIBRARY_SYNC_DEBOUNCE_LOCK:
        _constants.LIBRARY_SYNC_ACTIVE_THREADS.add(current)

    try:
        if is_shutdown_requested():
            return
        result = sync_anime_to_db(anime_name, trigger_label=f"Watchdog sync for {anime_name}")
        if isinstance(result, dict) and result.get("skipped") and result.get("queued"):
            debug_log(f"Watchdog sync deferred into pending queue: {anime_name}")
        else:
            debug_log(f"Watchdog sync completed: {anime_name}")
    except Exception as e:
        app_log(f"Watchdog sync failed: {anime_name}: {e}", "ERROR")
    finally:
        with _constants.LIBRARY_SYNC_DEBOUNCE_LOCK:
            _constants.LIBRARY_SYNC_ACTIVE_THREADS.discard(current)
            if _constants.LIBRARY_SYNC_TIMERS.get(anime_name) is current:
                _constants.LIBRARY_SYNC_TIMERS.pop(anime_name, None)


_DEBOUNCE_READY = threading.Condition(_constants.LIBRARY_SYNC_DEBOUNCE_LOCK)
_DEBOUNCE_THREAD = None
_DEBOUNCE_MAX_TITLES = 256


def _run_debounce_scheduler():
    global _DEBOUNCE_THREAD
    current = threading.current_thread()
    with _DEBOUNCE_READY:
        _constants.LIBRARY_SYNC_ACTIVE_THREADS.add(current)
    try:
        while True:
            with _DEBOUNCE_READY:
                deadlines = _constants.LIBRARY_SYNC_TIMERS
                if is_shutdown_requested() or not deadlines:
                    _DEBOUNCE_THREAD = None
                    return
                name = min(deadlines, key=deadlines.get)
                remaining = deadlines[name] - time.monotonic()
                if remaining > 0:
                    _DEBOUNCE_READY.wait(min(remaining, 0.2))
                    continue
                deadlines.pop(name)
            try:
                sync_anime_to_db(name, trigger_label=f"Watchdog sync for {name}")
            except Exception as error:
                app_log(f"Watchdog sync failed: {name}: {error}", "ERROR")
    finally:
        with _DEBOUNCE_READY:
            if _DEBOUNCE_THREAD is current:
                _DEBOUNCE_THREAD = None
            _constants.LIBRARY_SYNC_ACTIVE_THREADS.discard(current)


def queue_anime_sync(anime_name):
    global _DEBOUNCE_THREAD
    if not anime_name or is_shutdown_requested():
        return False
    with _DEBOUNCE_READY:
        deadlines = _constants.LIBRARY_SYNC_TIMERS
        if is_shutdown_requested() or (anime_name not in deadlines and len(deadlines) >= _DEBOUNCE_MAX_TITLES):
            # Periodic full sync recovers events beyond the burst limit.
            return False
        deadlines[anime_name] = time.monotonic() + _constants.LIBRARY_SYNC_DEBOUNCE_SECONDS
        if _DEBOUNCE_THREAD is None:
            _DEBOUNCE_THREAD = threading.Thread(target=_run_debounce_scheduler, daemon=True, name="watchdog-debounce")
            try:
                _DEBOUNCE_THREAD.start()
            except RuntimeError:
                _DEBOUNCE_THREAD = None
                deadlines.pop(anime_name, None)
                return False
        _DEBOUNCE_READY.notify()
        return True


def _clear_debounced_syncs():
    with _DEBOUNCE_READY:
        _constants.LIBRARY_SYNC_TIMERS.clear()
        _DEBOUNCE_READY.notify_all()


class LibraryHandler(FileSystemEventHandler):
    def process_event(self, event_path):
        if is_shutdown_requested():
            return

        clear_media_path_cache()
        event_real = os.path.realpath(os.path.abspath(event_path))
        event_norm = os.path.normcase(event_real)

        movie_path = normalize_library_path(_constants.MOVIE_PATH)
        if movie_path:
            try:
                movie_norm = os.path.normcase(os.path.realpath(os.path.abspath(movie_path)))
                if os.path.commonpath([movie_norm, event_norm]) == movie_norm:
                    return
            except ValueError:
                pass

        for base in get_valid_anime_paths():
            try:
                base_real = os.path.realpath(os.path.abspath(base))
                base_norm = os.path.normcase(base_real)
                if os.path.commonpath([base_norm, event_norm]) != base_norm:
                    continue

                relative = os.path.relpath(event_real, base_real)
                if relative in {".", ""}:
                    return
                parts = relative.split(os.sep)
                if parts and parts[0] not in {".", ""}:
                    queue_anime_sync(parts[0])
                    return
            except ValueError:
                continue

        debug_log(f"Watchdog event for {event_real} did not resolve to a specific anime; skipping synchronous full sync.")

    def on_created(self, event):
        self.process_event(event.src_path)

    def on_deleted(self, event):
        self.process_event(event.src_path)

    def on_moved(self, event):
        self.process_event(event.src_path)
        self.process_event(event.dest_path)

    def on_modified(self, event):
        if event.is_directory:
            self.process_event(event.src_path)
        elif any(event.src_path.lower().endswith(ext) for ext in _constants.VIDEO_EXTENSIONS):
            self.process_event(event.src_path)


def start_scanner():
    """Start the watchdog observer and defer initial full library sync to let the desktop UI boot cleanly."""
    reconfigure_library_observer()

    # Grace period: allow UI, Flask server, and WebView2 window to render without CPU/GIL lockup
    if not wait_for_shutdown(2):
        app_log("Performing initial full library sync...")
        try:
            sync_all_library("Initial library sync")
            app_log("Initial full library sync complete.")
        except Exception as e:
            app_log(f"Initial full library sync failed: {e}", "ERROR")
    try:
        while not wait_for_shutdown(1):
            pass
    except KeyboardInterrupt:
        stop_library_observer()
    finally:
        stop_library_observer()


def stop_library_observer(timeout=5):
    with _constants.LIBRARY_SYNC_PENDING_LOCK:
        _constants.LIBRARY_SYNC_PENDING_ANIMES.clear()

    with _constants.LIBRARY_OBSERVER_LOCK:
        if _constants.LIBRARY_OBSERVER is None:
            _clear_debounced_syncs()
            return

        _constants.LIBRARY_OBSERVER.stop()
        _constants.LIBRARY_OBSERVER.join(timeout=timeout)
        _constants.LIBRARY_OBSERVER = None

    _clear_debounced_syncs()


def reconfigure_library_observer(*, strict=False):
    if is_shutdown_requested():
        stop_library_observer()
        return

    with _constants.LIBRARY_OBSERVER_LOCK:
        if _constants.LIBRARY_OBSERVER is not None:
            _constants.LIBRARY_OBSERVER.stop()
            _constants.LIBRARY_OBSERVER.join(timeout=5)
            _constants.LIBRARY_OBSERVER = None
            _clear_debounced_syncs()

        valid_paths = get_valid_anime_paths()
        if not valid_paths:
            app_log("Watchdog inactive. No valid anime folders configured.", "WARN")
            return

        observer = Observer()
        handler = LibraryHandler()
        scheduled = 0
        for path in valid_paths:
            try:
                observer.schedule(handler, path, recursive=True)
                scheduled += 1
                debug_log(f"Monitoring folder: {path}")
            except Exception as e:
                app_log(f"Watchdog failed to monitor {path}: {e}", "WARN")
                if strict:
                    raise

        if scheduled == 0:
            app_log("Watchdog inactive. Could not monitor any anime folders.", "WARN")
            return

        try:
            observer.start()
            _constants.LIBRARY_OBSERVER = observer
        except Exception as e:
            app_log(f"Watchdog observer failed to start: {e}", "ERROR")
            try:
                observer.stop()
                observer.join(timeout=2)
            except Exception:
                pass
            if strict:
                raise


def periodic_sync_task(interval_seconds=900):
    """Melakukan sinkronisasi penuh secara berkala sebagai pengaman."""
    while not is_shutdown_requested():
        if wait_for_shutdown(interval_seconds):
            break
        try:
            debug_log("Performing periodic full library sync...")
            sync_all_library("Periodic library sync")
            debug_log("Periodic full library sync complete.")
        except Exception as e:
            app_log(f"Periodic sync failed: {e}", "ERROR")

        try:
            from anibase.integrations.mal import flush_pending_scrobbles
            flush_pending_scrobbles()
        except Exception as e:
            debug_log(f"Periodic MAL scrobble flush failed: {e}")


def get_auto_import_thread():
    with _constants.AUTO_IMPORT_THREAD_LOCK:
        return _constants.AUTO_IMPORT_THREAD


def join_thread_with_timeout(thread, timeout, label):
    if thread is None:
        return True

    thread.join(timeout=max(0, timeout or 0))
    if thread.is_alive():
        app_log(f"Shutdown timed out waiting for {label}.", "WARN")
        return False

    return True


def join_background_workers(threads=None, timeout=5):
    from anibase.background import join_background_jobs
    from anibase.integrations.discord import discord_threads_for_shutdown
    from anibase.player import player_monitor_for_shutdown

    request_shutdown()
    deadline = time.monotonic() + max(0, timeout)
    stop_library_observer(timeout=max(0, deadline - time.monotonic()))
    monitor, rpc_worker = discord_threads_for_shutdown()
    workers = {
        **(threads or {}), "auto-import": get_auto_import_thread(),
        "discord-presence": monitor, "discord-ipc": rpc_worker,
        "external-player-monitor": player_monitor_for_shutdown(),
    }
    with _constants.LIBRARY_SYNC_DEBOUNCE_LOCK:
        for index, thread in enumerate(_constants.LIBRARY_SYNC_ACTIVE_THREADS, 1):
            workers[f"watchdog-sync-{index}"] = thread

    all_stopped = True
    for label, thread in workers.items():
        if thread is not threading.current_thread():
            all_stopped = join_thread_with_timeout(thread, max(0, deadline - time.monotonic()), label) and all_stopped
    all_stopped = join_background_jobs(deadline) and all_stopped

    try:
        from anibase.watch import flush_pending_watch_json_backups
        flush_pending_watch_json_backups()
    except Exception:
        pass

    from anibase.metadata import shutdown_metadata_image_executor
    all_stopped = shutdown_metadata_image_executor(wait=False, deadline=deadline) and all_stopped

    return all_stopped


def should_start_background_workers(debug_enabled=False):
    if debug_enabled and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return False
    return True
