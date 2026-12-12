import unittest
from unittest.mock import patch
import main


class SetupPageTests(unittest.TestCase):
    def setUp(self):
        self.client = main.app.test_client()

    def test_setup_get_redirects_when_already_complete(self):
        with patch("anibase.web.routes_pages.is_setup_complete", return_value=True):
            resp = self.client.get("/setup")
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers.get("Location", "").endswith("/"))

    def test_setup_get_renders_v2_form_and_four_themes_when_incomplete(self):
        fake_settings = {"library_paths": [], "theme_preset": "dark-blue"}
        with patch("anibase.web.routes_pages.load_settings", return_value=fake_settings), \
             patch("anibase.web.routes_pages.is_setup_complete", return_value=False), \
             patch("anibase.web.helpers.is_setup_complete", return_value=False):
            resp = self.client.get("/setup")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn("<h1>Set up AniBase</h1>", html)
        self.assertIn('id="setupForm"', html)
        self.assertIn('name="library_paths"', html)
        for theme_id in ("dark-blue", "dark-orange", "dark-green", "dark-rose"):
            self.assertIn(f'value="{theme_id}"', html)
        self.assertIn("Save &amp; Scan Library", html)
        self.assertNotIn("YOUR PRIVATE SCREENING ROOM", html)

    def test_setup_post_empty_paths_returns_error(self):
        fake_settings = {"library_paths": [], "theme_preset": "dark-blue", "action_token": "tok"}
        with patch("anibase.web.routes_pages.load_settings", return_value=fake_settings), \
             patch("anibase.web.routes_pages.validate_action_token", return_value=True), \
             patch("anibase.web.helpers.is_setup_complete", return_value=False):
            resp = self.client.post("/setup", data={"library_paths": [""], "action_token": "tok"})
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn("Add at least one anime library folder to continue.", html)

    def test_setup_post_valid_path_saves_and_renders_setup_loading(self):
        fake_settings = {"library_paths": [], "theme_preset": "dark-blue", "action_token": "tok"}
        saved = {}

        def capture_save(payload):
            saved.update(payload)

        with patch("anibase.web.routes_pages.load_settings", return_value=fake_settings), \
             patch("anibase.web.routes_pages.validate_action_token", return_value=True), \
             patch("anibase.web.routes_pages.normalize_library_paths", return_value=["/tmp/anime"]), \
             patch("anibase.web.routes_pages.save_settings", side_effect=capture_save), \
             patch("anibase.web.routes_pages.apply_settings"), \
             patch("anibase.web.routes_pages.reconfigure_library_observer"), \
             patch("anibase.web.routes_pages.start_auto_import_worker"), \
             patch("anibase.web.helpers.is_setup_complete", return_value=False):
            resp = self.client.post(
                "/setup",
                data={
                    "library_paths": ["/tmp/anime"],
                    "theme_preset": "dark-rose",
                    "action_token": "tok",
                },
            )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(saved.get("setup_completed"))
        self.assertEqual(saved.get("theme_preset"), "dark-rose")
        self.assertEqual(saved.get("library_paths"), ["/tmp/anime"])
        html = resp.data.decode("utf-8")
        self.assertIn('id="setupPreparation"', html)
        self.assertIn('data-sync-url="/setup/sync"', html)
        self.assertIn("Indexing your library", html)


if __name__ == "__main__":
    unittest.main()
