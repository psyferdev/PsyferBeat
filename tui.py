"""PsyferBeat's curses workstation and command-line tools."""
import argparse
from bisect import bisect_right
from copy import deepcopy
import curses
from pathlib import Path
import sys

from audio import Player
from kit import load_kit
from sequencer import BANKS, MAX_BARS, STEPS, TRACKS, Project, bounded, export_wav, grid_frames, render

PROJECT_FILE = Path("psyferbeat.json")
PALETTE = ((183, curses.COLOR_MAGENTA), (121, curses.COLOR_GREEN),
           (117, curses.COLOR_CYAN), (222, curses.COLOR_YELLOW), (245, curses.COLOR_WHITE))


class Studio:
    def __init__(self, project, path, kit_name="", kit=None):
        self.project, self.path, self.kit_name, self.kit = project, path, kit_name, kit
        self.row = self.col = 0
        self.song_mode = False
        self.bank = "A"
        self.copy = None
        self.play = Player()
        self.sequence = ""
        self.offsets = []
        self.edit = None
        self.draft = ""
        self.replace_draft = False
        self.message = "Ready. Press P to play, or ? for the controls."
        self.help = False
        self.colors = False

    def attr(self, pair):
        return curses.color_pair(pair) if self.colors else 0

    def draw(self, screen):
        h, w = screen.getmaxyx()
        screen.erase()

        def put(y, x, s, attr=0):
            if 0 <= y < h and 0 <= x < w - 1:
                screen.addnstr(y, x, s, w - x - 1, attr)

        accent, mint, cyan, amber, dim = (self.attr(i) for i in range(1, 6))
        bold = curses.A_BOLD
        put(0, 2, "P S Y F E R B E A T", accent | bold)
        put(0, 24, "//  TERMINAL BEAT WORKSTATION", dim)
        put(1, 2, "─" * min(84, max(0, w - 5)), dim)
        if h < 21 or w < 62:
            put(3, 2, "Resize to at least 62 columns × 21 rows (Q quits).", amber)
            screen.refresh()
            return

        if self.help:
            for y, line in enumerate((
                "FIELD GUIDE  /  ? or Esc to return", "",
                "Arrows / h j k l   Move      Space   Toggle step",
                "P   Play/stop                 X       Pattern / song view",
                "1–4 Select bank              O       Edit arrangement (A–D)",
                "T   Tempo                    W       Swing (50–75%)",
                "N   MIDI note                V       Velocity (0–100)",
                "B   Sound variant (1–5)      G       Track gain (0–100)",
                "M   Mute track               U       Solo track",
                "C   Copy bank                Y       Paste bank",
                "S   Save project             R       Reload saved project",
                "E   Export current mode      Q       Quit",
                "", "Mixer settings apply to all banks. Step edits apply next loop.",
            ), 3):
                put(y, 2, line, accent if y == 3 else 0)
            screen.refresh()
            return

        playing = self.play.stream is not None
        head = None
        current_bank = None
        if playing:
            bar_size = self.offsets[-1]
            bar, within = divmod(self.play.position(), bar_size)
            head = bisect_right(self.offsets, within) - 1
            current_bank = self.sequence[min(bar, len(self.sequence) - 1)]
        put(2, 2, "▶ PLAY" if playing else "■ STOP", (mint if playing else dim) | bold)
        put(2, 12, f"{self.project.bpm:>3} BPM  /  {self.project.swing}% SWING", cyan)
        put(2, 37, "SONG" if self.song_mode else "PATTERN", amber | bold)
        if self.kit_name:
            put(2, 47, self.kit_name, accent)
        put(4, 2, "BANK", dim)
        for i, name in enumerate(BANKS):
            put(4, 8 + i * 5, f"[{name}]" if name == self.bank else f" {name} ",
                (accent | bold) if name == self.bank else dim)
        put(4, 30, f"CHAIN {self.project.song}", amber if self.song_mode else dim)
        for c in range(STEPS):
            x = 13 + c * 3
            style = mint | bold if head == c and current_bank == self.bank else dim
            put(6, x, f"{c + 1:02}", style | (bold if c % 4 == 0 else 0))
        rows = self.project.banks[self.bank]
        for r, (name, cells, track) in enumerate(zip(TRACKS, rows, self.project.mixer)):
            y = 7 + r
            marker = "M" if track.muted else "S" if track.solo else " "
            put(y, 2, f"{'›' if r == self.row else ' '} {name:<6} {marker}",
                (accent | bold) if r == self.row else dim)
            for c, cell in enumerate(cells):
                x = 13 + c * 3
                active_head = head == c and current_bank == self.bank
                style = (mint if r < 4 else accent) | bold if cell.on else dim
                if active_head:
                    style |= curses.A_UNDERLINE
                if (r, c) == (self.row, self.col):
                    style |= curses.A_REVERSE | bold
                put(y, x, "██" if cell.on else ("··" if c % 4 else "┊·"), style)
        cell = rows[self.row][self.col]
        tr = self.project.mixer[self.row]
        put(16, 2, f"{TRACKS[self.row].upper()}  /  {self.col + 1:02d}", accent | bold)
        put(16, 18, f"NOTE {cell.note:>3}  VEL {round(cell.velocity * 100):>3}  "
                    f"VAR {cell.tone + 1}  GAIN {round(tr.gain * 100):>3}", cyan)
        if self.edit:
            put(18, 2, f"{self.edit.upper()} > {self.draft}▏  [Enter apply / Esc cancel]", amber | bold)
        else:
            put(18, 2, self.message, amber)
        put(h - 1, 2, "SPACE STEP   P PLAY   1–4 BANK   X SONG   E WAV   ? HELP", dim)
        screen.refresh()

    def refresh_sound(self):
        if self.play.stream is not None:
            self.play.replace_next_loop(render(self.project, self.sequence, kit=self.kit))

    def toggle_play(self):
        if self.play.stream is not None:
            self.play.stop()
            self.message = "Playback stopped."
            return
        self.sequence = self.project.song if self.song_mode else self.bank
        self.offsets = grid_frames(self.project.bpm, self.project.swing)
        self.play.start(render(self.project, self.sequence, kit=self.kit))
        self.message = f"Looping {self.sequence}."

    def prompt(self, label, value):
        self.edit, self.draft = label, str(value)
        self.replace_draft = True

    def commit(self):
        label, draft = self.edit, self.draft.strip()
        self.edit = None
        if label == "arrangement":
            sequence = draft.upper().replace(" ", "")
            if not 1 <= len(sequence) <= MAX_BARS or any(x not in BANKS for x in sequence):
                raise ValueError("Use 1–32 letters, A through D.")
            self.play.stop()
            self.project.song = sequence
        else:
            cell = self.project.banks[self.bank][self.row][self.col]
            value = int(draft)
            if label in ("tempo", "swing"):
                self.play.stop()
                if label == "tempo":
                    self.project.bpm = bounded(value, 50, 220)
                else:
                    self.project.swing = bounded(value, 50, 75)
            elif label == "note":
                cell.note = bounded(value, 0, 127)
            elif label == "velocity":
                cell.velocity = bounded(value, 0, 100) / 100
            elif label == "variation":
                cell.tone = bounded(value, 1, 5) - 1
            elif label == "gain":
                self.project.mixer[self.row].gain = bounded(value, 0, 100) / 100
        self.refresh_sound()
        self.message = f"{label.capitalize()} updated."

    def input(self, key):
        if self.help:
            if key in ("?", "\x1b"):
                self.help = False
            return True
        if self.edit:
            if key in ("\n", "\r", curses.KEY_ENTER):
                self.commit()
            elif key == "\x1b":
                self.edit = None
                self.message = "Edit canceled."
            elif key in ("\b", "\x7f", curses.KEY_BACKSPACE):
                self.draft = self.draft[:-1]
                self.replace_draft = False
            elif isinstance(key, str) and key.isascii() and key.isprintable() and len(self.draft) < 64:
                self.draft = key if self.replace_draft else self.draft + key
                self.replace_draft = False
            return True
        if isinstance(key, str):
            key = key.lower()
        cell = self.project.banks[self.bank][self.row][self.col]
        track = self.project.mixer[self.row]
        if key == "q":
            return False
        if key in (curses.KEY_LEFT, "h", curses.KEY_RIGHT, "l"):
            self.col = (self.col + (-1 if key in (curses.KEY_LEFT, "h") else 1)) % STEPS
        elif key in (curses.KEY_UP, "k", curses.KEY_DOWN, "j"):
            self.row = (self.row + (-1 if key in (curses.KEY_UP, "k") else 1)) % len(TRACKS)
        elif key in ("1", "2", "3", "4"):
            if not self.song_mode:
                self.play.stop()
            self.bank = BANKS[int(key) - 1]
            self.message = f"Editing bank {self.bank}."
        elif key == " ":
            cell.on = not cell.on
            self.refresh_sound()
        elif key == "p":
            self.toggle_play()
        elif key == "?":
            self.help = True
        elif key == "x":
            self.play.stop()
            self.song_mode = not self.song_mode
            self.message = "Song mode: O edits the chain." if self.song_mode else "Pattern loop mode."
        elif key == "o":
            self.prompt("arrangement", self.project.song)
        elif key == "t":
            self.prompt("tempo", self.project.bpm)
        elif key == "w":
            self.prompt("swing", self.project.swing)
        elif key == "n":
            self.prompt("note", cell.note)
        elif key == "v":
            self.prompt("velocity", round(cell.velocity * 100))
        elif key == "b":
            self.prompt("variation", cell.tone + 1)
        elif key == "g":
            self.prompt("gain", round(track.gain * 100))
        elif key in ("m", "u"):
            if key == "m":
                track.muted = not track.muted
            else:
                track.solo = not track.solo
            self.refresh_sound()
        elif key == "c":
            self.copy = deepcopy(self.project.banks[self.bank])
            self.message = f"Copied {self.bank}. Switch banks and press Y to paste."
        elif key == "y" and self.copy is not None:
            self.project.banks[self.bank] = deepcopy(self.copy)
            self.refresh_sound()
            self.message = f"Pasted into {self.bank}."
        elif key == "s":
            self.project.save(self.path)
            self.message = f"Saved {self.path.name}."
        elif key == "r":
            loaded = Project.load(self.path)
            self.play.stop()
            self.project = loaded
            self.message = f"Loaded {self.path.name}."
        elif key == "e":
            sequence = self.project.song if self.song_mode else self.bank
            base = self.path.with_suffix(".wav")
            path = base
            index = 2
            while path.exists():
                path = base.with_stem(f"{base.stem}-{index}")
                index += 1
            export_wav(path, render(self.project, sequence, kit=self.kit))
            self.message = f"Exported {path.name}."
        return True

    def run(self, screen):
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        if curses.has_colors():
            background = curses.COLOR_BLACK
            try:
                curses.use_default_colors()
                background = -1
            except curses.error:
                pass
            for idx, (rich, basic) in enumerate(PALETTE, 1):
                curses.init_pair(idx, rich if curses.COLORS >= 256 else basic, background)
            self.colors = True
        screen.timeout(38)
        screen.keypad(True)
        try:
            self.draw(screen)
            while True:
                try:
                    key = screen.get_wch()
                except curses.error:
                    key = None
                if key is not None:
                    try:
                        if not self.input(key):
                            break
                    except (OSError, RuntimeError, ValueError) as exc:
                        self.message = str(exc)
                if key is not None or self.play.stream is not None:
                    self.draw(screen)
        finally:
            self.play.stop()


def main(argv=None):
    parser = argparse.ArgumentParser(description="PsyferBeat terminal beat workstation")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--project", type=Path, help="open a saved project (including a legacy 16-step pattern)")
    mode.add_argument("--blank", action="store_true", help="start with empty banks")
    parser.add_argument("--kit", type=Path, help="optional sample kit manifest")
    parser.add_argument("--export", type=Path, metavar="WAV", help="write audio without opening the terminal UI")
    parser.add_argument("--bank", choices=BANKS, help="export one bank instead of the arrangement")
    parser.add_argument("--repeat", type=int, default=1, help="repeat exports 1–16 times (up to 64 total bars)")
    args = parser.parse_args(argv)
    if args.bank or args.repeat != 1:
        if not args.export:
            parser.error("--bank and --repeat are only for --export")
    if not 1 <= args.repeat <= 16:
        parser.error("--repeat must be from 1 to 16")
    try:
        project = Project.load(args.project) if args.project else (
            Project(song="A") if args.blank else Project.demo())
        name, kit = load_kit(args.kit) if args.kit else ("", None)
        if args.export:
            seq = (args.bank or project.song) * args.repeat
            if len(seq) > 64:
                parser.error("export limited to 64 total bars")
            if args.export.exists():
                parser.error("export path already exists; choose a new filename")
            export_wav(args.export, render(project, seq, kit=kit))
            print(f"Wrote {args.export} ({len(seq)} bars at {project.bpm} BPM)")
        else:
            if not sys.stdin.isatty() or not sys.stdout.isatty():
                parser.error("the editor requires a terminal; use --export for headless mode")
            curses.wrapper(Studio(project, args.project or PROJECT_FILE, name, kit).run)
    except (OSError, ValueError, curses.error) as exc:
        parser.exit(1, f"psyferbeat: {exc}\n")


if __name__ == "__main__":
    main()
