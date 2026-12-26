"""The colours of the window: ink on paper, or the dark panels of the pixel look.

    from .look import C
    C.use(ink=True)
    screen.fill(C.PANEL)

The ink colours are painted on white; the window is multiplied by a sheet of paper at the end of each frame, see
``ink.paper``. Blood red belongs to the fight: outside of one, ``HP`` is a dusty rose, and warnings are rust.
"""
from __future__ import annotations

BLOOD = (150, 14, 22)

_DARK = dict(
    BG=(22, 20, 18), PANEL=(36, 32, 28), PANEL_HI=(58, 50, 40), HOVER=(46, 41, 35), WELL=(16, 14, 12), VOID=(10, 10, 14),
    BORDER=(96, 82, 62), TEXT=(228, 218, 198), DIM=(150, 140, 122), FAINT=(90, 84, 74), ACCENT=(222, 176, 84), FRAME=(222, 176, 84),
    HP=(178, 60, 50), STAMINA=(88, 150, 84), XP=(120, 110, 170), SCORE=(222, 176, 84), MAGIC=(130, 178, 226), CURSED=(206, 96, 150),
    WARN=(240, 130, 110), DEAR=(150, 70, 60), GRIM=(214, 96, 76), GOOD=(136, 190, 112), BLOOD=(222, 176, 84),
    PARTY=(250, 206, 84), QUEST=(240, 84, 60), REWARD=(255, 214, 92), KEEN=((232, 214, 96), (236, 142, 54), (222, 58, 48)), EDGE=(20, 14, 12),
    TIERS=((104, 158, 92), (166, 184, 88), (222, 204, 92), (234, 164, 62), (226, 112, 46), (200, 54, 44), (152, 30, 62), (104, 28, 104), (44, 14, 58)),
    REALM={"Fire": (212, 92, 48), "Water": (70, 128, 200), "Air": (150, 200, 214), "Earth": (140, 150, 78),
           "Mental": (176, 110, 200), "Divine": (228, 208, 130)})
_INK = dict(
    BG=(250, 250, 249), PANEL=(255, 255, 255), PANEL_HI=(224, 230, 236), HOVER=(240, 242, 243), WELL=(246, 245, 243), VOID=(255, 255, 255),
    BORDER=(120, 118, 120), TEXT=(30, 28, 36), DIM=(98, 95, 102), FAINT=(150, 147, 150), ACCENT=(58, 78, 118), FRAME=(34, 32, 40),
    HP=(214, 150, 152), STAMINA=(156, 188, 158), XP=(172, 168, 206), SCORE=(150, 172, 200), MAGIC=(66, 104, 156), CURSED=(136, 74, 128),
    WARN=(150, 88, 40), DEAR=(160, 108, 72), GRIM=(150, 88, 40), GOOD=(74, 122, 82), BLOOD=BLOOD,
    PARTY=(228, 184, 96), QUEST=(74, 98, 146), REWARD=(228, 184, 96), KEEN=((222, 204, 134), (214, 158, 104), (118, 74, 112)), EDGE=(34, 32, 40),
    TIERS=((190, 212, 176), (216, 222, 170), (240, 224, 162), (242, 202, 148), (230, 176, 144), (216, 158, 168), (184, 138, 174), (142, 118, 164), (92, 86, 118)),
    REALM={"Fire": (228, 172, 142), "Water": (142, 174, 212), "Air": (184, 212, 220), "Earth": (182, 188, 146),
           "Mental": (198, 170, 212), "Divine": (228, 212, 158)})


class Palette:
    """The colours in use, as attributes."""

    def __init__(self) -> None:
        self.use(False)

    def use(self, ink: bool) -> None:
        self.ink = ink
        vars(self).update(_INK if ink else _DARK)
        self._calm = self.HP

    def fight(self, on: bool) -> None:
        """In a fight the ink look turns to blood red."""
        self.HP = BLOOD if on and self.ink else self._calm


C = Palette()
