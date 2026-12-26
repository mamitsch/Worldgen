"""The realms of cultivation: what the world calls somebody of a level. Titles only, no rule goes by them."""
from __future__ import annotations

REALMS = ((1, "Qi Refining"), (10, "Foundation Establishment"), (20, "Golden Core"), (30, "Nascent Soul"),
          (40, "Spirit Severing"), (50, "Ascension"))
_STAGES = ("early", "middle", "late")


def realm_title(level: int) -> str:
    """"Golden Core, early stage" for level 21."""
    i = max((k for k, (start, _) in enumerate(REALMS) if level >= start), default=0)
    start, name = REALMS[i]
    if i == len(REALMS) - 1:
        return name
    span = REALMS[i + 1][0] - start
    return f"{name}, {_STAGES[max(0, level - start) * len(_STAGES) // span]} stage"
