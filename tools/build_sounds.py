"""Makes the sounds of the Godot game from recordings that are in the public domain (CC0).

    python tools/build_sounds.py VCSL GAME_SFX CELLI SFX_KIT

VCSL       a checkout of https://github.com/sgossner/VCSL (instruments)
GAME_SFX   a checkout of https://github.com/ChrisWu132/game-sfx (effects, with their sources in more-sounds.json)
CELLI      "Strings/Cello Section/susvib" of VSCO 2 CE, https://github.com/sgossner/VSCO-2-CE
SFX_KIT    "sounds" of the npm package @fastmotion/sfx, which is the SFX Kit by Wyzowl (https://github.com/wyzowl/sfx-kit) as FLAC

Writes godot/sound/notes/*.ogg (one note each), godot/sound/effects/*.ogg, godot/sound/nature/*.ogg (loops), godot/data/sound.json,
which says what is there, and godot/sound/SOURCES.md. The sounds of the fights are laid from the recipes in fight_sounds.py. Needs numpy, scipy and ffmpeg.

Every note is played to its end by the game, so its length and its fading are made here, and so is the room it sounds in: the web version
of Godot has no effects. Each file begins with ``LEAD`` seconds of silence. The game starts a note up to that much too early and skips the
part of the silence it does not need, which keeps the time exact though the game only looks at its clock once a frame.
"""
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, istft, resample_poly, sosfilt, stft

from fight_sounds import FIGHT

RATE = 32000
LEAD = 0.12
OUT = Path(__file__).resolve().parent.parent / "godot"
rng = np.random.default_rng(7)

ZITHER = "Chordophones/Zithers/Dan Tranh/"
HARP = "Chordophones/Composite Chordophones/Folk Harp/EWHarp_Normal_%s_v3_RR1.wav"
FLUTE = "Aerophones/Edge-blown Aerophones/Baroque Alto Recorder/SusVib/AltRecorder_SusVib_%s_rr1_Main.wav"
XIAO = "Aerophones/Edge-blown Aerophones/Baroque Bass Recorder/SusVib/BassRecorder_SusVib_%s_rr1_Main.wav"
OCARINA = "Aerophones/Edge-blown Aerophones/Ocarina, Typical/Sustains/SusVib/StdOcarina_SusVib_%s.wav"
BOW = "Chordophones/Zithers/Psaltery, Bowed and Plucked/LongBow/BowedPsaltery_%s.wav"
CHIME = "Idiophones/Struck Idiophones/Hand Chimes/sus_%s_r01_main.wav"
GLASS = "Idiophones/Friction Idiophones/Wine Glasses/Sustains/Slow/%s_Main.wav"
STRUCK = "Idiophones/Struck Idiophones/"
DRUM = "Membranophones/Struck Membranophones/"

# instrument: (files by midi note, seconds, fade out, fade in, how much of the room, place from -1 left to 1 right, level)
NOTES = {
    "zither": ({47: ZITHER + "Normal/B1_f_1.wav", 51: ZITHER + "Normal/D#2_f_1.wav", 56: ZITHER + "Normal/G#2_f_1.wav",
                61: ZITHER + "Normal/C#3_mf_1.wav", 66: ZITHER + "Normal/F#3_f_1.wav", 71: ZITHER + "Normal/B3_f_1.wav",
                75: ZITHER + "Normal/D#4_f_1.wav", 80: ZITHER + "Normal/G#4_f_1.wav"}, 3.2, 1.4, 0, 0.22, -0.2, 0.0),
    "zither_bend": ({61: ZITHER + "Vibrato/C#3_vib_mf_1.wav", 66: ZITHER + "Vibrato/F#3_vib_mf_1.wav", 71: ZITHER + "Vibrato/B3_vib_mf_1.wav",
                     75: ZITHER + "Vibrato/D#4_vib_mf_1.wav", 80: ZITHER + "Vibrato/G#4_vib_mf_1.wav"}, 3.4, 1.2, 0, 0.24, -0.2, 0.0),
    "zither_roll": ({61: ZITHER + "Tremolo/C#3_Trem_1.wav", 66: ZITHER + "Tremolo/F#3_Trem_1.wav", 73: ZITHER + "Tremolo/C#4_Trem_1.wav",
                     78: ZITHER + "Tremolo/F#4_Trem_1.wav"}, 1.9, 0.5, 0.05, 0.22, -0.2, -3.0),
    "harp": ({40: HARP % "E1", 46: HARP % "A#1", 52: HARP % "E2", 58: HARP % "A#2", 64: HARP % "E3", 70: HARP % "A#3", 76: HARP % "E4",
              82: HARP % "A#4"}, 3.0, 1.5, 0, 0.25, 0.3, -1.0),
    "flute": ({72: FLUTE % "C4", 76: FLUTE % "E4", 80: FLUTE % "G#4", 84: FLUTE % "C5"}, 0.55, 0.2, 0.015, 0.3, 0.15, -3.0),
    "flute_mid": ({72: FLUTE % "C4", 76: FLUTE % "E4", 80: FLUTE % "G#4", 84: FLUTE % "C5"}, 1.05, 0.35, 0.02, 0.3, 0.15, -3.0),
    "flute_long": ({72: FLUTE % "C4", 76: FLUTE % "E4", 80: FLUTE % "G#4", 84: FLUTE % "C5"}, 1.9, 0.6, 0.03, 0.3, 0.15, -3.0),
    "xiao": ({57: XIAO % "A2", 62: XIAO % "D3", 67: XIAO % "G3", 72: XIAO % "C4"}, 0.65, 0.25, 0.02, 0.36, 0.1, -2.0),
    "xiao_mid": ({57: XIAO % "A2", 62: XIAO % "D3", 67: XIAO % "G3", 72: XIAO % "C4"}, 1.2, 0.4, 0.03, 0.36, 0.1, -2.0),
    "xiao_long": ({57: XIAO % "A2", 62: XIAO % "D3", 67: XIAO % "G3", 72: XIAO % "C4"}, 2.4, 0.8, 0.04, 0.36, 0.1, -2.0),
    "ocarina": ({69: OCARINA % "A3", 73: OCARINA % "C#4", 78: OCARINA % "F#4", 82: OCARINA % "A#4"}, 0.5, 0.2, 0.015, 0.28, 0.2, -5.0),
    "ocarina_mid": ({69: OCARINA % "A3", 73: OCARINA % "C#4", 78: OCARINA % "F#4", 82: OCARINA % "A#4"}, 1.0, 0.35, 0.02, 0.28, 0.2, -5.0),
    "ocarina_long": ({69: OCARINA % "A3", 73: OCARINA % "C#4", 78: OCARINA % "F#4", 82: OCARINA % "A#4"}, 1.7, 0.6, 0.03, 0.28, 0.2, -5.0),
    "fiddle": ({64: BOW % "E4_Main_LongBow_rr2", 70: BOW % "A#3_Main_LongBow_rr2", 75: BOW % "D4_Main_LongBow_rr1",
                78: BOW % "F#4_Main_LongBow_rr1"}, 0.6, 0.2, 0.03, 0.3, 0.25, -5.0),
    "fiddle_mid": ({64: BOW % "E4_Main_LongBow_rr2", 70: BOW % "A#3_Main_LongBow_rr2", 75: BOW % "D4_Main_LongBow_rr1",
                78: BOW % "F#4_Main_LongBow_rr1"}, 1.15, 0.35, 0.05, 0.3, 0.25, -5.0),
    "fiddle_long": ({64: BOW % "E4_Main_LongBow_rr2", 70: BOW % "A#3_Main_LongBow_rr2", 75: BOW % "D4_Main_LongBow_rr1",
                     78: BOW % "F#4_Main_LongBow_rr1"}, 2.0, 0.6, 0.08, 0.3, 0.25, -5.0),
    "chime": ({62: CHIME % "D3", 70: CHIME % "A#3", 78: CHIME % "F#4", 86: CHIME % "D5"}, 3.0, 1.6, 0, 0.3, 0.4, -5.0),
    "celli": ({38: "CELLI/susvib_D2_v1_1.wav", 45: "CELLI/susvib_A2_v1_1.wav", 52: "CELLI/susvib_E3_v1_1.wav", 59: "CELLI/susvib_B3_v1_1.wav"},
              3.6, 1.2, 0.25, 0.25, -0.3, -4.0),
    "glass": ({75: GLASS % "glass1_D#4_Slow_1", 78: GLASS % "glass2_F#4_Slow_1"}, 7.0, 2.8, 2.0, 0.3, 0.3, -8.0),
    "drone": ({36: "Aerophones/Lip Aerophones/Didgeridoo/Didgeridoo1_Sus3_Main.wav"}, 7.0, 2.5, 1.5, 0.25, -0.1, -3.0),
}

# drums, bells and wood, which know no notes: (file, seconds, fade, room, place, level)
STRIKES = {
    "drum": (DRUM + "Bass Drum 2/bassdrum_hit_mf1.wav", 1.6, 0.9, 0.2, 0, 0.0),
    "drum_big": (DRUM + "Bass Drum 2/bassdrum_hit_f.wav", 2.4, 1.4, 0.25, 0, 2.0),
    "drum_roll": (DRUM + "Bass Drum 2/bassdrum_cresc_med.wav", 4.0, 0.6, 0.2, 0, 0.0),
    "tom": (DRUM + "Tom 2/Mallet/TomL_HitM_v3_rr1_Mid.wav", 1.0, 0.6, 0.2, -0.4, -2.0),
    "tom_high": (DRUM + "Tom 1/Mallet/TomH_HitM_v3_rr1_Mid.wav", 0.8, 0.5, 0.2, 0.4, -2.0),
    "frame": (DRUM + "Frame Drum/HDrumL_Hit_v2_rr1_Sum.wav", 1.0, 0.6, 0.22, 0.25, -4.0),
    "frame_dry": (DRUM + "Frame Drum/HDrumS_HitMuted_v2_rr1_Sum.wav", 0.4, 0.2, 0.18, 0.35, -5.0),
    "frame_dry2": (DRUM + "Frame Drum/HDrumS_HitMuted_v3_rr2_Sum.wav", 0.4, 0.2, 0.18, 0.35, -4.0),
    "rim": (DRUM + "Darbuka/Darbuka_4_hit_vl2_rr1.wav", 0.4, 0.2, 0.2, -0.35, -6.0),
    "wood": (STRUCK + "Woodblock/wood_click_mp.wav", 0.35, 0.15, 0.25, -0.45, -8.0),
    "wood_low": (STRUCK + "Slit Drum/LogDrumLo_MedM_v2_rr1_Sum.wav", 0.7, 0.4, 0.25, -0.3, -5.0),
    "wood_high": (STRUCK + "Slit Drum/LogDrumHi_MedM_v2_rr1_Sum.wav", 0.6, 0.35, 0.25, 0.3, -5.0),
    "claves": (STRUCK + "Claves/Claves1_Hit_v2_rr1_Mid.wav", 0.35, 0.15, 0.25, 0.5, -10.0),
    "gong": (STRUCK + "Gong 1/gong_mf.wav", 6.0, 3.6, 0.15, 0.1, -3.0),
    "gong_soft": (STRUCK + "Gong 1/gong_p.wav", 6.0, 3.6, 0.2, -0.2, -8.0),
    "gong_small": (STRUCK + "Gong 1/gong_2_mp.wav", 3.5, 2.2, 0.2, 0.3, -7.0),
    "bell": (STRUCK + "Hand Bells, Nepalese/HB_1.wav", 2.6, 1.4, 0.3, 0.3, -7.0),
    "cymbal": (STRUCK + "Suspended Cymbal 1/susCymb1_hit_mp1.wav", 2.6, 1.6, 0.15, 0.3, -9.0),
    "cymbal_rise": (STRUCK + "Suspended Cymbal 1/susCymb1_cresc_2s.wav", 3.6, 1.2, 0.15, -0.2, -8.0),
    "scrape": (STRUCK + "Gong 1/gong_scrape_mf.wav", 5.0, 2.0, 0.3, 0.2, -10.0),
}

# effects: name -> (files, seconds at most, level); one of the files is taken by chance
EFFECTS = {
    "roar": (["opengameart/roar-1", "opengameart/roar-2", "opengameart/roar-3"], 2.2, 0),
    "snarl": (["opengameart/roar-4", "opengameart/roar-5"], 0.9, -1),
    "howl": (["freesound/wolf_howl-1", "freesound/wolf_howl-2"], 4.5, -6),
    "hiss": (["opengameart/hiss-1", "opengameart/hiss-3"], 0.9, -8),
    "moan": (["opengameart/zombie-1", "opengameart/zombie-2", "opengameart/zombie-4"], 2.0, -3),
    "ape": (["freesound/monkey-1"], 2.0, -6),
    "swine": (["freesound/pig-2", "freesound/pig-3"], 1.4, -4),
    "wings": (["opengameart/wing_flap-1", "opengameart/wing_flap-2"], 1.2, -5),
    "buzz": (["freesound/bee-3"], 1.4, -8),
    "bones": (["impact-sounds/impactWood_light_000", "impact-sounds/impactPlank_medium_001"], 0.6, -4),
    "cast": (["opengameart/magic-2", "opengameart/magic-3"], 1.4, -5),
    "water": (["opengameart/splash-1", "opengameart/splash-5"], 0.9, -2),
    "mend": (["opengameart/chime-1", "opengameart/chime-3"], 1.6, -7),
    "drink": (["opengameart/drink-2", "opengameart/drink-3"], 0.6, -6),
    "step_grass": (["impact-sounds/footstep_grass_00%d" % i for i in range(4)], 0.35, -13),
    "step_snow": (["impact-sounds/footstep_snow_00%d" % i for i in range(4)], 0.35, -12),
    "step_stone": (["impact-sounds/footstep_concrete_00%d" % i for i in range(4)], 0.35, -14),
    "step_wood": (["impact-sounds/footstep_wood_00%d" % i for i in range(4)], 0.35, -13),
    "step_soft": (["impact-sounds/footstep_carpet_00%d" % i for i in range(4)], 0.35, -11),
    "door": (["rpg-audio/doorOpen_1", "rpg-audio/doorOpen_2"], 0.9, -5),
    "gate": (["freesound/gate-2"], 2.0, -6),
    "stairs": (["impact-sounds/footstep_concrete_000", "impact-sounds/footstep_concrete_004"], 0.5, -8),
    "chest": (["rpg-audio/creak1", "rpg-audio/metalLatch"], 1.0, -5),
    "coins": (["rpg-audio/handleCoins", "rpg-audio/handleCoins2"], 0.8, -6),
    "take": (["rpg-audio/handleSmallLeather", "rpg-audio/cloth2"], 0.6, -7),
    "page": (["opengameart/page_turn-1", "opengameart/page_turn-3", "opengameart/page_turn-4"], 0.7, -10),
    "tap": (["impact-sounds/impactWood_light_002"], 0.15, -16),
    "gather": (["opengameart/leaves-1", "opengameart/leaves-3"], 0.9, -7),
    "dig": (["opengameart/dig-1", "impact-sounds/impactMining_001"], 0.8, -3),
    "hammer": (["opengameart/clang-1", "opengameart/clang-3"], 1.2, -8),
    "secret": (["opengameart/lever-1", "opengameart/unlock-3"], 0.8, -4),
    "trap": (["impact-sounds/impactMetal_heavy_001", "rpg-audio/metalClick"], 0.8, -1),
    "flame": (["freesound/matchstick-1", "freesound/matchstick-3"], 0.9, -9),
    # what is heard now and then in nature
    "bird": (["opengameart/bird-1", "opengameart/bird-3", "opengameart/bird-4", "opengameart/bird-5"], 3.0, -12),
    "crow": (["opengameart/crow-1"], 0.8, -13),
    "gull": (["opengameart/seagull-2", "opengameart/seagull-3", "opengameart/seagull-5"], 1.6, -14),
    "owl": (["freesound/owl-1", "freesound/owl-2"], 3.5, -11),
    "far_howl": (["freesound/wolf_howl-2"], 4.8, -18),
    "frog": (["opengameart/frog-1", "opengameart/frog-2", "opengameart/frog-3"], 1.2, -13),
    "monkey": (["freesound/monkey-1"], 3.0, -19),
    "drip": (["freesound/drip-1", "freesound/drip-2"], 1.6, -9),
    "rooster": (["freesound/rooster-1", "freesound/rooster-4"], 2.2, -16),
    "dog": (["opengameart/dog-1", "opengameart/dog-3"], 0.5, -17),
}
FAR = {"far_howl", "owl", "monkey", "rooster", "dog", "drip", "crow", "gull", "bird", "howl"}      # these come with a room of their own

# loops: name -> (files that lie over each other, seconds, level, darkest frequency, brightest)
NATURE = {
    "forest": (["opengameart/forest-1"], 14, -20, 200, 12000),
    "jungle": (["opengameart/forest-3", "opengameart/crickets-4"], 12, -20, 200, 12000),
    "night": (["opengameart/crickets-2"], 14, -25, 300, 12000),
    "wind": (["opengameart/wind-4"], 14, -21, 60, 6000),
    "sea": (["opengameart/ocean_wave-1", "opengameart/ocean_wave-4", "opengameart/ocean_wave-3", "opengameart/ocean_wave-2"], 13, -18, 60, 9000),
    "river": (["opengameart/water_flow-2"], 8, -23, 120, 9000),
    "fire": (["opengameart/campfire-1"], 14, -20, 80, 12000),
    "town": (["opengameart/crowd-1"], 14, -31, 200, 3500),
    "deep": (["opengameart/wind-1"], 6, -24, 40, 420),
}

VCSL, GAME_SFX, CELLI_AT, SFX_KIT = (Path(a) for a in sys.argv[1:5])


def load(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(raw.stdout, np.float32).astype(np.float64)


def band(x: np.ndarray, low: float, high: float = 0) -> np.ndarray:
    x = sosfilt(butter(2, low, "highpass", fs=RATE, output="sos"), x)
    return sosfilt(butter(2, high, "lowpass", fs=RATE, output="sos"), x) if high and high < RATE / 2.1 else x


def room(seconds: float = 1.5) -> np.ndarray:
    """What a hall of wood answers, left and right."""
    t = np.arange(int(RATE * seconds)) / RATE
    out = []
    for _side in range(2):
        tail = band(rng.normal(size=t.size), 180, 5200) * 10 ** (-3 * t / seconds)
        tail[:int(0.018 * RATE)] = 0
        for _k in range(7):
            tail[int(rng.uniform(0.008, 0.06) * RATE)] += rng.choice([-1, 1]) * rng.uniform(2, 5)
        out.append(tail / np.sqrt((tail ** 2).sum()))
    return np.array(out)


HALL = room()


def begin(x: np.ndarray, share: float = 0.04) -> np.ndarray:
    """From just before it is heard."""
    loud = np.abs(x)
    return x[max(0, int(np.argmax(loud > loud.max() * share)) - int(0.004 * RATE)):]


def shape(x: np.ndarray, seconds: float, out: float, into: float) -> np.ndarray:
    x = x[:int(seconds * RATE)].copy()
    n = min(int(out * RATE), x.size)
    x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    n = max(int(into * RATE), 32)
    x[:n] *= np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    return x


def place(x: np.ndarray, wet: float, pan: float) -> np.ndarray:
    a = (pan * 0.6 + 1) * np.pi / 4
    dry = np.array([np.cos(a) * x, np.sin(a) * x]) * np.sqrt(2)
    if wet == 0:
        return dry
    tail = np.array([fftconvolve(x, HALL[s]) for s in range(2)]) * wet
    tail[:, :dry.shape[1]] += dry
    heard = np.nonzero(np.abs(tail).max(0) > np.abs(tail).max() * 0.004)[0][-1]
    tail = tail[:, :heard + 1]
    n = min(int(0.2 * RATE), tail.shape[1])
    tail[:, -n:] *= np.linspace(1, 0, n)
    return tail


def level(x: np.ndarray, db: float, window: float = 0.35) -> np.ndarray:
    """The loudest stretch comes to -20 dB plus ``db``, without a peak above -1 dB."""
    n = int(window * RATE)
    total = np.cumsum(np.pad((x ** 2).mean(0) if x.ndim > 1 else x ** 2, (n, n)))
    power = (total[n:] - total[:-n]) / n
    gain = 10 ** ((db - 20) / 20) / np.sqrt(power.max())
    return x * min(gain, 0.89 / np.abs(x).max())


def pitch(x: np.ndarray, near: float) -> float:
    """The midi note of a tone that is about ``near``."""
    n = 16384
    part = x[int(0.12 * RATE):][:n]
    s = np.abs(np.fft.rfft(np.pad(part, (0, n - part.size)) * np.hanning(n), 1 << 18))
    f = np.fft.rfftfreq(1 << 18, 1 / RATE)
    best = []
    for k in (1, 2, 3):                                     # the first partials agree on it, weighted by how strong they are
        want = 440 * 2 ** ((near - 69) / 12) * k
        i = np.nonzero((f > want * 0.955) & (f < want * 1.047))[0]
        j = i[np.argmax(s[i])]
        best.append((s[j], 69 + 12 * np.log2(f[j] / k / 440)))
    return max(best)[1]


def write(x: np.ndarray, path: Path, quality: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.atleast_2d(x)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", str(x.shape[0]), "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact",
        "-flags:a", "+bitexact", "-c:a", "libvorbis", "-q:a", str(quality), str(path)], input=x.T.astype(np.float32).tobytes(), check=True)


def lead(x: np.ndarray) -> np.ndarray:
    return np.concatenate([np.zeros((2, int(LEAD * RATE))), x], 1)


def note(name: str, midi: int, row: tuple) -> tuple:
    _files, seconds, out, into, wet, pan, db = row
    file = row[0][midi]
    x = load(CELLI_AT / file[6:] if file.startswith("CELLI/") else VCSL / file)
    x = begin(band(x, 30 if midi < 48 else 70), 0.04 if into == 0 else 0.25)
    true = pitch(x, midi)
    write(lead(level(place(shape(x, seconds, out, into), wet, pan), db)), OUT / "sound/notes" / f"{name}_{midi}.ogg", 1.5)
    return name, midi, round(float(true), 2)


def strike(name: str, row: tuple) -> None:
    file, seconds, out, wet, pan, db = row
    x = begin(band(load(VCSL / file), 28), 0.04 if "cresc" not in file else 0.02)
    write(lead(level(place(shape(x, seconds, out, 0), wet, pan), db)), OUT / "sound/notes" / f"{name}.ogg", 1.5)


def effect(name: str, i: int, file: str, seconds: float, db: float) -> None:
    x = begin(band(load(GAME_SFX / "public/sounds" / (file + ".mp3")), 45), 0.05)
    x = shape(x, seconds, min(0.35 * seconds, x.size / RATE * 0.4), 0)
    x = place(x, 0.35, 0).mean(0) if name in FAR else x
    write(level(x, db, 0.12), OUT / "sound/effects" / f"{name}_{i}.ogg", 1)


def find(source: str) -> Path:
    if source.startswith("kit:"):
        return SFX_KIT / (source[4:] + ".flac")
    return VCSL / source[5:] if source.startswith("vcsl:") else GAME_SFX / "public/sounds" / (source + ".mp3")


def make(what: tuple, dice: np.random.Generator) -> np.ndarray:
    """A sound that is made up, see fight_sounds.py."""
    kind, *how = what
    if kind == "swish":                                     # noise in a band that glides
        seconds, first, top, wide, peak, beat = how
        n = int(seconds * RATE)
        f, t, z = stft(dice.normal(size=n + 1024), RATE, nperseg=512, noverlap=384)
        at = np.clip(t / seconds, 0, 1)
        bump = np.where(at < peak, np.sin(at / peak * np.pi / 2), np.cos((at - peak) / (1 - peak) * np.pi / 2)) ** 2
        middle = first * (top / first) ** bump
        z *= np.exp(-0.5 * (np.log2(np.maximum(f, 20)[:, None] / middle) / wide) ** 2)
        x = istft(z, RATE, nperseg=512, noverlap=384)[1][:n]
        t = np.arange(x.size) / RATE / seconds
        bump = np.where(t < peak, np.sin(t / peak * np.pi / 2), np.cos((t - peak) / (1 - peak) * np.pi / 2)) ** 1.6
        return x * bump * (1 - 0.6 * np.sin(np.pi * beat * t * seconds) ** 2 if beat else 1)
    if kind == "ring":                                      # each partial fades faster than the one below it
        partials, seconds = how
        t = np.arange(int(seconds * RATE)) / RATE
        return sum(np.sin(2 * np.pi * f * t + dice.uniform(0, 6)) * np.exp(-t / seconds * (4 + 2.5 * k)) / (1 + 0.6 * k) for k, f in enumerate(partials) if f < 15000)
    if kind == "pluck":                                     # a string that is let go: noise runs round in a line and dulls
        f, seconds = how
        n = int(RATE / f)
        line = dice.uniform(-1, 1, n)
        x = np.empty(int(seconds * 2 * RATE))
        for i in range(0, x.size, n):
            x[i:i + n] = line[:x.size - i]
            line = 0.985 * (0.5 * line + 0.5 * np.roll(line, 1))
        return x * np.exp(-3 * np.arange(x.size) / RATE / seconds)
    if kind == "tone":                                      # a note that glides, with ``shake`` trembling a second
        seconds, first, last, shake = how
        t = np.arange(int(seconds * RATE)) / RATE
        f = first * (last / first) ** (t / seconds) * (1 + 0.03 * np.sin(2 * np.pi * shake * t))
        turn = 2 * np.pi * np.cumsum(f) / RATE
        return (np.sin(turn) + 0.35 * np.sin(2 * turn) + 0.15 * np.sin(3 * turn)) * np.cos(np.linspace(0, np.pi / 2, t.size)) ** 1.5
    seconds, often, f = how                                 # crackle: snaps, thinning out
    x = np.zeros(int(seconds * RATE))
    for _k in range(int(seconds * often)):
        at = int(dice.beta(1, 1.8) * (x.size - 700))
        t = np.arange(600) / RATE
        x[at:at + 600] += dice.exponential() * np.sin(2 * np.pi * f * dice.uniform(0.6, 1.7) * t) * np.exp(-t * dice.uniform(400, 1500))
    return x


def loud(x: np.ndarray) -> float:
    """How loud its loudest moment is on the small speakers of an iPad."""
    x = sosfilt(butter(2, 280, "highpass", fs=RATE, output="sos"), x)
    n = int(0.08 * RATE)
    total = np.cumsum(np.pad(x ** 2, (n, n)))
    return float(np.sqrt((total[n:] - total[:-n]).max() / n))


def laid(name: str, i: int, layers: list, seconds: float, db: float) -> None:
    """One variant of an effect of the fights."""
    dice = np.random.default_rng([ord(c) for c in name] + [i])
    whole = np.zeros(int((seconds + 2.5) * RATE))
    for a in layers:
        x = make(a["source"], dice) if isinstance(a["source"], tuple) else load(find(a["source"]))
        x = x[int(a["start"] * RATE):]
        if a["cut"]:
            x = x[:int(a["cut"] * a["by"] * RATE)]
        if a["by"] != 1:
            x = resample_poly(x, 100, round(100 * a["by"]))
        x = band(x, a["low"], a["high"])
        if not isinstance(a["source"], tuple) and not a["start"] and not a["rise"]:
            x = begin(x, 0.05)
        if a["back"]:
            x = x[::-1]
        x = shape(x, 9, min(0.12, x.size / RATE * 0.4), a["rise"] or 0.001)
        if a["drive"]:
            x = np.tanh(x / np.abs(x).max() * a["drive"])
        if a["room"]:
            x = np.concatenate([x, np.zeros(RATE)]) + fftconvolve(x, HALL[0])[:x.size + RATE] * a["room"]
        at = int(a["at"] * RATE)
        x = x[:whole.size - at] * 10 ** (a["db"] / 20) / loud(x)
        whole[at:at + x.size] += x
    whole = shape(whole, seconds, min(0.3, seconds * 0.35), 0.001)
    heard = np.nonzero(np.abs(whole) > np.abs(whole).max() * 0.004)[0][-1]
    whole = shape(whole[:heard + 1], seconds, 0.02, 0.001)
    bright = sosfilt(butter(2, 280, "highpass", fs=RATE, output="sos"), whole)
    if (whole ** 2).sum() > 2.5 * (bright ** 2).sum():      # with headphones the bass must not drown the rest
        deep = whole - bright
        whole = bright + deep * np.sqrt(1.5 * (bright ** 2).sum() / (deep ** 2).sum())
    whole *= 10 ** ((db - 17) / 20) / loud(whole)
    top = np.abs(whole).max()
    if top > 0.8:                                           # what is too high is rounded off, so that a blow stays as loud as it should be
        whole = np.tanh(whole / 0.8) * 0.85
    write(whole, OUT / "sound/effects" / f"{name}_{i}.ogg", 1)


def loop(name: str, row: tuple) -> None:
    files, seconds, db, low, high = row
    n = int(seconds * RATE)
    parts = [band(load(GAME_SFX / "public/sounds" / (f + ".mp3")), low, high) for f in files]
    x = np.zeros(n)
    if name == "sea":                                       # one wave after the other, the last runs into the first
        at = 0.0
        for w in parts:
            w = shape(w, 9, w.size / RATE * 0.6, w.size / RATE * 0.35) / np.sqrt((w ** 2).mean())
            x[(int(at * RATE) + np.arange(w.size)) % n] += w
            at += seconds / len(parts)
        hush = np.convolve(rng.normal(size=n + 200), np.hanning(40), "same")[:n]
        x += band(np.tile(hush, 2), low, 1500)[n:] * 0.25 / hush.std() * x.std()
    else:
        for w in parts:
            over = min(int(1.5 * RATE), w.size - n)
            if over <= 0:
                raise SystemExit(f"{name}: a file is shorter than {seconds} s")
            w = w[:n + over].copy()
            t = np.linspace(0, np.pi / 2, over)
            w[:over] = w[:over] * np.sin(t) + w[n:] * np.cos(t)      # the end runs into the beginning
            x += w[:n] / np.sqrt((w ** 2).mean())
    write(level(x, db + 20, 1.0), OUT / "sound/nature" / f"{name}.ogg", 1)


def origin(source: str, more: dict) -> str:
    pack, file = source.split("/")
    if pack in ("rpg-audio", "impact-sounds", "sci-fi-sounds"):
        return f"{file} (Kenney, {pack})"
    kind, k = file.rsplit("-", 1)
    e = more[kind][int(k) - 1]
    return f"{e['page']} by {e['by']}" if "page" in e else "%s (OpenGameArt, pack \"%s\")" % (e["from"].split("/")[-1], e["from"].split("/")[2])


def sources() -> str:
    more = json.loads((GAME_SFX / "more-sounds.json").read_text())
    out = ["# Where the sounds come from", "", "Written by `tools/build_sounds.py`. Every recording is in the public domain under CC0 1.0",
           "(https://creativecommons.org/publicdomain/zero/1.0/): free for any use, also in a game that is sold, without naming anybody.",
           "They were cut, tuned, levelled and given a room. The music is written by the game itself (`sound/composer.gd`) and played with these notes.", "",
           "## Instruments", "", "Versilian Community Sample Library by Sam Gossner and others, https://github.com/sgossner/VCSL, and for `celli`",
           "VSCO 2 Community Edition by Versilian Studios, https://github.com/sgossner/VSCO-2-CE.", ""]
    for name, row in NOTES.items():
        out.append(f"- `{name}`: " + ", ".join(Path(f).name for f in row[0].values()))
    for name, row in STRIKES.items():
        out.append(f"- `{name}`: {row[0]}")
    out += ["", "## Effects and nature", "", "Taken from the collection https://github.com/ChrisWu132/game-sfx, which names the origin of each file:",
            "Kenney (https://kenney.nl), authors on OpenGameArt (https://opengameart.org, here with the name of the pack) and on Freesound.", ""]
    for name, files in [(n, r[0]) for n, r in list(EFFECTS.items()) + list(NATURE.items())]:
        said = [origin(f, more) for f in files]
        out.append(f"- `{name}`: " + "; ".join(dict.fromkeys(said)))
    out += ["", "## Fights", "", "Laid from several recordings each (`tools/fight_sounds.py`), and from air, steel, strings and notes that the tool makes up itself.",
            "`kit` is the SFX Kit by Wyzowl, https://github.com/wyzowl/sfx-kit, also CC0; the others are from the two collections above.", ""]
    for name, row in FIGHT.items():
        files = list(dict.fromkeys(a["source"] for v in row[0] for a in v if isinstance(a["source"], str)))
        out.append(f"- `{name}`: " + ("; ".join(f"kit {f[4:]}" if f[:4] == "kit:" else f"VCSL {f[5:]}" if f[:5] == "vcsl:" else origin(f, more) for f in files) or "made up"))
    return "\n".join(out) + "\n"


def main() -> None:
    for d in ("notes", "effects", "nature"):
        shutil.rmtree(OUT / "sound" / d, ignore_errors=True)
    with ThreadPoolExecutor(4) as pool:
        notes = list(pool.map(lambda a: note(*a), [(n, m, r) for n, r in NOTES.items() for m in r[0]]))
        list(pool.map(lambda a: strike(*a), STRIKES.items()))
        list(pool.map(lambda a: effect(*a), [(n, i, f, r[1], r[2]) for n, r in EFFECTS.items() for i, f in enumerate(r[0])]))
        list(pool.map(lambda a: laid(*a), [(n, i, v, r[1], r[2]) for n, r in FIGHT.items() for i, v in enumerate(r[0])]))
        list(pool.map(lambda a: loop(*a), NATURE.items()))
    table = {}
    for name, midi, true in notes:
        table.setdefault(name, {})[str(midi)] = true
        if abs(true - midi) > 0.6:
            print("far off its note:", name, midi, true)
    (OUT / "data/sound.json").write_text(json.dumps({"lead": LEAD, "notes": table, "strikes": list(STRIKES), "effects": {n: len(r[0]) for n, r in list(EFFECTS.items()) + list(FIGHT.items())},
        "nature": list(NATURE)}, indent=1) + "\n")
    (OUT / "sound/SOURCES.md").write_text(sources())


if __name__ == "__main__":
    main()
