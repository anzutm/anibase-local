import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

import main


class SubtitleImprovementsTests(unittest.TestCase):
    def test_selection_skips_bitmap_and_signs_for_indonesian_dialogue(self):
        streams = [
            {'index': 2, 'codec_name': 'hdmv_pgs_subtitle'},
            {'index': 3, 'codec_name': 'ass', 'tags': {'language': 'ind', 'title': 'Signs & Songs'}, 'disposition': {'default': 1}},
            {'index': 4, 'codec_name': 'subrip', 'tags': {'language': 'eng'}},
            {'index': 5, 'codec_name': 'ass', 'tags': {'language': 'ind', 'title': 'Full dialogue'}},
        ]
        with patch.object(main, 'run_hidden_subprocess', return_value=SimpleNamespace(stdout=json.dumps({'streams': streams}))):
            self.assertEqual(main.select_subtitle_stream('video.mkv'), '0:5')

    def test_sidecar_matching_and_cache_refresh(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder, 'Episode 01.mkv')
            video.write_bytes(b'video')
            Path(folder, 'Episode 010.ass').write_text('unrelated')
            self.assertIsNone(main.find_external_subtitle(str(video)))
            sidecar = Path(folder, 'Episode 01.ind.ass')
            sidecar.write_text('subtitle')
            Path(folder, 'Episode 01.eng.srt').write_text('English')
            self.assertEqual(main.find_external_subtitle(str(video)), str(sidecar))
            cache = Path(folder, 'cache.vtt')
            cache.write_text('WEBVTT\n')
            self.assertTrue(main.subtitle_cache_is_current(str(video), str(cache)))
            newer = cache.stat().st_mtime_ns + 1000000000
            os.utime(sidecar, ns=(newer, newer))
            self.assertFalse(main.subtitle_cache_is_current(str(video), str(cache)))

    def test_invalid_duplicate_and_styled_dialogue(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'sub.vtt')
            path.write_text(
                '\ufeffWEBVTT\n\n'
                '00:00:04.000 --> 00:00:03.000\nInvalid\n\n'
                '00:00:01.000 --> 00:00:03.000\n{\\an8}<i>Hello</i>\\NVisit example.com today.\n\n'
                '00:00:01.000 --> 00:00:03.000\n{\\an8}<i>Hello</i>\\NVisit example.com today.\n\n'
                '00:00:07.000 -->\nBroken timing\n', encoding='utf-8')
            main.clean_generated_subtitle_vtt(str(path))
            result = path.read_text(encoding='utf-8')
            self.assertEqual(result.count('<i>Hello</i>'), 1)
            self.assertIn('<i>Hello</i>\nVisit example.com today.', result)
            self.assertNotIn('Invalid', result)
            self.assertNotIn('Broken timing', result)

    def test_sidecar_is_converted_without_probing_video(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder, 'Episode.mkv')
            video.write_bytes(b'video')
            sidecar = Path(folder, 'Episode.srt')
            sidecar.write_text('1\n00:00:01,000 --> 00:00:02,000\nHello\n')
            def convert(args, **kwargs):
                self.assertEqual(args[args.index('-i') + 1], str(sidecar))
                Path(args[-1]).write_text('WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHello\n')
                return {'ok': True}
            with patch.object(main, 'run_ffmpeg_command', side_effect=convert), patch.object(main, 'select_subtitle_stream') as probe:
                result = main.generate_subtitle_vtt_result(str(video), str(Path(folder, 'output.vtt')))
                self.assertTrue(result['ok'])
                probe.assert_not_called()

    def test_subtitle_cache_path_bounds_long_filenames(self):
        p1 = main.get_subtitle_vtt_path('Anime', 'A' * 240 + '1.mkv', track_id='0:12')
        p2 = main.get_subtitle_vtt_path('Anime', 'A' * 240 + '2.mkv', track_id='0:12')
        self.assertLessEqual(len(os.path.basename(p1).encode('utf-8')), 180)
        self.assertTrue(p1.endswith('.clean-v3.vtt'))
        self.assertNotEqual(p1, p2)

    def test_default_sidecar_addition_and_removal_invalidate_vtt_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder, 'Episode.mkv')
            video.write_bytes(b'video')
            vtt = Path(folder, 'out.vtt')

            def convert(args, **kwargs):
                Path(args[-1]).write_text('WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nLine\n')
                return {'ok': True}

            with patch.object(main, 'run_ffmpeg_command', side_effect=convert), \
                 patch.object(main, 'select_subtitle_stream', return_value='0:2'):
                res = main.generate_subtitle_vtt_result(str(video), str(vtt))
                self.assertTrue(res['ok'])
            self.assertTrue(main.subtitle_cache_is_current(str(video), str(vtt)))

            # Adding an older-mtime sidecar must still invalidate default cache
            sidecar = Path(folder, 'Episode.srt')
            sidecar.write_text('1\n00:00:01,000 --> 00:00:02,000\nSidecar\n')
            os.utime(sidecar, (1, 1))
            self.assertFalse(main.subtitle_cache_is_current(str(video), str(vtt)))

            # Regenerate with sidecar, then delete sidecar -> must invalidate
            with patch.object(main, 'run_ffmpeg_command', side_effect=convert):
                res = main.generate_subtitle_vtt_result(str(video), str(vtt))
                self.assertTrue(res['ok'])
            self.assertTrue(main.subtitle_cache_is_current(str(video), str(vtt)))
            sidecar.unlink()
            self.assertFalse(main.subtitle_cache_is_current(str(video), str(vtt)))

    def test_sidecar_track_id_traversal_rejected_in_cache_check(self):
        with tempfile.TemporaryDirectory() as root:
            sub_dir = Path(root, 'Anime')
            sub_dir.mkdir()
            video = sub_dir / 'Episode.mkv'
            video.write_bytes(b'video')
            outside = Path(root, 'outside.srt')
            outside.write_text('outside')
            vtt = sub_dir / 'cache.vtt'
            vtt.write_text('WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nLine\n')
            self.assertFalse(main.subtitle_cache_is_current(str(video), str(vtt), track_id='sidecar:../outside.srt'))

    def test_shutting_down_subtitle_not_cached_as_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder, 'Episode.mkv')
            video.write_bytes(b'video')
            vtt = Path(folder, 'out.vtt')
            with patch.object(main, 'select_subtitle_stream', return_value='0:2'), \
                 patch.object(main, 'run_ffmpeg_command', return_value={'ok': False, 'status': 'shutting_down', 'message': 'Stopping'}):
                res = main.generate_subtitle_vtt_result(str(video), str(vtt))
                self.assertEqual(res['status'], 'shutting_down')
                # Repeating should retry rather than hitting failure cache
            with patch.object(main, 'select_subtitle_stream', return_value='0:2'), \
                 patch.object(main, 'run_ffmpeg_command', return_value={'ok': False, 'status': 'shutting_down', 'message': 'Stopping'}) as ff:
                main.generate_subtitle_vtt_result(str(video), str(vtt))
                self.assertEqual(ff.call_count, 1)
