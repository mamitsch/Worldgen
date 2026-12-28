"""Mixes pieces of music from godot/tests/score.gd the way the game plays them, to listen to without the game.

    python tools/render_music.py SCORES.json OUT_DIRECTORY [NAME ...]
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

RATE = 32000
SOUND = Path(__file__).resolve().parent.parent / "godot"
TABLE = json.loads((SOUND / "data/sound.json").read_text())
_kept = {}


def tone(name: str, note: float) -> np.ndarray:
    key = (name, note)
    if key not in _kept:
        file, ratio = name, 1.0
        if note:
            midi, true = min(TABLE["notes"][name].items(), key=lambda r: abs(note - r[1]))
            file, ratio = f"{name}_{midi}", 2 ** ((note - true) / 12)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(SOUND / "sound/notes" / f"{file}.ogg"), "-f", "f32le", "-ac", "2", "-"], capture_output=True, check=True)
        x = np.frombuffer(raw.stdout, np.float32).reshape(-1, 2)[int(TABLE["lead"] * RATE):]
        at = np.arange(0, len(x) - 1, ratio)
        _kept[key] = np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in range(2)], 1)
    return _kept[key]


def render(score: dict) -> np.ndarray:
    out = np.zeros((int((score["length"] + 4) * RATE), 2))
    for at, name, note, loud in score["notes"]:
        x = tone(name, note) * loud ** 1.5
        i = int(at * RATE)
        x = x[:len(out) - i]
        out[i:i + len(x)] += x
    return out


def main() -> None:
    scores = json.loads(Path(sys.argv[1]).read_text())
    to = Path(sys.argv[2])
    to.mkdir(parents=True, exist_ok=True)
    for name, score in scores.items():
        if sys.argv[3:] and name not in sys.argv[3:]:
            continue
        x = render(score)
        rms = 20 * np.log10(np.sqrt((x ** 2).mean()))
        print(f"{name}: {score['length']:.0f} s, {len(score['notes'])} notes, peak {np.abs(x).max():.2f}, mean {rms:.1f} dB")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-c:a", "libmp3lame", "-q:a", "3", str(to / f"{name}.mp3")],
                       input=np.clip(x * 0.9, -1, 1).astype(np.float32).tobytes(), check=True)


if __name__ == "__main__":
    main()
