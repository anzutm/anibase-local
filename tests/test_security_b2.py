"""Isolated security regression tests for Batch B2 (AUD-16, AUD-20, AUD-21, AUD-22)."""

import os
import socket
import stat
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

import anibase.constants as constants
import anibase.crypto as crypto_mod
import anibase.metadata as metadata
import anibase.scanner as scanner
import anibase.settings as settings_mod
import anibase.utils as utils
import anibase.web.api.library_routes as library_routes
import anibase.web.routes_api as routes_api
from anibase.db import init_db
from anibase.web import create_app


class BatchB2SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.cache_dir = os.path.join(self.root, "cache")
        self.anime_root = os.path.join(self.root, "anime")
        self.image_proxy_cache = os.path.join(self.cache_dir, "image_proxy")
        self.metadata_cache = os.path.join(self.cache_dir, "metadata")
        self.poster_cache = os.path.join(self.cache_dir, "posters")
        self.banner_cache = os.path.join(self.cache_dir, "banners")
        for d in (
            self.cache_dir,
            self.anime_root,
            self.image_proxy_cache,
            self.metadata_cache,
            self.poster_cache,
            self.banner_cache,
        ):
            os.makedirs(d, exist_ok=True)

        show = os.path.join(self.anime_root, "Frieren")
        os.makedirs(show)
        with open(os.path.join(show, "Episode 01.mkv"), "wb") as handle:
            handle.write(b"fixture")

        self.db_path = os.path.join(self.cache_dir, "library.db")
        self.settings_file = os.path.join(self.cache_dir, "settings.json")
        self.watch_history_file = os.path.join(self.cache_dir, "watch_history.json")
        self.watch_status_file = os.path.join(self.cache_dir, "watch_status.json")
        self.mal_auth_file = os.path.join(self.cache_dir, "mal_auth.json")

        self._patches = [
            patch.object(constants, "USER_DATA_DIR", self.root),
            patch.object(constants, "CACHE_DIR", self.cache_dir),
            patch.object(constants, "DB_PATH", self.db_path),
            patch.object(constants, "SETTINGS_FILE", self.settings_file),
            patch.object(constants, "WATCH_HISTORY_FILE", self.watch_history_file),
            patch.object(constants, "WATCH_STATUS_FILE", self.watch_status_file),
            patch.object(constants, "MAL_AUTH_FILE", self.mal_auth_file),
            patch.object(constants, "IMAGE_PROXY_CACHE", self.image_proxy_cache),
            patch.object(constants, "METADATA_CACHE", self.metadata_cache),
            patch.object(constants, "POSTER_CACHE", self.poster_cache),
            patch.object(constants, "BANNER_CACHE", self.banner_cache),
            patch.object(constants, "ANIME_PATHS", [self.anime_root]),
            patch.object(routes_api, "IMAGE_PROXY_CACHE", self.image_proxy_cache),
            patch.object(routes_api, "METADATA_CACHE", self.metadata_cache),
            patch.object(routes_api, "POSTER_CACHE", self.poster_cache),
            patch.object(routes_api, "BANNER_CACHE", self.banner_cache),
            patch.object(settings_mod, "_SETTINGS_CACHE_KEY", None),
            patch.object(settings_mod, "_SETTINGS_CACHE_VALUE", None),
        ]
        for p in self._patches:
            p.start()

        init_db(self.db_path)
        self.host_token = "b2-host-secret-token"
        base_settings = settings_mod.get_default_settings()
        base_settings.update({
            "setup_completed": True,
            "library_paths": [self.anime_root],
            "watchlist_path": self.anime_root,
            "lan_access_enabled": True,
            "action_token": self.host_token,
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
    # AUD-16: LAN token separation, MAL scrobble & review isolation
    # ------------------------------------------------------------------
    def test_lan_html_never_receives_host_action_token_and_lan_token_rejected_on_host_routes(self):
        lan_token = settings_mod.get_lan_action_token()
        self.assertNotEqual(lan_token, self.host_token)

        # LAN client GET /about gets LAN token only, never host token
        res_lan = self.client.get("/about", environ_base={"REMOTE_ADDR": "192.168.1.50"})
        self.assertEqual(res_lan.status_code, 200)
        body_lan = res_lan.get_data(as_text=True)
        self.assertNotIn(self.host_token, body_lan)
        self.assertIn(lan_token, body_lan)
        # AUD-22 / M14 G-01: HTML pages carry Cache-Control: no-store, form-action 'self', and no script-src unsafe-inline
        self.assertEqual(res_lan.headers.get("Cache-Control"), "no-store")
        csp = res_lan.headers.get("Content-Security-Policy", "")
        self.assertIn("form-action 'self'", csp)
        self.assertIn("script-src 'self' 'wasm-unsafe-eval' 'inline-speculation-rules'", csp)
        script_src_part = csp.split("script-src", 1)[1].split(";", 1)[0]
        self.assertNotIn("unsafe-inline", script_src_part)

        # Localhost GET /about receives host token
        res_local = self.client.get("/about", environ_base={"REMOTE_ADDR": "127.0.0.1"})
        self.assertEqual(res_local.status_code, 200)
        self.assertIn(self.host_token, res_local.get_data(as_text=True))

        # LAN token must NOT be accepted on @require_action_token host endpoints
        res_detect_no_tok = self.client.post(
            "/api/settings/detect-players",
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        )
        self.assertEqual(res_detect_no_tok.status_code, 403)

        res_detect_lan_tok = self.client.post(
            "/api/settings/detect-players",
            headers={"X-Action-Token": lan_token},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        )
        self.assertEqual(res_detect_lan_tok.status_code, 403)

    def test_lan_watch_progress_blocks_mal_scrobble_and_private_review_leak(self):
        lan_token = settings_mod.get_lan_action_token()
        fake_meta = {
            "info": {"status": "FINISHED"},
            "mal_id": 52991,
            "metadata_name": "Frieren",
            "anime_title": "Frieren",
            "total_episodes": 1,
        }
        fake_review = {"score": 10, "comments": "Private personal review"}

        with patch.object(routes_api, "resolve_episode_metadata", return_value=fake_meta), \
             patch.object(routes_api, "trigger_mal_scrobble_if_enabled", return_value=True) as mock_scrobble, \
             patch.object(routes_api, "get_user_anime_review", return_value=fake_review), \
             patch.object(routes_api, "is_mal_authenticated", return_value=True):
            res = self.client.post(
                "/api/watch-status/progress",
                json={
                    "anime_name": "Frieren",
                    "episode": "Episode 01.mkv",
                    "progress": 100,
                    "duration": 1440,
                    "current_seconds": 1440,
                },
                headers={"X-Action-Token": lan_token},
                environ_base={"REMOTE_ADDR": "192.168.1.50"},
            )
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            self.assertTrue(data["ok"])
            self.assertFalse(data["scrobbled"])
            self.assertFalse(data["mal_authenticated"])
            self.assertIsNone(data["user_score"])
            self.assertEqual(data["user_comments"], "")
            mock_scrobble.assert_not_called()

        # Non-finite float rejected
        res_nan = self.client.post(
            "/api/watch-status/progress",
            json={
                "anime_name": "Frieren",
                "episode": "Episode 01.mkv",
                "progress": "nan",
                "duration": 1440,
                "current_seconds": 10,
            },
            headers={"X-Action-Token": lan_token},
            environ_base={"REMOTE_ADDR": "192.168.1.50"},
        )
        self.assertEqual(res_nan.status_code, 400)

    def test_lan_mark_watched_does_not_scrobble(self):
        lan_token = settings_mod.get_lan_action_token()
        with patch.object(routes_api, "mark_episode_watched") as mock_mark:
            res = self.client.post(
                "/api/watch-status/mark-watched",
                json={"anime_name": "Frieren", "episode": "Episode 01.mkv"},
                headers={"X-Action-Token": lan_token},
                environ_base={"REMOTE_ADDR": "192.168.1.50"},
            )
            self.assertEqual(res.status_code, 200)
            mock_mark.assert_called_once_with("Frieren", "Episode 01.mkv", allow_scrobble=False)

    # ------------------------------------------------------------------
    # AUD-22: /profile @host_only & /image-proxy quota + atomic write
    # ------------------------------------------------------------------
    def test_mal_profile_page_blocked_for_lan_clients(self):
        for path in ("/profile", "/mal/profile"):
            res = self.client.get(path, environ_base={"REMOTE_ADDR": "192.168.1.50"})
            self.assertEqual(res.status_code, 403, f"{path} should be host_only")

    def test_image_proxy_ssrf_atomic_write_and_lru_quota_eviction(self):
        # Missing URL -> 400; disallowed host / private IP -> 403
        self.assertEqual(self.client.get("/image-proxy").status_code, 400)
        self.assertEqual(
            self.client.get("/image-proxy?url=http://127.0.0.1:5000/a.jpg").status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/image-proxy?url=https://evil.example/a.jpg").status_code,
            403,
        )

        # Allowed host caches atomically and enforces max file count LRU quota
        def _fake_get(url, **kwargs):
            resp = MagicMock()
            resp.status_code = 200
            resp.headers = {"Content-Type": "image/jpeg", "Content-Length": "16"}
            resp.iter_content.return_value = [b"\xff\xd8\xff\xe0" + b"A" * 12]
            return resp

        with patch.object(routes_api, "safe_provider_get", side_effect=_fake_get) as mock_get, \
             patch.object(library_routes, "IMAGE_PROXY_MAX_CACHE_FILES", 2), \
             patch.object(library_routes, "IMAGE_PROXY_MAX_CACHE_BYTES", 1024):
            for idx in range(3):
                res = self.client.get(f"/image-proxy?url=https://s4.anilist.co/img{idx}.jpg")
                self.assertEqual(res.status_code, 200)
                res.close()
                time.sleep(0.01)

            # Should have fetched 3 times and evicted oldest so at most 2 files remain
            self.assertEqual(mock_get.call_count, 3)
            cached_files = [
                f for f in os.listdir(self.image_proxy_cache) if not f.startswith(".")
            ]
            tmp_files = [
                f for f in os.listdir(self.image_proxy_cache) if f.startswith(".")
            ]
            self.assertLessEqual(len(cached_files), 2)
            self.assertEqual(tmp_files, [])

            # Cache hit on newest image should NOT call upstream again
            res_hit = self.client.get("/image-proxy?url=https://s4.anilist.co/img2.jpg")
            self.assertEqual(res_hit.status_code, 200)
            res_hit.close()
            self.assertEqual(mock_get.call_count, 3)

    def test_image_proxy_coalesces_concurrent_miss_and_cleans_failed_file(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor

        started = threading.Event()
        release = threading.Event()
        path = "/image-proxy?url=https://s4.anilist.co/concurrent.jpg"
        image = MagicMock(status_code=200, headers={"Content-Type": "image/jpeg"})
        image.iter_content.return_value = [b"\xff\xd8\xff\xe0" + b"x" * 12]

        def fetch(*args, **kwargs):
            started.set()
            if not release.wait(3):
                raise AssertionError("Image request was not released")
            return image

        def get():
            with self.client.application.test_client().get(path) as response:
                return response.status_code

        with patch.object(routes_api, "safe_provider_get", side_effect=fetch) as upstream, \
             ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(get) for _ in range(4)]
            self.assertTrue(started.wait(1))
            release.set()
            self.assertEqual([job.result(timeout=3) for job in jobs], [200] * 4)
        upstream.assert_called_once()
        image.close.assert_called_once()

        image.reset_mock()
        with patch.object(routes_api, "safe_provider_get", return_value=image), \
             patch.object(library_routes.os, "replace", side_effect=OSError("disk full")):
            failed = self.client.get("/image-proxy?url=https://s4.anilist.co/retry.jpg")
            self.assertEqual(failed.status_code, 503)
        self.assertFalse(any(name.endswith(".tmp") for name in os.listdir(self.image_proxy_cache)))
        image.close.assert_called_once()
        with patch.object(routes_api, "safe_provider_get", return_value=image):
            self.assertEqual(self.client.get("/image-proxy?url=https://s4.anilist.co/retry.jpg").status_code, 200)

    def test_image_proxy_closes_interrupted_upstream_and_refuses_shutdown_work(self):
        import threading
        import requests

        target = "/image-proxy?url=https://s4.anilist.co/interrupt.jpg"
        image = MagicMock(status_code=200, headers={"Content-Type": "image/jpeg"})

        def drop_connection(chunk_size):
            yield b"\xff\xd8\xff\xe0" + b"x" * 12
            raise requests.ConnectionError("upstream disconnected")

        image.iter_content.side_effect = drop_connection
        shutdown = threading.Event()
        with patch.object(library_routes, "is_shutdown_requested", side_effect=shutdown.is_set), \
             patch.object(routes_api, "safe_provider_get", return_value=image) as fetch:
            self.assertEqual(self.client.get(target).status_code, 404)
            image.close.assert_called_once()
            self.assertFalse(any(name.endswith(".tmp") for name in os.listdir(self.image_proxy_cache)))
            shutdown.set()
            self.assertEqual(self.client.get(target).status_code, 503)
            fetch.assert_called_once()

    # ------------------------------------------------------------------
    # AUD-20: SSRF fail-closed DNS, IP pinning, metadata image download, host checks
    # ------------------------------------------------------------------
    def test_ssrf_is_public_network_host_fails_closed_on_dns_error(self):
        with patch.object(utils.socket, "getaddrinfo", side_effect=socket.gaierror("NXDOMAIN")):
            self.assertFalse(utils.is_public_network_host("nxdomain.invalid"))
            ok, _, _ = utils.validate_external_provider_url("https://nxdomain.invalid/x")
            self.assertFalse(ok)

    def test_pinned_public_connection_blocks_dns_rebinding_to_loopback(self):
        fake_loopback = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]
        with patch.object(utils.socket, "getaddrinfo", return_value=fake_loopback), \
             patch.object(utils.socket, "socket") as mock_sock:
            with self.assertRaises(ValueError):
                utils._create_pinned_public_connection(("rebind.example", 443))
            mock_sock.assert_not_called()

    def test_metadata_image_download_blocks_ssrf_and_oversized_body(self):
        dest = os.path.join(self.poster_cache, "blocked.jpg")
        self.assertFalse(metadata._download_metadata_image("http://127.0.0.1:5000/a.jpg", dest))
        self.assertFalse(os.path.exists(dest))

        # Oversized body aborted cleanly with no leftover file
        big_resp = MagicMock()
        big_resp.status_code = 200
        big_resp.headers = {}
        big_resp.iter_content.return_value = [b"X" * 2048]
        with patch.object(metadata, "safe_provider_get", return_value=big_resp):
            self.assertFalse(metadata._download_metadata_image("https://s4.anilist.co/big.jpg", dest, max_bytes=1024))
        self.assertFalse(os.path.exists(dest))

    # ------------------------------------------------------------------
    # AUD-21: crypto.py isolated temp USER_DATA_DIR, no silent downgrade, O_EXCL
    # ------------------------------------------------------------------
    def test_crypto_isolated_vault_key_and_no_silent_plaintext_downgrade(self):
        expected_key_path = os.path.join(self.root, ".vault_key")
        self.assertFalse(os.path.exists(expected_key_path))

        with patch.dict(os.environ, {"ANIBASE_DISABLE_DPAPI": "1"}):
            env = crypto_mod.encrypt_auth_payload({"access_token": "tok_xyz"})
            self.assertEqual(env["_format"], "portable_v2")
            self.assertTrue(env["encrypted"])
            self.assertTrue(os.path.isfile(expected_key_path))
            if sys.platform != "win32":
                mode = stat.S_IMODE(os.stat(expected_key_path).st_mode)
                self.assertEqual(mode, 0o600)
            self.assertEqual(crypto_mod.decrypt_auth_payload(env), {"access_token": "tok_xyz"})

            # If portable encryption fails, MUST raise instead of silent Base64 downgrade
            with patch.object(crypto_mod, "portable_encrypt", side_effect=OSError("disk full")):
                with self.assertRaises(RuntimeError):
                    crypto_mod.encrypt_auth_payload({"access_token": "tok_xyz"})

    def test_crypto_concurrent_vault_key_creation_returns_single_consistent_key(self):
        results = []
        errors = []
        barrier = threading.Barrier(6)

        def _worker():
            try:
                barrier.wait()
                results.append(crypto_mod._get_or_create_vault_master_key())
            except Exception as err:
                errors.append(err)

        threads = [threading.Thread(target=_worker) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)

        self.assertEqual(errors, [])
        self.assertEqual(len(results), 6)
        self.assertEqual(len(set(results)), 1)


if __name__ == "__main__":
    unittest.main()
