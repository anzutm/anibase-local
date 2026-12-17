import os
import sqlite3
import stat
import tempfile
import unittest
from threading import Event, Thread
from unittest.mock import MagicMock, patch

import anibase.constants as _constants
import anibase.db as _db
import anibase.media as _media
import anibase.utils as _utils
from anibase.integrations import jikan as _jikan
from anibase.web import create_app
from anibase.web import helpers as _helpers


class _IsolatedB8Base(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp_dir.cleanup)
        self.root = self.tmp_dir.name
        self.library_dir = os.path.join(self.root, "library")
        self.movies_dir = os.path.join(self.root, "movies")
        self.cache_dir = os.path.join(self.root, "cache")
        self.poster_dir = os.path.join(self.cache_dir, "posters")
        os.makedirs(os.path.join(self.library_dir, "Demo Anime"), exist_ok=True)
        with open(os.path.join(self.library_dir, "Demo Anime", "Episode 01.mkv"), "wb") as f:
            f.write(b"fake-video")
        os.makedirs(self.movies_dir, exist_ok=True)
        os.makedirs(self.poster_dir, exist_ok=True)

        self._orig = {
            "USER_DATA_DIR": _constants.USER_DATA_DIR,
            "DB_PATH": _constants.DB_PATH,
            "SETTINGS_FILE": _constants.SETTINGS_FILE,
            "WATCH_HISTORY_FILE": _constants.WATCH_HISTORY_FILE,
            "WATCH_STATUS_FILE": _constants.WATCH_STATUS_FILE,
            "CACHE_DIR": _constants.CACHE_DIR,
            "POSTER_CACHE": _constants.POSTER_CACHE,
            "ANIME_PATHS": list(_constants.ANIME_PATHS),
            "MOVIE_PATH": _constants.MOVIE_PATH,
            "MAL_AUTH_FILE": _constants.MAL_AUTH_FILE,
            "ANILIST_UNAVAILABLE_UNTIL": _constants.ANILIST_UNAVAILABLE_UNTIL,
        }
        _constants.USER_DATA_DIR = self.root
        _constants.DB_PATH = os.path.join(self.root, "library.db")
        _constants.SETTINGS_FILE = os.path.join(self.root, "settings.json")
        _constants.WATCH_HISTORY_FILE = os.path.join(self.root, "watch_history.json")
        _constants.WATCH_STATUS_FILE = os.path.join(self.root, "watch_status.json")
        _constants.CACHE_DIR = self.cache_dir
        _constants.POSTER_CACHE = self.poster_dir
        _constants.ANIME_PATHS = [self.library_dir]
        _constants.MOVIE_PATH = self.movies_dir
        _constants.MAL_AUTH_FILE = os.path.join(self.root, "mal_auth.json")
        _constants.ANILIST_UNAVAILABLE_UNTIL = 0.0
        _db.init_db()

        self.patchers = [
            patch("anibase.web.helpers.is_setup_complete", return_value=True),
            patch("anibase.utils.get_user_data_dir", return_value=self.root),
            patch("anibase.desktop.updater.get_user_data_dir", return_value=self.root),
        ]
        for p in self.patchers:
            p.start()
            self.addCleanup(p.stop)

        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        self.token = _helpers.get_action_token()
        self.host_headers = {"X-AniBase-Action-Token": self.token}

    def tearDown(self):
        for k, v in self._orig.items():
            setattr(_constants, k, v)


class JikanModuleTests(unittest.TestCase):
    """AUD-36: Unit test coverage for anibase/integrations/jikan.py."""

    def test_build_seiyuu_role_from_jikan_and_empty_anime(self):
        self.assertIsNone(_jikan.build_seiyuu_role_from_jikan({}))
        role = _jikan.build_seiyuu_role_from_jikan({
            "role": "Main",
            "anime": {"mal_id": 52991, "title": "Sousou no Frieren", "images": {"jpg": {"image_url": "https://img/a.jpg"}}},
            "character": {"mal_id": 184313, "name": "Frieren", "images": {"jpg": {"image_url": "https://img/c.jpg"}}},
        })
        self.assertEqual(role["media_id"], 52991)
        self.assertEqual(role["character_name"], "Frieren")
        self.assertEqual(role["role_notes"], "Main")

    def test_fetch_jikan_seiyuu_detail_success_and_error_paths(self):
        payload, err = _jikan.fetch_jikan_seiyuu_detail("")
        self.assertIsNone(payload)
        self.assertTrue(err)

        search_resp = MagicMock(status_code=200)
        search_resp.json.return_value = {"data": [{"mal_id": 100, "name": "Atsumi Tanezaki"}]}
        detail_resp = MagicMock(status_code=200)
        detail_resp.json.return_value = {
            "data": {
                "mal_id": 100,
                "name": "Atsumi Tanezaki",
                "family_name": "種﨑",
                "given_name": "敦美",
                "birthday": "1990-09-27T00:00:00+00:00",
                "about": "Voice actress.",
                "voices": [
                    {"role": "Main", "anime": {"mal_id": 52991, "title": "Frieren"}, "character": {"mal_id": 1, "name": "Frieren"}},
                    {"role": "Main", "anime": {"mal_id": 52991, "title": "Frieren"}, "character": {"mal_id": 1, "name": "Frieren"}},
                ],
            }
        }
        with patch.object(_jikan.requests, "get", side_effect=[search_resp, detail_resp]):
            data, err = _jikan.fetch_jikan_seiyuu_detail("Atsumi Tanezaki", anilist_staff_id=999)
        self.assertIsNone(err)
        self.assertEqual(data["mal_id"], 100)
        self.assertEqual(data["date_of_birth"], "1990-09-27")
        self.assertEqual(len(data["voice_roles"]), 1)

        bad_resp = MagicMock(status_code=429)
        bad_resp.json.return_value = {"status": 429}
        with patch.object(_jikan.requests, "get", return_value=bad_resp):
            data_err, err_msg = _jikan.fetch_jikan_seiyuu_detail("Atsumi Tanezaki")
        self.assertIsNone(data_err)
        self.assertIn("429", err_msg)


class UncoveredRoutesB8Tests(_IsolatedB8Base):
    """AUD-36: Cover previously untested page, media, desktop, watch-status, auto-import, MAL, and download routes."""

    def test_about_and_mal_profile_alias_and_update_status(self):
        resp_about = self.client.get("/about")
        self.assertEqual(resp_about.status_code, 200)

        with patch("anibase.web.routes_pages.load_mal_auth", return_value={}):
            resp_mal = self.client.get("/mal/profile")
        self.assertEqual(resp_mal.status_code, 200)

        resp_upd = self.client.get("/api/desktop/update/status")
        self.assertEqual(resp_upd.status_code, 200)
        self.assertTrue(resp_upd.get_json().get("ok"))

    def test_banner_and_hero_frame_routes(self):
        banner_file = os.path.join(self.poster_dir, "Demo Anime_banner.jpg")
        with open(banner_file, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0banner")
        with patch("anibase.web.routes_api.POSTER_CACHE", self.poster_dir):
            resp_banner = self.client.get("/banner/Demo%20Anime")
        self.assertEqual(resp_banner.status_code, 200)
        resp_banner.close()

        hero_jpg = os.path.join(self.cache_dir, "hero_frame.jpg")
        with open(hero_jpg, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0hero")
        with patch("anibase.web.routes_api.get_hero_frame_result", return_value={"ok": True, "path": hero_jpg, "status": "ready"}):
            resp_hero = self.client.get("/hero-frame/Demo%20Anime/Episode%2001.mkv")
        self.assertEqual(resp_hero.status_code, 200)
        resp_hero.close()

    def test_schedule_alerts_and_watch_status_mark_routes(self):
        with patch("anibase.web.routes_api.get_cached_airing_schedule", return_value=([], None)):
            resp_sched = self.client.get("/api/schedule-alerts")
        self.assertEqual(resp_sched.status_code, 200)

        # Requires token
        resp_unauth = self.client.post("/api/watch-status/mark-watched", json={"anime_name": "Demo Anime", "episode": "Episode 01.mkv"})
        self.assertEqual(resp_unauth.status_code, 403)

        with patch("anibase.integrations.mal.trigger_mal_scrobble_if_enabled"), \
             patch("anibase.integrations.mal.clear_mal_scrobble_record"):
            resp_w = self.client.post(
                "/api/watch-status/mark-watched",
                json={"anime_name": "Demo Anime", "episode": "Episode 01.mkv"},
                headers=self.host_headers,
            )
            self.assertEqual(resp_w.status_code, 200)
            self.assertTrue(resp_w.get_json().get("ok"))

            resp_u = self.client.post(
                "/api/watch-status/mark-unwatched",
                json={"anime_name": "Demo Anime", "episode": "Episode 01.mkv"},
                headers=self.host_headers,
            )
            self.assertEqual(resp_u.status_code, 200)
            self.assertTrue(resp_u.get_json().get("ok"))

    def test_auto_import_and_mal_resync_routes(self):
        with patch("anibase.web.routes_api.auto_import_scan_once", return_value={"processed": 0, "moved": 0, "unmatched": 0, "errors": 0}):
            r_scan = self.client.post("/settings/auto-import/scan", headers=self.host_headers)
        self.assertIn(r_scan.status_code, (200, 302))

        r_dismiss = self.client.post(
            "/settings/auto-import/dismiss",
            data={"source_path": "/tmp/unknown.mkv"},
            headers=self.host_headers,
        )
        self.assertIn(r_dismiss.status_code, (200, 302))

        with patch("anibase.web.routes_api.clear_auto_import_unmatched", return_value=0):
            r_dismiss_all = self.client.post("/settings/auto-import/dismiss-all", headers=self.host_headers)
        self.assertIn(r_dismiss_all.status_code, (200, 302))

        with patch("anibase.web.routes_api.is_mal_authenticated", return_value=True), \
             patch("anibase.web.routes_api.flush_pending_scrobbles", return_value={"synced": 0, "remaining": 0}):
            r_resync = self.client.post("/api/mal/resync-pending", headers=self.host_headers)
        self.assertEqual(r_resync.status_code, 200)
        self.assertTrue(r_resync.get_json().get("ok"))


class HygieneFixesB8Tests(_IsolatedB8Base):
    """AUD-13, AUD-40, AUD-41, AUD-42 verification tests."""

    def test_manual_resync_background_job_is_polled(self):
        from anibase.web.api import tracking_routes

        session = MagicMock()
        release = Event()
        workers = []

        def make_worker(**kwargs):
            worker = Thread(**kwargs)
            workers.append(worker)
            return worker

        def flush(*, expected_session):
            self.assertIs(expected_session, session)
            release.wait(3)
            return {"succeeded": 1, "remaining": 0}

        path = "/api/mal/resync-pending"
        with patch.object(tracking_routes, "_RESYNC_JOB", None), \
             patch.object(tracking_routes, "Thread", side_effect=make_worker), \
             patch.object(tracking_routes.mal, "get_mal_session", return_value=session), \
             patch("anibase.web.routes_api.is_mal_authenticated", return_value=True), \
             patch("anibase.web.routes_api.flush_pending_scrobbles", side_effect=flush):
            try:
                started = self.client.post(path + "?background=1", headers=self.host_headers)
                self.assertEqual(started.status_code, 202)
                job = started.get_json()["job"]
                pending = self.client.post(path + "?job=" + job, headers=self.host_headers)
                self.assertEqual(pending.status_code, 202)
            finally:
                release.set()
                for worker in workers:
                    worker.join(4)
            finished = self.client.post(path + "?job=" + job, headers=self.host_headers)
            self.assertEqual(finished.status_code, 200)
            self.assertEqual(finished.get_json()["result"]["succeeded"], 1)

    def test_movie_cleanup_failure_reports_file_deleted_and_continues(self):
        filename = "Example.mkv"
        target = os.path.join(self.movies_dir, filename)
        with open(target, "wb") as movie:
            movie.write(b"fake movie")
        with patch("anibase.web.routes_api.find_media_path", return_value=self.movies_dir), \
             patch("anibase.web.routes_api.cleanup_thumbnails_for_video_paths", side_effect=OSError("busy")), \
             patch("anibase.web.routes_api.remove_watch_history_entry") as remove_history:
            response = self.client.post("/api/anime/delete", headers=self.host_headers,
                                        json={"anime_name": "Movies", "filename": filename, "is_movie": True})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(os.path.exists(target))
        self.assertTrue(response.get_json()["deleted"])
        self.assertFalse(response.get_json()["cleanup_complete"])
        self.assertEqual(response.get_json()["cleanup_failed"], ["thumbnails"])
        remove_history.assert_called_once()

    def test_delete_readonly_anime_folder_succeeds_on_linux(self):
        ro_folder = os.path.join(self.library_dir, "ReadOnly Anime")
        os.makedirs(ro_folder, exist_ok=True)
        ro_file = os.path.join(ro_folder, "Episode 01.mkv")
        with open(ro_file, "wb") as f:
            f.write(b"video")
        if os.name != "nt":
            os.chmod(ro_file, 0o444)
            os.chmod(ro_folder, 0o555)
        try:
            with patch("anibase.web.routes_api.find_anime_path", return_value=ro_folder):
                resp = self.client.post(
                    "/api/anime/delete",
                    json={"anime_name": "ReadOnly Anime"},
                    headers=self.host_headers,
                )
            self.assertEqual(resp.status_code, 200)
            self.assertFalse(os.path.exists(ro_folder))
        finally:
            if os.path.exists(ro_folder) and os.name != "nt":
                os.chmod(ro_folder, 0o700)
                if os.path.exists(ro_file):
                    os.chmod(ro_file, 0o600)

    def test_deleted_anime_is_reconciled_after_catalog_write_failure(self):
        from anibase.scanner import sync_all_library

        with _db.db_connection() as conn:
            conn.execute("INSERT INTO anime_library(name) VALUES ('Demo Anime')")
            _db.sync_anime_fts(conn, "Demo Anime")
        with patch("anibase.web.api.library_routes.reconcile_catalog_deletion",
                   side_effect=sqlite3.OperationalError("temporary write failure")), patch(
            "anibase.web.api.library_routes.queue_pending_anime_sync"
        ):
            response = self.client.post("/api/anime/delete", json={"anime_name": "Demo Anime"},
                                        headers=self.host_headers)
        self.assertEqual(response.status_code, 500)
        self.assertTrue(response.get_json()["deleted"])
        with _db.db_connection() as conn:
            self.assertEqual(conn.execute("SELECT name FROM pending_catalog_deletions").fetchall(),
                             [("Demo Anime",)])

        self.assertTrue(sync_all_library(enrich_metadata=False)["ok"])
        self.assertTrue(sync_all_library(enrich_metadata=False)["ok"])
        with _db.db_connection() as conn:
            for table in ("pending_catalog_deletions", "anime_library", "anime_fts"):
                self.assertEqual(conn.execute(f"SELECT name FROM {table}").fetchall(), [])

    def test_probe_movie_tech_info_does_not_cache_failed_ffprobe(self):
        video = os.path.join(self.movies_dir, "ProbeFail.mkv")
        with open(video, "wb") as f:
            f.write(b"video-data")
        _media._MOVIE_TECH_CACHE.clear()

        # First call fails -> must NOT populate _MOVIE_TECH_CACHE
        with patch.object(_media, "run_hidden_subprocess", side_effect=RuntimeError("ffprobe failed")):
            res_fail = _media.probe_movie_tech_info(video)
        self.assertEqual(res_fail["video"], "")
        self.assertEqual(len(_media._MOVIE_TECH_CACHE), 0)

        # Subsequent call succeeds -> caches result
        ok_proc = MagicMock(returncode=0, stdout='{"format":{"duration":"6000"},"streams":[{"codec_type":"video","codec_name":"hevc","height":1080}]}')
        with patch.object(_media, "run_hidden_subprocess", return_value=ok_proc):
            res_ok = _media.probe_movie_tech_info(video)
        self.assertEqual(res_ok["video"], "HEVC · 1080p")
        self.assertEqual(len(_media._MOVIE_TECH_CACHE), 1)

    def test_sanitize_log_text_and_build_clean_host_env(self):
        dirty = "line1\r\nline2\t\t" + ("x" * 300)
        cleaned = _utils.sanitize_log_text(dirty, max_len=50)
        self.assertNotIn("\n", cleaned)
        self.assertNotIn("\r", cleaned)
        self.assertLessEqual(len(cleaned), 50)
        self.assertTrue(cleaned.endswith("..."))

        if os.name != "nt":
            env = _utils.build_clean_host_env({
                "LD_LIBRARY_PATH": "/tmp/app/_internal:/usr/lib",
            })
            self.assertEqual(env.get("LD_LIBRARY_PATH"), "/usr/lib")

            env_orig = _utils.build_clean_host_env({
                "LD_LIBRARY_PATH": "/tmp/app/_internal",
                "LD_LIBRARY_PATH_ORIG": "/opt/custom/lib",
            })
            self.assertEqual(env_orig.get("LD_LIBRARY_PATH"), "/opt/custom/lib")

        # Verify dead code was removed (AUD-42)
        import anibase.player as _player
        self.assertFalse(hasattr(_player, "_linux_xdg_data_dirs"))
        self.assertFalse(hasattr(_media, "get_video_resolution"))
        self.assertFalse(hasattr(_media, "get_video_duration"))


if __name__ == "__main__":
    unittest.main()
