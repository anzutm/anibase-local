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
from anibase import metadata as _metadata
from anibase import settings as _settings
from anibase import utils as _utils
from anibase import watch as _watch
from anibase import watcher as _watcher
from anibase.integrations import anilist as _anilist
from anibase.integrations import aniskip as _aniskip
from anibase.integrations import mal as _mal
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
    """AUD-02: Tenrai missing images fallback."""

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


class SeasonPartMatchingTests(_IsolatedB5Base):
    """AUD-05 & AUD-11: Unified season/part guards & numeric/CJK titles."""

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


class MalAccountIsolationTests(_IsolatedB5Base):
    def sign_in(self, owner):
        _mal.save_mal_auth({
            "access_token": f"token-{owner}", "user_id": owner,
            "expires_at": time.time() + 3600, "username": f"User {owner}",
        })

    def test_stale_profile_and_animelist_responses_cannot_publish(self):
        self.sign_in(1)

        def profile_response(*args, **kwargs):
            _mal.clear_mal_auth()
            self.sign_in(2)
            return {"id": 1, "name": "User 1"}

        with patch.object(_mal, "fetch_mal_user_profile", side_effect=profile_response):
            self.assertIsNone(_mal.get_mal_user_full_profile(force=True)["user"])
        self.assertEqual(_mal.load_mal_auth()["user_id"], 2)
        self.assertIsNone(_mal.load_mal_profile_cache())

        self.sign_in(1)
        def list_response(*args, **kwargs):
            self.sign_in(2)
            response = MagicMock(status_code=200)
            response.json.return_value = {"data": [{"node": {"id": 55}}]}
            return response

        with patch.object(_mal.requests, "get", side_effect=list_response):
            self.assertEqual(_mal.get_mal_user_animelist(force=True), [])
        self.assertIsNone(_mal.load_mal_animelist_cache("watching"))
        self.assertFalse(os.path.exists(_mal.get_mal_animelist_cache_path("watching")))

    def test_late_token_refresh_does_not_restore_previous_auth(self):
        _mal.save_mal_auth({
            "access_token": "expired", "refresh_token": "refresh", "user_id": 1,
            "client_id": "test-client", "expires_at": 0,
        })

        def refresh_response(*args, **kwargs):
            _mal.clear_mal_auth()
            self.sign_in(2)
            response = MagicMock(status_code=200)
            response.json.return_value = {"access_token": "old-account", "refresh_token": "updated"}
            return response

        with patch.object(_mal.requests, "post", side_effect=refresh_response):
            self.assertIsNone(_mal.get_valid_mal_token())
        self.assertEqual(_mal.load_mal_auth()["access_token"], "token-2")

    def test_queue_history_and_status_belong_to_their_original_account(self):
        # Rows without ownership from earlier versions remain stored and ineligible for replay.
        with _db.db_connection() as conn:
            conn.execute("""
                INSERT INTO mal_pending_scrobbles (anime_name, episode, ep_num, created_at)
                VALUES ('Legacy', 'Ep 01.mkv', 1, 0)
            """)
        self.sign_in(1)
        self.assertTrue(_mal.enqueue_pending_scrobble("Anime", "Ep 01.mkv", ep_num=1, mal_id=55))
        _mal.record_mal_scrobble(55, 1)
        response = MagicMock(status_code=200)
        response.json.return_value = {"my_list_status": {"status": "completed"}}
        with patch.object(_mal.requests, "get", return_value=response):
            self.assertEqual(_mal.get_mal_user_anime_status(55)["status"], "completed")

        self.sign_in(2)
        self.assertEqual(_mal.get_pending_scrobbles(), [])
        self.assertEqual(_mal.load_mal_scrobble_history(), {})
        with patch.object(_mal.requests, "get", side_effect=_mal.requests.Timeout):
            self.assertIsNone(_mal.get_mal_user_anime_status(55))
        self.assertTrue(_mal.enqueue_pending_scrobble("Anime", "Ep 01.mkv", ep_num=1, mal_id=55))
        other_id = _mal.get_pending_scrobbles()[0]["id"]

        self.sign_in(1)
        pending = _mal.get_pending_scrobbles()
        self.assertEqual(len(pending), 1)
        self.assertNotEqual(pending[0]["id"], other_id)
        self.assertIn("55_1", _mal.load_mal_scrobble_history())
        with _db.db_connection() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM mal_pending_scrobbles").fetchone()[0], 3)

    def test_logout_invalidates_callback_in_flight(self):
        _settings.save_settings({"mal_client_id": "test-client"})
        first = "http://localhost/api/mal/callback"
        _mal.start_mal_oauth("first", "verifier", first, "test-client")
        self.assertIsNotNone(_mal.claim_mal_oauth("first"))
        _mal.clear_mal_auth()
        self.sign_in(2)
        self.assertFalse(_mal.complete_mal_oauth("first", "test-client", {"access_token": "old", "user_id": 1}))
        self.assertEqual(_mal.load_mal_auth()["user_id"], 2)

    def test_replay_respects_remote_progress_and_preserves_newer_queue_revision(self):
        self.sign_in(1)
        _settings.save_settings({"mal_scrobble_enabled": True})
        self.assertTrue(_mal.enqueue_pending_scrobble("Anime", "Ep 01.mkv", 1, 55))
        with patch.object(_mal, "_fetch_mal_anime_status", return_value={
            "ok": True, "data": {"status": "watching", "num_episodes_watched": 9},
        }), patch.object(_mal.requests, "patch") as send:
            result = _mal.flush_pending_scrobbles()
        send.assert_not_called()
        self.assertEqual(result["succeeded"], 1)
        self.assertEqual(result["remaining"], 0)

        self.assertTrue(_mal.enqueue_pending_scrobble("Anime", "Ep 01.mkv", 1, 55))

        def enqueue_during_send(*args, **kwargs):
            self.assertTrue(_mal.enqueue_pending_scrobble("Anime", "Ep 01.mkv", 2, 55))
            response = MagicMock(status_code=200)
            response.json.return_value = {"num_episodes_watched": 1}
            return response

        with patch.object(_mal, "_fetch_mal_anime_status", return_value={"ok": True, "data": None}), \
             patch.object(_mal.requests, "patch", side_effect=enqueue_during_send):
            result = _mal.flush_pending_scrobbles()
        self.assertEqual(result["remaining"], 1)
        self.assertEqual(_mal.get_pending_scrobbles()[0]["ep_num"], 2)

    def test_manual_progress_fences_older_queue_and_rate_limit_stops_flush(self):
        self.sign_in(1)
        _settings.save_settings({"mal_scrobble_enabled": True})
        self.assertTrue(_mal.enqueue_pending_scrobble("Anime", "Ep 05.mkv", 5, 55))
        success = MagicMock(status_code=200)
        success.json.return_value = {"num_episodes_watched": 2}
        with patch.object(_mal.requests, "patch", return_value=success):
            self.assertTrue(_mal.update_mal_user_anime_status(55, num_watched=2)["ok"])
        with patch.object(_mal.requests, "get") as remote_status:
            self.assertEqual(_mal.flush_pending_scrobbles()["succeeded"], 1)
        remote_status.assert_not_called()

        self.assertTrue(_mal.enqueue_pending_scrobble("Anime", "Ep 06.mkv", 6, 55))
        self.assertTrue(_mal.enqueue_pending_scrobble("Other", "Ep 01.mkv", 1, 56))
        rate_limit = MagicMock(status_code=429, headers={"Retry-After": "120"})
        with patch.object(_mal, "_MAL_RETRY_UNTIL", 0), \
             patch.object(_mal.requests, "get", return_value=rate_limit) as remote_status, \
             patch.object(_mal.requests, "patch") as send:
            result = _mal.flush_pending_scrobbles()
            self.assertGreater(_mal._mal_cooldown_remaining(), 110)
        self.assertEqual(result["reason"], "rate_limited")
        self.assertEqual(result["remaining"], 2)
        remote_status.assert_called_once()
        send.assert_not_called()

    def test_parallel_expiring_tokens_share_one_refresh(self):
        from concurrent.futures import ThreadPoolExecutor

        _mal.save_mal_auth({
            "access_token": "old", "refresh_token": "refresh", "user_id": 1,
            "client_id": "client", "expires_at": 0,
        })
        response = MagicMock(status_code=200)
        response.json.return_value = {"access_token": "new", "expires_in": 3600}
        barrier = threading.Barrier(3)

        def token():
            barrier.wait(timeout=3)
            return _mal.get_valid_mal_token()

        with patch.object(_mal.requests, "post", return_value=response) as post, ThreadPoolExecutor(3) as pool:
            futures = [pool.submit(token) for _ in range(3)]
            self.assertEqual([future.result(timeout=4) for future in futures], ["new"] * 3)
        post.assert_called_once()

    def test_connection_checks_report_failure_and_do_not_rewrite_auth(self):
        from flask import Flask
        from anibase.web.api import tracking_routes

        self.sign_in(1)
        initial = _mal.load_mal_auth()
        app = Flask(__name__)
        check = tracking_routes.mal_test_connection.__wrapped__.__wrapped__
        disconnect = tracking_routes.mal_disconnect.__wrapped__.__wrapped__
        with app.test_request_context():
            with patch("anibase.web.routes_api.fetch_mal_user_profile", return_value=None):
                result, status = check()
                self.assertEqual(status, 502)
                self.assertFalse(result.get_json()["valid"])
            with patch.object(_mal.os, "unlink", side_effect=PermissionError):
                response = disconnect()
                self.assertIn("mal_error", response.location)
        self.assertEqual(_mal.load_mal_auth(), initial)

if __name__ == "__main__":
    unittest.main()
