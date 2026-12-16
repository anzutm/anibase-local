import os
import tempfile
import os
import re
import tempfile
import unittest
from unittest.mock import patch

import main
import anibase.web.helpers as helpers
import anibase.web.routes_pages as routes_pages


def anime_entry(name, status="FINISHED", language="en", watched=3, total=12):
    return {
        "name": name,
        "episodes": total,
        "score": 80,
        "year": 2024,
        "season": "SPRING",
        "status": status,
        "format": "TV",
        "next_airing": None,
        "watched_episodes": watched,
        "total_episodes": total,
        "watch_progress_percent": round((watched / total) * 100) if total else 0,
        "watch_progress_label": f"{watched}/{total}",
        "watch_status_label": "WATCHING" if watched else "NOT STARTED",
        "watch_status_kind": "watching" if watched else "not_started",
        "all_watched": False,
        "title_lang": language,
    }


def movie_entry(title="Akira", filename="Akira.mkv", progress=37):
    return {
        "title": title,
        "file": filename,
        "poster": f"/poster/{title}",
        "banner": None,
        "score": 80,
        "year": 1988,
        "description": None,
        "duration": 124,
        "genres": [],
        "title_lang": "en",
        "watch_progress_percent": progress,
        "watch_progress_label": "0/1",
        "watch_status_label": "WATCHING" if progress else "NOT STARTED",
        "watch_status_kind": "watching" if progress else "not_started",
    }


class HomeRenderTests(unittest.TestCase):
    def setUp(self):
        self.anime = [anime_entry("Cowboy Bebop"), anime_entry("進撃の巨人", language="ja")]
        self.movies = [movie_entry()]
        self.history = {}
        self.banner_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.banner_dir.cleanup)
        for item in self.anime:
            safe_name = re.sub(r'[<>:"/\\|?*]', "_", item["name"])
            with open(os.path.join(self.banner_dir.name, f"{safe_name}.jpg"), "wb") as f:
                f.write(b"\xff\xd8\xff")
        self.patchers = [
            patch("anibase.web.helpers.is_setup_complete", return_value=True),
            patch.object(routes_pages.constants, "BANNER_CACHE", self.banner_dir.name),
            patch.object(routes_pages, "get_anime", return_value=(self.anime, None)),
            patch.object(routes_pages, "get_movies", return_value=self.movies),
            patch.object(routes_pages, "load_history_data", side_effect=lambda: self.history),
            patch.object(routes_pages, "get_cached_anilist_info", return_value=None),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = main.app.test_client()

    def test_home_renders_contract_fields(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        self.assertIn("View Details", html)
        self.assertIn('value="37"', html)
        self.assertIn('lang="ja"', html)
        self.assertIn('aria-pressed="true"', html)
        self.assertIn('data-poster-fallback=', html)
        self.assertIn('id="homeStatus"', html)
        self.assertIn('role="group" aria-label="Sort library"', html)

    def test_stale_history_entries_are_dropped(self):
        self.history = {
            "Cowboy Bebop": {
                "episode": "1",
                "episode_num": 1,
                "updated_at": "2026-12-11T10:00:00",
                "last_seconds": 300,
                "duration": 1400,
                "media_name": "Cowboy Bebop",
                "display_name": "Cowboy Bebop",
            },
            "Deleted Anime": {
                "episode": "1",
                "updated_at": "2026-12-11T09:00:00",
                "last_seconds": 30,
                "duration": 1400,
                "media_name": "Deleted Anime",
                "display_name": "Deleted Anime",
            },
            "entry:missing.mkv": {
                "episode": "missing.mkv",
                "updated_at": "2026-12-11T08:00:00",
                "last_seconds": 30,
                "duration": 6000,
                "media_name": "Movies",
                "display_name": "Missing Movie",
            },
        }

        response = self.client.get("/")
        html = response.get_data(as_text=True)

        self.assertIn("Cowboy Bebop", html)
        self.assertNotIn("Deleted Anime", html)
        self.assertNotIn("Missing Movie", html)

    def test_library_error_uses_retry_state(self):
        with patch.object(routes_pages, "get_anime", return_value=([], "database unavailable")):
            response = self.client.get("/")
        html = response.get_data(as_text=True)

        self.assertIn("libraryErrorState", html)
        self.assertIn("The library could not be loaded", html)
        self.assertNotIn("Add your anime folder", html)


class HomeIndexContextTests(unittest.TestCase):
    def _index_context(self, path="/", anime=None, movies=None, history=None, cookie=None, metadata=None):
        captured = {}

        def capture(template, **context):
            captured.update(context)
            return "ok"

        anime = anime or []
        movies = movies or []
        history = history or {}
        headers = {"Cookie": cookie} if cookie else {}
        with tempfile.TemporaryDirectory() as banner_dir:
            for item in anime:
                safe_name = re.sub(r'[<>:"/\\|?*]', "_", item["name"])
                with open(os.path.join(banner_dir, f"{safe_name}.jpg"), "wb") as f:
                    f.write(b"\xff\xd8\xff")
            with patch.object(routes_pages.constants, "BANNER_CACHE", banner_dir), \
                 patch.object(routes_pages, "get_anime", return_value=(anime, None)), \
                 patch.object(routes_pages, "get_movies", return_value=movies), \
                 patch.object(routes_pages, "load_history_data", return_value=history), \
                 patch.object(routes_pages, "get_cached_metadata_only", side_effect=(metadata or {}).get), \
                 patch.object(routes_pages, "_schedule_metadata_refresh") as refresh, \
                 patch.object(routes_pages, "get_cached_anilist_info", side_effect=AssertionError("Home must not fetch metadata synchronously")), \
                 patch.object(routes_pages, "render_template", side_effect=capture):
                with main.app.test_request_context(path, headers=headers):
                    routes_pages.index()
        refreshed_names = [call.args[0] for call in refresh.call_args_list]
        self.assertEqual(refreshed_names, [slide["anime"]["name"] for slide in captured["featured_slides"]])
        return captured

    def test_featured_slides_use_cached_metadata_and_keep_cold_candidates(self):
        anime = [anime_entry("Cached"), anime_entry("Cold")]
        info = {"year": 2024, "genres": ["Fantasy"]}
        context = self._index_context(anime=anime, metadata={"Cached": info})
        slides = {slide["anime"]["name"]: slide["info"] for slide in context["featured_slides"]}
        self.assertEqual(slides, {"Cached": info, "Cold": None})

    def test_featured_slides_are_stable_within_a_session(self):
        anime = [anime_entry(f"Anime {index}") for index in range(8)]
        cookie = "home_hero_seed=0011223344556677"
        first = self._index_context(anime=anime, cookie=cookie)
        second = self._index_context(anime=anime, cookie=cookie)
        first_names = [slide["anime"]["name"] for slide in first["featured_slides"]]
        second_names = [slide["anime"]["name"] for slide in second["featured_slides"]]

        self.assertLessEqual(len(first_names), 5)
        self.assertEqual(first_names, second_names)

    def test_featured_slides_are_sampled_from_library(self):
        anime = [anime_entry(f"Anime {index}") for index in range(8)]
        cookie = "home_hero_seed=0011223344556677"
        context = self._index_context(anime=anime, cookie=cookie)
        names = [slide["anime"]["name"] for slide in context["featured_slides"]]
        library = {item["name"] for item in anime}

        if len(anime) >= 5:
            self.assertEqual(len(names), 5)
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(set(names).issubset(library))

    def test_featured_slides_reroll_for_a_new_session(self):
        from datetime import datetime, timezone

        anime = [anime_entry(f"Anime {index}") for index in range(8)]
        orders = set()
        for slot in range(5):
            slot_dt = datetime.fromtimestamp(1_700_000_000 + slot * 1800, tz=timezone.utc)
            with patch.object(routes_pages, "datetime") as mock_dt:
                mock_dt.now.return_value = slot_dt
                context = self._index_context(anime=anime)
            orders.add(tuple(
                slide["anime"]["name"] for slide in context["featured_slides"]
            ))

        self.assertGreater(len(orders), 1)

    def test_invalid_status_filter_falls_back_to_all(self):
        context = self._index_context("/?status=GARBAGE")
        self.assertEqual(context["status_filter"], "ALL")

    def test_continue_watching_is_sorted_and_capped(self):
        anime = [anime_entry(f"Anime {index}") for index in range(8)]
        history = {
            f"Anime {index}": {
                "episode": "1",
                "episode_num": 1,
                "updated_at": f"2026-12-{index + 1:02d}T10:00:00",
                "last_seconds": 30,
                "duration": 1400,
                "media_name": f"Anime {index}",
                "display_name": f"Anime {index}",
            }
            for index in range(8)
        }

        context = self._index_context(anime=anime, history=history)
        names = [item["name"] for item in context["continue_watching"]]

        self.assertEqual(names, [f"Anime {index}" for index in range(7, 1, -1)])


class MovieProgressContractTests(unittest.TestCase):
    def test_get_movies_exposes_percent_progress(self):
        with tempfile.TemporaryDirectory() as movie_dir:
            open(os.path.join(movie_dir, "Film.mkv"), "wb").close()
            with patch.object(helpers.constants, "MOVIE_PATH", movie_dir), \
                 patch.object(helpers, "load_watch_status", return_value={
                     "Movies": {"Film.mkv": {"progress": 37, "watched": False}}
                 }), \
                 patch.object(helpers, "get_cached_anilist_info", return_value=None), \
                 patch.object(helpers, "get_cached_metadata_only", return_value=None):
                with main.app.test_request_context("/"):
                    movies = helpers.get_movies()

        self.assertEqual(len(movies), 1)
        self.assertEqual(movies[0]["watch_progress_percent"], 37)
        self.assertEqual(movies[0]["watch_status_kind"], "watching")


if __name__ == "__main__":
    unittest.main()
