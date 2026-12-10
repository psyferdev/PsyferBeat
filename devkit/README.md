# PsyferBeat developer kit

Start here if you want to make your own sounds, generate patterns in code, or contribute to the instrument.

## Make a kit in two minutes

From the repo root, with the [project dependencies](../README.md#quickstart) installed:

```bash
python devkit/afterhours.py --out afterhours
python tui.py --kit afterhours/kit.json --project afterhours/starter.json
```

Press **P**. The Perc track now uses the two generated rim sounds. No audio device? Render the same project:

```bash
python tui.py --kit afterhours/kit.json --project afterhours/starter.json --export afterhours.wav
```

## Add your own sounds

A kit is a folder with a JSON manifest and WAV files. It never runs code. Start with:

```json
{
  "version": 1,
  "name": "My Kit",
  "drums": {
    "kick": ["sounds/kick.wav"],
    "perc": ["sounds/rim-soft.wav", "sounds/rim-hard.wav"]
  }
}
```

- The keys are `kick`, `snare`, `hat`, and `perc`. Include up to five variants per track. In the editor, **B** chooses variant 1–5 in the order listed.
- WAV files must be mono, 16-bit PCM, 44.1 kHz, and no longer than two seconds. Paths are relative to and must stay inside the kit folder.
- Missing tracks or variants use the built-in sounds. Available kit tracks also appear in the **I** sound browser and can be assigned to any track. Pass `--kit` when you open or export a project that uses the pack; the project file does not bundle external audio.
- Use sounds you created or have permission to redistribute. Keep a credit/license file with shared sample packs.

## Generate a loop in Python

Put a script in the repo root. Banks map A–D to eight rows of 16 `Step` objects. Rows follow `sequencer.TRACKS`; indices start at zero. Notes are MIDI 0–127, velocity/gain are 0–1, and tones are 0–4 in Python.

```python
from sequencer import Project, render, export_wav
from kit import load_kit

project = Project.demo()
project.bpm = 118
project.banks["A"][0][12].on = True
project.banks["A"][0][12].velocity = 0.68
project.song = "AABC"
project.mixer[4].instrument = "bass.fm"
project.mixer[4].pan = -0.2
_, palette = load_kit("afterhours/kit.json")
project.save("my-loop.json")
export_wav("my-loop.wav", render(project, project.song, 48000, palette, stereo=True), 48000, 24)
```

Want to avoid modifying the example? Start with `Project(song="A")` for silent banks. Use `Project.load(...)` to open a saved project. Only the manifest and project formats are versioned for now; treat the Python interfaces as early-stage.

## Extend the app

| Add… | Start here |
| --- | --- |
| A new built-in drum or variant | `drumkit.py`: `drum_voice` returns a mono float array |
| A new preset or synth timbre | `instruments.py`: add a stable ID to `INSTRUMENTS` and implement its voice in `generated_drum` or `tonal` |
| Keyboard mapping or loop quantization | `performance.py`: `key_note`, `nearest_slot`, `overdub` |
| Timing, mixer, or song features | `sequencer.py`: `grid_frames`, `Project`, and `render` |
| A key binding or screen | `tui.py`: update both `Studio.input` and the field guide |
| Another audio backend | `audio.py`: keep offline rendering independent of playback |

Run `python -m unittest discover -s tests -v` before sharing changes. Add a test for the behavior you changed; use headless export to test sound generation without speakers.
