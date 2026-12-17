import os
import threading
import time
import unittest

from flask import Flask, Response, send_from_directory
from werkzeug.serving import make_server


class EpisodeThumbnailBrowserTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("ANIBASE_BROWSER_TESTS") == "1",
                         "Set ANIBASE_BROWSER_TESTS=1 to run browser integration tests")
    def test_queue_limits_requests_and_recovers_without_reload(self):
        try:
            import importlib
            playwright_sync = importlib.import_module("playwright.sync_api")
            sync_playwright = playwright_sync.sync_playwright
        except ImportError:
            self.skipTest("Playwright is not installed")

        project_root = os.path.dirname(os.path.dirname(__file__))
        app = Flask(__name__)
        attempts = {}
        activity = {"current": 0, "maximum": 0}
        lock = threading.Lock()

        @app.get("/")
        def index():
            cards = "".join(
                '<img class="episode-thumbnail" '
                'src="data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs=" '
                f'data-thumbnail-src="/thumbnail/{index}">' for index in range(5)
            )
            return (
                '<!doctype html><html><body>'
                f'{cards}<script src="/assets/js/episode-thumbnails.js"></script>'
                '</body></html>'
            )

        @app.get("/assets/<path:name>")
        def assets(name):
            return send_from_directory(os.path.join(project_root, "static"), name)

        @app.get("/thumbnail/<int:index>")
        def thumbnail(index):
            with lock:
                attempts[index] = attempts.get(index, 0) + 1
                activity["current"] += 1
                activity["maximum"] = max(activity["maximum"], activity["current"])
            try:
                time.sleep(0.08)
                if index == 0 and attempts[index] == 1:
                    return Response("", status=503, headers={"Retry-After": "1"})
                return Response(
                    '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2">'
                    '<rect width="2" height="2" fill="black"/></svg>',
                    mimetype="image/svg+xml"
                )
            finally:
                with lock:
                    activity["current"] -= 1

        server = make_server("127.0.0.1", 0, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                launch_kwargs = {"headless": True}
                pw_channel = os.environ.get("PLAYWRIGHT_CHANNEL", "").strip()
                if pw_channel:
                    launch_kwargs["channel"] = pw_channel
                browser = playwright.chromium.launch(**launch_kwargs)
                page = browser.new_page(viewport={"width": 900, "height": 700})
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                page.wait_for_function(
                    "[...document.querySelectorAll('[data-thumbnail-src]')]"
                    ".every(image => image.dataset.thumbnailState === 'ready')",
                    timeout=10000
                )
                self.assertEqual(page.evaluate("performance.getEntriesByType('navigation').length"), 1)
                self.assertEqual(page.locator('[data-thumbnail-state="ready"]').count(), 5)
                self.assertGreaterEqual(attempts.get(0, 0), 2)
                self.assertLessEqual(activity["maximum"], 2)
                browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)


class EpisodeThumbnailScriptUnitTests(unittest.TestCase):
    def setUp(self):
        self.project_root = os.path.dirname(os.path.dirname(__file__))

    def test_script_exposes_init_and_mutation_observer(self):
        js_path = os.path.join(self.project_root, "static", "js/episode-thumbnails.js")
        self.assertTrue(os.path.exists(js_path))
        with open(js_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("window.initEpisodeThumbnails = initEpisodeThumbnails", content)
        self.assertIn("MutationObserver", content)
        self.assertIn("IntersectionObserver", content)
        self.assertIn("activeLoads = new Set()", content)

    def test_anime_template_invokes_thumbnail_init_on_season_switch(self):
        anime_html_path = os.path.join(self.project_root, "templates", "anime.html")
        anime_js_path = os.path.join(self.project_root, "static", "js", "anime-detail.js")
        with open(anime_html_path, "r", encoding="utf-8") as f:
            content = f.read()
        with open(anime_js_path, "r", encoding="utf-8") as f:
            js_content = f.read()

        self.assertIn("anime-detail.js", content)
        self.assertIn("window.initEpisodeThumbnails()", js_content)
        self.assertIn("window.initEpisodeThumbnails(grid)", js_content)
        self.assertIn("episode-thumbnails.js?v=2", content.replace("', v='", "?v=").replace('", v="', "?v="))

    def test_player_template_uses_version_2(self):
        player_html_path = os.path.join(self.project_root, "templates", "player.html")
        with open(player_html_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("episode-thumbnails.js?v=2", content.replace("', v='", "?v=").replace('", v="', "?v="))


if __name__ == "__main__":
    unittest.main()
