import hashlib
import json
import os
import shutil
import sqlite3
import stat
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from anibase import constants as _constants
from anibase import db as _db
from anibase import scanner as _scanner
from anibase import utils as _utils
from anibase import watcher as _watcher


class _IsolatedScannerBase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = self.temp_dir.name
        self.library_a = os.path.join(self.root, "library_a")
        self.library_b = os.path.join(self.root, "library_b")
        self.cache_dir = os.path.join(self.root, "cache")
        os.makedirs(self.library_a, exist_ok=True)
        os.makedirs(self.cache_dir, exist_ok=True)

        self._orig_shutdown = _constants.SHUTDOWN_EVENT.is_set()
        _constants.SHUTDOWN_EVENT.clear()

        with _constants.LIBRARY_SYNC_PENDING_LOCK:
            _constants.LIBRARY_SYNC_PENDING_ANIMES.clear()
        with _constants.SETUP_SYNC_STATE_LOCK:
            self._orig_setup_state = dict(_constants.SETUP_SYNC_STATE)

        self._patches = [
            patch.object(_constants, "USER_DATA_DIR", self.root),
            patch.object(_constants, "CACHE_DIR", self.cache_dir),
            patch.object(_constants, "TEMP_DIR", os.path.join(self.root, "temp")),
            patch.object(_constants, "DB_PATH", os.path.join(self.cache_dir, "library.db")),
            patch.object(_constants, "SETTINGS_FILE", os.path.join(self.cache_dir, "settings.json")),
            patch.object(_constants, "POSTER_CACHE", os.path.join(self.cache_dir, "posters")),
            patch.object(_constants, "BANNER_CACHE", os.path.join(self.cache_dir, "banners")),
            patch.object(_constants, "THUMBNAIL_CACHE", os.path.join(self.cache_dir, "thumbnails")),
            patch.object(_constants, "METADATA_CACHE", os.path.join(self.cache_dir, "metadata")),
            patch.object(_constants, "CHARACTER_CACHE", os.path.join(self.cache_dir, "characters")),
            patch.object(_constants, "EPISODE_CACHE", os.path.join(self.cache_dir, "episodes")),
            patch.object(_constants, "SUBTITLE_CACHE", os.path.join(self.cache_dir, "subtitles")),
            patch.object(_constants, "SEIYUU_CACHE", os.path.join(self.cache_dir, "seiyuu")),
            patch.object(_constants, "IMAGE_PROXY_CACHE", os.path.join(self.cache_dir, "image_proxy")),
            patch.object(_constants, "ANISKIP_CACHE", os.path.join(self.cache_dir, "aniskip")),
            patch.object(_constants, "WATCH_HISTORY_FILE", os.path.join(self.cache_dir, "watch_history.json")),
            patch.object(_constants, "WATCH_STATUS_FILE", os.path.join(self.cache_dir, "watch_status.json")),
            patch.object(_constants, "ANIME_PATHS", [self.library_a]),
            patch.object(_constants, "MOVIE_PATH", ""),
        ]
        for p in self._patches:
            p.start()
            self.addCleanup(p.stop)

        _db.init_db()

    def tearDown(self):
        # Wait briefly for any pending drain thread spawned by tests
        with _constants.LIBRARY_SYNC_PENDING_LOCK:
            drain = _constants.LIBRARY_SYNC_PENDING_DRAIN_THREAD
            _constants.LIBRARY_SYNC_PENDING_ANIMES.clear()
        if drain is not None and drain.is_alive():
            drain.join(timeout=3)

        if self._orig_shutdown:
            _constants.SHUTDOWN_EVENT.set()
        else:
            _constants.SHUTDOWN_EVENT.clear()

        with _constants.SETUP_SYNC_STATE_LOCK:
            _constants.SETUP_SYNC_STATE.clear()
            _constants.SETUP_SYNC_STATE.update(self._orig_setup_state)

    def make_anime(self, root_dir, name, episode="Episode 01.mkv"):
        folder = os.path.join(root_dir, name)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, episode), "wb") as f:
            f.write(b"video")
        return folder

    def db_names(self):
        with _db.db_connection() as conn:
            return {row[0] for row in conn.execute("SELECT name FROM anime_library")}

    def fts_names(self):
        with _db.db_connection() as conn:
            return {row[0] for row in conn.execute("SELECT name FROM anime_fts")}


class ShutdownMidSyncTests(_IsolatedScannerBase):
    """AUD-01: Shutdown mid-sync must not wipe unscanned rows, FTS, or caches."""

    def test_shutdown_mid_sync_preserves_unscanned_db_fts_and_caches(self):
        for title in ("Alpha", "Beta", "Gamma"):
            self.make_anime(self.library_a, title)
            poster = os.path.join(_constants.POSTER_CACHE, f"{title}.jpg")
            meta = os.path.join(_constants.METADATA_CACHE, f"{title}.json")
            with open(poster, "wb") as f:
                f.write(b"img")
            with open(meta, "w", encoding="utf-8") as f:
                json.dump({"title": title}, f)

        with patch("anibase.scanner.get_cached_anilist_info", return_value={}):
            init_res = _scanner.sync_all_library("initial sync")
        self.assertEqual(init_res["anime_count"], 3)
        self.assertEqual(self.db_names(), {"Alpha", "Beta", "Gamma"})
        self.assertEqual(self.fts_names(), {"Alpha", "Beta", "Gamma"})

        seen = []

        def interrupt_after_first(name):
            seen.append(name)
            if len(seen) >= 1:
                _constants.SHUTDOWN_EVENT.set()
            return {"title": name}

        with patch("anibase.scanner.get_cached_anilist_info", side_effect=interrupt_after_first):
            res = _scanner.sync_all_library("interrupted sync")

        self.assertTrue(res["aborted_for_shutdown"])
        self.assertTrue(res["stale_cleanup_skipped"])
        self.assertEqual(res["stale_count"], 0)
        self.assertFalse(res["ok"])
        self.assertEqual(self.db_names(), {"Alpha", "Beta", "Gamma"})
        self.assertEqual(self.fts_names(), {"Alpha", "Beta", "Gamma"})
        for title in ("Alpha", "Beta", "Gamma"):
            self.assertTrue(os.path.isfile(os.path.join(_constants.POSTER_CACHE, f"{title}.jpg")))
            self.assertTrue(os.path.isfile(os.path.join(_constants.METADATA_CACHE, f"{title}.json")))

    def test_wait_for_shutdown_break_preserves_unscanned_rows(self):
        for title in ("One", "Two"):
            self.make_anime(self.library_a, title)

        with patch("anibase.scanner.get_cached_anilist_info", return_value={}):
            _scanner.sync_all_library("initial sync")
        self.assertEqual(self.db_names(), {"One", "Two"})

        with patch("anibase.scanner.get_cached_anilist_info", return_value={}), \
             patch("anibase.scanner.wait_for_shutdown", return_value=True):
            res = _scanner.sync_all_library("wait shutdown sync")

        self.assertTrue(res["aborted_for_shutdown"])
        self.assertTrue(res["stale_cleanup_skipped"])
        self.assertEqual(self.db_names(), {"One", "Two"})


class UnmountedDriveProtectionTests(_IsolatedScannerBase):
    """AUD-23: Unmounted secondary drive & empty mountpoint protection."""

    def test_cleanup_orphan_cache_skips_when_secondary_root_missing(self):
        os.makedirs(self.library_b, exist_ok=True)
        _constants.ANIME_PATHS = [self.library_a, self.library_b]
        self.make_anime(self.library_a, "RootA Anime")
        self.make_anime(self.library_b, "RootB Anime")

        poster_b = os.path.join(_constants.POSTER_CACHE, "RootB_Anime.jpg")
        meta_b = os.path.join(_constants.METADATA_CACHE, "RootB_Anime.json")
        with open(poster_b, "wb") as f:
            f.write(b"poster")
        with open(meta_b, "w", encoding="utf-8") as f:
            json.dump({"title": "RootB Anime"}, f)

        # Disconnect secondary root
        shutil.rmtree(self.library_b)

        summary = _scanner.cleanup_orphan_cache()
        self.assertEqual(summary["removed_files"], 0)
        self.assertEqual(summary["removed_dirs"], 0)
        self.assertGreaterEqual(summary["skipped"], 1)
        self.assertTrue(os.path.isfile(poster_b))
        self.assertTrue(os.path.isfile(meta_b))

    def test_empty_unmounted_mountpoint_blocks_stale_delete_and_orphan_cleanup(self):
        os.makedirs(self.library_b, exist_ok=True)
        _constants.ANIME_PATHS = [self.library_a, self.library_b]
        self.make_anime(self.library_a, "Keep Me")
        self.make_anime(self.library_b, "External HDD Anime")

        poster_b = os.path.join(_constants.POSTER_CACHE, "External_HDD_Anime.jpg")
        with open(poster_b, "wb") as f:
            f.write(b"poster")

        with patch("anibase.scanner.get_cached_anilist_info", return_value={}):
            _scanner.sync_all_library("initial multi-root sync")
        self.assertEqual(self.db_names(), {"Keep Me", "External HDD Anime"})

        # Simulate HDD unmount leaving an empty mountpoint directory behind
        shutil.rmtree(os.path.join(self.library_b, "External HDD Anime"))

        def fake_unmounted(path):
            return os.path.abspath(path) == os.path.abspath(self.library_b)

        with patch("anibase.scanner.is_likely_unmounted_mountpoint", side_effect=fake_unmounted), \
             patch("anibase.scanner.get_cached_anilist_info", return_value={}):
            scan_roots, failed_roots = _scanner.collect_library_scan_roots(_constants.ANIME_PATHS)
            self.assertEqual(len(scan_roots), 1)
            self.assertEqual(len(failed_roots), 1)
            self.assertIn("unmounted", failed_roots[0]["reason"])

            sync_res = _scanner.sync_all_library("unmounted empty root sync")
            self.assertTrue(sync_res["stale_cleanup_skipped"])
            self.assertEqual(self.db_names(), {"Keep Me", "External HDD Anime"})

            orphan_res = _scanner.cleanup_orphan_cache()
            self.assertEqual(orphan_res["removed_files"], 0)
            self.assertTrue(os.path.isfile(poster_b))

    def test_is_likely_unmounted_mountpoint_distinguishes_mounted_vs_unmounted(self):
        if os.name == "nt":
            self.skipTest("POSIX mountpoint detection only")

        with patch("anibase.scanner.os.path.ismount", return_value=False), \
             patch("anibase.scanner._read_fstab_mount_targets", return_value=()):
            self.assertTrue(_scanner.is_likely_unmounted_mountpoint("/mnt/hdd/Anime"))
            self.assertTrue(_scanner.is_likely_unmounted_mountpoint("/media/user/Drive/Anime"))
            self.assertFalse(_scanner.is_likely_unmounted_mountpoint(self.library_a))

        with patch(
            "anibase.scanner.os.path.ismount",
            side_effect=lambda p: p == "/mnt/hdd",
        ), patch("anibase.scanner._read_fstab_mount_targets", return_value=()):
            self.assertFalse(_scanner.is_likely_unmounted_mountpoint("/mnt/hdd/Anime/Ongoing"))

        # Custom fstab target outside /mnt
        with patch("anibase.scanner.os.path.ismount", return_value=False), \
             patch("anibase.scanner._read_fstab_mount_targets", return_value=(self.library_b,)):
            self.assertTrue(_scanner.is_likely_unmounted_mountpoint(self.library_b))

    def test_get_configured_anime_paths_falls_back_to_settings_when_empty(self):
        _constants.ANIME_PATHS = []
        with patch("anibase.settings.load_settings", return_value={"library_paths": [self.library_a]}):
            paths = _scanner.get_configured_anime_paths()
        self.assertEqual(paths, [_utils.normalize_library_path(self.library_a)])


class CacheCleanupPrecisionTests(_IsolatedScannerBase):
    """AUD-24: Protect ass-v1, avoid prefix collision, and handle underscored thumbnail stems."""

    def test_cleanup_orphan_cache_preserves_ass_v1_directory(self):
        self.make_anime(self.library_a, "Active Anime")

        ass_entry = os.path.join(_constants.SUBTITLE_CACHE, "ass-v1", "abc12345")
        ass_fonts = os.path.join(ass_entry, "fonts")
        os.makedirs(ass_fonts, exist_ok=True)
        ass_file = os.path.join(ass_entry, "track.ass")
        font_file = os.path.join(ass_fonts, "DejaVu.ttf")
        with open(ass_file, "w", encoding="utf-8") as f:
            f.write("[Script Info]\n")
        with open(font_file, "wb") as f:
            f.write(b"ttf")

        orphan_dir = os.path.join(_constants.SUBTITLE_CACHE, "Deleted_Anime")
        os.makedirs(orphan_dir, exist_ok=True)
        with open(os.path.join(orphan_dir, "ep1.vtt"), "w", encoding="utf-8") as f:
            f.write("WEBVTT\n")

        summary = _scanner.cleanup_orphan_cache()
        self.assertTrue(os.path.isdir(ass_entry))
        self.assertTrue(os.path.isfile(ass_file))
        self.assertTrue(os.path.isfile(font_file))
        self.assertFalse(os.path.exists(orphan_dir))
        self.assertGreaterEqual(summary["removed_dirs"], 1)

    def test_cleanup_anime_cache_does_not_delete_sibling_prefix_anime(self):
        self.make_anime(self.library_a, "Overlord")
        self.make_anime(self.library_a, "Overlord II")
        with patch("anibase.scanner.get_cached_anilist_info", return_value={}):
            _scanner.sync_all_library("initial sibling sync")

        ep_ov1 = os.path.join(_constants.EPISODE_CACHE, "Overlord.json")
        ep_ov1_s1 = os.path.join(_constants.EPISODE_CACHE, "Overlord_Season_1.json")
        ep_ov2 = os.path.join(_constants.EPISODE_CACHE, "Overlord_II.json")
        ep_ov2_s1 = os.path.join(_constants.EPISODE_CACHE, "Overlord_II_Season_1.json")
        sub_ov1 = os.path.join(_constants.SUBTITLE_CACHE, "Overlord_Ep1.vtt")
        sub_ov2 = os.path.join(_constants.SUBTITLE_CACHE, "Overlord_II_Ep1.vtt")

        for ep_file in (ep_ov1, ep_ov1_s1, ep_ov2, ep_ov2_s1):
            with open(ep_file, "w", encoding="utf-8") as f:
                json.dump({"Episode 01.mkv": {"duration": 1440}}, f)
        for sub_file in (sub_ov1, sub_ov2):
            with open(sub_file, "w", encoding="utf-8") as f:
                f.write("WEBVTT\n")

        # Delete Overlord while Overlord II remains in library
        shutil.rmtree(os.path.join(self.library_a, "Overlord"))
        _scanner.cleanup_anime_cache("Overlord")

        self.assertFalse(os.path.exists(ep_ov1))
        self.assertFalse(os.path.exists(ep_ov1_s1))
        self.assertFalse(os.path.exists(sub_ov1))

        # Sibling anime "Overlord II" caches must stay intact
        self.assertTrue(os.path.isfile(ep_ov2))
        self.assertTrue(os.path.isfile(ep_ov2_s1))
        self.assertTrue(os.path.isfile(sub_ov2))

    def test_cleanup_orphan_thumbnails_cleans_underscored_anime_name(self):
        self.make_anime(self.library_a, "Keep Active")

        orphan_video_path = os.path.abspath(os.path.join(self.library_a, "Oshi no Ko", "Ep01.mkv"))
        thumb_stem = hashlib.md5(orphan_video_path.encode("utf-8")).hexdigest()
        thumb_file = os.path.join(_constants.THUMBNAIL_CACHE, f"{thumb_stem}.jpg")
        with open(thumb_file, "wb") as f:
            f.write(b"jpg")

        ep_cache = os.path.join(_constants.EPISODE_CACHE, "Oshi_no_Ko.json")
        with open(ep_cache, "w", encoding="utf-8") as f:
            json.dump({"Ep01.mkv": {"duration": 1440}}, f)

        _scanner.cleanup_orphan_cache()
        self.assertFalse(os.path.exists(ep_cache))
        self.assertFalse(os.path.exists(thumb_file))


class PendingResyncAndSetupJobTests(_IsolatedScannerBase):
    """AUD-10: Pending re-sync queue when lock busy + honest setup metadata job status."""

    def test_concurrent_sync_anime_to_db_queues_and_drains_after_lock_release(self):
        self.make_anime(self.library_a, "First Anime")
        self.make_anime(self.library_a, "Second Anime")

        entered_first = threading.Event()
        release_first = threading.Event()

        def slow_info(name):
            if name == "First Anime":
                entered_first.set()
                release_first.wait(timeout=5)
            return {"title": name}

        with patch("anibase.scanner.get_cached_anilist_info", side_effect=slow_info):
            t1 = threading.Thread(
                target=_scanner.sync_anime_to_db,
                args=("First Anime", "test thread 1"),
            )
            t1.start()
            self.assertTrue(entered_first.wait(timeout=5))

            # Second sync arrives while lock is held -> must queue instead of dropping
            second_res = _scanner.sync_anime_to_db("Second Anime", "test thread 2")
            self.assertTrue(second_res["skipped"])
            self.assertTrue(second_res["queued"])
            self.assertIn("Second Anime", _scanner.get_pending_anime_syncs())

            release_first.set()
            t1.join(timeout=5)

            # Wait for background pending drain thread to finish syncing Second Anime
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                if "Second Anime" in self.db_names():
                    break
                time.sleep(0.05)

        self.assertEqual(self.db_names(), {"First Anime", "Second Anime"})
        self.assertEqual(_scanner.get_pending_anime_syncs(), [])

    def test_run_setup_metadata_job_marks_error_when_sync_stays_locked(self):
        self.make_anime(self.library_a, "Demo")
        acquired = _constants.LIBRARY_SYNC_LOCK.acquire(blocking=False)
        self.assertTrue(acquired)
        try:
            _scanner.run_setup_metadata_job(anime_count=1, wait_timeout=0.05)
        finally:
            _constants.LIBRARY_SYNC_LOCK.release()

        state = _scanner.get_setup_sync_state()
        self.assertEqual(state["stage"], "error")
        self.assertFalse(state["running"])
        self.assertTrue(state["done"])
        self.assertTrue(bool(state["error"]))

    def test_run_setup_metadata_job_retries_and_completes_once_lock_released(self):
        self.make_anime(self.library_a, "Demo")
        acquired = _constants.LIBRARY_SYNC_LOCK.acquire(blocking=False)
        self.assertTrue(acquired)

        def release_soon():
            time.sleep(0.15)
            _constants.LIBRARY_SYNC_LOCK.release()

        releaser = threading.Thread(target=release_soon, daemon=True)
        releaser.start()

        with patch("anibase.scanner.get_cached_anilist_info", return_value={"title": "Demo"}):
            _scanner.run_setup_metadata_job(anime_count=1, wait_timeout=2.0)

        releaser.join(timeout=2)
        state = _scanner.get_setup_sync_state()
        self.assertEqual(state["stage"], "complete")
        self.assertEqual(state["error"], "")
        self.assertTrue(state["done"])
        self.assertEqual(state["anime_count"], 1)
        self.assertIn("Demo", self.db_names())


class LegacyMigrationSafetyTests(unittest.TestCase):
    """AUD-33: Prevent stale -wal/-shm replay over newer DB and migrate MAL/cache dirs."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.legacy_app_dir = os.path.join(self.temp_dir.name, "legacy_app")
        self.legacy_cache = os.path.join(self.legacy_app_dir, "cache")
        self.legacy_logs = os.path.join(self.legacy_app_dir, "logs")
        self.user_data = os.path.join(self.temp_dir.name, "user_data")
        self.dest_cache = os.path.join(self.user_data, "cache")
        self.dest_logs = os.path.join(self.user_data, "logs")
        os.makedirs(self.legacy_cache, exist_ok=True)
        os.makedirs(self.legacy_logs, exist_ok=True)
        os.makedirs(self.dest_cache, exist_ok=True)

        self._patches = [
            patch.object(_constants, "APP_DIR", self.legacy_app_dir),
            patch.object(_constants, "USER_DATA_DIR", self.user_data),
            patch.object(_constants, "CACHE_DIR", self.dest_cache),
            patch.object(_constants, "LOG_DIR", self.dest_logs),
            patch.object(_constants, "DB_PATH", os.path.join(self.dest_cache, "library.db")),
            patch.object(_constants, "SETTINGS_FILE", os.path.join(self.dest_cache, "settings.json")),
            patch.object(_constants, "WATCH_HISTORY_FILE", os.path.join(self.dest_cache, "watch_history.json")),
            patch.object(_constants, "WATCH_STATUS_FILE", os.path.join(self.dest_cache, "watch_status.json")),
            patch.object(_constants, "MAL_AUTH_FILE", os.path.join(self.dest_cache, "mal_auth.json")),
            patch.object(_constants, "MAL_SCROBBLE_CACHE", os.path.join(self.dest_cache, "mal_scrobble_cache.json")),
            patch.object(_constants, "MAL_PROFILE_CACHE", os.path.join(self.dest_cache, "mal_profile_cache.json")),
            patch.object(_constants, "POSTER_CACHE", os.path.join(self.dest_cache, "posters")),
            patch.object(_constants, "BANNER_CACHE", os.path.join(self.dest_cache, "banners")),
            patch.object(_constants, "METADATA_CACHE", os.path.join(self.dest_cache, "metadata")),
            patch.object(_constants, "CHARACTER_CACHE", os.path.join(self.dest_cache, "characters")),
            patch.object(_constants, "THUMBNAIL_CACHE", os.path.join(self.dest_cache, "thumbnails")),
            patch.object(_constants, "SUBTITLE_CACHE", os.path.join(self.dest_cache, "subtitles")),
            patch.object(_constants, "EPISODE_CACHE", os.path.join(self.dest_cache, "episodes")),
            patch.object(_constants, "SEIYUU_CACHE", os.path.join(self.dest_cache, "seiyuu")),
            patch.object(_constants, "IMAGE_PROXY_CACHE", os.path.join(self.dest_cache, "image_proxy")),
            patch.object(_constants, "ANISKIP_CACHE", os.path.join(self.dest_cache, "aniskip")),
        ]
        for p in self._patches:
            p.start()
            self.addCleanup(p.stop)

    def test_does_not_copy_stale_wal_shm_when_destination_db_already_exists(self):
        # Create valid newer DB at destination (cleanly closed, no -wal/-shm)
        conn = sqlite3.connect(_constants.DB_PATH)
        conn.execute("CREATE TABLE marker (val TEXT)")
        conn.execute("INSERT INTO marker (val) VALUES ('NEW_DB')")
        conn.commit()
        conn.close()

        # Create stale legacy DB + WAL/SHM
        with open(os.path.join(self.legacy_cache, "library.db"), "wb") as f:
            f.write(b"old-db-bytes")
        with open(os.path.join(self.legacy_cache, "library.db-wal"), "wb") as f:
            f.write(b"corrupt-stale-wal-frames")
        with open(os.path.join(self.legacy_cache, "library.db-shm"), "wb") as f:
            f.write(b"corrupt-stale-shm")

        _utils.migrate_legacy_runtime_data()

        self.assertFalse(os.path.exists(f"{_constants.DB_PATH}-wal"))
        self.assertFalse(os.path.exists(f"{_constants.DB_PATH}-shm"))

        check_conn = sqlite3.connect(_constants.DB_PATH)
        try:
            row = check_conn.execute("SELECT val FROM marker").fetchone()
            self.assertEqual(row[0], "NEW_DB")
        finally:
            check_conn.close()

    def test_fresh_migration_copies_wal_shm_mal_files_and_missing_cache_dirs(self):
        for fname, content in (
            ("library.db", b"legacy-db"),
            ("library.db-wal", b"legacy-wal"),
            ("library.db-shm", b"legacy-shm"),
            ("mal_auth.json", b'{"token":"secret"}'),
            ("mal_scrobble_cache.json", b"{}"),
            ("mal_profile_cache.json", b"{}"),
        ):
            with open(os.path.join(self.legacy_cache, fname), "wb") as f:
                f.write(content)

        os.makedirs(os.path.join(self.legacy_cache, "image_proxy"), exist_ok=True)
        os.makedirs(os.path.join(self.legacy_cache, "aniskip"), exist_ok=True)
        with open(os.path.join(self.legacy_cache, "image_proxy", "abc.img"), "wb") as f:
            f.write(b"img")
        with open(os.path.join(self.legacy_cache, "aniskip", "123_1.json"), "w", encoding="utf-8") as f:
            f.write("{}")

        _utils.migrate_legacy_runtime_data()

        self.assertTrue(os.path.isfile(_constants.DB_PATH))
        self.assertTrue(os.path.isfile(f"{_constants.DB_PATH}-wal"))
        self.assertTrue(os.path.isfile(f"{_constants.DB_PATH}-shm"))
        self.assertTrue(os.path.isfile(_constants.MAL_AUTH_FILE))
        self.assertTrue(os.path.isfile(_constants.MAL_SCROBBLE_CACHE))
        self.assertTrue(os.path.isfile(_constants.MAL_PROFILE_CACHE))
        self.assertTrue(os.path.isfile(os.path.join(_constants.IMAGE_PROXY_CACHE, "abc.img")))
        self.assertTrue(os.path.isfile(os.path.join(_constants.ANISKIP_CACHE, "123_1.json")))

        if os.name != "nt":
            mode = stat.S_IMODE(os.stat(_constants.MAL_AUTH_FILE).st_mode)
            self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
