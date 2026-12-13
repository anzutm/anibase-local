import json
import unittest
from unittest.mock import patch, mock_open
import main

class ExternalAnimeTests(unittest.TestCase):
    def setUp(self):
        self.setup_patcher = patch("anibase.web.helpers.is_setup_complete", return_value=True)
        self.setup_patcher.start()
        self.addCleanup(self.setup_patcher.stop)
        self.client = main.app.test_client()
        self.sample_anime = {
            "id": 16498,
            "id_mal": 16498,
            "name": "Attack on Titan",
            "title_english": "Attack on Titan",
            "title_romaji": "Shingeki no Kyojin",
            "title_native": "進撃の巨人",
            "synonyms": ["SnK", "AoT"],
            "description": "Centuries ago, mankind was slaughtered to near extinction by monstrous humanoid creatures called Titans.",
            "format": "TV",
            "status": "Finished",
            "season": "Spring",
            "year": 2013,
            "episodes": 25,
            "duration": 24,
            "start_date": "2013-04-07",
            "end_date": "2013-09-29",
            "score": 85,
            "mean_score": 84,
            "popularity": 500000,
            "favourites": 120000,
            "genres": ["Action", "Fantasy", "Drama"],
            "tags": ["Military", "Post-Apocalyptic", "Gore"],
            "poster": "https://example.com/poster.jpg",
            "banner": "https://example.com/banner.jpg",
            "cover_color": "#3b82f6",
            "studio": "Wit Studio",
            "trailer": {
                "site": "youtube",
                "id": "sample_trailer_id",
                "embed_url": "https://www.youtube-nocookie.com/embed/sample_trailer_id",
                "watch_url": "https://www.youtube.com/watch?v=sample_trailer_id",
                "thumbnail": "https://example.com/thumb.jpg"
            },
            "next_airing": None,
            "characters": [
                {
                    "character_id": 40882,
                    "character_name": "Eren Jaeger",
                    "character_native": "エレン・イェーガー",
                    "character_image": "https://example.com/eren.jpg",
                    "role": "Main",
                    "va_id": 80,
                    "va_name": "Yuki Kaji",
                    "va_native": "梶 裕貴",
                    "va_image": "https://example.com/kaji.jpg"
                }
            ],
            "relations": [
                {
                    "id": 20958,
                    "relation_type": "Sequel",
                    "format": "TV",
                    "status": "Finished",
                    "title": "Attack on Titan Season 2",
                    "title_romaji": "Shingeki no Kyojin Season 2",
                    "poster": "https://example.com/s2.jpg"
                }
            ],
            "recommendations": [
                {
                    "id": 21459,
                    "format": "TV",
                    "status": "Finished",
                    "score": 82,
                    "title": "Kabaneri of the Iron Fortress",
                    "title_romaji": "Koutetsujou no Kabaneri",
                    "poster": "https://example.com/kabaneri.jpg"
                }
            ],
            "anilist_url": "https://anilist.co/anime/16498",
            "mal_url": "https://myanimelist.net/anime/16498",
            "provider": "AniList"
        }

    def test_format_time_until_airing(self):
        self.assertIsNone(main.format_time_until_airing(None))
        self.assertIsNone(main.format_time_until_airing(0))
        self.assertIsNone(main.format_time_until_airing(-10))
        self.assertEqual(main.format_time_until_airing(86400 * 3 + 3600 * 5), "3d 5h")
        self.assertEqual(main.format_time_until_airing(3600 * 2 + 60 * 30), "2h 30m")
        self.assertEqual(main.format_time_until_airing(60 * 45), "45m")
        self.assertEqual(main.format_time_until_airing(30), "< 1m")

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_detail_renders_successfully(self, mock_get_anime, mock_get_cached):
        mock_get_cached.return_value = self.sample_anime
        mock_get_anime.return_value = []

        resp = self.client.get("/anime/external/16498?return_to=/studio/Wit%20Studio")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn("Attack on Titan", html)
        self.assertIn("Wit Studio", html)
        self.assertIn("Eren Jaeger", html)
        self.assertIn("https://example.com/eren.jpg", html)
        self.assertIn("Yuki Kaji", html)
        self.assertIn("Attack on Titan Season 2", html)
        self.assertIn("Kabaneri of the Iron Fortress", html)
        self.assertIn("Back to Wit Studio", html)

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_detail_detects_local_library_match(self, mock_get_anime, mock_get_cached):
        mock_get_cached.return_value = self.sample_anime
        mock_get_anime.return_value = [
            {"name": "Attack on Titan", "status": "ongoing", "score": 90, "episodes": 25}
        ]

        resp = self.client.get("/anime/external/16498")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn("In Local Library", html)
        self.assertIn("Open &amp; Watch in Library", html)

    @patch("main.get_cached_external_anime_info")
    def test_external_anime_detail_not_found_returns_404(self, mock_get_cached):
        mock_get_cached.return_value = None

        resp = self.client.get("/anime/external/999999")
        self.assertEqual(resp.status_code, 404)
        html = resp.data.decode("utf-8")
        self.assertIn("Anime Information Not Found", html)
        self.assertIn("999999", html)

    @patch("main.get_cached_external_anime_info")
    def test_external_anime_detail_safe_return_to(self, mock_get_cached):
        mock_get_cached.return_value = self.sample_anime

        # External / dangerous URLs must be discarded and fall back to index
        resp = self.client.get("/anime/external/16498?return_to=http://evil.com/phishing")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn('href="/"', html)

        # Valid local URL should be accepted
        resp2 = self.client.get("/anime/external/16498?return_to=/studio/MAPPA")
        self.assertEqual(resp2.status_code, 200)
        html2 = resp2.data.decode("utf-8")
        self.assertIn('href="/studio/MAPPA"', html2)
        self.assertIn("Back to MAPPA", html2)

    @patch("main.fetch_anilist_studio_projects")
    @patch("main.get_anime")
    def test_studio_page_links_not_in_library_cards_to_external_detail(self, mock_get_anime, mock_studio_projects):
        mock_get_anime.return_value = []
        mock_studio_projects.return_value = ({
            "studio_info": {"id": 100, "name": "Test Studio"},
            "projects": [
                {
                    "id": 12345,
                    "title": {"english": "Unowned Anime", "romaji": "Unowned Anime"},
                    "coverImage": {"extraLarge": "https://example.com/poster.jpg"},
                    "format": "TV",
                    "status": "FINISHED",
                    "season": "FALL",
                    "seasonYear": 2022,
                    "episodes": 12,
                    "averageScore": 75,
                    "popularity": 1000
                }
            ],
            "provider": "AniList"
        }, None)

        resp = self.client.get("/studio/Test%20Studio")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn('/anime/external/12345', html)
        self.assertIn("Outside Library", html)
        self.assertIn("Anime Info", html)

    def test_external_anime_query_includes_character_images(self):
        from anibase.integrations.anilist import EXTERNAL_ANIME_QUERY
        self.assertIn("characters", EXTERNAL_ANIME_QUERY)
        self.assertIn("image { large medium }", EXTERNAL_ANIME_QUERY)

    def test_cached_external_anime_refreshes_when_missing_character_images(self):
        from anibase.metadata import get_cached_external_anime_info
        stale_data = dict(self.sample_anime)
        stale_data["characters"] = [
            {"character_name": "Eren Jaeger", "character_image": None}
        ]
        fresh_data = dict(self.sample_anime)

        with patch("os.path.exists", return_value=True), \
             patch("builtins.open", mock_open(read_data=json.dumps(stale_data))), \
             patch("anibase.metadata.fetch_external_anime_metadata", return_value=fresh_data) as mock_fetch, \
             patch("anibase.metadata.atomic_write_json_file"):
            result = get_cached_external_anime_info(anilist_id=16498)
            mock_fetch.assert_called_once_with(anilist_id=16498, mal_id=None)
            self.assertEqual(result["characters"][0]["character_image"], "https://example.com/eren.jpg")

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_detail_return_to_profile_and_schedule(self, mock_get_anime, mock_get_cached):
        mock_get_cached.return_value = self.sample_anime
        mock_get_anime.return_value = []

        resp_profile = self.client.get("/anime/external/16498?return_to=/profile")
        self.assertEqual(resp_profile.status_code, 200)
        html_profile = resp_profile.data.decode("utf-8")
        self.assertIn('href="/profile"', html_profile)
        self.assertIn("Back to Profile", html_profile)

        resp_schedule = self.client.get("/anime/external/16498?return_to=/schedule")
        self.assertEqual(resp_schedule.status_code, 200)
        html_schedule = resp_schedule.data.decode("utf-8")
        self.assertIn('href="/schedule"', html_schedule)
        self.assertIn("Back to Schedule", html_schedule)

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_normalizes_format_and_status(self, mock_get_anime, mock_get_cached):
        raw_anime = dict(self.sample_anime)
        raw_anime["format"] = "TV_SHORT"
        raw_anime["status"] = "FINISHED"
        mock_get_cached.return_value = raw_anime
        mock_get_anime.return_value = []

        resp = self.client.get("/anime/external/16498")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn("TV Short", html)
        self.assertIn("Finished", html)
        self.assertNotIn("TV_SHORT", html)

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    @patch("anibase.web.routes_pages.get_season_metadata_name", side_effect=lambda name, s: f"{name} {s}")
    @patch("anibase.web.routes_pages._list_local_season_folders", return_value=["Season 2", "Season 3"])
    def test_external_anime_multi_season_local_match(
        self,
        _mock_seasons,
        _mock_meta_name,
        mock_get_anime,
        mock_get_cached,
    ):
        s3_anime = dict(self.sample_anime)
        s3_anime["id"] = 51000
        s3_anime["id_mal"] = 51000
        s3_anime["name"] = "Arifureta Season 3"
        s3_anime["title_english"] = "Arifureta: From Commonplace to World's Strongest Season 3"
        s3_anime["title_romaji"] = "Arifureta Shokugyou de Sekai Saikyou Season 3"
        s3_anime["synonyms"] = []

        mock_get_anime.return_value = [
            {"name": "Arifureta", "status": "ongoing", "score": 80, "episodes": 16}
        ]
        mock_get_cached.return_value = s3_anime

        resp = self.client.get("/anime/external/51000")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn("In Local Library", html)
        self.assertIn("Open &amp; Watch in Library", html)
        self.assertIn("/anime/Arifureta?season=Season+3", html)

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_popularity_users_and_lazy_trailer(self, mock_get_anime, mock_get_cached):
        mock_get_cached.return_value = self.sample_anime
        mock_get_anime.return_value = []

        resp = self.client.get("/anime/external/16498")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        # Popularity displays user count, not rank hash
        self.assertIn("500,000 users", html)
        self.assertNotIn("#500,000", html)
        # Hero meta excludes duplicate "25 Episodes" / "24 min", kept in facts strip
        self.assertNotIn("25 Episodes", html)
        self.assertIn("25 &middot; 24m", html)
        # Trailer uses lazy-load thumbnail trigger instead of eager iframe
        self.assertIn('id="extTrailerTrigger"', html)
        self.assertIn('data-embed-url="https://www.youtube-nocookie.com/embed/sample_trailer_id?autoplay=1&rel=0"', html)
        self.assertNotIn("<iframe", html)

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_cast_and_recommendations_collapse_controls(self, mock_get_anime, mock_get_cached):
        rich = dict(self.sample_anime)
        rich["characters"] = [
            {
                "character_id": i,
                "character_name": f"Char {i}",
                "character_native": "",
                "character_image": f"https://example.com/char{i}.jpg",
                "role": "Supporting",
                "va_id": 100 + i,
                "va_name": f"VA {i}",
                "va_native": "",
                "va_image": f"https://example.com/va{i}.jpg",
            }
            for i in range(15)
        ]
        rich["recommendations"] = [
            {
                "id": 300 + i,
                "format": "TV",
                "status": "Finished",
                "score": 80,
                "title": f"Rec {i}",
                "title_romaji": f"Rec {i}",
                "poster": "",
            }
            for i in range(12)
        ]
        mock_get_cached.return_value = rich
        mock_get_anime.return_value = []

        resp = self.client.get("/anime/external/16498")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn('id="extCastToggleBtn"', html)
        self.assertIn("Show all 15", html)
        self.assertIn('class="character-grid"', html)
        self.assertIn('class="character-card is-extra" hidden', html)
        self.assertIn('width="64" height="88"', html)
        self.assertIn('id="extRecsToggleBtn"', html)
        self.assertIn("Show more", html)

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_sanitizes_description_and_read_more(self, mock_get_anime, mock_get_cached):
        from anibase.utils import (
            sanitize_anilist_description_text,
            sanitize_anilist_description_paragraphs,
        )

        raw = (
            'First <i>italic</i> &amp; <b>bold</b> &quot;quote&quot;.<br><br>'
            '<script>alert(1)</script>Second paragraph ~!secret spoiler ' + ('x' * 400) + '!~ end.'
        )
        clean_text = sanitize_anilist_description_text(raw)
        self.assertNotIn("<br>", clean_text)
        self.assertNotIn("<script>", clean_text)
        self.assertNotIn("secret spoiler", clean_text)
        self.assertIn('First italic & bold "quote".', clean_text)
        self.assertIn("Second paragraph end.", clean_text)

        # Truncation happens on cleaned text, never mid-tag or mid-entity
        truncated = sanitize_anilist_description_text(raw, max_len=36)
        self.assertNotIn("&quot", truncated)
        self.assertNotIn("<", truncated)
        self.assertTrue(truncated.endswith("..."))

        paragraphs = sanitize_anilist_description_paragraphs(raw)
        self.assertEqual(len(paragraphs), 2)
        self.assertIn("<i>italic</i>", str(paragraphs[0]))
        self.assertIn("<b>bold</b>", str(paragraphs[0]))
        self.assertNotIn("<script>", str(paragraphs[1]))
        self.assertNotIn("secret spoiler", str(paragraphs[1]))

        # Short cleaned synopsis padded by a huge spoiler must NOT trigger Read more
        sample = dict(self.sample_anime)
        sample["description"] = raw
        mock_get_cached.return_value = sample
        mock_get_anime.return_value = []

        resp = self.client.get("/anime/external/16498")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertNotIn("&lt;br&gt;", html)
        self.assertNotIn("<br>", html)
        self.assertNotIn("secret spoiler", html)
        self.assertIn("<i>italic</i>", html)
        self.assertIn("<b>bold</b>", html)
        self.assertNotIn('id="extSynopsisToggle"', html)

        # Genuinely long cleaned synopsis (> 360 chars) MUST trigger Read more
        long_sample = dict(self.sample_anime)
        long_sample["description"] = ("A clean sentence about titans and walls. " * 12) + "<br><br>More details."
        mock_get_cached.return_value = long_sample
        resp_long = self.client.get("/anime/external/16498")
        self.assertEqual(resp_long.status_code, 200)
        self.assertIn('id="extSynopsisToggle"', resp_long.data.decode("utf-8"))

    @patch("anibase.web.routes_pages.get_cached_airing_schedule")
    @patch("main.get_existing_anime_names", return_value=[])
    def test_schedule_links_non_library_anime_to_external_detail(self, _mock_names, mock_schedule):
        from datetime import datetime, timezone
        fixed_now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=timezone.utc)
        future_ts = int(fixed_now.timestamp()) + 3600
        mock_schedule.return_value = ([
            {
                "airingAt": future_ts,
                "episode": 11,
                "media": {
                    "id": 98765,
                    "idMal": 54321,
                    "title": {"english": "Black Clover Season 2", "romaji": "Black Clover 2"},
                    "coverImage": {"extraLarge": "https://example.com/bc2.jpg"},
                    "format": "TV",
                },
            }
        ], None)

        with patch("anibase.web.routes_pages.datetime") as mock_dt:
            mock_dt.now.side_effect = lambda tz=None: fixed_now.astimezone(tz) if tz else fixed_now.replace(tzinfo=None)
            mock_dt.fromtimestamp.side_effect = datetime.fromtimestamp
            resp = self.client.get("/schedule")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn('/anime/external/98765?return_to=/schedule', html)
        self.assertNotIn("Search &amp; download Black Clover Season 2 in Download Hub", html)

    @patch("main.get_cached_external_anime_info")
    @patch("main.get_anime")
    def test_external_anime_return_to_movie_detail(self, mock_get_anime, mock_get_cached):
        mock_get_cached.return_value = self.sample_anime
        mock_get_anime.return_value = []

        resp = self.client.get("/anime/external/16498?return_to=/movie/Your%20Name.mkv")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn('href="/movie/Your Name.mkv"', html)
        self.assertIn("Back to Movie", html)

    @patch("anibase.integrations.tenrai.fetch_tenrai_json")
    @patch("anibase.integrations.anilist.can_attempt_anilist", return_value=False)
    def test_fetch_external_anime_falls_back_to_tenrai_when_anilist_unavailable(self, _mock_can, mock_tenrai_json):
        from anibase.metadata import fetch_external_anime_metadata

        def fake_tenrai(path, params=None):
            if path == "/anime/16498/full":
                return {
                    "data": {
                        "mal_id": 16498,
                        "title": "Shingeki no Kyojin",
                        "title_english": "Attack on Titan",
                        "synopsis": "Tenrai synopsis.",
                        "type": "TV",
                        "status": "Finished Airing",
                        "episodes": 25,
                        "duration": "24 min per ep",
                        "score": 8.54,
                        "members": 3900000,
                        "genres": [{"name": "Action"}],
                        "themes": [{"name": "Gore"}],
                        "studios": [{"name": "Wit Studio"}],
                        "images": {"jpg": {"large_image_url": "https://example.com/tenrai.jpg"}},
                        "aired": {"from": "2013-04-07T00:00:00+00:00", "to": "2013-09-29T00:00:00+00:00"},
                        "relations": [
                            {"relation": "Sequel", "entry": [{"mal_id": 25777, "type": "anime", "title": "AoT S2"}]}
                        ],
                    }
                }
            if path == "/anime/16498/characters":
                return {
                    "data": [
                        {
                            "character": {"mal_id": 40882, "name": "Eren Yeager", "images": {"jpg": {"image_url": "https://example.com/eren.jpg"}}},
                            "role": "Main",
                            "voice_actors": [
                                {"language": "Japanese", "person": {"mal_id": 672, "name": "Kaji, Yuuki", "images": {"jpg": {"image_url": "https://example.com/kaji.jpg"}}}}
                            ],
                        }
                    ]
                }
            if path == "/anime/16498/recommendations":
                return {
                    "data": [
                        {"entry": {"mal_id": 28623, "title": "Kabaneri", "images": {"jpg": {"large_image_url": "https://example.com/kab.jpg"}}}}
                    ]
                }
            return None

        mock_tenrai_json.side_effect = fake_tenrai
        result = fetch_external_anime_metadata(mal_id=16498)
        self.assertIsNotNone(result)
        self.assertEqual(result["provider"], "Tenrai")
        self.assertEqual(result["name"], "Attack on Titan")
        self.assertEqual(result["popularity"], 3900000)
        self.assertEqual(result["characters"][0]["va_provider"], "tenrai")
        self.assertEqual(result["relations"][0]["id_mal"], 25777)
        self.assertEqual(result["recommendations"][0]["id_mal"], 28623)

    @patch("anibase.integrations.tenrai.get_tenrai_airing_schedule", return_value=([{"airingAt": 123}], None))
    @patch("anibase.integrations.anilist.can_attempt_anilist", return_value=False)
    def test_get_airing_schedule_uses_tenrai_immediately_during_cooldown(self, _mock_can, mock_tenrai_sched):
        from anibase.metadata import get_airing_schedule

        schedules, err = get_airing_schedule()
        self.assertIsNone(err)
        self.assertEqual(schedules, [{"airingAt": 123}])
        mock_tenrai_sched.assert_called_once()

    @patch("anibase.web.routes_pages.get_tenrai_studio_projects")
    @patch("anibase.web.routes_pages.fetch_anilist_studio_projects", return_value=(None, "AniList down"))
    @patch("anibase.web.routes_pages.get_anime", return_value=[])
    def test_studio_page_tenrai_fallback_links_via_mal_id(self, _mock_anime, _mock_al, mock_tenrai_studio):
        mock_tenrai_studio.return_value = ({
            "studio_info": {"id": 858, "name": "Wit Studio"},
            "projects": [
                {
                    "id": 16498,
                    "mal_id": 16498,
                    "title": {"english": "Attack on Titan", "romaji": "Shingeki no Kyojin"},
                    "coverImage": {"extraLarge": "https://example.com/aot.jpg"},
                    "format": "TV",
                    "status": "FINISHED",
                    "averageScore": 85,
                }
            ],
            "provider": "tenrai",
        }, None)

        resp = self.client.get("/studio/Wit%20Studio")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        self.assertIn("/anime/external/mal/16498", html)

if __name__ == "__main__":
    unittest.main()
