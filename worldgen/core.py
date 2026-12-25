"""Deterministic randomness and coherent noise.

Everything random in the generator is derived from ``mix(seed, stage, coords...)``.
There is no global RNG state, so any part of the world (a tile, a chunk, a
deposit cell) can be regenerated on its own, in any order, on any machine.
"""
from __future__ import annotations

import random
import zlib

import numpy as np

_MASK = (1 << 64) - 1


def mix(*vals) -> int:
    """Stable 64-bit hash of ints/strings (SplitMix64-style finaliser)."""
    h = 0x9E3779B97F4A7C15
    for v in vals:
        if isinstance(v, str):
            v = zlib.crc32(v.encode("utf-8"))
        h = ((h ^ (int(v) & _MASK)) * 0xBF58476D1CE4E5B9) & _MASK
        h ^= h >> 31
        h = (h * 0x94D049BB133111EB) & _MASK
        h ^= h >> 29
    return h


def py_rng(*keys) -> random.Random:
    return random.Random(mix(*keys))


def np_rng(*keys) -> np.random.Generator:
    return np.random.default_rng(mix(*keys))


# ---------------------------------------------------------------- noise ----
_C1, _C2, _C3 = np.uint64(0x9E3779B97F4A7C15), np.uint64(0xC2B2AE3D27D4EB4F), np.uint64(0x165667B19E3779F9)
_M1, _M2 = np.uint64(0xFF51AFD7ED558CCD), np.uint64(0xC4CEB9FE1A85EC53)
_S33, _S11 = np.uint64(33), np.uint64(11)


def _lattice(ix, iy, iz, seed: int):
    """Hash integer lattice points to floats in [0, 1)."""
    return _finish((ix.astype(np.uint64) * _C1) ^ (iy.astype(np.uint64) * _C2) ^ (iz.astype(np.uint64) * _C3)
                   ^ np.uint64(seed & _MASK))


def _finish(h):
    """Scramble combined lattice hashes (an array of its own, changed in place) into floats in [0, 1)."""
    if not isinstance(h, np.ndarray):
        return _finish(np.array([h], dtype=np.uint64))[0]
    h ^= h >> _S33
    h *= _M1
    h ^= h >> _S33
    h *= _M2
    h ^= h >> _S33
    h >>= _S11
    return h.astype(np.float64) / float(1 << 53)


def noise3(x, y, z, seed: int, period_x: int | None = None):
    """Smooth value noise in [0, 1] at arbitrary (broadcastable) float coordinates.

    With ``period_x`` the noise repeats every ``period_x`` lattice cells along x,
    which is what makes the voxel detail seamless across the planet's date line.

    Each axis is worked out in its own shape and only combined at the end, so
    coordinates that vary along one axis only (or not at all) cost next to nothing.
    """
    x, y, z = np.asarray(x, float), np.asarray(y, float), np.asarray(z, float)
    shape = np.broadcast_shapes(x.shape, y.shape, z.shape)
    if len(shape) == 3 and x.size == shape[0] and y.size == shape[1] and z.size == shape[2]:
        return _noise_box(x.ravel(), y.ravel(), z.ravel(), seed, period_x)
    wx, hx = _corners(x, _C1, period_x)
    wy, hy = _corners(y, _C2)
    wz, hz = _corners(z, _C3)
    seed = np.uint64(seed & _MASK)
    out = 0.0
    for k in (0, 1):
        for j in (0, 1):
            hyz = hy[j] ^ hz[k] ^ seed
            for i in (0, 1):
                out = out + wx[i] * wy[j] * wz[k] * _finish(hx[i] ^ hyz)
    return out.reshape(shape)


def _noise_box(x, y, z, seed: int, period_x: int | None = None):
    """``noise3`` on the box spanned by three axes: every lattice point is hashed once and then looked up.

    The sums run in the same order as in ``noise3``, so both give the same bits.
    """
    x0, y0, z0 = np.floor(x), np.floor(y), np.floor(z)
    fx, fy, fz = x - x0, y - y0, z - z0
    sx, sy, sz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    ix, iy, iz = x0.astype(np.int64), y0.astype(np.int64), z0.astype(np.int64)
    ax, ay, az = (np.arange(i.min(), i.max() + 2) for i in (ix, iy, iz))
    points = ax if period_x is None else ax % period_x
    table = _lattice(points[:, None, None], ay[None, :, None], az[None, None, :], seed)
    ix, iy, iz = ix - ax[0], iy - ay[0], iz - az[0]
    out = np.zeros((len(x), len(y), len(z)))
    for dz, wz in ((0, 1 - sz), (1, sz)):
        layer = table.take(iz + dz, axis=2)
        for dy, wy in ((0, 1 - sy), (1, sy)):
            rows = layer.take(iy + dy, axis=1)
            for dx, wx in ((0, 1 - sx), (1, sx)):
                term = (wx[:, None] * wy[None, :])[:, :, None] * wz
                term *= rows.take(ix + dx, axis=0)
                out += term
    return out


def _corners(v, factor, period: int | None = None):
    """For the lattice points below and above each coordinate: smooth weights and the axis' share of the hash."""
    v = np.atleast_1d(v)
    v0 = np.floor(v)
    f, i = v - v0, v0.astype(np.int64)
    s = f * f * (3 - 2 * f)
    lattice = (i, i + 1) if period is None else (i % period, (i + 1) % period)
    return (1 - s, s), [n.astype(np.uint64) * factor for n in lattice]


def fbm(x, y, z, seed: int, octaves: int = 4, gain: float = 0.5, lacunarity: float = 2.0, period_x: int | None = None):
    """Fractal sum of value noise, normalised to roughly [0, 1] (lacunarity must stay 2 with period_x)."""
    total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * noise3(np.asarray(x) * freq, np.asarray(y) * freq, np.asarray(z) * freq, mix(seed, o),
                                     None if period_x is None else int(period_x * freq))
        norm += amp
        amp *= gain
        freq *= lacunarity
    return total / norm


def grid_fbm(height: int, width: int, seed: int, cells: float = 6.0, octaves: int = 5, wrap_x: bool = False):
    """fBm sampled on the tile grid; ``cells`` = number of base noise cells across the map.

    With ``wrap_x`` the grid is sampled on a cylinder in 3D noise space, so the
    west and east edges match without a seam.
    """
    yy, xx = np.mgrid[0:height, 0:width].astype(float)
    s = cells / max(height, width)
    if not wrap_x:
        return fbm(xx * s, yy * s, 0.0, seed, octaves)
    radius = width * s / (2 * np.pi)
    theta = 2 * np.pi * xx / width
    return fbm(radius * np.cos(theta) + 1000.0, yy * s, radius * np.sin(theta) + 1000.0, seed, octaves)


def pad_grid(a: np.ndarray, n: int, wrap_x: bool, fill=None) -> np.ndarray:
    """Pad a tile grid by n cells: x wraps on a planet; open edges repeat or take ``fill``."""
    kw = {"mode": "edge"} if fill is None else {"mode": "constant", "constant_values": fill}
    a = np.pad(a, ((n, n), (0, 0)), **kw)
    return np.pad(a, ((0, 0), (n, n)), mode="wrap") if wrap_x else np.pad(a, ((0, 0), (n, n)), **kw)


def distance_to(mask: np.ndarray, wrap_x: bool, limit: int = 64) -> np.ndarray:
    """Tile distance (4-neighbour steps, capped at ``limit``) from every tile to the nearest tile in ``mask``."""
    d = np.where(mask, 0.0, float(limit))
    for _ in range(limit):
        p = pad_grid(d, 1, wrap_x)
        n = np.minimum(np.minimum(p[:-2, 1:-1], p[2:, 1:-1]), np.minimum(p[1:-1, :-2], p[1:-1, 2:])) + 1.0
        new = np.minimum(d, n)
        if np.array_equal(new, d):
            break
        d = new
    return d


def wrap_delta(d, width: int, wrap_x: bool):
    """Shortest signed x-distance on the cylinder."""
    return (d + width / 2) % width - width / 2 if wrap_x else d


def blur(a: np.ndarray, passes: int = 1, wrap_x: bool = False) -> np.ndarray:
    """Repeated 3x3 box blur (approximates a Gaussian); open edges are clamped."""
    a = a.astype(float)
    for _ in range(max(0, int(passes))):
        p = pad_grid(a, 1, wrap_x)
        p = (p[:-2] + p[1:-1] + p[2:]) / 3.0
        a = (p[:, :-2] + p[:, 1:-1] + p[:, 2:]) / 3.0
    return a


def normalize(a: np.ndarray) -> np.ndarray:
    lo, hi = float(a.min()), float(a.max())
    return (a - lo) / (hi - lo) if hi > lo else np.zeros_like(a, dtype=float)


def components(mask_or_labels: np.ndarray, by_value: bool = False, wrap_x: bool = False):
    """4-connected components. Returns (labels[H,W] int32, list of tile lists).

    With ``by_value`` the input is an integer array and components are maximal
    connected areas of equal value; otherwise it is a boolean mask.
    """
    H, W = mask_or_labels.shape
    src = mask_or_labels
    labels = np.full((H, W), -1, dtype=np.int32)
    comps: list[list[tuple[int, int]]] = []
    for y in range(H):
        for x in range(W):
            if labels[y, x] != -1 or (not by_value and not src[y, x]):
                continue
            val = src[y, x]
            cid = len(comps)
            labels[y, x] = cid
            stack, tiles = [(y, x)], []
            while stack:
                cy, cx = stack.pop()
                tiles.append((cx, cy))
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if wrap_x:
                        nx %= W
                    if 0 <= ny < H and 0 <= nx < W and labels[ny, nx] == -1 and src[ny, nx] == val:
                        labels[ny, nx] = cid
                        stack.append((ny, nx))
            comps.append(tiles)
    return labels, comps
