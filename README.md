# PsyferBeat

A terminal beat workstation: eight tracks, four pattern banks, and a lavender-and-mint step grid. Make a loop, chain it into a song, or export a WAV without leaving the terminal. The built-in demo and synth/drum sounds work without a sample download.

![PsyferBeat terminal showing the four pattern banks and eight color-coded tracks](docs/terminal.png)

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

Press **P** to play the loaded beat, **Space** to toggle a step, and **?** for the field guide. Want a blank slate? Run `python tui.py --blank`.

If live audio is unavailable on Linux, install PortAudio (for example, `sudo apt install libportaudio2` on Debian/Ubuntu) and check your audio output. Offline export does not need PortAudio or speakers.

## From loop to song

| Keys | Action |
| --- | --- |
| Arrows or H/J/K/L, Space | Move and toggle steps |
| 1–4, C / Y | Select, copy, or paste a bank |
| N / V / B | Edit step note, velocity, or sound variant |
| G / M / U | Set track gain, mute, or solo |
| T / W | Set tempo or swing |
| X / O | Switch song mode / edit the chain, e.g. `AABCA` |
| S / R | Save / reload the project |
| E | Export the active pattern or arrangement |
| ? / Q | Help / quit |

Mixer and step edits made during playback take effect on the next loop. Changing the tempo, swing, or arrangement stops playback so you can restart with the updated timing.

## Headless tools

```bash
python tui.py --export demo.wav
python tui.py --bank B --repeat 4 --export bank-b.wav
python tui.py --project psyferbeat.json --export track.wav
```

Pass `--project` to reopen a project; the editor saves back to that file. Without it, the default save path is `psyferbeat.json`. You can also import an old 16-step `pattern.json` with `--project`; copy it first if you want to preserve the legacy format.

## Make something new

The [developer kit](devkit/README.md) includes a runnable sample-pack generator, a starter song, the kit format, and a map of where to add instruments or controls.

```bash
python -m unittest discover -s tests -v
```
