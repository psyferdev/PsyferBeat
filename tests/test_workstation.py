from dataclasses import asdict, replace
import curses
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import numpy as np

from audio import Player
from instruments import available, label, voice
from performance import key_note, nearest_slot, overdub, pitch_name
from sequencer import Project, export_wav, grid_frames, render
from tui import Studio

ROOT = Path(__file__).resolve().parents[1]


class WorkstationTests(unittest.TestCase):
    def test_twenty_different_builtin_voices(self):
        entries = available()
        self.assertEqual(len(entries), 20)
        self.assertEqual(len({i.id for i in entries}), 20)
        p = Project()
        for inst in entries:
            with self.subTest(inst=inst.id):
                track = replace(p.mixer[0], instrument=inst.id)
                audio = voice(track, 0, 60, 0, 4400)
                self.assertTrue(np.isfinite(audio).all())
                self.assertGreater(float(np.max(np.abs(audio))), .05)
        self.assertFalse(np.array_equal(voice(replace(p.mixer[0], instrument="bass"), 0, 60, 0, 4400),
                                        voice(replace(p.mixer[0], instrument="keys"), 0, 60, 0, 4400)))

    def test_kit_visible_in_bank_and_resamples(self):
        kit = {(0, 0): np.ones(441, dtype=np.float32) * .5}
        preset = available(kit)[-1]
        p = Project()
        p.mixer[7].instrument = preset.id
        self.assertEqual(label(p.mixer[7], 7, kit), "Kit Kick")
        self.assertEqual(len(voice(p.mixer[7], 7, 60, 0, 4000, 48000, kit)), 480)

    def test_saved_tracks_and_v1_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.json"
            p = Project.demo()
            old = {"version": 1, **asdict(p)}
            for track in old["mixer"]:
                del track["instrument"], track["pan"]
            path.write_text(json.dumps(old))
            self.assertEqual(Project.load(path), p)
            p.mixer[1].instrument = "pad.air"
            p.mixer[1].pan = -.75
            p.save(path)
            self.assertEqual(Project.load(path), p)

    def test_note_keys_and_entry(self):
        self.assertEqual([key_note(k, 4) for k in "awsek"], [60, 61, 62, 63, 72])
        self.assertEqual(pitch_name(61), "C#4")
        self.assertIsNone(key_note(";", 9))
        studio = Studio(Project(), Path("unused.json"))
        studio.input("n")
        with patch.object(studio, "audition") as audition:
            studio.input("w")
            audition.assert_called_once()
        studio.input("\n")
        self.assertTrue(studio.project.banks["A"][0][0].on)
        self.assertEqual(studio.project.banks["A"][0][0].note, 37)

    def test_instrument_assignment_from_browser(self):
        studio = Studio(Project(), Path("unused.json"))
        studio.input("i")
        studio.input(curses.KEY_DOWN)
        studio.input("\r")
        self.assertEqual(studio.project.mixer[0].instrument, "kick.click")
        self.assertIsNone(studio.panel)

    def test_quantization_across_swing_and_loop_boundary(self):
        grid = grid_frames(115, 64)
        pulse = nearest_slot("AB", grid, grid[1] - 13)
        self.assertEqual((pulse.bank, pulse.step), ("A", 1))
        end = nearest_slot("AB", grid, grid[-1] - 1)
        self.assertEqual((end.bank, end.step), ("B", 0))
        wrap = nearest_slot("AB", grid, 2 * grid[-1] - 1)
        self.assertEqual((wrap.bank, wrap.step), ("A", 0))
        p = Project()
        overdub(p, "AB", grid, grid[-1] - 4, 6, 68)
        self.assertTrue(p.banks["B"][6][0].on)
        self.assertEqual(p.banks["B"][6][0].note, 68)

    def test_live_overdub_edits_and_leaves_transport_running(self):
        studio = Studio(Project(), Path("unused.json"))
        grid = grid_frames(studio.project.bpm, studio.project.swing)
        studio.play = SimpleNamespace(stream=object(), position=lambda: grid[3],
                                      preview=lambda _: None, replace_next_loop=lambda _: None)
        studio.sequence, studio.offsets = "AB", grid
        studio.input(chr(96))
        self.assertEqual(studio.panel, "record")
        studio.input(curses.KEY_DOWN)
        studio.input("]")
        studio.input("g")
        studio.input("\x1b")
        self.assertEqual(studio.project.banks["A"][1][3].note, 55)
        self.assertTrue(studio.project.banks["A"][1][3].on)
        self.assertIsNotNone(studio.play.stream)
        self.assertIsNone(studio.panel)

    def test_stereo_mix_boundary_and_tail(self):
        p = Project()
        p.mixer[0].pan = -1
        p.banks["A"][0][15].on = True
        out = render(p, "A", stereo=True)
        tail = render(p, "A", stereo=True, tail=True, normalize=True)
        self.assertTrue(np.all(out[:, 1] == 0))
        self.assertGreater(np.max(np.abs(out[:2000, 0])), 0)
        self.assertTrue(np.all(tail[:2000, 0] == 0))
        self.assertEqual(len(tail) - len(out), 88200)
        self.assertAlmostEqual(float(np.max(np.abs(tail))), 10 ** (-1 / 20), places=5)

    def test_stems_have_pre_master_channel_balance(self):
        p = Project.demo()
        p.mixer[1].pan = 1
        dry = render(p, "A", stereo=True, master=False)
        summed = sum(render(p, "A", stereo=True, master=False, only=row) for row in range(8))
        np.testing.assert_allclose(dry, summed, atol=1e-6)

    def test_signed_24_bit_pcm_and_cli_aligned_stems(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / "numbers.wav"
            export_wav(example, np.array([[1., -1.], [.5, 0.]], dtype=np.float32), 96000, 24)
            with wave.open(str(example), "rb") as handle:
                self.assertEqual((handle.getnchannels(), handle.getsampwidth(), handle.getframerate()), (2, 3, 96000))
                raw = handle.readframes(2)
                self.assertEqual(int.from_bytes(raw[:3], "little", signed=True), 8388607)
                self.assertEqual(int.from_bytes(raw[3:6], "little", signed=True), -8388607)
                self.assertEqual(int.from_bytes(raw[6:9], "little", signed=True), 4194304)
            mix = root / "test.wav"
            stems = root / "stems"
            cmd = [sys.executable, str(ROOT / "tui.py"), "--export", str(mix), "--stems", str(stems),
                   "--bank", "A", "--tail", "--rate", "96000"]
            subprocess.run(cmd, check=True, capture_output=True)
            tracks = list(stems.glob("*.wav"))
            self.assertEqual(len(tracks), 8)
            shapes = set()
            for wav in [mix, *tracks]:
                with wave.open(str(wav), "rb") as f:
                    shapes.add((f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()))
            self.assertEqual(shapes, {(2, 3, 96000, grid_frames(108, 56, 96000)[-1] + 192000)})
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_stereo_callback_mixes_audition_and_swaps_loop(self):
        player = Player()
        player.samples = np.array([[.1, .2], [.3, .4]], dtype=np.float32)
        player.stream = object()
        player.preview(np.array([[.2, 0]], dtype=np.float32))
        player.replace_next_loop(np.array([[.8, .9], [.7, .6]], dtype=np.float32))
        out = np.zeros((3, 2), np.float32)
        player._callback(out, 3, None, None)
        np.testing.assert_allclose(out, [[.3, .2], [.3, .4], [.8, .9]])


if __name__ == "__main__":
    unittest.main()
