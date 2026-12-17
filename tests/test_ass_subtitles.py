"""Original fansub typesetting must bypass the lossy plain-caption path."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import main


ASS_FIXTURE = r"""[Script Info]
ScriptType: v4.00+
PlayResX: 640
PlayResY: 360
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,24,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 2,0:00:00.00,0:00:05.00,Default,,0,0,0,,{\an7\pos(400,80)\frz5}PHONE CHAT
Dialogue: 1,0:00:06.00,0:00:09.00,Default,,0,0,0,,{\an7\move(40,80,80,80)\k40}Moving text
"""


class AssSubtitleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.video = self.root / 'Episode.mkv'
        self.video.write_bytes(b'video')
        self.cache = self.root / 'cache'
        self.streams = [
            {'index': 2, 'codec_name': 'ass', 'codec_type': 'subtitle', 'tags': {'language': 'ind'}},
            {'index': 3, 'codec_type': 'attachment', 'extradata_size': 100,
             'tags': {'filename': '../../font.ttf'}},
        ]

    def probe(self, *args, **kwargs):
        return SimpleNamespace(returncode=0, stdout=json.dumps({'streams': self.streams}))

    def convert(self, args, **kwargs):
        if '-dump_attachment:3' in args:
            Path(args[args.index('-dump_attachment:3') + 1]).write_bytes(b'font')
        else:
            self.assertEqual(args[args.index('-c:s') + 1], 'copy')
            Path(args[-1]).write_text(ASS_FIXTURE, encoding='utf-8')
        return {'ok': True}

    def assets(self):
        return main.get_ass_subtitle_assets(str(self.video), str(self.cache))

    def test_original_coordinates_layers_and_safe_font_names_are_preserved(self):
        with patch.object(main, 'run_hidden_subprocess', side_effect=self.probe), \
             patch.object(main, 'run_ffmpeg_command', side_effect=self.convert), \
             patch.object(main, 'clean_generated_subtitle_vtt') as cleaner:
            folder, manifest = self.assets()
        self.assertEqual(manifest['renderer'], 'ass')
        self.assertEqual(manifest['fonts'], ['font-3.ttf'])
        self.assertEqual(Path(folder, 'track.ass').read_text(encoding='utf-8'), ASS_FIXTURE)
        cleaner.assert_not_called()

    def test_cache_skips_probe_and_refreshes_when_sidecar_added_or_removed(self):
        with patch.object(main, 'run_hidden_subprocess', side_effect=self.probe) as probe, \
             patch.object(main, 'run_ffmpeg_command', side_effect=self.convert):
            first = self.assets()
            self.assertEqual(self.assets(), first)
            self.assertEqual(probe.call_count, 1)
            sidecar = self.root / 'Episode.ass'
            sidecar.write_text(ASS_FIXTURE)
            # Even an older sidecar changes source selection and invalidates the cache.
            os.utime(sidecar, (1, 1))
            second = self.assets()
            self.assertNotEqual(first[0], second[0])
            sidecar.unlink()
            self.assertEqual(self.assets(), first)

    def test_plain_sidecar_uses_native_caption_fallback_without_probe(self):
        (self.root / 'Episode.srt').write_text('1\n00:00:01,000 --> 00:00:02,000\nHello\n')
        with patch.object(main, 'run_hidden_subprocess') as probe:
            _, manifest = self.assets()
            self.assertEqual(manifest['renderer'], 'vtt')
            probe.assert_not_called()

    def test_failed_extraction_is_not_published_as_cached_success(self):
        with patch.object(main, 'run_hidden_subprocess', side_effect=self.probe), \
             patch.object(main, 'run_ffmpeg_command', return_value={'ok': False}):
            with self.assertRaises(RuntimeError):
                self.assets()
        self.assertEqual(list(self.cache.rglob('manifest.json')), [])

    def test_manifest_and_assets_are_scoped_to_selected_episode(self):
        with patch.object(main, 'is_setup_complete', return_value=True), \
             patch.object(main, 'find_media_path', return_value=str(self.root)), \
             patch.object(main, 'SUBTITLE_CACHE', str(self.cache)), \
             patch.object(main, 'run_hidden_subprocess', side_effect=self.probe), \
             patch.object(main, 'run_ffmpeg_command', side_effect=self.convert):
            client = main.app.test_client()
            manifest = client.get('/subtitle/Example/Episode.mkv?format=manifest')
            self.assertEqual(manifest.status_code, 200)
            self.assertEqual(manifest.headers['Cache-Control'], 'no-store')
            data = manifest.get_json()
            ass = client.get(data['subtitle'])
            self.assertEqual(ass.status_code, 200)
            self.assertIn(b'\\pos(400,80)', ass.data)
            ass.close()
            with client.get(data['fonts'][0]) as font:
                self.assertEqual(font.data, b'font')
            self.assertEqual(client.get('/subtitle/Example/Episode.mkv?format=asset&asset=../../main.py').status_code, 404)
            self.assertEqual(client.get('/subtitle/Example/../outside.mkv?format=manifest').status_code, 404)

    def test_multi_track_enumeration_and_api(self):
        streams = [
            {'index': 2, 'codec_name': 'ass', 'codec_type': 'subtitle', 'tags': {'language': 'ind', 'title': 'Indonesian Dialogue'}},
            {'index': 3, 'codec_name': 'hdmv_pgs_subtitle', 'codec_type': 'subtitle'},
            {'index': 4, 'codec_name': 'ass', 'codec_type': 'subtitle', 'tags': {'language': 'eng', 'title': 'English Signs'}},
        ]
        sidecar = self.root / 'Episode.ind.ass'
        sidecar.write_text(ASS_FIXTURE, encoding='utf-8')

        with patch.object(main, 'run_hidden_subprocess', return_value=SimpleNamespace(returncode=0, stdout=json.dumps({'streams': streams}))):
            info = main.get_available_subtitle_tracks(str(self.video))
            self.assertEqual(len(info['tracks']), 3)  # 1 sidecar + 2 supported streams (pgs excluded)
            self.assertEqual(info['default_track_id'], 'sidecar:Episode.ind.ass')
            self.assertTrue(info['tracks'][0]['is_default'])
            self.assertEqual(info['tracks'][0]['language'], 'id')
            self.assertEqual(info['tracks'][1]['id'], '0:2')
            self.assertEqual(info['tracks'][2]['id'], '0:4')

        # Test API endpoint
        with patch.object(main, 'is_setup_complete', return_value=True), \
             patch.object(main, 'find_media_path', return_value=str(self.root)), \
             patch.object(main, 'run_hidden_subprocess', return_value=SimpleNamespace(returncode=0, stdout=json.dumps({'streams': streams}))):
            client = main.app.test_client()
            resp = client.get('/api/media/Example/Episode.mkv/subtitles')
            self.assertEqual(resp.status_code, 200)
            data = resp.get_json()
            self.assertEqual(data['status'], 'success')
            self.assertEqual(len(data['tracks']), 3)

    def test_multi_track_extraction_cache_isolation(self):
        streams = [
            {'index': 2, 'codec_name': 'ass', 'codec_type': 'subtitle', 'tags': {'language': 'ind'}},
            {'index': 4, 'codec_name': 'ass', 'codec_type': 'subtitle', 'tags': {'language': 'eng'}},
        ]
        with patch.object(main, 'run_hidden_subprocess', return_value=SimpleNamespace(returncode=0, stdout=json.dumps({'streams': streams}))), \
             patch.object(main, 'run_ffmpeg_command', side_effect=self.convert):
            folder_track2, manifest2 = main.get_ass_subtitle_assets(str(self.video), str(self.cache), track_id='0:2')
            folder_track4, manifest4 = main.get_ass_subtitle_assets(str(self.video), str(self.cache), track_id='0:4')
            self.assertNotEqual(folder_track2, folder_track4)
            self.assertTrue(os.path.isfile(os.path.join(folder_track2, 'manifest.json')))
            self.assertTrue(os.path.isfile(os.path.join(folder_track4, 'manifest.json')))

    def test_invalid_track_id_is_rejected(self):
        with patch.object(main, 'is_setup_complete', return_value=True), \
             patch.object(main, 'find_media_path', return_value=str(self.root)):
            client = main.app.test_client()
            resp = client.get('/subtitle/Example/Episode.mkv?track=../../etc/passwd')
            self.assertEqual(resp.status_code, 400)

    def test_failed_font_extraction_does_not_publish_partial_manifest(self):
        def partial_fail(args, **kwargs):
            if '-dump_attachment:3' in args:
                Path(args[args.index('-dump_attachment:3') + 1]).write_bytes(b'partial')
                return {'ok': False, 'status': 'error', 'message': 'font dump failed'}
            Path(args[-1]).write_text(ASS_FIXTURE, encoding='utf-8')
            return {'ok': True}

        with patch.object(main, 'run_hidden_subprocess', side_effect=self.probe), \
             patch.object(main, 'run_ffmpeg_command', side_effect=partial_fail):
            with self.assertRaises(RuntimeError):
                self.assets()
        self.assertEqual(list(self.cache.rglob('manifest.json')), [])
        self.assertEqual(list(self.cache.rglob('track.ass')), [])
        self.assertEqual(list(self.cache.rglob('font-3.ttf')), [])

    def test_ass_cache_folder_name_is_bounded_for_long_track_id(self):
        long_stream_track = '0:' + ('1' * 220)
        streams = [{'index': int('1' * 220), 'codec_name': 'ass', 'codec_type': 'subtitle'}]
        with patch.object(main, 'run_hidden_subprocess', return_value=SimpleNamespace(returncode=0, stdout=json.dumps({'streams': streams}))), \
             patch.object(main, 'run_ffmpeg_command', side_effect=self.convert):
            folder, manifest = main.get_ass_subtitle_assets(str(self.video), str(self.cache), track_id=long_stream_track)
        self.assertLess(len(os.path.basename(folder).encode('utf-8')), 200)
        self.assertEqual(manifest['renderer'], 'ass')

    def test_global_font_pool_deduplicates_fonts_across_episodes_and_cleans_orphans(self):
        ep1 = self.root / 'Ep1.mkv'
        ep2 = self.root / 'Ep2.mkv'
        ep1.write_bytes(b'ep1-video')
        ep2.write_bytes(b'ep2-video')

        sub_cache = self.cache / 'subtitles'
        ep1_cache = sub_cache / 'AnimeA'
        ep2_cache = sub_cache / 'AnimeB'

        from anibase import constants as _constants, scanner as _scanner

        with patch.object(_constants, 'CACHE_DIR', str(self.cache)), \
             patch.object(_constants, 'SUBTITLE_CACHE', str(sub_cache)), \
             patch.object(_scanner, 'get_active_cache_dir', return_value=str(self.cache)), \
             patch.object(main, 'SUBTITLE_CACHE', str(sub_cache)), \
             patch.object(main, 'is_setup_complete', return_value=True), \
             patch.object(main, 'find_media_path', return_value=str(self.root)), \
             patch.object(main, 'run_hidden_subprocess', side_effect=self.probe), \
             patch.object(main, 'run_ffmpeg_command', side_effect=self.convert):
            folder1, manifest1 = main.get_ass_subtitle_assets(str(ep1), str(ep1_cache))
            folder2, manifest2 = main.get_ass_subtitle_assets(str(ep2), str(ep2_cache))

            pool_dir = sub_cache / '_fonts'
            pooled_files = list(pool_dir.iterdir())
            self.assertEqual(len(pooled_files), 1)
            self.assertEqual(manifest1['font_map'], manifest2['font_map'])
            self.assertFalse((Path(folder1) / 'font-3.ttf').exists())
            self.assertFalse((Path(folder2) / 'font-3.ttf').exists())

            client = main.app.test_client()
            m_resp = client.get('/subtitle/Example/Ep1.mkv?format=manifest')
            self.assertEqual(m_resp.status_code, 200)
            font_url = m_resp.get_json()['fonts'][0]
            with client.get(font_url) as font_resp:
                self.assertEqual(font_resp.status_code, 200)
                self.assertEqual(font_resp.data, b'font')
                self.assertIn('immutable', font_resp.headers.get('Cache-Control', ''))

            # Orphan font cleanup preserves referenced font and removes unreferenced ones
            orphan_font = pool_dir / ('0' * 64 + '.ttf')
            orphan_font.write_bytes(b'unused')
            _scanner.cleanup_orphan_subtitle_fonts()
            self.assertFalse(orphan_font.exists())
            self.assertTrue(pooled_files[0].exists())

            # Removing both episode manifests allows cleanup to remove the pooled font
            import shutil
            shutil.rmtree(sub_cache / 'Example', ignore_errors=True)
            shutil.rmtree(ep1_cache, ignore_errors=True)
            shutil.rmtree(ep2_cache, ignore_errors=True)
            _scanner.cleanup_orphan_subtitle_fonts()
            self.assertFalse(pooled_files[0].exists())

    def test_enforce_subtitle_cache_quota_evicts_oldest_and_prunes_orphan_fonts(self):
        import anibase.subtitles as _subtitles

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pool = root / '_fonts'
            pool.mkdir()
            shared_font = pool / ('a' * 64 + '.ttf')
            orphan_font = pool / ('b' * 64 + '.ttf')
            shared_font.write_bytes(b'x' * 100)
            orphan_font.write_bytes(b'y' * 200)

            old_ep = root / 'ep_old'
            old_ep.mkdir()
            (old_ep / 'sub.ass').write_bytes(b'1' * 400)
            (old_ep / 'manifest.json').write_text(
                json.dumps({'font_map': {'f1.ttf': shared_font.name, 'f2.ttf': orphan_font.name}}),
                encoding='utf-8',
            )

            new_ep = root / 'ep_new'
            new_ep.mkdir()
            (new_ep / 'sub.ass').write_bytes(b'2' * 400)
            (new_ep / 'manifest.json').write_text(
                json.dumps({'font_map': {'f1.ttf': shared_font.name}}),
                encoding='utf-8',
            )

            # Make old_ep explicitly older than new_ep
            os.utime(old_ep / 'sub.ass', (1000, 1000))
            os.utime(old_ep / 'manifest.json', (1000, 1000))
            os.utime(old_ep, (1000, 1000))
            os.utime(new_ep / 'sub.ass', (2000, 2000))
            os.utime(new_ep / 'manifest.json', (2000, 2000))
            os.utime(new_ep, (2000, 2000))

            # Total size is ~1100+ bytes; cap at 800 bytes and protect new_ep
            res = _subtitles.enforce_subtitle_cache_quota(
                cache_root=str(root),
                max_bytes=800,
                protect_paths=[str(new_ep)],
            )
            self.assertEqual(res['evicted_entries'], 1)
            self.assertEqual(res['orphan_fonts_removed'], 1)
            self.assertFalse(old_ep.exists())
            self.assertTrue(new_ep.exists())
            self.assertTrue(shared_font.exists())
            self.assertFalse(orphan_font.exists())

    def test_enforce_subtitle_cache_quota_noop_when_under_budget(self):
        import anibase.subtitles as _subtitles

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vtt = root / 'ep1.vtt'
            vtt.write_bytes(b'WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHi\n')
            res = _subtitles.enforce_subtitle_cache_quota(cache_root=str(root), max_bytes=1024 * 1024)
            self.assertEqual(res['evicted_entries'], 0)
            self.assertTrue(vtt.exists())


if __name__ == '__main__':
    unittest.main()
