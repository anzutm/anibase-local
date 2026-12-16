import json
import os
import shutil
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from anibase import constants as _constants
from anibase import db as _db
from anibase import ffmpeg as _ffmpeg
from anibase import metadata as _metadata
from anibase import scanner as _scanner
from anibase import settings as _settings
from anibase import thumbnails as _thumbnails
from anibase import utils as _utils
from anibase import watch as _watch
from anibase.integrations import mal as _mal


class _IsolatedB4Base(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = self.temp_dir.name
        self.library = os.path.join(self.root, "library")
        self.cache_dir = os.path.join(self.root, "cache")
        os.makedirs(self.library, exist_ok=True)
        os.makedirs(self.cache_dir, exist_ok=True)

        self._orig_shutdown = _constants.SHUTDOWN_EVENT.is_set()
        _constants.SHUTDOWN_EVENT.clear()
        _metadata.clear_metadata_image_negative_cache()
        _mal.invalidate_local_mal_library_index()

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
            patch.object(_constants, "WATCH_HISTORY_FILE", os.path.join(self.cache_dir, "watch_history.json")),
            patch.object(_constants, "WATCH_STATUS_FILE", os.path.join(self.cache_dir, "watch_status.json")),
            patch.object(_constants, "ANIME_PATHS", [self.library]),
            patch.object(_constants, "MOVIE_PATH", ""),
        ]
        for p in self._patches:
            p.start()
            self.addCleanup(p.stop)

        _db.init_db()

    def tearDown(self):
        _watch._cancel_watch_json_flush_timer("history")
        _watch._cancel_watch_json_flush_timer("status")
        _metadata.shutdown_metadata_image_executor(wait=True)
        _metadata.clear_metadata_image_negative_cache()
        _mal.invalidate_local_mal_library_index()
        if self._orig_shutdown:
            _constants.SHUTDOWN_EVENT.set()
        else:
            _constants.SHUTDOWN_EVENT.clear()


class AsyncMetadataAndPosterTests(_IsolatedB4Base):
    """AUD-28 & AUD-07: Non-blocking metadata image fetch, negative cache, studio fallback, and poster validation."""

    def test_get_cached_anilist_info_is_non_blocking_on_slow_404_images_and_neg_caches(self):
        anime_name = "Async Test Anime"
        meta_path = os.path.join(_constants.METADATA_CACHE, f"{_utils.safe_cache_name(anime_name)}.json")
        sample_meta = {
            "anilist_id": 12345,
            "metadata_provider": "anilist",
            "title": anime_name,
            "status": "FINISHED",
            "characters": [
                {
                    "name": "Hero Char",
                    "image_url": "https://s4.anilist.co/char-404.jpg",
                    "va_name": "Voice Actor",
                    "va_staff_id": 999,
                    "va_image_url": "https://s4.anilist.co/va-404.jpg",
                }
            ],
            "relations": [
                {"id": 222, "title": "Related Anime", "poster": "https://s4.anilist.co/rel-404.jpg"}
            ],
            "recommendations": [
                {"id": 333, "title": "Rec Anime", "poster": "https://s4.anilist.co/rec-404.jpg"}
            ],
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(sample_meta, f)

        download_calls = []
        done_event = threading.Event()

        def slow_failing_download(url, dest_path, timeout=8):
            download_calls.append(url)
            time.sleep(0.12)
            if len(download_calls) >= 4:
                done_event.set()
            return False

        with patch.object(_metadata, "_download_metadata_image", side_effect=slow_failing_download):
            t0 = time.monotonic()
            info = _metadata.get_cached_anilist_info(anime_name)
            elapsed = time.monotonic() - t0

            # Must return immediately instead of blocking 4 * 0.12s = 0.48s synchronously
            self.assertLess(elapsed, 0.2)
            self.assertIsNotNone(info)
            self.assertEqual(info["characters"][0]["image_local"], "Hero Char_char.jpg")
            self.assertEqual(info["characters"][0]["va_image_local"], "Voice Actor_va.jpg")

            # Wait for background workers to complete and populate negative cache
            self.assertTrue(done_event.wait(timeout=3.0))
            _metadata.shutdown_metadata_image_executor(wait=True)

            first_call_count = len(download_calls)
            self.assertEqual(first_call_count, 4)

            # Second call must NOT re-download negative-cached URLs
            _metadata.get_cached_anilist_info(anime_name)
            _metadata.shutdown_metadata_image_executor(wait=True)
            self.assertEqual(len(download_calls), first_call_count)

    def test_build_local_studio_fallback_projects_defaults_to_non_fetching(self):
        with patch.object(
            _metadata,
            "get_cached_anilist_info",
            side_effect=AssertionError("Studio fallback must not fetch missing metadata by default"),
        ):
            projects = _metadata.build_local_studio_fallback_projects(
                "MAPPA",
                [{"name": "Uncached Show"}],
            )
        self.assertEqual(projects, [])

    def test_get_anilist_poster_rejects_503_html_and_200_html_but_accepts_valid_jpeg(self):
        anime_name = "Poster Guard Anime"
        meta_path = os.path.join(_constants.METADATA_CACHE, f"{_utils.safe_cache_name(anime_name)}.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "anilist_id": 54321,
                    "metadata_provider": "anilist",
                    "title": anime_name,
                    "status": "FINISHED",
                    "poster": "https://s4.anilist.co/poster.jpg",
                    "characters": [],
                    "relations": [],
                    "recommendations": [],
                },
                f,
            )

        expected_poster = os.path.join(_constants.POSTER_CACHE, f"{_utils.safe_cache_name(anime_name)}.jpg")

        # 1. HTTP 503 HTML must be rejected with no file written
        resp_503 = MagicMock()
        resp_503.status_code = 503
        resp_503.headers = {"Content-Type": "text/html; charset=utf-8"}
        resp_503.iter_content.return_value = [b"<html><body>503 Service Unavailable</body></html>"]
        with patch.object(_metadata, "safe_provider_get", return_value=resp_503):
            self.assertIsNone(_metadata.get_anilist_poster(anime_name))
        self.assertFalse(os.path.exists(expected_poster))

        # 2. HTTP 200 text/html (soft error / WAF page) must be rejected
        resp_200_html = MagicMock()
        resp_200_html.status_code = 200
        resp_200_html.headers = {"Content-Type": "text/html"}
        resp_200_html.iter_content.return_value = [b"<!DOCTYPE html><html>Error</html>"]
        with patch.object(_metadata, "safe_provider_get", return_value=resp_200_html):
            self.assertIsNone(_metadata.get_anilist_poster(anime_name))
        self.assertFalse(os.path.exists(expected_poster))

        # 3. HTTP 200 with image/jpeg Content-Type but non-image body must also be rejected
        resp_fake_img = MagicMock()
        resp_fake_img.status_code = 200
        resp_fake_img.headers = {"Content-Type": "image/jpeg"}
        resp_fake_img.iter_content.return_value = [b'{"error": "not an image"}']
        with patch.object(_metadata, "safe_provider_get", return_value=resp_fake_img):
            self.assertIsNone(_metadata.get_anilist_poster(anime_name))
        self.assertFalse(os.path.exists(expected_poster))

        # 4. Valid HTTP 200 JPEG is accepted and persisted atomically
        valid_jpeg = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
        resp_ok = MagicMock()
        resp_ok.status_code = 200
        resp_ok.headers = {"Content-Type": "image/jpeg"}
        resp_ok.iter_content.return_value = [valid_jpeg]
        with patch.object(_metadata, "safe_provider_get", return_value=resp_ok):
            poster_path = _metadata.get_anilist_poster(anime_name)
        self.assertEqual(poster_path, expected_poster)
        with open(expected_poster, "rb") as f:
            self.assertEqual(f.read(), valid_jpeg)


class HeroFrameFastFailTests(_IsolatedB4Base):
    """AUD-25: get_hero_frame_result stops fast on ffmpeg_unavailable/busy and preserves message."""

    def test_hero_frame_stops_immediately_on_ffmpeg_unavailable_and_busy(self):
        video_path = os.path.join(self.library, "demo.mkv")
        with open(video_path, "wb") as f:
            f.write(b"fake-video-content")

        unavailable_res = _ffmpeg.make_media_generation_result(
            False, "", "ffmpeg_unavailable", "ffmpeg binary not installed"
        )
        with patch.object(_thumbnails, "get_hero_frame_seek_points", return_value=[90, 180, 300, 45, 15, 3, 0]), \
             patch.object(_thumbnails, "run_ffmpeg_command", return_value=unavailable_res) as mock_ff:
            res = _thumbnails.get_hero_frame_result(video_path, variant=1)

        self.assertEqual(mock_ff.call_count, 1)
        self.assertFalse(res["ok"])
        self.assertEqual(res["status"], "ffmpeg_unavailable")
        self.assertEqual(res["message"], "ffmpeg binary not installed")

        # Variant 2 with "busy": must stop on first attempt and NOT populate failure cache
        busy_res = _ffmpeg.make_media_generation_result(False, "", "busy", "FFmpeg worker pool is busy")
        with patch.object(_thumbnails, "get_hero_frame_seek_points", return_value=[90, 180, 300]), \
             patch.object(_thumbnails, "run_ffmpeg_command", return_value=busy_res) as mock_busy:
            res_busy = _thumbnails.get_hero_frame_result(video_path, variant=2)

        self.assertEqual(mock_busy.call_count, 1)
        self.assertEqual(res_busy["status"], "busy")
        self.assertEqual(res_busy["message"], "FFmpeg worker pool is busy")
        # Calling again should invoke run_ffmpeg_command again because "busy" is not negative-cached
        with patch.object(_thumbnails, "get_hero_frame_seek_points", return_value=[90]), \
             patch.object(_thumbnails, "run_ffmpeg_command", return_value=busy_res) as mock_busy2:
            _thumbnails.get_hero_frame_result(video_path, variant=2)
        self.assertEqual(mock_busy2.call_count, 1)


class HotPathNonBlockingTests(_IsolatedB4Base):
    """AUD-29: No DNS in load_settings and udisksctl cooldown."""

    def test_load_settings_does_not_perform_dns_lookup(self):
        with open(_constants.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"theme_preset": "dark-blue", "setup_completed": True}, f)
        _settings._SETTINGS_CACHE_KEY = None
        _settings._SETTINGS_CACHE_VALUE = None

        with patch.object(socket, "getaddrinfo", side_effect=AssertionError("DNS must not run in load_settings")):
            loaded = _settings.load_settings()
        self.assertEqual(loaded["theme_preset"], "dark-blue")

    def test_ensure_linux_path_mounted_applies_per_device_cooldown(self):
        if os.name == "nt":
            self.skipTest("Linux udisksctl cooldown only")

        with _utils._UDISKS_MOUNT_LOCK:
            _utils._UDISKS_MOUNT_LAST_ATTEMPT.clear()

        fake_path = "/run/media/testuser/FAKE-B4-UUID/Anime"
        with patch.object(_utils.os.path, "isdir", return_value=False), \
             patch.object(_utils.os.path, "exists", side_effect=lambda p: p == "/dev/disk/by-uuid/FAKE-B4-UUID"), \
             patch.object(_utils, "run_hidden_subprocess") as mock_sub:
            _utils.ensure_linux_path_mounted(fake_path)
            _utils.ensure_linux_path_mounted(fake_path)
            self.assertEqual(mock_sub.call_count, 1)


class WatchHeartbeatBatchFtsAndMalIndexTests(_IsolatedB4Base):
    """AUD-30: O(1) watch heartbeat + debounced JSON flush, batch FTS5 sync, and MAL index caching."""

    def test_watch_heartbeat_uses_single_row_sqlite_and_debounced_json_flush(self):
        # Seed initial rows directly in SQLite
        for idx in range(5):
            _watch.db_save_watch_history_entry(
                f"Anime {idx}",
                {"episode": "Ep 01.mkv", "episode_num": 1, "last_seconds": 60, "duration": 1440},
            )
            _watch.db_save_episode_watch_status(
                f"Anime {idx}",
                "Ep 01.mkv",
                {"watched": False, "progress": 10, "duration": 1440, "current_seconds": 144},
            )

        with patch.object(_watch, "db_sync_all_watch_history", wraps=_watch.db_sync_all_watch_history) as spy_sync_h, \
             patch.object(_watch, "db_sync_all_watch_status", wraps=_watch.db_sync_all_watch_status) as spy_sync_s, \
             patch.object(_watch, "save_watch_json_file", wraps=_watch.save_watch_json_file) as spy_json:
            _watch.update_watch_history("Anime 0", "Ep 02.mkv", 2, last_seconds=300, duration=1440)
            _watch.update_episode_watch_status("Anime 0", "Ep 02.mkv", {"progress": 21, "current_seconds": 300})

            # Heartbeats must NOT full-rewrite SQLite or synchronously fsync JSON
            spy_sync_h.assert_not_called()
            spy_sync_s.assert_not_called()
            spy_json.assert_not_called()

            # SQLite reflects single-row updates immediately
            history = _watch.load_history_data()
            self.assertEqual(history["Anime 0"]["episode"], "Ep 02.mkv")
            self.assertEqual(history["Anime 0"]["last_seconds"], 300.0)

            ep_status = _watch.get_episode_watch_status("Anime 0", "Ep 02.mkv")
            self.assertEqual(ep_status["progress"], 21.0)

            # Explicit flush persists both JSON backups cleanly
            flushed = _watch.flush_pending_watch_json_backups()
            self.assertEqual(set(flushed), {"history", "status"})
            self.assertEqual(spy_json.call_count, 2)
            self.assertTrue(os.path.isfile(_constants.WATCH_HISTORY_FILE))
            self.assertTrue(os.path.isfile(_constants.WATCH_STATUS_FILE))

    def test_sync_all_library_uses_batch_fts_and_maintains_accurate_index(self):
        titles = ("Frieren", "Dungeon Meshi", "Solo Leveling", "Kusuriya no Hitorigoto")
        for title in titles:
            folder = os.path.join(self.library, title)
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "Ep 01.mkv"), "wb") as f:
                f.write(b"v")

        with patch("anibase.scanner.get_cached_anilist_info", side_effect=lambda n: {"title": n, "genres": ["Fantasy"]}), \
             patch("anibase.scanner.sync_anime_fts") as mock_single_fts, \
             patch("anibase.scanner.sync_anime_fts_batch", wraps=_db.sync_anime_fts_batch) as spy_batch_fts:
            res = _scanner.sync_all_library("batch fts initial sync")

        self.assertEqual(res["anime_count"], 4)
        mock_single_fts.assert_not_called()
        self.assertEqual(spy_batch_fts.call_count, 1)

        hits = _db.search_anime_fts("Frieren")
        self.assertTrue(any(h["name"] == "Frieren" for h in hits))

        # Remove one anime and re-sync -> batch replace removes stale FTS entry
        shutil.rmtree(os.path.join(self.library, "Solo Leveling"))
        with patch("anibase.scanner.get_cached_anilist_info", side_effect=lambda n: {"title": n}):
            _scanner.sync_all_library("batch fts stale sync")

        self.assertEqual(_db.search_anime_fts("Solo Leveling"), [])
        self.assertTrue(any(h["name"] == "Dungeon Meshi" for h in _db.search_anime_fts("Dungeon")))

    def test_enrich_mal_list_caches_local_library_index_across_calls(self):
        anime_dir = os.path.join(self.library, "Arifureta")
        season_dir = os.path.join(anime_dir, "Season 3")
        os.makedirs(season_dir, exist_ok=True)
        with open(os.path.join(season_dir, "Ep 01.mkv"), "wb") as f:
            f.write(b"v")

        local_anime = [{"name": "Arifureta", "episodes": 1}]
        mal_items = [
            {
                "node": {
                    "id": 52995,
                    "title": "Arifureta Season 3",
                    "media_type": "tv",
                },
                "list_status": {"status": "watching"},
            }
        ]

        import main
        with patch.object(main, "get_anime", return_value=local_anime), \
             patch.object(_mal, "_list_local_season_folders", wraps=_mal._list_local_season_folders) as spy_seasons:
            first = _mal.enrich_mal_list_with_local_library(mal_items)
            second = _mal.enrich_mal_list_with_local_library(mal_items)

            self.assertTrue(first[0]["in_library"])
            self.assertTrue(second[0]["in_library"])
            # Season folder scan ran once and was reused from TTL cache on the second call
            self.assertEqual(spy_seasons.call_count, 1)

            _mal.invalidate_local_mal_library_index()
            _mal.enrich_mal_list_with_local_library(mal_items)
            self.assertEqual(spy_seasons.call_count, 2)


class WatchTransactionTests(_IsolatedB4Base):
    def test_legacy_rows_do_not_return_after_the_last_delete(self):
        _watch.save_watch_json_file(
            _constants.WATCH_HISTORY_FILE, {"Anime": {"episode": "Ep 01.mkv"}}, "Watch history",
        )
        _watch.save_watch_json_file(
            _constants.WATCH_STATUS_FILE, {"Anime": {"Ep 01.mkv": {"watched": True}}}, "Watch status",
        )
        _watch.migrate_watch_data_from_json_to_db()
        self.assertTrue(_watch.remove_watch_history_entry("Anime"))
        self.assertTrue(_watch.remove_episode_watch_status("Anime", "Ep 01.mkv"))

        # Reopen before the debounced mirror is updated.
        _db.init_db()
        _watch.migrate_watch_data_from_json_to_db()
        self.assertEqual(_watch.load_history_data(), {})
        self.assertEqual(_watch.get_episode_watch_status("Anime", "Ep 01.mkv"), {})
        self.assertEqual(_watch.load_watch_status(), {})

    def test_overlapping_heartbeats_only_scrobble_the_committed_transition(self):
        from concurrent.futures import ThreadPoolExecutor

        ready = threading.Barrier(2)
        episode = "Ep 01.mkv"

        def on_watched(anime_name, filename):
            self.assertTrue(_watch.get_episode_watch_status(anime_name, filename)["watched"])
            committed.append(filename)

        def heartbeat(progress):
            ready.wait(timeout=3)
            return _watch.update_episode_watch_status(
                "Anime", episode, {"progress": progress}, threshold=90, on_watched=on_watched,
            )

        committed = []
        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = [workers.submit(heartbeat, progress) for progress in (90, 95)]
            self.assertTrue(first.result(timeout=4)["watched"])
            self.assertTrue(second.result(timeout=4)["watched"])
        self.assertEqual(committed, [episode])

        _watch.mark_episode_unwatched("Anime", episode, allow_scrobble=False)
        status = _watch.update_episode_watch_status("Anime", episode, {"progress": 87}, threshold=90)
        self.assertFalse(status["watched"])
        _watch.mark_episode_watched("Anime", episode, allow_scrobble=False)
        status = _watch.update_episode_watch_status("Anime", episode, {"progress": 87}, threshold=90)
        self.assertTrue(status["watched"])

    def test_schedule_refresh_shares_inflight_and_keeps_previous_snapshot(self):
        previous = [{"episode": 1}]
        cache = {"airing_list": previous, "error": None, "expires_at": 0}
        started, finish = threading.Event(), threading.Event()

        def refresh():
            started.set()
            if not finish.wait(3):
                raise AssertionError("Schedule refresh blocked")
            return [], "Provider offline."

        results = []
        with patch.object(_constants, "SCHEDULE_CACHE", cache), patch.object(_metadata, "get_airing_schedule", side_effect=refresh) as fetch:
            worker = threading.Thread(target=lambda: results.append(_metadata.get_cached_airing_schedule()))
            worker.start()
            try:
                self.assertTrue(started.wait(2))
                stale, error = _metadata.get_cached_airing_schedule()
                self.assertEqual(stale, previous)
                self.assertIn("in progress", error)
            finally:
                finish.set()
                worker.join(3)
            self.assertEqual(results, [(previous, "Provider offline.")])
            self.assertEqual(_metadata.get_cached_airing_schedule(), (previous, "Provider offline."))
            fetch.assert_called_once()

    def test_cold_episode_lookup_does_not_request_provider(self):
        with patch.object(_metadata, "get_cached_anilist_info", side_effect=AssertionError("Provider lookup")), \
             patch.object(_metadata, "get_season_anilist_info", side_effect=AssertionError("Season provider lookup")):
            result = _metadata.resolve_episode_metadata("Unknown", "Season 2/Ep 01.mkv", cache_only=True)
        self.assertIsNone(result["mal_id"])

    def test_failed_writes_return_http_errors_without_queueing_effects(self):
        import errno
        from flask import Flask
        from anibase.web.api import tracking_routes

        app = Flask(__name__)
        view = tracking_routes.api_update_watch_status_progress.__wrapped__
        payload = ("Anime", "Ep 01.mkv", {"progress": 99}, None)
        with app.test_request_context(), patch.object(tracking_routes, "get_watch_status_payload", return_value=payload), \
             patch.object(_watch, "_schedule_watch_json_backup_flush") as backup, \
             patch("anibase.web.routes_api.trigger_mal_scrobble_if_enabled") as scrobble:
            with _db.db_connection() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self.assertEqual(view()[1], 503)

            with patch.object(_watch, "db_save_episode_watch_status", side_effect=OSError(errno.ENOSPC, "Full")):
                self.assertEqual(view()[1], 507)

            backup.assert_not_called()
            scrobble.assert_not_called()
        self.assertEqual(_watch.load_watch_status(), {})

class WorkerAdmissionTests(_IsolatedB4Base):
    def test_metadata_executor_rejects_pending_overflow_and_releases_keys_on_shutdown(self):
        release = threading.Event()
        started = threading.Event()

        def fetch(*args, **kwargs):
            started.set()
            return release.wait(3)

        work = [(f"https://s4.anilist.co/{i}.jpg", os.path.join(self.cache_dir, f"{i}.jpg")) for i in range(5)]
        with patch.object(_metadata, "_download_metadata_image", side_effect=fetch), \
             patch.object(_metadata, "_META_IMG_MAX_WORKERS", 1), patch.object(_metadata, "_META_IMG_MAX_PENDING", 3):
            try:
                self.assertTrue(_metadata.enqueue_metadata_image_download(*work[0]))
                self.assertTrue(started.wait(1))
                self.assertFalse(_metadata.enqueue_metadata_image_download(*work[0]))
                self.assertTrue(_metadata.enqueue_metadata_image_download(*work[1]))
                self.assertTrue(_metadata.enqueue_metadata_image_download(*work[2]))
                self.assertFalse(_metadata.enqueue_metadata_image_download(*work[3]))
                _utils.request_shutdown()
                _metadata.shutdown_metadata_image_executor(wait=False)
                self.assertEqual(len(_metadata._META_IMG_IN_FLIGHT), 1)
                self.assertFalse(_metadata.enqueue_metadata_image_download(*work[4]))
            finally:
                release.set()
                until = time.monotonic() + 2
                while _metadata._META_IMG_IN_FLIGHT and time.monotonic() < until:
                    time.sleep(0.01)
        self.assertFalse(_metadata._META_IMG_IN_FLIGHT)

    def test_debounce_uses_one_thread_and_coalesces_keys(self):
        from anibase import watcher

        with patch.object(watcher, "_DEBOUNCE_MAX_TITLES", 3), \
             patch.object(_constants, "LIBRARY_SYNC_DEBOUNCE_SECONDS", 5):
            try:
                self.assertTrue(watcher.queue_anime_sync("First"))
                worker = watcher._DEBOUNCE_THREAD
                for title in ("First", "Second", "Third"):
                    self.assertTrue(watcher.queue_anime_sync(title))
                self.assertFalse(watcher.queue_anime_sync("Overflow"))
                self.assertIs(watcher._DEBOUNCE_THREAD, worker)
                self.assertEqual(len(_constants.LIBRARY_SYNC_TIMERS), 3)
            finally:
                watcher._clear_debounced_syncs()
                worker.join(1)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
