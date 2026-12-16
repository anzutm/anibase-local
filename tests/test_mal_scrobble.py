"""Tests for MyAnimeList auto-scrobble, OAuth PKCE authentication, and status updates."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import requests

import main


class MalScrobbleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

        self.cache_dir = self.root / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.orig_db_path = main.DB_PATH
        self.orig_auth_file = main.MAL_AUTH_FILE
        self.orig_scrobble_file = main.MAL_SCROBBLE_CACHE
        self.test_auth_file = str(self.cache_dir / "mal_auth.json")
        self.test_scrobble_file = str(self.cache_dir / "mal_scrobble_cache.json")

        main.DB_PATH = str(self.cache_dir / "library.db")
        main.init_db()
        main.MAL_AUTH_FILE = self.test_auth_file
        main.MAL_SCROBBLE_CACHE = self.test_scrobble_file
        self.addCleanup(self.restore_globals)

        self._cleanup_state()
        self.addCleanup(self._cleanup_state)

        self.video = self.root / "Episode 05.mkv"
        self.video.write_bytes(b"video content")

    def _cleanup_state(self):
        try:
            with main.db_connection() as conn:
                conn.execute("DELETE FROM anime_user_reviews")
                conn.execute("DELETE FROM mal_pending_scrobbles")
        except Exception:
            pass
        from anibase.integrations.mal import _MAL_USER_ANIME_STATUS_CACHE, _MAL_USER_ANIME_STATUS_CACHE_LOCK
        with _MAL_USER_ANIME_STATUS_CACHE_LOCK:
            _MAL_USER_ANIME_STATUS_CACHE.clear()

    def restore_globals(self):
        main.DB_PATH = self.orig_db_path
        main.MAL_AUTH_FILE = self.orig_auth_file
        main.MAL_SCROBBLE_CACHE = self.orig_scrobble_file

    def test_auth_persistence_and_status(self):
        self.assertFalse(main.is_mal_authenticated())
        self.assertEqual(main.load_mal_auth(), {})

        auth_data = {
            "access_token": "test_token_123",
            "refresh_token": "test_refresh_456",
            "expires_at": time.time() + 3600,
            "username": "AnimeFan"
        }
        main.save_mal_auth(auth_data)

        self.assertTrue(main.is_mal_authenticated())
        loaded = main.load_mal_auth()
        self.assertEqual(loaded.get("username"), "AnimeFan")
        self.assertEqual(loaded.get("access_token"), "test_token_123")

        # Pastikan berkas di disk terenkripsi dan token plaintext tidak bocor
        with open(self.test_auth_file, "r", encoding="utf-8") as f:
            raw_on_disk = json.load(f)
        self.assertTrue(raw_on_disk.get("encrypted"))
        self.assertNotIn("test_token_123", json.dumps(raw_on_disk))

        main.clear_mal_auth()
        self.assertFalse(main.is_mal_authenticated())
        self.assertEqual(main.load_mal_auth(), {})

    def test_legacy_plaintext_auto_migration(self):
        # Tulis data plaintext format lama langsung ke berkas disk
        legacy_data = {
            "access_token": "legacy_token_secret_999",
            "refresh_token": "legacy_refresh_secret_888",
            "username": "LegacyOtaku"
        }
        with open(self.test_auth_file, "w", encoding="utf-8") as f:
            json.dump(legacy_data, f)

        # load_mal_auth harus berhasil membaca data sekaligus meng-upgrade berkas di disk
        loaded = main.load_mal_auth()
        self.assertEqual(loaded.get("access_token"), "legacy_token_secret_999")
        self.assertEqual(loaded.get("username"), "LegacyOtaku")

        # Verifikasi bahwa file di disk sekarang telah dienkripsi secara otomatis
        with open(self.test_auth_file, "r", encoding="utf-8") as f:
            raw_migrated = json.load(f)
        self.assertTrue(raw_migrated.get("encrypted"))
        self.assertNotIn("legacy_token_secret_999", json.dumps(raw_migrated))

    def test_get_valid_mal_token_active(self):
        auth_data = {
            "access_token": "valid_token",
            "refresh_token": "refresh_token",
            "expires_at": time.time() + 1800,
            "username": "AnimeFan"
        }
        main.save_mal_auth(auth_data)
        self.assertEqual(main.get_valid_mal_token(), "valid_token")

    def test_get_valid_mal_token_refreshes_when_expired(self):
        auth_data = {
            "access_token": "old_token",
            "refresh_token": "refresh_abc",
            "expires_at": time.time() - 100,  # Expired
            "username": "AnimeFan"
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "access_token": "new_refreshed_token",
            "refresh_token": "new_refresh_token",
            "expires_in": 3600
        }

        with patch.object(main, "load_settings", return_value={"mal_client_id": "mal_client_123"}), \
             patch.object(main.requests, "post", return_value=mock_resp) as mock_post:
            token = main.get_valid_mal_token()
            self.assertEqual(token, "new_refreshed_token")
            mock_post.assert_called_once()
            loaded = main.load_mal_auth()
            self.assertEqual(loaded.get("access_token"), "new_refreshed_token")

    def test_scrobble_disabled_returns_not_enabled(self):
        with patch.object(main, "load_settings", return_value={"mal_scrobble_enabled": False}):
            res = main.scrobble_episode_to_mal("Sousou no Frieren", "Episode 01.mkv")
            self.assertFalse(res["ok"])
            self.assertEqual(res["reason"], "not_enabled")

    def test_scrobble_success_and_deduplication(self):
        auth_data = {
            "access_token": "test_token",
            "user_id": 1,
            "expires_at": time.time() + 3600,
            "username": "AnimeFan"
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "OK"

        settings = {
            "mal_scrobble_enabled": True,
            "mal_client_id": "client_1",
            "mal_scrobble_threshold": 90
        }
        anilist_info = {
            "mal_id": 52991,
            "episodes": 28
        }

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            # 1. First scrobble must succeed and call MAL API with watching status
            res = main.scrobble_episode_to_mal("Sousou no Frieren", "Sousou no Frieren - 05.mkv")
            self.assertTrue(res["ok"])
            self.assertEqual(res["ep_num"], 5)
            self.assertEqual(res["status"], "watching")
            self.assertEqual(res["mal_id"], 52991)
            mock_patch.assert_called_once()
            call_kwargs = mock_patch.call_args
            self.assertEqual(call_kwargs[1]["data"]["num_watched_episodes"], 5)
            self.assertEqual(call_kwargs[1]["data"]["status"], "watching")

            # 2. Second scrobble for the same episode must be deduplicated
            mock_patch.reset_mock()
            res2 = main.scrobble_episode_to_mal("Sousou no Frieren", "Sousou no Frieren - 05.mkv")
            self.assertTrue(res2["ok"])
            self.assertTrue(res2.get("already_scrobbled"))
            mock_patch.assert_not_called()

            # 3. Unwatching clears the record
            main.clear_mal_scrobble_record("Sousou no Frieren", "Sousou no Frieren - 05.mkv")
            # Now it can scrobble again
            res3 = main.scrobble_episode_to_mal("Sousou no Frieren", "Sousou no Frieren - 05.mkv")
            self.assertTrue(res3["ok"])
            self.assertFalse(res3.get("already_scrobbled", False))
            mock_patch.assert_called_once()

    def test_scrobble_sets_completed_on_final_episode(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200

        settings = {"mal_scrobble_enabled": True}
        anilist_info = {"mal_id": 12345, "episodes": 12}

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            res = main.scrobble_episode_to_mal("Test Anime", "Test Anime - 12.mkv")
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "completed")
            call_kwargs = mock_patch.call_args
            self.assertEqual(call_kwargs[1]["data"]["status"], "completed")

    def test_scrobble_ongoing_releasing_anime_stays_watching(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200

        settings = {"mal_scrobble_enabled": True}
        anilist_info = {
            "mal_id": 99999,
            "episodes": 24,
            "status": "RELEASING"
        }

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            # Episode 14 of 24 currently airing anime
            res = main.scrobble_episode_to_mal("Uchi no Otouto-domo ga Sumimasen", "Episode 14.mkv")
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "watching")
            self.assertEqual(res["ep_num"], 14)
            call_kwargs = mock_patch.call_args
            self.assertEqual(call_kwargs[1]["data"]["status"], "watching")
            self.assertEqual(call_kwargs[1]["data"]["num_watched_episodes"], 14)

    def test_scrobble_does_not_use_local_file_count_to_mark_completed(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200

        settings = {"mal_scrobble_enabled": True}
        # Metadata shows 12 episodes total, currently airing
        anilist_info = {
            "mal_id": 88888,
            "episodes": 12,
            "status": "RELEASING"
        }

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            # Simulate only having 1 local file on disk
            with main.db_connection() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO anime_library (name, episodes, status) VALUES (?, ?, ?)",
                    ("Doumo Majo", 1, "RELEASING")
                )
            res = main.scrobble_episode_to_mal("Doumo Majo", "Episode 01.mkv")
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "watching")
            self.assertEqual(res["ep_num"], 1)
            call_kwargs = mock_patch.call_args
            self.assertEqual(call_kwargs[1]["data"]["status"], "watching")
            self.assertEqual(call_kwargs[1]["data"]["num_watched_episodes"], 1)

    def test_oauth_login_endpoint_redirects_with_pkce(self):
        with patch.object(main, "is_setup_complete", return_value=True), \
             patch.object(main, "load_settings", return_value={"mal_client_id": "test_client_id_999"}):
            client = main.app.test_client()
            resp = client.get("/api/mal/login")
            self.assertEqual(resp.status_code, 302)
            location = resp.headers.get("Location", "")
            self.assertIn("myanimelist.net/v1/oauth2/authorize", location)
            self.assertIn("client_id=test_client_id_999", location)
            self.assertIn("code_challenge=", location)
            self.assertIn("code_challenge_method=plain", location)
            self.assertIn("response_type=code", location)

    def test_oauth_login_post_saves_client_id_and_redirects(self):
        settings_store = {}
        def mock_save(s):
            settings_store.update(s)
        with patch.object(main, "is_setup_complete", return_value=True), \
             patch.object(main, "load_settings", side_effect=lambda: dict(settings_store)), \
             patch.object(main, "save_settings", side_effect=mock_save):
            client = main.app.test_client()
            resp = client.post(
                "/api/mal/login",
                headers={"X-Action-Token": main.get_action_token()},
                data={"mal_client_id": "fresh_posted_client_id"},
            )
            self.assertEqual(resp.status_code, 302)
            location = resp.headers.get("Location", "")
            self.assertIn("client_id=fresh_posted_client_id", location)
            self.assertEqual(settings_store.get("mal_client_id"), "fresh_posted_client_id")

    def test_oauth_login_missing_client_id_redirects_with_error(self):
        with patch.object(main, "is_setup_complete", return_value=True), \
             patch.object(main, "DEFAULT_MAL_CLIENT_ID", ""), \
             patch.object(main, "load_settings", return_value={}):
            client = main.app.test_client()
            resp = client.get("/api/mal/login")
            self.assertEqual(resp.status_code, 302)
            self.assertIn("/settings?mal_error=", resp.headers.get("Location", ""))

    def test_oauth_callback_endpoint_exchanges_token(self):
        from anibase.integrations.mal import start_mal_oauth
        start_mal_oauth("state_123", "verifier_abc", "http://localhost/api/mal/callback", "my_client_id")

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "access_token": "new_access_token",
            "refresh_token": "new_refresh_token",
            "expires_in": 3600
        }

        with patch.object(main, "is_setup_complete", return_value=True), \
             patch.object(main, "load_settings", return_value={"mal_client_id": "my_client_id", "mal_scrobble_enabled": False}), \
             patch.object(main, "save_settings") as mock_save_settings, \
             patch.object(main, "fetch_mal_user_profile", return_value={"id": 1, "name": "OtakuUser", "picture": "http://img.jpg"}), \
             patch.object(main.requests, "post", return_value=mock_resp):
            client = main.app.test_client()
            resp = client.get("/api/mal/callback?code=mal_auth_code_123&state=state_123")
            self.assertEqual(resp.status_code, 302)
            self.assertIn("mal_connected=1", resp.headers.get("Location", ""))

            auth = main.load_mal_auth()
            self.assertEqual(auth.get("access_token"), "new_access_token")
            self.assertEqual(auth.get("username"), "OtakuUser")
            mock_save_settings.assert_called_once()

    def test_mal_status_endpoint(self):
        main.save_mal_auth({"access_token": "tok_1", "username": "Otaku"})
        with patch.object(main, "is_setup_complete", return_value=True), \
             patch.object(main, "load_settings", return_value={"mal_scrobble_enabled": True, "mal_client_id": "cid", "mal_scrobble_threshold": 85}):
            client = main.app.test_client()
            resp = client.get("/api/mal/status")
            self.assertEqual(resp.status_code, 200)
            data = resp.get_json()
            self.assertTrue(data["connected"])
            self.assertEqual(data["username"], "Otaku")
            self.assertTrue(data["scrobble_enabled"])
            self.assertEqual(data["threshold"], 85)
            self.assertIn("pending_scrobbles", data)

    def test_offline_scrobble_queue_and_flush(self):
        main.save_mal_auth({"access_token": "valid_token", "username": "OtakuUser", "user_id": 1})
        settings = {"mal_scrobble_enabled": True}

        # Clear any existing pending items in DB
        with main.db_connection() as conn:
            conn.execute("DELETE FROM mal_pending_scrobbles")

        # 1. Enqueue manually & test get_pending_scrobbles
        enqueued = main.enqueue_pending_scrobble("Sousou no Frieren", "Sousou no Frieren - 06.mkv", ep_num=6, mal_id=52991)
        self.assertTrue(enqueued)

        items = main.get_pending_scrobbles()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["anime_name"], "Sousou no Frieren")
        self.assertEqual(items[0]["ep_num"], 6)

        # 2. Simulate failed scrobble due to network exception -> automatically enqueues
        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "is_mal_authenticated", return_value=True), \
             patch.object(main, "get_valid_mal_token", return_value="valid_token"), \
             patch.object(main, "get_cached_anilist_info", return_value={"mal_id": 52991}), \
             patch("anibase.integrations.mal.get_mal_user_anime_status", return_value=None), \
             patch("anibase.integrations.mal.time.sleep", return_value=None), \
             patch.object(main.requests, "patch", side_effect=requests.RequestException("Connection error")):
            res = main.scrobble_episode_to_mal("Sousou no Frieren", "Sousou no Frieren - 07.mkv", ep_num=7)
            self.assertFalse(res.get("ok"))

        items = main.get_pending_scrobbles()
        self.assertEqual(len(items), 2)

        # 3. Flush pending scrobbles when connection is restored
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "is_mal_authenticated", return_value=True), \
             patch.object(main, "get_valid_mal_token", return_value="valid_token"), \
             patch.object(main, "get_cached_anilist_info", return_value={"mal_id": 52991}), \
             patch("anibase.integrations.mal._fetch_mal_anime_status", return_value={"ok": True, "data": None}), \
             patch("anibase.integrations.mal.time.sleep", return_value=None), \
             patch.object(main.requests, "patch", return_value=mock_resp):
            flush_res = main.flush_pending_scrobbles()
            self.assertEqual(flush_res.get("succeeded"), 2)
            self.assertEqual(flush_res.get("remaining"), 0)

        # Confirm queue is now empty
        items = main.get_pending_scrobbles()
        self.assertEqual(len(items), 0)

    def test_scrobble_rewatch_completed_anime_keeps_completed_and_sets_rewatching(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status": "completed", "num_episodes_watched": 1, "is_rewatching": True}

        settings = {"mal_scrobble_enabled": True, "mal_rewatch_mode": "rewatch"}
        anilist_info = {"mal_id": 36882, "episodes": 13, "status": "FINISHED"}

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main, "get_mal_user_anime_status", return_value={"status": "completed", "is_rewatching": False}), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            res = main.scrobble_episode_to_mal("Arifureta", "Arifureta - 01.mkv", ep_num=1)
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "completed")
            self.assertTrue(res["is_rewatching"])
            mock_patch.assert_called_once()
            call_kwargs = mock_patch.call_args
            self.assertEqual(call_kwargs[1]["data"]["status"], "completed")
            self.assertEqual(call_kwargs[1]["data"]["num_watched_episodes"], 1)
            self.assertEqual(call_kwargs[1]["data"]["is_rewatching"], "true")

    def test_scrobble_rewatch_completed_anime_final_episode_clears_rewatching(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status": "completed", "num_episodes_watched": 13, "is_rewatching": False}

        settings = {"mal_scrobble_enabled": True, "mal_rewatch_mode": "rewatch"}
        anilist_info = {"mal_id": 36882, "episodes": 13, "status": "FINISHED"}

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main, "get_mal_user_anime_status", return_value={"status": "completed", "is_rewatching": True}), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            res = main.scrobble_episode_to_mal("Arifureta", "Arifureta - 13.mkv", ep_num=13)
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "completed")
            self.assertFalse(res["is_rewatching"])
            mock_patch.assert_called_once()
            call_kwargs = mock_patch.call_args
            self.assertEqual(call_kwargs[1]["data"]["status"], "completed")
            self.assertEqual(call_kwargs[1]["data"]["num_watched_episodes"], 13)
            self.assertEqual(call_kwargs[1]["data"]["is_rewatching"], "false")

    def test_scrobble_rewatch_mode_ignore_skips_mal_call(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        settings = {"mal_scrobble_enabled": True, "mal_rewatch_mode": "ignore"}
        anilist_info = {"mal_id": 36882, "episodes": 13, "status": "FINISHED"}

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main, "get_mal_user_anime_status", return_value={"status": "completed"}), \
             patch.object(main.requests, "patch") as mock_patch:
            res = main.scrobble_episode_to_mal("Arifureta", "Arifureta - 01.mkv", ep_num=1)
            self.assertTrue(res["ok"])
            self.assertTrue(res.get("already_completed"))
            mock_patch.assert_not_called()

    def test_scrobble_rewatch_mode_revert_reverts_to_watching(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status": "watching", "num_episodes_watched": 1}

        settings = {"mal_scrobble_enabled": True, "mal_rewatch_mode": "revert"}
        anilist_info = {"mal_id": 36882, "episodes": 13, "status": "FINISHED"}

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_cached_anilist_info", return_value=anilist_info), \
             patch.object(main, "get_mal_user_anime_status", return_value={"status": "completed"}), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            res = main.scrobble_episode_to_mal("Arifureta", "Arifureta - 01.mkv", ep_num=1)
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "watching")
            call_kwargs = mock_patch.call_args
            self.assertEqual(call_kwargs[1]["data"]["status"], "watching")
            self.assertEqual(call_kwargs[1]["data"]["num_watched_episodes"], 1)

    def test_get_mal_user_anime_status_caching(self):
        main.save_mal_auth({"access_token": "tok_123", "user_id": 1})
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "my_list_status": {
                "status": "completed",
                "num_episodes_watched": 12,
                "score": 9,
                "is_rewatching": False
            }
        }
        with patch.object(main, "get_valid_mal_token", return_value="tok_123"), \
             patch.object(main.requests, "get", return_value=mock_resp) as mock_get:
            status1 = main.get_mal_user_anime_status(77777, force=True)
            self.assertEqual(status1.get("status"), "completed")
            self.assertEqual(mock_get.call_count, 1)

            # Subsequent call within TTL should return from in-memory cache without calling API
            status2 = main.get_mal_user_anime_status(77777, force=False)
            self.assertEqual(status2.get("status"), "completed")
            self.assertEqual(mock_get.call_count, 1)

    def test_scrobble_nested_season_resolves_season_mal_id(self):
        auth_data = {
            "access_token": "test_token",
            "expires_at": time.time() + 3600
        }
        main.save_mal_auth(auth_data)

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status": "watching", "num_episodes_watched": 1}

        settings = {"mal_scrobble_enabled": True, "mal_rewatch_mode": "rewatch"}
        season2_meta = {
            "mal_id": 40507,
            "episodes": 12,
            "title": "Arifureta Season 2",
            "status": "FINISHED"
        }

        def mock_get_status(mal_id, token=None, force=False):
            if mal_id == 36882:
                return {"status": "completed", "is_rewatching": False}
            return None

        with patch.object(main, "load_settings", return_value=settings), \
             patch.object(main, "get_season_anilist_info", return_value=season2_meta), \
             patch.object(main, "get_mal_user_anime_status", side_effect=mock_get_status), \
             patch.object(main.requests, "patch", return_value=mock_resp) as mock_patch:
            res = main.scrobble_episode_to_mal("Arifureta", "Season 2/Episode 01.mkv", ep_num=1)
            self.assertTrue(res["ok"])
            self.assertEqual(res["mal_id"], 40507)
            self.assertEqual(res["status"], "watching")
            self.assertFalse(res.get("is_rewatching", False))
            mock_patch.assert_called_once()
            call_url = mock_patch.call_args[0][0]
            self.assertIn("/anime/40507/my_list_status", call_url)
            self.assertNotIn("36882", call_url)
            self.assertEqual(mock_patch.call_args[1]["data"]["status"], "watching")
            self.assertEqual(mock_patch.call_args[1]["data"]["num_watched_episodes"], 1)

    def test_resolve_episode_metadata_season_and_movie(self):
        # 1. Season folder resolution
        season2_meta = {"mal_id": 40507, "episodes": 12, "title": "Arifureta Season 2"}
        with patch.object(main, "get_season_anilist_info", return_value=season2_meta):
            res = main.resolve_episode_metadata("Arifureta", "Season 2/Episode 01.mkv")
            self.assertEqual(res["mal_id"], 40507)
            self.assertEqual(res["metadata_name"], "Arifureta Season 2")
            self.assertEqual(res["total_episodes"], 12)

        # 2. Movie resolution
        movie_meta = {"mal_id": 32281, "episodes": 1, "title": "Kimi no Na wa."}
        with patch.object(main, "get_cached_anilist_info", return_value=movie_meta):
            res = main.resolve_episode_metadata("Movies", "Kimi no Na wa [1080p].mkv")
            self.assertEqual(res["mal_id"], 32281)
            self.assertEqual(res["total_episodes"], 1)

    def test_token_health_and_info(self):
        from anibase.integrations.mal import get_mal_token_info

        # 1. Disconnected
        disconnected_info = get_mal_token_info({})
        self.assertFalse(disconnected_info["authenticated"])
        self.assertEqual(disconnected_info["status"], "disconnected")
        self.assertEqual(disconnected_info["badge_class"], "badge-neutral")

        # 2. Expired token
        expired_auth = {
            "access_token": "expired_tok",
            "expires_at": time.time() - 300,
            "username": "ExpiredUser"
        }
        expired_info = get_mal_token_info(expired_auth)
        self.assertTrue(expired_info["authenticated"])
        self.assertTrue(expired_info["is_expired"])
        self.assertEqual(expired_info["status"], "expired")
        self.assertEqual(expired_info["badge_class"], "badge-danger")

        # 3. Expiring soon token (< 3 days)
        soon_auth = {
            "access_token": "soon_tok",
            "expires_at": time.time() + 7200,  # 2 hours
            "username": "SoonUser"
        }
        soon_info = get_mal_token_info(soon_auth)
        self.assertTrue(soon_info["authenticated"])
        self.assertFalse(soon_info["is_expired"])
        self.assertEqual(soon_info["status"], "expiring_soon")
        self.assertEqual(soon_info["badge_class"], "badge-warning")

        # 4. Valid token (> 3 days)
        valid_auth = {
            "access_token": "valid_tok",
            "expires_at": time.time() + 86400 * 20,  # 20 days
            "username": "ValidUser"
        }
        valid_info = get_mal_token_info(valid_auth)
        self.assertTrue(valid_info["authenticated"])
        self.assertFalse(valid_info["is_expired"])
        self.assertEqual(valid_info["status"], "valid")
        self.assertEqual(valid_info["badge_class"], "badge-success")
        self.assertGreaterEqual(valid_info["expires_in_days"], 19)

    def test_recent_scrobbles_log(self):
        from anibase.integrations.mal import record_mal_scrobble, get_recent_mal_scrobbles

        main.save_mal_auth({"access_token": "token", "user_id": 1})

        # Pastikan awalnya kosong
        self.assertEqual(get_recent_mal_scrobbles(), [])

        # Catat 2 scrobble
        record_mal_scrobble(52991, 1, status="watching", title="Sousou no Frieren")
        time.sleep(0.01)
        record_mal_scrobble(52991, 2, status="completed", title="Sousou no Frieren")

        recent = get_recent_mal_scrobbles(limit=10)
        self.assertEqual(len(recent), 2)
        # Urutan descending: item kedua yang direkam harus berada di index 0
        self.assertEqual(recent[0]["ep_num"], 2)
        self.assertEqual(recent[0]["status"], "completed")
        self.assertEqual(recent[0]["title"], "Sousou no Frieren")
        self.assertEqual(recent[1]["ep_num"], 1)
        self.assertEqual(recent[1]["status"], "watching")

    def test_api_mal_test_connection_and_recent_endpoints(self):
        import anibase.constants as _constants
        test_settings_file = str(self.root / "settings.json")
        with patch.object(_constants, "SETTINGS_FILE", test_settings_file), \
             patch("anibase.web.helpers.is_setup_complete", return_value=True):
            from anibase.settings import get_action_token
            action_token = get_action_token()
            client = main.app.test_client()

            # 1. Unauthenticated test-connection -> 401
            res = client.post("/api/mal/test-connection", headers={"X-Action-Token": action_token})
            self.assertEqual(res.status_code, 401)

            # 2. Authenticated test-connection
            auth_data = {
                "access_token": "valid_token_abc",
                "refresh_token": "valid_refresh_def",
                "expires_at": time.time() + 86400 * 10,
                "username": "AnimeLover"
            }
            main.save_mal_auth(auth_data)

            mock_profile = {
                "id": 12345,
                "name": "AnimeLover",
                "picture": {"large": "https://cdn.myanimelist.net/images/user.jpg"}
            }

            with patch("anibase.web.routes_api.fetch_mal_user_profile", return_value=mock_profile), \
                 patch("anibase.web.routes_api.get_valid_mal_token", return_value="valid_token_abc"):
                res = client.post("/api/mal/test-connection", headers={"X-Action-Token": action_token})
                self.assertEqual(res.status_code, 200)
                data = res.get_json()
                self.assertTrue(data["ok"])
                self.assertTrue(data["valid"])
                self.assertEqual(data["username"], "AnimeLover")
                self.assertIn("token_info", data)
                self.assertEqual(data["token_info"]["status"], "valid")

            # 3. GET recent-scrobbles endpoint
            res = client.get("/api/mal/recent-scrobbles?limit=5")
            self.assertEqual(res.status_code, 200)
            recent_data = res.get_json()
            self.assertTrue(recent_data["ok"])
            self.assertIn("scrobbles", recent_data)
            self.assertIn("pending", recent_data)


if __name__ == "__main__":
    unittest.main()

