"""Isolated security regression tests for Batch B1 (AUD-14, AUD-17, AUD-18, AUD-19, AUD-13)."""

import importlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import anibase.constants as constants
import anibase.desktop.shell as desktop_shell
import anibase.download_manager as download_manager
import anibase.integrations.anilist as anilist
import anibase.integrations.aniskip as aniskip
import anibase.metadata as metadata
import anibase.scanner as scanner
import anibase.settings as settings_mod
import anibase.subtitles as subtitles
import anibase.utils as utils
import anibase.watcher as watcher
import anibase.web.routes_api as routes_api
from anibase.db import init_db
from anibase.web import create_app

player_mod = importlib.import_module("anibase.player")


class BatchB1SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.cache_dir = os.path.join(self.root, "cache")
        self.anime_root = os.path.join(self.root, "anime")
        self.ongoing_root = os.path.join(self.root, "ongoing")
        self.movies_root = os.path.join(self.root, "movies")
        self.outside_dir = os.path.join(self.root, "outside")
        for d in (
            self.cache_dir,
            self.anime_root,
            self.ongoing_root,
            self.movies_root,
            self.outside_dir,
        ):
            os.makedirs(d, exist_ok=True)

        self.db_path = os.path.join(self.cache_dir, "library.db")
        self.settings_file = os.path.join(self.cache_dir, "settings.json")
        self.watch_history_file = os.path.join(self.cache_dir, "watch_history.json")
        self.watch_status_file = os.path.join(self.cache_dir, "watch_status.json")
        self.metadata_cache = os.path.join(self.cache_dir, "metadata")
        self.aniskip_cache = os.path.join(self.cache_dir, "aniskip")
        self.subtitle_cache = os.path.join(self.cache_dir, "subtitles")
        self.seiyuu_cache = os.path.join(self.cache_dir, "seiyuu")
        self.character_cache = os.path.join(self.cache_dir, "characters")
        self.poster_cache = os.path.join(self.cache_dir, "posters")
        self.banner_cache = os.path.join(self.cache_dir, "banners")
        self.thumbnail_cache = os.path.join(self.cache_dir, "thumbnails")
        self.episode_cache = os.path.join(self.cache_dir, "episodes")

        self._patches = [
            patch.object(constants, "USER_DATA_DIR", self.root),
            patch.object(constants, "CACHE_DIR", self.cache_dir),
            patch.object(constants, "DB_PATH", self.db_path),
            patch.object(constants, "SETTINGS_FILE", self.settings_file),
            patch.object(constants, "WATCH_HISTORY_FILE", self.watch_history_file),
            patch.object(constants, "WATCH_STATUS_FILE", self.watch_status_file),
            patch.object(constants, "METADATA_CACHE", self.metadata_cache),
            patch.object(constants, "ANISKIP_CACHE", self.aniskip_cache),
            patch.object(constants, "SUBTITLE_CACHE", self.subtitle_cache),
            patch.object(constants, "SEIYUU_CACHE", self.seiyuu_cache),
            patch.object(constants, "CHARACTER_CACHE", self.character_cache),
            patch.object(constants, "POSTER_CACHE", self.poster_cache),
            patch.object(constants, "BANNER_CACHE", self.banner_cache),
            patch.object(constants, "THUMBNAIL_CACHE", self.thumbnail_cache),
            patch.object(constants, "EPISODE_CACHE", self.episode_cache),
            patch.object(constants, "ANIME_PATHS", [self.anime_root]),
            patch.object(constants, "MOVIE_PATH", self.movies_root),
            patch.object(constants, "VLC_PATH", ""),
            patch.object(routes_api, "METADATA_CACHE", self.metadata_cache),
            patch.object(routes_api, "CACHE_DIR", self.cache_dir),
            patch.object(routes_api, "THUMBNAIL_CACHE", self.thumbnail_cache),
            patch.object(routes_api, "POSTER_CACHE", self.poster_cache),
            patch.object(routes_api, "BANNER_CACHE", self.banner_cache),
            patch.object(settings_mod, "_SETTINGS_CACHE_KEY", None),
            patch.object(settings_mod, "_SETTINGS_CACHE_VALUE", None),
        ]
        for p in self._patches:
            p.start()

        init_db(self.db_path)
        base_settings = settings_mod.get_default_settings()
        base_settings.update({
            "setup_completed": True,
            "library_paths": [self.anime_root, self.ongoing_root],
            "watchlist_path": self.anime_root,
            "ongoing_path": self.ongoing_root,
            "movie_path": self.movies_root,
            "action_token": "b1-test-token",
            "vlc_path": "/usr/bin/vlc",
        })
        settings_mod.save_settings(base_settings)
        scanner.clear_media_path_cache()

        self.app = create_app()
        self.app.testing = True
        self.client = self.app.test_client()

    def tearDown(self):
        scanner.clear_media_path_cache()
        for p in reversed(self._patches):
            p.stop()
        self.tmp.cleanup()

    # ------------------------------------------------------------------
    # AUD-14: vlc_path script rejection & backup import filter
    # ------------------------------------------------------------------
    def test_diagnose_vlc_path_rejects_script_extensions(self):
        for ext in (".bat", ".cmd", ".ps1", ".vbs", ".hta"):
            script_path = os.path.join(self.root, f"evil{ext}")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write("echo pwned\n")
            diag = player_mod.diagnose_vlc_path(script_path)
            self.assertFalse(diag["available"], f"Should reject {ext}")
            self.assertEqual(diag["status"], "path_invalid")

    def test_diagnose_vlc_path_windows_requires_exe_only(self):
        bat_path = os.path.join(self.root, "run.bat")
        exe_path = os.path.join(self.root, "vlc.exe")
        txt_path = os.path.join(self.root, "vlc.txt")
        for p in (bat_path, exe_path, txt_path):
            with open(p, "w", encoding="utf-8") as f:
                f.write("dummy")
        with patch.object(player_mod.os, "name", "nt"):
            self.assertFalse(player_mod.diagnose_vlc_path(bat_path)["available"])
            self.assertFalse(player_mod.diagnose_vlc_path(txt_path)["available"])
            self.assertTrue(player_mod.diagnose_vlc_path(exe_path)["available"])

    def test_backup_export_and_import_never_overwrite_vlc_path(self):
        # Export should not leak host vlc_path
        res_exp = self.client.post(
            "/settings/backup/export",
            data={"include_settings": "1", "action_token": "b1-test-token"},
            headers={"X-Action-Token": "b1-test-token"},
        )
        self.assertEqual(res_exp.status_code, 200)
        exported = json.loads(res_exp.data.decode("utf-8"))
        self.assertNotIn("vlc_path", exported.get("settings", {}))

        # Import containing attacker-chosen vlc_path must preserve host vlc_path
        malicious_backup = {
            "format": "anibase-settings-backup",
            "version": 2,
            "settings": {
                "theme_preset": "dark-green",
                "vlc_path": "/bin/sh",
            },
        }
        buf = io.BytesIO(json.dumps(malicious_backup).encode("utf-8"))
        with patch.object(routes_api, "reconfigure_library_observer"), patch.object(
            routes_api, "start_auto_import_worker"
        ):
            res_imp = self.client.post(
                "/settings/backup/import",
                data={
                    "backup_file": (buf, "backup.json"),
                    "action_token": "b1-test-token",
                    "restore_settings": "1",
                },
                content_type="multipart/form-data",
                headers={
                    "Accept": "application/json",
                    "X-Action-Token": "b1-test-token",
                },
            )
        self.assertEqual(res_imp.status_code, 200)
        saved = settings_mod.load_settings()
        self.assertEqual(saved["theme_preset"], "dark-green")
        self.assertEqual(saved["vlc_path"], "/usr/bin/vlc")

    # ------------------------------------------------------------------
    # AUD-17: safe_join_media_path realpath symlink escape protection
    # ------------------------------------------------------------------
    def test_safe_join_media_path_blocks_symlink_escape_and_invalid_inputs(self):
        secret_file = os.path.join(self.outside_dir, "secret.txt")
        with open(secret_file, "w", encoding="utf-8") as f:
            f.write("TOP_SECRET")

        anime_dir = os.path.join(self.anime_root, "ShowA")
        os.makedirs(anime_dir, exist_ok=True)
        real_ep = os.path.join(anime_dir, "ep1.mp4")
        with open(real_ep, "wb") as f:
            f.write(b"fake-mp4-bytes")

        symlink_ep = os.path.join(anime_dir, "escape.mp4")
        os.symlink(secret_file, symlink_ep)

        utils.safe_join_media_path.cache_clear()
        self.assertIsNone(utils.safe_join_media_path(anime_dir, "escape.mp4"))
        self.assertIsNone(utils.safe_join_media_path(anime_dir, "../outside/secret.txt"))
        self.assertIsNone(utils.safe_join_media_path(anime_dir, "."))
        self.assertIsNone(utils.safe_join_media_path(anime_dir, ""))
        self.assertIsNone(utils.safe_join_media_path(anime_dir, "ep1.mp4\x00.txt"))
        self.assertEqual(utils.safe_join_media_path(anime_dir, "ep1.mp4"), os.path.realpath(real_ep))

        # End-to-end /stream route blocks symlink escape and serves valid file
        res_escape = self.client.get("/stream/ShowA/escape.mp4")
        self.assertEqual(res_escape.status_code, 404)

        res_ok = self.client.get("/stream/ShowA/ep1.mp4")
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.data, b"fake-mp4-bytes")
        res_ok.close()

    # ------------------------------------------------------------------
    # AUD-18: Path traversal in downloads & caches
    # ------------------------------------------------------------------
    def test_download_destination_blocks_dotdot_traversal(self):
        self.assertEqual(watcher.clean_auto_import_folder_name(".."), "")
        self.assertEqual(watcher.clean_auto_import_folder_name("."), "")
        self.assertEqual(watcher.clean_auto_import_folder_name("..."), "")

        for bad_name in ("..", ".", "../../outside", "../escape"):
            res = download_manager.resolve_download_destination(bad_name)
            folder = os.path.realpath(res["folder"])
            ongoing_real = os.path.realpath(self.ongoing_root)
            self.assertTrue(
                utils.is_resolved_path_inside(ongoing_real, folder),
                f"Escaped ongoing_root for {bad_name!r}: {folder}",
            )
            self.assertNotEqual(folder, ongoing_real)

    def test_refresh_anilist_metadata_uses_safe_cache_name_inside_cache(self):
        fake_meta = {
            "anilist_id": 21355,
            "mal_id": 31240,
            "title": "Re:Zero",
            "metadata_provider": constants.ANILIST_METADATA_PROVIDER,
        }
        with patch.object(anilist, "get_anilist_info", return_value=fake_meta), patch.object(
            anilist, "get_metadata_mapping", return_value=None
        ):
            ok = anilist.refresh_anilist_metadata("../../escape:test")
        self.assertTrue(ok)
        # Ensure nothing escaped METADATA_CACHE
        self.assertFalse(os.path.exists(os.path.join(self.root, "escape:test.json")))
        expected = os.path.join(
            self.metadata_cache, f"{utils.safe_cache_name('../../escape:test')}.json"
        )
        self.assertTrue(os.path.isfile(expected))

    def test_aniskip_rejects_traversal_mal_id_before_cache_lookup(self):
        secret_json = os.path.join(self.root, "secret_1.json")
        with open(secret_json, "w", encoding="utf-8") as f:
            json.dump({"found": True, "results": [{"leaked": True}]}, f)
        res = aniskip.get_aniskip_times("../../secret", 1)
        self.assertFalse(res.get("found"))
        self.assertEqual(res.get("reason"), "invalid_parameters")

    def test_subtitle_and_seiyuu_cache_paths_cannot_escape_cache_root(self):
        vtt_path = subtitles.get_subtitle_vtt_path("..", "../../ep1.mkv")
        self.assertTrue(
            utils.is_resolved_path_inside(
                os.path.realpath(self.subtitle_cache),
                os.path.realpath(vtt_path),
            )
        )
        seiyuu_path = metadata.get_seiyuu_cache_file("../../escape")
        self.assertTrue(
            utils.is_resolved_path_inside(
                os.path.realpath(self.seiyuu_cache),
                os.path.realpath(seiyuu_path),
            )
        )

    def test_clean_movie_title_strips_directory_components_and_metadata_match_stays_inside_cache(self):
        self.assertEqual(utils.clean_movie_title("../../movies/Your Name [1080p].mkv"), "Your Name")

        movie_file = os.path.join(self.movies_root, "Your Name.mkv")
        with open(movie_file, "wb") as f:
            f.write(b"movie")

        fake_meta = {
            "anilist_id": 21519,
            "mal_id": 32281,
            "title": "Your Name.",
            "metadata_provider": constants.ANILIST_METADATA_PROVIDER,
            "genres": ["Drama"],
        }
        # Relative traversal filename with matching clean title is rejected or kept strictly inside METADATA_CACHE
        with patch.object(routes_api, "get_anilist_info", return_value=fake_meta):
            res = self.client.post(
                "/api/anime/metadata-match",
                json={
                    "media_type": "movie",
                    "movie_filename": "../movies/Your Name.mkv",
                    "anime_name": "../movies/Your Name",
                    "anilist_id": 21519,
                },
                headers={"X-Action-Token": "b1-test-token"},
            )
        self.assertEqual(res.status_code, 404)
        self.assertFalse(os.path.exists(os.path.join(self.root, "movies", "Your Name.json")))

    # ------------------------------------------------------------------
    # AUD-19: DesktopApi.open_external URL scheme allowlist
    # ------------------------------------------------------------------
    def test_desktop_open_external_allows_http_https_only(self):
        api = desktop_shell.DesktopApi()
        with patch.object(desktop_shell.webbrowser, "open") as mock_open:
            for bad_url in (
                "file:///etc/passwd",
                "javascript:alert(1)",
                "ms-msdt:/id PCWDiagnostic",
                r"\\attacker\share\evil.exe",
                "",
                "https://example.com\nnewline",
                "http://",
            ):
                self.assertFalse(api.open_external(bad_url), f"Should reject {bad_url!r}")
            mock_open.assert_not_called()

            self.assertTrue(api.open_external("https://myanimelist.net/anime/1"))
            self.assertTrue(api.open_external("http://example.com"))
            self.assertEqual(mock_open.call_count, 2)

    # ------------------------------------------------------------------
    # AUD-13: api_delete_anime VIDEO_EXTENSIONS & form is_movie bool
    # ------------------------------------------------------------------
    def test_delete_movie_rejects_non_video_and_parses_form_false_is_movie(self):
        notes_file = os.path.join(self.movies_root, "notes.txt")
        with open(notes_file, "w", encoding="utf-8") as f:
            f.write("keep me")

        res_non_video = self.client.post(
            "/api/anime/delete",
            json={
                "anime_name": "notes",
                "is_movie": True,
                "filename": "notes.txt",
            },
            headers={"X-Action-Token": "b1-test-token"},
        )
        self.assertEqual(res_non_video.status_code, 400)
        self.assertEqual(res_non_video.get_json()["error"], "invalid_movie_file")
        self.assertTrue(os.path.isfile(notes_file))

        # Form-encoded is_movie="false" must NOT route into movie deletion branch
        movie_file = os.path.join(self.movies_root, "KeepMovie.mkv")
        with open(movie_file, "wb") as f:
            f.write(b"video")

        res_form_false = self.client.post(
            "/api/anime/delete",
            data={
                "anime_name": "NonExistentAnimeFolder",
                "is_movie": "false",
                "filename": "KeepMovie.mkv",
                "action_token": "b1-test-token",
            },
            headers={"X-Action-Token": "b1-test-token"},
        )
        self.assertEqual(res_form_false.status_code, 404)
        self.assertIn("Anime folder not found", res_form_false.get_json()["message"])
        self.assertTrue(os.path.isfile(movie_file))


if __name__ == "__main__":
    unittest.main()
