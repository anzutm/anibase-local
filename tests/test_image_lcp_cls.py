import unittest


class ImageLcpClsTestCase(unittest.TestCase):
    def test_index_template_lcp_and_cls(self):
        with open('templates/index.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Hero image preload
        self.assertIn('<link rel="preload" as="image"', content)
        self.assertIn('url_for(\'banner\', anime_name=featured_slides[0].anime.name)', content)

        # Spotlight hero image priority and dimensions
        self.assertIn('fetchpriority="high"', content)
        self.assertIn('decoding="async"', content)
        self.assertIn('width="1200"', content)

        # Continue watching image dimensions and async decoding
        self.assertIn('loading="lazy" decoding="async" width="280" height="158"', content)

        # Grid poster dimensions and async decoding
        self.assertIn('width="225"', content)
        self.assertIn('height="330"', content)

    def test_anime_detail_template_lcp_and_cls(self):
        with open('templates/anime.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Local font declaration (block prevents FOUT during v2 transitions)
        self.assertIn('@font-face', content)
        self.assertTrue('font-display: block;' in content or 'font-display: swap;' in content)
        self.assertIn('NeueMontreal-Regular.otf', content)

        # Hero preload
        self.assertIn('<link rel="preload" as="image"', content)
        self.assertIn('url_for(\'banner\', anime_name=anime_name)', content)

        # Hero banner & poster high priority
        self.assertIn('class="hero-banner"', content)
        self.assertIn('class="hero-poster"', content)
        self.assertIn('fetchpriority="high"', content)

        # Character and episode images
        self.assertIn('width="60" height="60"', content)
        self.assertIn('width="280"', content)
        self.assertIn('width="188"', content)

    def test_movies_template_lcp_and_cls(self):
        with open('templates/movies.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Hero preload
        self.assertIn('<link rel="preload" as="image"', content)
        self.assertIn('featured_movies[0].banner', content)

        # Hero backdrop high priority
        self.assertIn('fetchpriority="high"', content)
        self.assertIn('decoding="sync"', content)

        # Movie library still frames have explicit dimensions for CLS prevention
        self.assertIn('width="960"', content)
        self.assertIn('height="360"', content)

    def test_external_anime_template_lcp_and_cls(self):
        with open('templates/external_anime.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Hero preload
        self.assertIn('<link rel="preload" as="image"', content)
        self.assertIn('anime.banner or anime.poster', content)

        # Hero backdrop shouldn't be lazy
        self.assertNotIn('<img id="extHeroBackdropImg" class="ext-backdrop-img" src="{{ anime.banner }}" alt="" loading="lazy">', content)
        self.assertIn('class="ext-backdrop-img" src="{{ anime.banner }}" alt="" fetchpriority="high" decoding="async"', content)

    def test_style_css_optimizations(self):
        with open('static/css/core.css', 'r', encoding='utf-8') as f:
            content = f.read()

        # No blocking external font @import
        self.assertNotIn('@import url(\'https://fonts.googleapis.com', content)
        self.assertNotIn('@import', content)

        # Local typography @font-face declared
        self.assertIn('@font-face', content)
        self.assertIn("src: url('../fonts/neue-montreal/NeueMontreal-Regular.otf')", content)
        self.assertTrue('font-display: block;' in content or 'font-display: swap;' in content)

        # Aspect ratios defined
        self.assertIn('aspect-ratio: 2 / 3;', content)
        self.assertTrue('aspect-ratio: 16/9;' in content or 'aspect-ratio:16/9;' in content)

    def test_font_preloading_across_templates(self):
        for template in ['templates/base.html', 'templates/anime.html', 'templates/player.html']:
            with open(template, 'r', encoding='utf-8') as f:
                content = f.read()
            self.assertIn('as="font"', content, f"Missing font preload in {template}")
            self.assertIn('NeueMontreal-Regular.otf', content, f"Missing NeueMontreal font preload in {template}")

    def test_no_duplicate_font_face_in_external_css(self):
        with open('static/css/external-anime.css', 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertNotIn('@font-face', content)

    def test_mobile_glass_and_card_rendering_throttled(self):
        with open('static/css/core.css', 'r', encoding='utf-8') as f:
            style_css = f.read()
        self.assertIn('@media (max-width: 768px), (hover: none)', style_css)
        self.assertIn('--glass: blur(6px) saturate(120%);', style_css)
        self.assertIn('--glass: none;', style_css)
        self.assertIn('content-visibility: auto;', style_css)

        with open('static/css/home.css', 'r', encoding='utf-8') as f:
            home_css = f.read()
        self.assertIn('content-visibility: auto;', home_css)
        self.assertIn('contain-intrinsic-size: auto 330px;', home_css)
        self.assertIn('@media (hover: none), (pointer: coarse), (max-width: 768px)', home_css)

        with open('static/css/anime-redesign.css', 'r', encoding='utf-8') as f:
            anime_css = f.read()
        self.assertIn('content-visibility: auto;', anime_css)
        self.assertIn('contain-intrinsic-size: auto 240px;', anime_css)

        with open('static/css/movies-redesign.css', 'r', encoding='utf-8') as f:
            movies_css = f.read()
        self.assertIn('content-visibility: auto;', movies_css)
        self.assertIn('contain-intrinsic-size: auto 330px;', movies_css)

    def test_mobile_motion_throttled_in_js(self):
        with open('static/js/home-motion.js', 'r', encoding='utf-8') as f:
            home_js = f.read()
        self.assertIn('const isMobile = matchMedia', home_js)
        self.assertIn('if (!element || reduced.matches || isMobile || document.hidden || !element.animate) return;', home_js)
        self.assertIn('window.addEventListener(\'scroll\'', home_js)

        with open('static/js/movies.js', 'r', encoding='utf-8') as f:
            movies_js = f.read()
        self.assertIn('IntersectionObserver', movies_js)
        self.assertIn('window.addEventListener(\'scroll\'', movies_js)
        self.assertIn('document.addEventListener(\'visibilitychange\'', movies_js)

    def test_airing_countdown_paused_on_visibility_hidden(self):
        with open('static/js/home.js', 'r', encoding='utf-8') as f:
            index_js = f.read()
        self.assertIn('document.addEventListener(\'visibilitychange\'', index_js)
        self.assertIn('stopHomeAiringTimer()', index_js)

        with open('static/js/anime-detail.js', 'r', encoding='utf-8') as f:
            anime_detail_js = f.read()
        self.assertIn('document.addEventListener(\'visibilitychange\'', anime_detail_js)
        self.assertIn('stopDetailAiringTimer()', anime_detail_js)


if __name__ == '__main__':
    unittest.main()

