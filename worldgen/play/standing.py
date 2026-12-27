"""What a standing between -100 and 100 is called. Shared by ``guards``, ``strongholds`` and ``reputation``."""
from __future__ import annotations

CLOSED = -50                    # at this standing and below nobody serves the party


def word(standing: float) -> str:
    s = round(standing)
    return "turned away" if s <= CLOSED else "disliked" if s <= -25 else "distrusted" if s < 0 else \
        "neutral" if s == 0 else "accepted" if s < 25 else "trusted" if s < 50 else "honoured" if s < 80 else "revered"
