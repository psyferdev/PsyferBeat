# PsyferBeat

A project by [Christina Grey](https://github.com/psyferdev).

A lavender-and-mint beat workstation for your terminal. Swap instruments on any of eight tracks, play and record a loop from the computer keyboard, arrange four pattern banks into a song, or export stereo WAVs and individual tracks for your DAW.

![PsyferBeat terminal showing its step grid and tracks](docs/terminal.png)

## Quickstart

Use Python 3.10 or newer on macOS or Linux in a UTF-8 terminal, at least 62 columns × 21 rows.

```bash
git clone https://github.com/psyferdev/PsyferBeat.git
cd PsyferBeat
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python tui.py
```

Press **P** to play the loaded beat. Start from silence with `python tui.py --blank`. For live playback on Linux, you may need PortAudio (for example, `sudo apt install libportaudio2` on Debian/Ubuntu). Offline export does not need PortAudio or speakers.

## Play it

- **I** opens the instrument bank. Use **↑/↓** to browse 20 built-in drums, basses, keys, leads, and pads. **Space** auditions; **Enter** assigns the sound to the selected track across all four banks. Load an optional sample kit with `--kit` to add its sounds to the browser.
- **N** opens the note keyboard on the selected step. Pick a note with the pictured keys or the arrows; **[ / ]** changes octave. **Space** auditions, and **Enter** places the note and turns the step on.
- **Backtick** (or **F2**) starts or arms live overdub. Play the pictured note keys while the loop runs; **↑/↓** changes tracks and **[ / ]** changes octave. Notes snap to the nearest swung sixteenth and replace a note already on that step. **Esc** ends the take without stopping playback. Press **S** to save. This records keyboard performances, not a microphone or external input.

| Keys | Action |
| --- | --- |
| Arrows or H/J/K/L, Space | Move and toggle steps in the grid |
| 1–4, C / Y | Select, copy, or paste a bank |
| V / B | Change step velocity or sound variant |
| G / F / M / U | Track gain, stereo pan, mute, solo |
| T / W | Set tempo or swing |
| X / O | Switch song mode / edit a chain, e.g. `AABCA` |
| S / R | Save / reload the project |
| E | Export the active pattern or arrangement as a stereo WAV |
| ? / Q | Help / quit |

You hear a preview while you play in overdub mode. Pattern and mixer changes are queued at a loop boundary after the new audio renders. In song mode, recording into a repeated bank updates every occurrence of that bank. Changing tempo, swing, or the arrangement stops playback so you can restart with the new timing.

## Render and export

Defaults: stereo, 24-bit PCM, 48 kHz. A normal export wraps sound tails into the first beat so the file loops. Use **`--tail`** for an ending with the release preserved.

```bash
python tui.py --export demo.wav
python tui.py --bank B --repeat 4 --export bank-b.wav
python tui.py --project psyferbeat.json --export mix.wav --stems tracks --rate 96000 --tail
python tui.py --project psyferbeat.json --export mix-normalized.wav --normalize
```

**`--stems`** writes eight time-aligned, panned track files at their mixer levels, before the master soft clip or normalization. The render honors mute and solo, so an excluded track exports silence. **`--normalize`** targets −1 dBFS on the master only. Use **`--mono --bits 16 --rate 44100`** for the old export format.

Set **`--project`** to open a saved project; the editor saves back to that path. Without it, the save path is `psyferbeat.json`. Older project files and 16-step legacy patterns still open. Copy a legacy file first to preserve the old format.

## Make something new

The [developer kit](devkit/README.md) includes a runnable sample-pack generator, a starter song, and instructions for adding your own sounds.

```bash
python -m unittest discover -s tests -v
```
