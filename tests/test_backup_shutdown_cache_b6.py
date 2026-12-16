import errno
import io
import json
import logging as py_logging
import os
import socket
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

import main
from anibase import constants as _constants
from anibase import db as _db
from anibase import logging as _app_logging
from anibase import settings as _settings
from anibase import subtitles as _subtitles
from anibase import thumbnails as _thumbnails
from anibase import utils as _utils
from anibase import watch as _watch
from anibase import watcher as _watcher
from anibase.integrations import anilist as _anilist
from anibase.integrations import mal as _mal
from anibase.integrations import tenrai as _tenrai


class _IsolatedB6Base(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = self.temp_dir.name
        self.library = os.path.join(self.root, "library")
        self.cache_dir = os.path.join(self.root, "cache")
        self.log_dir = os.path.join(self.root, "logs")
        os.makedirs(self.library, exist_ok=True)
        os.makedirs(self.cache_dir, exist_ok=True)
        os.makedirs(self.log_dir, exist_ok=True)

        self._orig_anilist_unavail = _constants.ANILIST_UNAVAILABLE_UNTIL
        self._orig_tenrai_next = _constants.TENRAI_NEXT_REQUEST_AT
        _constants.ANILIST_UNAVAILABLE_UNTIL = 0.0
        _constants.TENRAI_NEXT_REQUEST_AT = 0.0
        _settings._SETTINGS_CACHE_KEY = None
        _settings._SETTINGS_CACHE_VALUE = None

        self._patches = [
            patch.object(_constants, "USER_DATA_DIR", self.root),
            patch.object(_constants, "CACHE_DIR", self.cache_dir),
            patch.object(_constants, "TEMP_DIR", os.path.join(self.root, "temp")),
            patch.object(_constants, "LOG_DIR", self.log_dir),
            patch.object(_constants, "DB_PATH", os.path.join(self.cache_dir, "library.db")),
            patch.object(_constants, "SETTINGS_FILE", os.path.join(self.cache_dir, "settings.json")),
            patch.object(_constants, "THUMBNAIL_CACHE", os.path.join(self.cache_dir, "thumbnails")),
            patch.object(_constants, "SUBTITLE_CACHE", os.path.join(self.cache_dir, "subtitles")),
            patch.object(_constants, "METADATA_CACHE", os.path.join(self.cache_dir, "metadata")),
            patch.object(_constants, "SEIYUU_CACHE", os.path.join(self.cache_dir, "seiyuu")),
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
        base_settings = _settings.get_default_settings()
        base_settings.update({
            "setup_completed": True,
            "library_paths": [self.library],
            "theme_preset": "dark-blue",
            "action_token": "b6-test-token",
        })
        _settings.save_settings(base_settings)
        self.client = main.app.test_client()
        self.host_headers = {
            "X-Anibase-Action-Token": "b6-test-token",
            "Accept": "application/json",
            "X-Requested-With": "XMLHttpRequest",
        }

    def tearDown(self):
        _watch._cancel_watch_json_flush_timer("history")
        _watch._cancel_watch_json_flush_timer("status")
        _constants.ANILIST_UNAVAILABLE_UNTIL = self._orig_anilist_unavail
        _constants.TENRAI_NEXT_REQUEST_AT = self._orig_tenrai_next
        _settings._SETTINGS_CACHE_KEY = None
        _settings._SETTINGS_CACHE_VALUE = None


class BackupAtomicRollbackTests(_IsolatedB6Base):
    """AUD-32: Version/schema validation, JSON error responses, rollback on failure, and tracker export."""

    def test_import_rejects_unsupported_version_and_bad_schema_with_json_400(self):
        # Unsupported schema version
        bad_ver = json.dumps({"format": "anibase-settings-backup", "version": 99, "settings": {}}).encode("utf-8")
        resp = self.client.post(
            "/settings/backup/import",
            data={"backup_file": (io.BytesIO(bad_ver), "backup.json")},
            headers=self.host_headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 400)
        body = resp.get_json()
        self.assertFalse(body["ok"])
        self.assertIn("Unsupported backup schema version", body["error"])

        # Corrupt section type (watch_history is list instead of dict)
        bad_type = json.dumps({
            "format": "anibase-settings-backup",
            "version": 2,
            "settings": {"theme_preset": "dark-rose"},
            "watch_history": ["not-a-dict"],
        }).encode("utf-8")
        resp2 = self.client.post(
            "/settings/backup/import",
            data={"backup_file": (io.BytesIO(bad_type), "backup.json")},
            headers=self.host_headers,
            content_type="multipart/form-data",
        )
        self.assertEqual(resp2.status_code, 400)
        # Theme must remain untouched (validated BEFORE any write!)
        self.assertEqual(_settings.load_settings()["theme_preset"], "dark-blue")

    def test_import_rolls_back_settings_and_watch_history_on_mid_restore_failure(self):
        _watch.save_watch_history({"OriginalAnime": {"episode": "Ep 01.mkv", "episode_num": 1}})

        backup_payload = {
            "format": "anibase-settings-backup",
            "version": 2,
            "settings": {"theme_preset": "dark-green"},
            "watch_history": {"NewAnime": {"episode": "Ep 02.mkv", "episode_num": 2}},
            "user_reviews": [{"anime_name": "BrokenReview", "score": 9, "comments": "great"}],
        }
        raw = json.dumps(backup_payload).encode("utf-8")

        with patch("anibase.web.routes_api.save_user_anime_review", side_effect=RuntimeError("DB disk failure")), \
             patch("anibase.web.routes_api.reconfigure_library_observer"), \
             patch("anibase.web.routes_api.start_auto_import_worker"):
            resp = self.client.post(
                "/settings/backup/import",
                data={"backup_file": (io.BytesIO(raw), "backup.json")},
                headers=self.host_headers,
                content_type="multipart/form-data",
            )

        self.assertEqual(resp.status_code, 500)
        body = resp.get_json()
        self.assertFalse(body["ok"])
        self.assertIn("rolled back", body["error"].lower())

        # Settings & watch history must be rolled back to pre-restore snapshot!
        self.assertEqual(_settings.load_settings()["theme_preset"], "dark-blue")
        restored_hist = _watch.load_history_data()
        self.assertIn("OriginalAnime", restored_hist)
        self.assertNotIn("NewAnime", restored_hist)

    def test_restore_preserves_newer_progress_and_holds_legacy_tracker_rows(self):
        _watch.update_episode_watch_status("Anime", "Ep 01.mkv", {"progress": 75})
        _mal.save_mal_auth({"access_token": "token", "user_id": 1})
        backup = {
            "format": "anibase-settings-backup", "version": 2,
            "settings": {"theme_preset": "dark-green"},
            "watch_status": {"Anime": {"Ep 01.mkv": {"progress": 10, "updated_at": "2020-01-01"}}},
            "tracker": {"mal_pending_scrobbles": [{"anime_name": "Anime", "episode": "Ep 01.mkv", "ep_num": 1}]},
        }
        result = self.client.post(
            "/settings/backup/import",
            data={"backup_file": (io.BytesIO(json.dumps(backup).encode()), "backup.json"),
                  "restore_watch_history": "1", "restore_tracker": "1"},
            headers=self.host_headers,
        )
        self.assertEqual(result.status_code, 200)
        self.assertIn("held", result.get_json()["warnings"][0])
        self.assertEqual(_watch.get_episode_watch_status("Anime", "Ep 01.mkv")["progress"], 75)
        self.assertEqual(_settings.load_settings()["theme_preset"], "dark-blue")
        self.assertEqual(_mal.get_pending_scrobbles(), [])

    def test_failed_observer_restore_compensates_preferences_and_sqlite(self):
        payload = {
            "format": "anibase-settings-backup", "version": 2,
            "settings": {"theme_preset": "dark-green"},
            "watch_history": {"New": {"episode": "Ep 01.mkv"}},
        }
        with patch("anibase.web.routes_api.reconfigure_library_observer", side_effect=[RuntimeError("offline"), None]) as restart:
            response = self.client.post(
                "/settings/backup/import",
                data={"backup_file": (io.BytesIO(json.dumps(payload).encode()), "backup.json")},
                headers=self.host_headers,
            )
        self.assertEqual(response.status_code, 500)
        self.assertEqual(restart.call_count, 2)
        self.assertEqual(_settings.load_settings()["theme_preset"], "dark-blue")
        self.assertNotIn("New", _watch.load_history_data())

    def test_vacuum_busy_reports_json_error_and_form_feedback(self):
        busy = {"ok": False, "retryable": True, "error": "Database is busy."}
        with patch("anibase.web.routes_api.optimize_database", return_value=busy):
            ajax = self.client.post("/settings/cleanup-cache", json={"target": "vacuum"}, headers=self.host_headers)
            form = self.client.post("/settings/cleanup-cache", data={"target": "database"},
                                    headers={"X-Action-Token": self.host_headers["X-Anibase-Action-Token"]})
        self.assertEqual(ajax.status_code, 503)
        self.assertTrue(ajax.get_json()["retryable"])
        self.assertFalse(ajax.get_json()["ok"])
        self.assertIn("cache_error=", form.location)

    def test_export_reports_tracker_and_does_not_claim_reviews_on_db_error(self):
        with _db.db_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO mal_pending_scrobbles
                (anime_name, episode, ep_num, mal_id, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                ("Frieren", "Ep 10.mkv", 10, 52991, "pending", 100.0),
            )

        resp_ok = self.client.get("/settings/backup/export", headers=self.host_headers)
        self.assertEqual(resp_ok.status_code, 200)
        exported = json.loads(resp_ok.data.decode("utf-8"))
        self.assertIn("tracker", exported["included_sections"])
        self.assertEqual(len(exported["tracker"]["mal_pending_scrobbles"]), 1)

        # Simulate SQLite error during review export -> "reviews" must NOT be in included_sections
        with patch("anibase.web.routes_api.db_connection", side_effect=RuntimeError("db locked")):
            resp_warn = self.client.get("/settings/backup/export?include_tracker=0", headers=self.host_headers)
        self.assertEqual(resp_warn.status_code, 200)
        exported_warn = json.loads(resp_warn.data.decode("utf-8"))
        self.assertNotIn("reviews", exported_warn["included_sections"])
        self.assertTrue(exported_warn.get("export_warnings"))


class RateLimitShutdownAndBindTests(_IsolatedB6Base):
    """AUD-26: AniList 429 Retry-After, seiyuu cooldown guard, Tenrai 429 skip, tray port bind check."""

    def test_anilist_429_honors_retry_after_and_seiyuu_respects_cooldown(self):
        resp_429 = MagicMock()
        resp_429.status_code = 429
        resp_429.headers = {"Retry-After": "120"}
        resp_429.json.return_value = {"errors": [{"message": "Too Many Requests", "status": 429}]}

        with patch.object(_anilist.requests, "post", return_value=resp_429), \
             patch.object(_anilist.time, "monotonic", return_value=1000.0):
            res = _anilist.get_anilist_info("Rate Limited Anime")
        self.assertIsNone(res)
        self.assertGreaterEqual(_constants.ANILIST_UNAVAILABLE_UNTIL, 1120.0)

        # Seiyuu fetch during active cooldown must NOT call AniList HTTP
        with patch.object(_anilist.time, "monotonic", return_value=1010.0), \
             patch.object(_anilist.requests, "post", side_effect=AssertionError("Must respect cooldown")), \
             patch("anibase.integrations.tenrai.fetch_tenrai_seiyuu_detail", return_value=(None, "offline")):
            payload, err = _anilist.fetch_anilist_seiyuu_detail(95001, fallback_name="Test VA")
        self.assertIsNone(payload)
        self.assertTrue(bool(err))

    def test_tenrai_skips_request_during_long_retry_after_cooldown(self):
        with patch.object(_tenrai.time, "monotonic", return_value=500.0):
            _constants.TENRAI_NEXT_REQUEST_AT = 530.0
            with patch.object(_tenrai.requests, "get", side_effect=AssertionError("Must not violate Retry-After")):
                res = _tenrai.fetch_tenrai_json("/anime/1")
        self.assertIsNone(res)

    def test_tray_run_flask_surfaces_port_bind_failure_via_ready_event(self):
        import tray_ui
        tray_ui.flask_ready_event.clear()
        tray_ui.flask_startup_error = None
        with patch("werkzeug.serving.make_server", side_effect=OSError("Address already in use")), \
             patch.object(tray_ui, "fallback_log"):
            tray_ui.run_flask()
        self.assertTrue(tray_ui.flask_ready_event.is_set())
        self.assertIn("Address already in use", tray_ui.flask_startup_error or "")

    def test_tray_startup_stops_when_werkzeug_cannot_bind(self):
        import tray_ui
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            port = occupied.getsockname()[1]
            with patch.object(tray_ui, "APP_PORT", port), \
                 patch.object(tray_ui, "get_bind_host", return_value="127.0.0.1"), \
                 patch.object(tray_ui, "flask_ready_event", tray_ui.threading.Event()), \
                 patch.object(tray_ui, "flask_startup_error", None), \
                 patch.object(tray_ui, "start_scanner") as scanner, \
                 patch.object(tray_ui, "fallback_log"), \
                 patch.object(tray_ui, "show_startup_message") as message:
                self.assertFalse(tray_ui.start_background_services())
        scanner.assert_not_called()
        self.assertIn(str(port), message.call_args.args[0])


class EnospcFontsThumbnailsAndLoggingTests(_IsolatedB6Base):
    """AUD-27, AUD-31, AUD-34: ENOSPC MAL/download, ASS font cleanup, stale thumbnail mtime, verbose logs, orphan rows."""

    def test_mal_scrobble_enospc_on_local_cache_does_not_retry_patch_3_times(self):
        _mal.save_mal_auth({"access_token": "valid-tok", "user_id": 1})
        ok_resp = MagicMock()
        ok_resp.status_code = 200
        ok_resp.json.return_value = {"status": "watching", "num_episodes_watched": 1}

        with patch.object(_mal, "get_valid_mal_token", return_value="valid-tok"), \
             patch.object(_mal, "load_settings", return_value={"mal_scrobble_enabled": True, "mal_rewatch_mode": "ignore"}), \
             patch("anibase.metadata.resolve_episode_metadata", return_value={"mal_id": 52991, "info": {"status": "RELEASING"}, "metadata_name": "Frieren", "total_episodes": 28}), \
             patch.object(_mal, "load_mal_scrobble_history", return_value={}), \
             patch.object(_mal, "get_mal_user_anime_status", return_value={"status": "watching"}), \
             patch.object(_mal.requests, "patch", return_value=ok_resp) as mock_patch, \
             patch.object(_mal, "record_mal_scrobble", side_effect=OSError(errno.ENOSPC, "No space left on device")):
            res = _mal.scrobble_episode_to_mal("Frieren", "Episode 01.mkv", ep_num=1)

        self.assertTrue(res["ok"])
        self.assertEqual(mock_patch.call_count, 1)

    def test_ass_font_extraction_failure_cleans_up_temp_font_files(self):
        video_path = os.path.join(self.library, "ep01.mkv")
        with open(video_path, "wb") as f:
            f.write(b"mkv")

        probe_out = json.dumps({
            "streams": [
                {"index": 2, "codec_type": "subtitle", "codec_name": "ass"},
                {"index": 3, "codec_type": "attachment", "tags": {"filename": "font.ttf"}, "extradata_size": 100},
            ]
        })
        probe_res = MagicMock(returncode=0, stdout=probe_out)

        created_temps = []

        def fake_ffmpeg(cmd, timeout=None):
            if "-f" in cmd and "ass" in cmd:
                with open(cmd[-1], "w", encoding="utf-8") as f:
                    f.write("[Script Info]\n")
                return {"ok": True, "status": "ok", "message": ""}
            # Font dump creates temp font file then fails
            for i, arg in enumerate(cmd):
                if arg.startswith("-dump_attachment:") and i + 1 < len(cmd):
                    with open(cmd[i + 1], "wb") as f:
                        f.write(b"partial-font")
                    created_temps.append(cmd[i + 1])
            return {"ok": False, "status": "error", "message": "font dump failed"}

        with patch.object(_subtitles, "run_hidden_subprocess", return_value=probe_res), \
             patch.object(_subtitles, "run_ffmpeg_command", side_effect=fake_ffmpeg):
            with self.assertRaises(RuntimeError):
                _subtitles.get_ass_subtitle_assets(video_path, _constants.SUBTITLE_CACHE, track_id="embedded:2")

        self.assertTrue(created_temps)
        for leaked in created_temps:
            self.assertFalse(os.path.exists(leaked), f"Temp font leaked: {leaked}")

    def test_stale_thumbnail_invalidated_when_video_mtime_newer(self):
        video_path = os.path.join(self.library, "ep_replace.mkv")
        with open(video_path, "wb") as f:
            f.write(b"video-v1")
        thumb_path = _thumbnails.get_thumbnail_cache_path(video_path)
        os.makedirs(os.path.dirname(thumb_path), exist_ok=True)
        with open(thumb_path, "wb") as f:
            f.write(b"old-thumb")

        # Make thumbnail older than video file
        old_t = time.time() - 600
        new_t = time.time()
        os.utime(thumb_path, (old_t, old_t))
        os.utime(video_path, (new_t, new_t))

        self.assertFalse(_thumbnails._is_frame_cache_current(video_path, thumb_path))

        # When thumbnail is newer than video, cache is current
        os.utime(thumb_path, (new_t + 10, new_t + 10))
        self.assertTrue(_thumbnails._is_frame_cache_current(video_path, thumb_path))

    def test_verbose_logs_env_enables_debug_logging_without_explicit_log_level(self):
        orig_configured = _app_logging.LOGGING_CONFIGURED
        orig_config = _app_logging.LOGGING_CONFIG
        orig_handlers = list(_app_logging.LOGGER.handlers)
        try:
            _app_logging.LOGGING_CONFIGURED = False
            _app_logging.LOGGING_CONFIG = None
            env_patch = {"ANIBASE_VERBOSE_LOGS": "1"}
            with patch.dict(os.environ, env_patch, clear=False):
                os.environ.pop("ANIBASE_LOG_LEVEL", None)
                logger = _app_logging.configure_logging(log_dir=self.log_dir)
                self.assertEqual(logger.level, py_logging.DEBUG)
                _app_logging.debug_log("b6-verbose-debug-marker")
            log_path = os.path.join(self.log_dir, "anibase.log")
            with open(log_path, "r", encoding="utf-8") as f:
                self.assertIn("b6-verbose-debug-marker", f.read())
        finally:
            for h in list(_app_logging.LOGGER.handlers):
                if h not in orig_handlers:
                    _app_logging.LOGGER.removeHandler(h)
                    h.close()
            _app_logging.LOGGING_CONFIGURED = orig_configured
            _app_logging.LOGGING_CONFIG = orig_config

    def test_delete_anime_related_rows_cleans_pending_scrobbles(self):
        with _db.db_connection() as conn:
            conn.execute(
                "INSERT INTO mal_pending_scrobbles (anime_name, episode, ep_num, created_at) VALUES ('GoneAnime', 'Ep 01.mkv', 1, 1.0)"
            )
            _db.delete_anime_related_rows(conn, "GoneAnime")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM mal_pending_scrobbles WHERE anime_name = 'GoneAnime'").fetchone()[0], 0)


class UncoveredRoutesB6Tests(_IsolatedB6Base):
    """B6 route coverage: /api/desktop/update/install, /api/mal/disconnect."""

    def test_desktop_update_install_route_requires_token_and_calls_start_auto_update(self):
        resp_unauth = self.client.post("/api/desktop/update/install")
        self.assertEqual(resp_unauth.status_code, 403)

        with patch("anibase.desktop.updater.start_auto_update", return_value={"ok": True, "state": "downloading"}) as mock_upd:
            resp = self.client.post("/api/desktop/update/install", headers=self.host_headers)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["ok"])
        mock_upd.assert_called_once()

    def test_mal_disconnect_clears_auth_and_profile_cache(self):
        with open(_constants.MAL_AUTH_FILE, "w", encoding="utf-8") as f:
            json.dump({"access_token": "tok"}, f)
        with open(_constants.MAL_PROFILE_CACHE, "w", encoding="utf-8") as f:
            json.dump({"user": {"name": "Test"}}, f)

        resp = self.client.post("/api/mal/disconnect", headers=self.host_headers)
        self.assertIn(resp.status_code, (200, 302))
        self.assertFalse(os.path.exists(_constants.MAL_AUTH_FILE))
        self.assertFalse(os.path.exists(_constants.MAL_PROFILE_CACHE))


if __name__ == "__main__":
    unittest.main()
