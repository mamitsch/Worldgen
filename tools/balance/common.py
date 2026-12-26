"""What the balance measurements share: paths, snapshots of parties, and small helpers.

The scripts are run from the root of the repository, ``python tools/balance/<script>.py``. They write to the directory
of ``--out`` (default ``out/balance``, which git ignores); ``career.py`` leaves the parties there that others load.
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

SNAP_LEVELS = tuple(range(2, 51))          # party levels at which ``career.py`` keeps a copy of the party


def parser(doc: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "out" / "balance", help="directory for results and snapshots")
    return ap


def snapshot_file(out: Path, seed: int, mode: str = "buy", members: int = 6) -> Path:
    return out / f"career_{mode}_{members}_{seed}.pkl"


def load_snapshots(out: Path, seed: int, mode: str = "buy", members: int = 6) -> dict[int, bytes]:
    """{party level: pickled party} as ``career.py`` left them."""
    path = snapshot_file(out, seed, mode, members)
    if not path.exists():
        sys.exit(f"{path} is missing: run tools/balance/career.py {seed} {mode} --members {members} first")
    return pickle.loads(path.read_bytes())


def party_at(snaps: dict[int, bytes], level: float):
    """A fresh, rested copy of the party whose level is nearest to ``level``."""
    party = pickle.loads(snaps[min(snaps, key=lambda k: abs(k - level))])
    refresh(party)
    return party


def refresh(party) -> None:
    for m in party.members:
        if not m.alive:
            m.revive(1)
        m.conditions.clear()
        m.rest()
        m.hp = m.max_hp


def across(work, jobs: list) -> list:
    """``work(*job)`` for every job, spread over the processors, results in order."""
    with ProcessPoolExecutor(max_workers=min(len(jobs), os.cpu_count() or 1)) as pool:
        return [f.result() for f in [pool.submit(work, *job) for job in jobs]]


def mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0
