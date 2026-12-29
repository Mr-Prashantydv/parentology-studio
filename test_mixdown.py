from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from media import FF, PROBE
import mixdown as mix


def project():
    return dict(editStyle='signature', sound='soft', turns=[
        dict(file='one.mp4', duration=7.56, speed=1, cuts=[dict(at=2)], graphics=[dict(at=.1, kind='kite')]),
        dict(file='two.mp4', duration=56.2, speed=1.3, cuts=[], graphics=[dict(at=1, kind='clock')]),
    ])


class TimingTests(TestCase):
    def test_frame_rounding(self):
        self.assertEqual([(a, b) for _, a, b in mix._layout(project())], [(0, 227), (227, 1524)])

    def test_cue_levels_and_preview_offsets(self):
        p = project()
        layout = list(mix._layout(p))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fx.raw'
            p['sound'] = 'none'
            self.assertFalse(mix._effects(p, layout, path, 0, 150))
            self.assertFalse(path.exists())
            p['sound'] = 'soft'
            mix._effects(p, layout, path, 0, 1524)
            whole = path.read_bytes()
            mix._effects(p, layout, path, 150, 300)
            preview = path.read_bytes()
            self.assertTrue(preview)
            self.assertEqual(whole[150*mix.SPF*4:], preview)
            p['sound'] = 'bold'
            mix._effects(p, layout, path, 150, 300)
            bold = path.read_bytes()
            self.assertEqual(len(bold), len(preview))
            self.assertNotEqual(bold, preview)
            self.assertFalse(mix._effects(p, layout, path, 400, 550))

    def test_legacy_is_untouched(self):
        with patch.object(mix, '_run') as run:
            mix.finish({}, Path('unused.mp4'), 0, 150)
            run.assert_not_called()


@skipUnless(FF.is_file() and PROBE.is_file(), 'Requires the local FFmpeg binaries')
class LocalMixTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(mix, 'MEDIA', self.root))
        self.out = self.root / 'cut.mp4'
        self.p = project()
        self.p['turns'][0]['duration'] = 3.1
        self.p['turns'][1]['duration'] = 6.5
        self.make(self.out, 5)

    def make(self, path, duration, sound=None):
        inputs = ['-f', 'lavfi', '-i', 'color=s=72x128:r=30']
        if sound:
            inputs += ['-f', 'lavfi', '-i', sound, '-c:a', 'aac']
        mix._run([*inputs, '-t', str(duration), '-c:v', 'libx264', '-preset', 'ultrafast', path])

    def test_silent_or_missing_dialogue_fails_before_effects(self):
        original = self.out.read_bytes()
        for source, error in [(None, 'Missing presenter'), ('video', 'no audio'), ('mute', 'silent')]:
            if source:
                self.make(self.root/'one.mp4', 3.1, 'anullsrc=r=48000' if source == 'mute' else None)
            with patch.object(mix, '_effects') as fx, self.assertRaisesRegex(ValueError, error):
                mix.finish(self.p, self.out, 0, 150)
            fx.assert_not_called()
            self.assertEqual(self.out.read_bytes(), original)
            self.assertFalse(any(p.is_dir() for p in self.root.iterdir()))

    def test_to_frame_preview_both_sources(self):
        self.make(self.root/'one.mp4', 3.1, 'anoisesrc=c=pink:a=.08:r=48000:seed=4')
        self.make(self.root/'two.mp4', 6.5, 'anoisesrc=c=pink:a=.33:r=48000:seed=2')
        mix.finish(self.p, self.out, 45, 150)
        info = mix.probe(self.out)
        audio = next(s for s in info['streams'] if s['codec_type'] == 'audio')
        self.assertEqual((audio['codec_name'], int(audio['sample_rate']), audio['channels']), ('aac', 48000, 2))
        self.assertAlmostEqual(float(audio['duration']), 5, places=2)
        for start in (0, 2):
            level, peak = mix._measure(['-ss', str(start), '-t', '1.5', '-i', self.out])
            self.assertAlmostEqual(level, -16, delta=1.5)
            self.assertLessEqual(peak, -1.5)
