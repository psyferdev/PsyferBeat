"""Generate a sample kit and starter project. Run from the repo root."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sequencer import Project, export_wav
from synth import RATE


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    files = [output / name for name in ("rim-01.wav", "rim-02.wav", "kit.json", "starter.json")]
    if any(path.exists() for path in files):
        raise FileExistsError("Use a new output directory to avoid overwriting an existing kit.")
    t = np.arange(round(RATE * 0.19)) / RATE
    for slot, path in enumerate(files[:2]):
        freq = 410 + 55 * slot
        sample = (0.65 * np.sin(2 * np.pi * freq * t) + 0.28 * np.sin(2 * np.pi * freq * 2.51 * t))
        sample *= np.exp(-t * (32 + 8 * slot)) * np.minimum(t * 1200, 1)
        export_wav(path, sample)
    kit = {"version": 1, "name": "Afterhours", "drums": {"perc": [p.name for p in files[:2]]}}
    files[2].write_text(json.dumps(kit, indent=2) + "\n", encoding="utf-8")
    project = Project.demo()
    project.song = "AABC"
    for bank in "ABC":
        project.banks[bank][3][15].on = True
        project.banks[bank][3][15].tone = 1
    project.save(files[3])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("afterhours"))
    args = parser.parse_args()
    try:
        build(args.out)
    except OSError as exc:
        parser.exit(1, f"afterhours: {exc}\n")
    print(f"Wrote kit.json and starter.json under {args.out}")
