import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from anibase import constants as _constants
from anibase import db as _db
from anibase import download_manager as _dm
from anibase import metadata as _metadata
from anibase import settings as _settings
from anibase import utils as _utils
from anibase import watch as _watch
from anibase import watcher as _watcher
from anibase import watchlist_tracker as _tracker
from anibase.integrations import anilist as _anilist
from anibase.integrations import aniskip as _aniskip
from anibase.integrations import lendrive as _lendrive
from anibase.integrations import mal as _mal
from anibase.integrations import samehadaku as _samehadaku
from anibase.integrations import tenrai as _tenrai


class _IsolatedB5Base(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = self.temp_dir.name
        self.library = os.path.join(self.root, "library")
        self.cache_dir = os.path.join(self.root, "cache")
        os.makedirs(self.library, exist_ok=True)
        os.makedirs(self.cache_dir, exist_ok=True)

        self._orig_anilist_unavail = _constants.ANILIST_UNAVAILABLE_UNTIL
        _constants.ANILIST_UNAVAILABLE_UNTIL = 0.0
        _settings._SETTINGS_CACHE_KEY = None
        _settings._SETTINGS_CACHE_VALUE = None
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
            patch.object(_constants, "ANISKIP_CACHE", os.path.join(self.cache_dir, "aniskip")),
            patch.object(_constants, "MAL_AUTH_FILE", os.path.join(self.cache_dir, "mal_auth.json")),
            patch.object(_constants, "MAL_SCROBBLE_CACHE", os.path.join(self.cache_dir, "mal_scrobble_cache.json")),
            patch.object(_constants, "MAL_PROFILE_CACHE", os.path.join(self.cache_dir, "mal_profile_cache.json")),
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
        _constants.ANILIST_UNAVAILABLE_UNTIL = self._orig_anilist_unavail
        _settings._SETTINGS_CACHE_KEY = None
        _settings._SETTINGS_CACHE_VALUE = None
        _mal.invalidate_local_mal_library_index()


class TenraiAndDownloadDeadlockTests(_IsolatedB5Base):
    """AUD-02 & AUD-03: Tenrai missing images fallback + pause_download non-deadlock."""

    def test_tenrai_external_anime_without_images_falls_back_to_arcana_without_nameerror(self):
        fake_full = {
            "data": {
                "mal_id": 9999,
                "title": "No Image Show",
                "images": None,
                "status": "Finished Airing",
                "studios": [],
                "aired": {},
            }
        }
        with patch.object(_tenrai, "fetch_tenrai_json", side_effect=[fake_full, {"data": []}, {"data": []}]):
            res = _tenrai.fetch_tenrai_external_anime_metadata(mal_id=9999)
        self.assertIsNotNone(res)
        self.assertEqual(res["poster"], "/static/img/arcana.jpg")

    def test_pause_download_without_pause_event_does_not_deadlock(self):
        task_id = "b5-deadlock-test"
        with _dm._TASKS_LOCK:
            _dm._DOWNLOAD_TASKS[task_id] = {
                "task_id": task_id,
                "status": "downloading",
                "speed_bps": 1000,
                "updated_at": 0,
            }
            _dm._PAUSE_EVENTS.pop(task_id, None)

        try:
            finished = threading.Event()
            result_holder = []

            def run_pause():
                result_holder.append(_dm.pause_download(task_id))
                finished.set()

            t = threading.Thread(target=run_pause, daemon=True)
            t.start()
            self.assertTrue(finished.wait(timeout=2.0), "pause_download deadlocked on _TASKS_LOCK")
            self.assertEqual(result_holder, [True])
            with _dm._TASKS_LOCK:
                self.assertEqual(_dm._DOWNLOAD_TASKS[task_id]["status"], "paused")
        finally:
            with _dm._TASKS_LOCK:
                _dm._DOWNLOAD_TASKS.pop(task_id, None)
                _dm._PAUSE_EVENTS.pop(task_id, None)


class SeasonPartMatchingAndScraperTests(_IsolatedB5Base):
    """AUD-05 & AUD-11: Unified season/part guards, numeric/CJK titles, DB & Samehadaku mirror."""

    def test_download_season_2_does_not_match_season_1_folder_even_with_fts(self):
        s1_dir = os.path.join(self.library, "Jujutsu Kaisen")
        os.makedirs(s1_dir, exist_ok=True)
        with _db.db_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO anime_library (name, episodes) VALUES (?, ?)",
                ("Jujutsu Kaisen", 24),
            )
            _db.sync_anime_fts(conn, "Jujutsu Kaisen", title="Jujutsu Kaisen")

        match = _dm.find_matching_library_anime("Jujutsu Kaisen Season 2")
        self.assertIsNone(match)

    def test_watcher_preserves_numeric_cjk_titles_and_blocks_season_and_suffix_conflicts(self):
        self.assertEqual(_watcher.get_match_key(_watcher.normalize_title_for_match("[SubsPlease] 86 - 05 (1080p).mkv")), "86")
        self.assertEqual(_watcher.get_match_key(_watcher.normalize_title_for_match("進撃の巨人 - 01.mkv")), "進撃の巨人")
        self.assertEqual(_watcher.get_title_similarity("Steins;Gate 0", "Steins;Gate"), 0)
        self.assertEqual(_watcher.get_title_similarity("Oshi no Ko Season 3", "Oshi no Ko"), 0)
        self.assertEqual(_watcher.get_title_similarity("Re:Zero Season 2 Part 2", "Re:Zero Season 2 Part 1"), 0)
        self.assertGreaterEqual(_watcher.get_title_similarity("進撃の巨人", "進撃の巨人"), 1)

    def test_schedule_library_match_rejects_season_conflict(self):
        matched, _ = _metadata.find_schedule_library_match(["Oshi no Ko Season 3"], ["Oshi no Ko"])
        self.assertIsNone(matched)

    def test_watchlist_tracker_episode_number_and_part_conflict(self):
        self.assertEqual(_tracker.extract_episode_number("86 - 05.mkv"), 5.0)
        self.assertEqual(_tracker.extract_episode_number("[SubsPlease] 86 - 11v2 (1080p).mkv"), 11.0)
        self.assertTrue(_tracker._titles_have_season_conflict("Re:Zero Season 2 Part 1", "Re:Zero Season 2 Part 2"))
        self.assertFalse(_tracker._titles_have_season_conflict("Re:Zero Season 2 Part 2", "Re:Zero Season 2 Cour 2"))

    def test_macross_7_not_misparsed_as_season_7(self):
        meta_path = os.path.join(_constants.METADATA_CACHE, f"{_utils.safe_cache_name('Macross 7 Season 1')}.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "anilist_id": 1397,
                    "metadata_provider": "anilist",
                    "title": "Macross 7",
                    "status": "FINISHED",
                    "season_match_version": 1,
                    "characters": [],
                    "relations": [],
                    "recommendations": [],
                },
                f,
            )
        with patch.object(_metadata, "invalidate_anilist_cache") as mock_inv:
            info = _metadata.get_season_anilist_info("Macross 7", "Season 1")
        self.assertIsNotNone(info)
        mock_inv.assert_not_called()

    def test_db_notifications_allow_episode_zero_preserve_decimal_and_avoid_like_collision(self):
        with _db.db_connection() as conn:
            n0 = _db.save_episode_notification("Frieren", "0", "Episode 0", conn=conn)
            n_dec = _db.save_episode_notification("Overlord", "12.5", "Recap", conn=conn)
            n_int = _db.save_episode_notification("Overlord", "12", "Ep 12", conn=conn)
            n_s2 = _db.save_episode_notification("Overlord II", "12", "S2 Ep 12", conn=conn)

            self.assertIsNotNone(n0)
            self.assertIsNotNone(n_dec)
            self.assertIsNotNone(n_int)
            self.assertIsNotNone(n_s2)

            self.assertEqual(_db.mark_notification_downloaded("Frieren", 0, conn=conn), 1)
            # Downloading 12.5 must NOT mark Episode 12 or Overlord II
            self.assertEqual(_db.mark_notification_downloaded("Overlord", "12.5", conn=conn), 1)
            row_int = conn.execute("SELECT is_downloaded FROM episode_release_notifications WHERE id = ?", (n_int,)).fetchone()
            row_s2 = conn.execute("SELECT is_downloaded FROM episode_release_notifications WHERE id = ?", (n_s2,)).fetchone()
            self.assertEqual(row_int[0], 0)
            self.assertEqual(row_s2[0], 0)

            # Downloading Overlord Ep 12 must NOT mark Overlord II Ep 12
            self.assertEqual(_db.mark_notification_downloaded("Overlord", "12", conn=conn), 1)
            row_s2_after = conn.execute("SELECT is_downloaded FROM episode_release_notifications WHERE id = ?", (n_s2,)).fetchone()
            self.assertEqual(row_s2_after[0], 0)

    def test_samehadaku_mirror_domain_parses_episodes(self):
        mirror_html = """
        <html><head><meta property="og:title" content="Test Mirror - Samehadaku"></head>
        <body>
            <a href="https://samehadaku.email/test-mirror-episode-1/">Episode 1</a>
            <a href="https://samehadaku.email/test-mirror-episode-2/">Episode 2</a>
        </body></html>
        """
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.text = mirror_html
        with patch.object(_samehadaku, "safe_provider_get", return_value=fake_resp):
            details = _samehadaku.get_samehadaku_anime_details(
                "https://samehadaku.email/anime/test-mirror/",
                force_refresh=True,
            )
        self.assertEqual(len(details["episodes"]), 2)
        self.assertEqual(details["episodes"][0]["episode"], "1")


class GraphQLNullAndWatchScrobbleTests(_IsolatedB5Base):
    """AUD-06 & AUD-08: GraphQL null resilience & direct MAL scrobble when main is __main__."""

    def test_anilist_handles_null_nested_fields_and_null_data_without_crash(self):
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = {
            "data": {
                "Media": {
                    "id": 777,
                    "idMal": 888,
                    "title": {"english": None, "romaji": "Null Safe Anime"},
                    "description": None,
                    "episodes": None,
                    "duration": None,
                    "format": "TV",
                    "season": None,
                    "seasonYear": None,
                    "status": "FINISHED",
                    "studios": None,
                    "genres": None,
                    "averageScore": None,
                    "nextAiringEpisode": None,
                    "coverImage": None,
                    "bannerImage": None,
                    "characters": None,
                    "relations": {"edges": [{"relationType": None, "node": {"id": 1, "type": "ANIME", "title": None, "coverImage": None}}]},
                    "recommendations": {"nodes": [None, {"mediaRecommendation": None}]},
                }
            }
        }
        with patch.object(_anilist.requests, "post", return_value=fake_resp):
            meta = _anilist.get_anilist_info("Null Safe Anime")
        self.assertIsNotNone(meta)
        self.assertEqual(meta["title"], "Null Safe Anime")
        self.assertEqual(meta["characters"], [])
        self.assertEqual(_constants.ANILIST_UNAVAILABLE_UNTIL, 0.0)

        # {"data": null} in studio & schedule must not raise AttributeError
        null_data_resp = MagicMock()
        null_data_resp.status_code = 200
        null_data_resp.json.return_value = {"data": None}
        with patch.object(_anilist.requests, "post", return_value=null_data_resp):
            studio_payload, _ = _anilist.fetch_anilist_studio_projects("Nonexistent")
        self.assertIsNone(studio_payload)

    def test_external_anime_tags_with_null_rank_do_not_crash(self):
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = {
            "data": {
                "Media": {
                    "id": 101,
                    "idMal": 202,
                    "title": {"english": "Tag Test", "romaji": "Tag Test"},
                    "coverImage": {"extraLarge": "https://s4.anilist.co/x.jpg"},
                    "tags": [
                        {"name": "Action", "rank": None, "isMediaSpoiler": False},
                        {"name": "Drama", "rank": 90, "isMediaSpoiler": False},
                    ],
                }
            }
        }
        with patch.object(_metadata.requests, "post", return_value=fake_resp):
            res = _metadata.fetch_external_anime_metadata(anilist_id=101)
        self.assertIsNotNone(res)
        self.assertEqual(res["tags"], ["Drama", "Action"])

    def test_mark_episode_watched_calls_mal_scrobble_when_main_not_in_sys_modules(self):
        orig_main = sys.modules.pop("main", None)
        try:
            with patch.object(_mal, "trigger_mal_scrobble_if_enabled") as mock_scrobble, \
                 patch.object(_mal, "clear_mal_scrobble_record") as mock_clear:
                _watch.mark_episode_watched("Frieren", "Ep 01.mkv")
                _watch.mark_episode_unwatched("Frieren", "Ep 01.mkv")
            mock_scrobble.assert_called_once_with("Frieren", "Ep 01.mkv")
            mock_clear.assert_called_once_with("Frieren", "Ep 01.mkv")
        finally:
            if orig_main is not None:
                sys.modules["main"] = orig_main


class ConcurrencyAndCacheTtlTests(_IsolatedB5Base):
    """AUD-09 & AUD-12: Settings TOCTOU, HTTP 416 close, AniSkip None, MAL token/cache, TTL."""

    def test_load_settings_does_not_poison_cache_on_concurrent_save(self):
        _settings.save_settings({"theme_preset": "dark-blue", "setup_completed": True})

        orig_norm = _settings.normalize_shortcuts
        saved_v2 = threading.Event()

        def slow_norm_then_save_v2(val):
            if not saved_v2.is_set():
                saved_v2.set()
                # Concurrent save writes v2 (different size/mtime) while v1 is being normalized
                _settings.save_settings({"theme_preset": "dark-rose", "setup_completed": True, "mal_client_id": "v2-client"})
            return orig_norm(val)

        with patch.object(_settings, "normalize_shortcuts", side_effect=slow_norm_then_save_v2):
            v1_loaded = _settings.load_settings()

        self.assertEqual(v1_loaded["theme_preset"], "dark-blue")
        # Next load MUST see v2, NOT poisoned v1 cached under v2's stat key!
        v2_loaded = _settings.load_settings()
        self.assertEqual(v2_loaded["theme_preset"], "dark-rose")
        self.assertEqual(v2_loaded["mal_client_id"], "v2-client")

    def test_download_http_416_closes_first_and_second_responses(self):
        task_id = "b5-416-test"
        save_path = os.path.join(self.library, "ep01.mkv")
        temp_path = save_path + ".part"
        with open(temp_path, "wb") as f:
            f.write(b"stale-partial-bytes")

        resp_416 = MagicMock()
        resp_416.status_code = 416
        resp_416.headers = {}

        resp_200 = MagicMock()
        resp_200.status_code = 200
        resp_200.headers = {"Content-Type": "video/x-matroska", "Content-Length": "10"}
        resp_200.iter_content.return_value = [b"0123456789"]

        with _dm._TASKS_LOCK:
            _dm._DOWNLOAD_TASKS[task_id] = {
                "task_id": task_id,
                "status": "downloading",
                "run_id": 1,
                "save_path": save_path,
                "temp_path": temp_path,
            }

        try:
            with patch.object(_dm, "validate_external_provider_url", return_value=(True, "https://cdn.example/ep.mkv", "")), \
                 patch.object(_dm, "safe_provider_get", side_effect=[resp_416, resp_200]), \
                 patch.object(_dm, "_process_download_queue"), \
                 patch("anibase.scanner.sync_anime_to_db"), \
                 patch("anibase.watcher.queue_anime_sync"):
                _dm._download_worker(
                    task_id,
                    "https://cdn.example/ep.mkv",
                    save_path,
                    temp_path,
                    threading.Event(),
                    threading.Event(),
                    anime_name="",
                    matched_anime=None,
                    run_id=1,
                )
            resp_416.close.assert_called_once()
            resp_200.close.assert_called_once()
            self.assertTrue(os.path.isfile(save_path))
        finally:
            with _dm._TASKS_LOCK:
                _dm._DOWNLOAD_TASKS.pop(task_id, None)

    def test_aniskip_handles_null_interval_times_without_typeerror(self):
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = {
            "results": [
                {"skipType": "op", "interval": {"startTime": None, "endTime": 89.5}},
                {"skipType": "ed", "interval": {"startTime": "bad", "endTime": None}},
            ]
        }
        with patch.object(_aniskip.requests, "get", return_value=fake_resp):
            data = _aniskip.get_aniskip_times(mal_id=52991, episode_num=1)
        self.assertTrue(data["found"])
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["start"], 0.0)
        self.assertEqual(data["results"][0]["end"], 89.5)

    def test_mal_expired_token_returns_none_on_refresh_error_and_animelist_keys_include_offset(self):
        expired_auth = {
            "access_token": "expired-tok",
            "refresh_token": "ref-tok",
            "expires_at": time.time() - 3600,
        }
        with patch.object(_mal, "load_mal_auth", return_value=expired_auth), \
             patch.object(_mal, "load_settings", return_value={"mal_client_id": "cid"}), \
             patch.object(_mal.requests, "post", side_effect=OSError("offline")):
            self.assertIsNone(_mal.get_valid_mal_token())

        p0 = _mal.get_mal_animelist_cache_path("watching", limit=100, offset=0)
        p1 = _mal.get_mal_animelist_cache_path("watching", limit=50, offset=50)
        self.assertNotEqual(p0, p1)

    def test_external_anime_cache_respects_ttl_and_releasing_without_next_airing_not_busting(self):
        # 1. External RELEASING cache older than 6h must refresh
        ext_file = os.path.join(_constants.METADATA_CACHE, "external_4242.json")
        with open(ext_file, "w", encoding="utf-8") as f:
            json.dump({"id": 4242, "status": "RELEASING", "provider": "AniList", "characters": []}, f)
        old_ts = time.time() - (7 * 3600)
        os.utime(ext_file, (old_ts, old_ts))

        refreshed = {"id": 4242, "status": "FINISHED", "provider": "AniList", "characters": []}
        with patch.object(_metadata, "fetch_external_anime_metadata", return_value=refreshed) as mock_fetch:
            res = _metadata.get_cached_external_anime_info(anilist_id=4242)
        self.assertEqual(mock_fetch.call_count, 1)
        self.assertEqual(res["status"], "FINISHED")

        # 2. Fresh local RELEASING cache without next_airing must NOT trigger network refetch
        local_meta = os.path.join(_constants.METADATA_CACHE, f"{_utils.safe_cache_name('Ongoing Show')}.json")
        with open(local_meta, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "anilist_id": 555,
                    "metadata_provider": "anilist",
                    "title": "Ongoing Show",
                    "status": "RELEASING",
                    "next_airing": None,
                    "characters": [],
                    "relations": [],
                    "recommendations": [],
                },
                f,
            )
        with patch("anibase.integrations.anilist.get_anilist_info", side_effect=AssertionError("Should use fresh cache")):
            cached = _metadata.get_cached_anilist_info("Ongoing Show")
        self.assertEqual(cached["title"], "Ongoing Show")


if __name__ == "__main__":
    unittest.main()
