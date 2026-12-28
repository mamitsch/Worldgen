"""The small animals of the Godot game: mice, birds, butterflies and all that crawls, hums and hops, see ``godot/gen/small_life.gd``.

``python tools/small_animals.py`` writes their strokes to ``godot/data/strokes/small.gz``. They are shown very small, so each is a few bold strokes. They look to
the left, as the creatures do. Wings that are nearly white take the colour that the game lays over the picture.
"""
from __future__ import annotations

from drawings import _dab
from element_layers import SUMI, _part, _picture
from element_layers import _line as _coloured

WHITE, PALE = (250, 249, 246), (236, 236, 240)
FUR, BELLY, SKIN = (170, 158, 148), (232, 222, 212), (214, 166, 158)
FEATHER, BREAST = (178, 146, 116), (238, 226, 208)


def _line(points, wide: float, thin: float, colour: tuple = SUMI, alpha: int = 255) -> list:
    return _coloured(points, wide, thin, colour, alpha)


def mouse() -> dict:
    body = [([(0.24, 0.72), (0.42, 0.62), (0.62, 0.60), (0.70, 0.70)], [0.07, 0.14, 0.18, 0.14])]
    ear = _part(FUR, SKIN, [([(0.36, 0.45)], [0.095])], 0.01)
    tail = _line([(0.78, 0.80), (0.94, 0.84), (1.00, 0.66), (0.90, 0.52)], 0.045, 0.022)
    eye = _line([(0.26, 0.66)], 0.030, 0.030, SUMI)
    feet = [_line([(x, 0.80), (x - 0.05, 0.89)], 0.045, 0.030) for x in (0.42, 0.66)]
    return _picture(3, [_part(FUR, BELLY, body, 0.05, 0.02, rim=1), ear], [eye, _line([(0.13, 0.74)], 0.026, 0.026, SKIN), *feet, *(_line([(0.18, 0.76), (0.06, y)], 0.014, 0.008) for y in (0.70, 0.84))], [tail])


def _bird(back: tuple, breast: tuple, cap: tuple, long_tail: bool = False) -> dict:
    end = (0.96, 0.50) if long_tail else (0.94, 0.58)
    tail = _part(cap, cap, [([(0.68, 0.60), end], [0.07, 0.045])], 0.01)
    body = [([(0.32, 0.40)], [0.15]), ([(0.36, 0.52), (0.52, 0.62), (0.70, 0.62)], [0.15, 0.20, 0.10])]
    wing = [_line([(0.44, 0.52), (0.62, 0.56), (0.82, 0.62)], 0.13, 0.03, cap, 230), _line([(0.46, 0.62), (0.64, 0.66), (0.80, 0.64)], 0.026, 0.012)]
    over = [_line([(0.18, 0.39), (0.05, 0.43)], 0.070, 0.012, SUMI), _line([(0.27, 0.37)], 0.026, 0.026, SUMI), *(_line([(x, 0.80), (x - 0.02, 0.93), (x - 0.09, 0.94)], 0.028, 0.020) for x in (0.46, 0.58))]
    crown = _line([(0.22, 0.30), (0.34, 0.27), (0.44, 0.36)], 0.07, 0.05, cap, 230)
    return _picture(5, [tail, _part(back, breast, body, 0.05, 0.015, rim=1, marks=(*wing, crown))], over)


def _flying(back: tuple, breast: tuple, up: bool) -> dict:
    """On the wing, the wings high or low."""
    y = -1 if up else 1
    far = _part(back, back, [([(0.50, 0.50), (0.60, 0.50 + y * 0.20), (0.76, 0.50 + y * 0.34)], [0.08, 0.075, 0.015])], 0.01, rim=1)
    near = _part(back, breast, [([(0.44, 0.50), (0.46, 0.50 + y * 0.24), (0.60, 0.50 + y * 0.42)], [0.10, 0.09, 0.015])], 0.01, rim=1)
    tail = [_line([(0.70, 0.52), (0.95, 0.46 + d)], 0.055, 0.020) for d in (0.0, 0.10)]
    body = _part(back, breast, [([(0.22, 0.48), (0.42, 0.52), (0.72, 0.52)], [0.09, 0.13, 0.05])], 0.03, rim=1)
    return _picture(7, [far, body, near], [_line([(0.13, 0.48), (0.03, 0.50)], 0.050, 0.010), _line([(0.21, 0.46)], 0.024, 0.024)], tail)


def butterfly() -> dict:
    """Both wings spread; the game folds them by drawing it narrower."""
    wings, marks = [], []
    for s in (-1, 1):
        wings += [([(0.5 + s * 0.05, 0.50), (0.5 + s * 0.22, 0.34), (0.5 + s * 0.34, 0.24)], [0.05, 0.13, 0.13]), ([(0.5 + s * 0.05, 0.54), (0.5 + s * 0.20, 0.70)], [0.05, 0.14])]
        marks += [_line([(0.5 + s * 0.42, 0.12), (0.5 + s * 0.47, 0.30), (0.5 + s * 0.34, 0.44)], 0.075, 0.03, SUMI, 220), _line([(0.5 + s * 0.05, 0.50), (0.5 + s * 0.30, 0.30)], 0.020, 0.010, SUMI, 170), _dab(0.5 + s * 0.22, 0.72, 0.040, SUMI, 200)]
    body = _line([(0.5, 0.36), (0.5, 0.52), (0.5, 0.74)], 0.075, 0.030, SUMI)
    return _picture(9, [_part(WHITE, WHITE, wings, 0.01, rim=1, marks=tuple(marks))], [body, *(_line([(0.5, 0.36), (0.5 + s * 0.05, 0.22), (0.5 + s * 0.12, 0.14)], 0.018, 0.010) for s in (-1, 1))])


def beetle() -> dict:
    legs = [_line([(x, 0.70), (x + d, 0.78), (x + d * 1.4, 0.90)], 0.035, 0.020) for x, d in ((0.32, -0.10), (0.50, 0.0), (0.68, 0.10))]
    shell = _part(PALE, WHITE, [([(0.46, 0.58), (0.68, 0.60)], [0.22, 0.17])], 0.03, rim=1, marks=(_line([(0.38, 0.42), (0.60, 0.46), (0.84, 0.62)], 0.030, 0.016), _line([(0.50, 0.54), (0.66, 0.56)], 0.050, 0.020, (255, 255, 255), 220)))
    head = _part((92, 88, 98), (120, 116, 126), [([(0.21, 0.64)], [0.095])], 0.01)
    return _picture(11, [head, shell], [_line([(0.14, 0.58), (0.06, 0.48), (0.10, 0.38)], 0.026, 0.014)], legs)


def cricket() -> dict:
    body = _part((158, 176, 122), (214, 222, 176), [([(0.18, 0.58), (0.42, 0.62), (0.84, 0.70)], [0.11, 0.11, 0.04])], 0.02, rim=1)
    leg = [_line([(0.52, 0.66), (0.72, 0.34)], 0.085, 0.035, (134, 154, 100)), _line([(0.52, 0.66), (0.72, 0.34), (0.88, 0.86)], 0.036, 0.020)]
    return _picture(13, [body], [*leg, *(_line([(x, 0.70), (x - 0.07, 0.88)], 0.028, 0.018) for x in (0.26, 0.40)), _line([(0.13, 0.50), (0.12, 0.30), (0.30, 0.16)], 0.020, 0.010), _line([(0.15, 0.55)], 0.026, 0.026)])


def bee() -> dict:
    wings = _part(WHITE, WHITE, [([(0.48, 0.46), (0.56, 0.22)], [0.05, 0.11]), ([(0.54, 0.46), (0.76, 0.28)], [0.05, 0.09])], 0.005, wash=0.75, rim=0.8)
    stripes = tuple(_line([(x, 0.40), (x + 0.03, 0.58), (x, 0.76)], 0.060, 0.050) for x in (0.46, 0.62, 0.76))
    return _picture(15, [_part((232, 190, 92), (246, 220, 144), [([(0.40, 0.58), (0.72, 0.60)], [0.17, 0.13])], 0.02, rim=1, marks=stripes), _part((110, 92, 78), (150, 128, 104), [([(0.22, 0.56)], [0.12])], 0.01, 0.02), wings],
                    [_line([(0.16, 0.46), (0.06, 0.34)], 0.024, 0.014)])


def dragonfly() -> dict:
    wings = _part((214, 230, 238), WHITE, [([(0.32, 0.46), (0.44, 0.10)], [0.03, 0.07]), ([(0.38, 0.46), (0.66, 0.16)], [0.03, 0.065]), ([(0.32, 0.54), (0.42, 0.88)], [0.03, 0.06]), ([(0.38, 0.54), (0.62, 0.82)], [0.03, 0.055])], 0.005, wash=0.7, rim=0.9)
    return _picture(17, [wings], [_line([(0.24, 0.50), (0.42, 0.50)], 0.115, 0.080, (150, 70, 62)), _line([(0.40, 0.50), (0.70, 0.52), (0.98, 0.48)], 0.055, 0.032, (150, 70, 62)), _line([(0.15, 0.50)], 0.065, 0.065),
                                  *(_line([(x, 0.47), (x, 0.54)], 0.018, 0.014) for x in (0.54, 0.66, 0.78))])


def glow() -> dict:
    """A light with nothing to be seen of who carries it."""
    return _picture(19, [], [[*_line([(0.5, 0.5)], 0.46, 0.46, (246, 226, 130), 96), "mist", 1], [*_line([(0.5, 0.5)], 0.26, 0.26, (252, 240, 160), 190), "mist", 1], _dab(0.5, 0.5, 0.085, (255, 252, 226), 255)])


SNOW, SLATE = (238, 238, 240), (92, 98, 120)
DRAWINGS = {
    "mouse": mouse, "butterfly": butterfly, "beetle": beetle, "cricket": cricket, "bee": bee, "dragonfly": dragonfly, "glow": glow,
    "sparrow": lambda: _bird(FEATHER, BREAST, (132, 96, 72)), "sparrow_up": lambda: _flying(FEATHER, BREAST, True), "sparrow_down": lambda: _flying(FEATHER, BREAST, False),
    "finch": lambda: _bird(WHITE, WHITE, PALE), "finch_up": lambda: _flying(WHITE, WHITE, True), "finch_down": lambda: _flying(WHITE, WHITE, False),
    "bunting": lambda: _bird(SNOW, WHITE, (120, 114, 116)), "bunting_up": lambda: _flying(SNOW, WHITE, True), "bunting_down": lambda: _flying(SNOW, WHITE, False),
    "magpie": lambda: _bird((86, 88, 104), WHITE, (58, 60, 78), True), "magpie_up": lambda: _flying((86, 88, 104), WHITE, True), "magpie_down": lambda: _flying((86, 88, 104), WHITE, False),
    "swallow_up": lambda: _flying(SLATE, BREAST, True), "swallow_down": lambda: _flying(SLATE, BREAST, False),
}


def main() -> None:
    import build_strokes

    build_strokes.write("small", {name: make() for name, make in DRAWINGS.items()})
    build_strokes.edition()


if __name__ == "__main__":
    main()
