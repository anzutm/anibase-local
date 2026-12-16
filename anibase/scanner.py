# anibase/scanner.py
"""Library scanner, path inspection, cache cleanup, and library database synchronization."""

import os
import re
import json
import time
import shutil
import hashlib
import threading
from datetime import datetime

import anibase.constants as _constants
from anibase.logging import app_log, debug_log
from anibase.utils import (
    normalize_library_path,
    is_resolved_path_inside,
    safe_cache_name,
    safe_join_media_path,
    load_json_dict_if_exists,
    is_shutdown_requested,
    wait_for_shutdown,
    get_active_cache_dir,
    get_protected_cache_files,
)
from anibase.db import (
    db_connection,
    count_library_rows,
    sync_anime_fts,
    sync_anime_fts_batch,
    delete_anime_fts,
    delete_anime_related_rows,
)
from anibase.watch import (
    load_history_data,
    load_watch_status,
    cleanup_watch_data_for_anime,
)
from anibase.metadata import (
    get_cached_anilist_info,
    get_cached_metadata_only,
    remove_anilist_mapping,
    remove_episode_display_overrides,
)


PROTECTED_SUBTITLE_CACHE_DIRS = frozenset({"movies", "ass-v1", "_fonts"})


def cleanup_orphan_subtitle_fonts(summary=None):
    """Remove pooled ASS fonts in SUBTITLE_CACHE/_fonts no longer referenced by any manifest.json."""
    summary = summary or make_cache_cleanup_summary()
    pool_dir = os.path.join(_constants.SUBTITLE_CACHE, "_fonts")
    if not os.path.isdir(pool_dir):
        return summary

    referenced = set()
    for root, _, files in os.walk(_constants.SUBTITLE_CACHE):
        if os.path.realpath(root) == os.path.realpath(pool_dir):
            continue
        if "manifest.json" not in files:
            continue
        manifest_path = os.path.join(root, "manifest.json")
        try:
            with open(manifest_path, "r", encoding="utf-8") as handle:
                manifest = json.load(handle)
            font_map = manifest.get("font_map") if isinstance(manifest, dict) else None
            if isinstance(font_map, dict):
                for pooled_name in font_map.values():
                    if pooled_name:
                        referenced.add(str(pooled_name))
        except (OSError, ValueError, TypeError):
            continue

    for font_name in os.listdir(pool_dir):
        if font_name in referenced:
            continue
        font_path = os.path.join(pool_dir, font_name)
        if os.path.isfile(font_path):
            remove_cache_file_if_safe(summary, font_path, f"subtitles/_fonts/{font_name}")
    return summary
_POSIX_MOUNT_PREFIXES = ("/run/media", "/mnt", "/media", "/Volumes")
_IGNORED_FSTAB_TARGETS = frozenset({
    "/",
    "/boot",
    "/boot/efi",
    "/home",
    "/tmp",
    "/var",
    "/usr",
    "/proc",
    "/sys",
    "/dev",
    "/run",
    "none",
    "swap",
})


def get_valid_anime_paths():
    valid_paths = []
    base_paths = _constants.ANIME_PATHS
    if not base_paths:
        try:
            from anibase.settings import load_settings, get_settings_library_paths
            base_paths = get_settings_library_paths(load_settings())
        except Exception:
            base_paths = []
    for base_path in base_paths:
        normalized_path = normalize_library_path(base_path)
        if normalized_path and os.path.isdir(normalized_path):
            valid_paths.append(normalized_path)
    return valid_paths


def get_configured_anime_paths():
    configured_paths = []
    seen_paths = set()
    base_paths = _constants.ANIME_PATHS
    if not base_paths:
        try:
            from anibase.settings import load_settings, get_settings_library_paths
            base_paths = get_settings_library_paths(load_settings())
        except Exception:
            base_paths = []
    for path in base_paths:
        normalized_path = normalize_library_path(path)
        if not normalized_path:
            continue
        path_key = os.path.normcase(normalized_path)
        if path_key in seen_paths:
            continue
        seen_paths.add(path_key)
        configured_paths.append(normalized_path)
    return configured_paths


def _read_fstab_mount_targets():
    if os.name == "nt":
        return ()
    fstab_path = "/etc/fstab"
    if not os.path.isfile(fstab_path):
        return ()
    targets = []
    try:
        with open(fstab_path, "r", encoding="utf-8", errors="ignore") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split()
                if len(parts) < 2:
                    continue
                target = parts[1].replace("\\040", " ").rstrip("/") or "/"
                if target in _IGNORED_FSTAB_TARGETS or not target.startswith("/"):
                    continue
                targets.append(target)
    except OSError:
        return ()
    return tuple(targets)


def is_likely_unmounted_mountpoint(path):
    """Detect POSIX empty directories sitting under an unmounted mountpoint."""
    if os.name == "nt" or not path:
        return False

    abs_path = os.path.abspath(path)
    norm_path = abs_path.rstrip("/") or "/"

    for prefix in _POSIX_MOUNT_PREFIXES:
        if norm_path.startswith(prefix + "/"):
            rel_parts = [p for p in norm_path[len(prefix):].split("/") if p]
            current = prefix
            mounted = False
            for part in rel_parts:
                current = os.path.join(current, part)
                try:
                    if os.path.ismount(current):
                        mounted = True
                        break
                except OSError:
                    continue
            if not mounted:
                return True
            break

    for target in _read_fstab_mount_targets():
        if norm_path == target or norm_path.startswith(target + "/"):
            try:
                if not os.path.ismount(target):
                    return True
            except OSError:
                return True

    return False


def collect_library_scan_roots(configured_paths):
    scan_roots = []
    failed_roots = []
    for base_path in configured_paths:
        if not os.path.isdir(base_path):
            failed_roots.append({
                "path": base_path,
                "reason": "folder is not available"
            })
            continue
        try:
            entries = os.listdir(base_path)
        except OSError as e:
            failed_roots.append({
                "path": base_path,
                "reason": str(e)
            })
            continue
        if not entries and is_likely_unmounted_mountpoint(base_path):
            failed_roots.append({
                "path": base_path,
                "reason": "mountpoint is empty and appears unmounted"
            })
            continue
        scan_roots.append({
            "path": base_path,
            "entries": entries
        })
    return scan_roots, failed_roots


def is_configured_movie_folder(path):
    movie_path = normalize_library_path(_constants.MOVIE_PATH)
    candidate = normalize_library_path(path)
    if not movie_path or not candidate:
        return False
    return os.path.normcase(candidate) == os.path.normcase(movie_path)


def is_anime_library_folder(path):
    if not os.path.isdir(path):
        return False
    folder_name = os.path.basename(os.path.normpath(path))
    if folder_name.lower() == "_unmatched downloads":
        return False
    return not is_configured_movie_folder(path)


def is_configured_movie_folder_name(folder_name):
    if not folder_name:
        return False
    for base_path in get_valid_anime_paths():
        if is_configured_movie_folder(os.path.join(base_path, folder_name)):
            return True
    return False


def get_existing_anime_names():
    existing_names = set()
    for base_path in get_valid_anime_paths():
        try:
            for name in os.listdir(base_path):
                full_path = os.path.join(base_path, name)
                if is_anime_library_folder(full_path):
                    existing_names.add(name)
        except OSError:
            continue
    return existing_names


def _resolve_anime_path(anime_name):
    if (
        not isinstance(anime_name, str)
        or not anime_name
        or anime_name in {".", ".."}
        or "\x00" in anime_name
        or "/" in anime_name
        or "\\" in anime_name
        or os.path.isabs(anime_name)
        or re.match(r"^[a-zA-Z]:", anime_name)
    ):
        return None

    for base_path in get_valid_anime_paths():
        base_real = os.path.realpath(os.path.abspath(base_path))
        anime_path = os.path.realpath(
            os.path.abspath(
                os.path.join(base_real, anime_name)
            )
        )
        if (
            not is_resolved_path_inside(base_real, anime_path)
            or os.path.normcase(os.path.dirname(anime_path)) != os.path.normcase(base_real)
        ):
            continue
        if is_anime_library_folder(anime_path):
            return anime_path
    return None


def find_anime_path(anime_name):
    return _resolve_anime_path(anime_name)


def clear_media_path_cache():
    """Compatibility hook for callers that previously invalidated path lookups."""


def find_media_path(library_name):
    if library_name == "Movies":
        if _constants.MOVIE_PATH and os.path.isdir(_constants.MOVIE_PATH):
            return _constants.MOVIE_PATH
        return None
    return find_anime_path(library_name)


def get_anime_folder_index():
    folders = []
    for base_path in get_valid_anime_paths():
        try:
            for name in os.listdir(base_path):
                full_path = os.path.join(base_path, name)
                if is_anime_library_folder(full_path):
                    folders.append({
                        "name": name,
                        "path": full_path,
                        "base_path": base_path
                    })
        except OSError:
            continue
    return folders


def is_path_inside_cache(path):
    cache_root = get_active_cache_dir()
    candidate = os.path.abspath(path)
    try:
        return os.path.commonpath([cache_root, candidate]) == cache_root
    except ValueError:
        return False


def is_protected_cache_file(path):
    candidate = os.path.abspath(path)
    if candidate in get_protected_cache_files():
        return True
    cache_root = get_active_cache_dir()
    try:
        if os.path.commonpath([cache_root, candidate]) != cache_root:
            return False
    except ValueError:
        return False
    filename = os.path.basename(candidate)
    return (
        filename.startswith("watch_history.json.")
        or filename.startswith("watch_status.json.")
        or filename.startswith(".watch_history.json.tmp-")
        or filename.startswith(".watch_status.json.tmp-")
        or filename.startswith("library.db-")
    )


def make_cache_cleanup_summary():
    return {
        "removed_files": 0,
        "removed_dirs": 0,
        "removed_watch_entries": 0,
        "skipped": 0,
        "failed": 0,
        "details": []
    }


def remove_cache_file_if_safe(summary, path, label):
    if is_protected_cache_file(path):
        summary["skipped"] += 1
        summary["details"].append(f"Skipped protected cache file: {label}")
        debug_log(f"Cache cleanup skipped protected file: {path}")
        return
    if not is_path_inside_cache(path) or not os.path.isfile(path):
        summary["skipped"] += 1
        summary["details"].append(f"Skipped unsafe file: {label}")
        return
    try:
        os.remove(path)
        summary["removed_files"] += 1
        summary["details"].append(f"Removed file: {label}")
    except OSError as e:
        summary["skipped"] += 1
        summary["failed"] = summary.get("failed", 0) + 1
        summary["details"].append(f"Skipped file {label}: {e}")


def remove_cache_dir_if_safe(summary, path, label):
    if not is_path_inside_cache(path) or not os.path.isdir(path):
        summary["skipped"] += 1
        summary["details"].append(f"Skipped unsafe folder: {label}")
        return
    try:
        shutil.rmtree(path)
        summary["removed_dirs"] += 1
        summary["details"].append(f"Removed folder: {label}")
    except OSError as e:
        summary["skipped"] += 1
        summary["failed"] = summary.get("failed", 0) + 1
        summary["details"].append(f"Skipped folder {label}: {e}")


def add_thumbnail_candidate_paths(candidates, anime_name, episode):
    if not anime_name or not episode:
        return
    normalized_episode = str(episode).replace("/", os.sep).replace("\\", os.sep)
    for base_path in get_valid_anime_paths():
        candidates.add(os.path.abspath(os.path.join(base_path, anime_name, normalized_episode)))


def _build_safe_variants_lower(name):
    safe = safe_cache_name(name)
    if not safe:
        return set()
    low = safe.lower()
    return {
        low,
        low.replace(" ", "_"),
        low.replace("_", " "),
    }


def _get_other_anime_variants_lower(exclude_variants_lower):
    other_names = set(get_existing_anime_names())
    try:
        if os.path.isfile(_constants.DB_PATH):
            with db_connection() as conn:
                for row in conn.execute("SELECT name FROM anime_library"):
                    if row and row[0]:
                        other_names.add(row[0])
    except Exception:
        pass

    other_variants = set()
    for name in other_names:
        variants = _build_safe_variants_lower(name)
        if not variants or (variants & exclude_variants_lower):
            continue
        other_variants.update(variants)
    return other_variants


def _longest_prefix_match_len(stem_lower, variants_lower, allow_dot=False):
    best = 0
    for variant in variants_lower:
        if (
            stem_lower == variant
            or stem_lower.startswith(f"{variant}_")
            or (allow_dot and stem_lower.startswith(f"{variant}."))
        ):
            if len(variant) > best:
                best = len(variant)
    return best


def _matches_target_without_other_owner(
    stem_lower,
    target_variants_lower,
    other_variants_lower,
    allow_dot=False,
):
    target_len = _longest_prefix_match_len(stem_lower, target_variants_lower, allow_dot=allow_dot)
    if target_len == 0:
        return False
    other_len = _longest_prefix_match_len(stem_lower, other_variants_lower, allow_dot=allow_dot)
    return target_len >= other_len


def collect_cached_episode_candidates(anime_name, safe_name, other_variants_lower=None):
    candidates = set()
    target_variants_lower = _build_safe_variants_lower(anime_name)
    if other_variants_lower is None:
        other_variants_lower = _get_other_anime_variants_lower(target_variants_lower)

    history = load_history_data()
    for history_key, data in history.items():
        if not isinstance(data, dict):
            continue
        media_name = data.get("media_name") or history_key
        if media_name == anime_name or safe_cache_name(media_name) == safe_name:
            add_thumbnail_candidate_paths(candidates, anime_name, data.get("episode"))

    status_data = load_watch_status()
    for status_key, episodes in status_data.items():
        if status_key != anime_name and safe_cache_name(status_key) != safe_name:
            continue
        if not isinstance(episodes, dict):
            continue
        for episode in episodes.keys():
            add_thumbnail_candidate_paths(candidates, anime_name, episode)

    if os.path.isdir(_constants.EPISODE_CACHE):
        for filename in os.listdir(_constants.EPISODE_CACHE):
            if not filename.lower().endswith(".json"):
                continue
            stem = os.path.splitext(filename)[0]
            stem_lower = stem.lower()
            if not _matches_target_without_other_owner(
                stem_lower,
                target_variants_lower,
                other_variants_lower,
                allow_dot=False,
            ):
                continue
            season_name = None
            matched_prefix_len = _longest_prefix_match_len(stem_lower, target_variants_lower, allow_dot=False)
            if len(stem) > matched_prefix_len and stem[matched_prefix_len:matched_prefix_len + 1] == "_":
                season_name = stem[matched_prefix_len + 1:].replace("_", os.sep)
            cache_data = load_json_dict_if_exists(os.path.join(_constants.EPISODE_CACHE, filename))
            for episode_file in cache_data.keys():
                add_thumbnail_candidate_paths(candidates, anime_name, episode_file)
                if season_name:
                    add_thumbnail_candidate_paths(
                        candidates,
                        anime_name,
                        os.path.join(season_name, episode_file)
                    )
    return candidates


def cleanup_thumbnails_for_video_paths(video_paths, summary, thumbnail_cache_dir=None):
    thumb_root = thumbnail_cache_dir or _constants.THUMBNAIL_CACHE
    for video_path in video_paths:
        if not video_path:
            continue
        stem = hashlib.md5(video_path.encode("utf-8")).hexdigest()
        candidate_files = (
            stem + ".jpg",
            stem + "_v2.jpg",
            *(f"{stem}_hero_v2_s{slot}.jpg" for slot in range(4)),
        )
        for filename in candidate_files:
            thumbnail_path = os.path.join(thumb_root, filename)
            if os.path.isfile(thumbnail_path):
                remove_cache_file_if_safe(summary, thumbnail_path, f"thumbnails/{filename}")
        preview_path = os.path.join(thumb_root, "seek", stem)
        if os.path.isdir(preview_path):
            remove_cache_dir_if_safe(summary, preview_path, f"thumbnails/seek/{stem}")


def cleanup_anime_cache(anime_name, summary=None, include_watch_data=False):
    summary = summary or make_cache_cleanup_summary()
    safe_name = safe_cache_name(anime_name)
    if not safe_name:
        summary["skipped"] += 1
        summary["details"].append("Skipped anime cache cleanup because anime name is empty.")
        return summary

    safe_name_variants_lower = _build_safe_variants_lower(anime_name)
    other_variants_lower = _get_other_anime_variants_lower(safe_name_variants_lower)
    thumbnail_candidates = collect_cached_episode_candidates(
        anime_name,
        safe_name,
        other_variants_lower=other_variants_lower,
    )

    # 1. Posters & Banners (hapus semua format ekstensi gambar dan variasi spasi/underscore)
    for cache_dir, label in (
        (_constants.POSTER_CACHE, "posters"),
        (_constants.BANNER_CACHE, "banners"),
    ):
        if os.path.isdir(cache_dir):
            for filename in os.listdir(cache_dir):
                stem, ext = os.path.splitext(filename)
                if ext.lower() in (".jpg", ".jpeg", ".png", ".webp") and stem.lower() in safe_name_variants_lower:
                    remove_cache_file_if_safe(
                        summary,
                        os.path.join(cache_dir, filename),
                        f"{label}/{filename}"
                    )

    # 2. Metadata cache
    if os.path.isdir(_constants.METADATA_CACHE):
        for filename in os.listdir(_constants.METADATA_CACHE):
            stem, ext = os.path.splitext(filename)
            if ext.lower() == ".json" and stem.lower() in safe_name_variants_lower:
                remove_cache_file_if_safe(
                    summary,
                    os.path.join(_constants.METADATA_CACHE, filename),
                    f"metadata/{filename}"
                )

    # 3. Characters folder
    if os.path.isdir(_constants.CHARACTER_CACHE):
        for folder in os.listdir(_constants.CHARACTER_CACHE):
            if folder.lower() in safe_name_variants_lower:
                remove_cache_dir_if_safe(
                    summary,
                    os.path.join(_constants.CHARACTER_CACHE, folder),
                    f"characters/{folder}"
                )

    # 4. Subtitles (Pembersihan menyeluruh seluruh subtitle anime)
    if os.path.isdir(_constants.SUBTITLE_CACHE):
        for folder in os.listdir(_constants.SUBTITLE_CACHE):
            if folder.lower() in PROTECTED_SUBTITLE_CACHE_DIRS:
                continue
            folder_path = os.path.join(_constants.SUBTITLE_CACHE, folder)
            if os.path.isdir(folder_path):
                if folder.lower() in safe_name_variants_lower:
                    remove_cache_dir_if_safe(summary, folder_path, f"subtitles/{folder}")
            elif os.path.isfile(folder_path):
                stem_lower = os.path.splitext(folder)[0].lower()
                if _matches_target_without_other_owner(
                    stem_lower,
                    safe_name_variants_lower,
                    other_variants_lower,
                    allow_dot=True,
                ):
                    remove_cache_file_if_safe(summary, folder_path, f"subtitles/{folder}")

    # 4c. Jika anime Movies: bersihkan file di CACHE_DIR/Movies dan SUBTITLE_CACHE/Movies
    for movie_cache_dir in (
        os.path.join(_constants.CACHE_DIR, "Movies"),
        os.path.join(_constants.SUBTITLE_CACHE, "Movies"),
    ):
        if os.path.isdir(movie_cache_dir):
            for filename in os.listdir(movie_cache_dir):
                stem_lower = os.path.splitext(filename)[0].lower()
                if _matches_target_without_other_owner(
                    stem_lower,
                    safe_name_variants_lower,
                    other_variants_lower,
                    allow_dot=True,
                ):
                    remove_cache_file_if_safe(
                        summary,
                        os.path.join(movie_cache_dir, filename),
                        f"movies/{filename}"
                    )
    cleanup_orphan_subtitle_fonts(summary)

    # 5. Episode cache JSON
    if os.path.isdir(_constants.EPISODE_CACHE):
        for filename in os.listdir(_constants.EPISODE_CACHE):
            if not filename.lower().endswith(".json"):
                continue
            stem = os.path.splitext(filename)[0]
            stem_lower = stem.lower()
            if _matches_target_without_other_owner(
                stem_lower,
                safe_name_variants_lower,
                other_variants_lower,
                allow_dot=False,
            ):
                remove_cache_file_if_safe(
                    summary,
                    os.path.join(_constants.EPISODE_CACHE, filename),
                    f"episodes/{filename}"
                )

    # 6. Thumbnails & Seek Previews
    cleanup_thumbnails_for_video_paths(thumbnail_candidates, summary)

    # 7. Watch data jika diminta
    if include_watch_data:
        cleanup_watch_data_for_anime(anime_name, safe_name, summary)
    return summary


def clean_stale_temp_files(summary=None):
    """Membersihkan berkas-berkas sementara di TEMP_DIR yang sudah usang (> 1 jam)."""
    summary = summary or make_cache_cleanup_summary()
    if not os.path.isdir(_constants.TEMP_DIR):
        return summary

    now = time.time()
    try:
        for fname in os.listdir(_constants.TEMP_DIR):
            fpath = os.path.join(_constants.TEMP_DIR, fname)
            if os.path.isfile(fpath):
                try:
                    if now - os.path.getmtime(fpath) > 3600:
                        os.remove(fpath)
                        summary["removed_files"] += 1
                        summary["details"].append(f"Removed stale temp file: {fname}")
                except OSError:
                    pass
    except OSError:
        pass
    return summary


def cleanup_all_subtitles_cache(summary=None):
    """Menghapus SEMUA cache subtitle di SUBTITLE_CACHE untuk ekstraksi ulang yang bersih."""
    summary = summary or make_cache_cleanup_summary()
    if not os.path.isdir(_constants.SUBTITLE_CACHE):
        return summary

    for name in os.listdir(_constants.SUBTITLE_CACHE):
        path = os.path.join(_constants.SUBTITLE_CACHE, name)
        if os.path.isdir(path):
            remove_cache_dir_if_safe(summary, path, f"subtitles/{name}")
        elif os.path.isfile(path):
            remove_cache_file_if_safe(summary, path, f"subtitles/{name}")

    return summary


def cleanup_all_thumbnails_cache(summary=None):
    """Menghapus SEMUA thumbnail dan seek preview untuk di-regenerate ulang."""
    summary = summary or make_cache_cleanup_summary()
    if not os.path.isdir(_constants.THUMBNAIL_CACHE):
        return summary

    for name in os.listdir(_constants.THUMBNAIL_CACHE):
        path = os.path.join(_constants.THUMBNAIL_CACHE, name)
        if os.path.isdir(path):
            remove_cache_dir_if_safe(summary, path, f"thumbnails/{name}")
        elif os.path.isfile(path):
            remove_cache_file_if_safe(summary, path, f"thumbnails/{name}")

    return summary


def optimize_database():
    from anibase.db import db_connection, is_sqlite_busy

    busy = {"ok": False, "retryable": True, "error": "Database is busy. Try again shortly."}
    if not _constants.LIBRARY_SYNC_LOCK.acquire(blocking=False):
        return busy
    try:
        if not _constants.WATCH_DATA_LOCK.acquire(blocking=False):
            return busy
        try:
            with db_connection(timeout=0.3) as conn:
                conn.execute("VACUUM")
                conn.execute("ANALYZE")
            return {"ok": True, "message": "SQLite database optimized and compacted (VACUUM & ANALYZE complete)."}
        finally:
            _constants.WATCH_DATA_LOCK.release()
    except Exception as error:
        app_log(f"Database optimization failed: {error}", "WARN")
        return busy if is_sqlite_busy(error) else {"ok": False, "error": "Database optimization failed."}
    finally:
        _constants.LIBRARY_SYNC_LOCK.release()


def get_path_size_bytes(path):
    if not path or not os.path.exists(path):
        return 0
    if os.path.isfile(path):
        try:
            return os.path.getsize(path)
        except OSError:
            return 0
    total = 0
    try:
        for root, _, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    total += os.path.getsize(fp)
                except OSError:
                    pass
    except OSError:
        pass
    return total


def format_size_bytes(num_bytes):
    if num_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    unit_index = 0
    size = float(num_bytes)
    while size >= 1024.0 and unit_index < len(units) - 1:
        size /= 1024.0
        unit_index += 1
    if unit_index == 0:
        return f"{int(size)} B"
    return f"{size:.1f} {units[unit_index]}"


def get_cache_size_breakdown():
    posters = get_path_size_bytes(_constants.POSTER_CACHE) + get_path_size_bytes(_constants.BANNER_CACHE)
    thumbnails = get_path_size_bytes(_constants.THUMBNAIL_CACHE)
    subtitles = get_path_size_bytes(_constants.SUBTITLE_CACHE)
    metadata = (
        get_path_size_bytes(_constants.METADATA_CACHE)
        + get_path_size_bytes(_constants.CHARACTER_CACHE)
        + get_path_size_bytes(_constants.SEIYUU_CACHE)
        + get_path_size_bytes(_constants.EPISODE_CACHE)
        + get_path_size_bytes(_constants.IMAGE_PROXY_CACHE)
        + get_path_size_bytes(_constants.ANISKIP_CACHE)
    )
    database = get_path_size_bytes(_constants.DB_PATH)
    total = posters + thumbnails + subtitles + metadata

    return {
        "posters": {"bytes": posters, "formatted": format_size_bytes(posters)},
        "thumbnails": {"bytes": thumbnails, "formatted": format_size_bytes(thumbnails)},
        "subtitles": {"bytes": subtitles, "formatted": format_size_bytes(subtitles)},
        "metadata": {"bytes": metadata, "formatted": format_size_bytes(metadata)},
        "database": {"bytes": database, "formatted": format_size_bytes(database)},
        "total": {"bytes": total, "formatted": format_size_bytes(total)},
    }


def cleanup_orphan_cache():
    summary = make_cache_cleanup_summary()
    existing_anime_names = get_existing_anime_names()
    existing_safe_names = {
        safe_cache_name(name)
        for name in existing_anime_names
    }
    existing_safe_variants_lower = set()
    for name in existing_anime_names:
        s = safe_cache_name(name)
        existing_safe_variants_lower.add(s.lower())
        existing_safe_variants_lower.add(s.lower().replace(" ", "_"))
        existing_safe_variants_lower.add(s.lower().replace("_", " "))

    configured_paths = get_configured_anime_paths()
    scan_roots, failed_roots = collect_library_scan_roots(configured_paths)
    available_base_paths = [root["path"] for root in scan_roots]
    if not available_base_paths:
        summary["skipped"] += 1
        summary["details"].append(
            "Skipped cleanup because no configured anime folders are available."
        )
        return summary
    if failed_roots:
        root_list = "; ".join(
            f"{item['path']} ({item['reason']})"
            for item in failed_roots
        )
        summary["skipped"] += 1
        summary["details"].append(
            f"Skipped cleanup because not every configured anime folder is available: {root_list}"
        )
        app_log(
            f"Orphan cache cleanup skipped because not every configured library root is safely scannable: {root_list}",
            "WARN"
        )
        return summary

    def clean_named_files(cache_dir, label):
        if not os.path.isdir(cache_dir):
            summary["skipped"] += 1
            summary["details"].append(f"Skipped missing cache folder: {label}")
            return
        for filename in os.listdir(cache_dir):
            path = os.path.join(cache_dir, filename)
            if not os.path.isfile(path):
                summary["skipped"] += 1
                continue
            stem, _ = os.path.splitext(filename)
            if stem.lower() not in existing_safe_variants_lower:
                remove_cache_file_if_safe(summary, path, f"{label}/{filename}")

    def clean_named_dirs(cache_dir, label):
        if not os.path.isdir(cache_dir):
            summary["skipped"] += 1
            summary["details"].append(f"Skipped missing cache folder: {label}")
            return
        for folder_name in os.listdir(cache_dir):
            path = os.path.join(cache_dir, folder_name)
            if not os.path.isdir(path):
                summary["skipped"] += 1
                continue
            if folder_name.lower() not in existing_safe_variants_lower:
                remove_cache_dir_if_safe(summary, path, f"{label}/{folder_name}")

    def clean_orphan_subtitles():
        if not os.path.isdir(_constants.SUBTITLE_CACHE):
            summary["skipped"] += 1
            summary["details"].append("Skipped missing cache folder: subtitles")
            return

        for item_name in os.listdir(_constants.SUBTITLE_CACHE):
            item_path = os.path.join(_constants.SUBTITLE_CACHE, item_name)
            if os.path.isdir(item_path):
                if item_name.lower() in PROTECTED_SUBTITLE_CACHE_DIRS:
                    continue
                if item_name.lower() not in existing_safe_variants_lower:
                    remove_cache_dir_if_safe(summary, item_path, f"subtitles/{item_name}")
            elif os.path.isfile(item_path):
                stem = os.path.splitext(item_name)[0]
                matches_any = any(
                    stem.lower() == safe_lower
                    or stem.lower().startswith(f"{safe_lower}_")
                    or stem.lower().startswith(f"{safe_lower}.")
                    for safe_lower in existing_safe_variants_lower
                )
                if not matches_any:
                    remove_cache_file_if_safe(summary, item_path, f"subtitles/{item_name}")
        cleanup_orphan_subtitle_fonts(summary)

    def clean_episode_files():
        if not os.path.isdir(_constants.EPISODE_CACHE):
            summary["skipped"] += 1
            summary["details"].append("Skipped missing cache folder: episodes")
            return
        for filename in os.listdir(_constants.EPISODE_CACHE):
            path = os.path.join(_constants.EPISODE_CACHE, filename)
            if not os.path.isfile(path) or not filename.lower().endswith(".json"):
                summary["skipped"] += 1
                continue
            stem = os.path.splitext(filename)[0]
            stem_lower = stem.lower()
            matches_existing = any(
                stem_lower == safe_lower or stem_lower.startswith(f"{safe_lower}_")
                for safe_lower in existing_safe_variants_lower
            )
            if not matches_existing:
                remove_cache_file_if_safe(summary, path, f"episodes/{filename}")

    def clean_orphan_thumbnails():
        candidate_paths = set()
        history = load_history_data()
        status_data = load_watch_status()
        for history_key, data in history.items():
            if not isinstance(data, dict):
                continue
            media_name = data.get("media_name") or history_key
            if safe_cache_name(media_name) in existing_safe_names:
                continue
            add_thumbnail_candidate_paths(candidate_paths, media_name, data.get("episode"))

        for status_key, episodes in status_data.items():
            if safe_cache_name(status_key) in existing_safe_names or not isinstance(episodes, dict):
                continue
            for episode in episodes.keys():
                add_thumbnail_candidate_paths(candidate_paths, status_key, episode)

        known_watch_names = set()
        for history_key, data in history.items():
            if isinstance(data, dict):
                known_watch_names.add(data.get("media_name") or history_key)
        for status_key in status_data.keys():
            known_watch_names.add(status_key)
        known_watch_safe_pairs = sorted(
            (
                (safe_cache_name(name).lower(), name)
                for name in known_watch_names
                if name and safe_cache_name(name)
            ),
            key=lambda item: len(item[0]),
            reverse=True,
        )

        if os.path.isdir(_constants.EPISODE_CACHE):
            for filename in os.listdir(_constants.EPISODE_CACHE):
                if not filename.lower().endswith(".json"):
                    continue
                stem = os.path.splitext(filename)[0]
                stem_lower = stem.lower()
                if any(
                    stem_lower == safe_lower or stem_lower.startswith(f"{safe_lower}_")
                    for safe_lower in existing_safe_variants_lower
                ):
                    continue
                cache_data = load_json_dict_if_exists(os.path.join(_constants.EPISODE_CACHE, filename))
                matched_watch_name = None
                matched_season = None
                for safe_watch_lower, raw_watch_name in known_watch_safe_pairs:
                    for variant in (
                        safe_watch_lower,
                        safe_watch_lower.replace(" ", "_"),
                        safe_watch_lower.replace("_", " "),
                    ):
                        if stem_lower == variant:
                            matched_watch_name = raw_watch_name
                            break
                        if stem_lower.startswith(f"{variant}_"):
                            matched_watch_name = raw_watch_name
                            matched_season = stem[len(variant) + 1:].replace("_", os.sep)
                            break
                    if matched_watch_name:
                        break

                candidate_anime_names = []
                if matched_watch_name:
                    candidate_anime_names.append((matched_watch_name, matched_season))
                candidate_anime_names.append((stem, None))
                if "_" in stem:
                    candidate_anime_names.append((stem.replace("_", " "), None))
                    season_match = re.match(
                        r"^(.+?)_((?:season|s\d+|part|cour|ova|specials?).*)$",
                        stem,
                        flags=re.IGNORECASE,
                    )
                    if season_match:
                        base_part = season_match.group(1)
                        season_part = season_match.group(2).replace("_", os.sep)
                        candidate_anime_names.append((base_part, season_part))
                        candidate_anime_names.append((base_part.replace("_", " "), season_part))

                for episode_file in cache_data.keys():
                    for cand_anime, cand_season in candidate_anime_names:
                        add_thumbnail_candidate_paths(candidate_paths, cand_anime, episode_file)
                        if cand_season:
                            add_thumbnail_candidate_paths(
                                candidate_paths,
                                cand_anime,
                                os.path.join(cand_season, episode_file),
                            )

        cleanup_thumbnails_for_video_paths(candidate_paths, summary)
        preview_root = os.path.join(_constants.THUMBNAIL_CACHE, "seek")
        if os.path.isdir(preview_root):
            for stem in os.listdir(preview_root):
                if not re.fullmatch(r"[a-f0-9]{32}", stem):
                    continue
                folder = os.path.join(preview_root, stem)
                manifest = load_json_dict_if_exists(os.path.join(folder, "manifest.json"))
                source = manifest.get("source")
                if not isinstance(source, str) or os.path.isfile(source):
                    continue
                for root in available_base_paths:
                    try:
                        belongs = os.path.commonpath([os.path.abspath(source), os.path.abspath(root)]) == os.path.abspath(root)
                    except ValueError:
                        belongs = False
                    if belongs:
                        remove_cache_dir_if_safe(summary, folder, f"thumbnails/seek/{stem}")
                        break

    clean_named_files(_constants.POSTER_CACHE, "posters")
    clean_named_files(_constants.BANNER_CACHE, "banners")
    clean_named_files(_constants.METADATA_CACHE, "metadata")
    clean_named_dirs(_constants.CHARACTER_CACHE, "characters")
    clean_orphan_subtitles()
    clean_orphan_thumbnails()
    clean_episode_files()
    clean_stale_temp_files(summary)

    summary["skipped"] += 1
    summary["details"].append(
        "Skipped protected settings/database files, watch data, and watch data backups."
    )
    return summary


def make_library_sync_skipped_result(trigger_label, queued=False):
    return {
        "ok": False,
        "skipped": True,
        "queued": bool(queued),
        "reason": "sync_in_progress",
        "message": f"{trigger_label} skipped because another library sync is already running."
    }


_PENDING_SYNC_LIMIT = 256


def queue_pending_anime_sync(anime_name):
    if not anime_name or is_shutdown_requested():
        return False
    with _constants.LIBRARY_SYNC_PENDING_LOCK:
        pending = _constants.LIBRARY_SYNC_PENDING_ANIMES
        if anime_name not in pending and len(pending) >= _PENDING_SYNC_LIMIT:
            return False
        pending.add(anime_name)
    # Handle the narrow race where LIBRARY_SYNC_LOCK was released right before we queued.
    if not _constants.LIBRARY_SYNC_LOCK.locked():
        _schedule_pending_sync_drain()
    return True


def get_pending_anime_syncs():
    with _constants.LIBRARY_SYNC_PENDING_LOCK:
        return sorted(_constants.LIBRARY_SYNC_PENDING_ANIMES)


def _drain_pending_anime_syncs():
    current = threading.current_thread()
    with _constants.LIBRARY_SYNC_DEBOUNCE_LOCK:
        _constants.LIBRARY_SYNC_ACTIVE_THREADS.add(current)

    try:
        while not is_shutdown_requested():
            with _constants.LIBRARY_SYNC_PENDING_LOCK:
                if not _constants.LIBRARY_SYNC_PENDING_ANIMES:
                    if _constants.LIBRARY_SYNC_PENDING_DRAIN_THREAD is current:
                        _constants.LIBRARY_SYNC_PENDING_DRAIN_THREAD = None
                    return
                pending_name = sorted(_constants.LIBRARY_SYNC_PENDING_ANIMES)[0]
                _constants.LIBRARY_SYNC_PENDING_ANIMES.discard(pending_name)

            try:
                result = sync_anime_to_db(
                    pending_name,
                    trigger_label=f"Queued re-sync for {pending_name}",
                    queue_if_busy=False,
                )
            except Exception as e:
                app_log(f"Queued re-sync failed for {pending_name}: {e}", "ERROR")
                continue

            if result.get("skipped") and result.get("reason") == "sync_in_progress":
                with _constants.LIBRARY_SYNC_PENDING_LOCK:
                    pending = _constants.LIBRARY_SYNC_PENDING_ANIMES
                    if len(pending) < _PENDING_SYNC_LIMIT:
                        pending.add(pending_name)
                if wait_for_shutdown(0.15):
                    return
    finally:
        with _constants.LIBRARY_SYNC_PENDING_LOCK:
            if _constants.LIBRARY_SYNC_PENDING_DRAIN_THREAD is current:
                _constants.LIBRARY_SYNC_PENDING_DRAIN_THREAD = None
        with _constants.LIBRARY_SYNC_DEBOUNCE_LOCK:
            _constants.LIBRARY_SYNC_ACTIVE_THREADS.discard(current)


def _schedule_pending_sync_drain():
    if is_shutdown_requested():
        return
    with _constants.LIBRARY_SYNC_PENDING_LOCK:
        if not _constants.LIBRARY_SYNC_PENDING_ANIMES:
            return
        existing = _constants.LIBRARY_SYNC_PENDING_DRAIN_THREAD
        if existing is not None and existing.is_alive():
            return
        drain_thread = threading.Thread(
            target=_drain_pending_anime_syncs,
            name="anibase-pending-sync-drain",
            daemon=True,
        )
        _constants.LIBRARY_SYNC_PENDING_DRAIN_THREAD = drain_thread
        drain_thread.start()


def acquire_library_sync(trigger_label):
    if is_shutdown_requested():
        app_log(
            f"{trigger_label} skipped because shutdown is in progress.",
            "WARN"
        )
        return False

    if _constants.LIBRARY_SYNC_LOCK.acquire(blocking=False):
        return True

    app_log(
        f"{trigger_label} skipped because another library sync is already running.",
        "WARN"
    )
    return False


def finish_catalog_deletion(conn, name):
    conn.execute("DELETE FROM anime_library WHERE name = ?", (name,))
    delete_anime_fts(conn, name)
    conn.execute("DELETE FROM mal_pending_scrobbles WHERE anime_name = ? COLLATE NOCASE", (name,))
    conn.execute("DELETE FROM episode_watch_status WHERE anime_name = ?", (name,))
    conn.execute("DELETE FROM watch_history WHERE history_key = ? OR media_name = ?", (name, name))
    conn.execute("DELETE FROM pending_catalog_deletions WHERE name = ?", (name,))


def reconcile_catalog_deletion(name):
    """Complete an explicit deletion after the media has been removed."""
    cleanup_anime_cache(name, include_watch_data=True)
    remove_anilist_mapping(name)
    remove_episode_display_overrides(name)
    with db_connection() as conn:
        finish_catalog_deletion(conn, name)


def sync_anime_to_db(anime_name, trigger_label=None, queue_if_busy=True):
    """Memindai satu folder anime dan memperbarui database SQLite."""
    trigger_label = trigger_label or f"Anime sync for {anime_name}"
    if not acquire_library_sync(trigger_label):
        queued = False
        if queue_if_busy and anime_name and not is_shutdown_requested():
            queued = queue_pending_anime_sync(anime_name)
        return make_library_sync_skipped_result(trigger_label, queued=queued)

    try:
        anime_path = find_anime_path(anime_name)
        if not anime_path:
            configured_paths = get_configured_anime_paths()
            _, failed_roots = collect_library_scan_roots(configured_paths)
            if failed_roots:
                root_list = "; ".join(
                    f"{item['path']} ({item['reason']})"
                    for item in failed_roots
                )
                app_log(
                    f"Skipped removal for missing anime {anime_name} because "
                    f"not every configured library root is safely scannable: {root_list}",
                    "WARN"
                )
                return {
                    "ok": True,
                    "skipped": True,
                    "reason": "library_roots_untrusted",
                    "anime_name": anime_name,
                    "failed_roots": failed_roots
                }

            with db_connection() as conn:
                pending = conn.execute("SELECT 1 FROM pending_catalog_deletions WHERE name = ?", (anime_name,)).fetchone()
            if pending:
                reconcile_catalog_deletion(anime_name)
                return {"ok": True, "skipped": False, "anime_name": anime_name}
            with db_connection() as conn:
                conn.execute("DELETE FROM anime_library WHERE name = ?", (anime_name,))
                delete_anime_fts(conn, anime_name)
                delete_anime_related_rows(conn, anime_name)
            summary = cleanup_anime_cache(anime_name)
            app_log(
                f"Cleaned cache for deleted anime {anime_name}: "
                f"{summary['removed_files']} files, {summary['removed_dirs']} folders, "
                "watch data preserved."
            )
            return {"ok": True, "skipped": False, "anime_name": anime_name}

        episode_count = 0
        for root, dirs, files in os.walk(anime_path):
            for file in files:
                if file.lower().endswith(_constants.VIDEO_EXTENSIONS):
                    episode_count += 1

        info = get_cached_anilist_info(anime_name)

        with db_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO anime_library (name, episodes, score, genres, year, season, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                anime_name,
                episode_count,
                info.get("score") if info else None,
                json.dumps(info.get("genres")) if info else None,
                info.get("year") if info else None,
                info.get("season") if info else None,
                info.get("status") if info else None
            ))
            sync_anime_fts(
                conn,
                anime_name,
                title=info.get("title") if info else anime_name,
                genres=info.get("genres") if info else None,
                synonyms=info.get("synonyms") if info else None,
                description=info.get("description") if info else None
            )
        return {"ok": True, "skipped": False, "anime_name": anime_name}
    finally:
        _constants.LIBRARY_SYNC_LOCK.release()
        _schedule_pending_sync_drain()


def sync_all_library(trigger_label="Full library sync", enrich_metadata=True, progress_callback=None):
    """Pemindaian penuh seluruh folder anime di latar belakang."""
    if not acquire_library_sync(trigger_label):
        return make_library_sync_skipped_result(trigger_label)

    try:
        debug_log("Syncing library...")
        found_data = []
        found_names = []
        fts_info_by_name = {}
        configured_paths = get_configured_anime_paths()
        previous_row_count = count_library_rows()
        scan_roots, failed_roots = collect_library_scan_roots(configured_paths)
        scan_errors = []

        total_anime = sum(
            1
            for root_info in scan_roots
            for name in root_info["entries"]
            if is_anime_library_folder(os.path.join(root_info["path"], name))
        )
        processed_anime = 0
        if progress_callback:
            progress_callback("metadata" if enrich_metadata else "scan", 0, total_anime)

        if not scan_roots:
            app_log("Sync skipped. No valid anime folders configured.", "WARN")
            return {"ok": True, "skipped": True, "reason": "no_valid_library_paths"}

        can_delete_stale = not failed_roots
        aborted_for_shutdown = False

        for root_info in scan_roots:
            if is_shutdown_requested():
                aborted_for_shutdown = True
                break
            base_path = root_info["path"]
            for name in root_info["entries"]:
                if is_shutdown_requested():
                    aborted_for_shutdown = True
                    break
                full_path = os.path.join(base_path, name)
                if is_anime_library_folder(full_path):
                    found_names.append(name)

                    episode_count = 0
                    walk_errors = []
                    def record_walk_error(error):
                        walk_errors.append(error)

                    for root, dirs, files in os.walk(full_path, onerror=record_walk_error):
                        for file in files:
                            if file.lower().endswith(_constants.VIDEO_EXTENSIONS):
                                episode_count += 1

                    if walk_errors:
                        for error in walk_errors:
                            scan_errors.append({
                                "path": getattr(error, "filename", full_path) or full_path,
                                "reason": str(error)
                            })
                        continue

                    if enrich_metadata:
                        cache_file = (
                            safe_join_media_path(
                                _constants.METADATA_CACHE,
                                f"{os.path.basename(name)}.json",
                            )
                            or os.path.join(_constants.METADATA_CACHE, f"{safe_cache_name(name)}.json")
                        )
                        info = get_cached_anilist_info(name)
                        if not os.path.exists(cache_file) and wait_for_shutdown(0.7):
                            aborted_for_shutdown = True
                            break
                    else:
                        info = get_cached_metadata_only(name)

                    fts_info_by_name[name] = info
                    found_data.append((
                        name,
                        episode_count,
                        info.get("score") if info else None,
                        json.dumps(info.get("genres")) if info else None,
                        info.get("year") if info else None,
                        info.get("season") if info else None,
                        info.get("status") if info else None
                    ))
                    processed_anime += 1
                    if progress_callback:
                        progress_callback(
                            "metadata" if enrich_metadata else "scan",
                            processed_anime,
                            total_anime
                        )
            if aborted_for_shutdown:
                break

        if aborted_for_shutdown or is_shutdown_requested():
            aborted_for_shutdown = True
            can_delete_stale = False
            app_log(
                "Full sync interrupted by shutdown. "
                "Stale database/cache cleanup was skipped to protect unscanned library entries.",
                "WARN"
            )

        if scan_errors:
            can_delete_stale = False

        if previous_row_count > 0 and not found_names:
            can_delete_stale = False
            app_log(
                "Full sync found zero anime while existing library data is present. "
                "Stale database/cache cleanup was skipped to protect temporary drive outages.",
                "WARN"
            )

        if failed_roots:
            root_list = "; ".join(
                f"{item['path']} ({item['reason']})"
                for item in failed_roots
            )
            app_log(
                f"Full sync could not scan every configured root. "
                f"Stale database/cache cleanup was skipped: {root_list}",
                "WARN"
            )

        if scan_errors:
            error_list = "; ".join(
                f"{item['path']} ({item['reason']})"
                for item in scan_errors
            )
            app_log(
                f"Full sync encountered filesystem errors. "
                f"Stale database/cache cleanup was skipped: {error_list}",
                "WARN"
            )

        stale_names = []

        found_name_set = set(found_names)
        if not (failed_roots or scan_errors or aborted_for_shutdown):
            with db_connection() as conn:
                pending_names = conn.execute("SELECT name FROM pending_catalog_deletions").fetchall()
            for (name,) in pending_names:
                if name not in found_name_set:
                    reconcile_catalog_deletion(name)
                else:
                    # A failed deletion or a recreated folder is still present.
                    with db_connection() as conn:
                        conn.execute("DELETE FROM pending_catalog_deletions WHERE name = ?", (name,))

        with db_connection() as conn:
            if can_delete_stale:
                existing_rows = conn.execute("SELECT name FROM anime_library").fetchall()
                stale_names = [
                    row[0]
                    for row in existing_rows
                    if row and row[0] and row[0] not in found_name_set
                ]

            if found_data:
                conn.executemany("""
                    INSERT INTO anime_library (name, episodes, score, genres, year, season, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(name) DO UPDATE SET
                        episodes = excluded.episodes, score = excluded.score, genres = excluded.genres,
                        year = excluded.year, season = excluded.season, status = excluded.status
                    WHERE anime_library.episodes IS NOT excluded.episodes
                       OR anime_library.score IS NOT excluded.score
                       OR anime_library.genres IS NOT excluded.genres
                       OR anime_library.year IS NOT excluded.year
                       OR anime_library.season IS NOT excluded.season
                       OR anime_library.status IS NOT excluded.status
                """, found_data)

            fts_items = []
            for item in found_data:
                a_name = item[0]
                a_info = fts_info_by_name.get(a_name)
                fts_items.append((
                    a_name,
                    a_info.get("title") if a_info else a_name,
                    a_info.get("genres") if a_info else item[3],
                    a_info.get("synonyms") if a_info else None,
                    a_info.get("description") if a_info else None,
                ))

            if can_delete_stale:
                if stale_names:
                    for start in range(0, len(stale_names), 400):
                        chunk = stale_names[start:start + 400]
                        placeholders = ",".join(["?"] * len(chunk))
                        conn.execute(f"DELETE FROM anime_library WHERE name IN ({placeholders})", chunk)
                elif not found_names:
                    conn.execute("DELETE FROM anime_library")
                # Full replace of FTS5 in O(N) rather than per-row O(N^2) deletes
                sync_anime_fts_batch(conn, fts_items, replace_all=True)
            elif fts_items:
                sync_anime_fts_batch(conn, fts_items, replace_all=False)

        if not can_delete_stale:
            stale_names = []

        for stale_name in stale_names:
            summary = cleanup_anime_cache(stale_name)
            app_log(
                f"Cleaned stale cache for {stale_name}: "
                f"{summary['removed_files']} files, {summary['removed_dirs']} folders, "
                "watch data preserved."
            )

        app_log(
            f"Sync interrupted by shutdown after {len(found_names)} anime."
            if aborted_for_shutdown
            else f"Sync complete. Detected {len(found_names)} anime."
        )
        return {
            "ok": not aborted_for_shutdown,
            "skipped": False,
            "aborted_for_shutdown": aborted_for_shutdown,
            "anime_count": len(found_names),
            "stale_count": len(stale_names),
            "stale_cleanup_skipped": not can_delete_stale,
            "failed_roots": failed_roots,
            "scan_errors": scan_errors
        }
    finally:
        _constants.LIBRARY_SYNC_LOCK.release()
        _schedule_pending_sync_drain()


def update_setup_sync_state(**changes):
    with _constants.SETUP_SYNC_STATE_LOCK:
        _constants.SETUP_SYNC_STATE.update(changes)


def get_setup_sync_state():
    with _constants.SETUP_SYNC_STATE_LOCK:
        return dict(_constants.SETUP_SYNC_STATE)


def run_setup_metadata_job(anime_count, wait_timeout=60.0):
    try:
        def report_progress(stage, current, total):
            update_setup_sync_state(
                stage=stage,
                current=current,
                total=total
            )

        started_at = time.monotonic()
        result = sync_all_library(
            trigger_label="Setup metadata sync",
            enrich_metadata=True,
            progress_callback=report_progress
        )
        while (
            isinstance(result, dict)
            and result.get("skipped")
            and result.get("reason") == "sync_in_progress"
            and not is_shutdown_requested()
            and (time.monotonic() - started_at) < max(0.0, float(wait_timeout or 0.0))
        ):
            if wait_for_shutdown(0.2):
                break
            result = sync_all_library(
                trigger_label="Setup metadata sync",
                enrich_metadata=True,
                progress_callback=report_progress
            )

        if (isinstance(result, dict) and result.get("aborted_for_shutdown")) or is_shutdown_requested():
            update_setup_sync_state(
                running=False,
                done=False,
                stage="interrupted",
                error="Setup sync was interrupted by shutdown."
            )
            return

        if not isinstance(result, dict) or not result.get("ok") or result.get("skipped"):
            reason_msg = (
                result.get("message")
                if isinstance(result, dict) and result.get("message")
                else "Setup sync could not complete because another library sync is running. Please try again."
            )
            app_log(f"Setup sync did not complete: {reason_msg}", "WARN")
            update_setup_sync_state(
                running=False,
                done=True,
                stage="error",
                error=reason_msg
            )
            return

        synced_count = result.get("anime_count", anime_count)
        update_setup_sync_state(
            running=False,
            done=True,
            error="",
            stage="complete",
            current=synced_count,
            total=synced_count,
            anime_count=synced_count
        )
    except Exception as e:
        app_log(f"Setup sync failed: {e}", "ERROR")
        update_setup_sync_state(
            running=False,
            done=True,
            stage="error",
            error="Setup sync failed. Check the server log and try again."
        )
