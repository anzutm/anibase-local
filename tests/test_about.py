import os
import re
import tempfile
import unittest
from unittest.mock import patch

import anibase.constants as anibase_constants
from anibase.settings import apply_settings, get_default_settings, save_settings
from anibase.web import create_app
from anibase.web import routes_pages
from scripts import build_arch_linux as build


class AboutBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.orig_settings_file = anibase_constants.SETTINGS_FILE
        self.orig_anime_paths = anibase_constants.ANIME_PATHS
        self.test_settings_file = os.path.join(self.temp_dir.name, "settings.json")
        anibase_constants.SETTINGS_FILE = self.test_settings_file

        defaults = get_default_settings()
        defaults["setup_completed"] = True
        defaults["library_paths"] = [os.path.join(self.temp_dir.name, "AnimeLib")]
        defaults["theme_preset"] = "dark-rose"
        defaults["lan_access_enabled"] = False
        defaults["discord_rpc_enabled"] = True
        os.makedirs(defaults["library_paths"][0], exist_ok=True)
        save_settings(defaults)
        apply_settings(defaults)

        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        anibase_constants.SETTINGS_FILE = self.orig_settings_file
        anibase_constants.ANIME_PATHS = self.orig_anime_paths
        try:
            apply_settings(get_default_settings())
        except Exception:
            pass
        self.temp_dir.cleanup()

    def test_about_route_populated_library_localhost(self):
        sample_anime = [{"name": f"Anime {i}"} for i in range(1, 22)]
        with patch("anibase.web.routes_pages.get_anime", return_value=(sample_anime, None)), \
             patch("anibase.web.routes_pages.load_mal_auth", return_value={"access_token": "tok"}), \
             patch("anibase.web.routes_pages.get_media_dependency_diagnostics", return_value={"ffmpeg": {"available": True}}):
            with self.app.test_request_context("/about", environ_base={"REMOTE_ADDR": "127.0.0.1"}):
                ctx = routes_pages._build_about_context()

            resp = self.client.get("/about", environ_base={"REMOTE_ADDR": "127.0.0.1"})

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(ctx["app_version"], anibase_constants.APP_VERSION)
        self.assertNotIn("python_version", ctx)
        self.assertEqual(ctx["anime_count"], 21)
        self.assertEqual(ctx["library_paths_count"], 1)
        self.assertTrue(ctx["is_local_client"])
        self.assertFalse(ctx["lan_enabled"])
        self.assertTrue(ctx["mal_connected"])
        self.assertTrue(ctx["ffmpeg_ready"])
        self.assertTrue(ctx["discord_enabled"])
        self.assertEqual(ctx["active_theme_label"], "Crimson Rose")
        self.assertFalse(ctx["stats_unavailable"])

        cols = ctx["poster_wall_columns"]
        self.assertEqual(len(cols), 3)
        flat_posters = [p for col in cols for p in col]
        self.assertEqual(len(flat_posters), 18)
        for item in flat_posters:
            self.assertTrue(item["url"].startswith("/poster/"), item["url"])
            self.assertNotIn(self.temp_dir.name, item["url"])

        html = resp.get_data(as_text=True)
        self.assertIn(f"v{anibase_constants.APP_VERSION}", html)
        self.assertIn("21 anime", html)
        self.assertIn("Open Library", html)
        self.assertIn("Settings", html)
        self.assertIn('data-curtain="hero"', html)
        self.assertIn('data-curtain="reveal"', html)
        self.assertIn('id="aboutScrollHud"', html)
        self.assertIn('id="aboutScrollCue"', html)
        self.assertIn("Scroll down", html)
        self.assertIn('class="about-poster-wall"', html)
        self.assertIn('id="aboutCurtainWrap"', html)
        closing_html = html.split('id="aboutCurtainWrap"', 1)[1].split("</footer>", 1)[0]
        self.assertIn("Start watching", closing_html)
        self.assertEqual(closing_html.lower().count("library"), 1)
        self.assertNotIn('about-aurora', html)
        self.assertNotIn('about-metallic-text', html)
        self.assertNotIn('about-grid-bg', html)
        self.assertNotIn('about-giant-bg', html)
        self.assertNotIn('about-marquee-band', html)
        self.assertNotIn('about-version-pill', html)
        self.assertIn("MIT License", html)
        self.assertIn("static/js/about.js", html)
        self.assertEqual(html.count("css/about.css"), 1)
        self.assertEqual(html.count("js/about.js"), 1)
        self.assertNotIn('class="about-version"', html)
        self.assertIn("Desktop shell", html)
        self.assertIn("Tray &amp; updates", html)
        self.assertNotIn("static/js/about-canvas.js", html)
        self.assertNotIn("support-pages.css", html)
        self.assertIn("MAL connected", html)
        self.assertIn("FFmpeg ready", html)
        hero_html = html.split('id="about-overview"', 1)[1].split('id="about-privacy"', 1)[0]
        privacy_html = html.split('id="about-privacy"', 1)[1].split('id="aboutEditorialSheet"', 1)[0]
        self.assertIn("desktop, tablet, and phone", hero_html)
        self.assertNotIn("Crimson Rose", hero_html)
        self.assertNotIn("never re-encodes", hero_html)
        self.assertIn("AniBase never re-encodes or alters video content.", privacy_html)
        self.assertIn("Settings and folder changes stay on the host.", privacy_html)
        self.assertIn("Windows DPAPI, or a local key on Linux", privacy_html)
        self.assertNotIn("about-statement-idx", privacy_html)
        self.assertLessEqual(privacy_html.lower().count("this computer"), 2)
        caps_html = html.split('id="about-capabilities"', 1)[1].split('id="about-architecture"', 1)[0]
        self.assertEqual(caps_html.count('class="about-cap-tags"'), 7)
        self.assertIn("Timetable", caps_html)
        self.assertIn("Title mappings", caps_html)
        self.assertIn("JSON backup", caps_html)
        self.assertIn("Discord RPC", caps_html)

    def test_about_route_empty_library_fallback(self):
        with patch("anibase.web.routes_pages.get_anime", return_value=([], None)), \
             patch("anibase.web.routes_pages.load_mal_auth", return_value={}), \
             patch("anibase.web.routes_pages.get_media_dependency_diagnostics", return_value={"ffmpeg": {"available": False}}):
            with self.app.test_request_context("/about", environ_base={"REMOTE_ADDR": "127.0.0.1"}):
                ctx = routes_pages._build_about_context()

            resp = self.client.get("/about", environ_base={"REMOTE_ADDR": "127.0.0.1"})

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(ctx["anime_count"], 0)
        self.assertEqual(ctx["poster_wall_columns"], [])
        self.assertFalse(ctx["mal_connected"])
        self.assertFalse(ctx["ffmpeg_ready"])
        self.assertFalse(ctx["stats_unavailable"])

        html = resp.get_data(as_text=True)
        self.assertIn('data-curtain="hero"', html)
        self.assertNotIn('class="about-poster-wall"', html)
        self.assertIn("0 anime", html)
        self.assertIn("MAL not connected", html)
        self.assertIn("FFmpeg not found", html)

    def test_about_route_lan_privacy_masks_host_paths(self):
        lan_settings = get_default_settings()
        lan_settings["setup_completed"] = True
        lan_settings["library_paths"] = [os.path.join(self.temp_dir.name, "AnimeLib")]
        lan_settings["lan_access_enabled"] = True
        save_settings(lan_settings)
        apply_settings(lan_settings)

        sample_anime = [{"name": "Frieren"}, {"name": "Bocchi"}]
        with patch("anibase.web.routes_pages.get_anime", return_value=(sample_anime, None)), \
             patch("anibase.web.routes_pages.load_mal_auth", return_value={}), \
             patch("anibase.web.routes_pages.get_media_dependency_diagnostics", return_value={"ffmpeg": {"available": True}}):
            with self.app.test_request_context("/about", environ_base={"REMOTE_ADDR": "192.168.1.50"}):
                ctx = routes_pages._build_about_context()

            resp = self.client.get("/about", environ_base={"REMOTE_ADDR": "192.168.1.50"})

        self.assertEqual(resp.status_code, 200)
        self.assertFalse(ctx["is_local_client"])
        self.assertTrue(ctx["lan_enabled"])
        self.assertIsNone(ctx["library_paths_count"])
        self.assertEqual(ctx["anime_count"], 2)
        flat_posters = [p for col in ctx["poster_wall_columns"] for p in col]
        self.assertEqual(len(flat_posters), 2)
        for item in flat_posters:
            self.assertTrue(item["url"].startswith("/poster/"))

        html = resp.get_data(as_text=True)
        about_html = html.split('id="aboutTop"', 1)[1]
        self.assertIn("LAN Client", about_html)
        self.assertNotIn(self.temp_dir.name, html)
        self.assertNotIn(anibase_constants.USER_DATA_DIR, html)
        self.assertNotIn('class="about-text-link"', about_html)
        self.assertNotIn('href="/settings"', about_html)

    def test_about_route_error_fallbacks_still_return_200(self):
        with patch("anibase.web.routes_pages.load_settings", side_effect=OSError("settings corrupt")), \
             patch("anibase.web.routes_pages.get_anime", side_effect=RuntimeError("db locked")), \
             patch("anibase.web.routes_pages.load_mal_auth", side_effect=ValueError("bad auth")), \
             patch("anibase.web.routes_pages.get_media_dependency_diagnostics", side_effect=RuntimeError("diag fail")):
            with self.app.test_request_context("/about", environ_base={"REMOTE_ADDR": "127.0.0.1"}):
                ctx = routes_pages._build_about_context()

            resp = self.client.get("/about", environ_base={"REMOTE_ADDR": "127.0.0.1"})

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(ctx["stats_unavailable"])
        self.assertIsNone(ctx["anime_count"])
        self.assertIsNone(ctx["library_paths_count"])
        self.assertEqual(ctx["poster_wall_columns"], [])
        self.assertIsNone(ctx["lan_enabled"])
        self.assertIsNone(ctx["mal_connected"])
        self.assertIsNone(ctx["ffmpeg_ready"])
        self.assertIsNone(ctx["discord_enabled"])

        html = resp.get_data(as_text=True)
        self.assertIn("&mdash;", html)
        self.assertIn('data-curtain="hero"', html)

    def test_about_css_uses_v2_tokens_and_balanced_braces(self):
        css_path = os.path.join(build.PROJECT_ROOT, "static", "css", "about.css")
        with open(css_path, "r", encoding="utf-8") as handle:
            css_text = handle.read()

        self.assertEqual(css_text.count("{"), css_text.count("}"))
        self.assertIn("var(--v2-canvas)", css_text)
        self.assertIn("var(--v2-surface)", css_text)
        self.assertIn("var(--v2-accent-text", css_text)

        legacy_tokens = re.findall(
            r"var\(--(?:bg|bg2|card|border|text|text-secondary|primary|primary-hover|cyan|surface-glass)\b",
            css_text,
        )
        self.assertEqual(legacy_tokens, [], f"Forbidden v1 tokens found: {legacy_tokens}")

        hardcoded_hex = re.findall(r"#[0-9a-fA-F]{3,8}\b", css_text)
        self.assertEqual(hardcoded_hex, [], f"Hardcoded hex colors found: {hardcoded_hex}")

        hardcoded_rgba = re.findall(r"rgba?\(", css_text, flags=re.IGNORECASE)
        self.assertEqual(hardcoded_rgba, [], f"Hardcoded rgb/rgba colors found: {hardcoded_rgba}")

    def test_about_assets_registered_in_build_manifest(self):
        self.assertIn("templates/project-overview.html", build.REQUIRED_ASSETS)
        self.assertIn("static/css/about.css", build.REQUIRED_ASSETS)
        self.assertIn("static/js/about.js", build.REQUIRED_ASSETS)
        self.assertNotIn("static/js/about-canvas.js", build.REQUIRED_ASSETS)


if __name__ == "__main__":
    unittest.main()
