import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

from audio import Player
from devkit.afterhours import build
from kit import load_kit
from sequencer import Project, export_wav, grid_frames, render
from synth import RATE, midi_to_hz
from tui import Studio

ROOT = Path(__file__).resolve().parents[1]


class StudioTests(unittest.TestCase):
    def test_swing_preserves_bar_and_delays_offbeat(self):
        base, swing = grid_frames(120, 50), grid_frames(120, 62)
        self.assertEqual(base[-1], 2 * RATE)
        self.assertEqual(base[::2], swing[::2])
        self.assertGreater(swing[1], base[1])

    def test_midi_and_demo_are_audible_and_deterministic(self):
        self.assertEqual(midi_to_hz(69), 440)
        proj = Project.demo()
        a, b = render(proj, "AB"), render(proj, "AB")
        self.assertEqual(a.size, grid_frames(proj.bpm, proj.swing)[-1] * 2)
        self.assertTrue(np.isfinite(a).all())
        self.assertGreater(float(np.max(np.abs(a))), 0.2)
        np.testing.assert_array_equal(a, b)

    def test_mixer_and_variants(self):
        proj = Project(song="A")
        for row in (0, 3):
            proj.banks["A"][row][0].on = True
        a = render(proj, "A")
        proj.banks["A"][3][0].tone = 4
        self.assertFalse(np.array_equal(a, render(proj, "A")))
        proj.mixer[3].solo = True
        b = render(proj, "A")
        proj.mixer[0].muted = True
        np.testing.assert_array_equal(b, render(proj, "A"))
        proj.mixer[3].muted = True
        self.assertFalse(np.any(render(proj, "A")))

    def test_project_round_trip_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "song.json"
            proj = Project.demo()
            proj.save(path)
            self.assertEqual(proj, Project.load(path))
            bad = json.loads(path.read_text())
            bad["song"] = "Z"
            path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                Project.load(path)

    def test_legacy_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.json"
            step = {"on": 1, "note": 60, "velocity": 0.5, "variation": 2}
            path.write_text(json.dumps({"steps": 16, "tempo": 120, "pattern": [[step] * 16] * 8}))
            proj = Project.load(path)
            self.assertEqual(proj.song, "A")
            self.assertEqual(proj.banks["A"][0][0].tone, 2)

    def test_studio_keys_copy_mute_save_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "set.json"
            studio = Studio(Project.demo(), path)
            for key in ("c", "4", "y", "m", "s", "e", "e"):
                self.assertTrue(studio.input(key))
            self.assertEqual(Project.load(path).banks["A"], studio.project.banks["D"])
            self.assertTrue(studio.project.mixer[0].muted)
            self.assertTrue(path.with_stem("set-2").with_suffix(".wav").exists())
            self.assertFalse(studio.input("q"))

    def test_arrangement_and_edit_validation(self):
        studio = Studio(Project.demo(), Path("unused.json"))
        studio.input("o")
        studio.draft = "zz"
        with self.assertRaises(ValueError):
            studio.input("\n")
        self.assertEqual(studio.project.song, "AABA")
        studio.input("o")
        studio.draft = "d abc"
        studio.input("\n")
        self.assertEqual(studio.project.song, "DABC")

    def test_devkit_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(root)
            name, kit = load_kit(root / "kit.json")
            proj = Project.load(root / "starter.json")
            self.assertEqual(name, "Afterhours")
            self.assertEqual(len(kit), 2)
            self.assertFalse(np.array_equal(render(proj, "A"), render(proj, "A", kit=kit)))
            out = root / "loop.wav"
            run = subprocess.run([sys.executable, str(ROOT / "tui.py"), "--project", str(root / "starter.json"),
                                  "--kit", str(root / "kit.json"), "--bank", "B", "--repeat", "2",
                                  "--mono", "--rate", "44100", "--bits", "16",
                                  "--export", str(out)], check=True, capture_output=True, text=True)
            self.assertIn("2 bars", run.stdout)
            with wave.open(str(out), "rb") as f:
                self.assertEqual((f.getnchannels(), f.getsampwidth(), f.getframerate()), (1, 2, RATE))
                self.assertEqual(f.getnframes(), 2 * grid_frames(proj.bpm, proj.swing)[-1])

    def test_kit_rejects_escape_and_bad_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "kit.json"
            manifest.write_text(json.dumps({"version": 1, "name": "unsafe", "drums": {"kick": ["../kick.wav"]}}))
            with self.assertRaises(ValueError):
                load_kit(manifest)
            export_wav(root / "kick.wav", np.zeros(8), rate=8000)
            manifest.write_text(json.dumps({"version": 1, "name": "bad", "drums": {"kick": ["kick.wav"]}}))
            with self.assertRaises(ValueError):
                load_kit(manifest)

    def test_playback_ring_and_edit_swap(self):
        p = Player()
        p.samples = np.array([0.1, 0.2])
        p.replace_next_loop(np.array([0.3, 0.4]))
        frames = np.zeros((5, 1))
        p._callback(frames, 5, None, None)
        np.testing.assert_allclose(frames[:, 0], [0.1, 0.2, 0.3, 0.4, 0.3])


if __name__ == "__main__":
    unittest.main()
