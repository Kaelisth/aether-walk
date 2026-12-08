#!/usr/bin/env python3
"""Greybox previews of the Cairn Reach heightfield.

Reads ContentSource/dem/cairn_reach.r16 and cairn_reach.json. Writes six
1920x1080 PNGs under Docs/previews and a single-file browser walkthrough at
Tools/terrain_preview.html. Does not touch Unreal assets or C++.

Shading normals are blurred so the authored ribbing does not read as a grid.
The ray still hits the real height, plus a water cap for the tarn, the river
and the sea. Optional --width/--height only changes the preview resolution.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DEM = ROOT / "ContentSource" / "dem" / "cairn_reach.r16"
META = ROOT / "ContentSource" / "dem" / "cairn_reach.json"
OUT = ROOT / "Docs" / "previews"
HTML = ROOT / "Tools" / "terrain_preview.html"
W, H = 1920, 1080
FONT = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"

BIOMES = (
    ("alpine", "冰斗", 0.00, 0.20, (186, 198, 176)),
    ("glacial", "融水", 0.20, 0.40, (168, 188, 196)),
    ("canyon", "峡谷", 0.40, 0.62, (176, 160, 142)),
    ("meadow", "草甸", 0.62, 0.84, (168, 176, 120)),
    ("coast", "海岸", 0.84, 1.00, (150, 168, 176)),
)


def load_height():
    meta = json.loads(META.read_text(encoding="utf-8"))
    width = int(meta["width"])
    height = int(meta["height"])
    raw = np.fromfile(DEM, dtype="<u2")
    if raw.size != width * height:
        raise SystemExit(f"{DEM} has {raw.size} samples, expected {width * height}")
    z_cm = (raw.astype(np.float32) - np.float32(meta["raw_midpoint"])) * (
        np.float32(meta["z_scale_cm"]) / np.float32(128.0)
    )
    z_m = (z_cm / 100.0).reshape(height, width)
    span_x = float(meta["world_size_x_cm"]) / 100.0
    span_y = float(meta["world_size_y_cm"]) / 100.0
    return z_m, span_x, span_y


def sun_to(hours: float) -> np.ndarray:
    """Direction toward the sun, matching ACairnAtmosphereController at yaw 0."""
    solar = min(1.0, max(0.0, (hours - 6.0) / 12.0))
    pitch = math.radians(-180.0 * solar)
    forward = np.array([math.cos(pitch), 0.0, math.sin(pitch)], np.float32)
    to_sun = -forward
    return to_sun / np.linalg.norm(to_sun)


def box_blur(grid: np.ndarray, radius: int) -> np.ndarray:
    if radius < 1:
        return grid.astype(np.float32, copy=False)

    def along_last(a: np.ndarray, r: int) -> np.ndarray:
        pad = np.pad(a, ((0, 0), (r, r)), mode="edge")
        c = np.empty((a.shape[0], pad.shape[1] + 1), np.float64)
        c[:, 0] = 0.0
        np.cumsum(pad, axis=1, out=c[:, 1:])
        window = 2 * r
        total = c[:, window : window + a.shape[1]] - c[:, : a.shape[1]]
        return (total / window).astype(np.float32)

    blurred = along_last(grid, radius)
    return along_last(blurred.T, radius).T


def smooth_height(z: np.ndarray, radius: int = 36, passes: int = 3) -> np.ndarray:
    out = z
    for _ in range(passes):
        out = box_blur(out, radius)
    return out


def max_pool(grid: np.ndarray, factor: int = 4) -> np.ndarray:
    height, width = grid.shape
    height = height // factor * factor
    width = width // factor * factor
    view = grid[:height, :width].reshape(height // factor, factor, width // factor, factor)
    return view.max(axis=(1, 3)).astype(np.float32)


def normals_from(z: np.ndarray, span_x: float, span_y: float) -> np.ndarray:
    dy = span_y / (z.shape[0] - 1)
    dx = span_x / (z.shape[1] - 1)
    dz_dy, dz_dx = np.gradient(z, dy, dx)
    n = np.empty(z.shape + (3,), np.float32)
    n[..., 0] = -dz_dx
    n[..., 1] = -dz_dy
    n[..., 2] = 1.0
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    return n


def sample(grid: np.ndarray, x_m, y_m, span_x: float, span_y: float):
    gy = (grid.shape[0] - 1) * np.clip(y_m / span_y, 0.0, 1.0)
    gx = (grid.shape[1] - 1) * np.clip(x_m / span_x, 0.0, 1.0)
    y0 = np.floor(gy).astype(np.int32)
    x0 = np.floor(gx).astype(np.int32)
    y1 = np.minimum(y0 + 1, grid.shape[0] - 1)
    x1 = np.minimum(x0 + 1, grid.shape[1] - 1)
    ty = (gy - y0).astype(np.float32)
    tx = (gx - x0).astype(np.float32)
    if grid.ndim == 3:
        tx = tx[..., None]
        ty = ty[..., None]
    a = grid[y0, x0]
    b = grid[y0, x1]
    c = grid[y1, x0]
    d = grid[y1, x1]
    return a * (1 - tx) * (1 - ty) + b * tx * (1 - ty) + c * (1 - tx) * ty + d * tx * ty


def build_surface(z: np.ndarray, span_x: float, span_y: float, guide: np.ndarray):
    """Terrain plus water caps: tarn (bed + 40 m), a narrow river, sea at 0 m."""
    rows, cols = z.shape
    surface = z.copy()
    thal_row = np.argmin(guide, axis=0)
    thal_h = z[thal_row, np.arange(cols)]
    below = np.flatnonzero(thal_h <= 0.45)
    shore_col = int(below[0]) if below.size else cols - 1
    surface[:, shore_col:] = np.maximum(z[:, shore_col:], 0.0)

    a = int(round(0.06 * (cols - 1)))
    b = int(round(0.19 * (cols - 1)))
    window = z[:, a:b]
    tr, tc = np.unravel_index(int(np.argmin(window)), window.shape)
    tc += a
    bottom = float(z[tr, tc])
    level = bottom + 40.0
    surface[:, a:b] = np.maximum(surface[:, a:b], np.float32(level))

    dy = span_y / (rows - 1)
    half = max(1, int(round(11.0 / dy)))
    rows_i = np.arange(rows)[:, None]
    near = np.abs(rows_i - thal_row[None, :]) <= half
    bed = thal_h[None, :]
    channel = near & (z < bed + 1.15)
    channel[:, :b] = False
    channel[:, shore_col:] = False
    cap = np.where(channel, bed + np.float32(0.35), np.float32(-1.0e6))
    surface = np.maximum(surface, cap)

    shore_x = shore_col / (cols - 1) * span_x
    tarn_x = tc / (cols - 1) * span_x
    tarn_y = tr / (rows - 1) * span_y
    yy = (np.arange(rows) - tr) * dy
    xx = (np.arange(a, b) - tc) * (span_x / (cols - 1))
    dist = np.hypot(yy[:, None], xx[None, :])
    wet = z[:, a:b] < level
    radius = float(dist[wet].max()) if np.any(wet) else 120.0
    facts = {
        "shore_x": round(shore_x, 1),
        "tarn_x": round(tarn_x, 1),
        "tarn_y": round(tarn_y, 1),
        "tarn_z": round(level, 2),
        "tarn_r": round(radius, 1),
    }
    return surface.astype(np.float32), facts


def surface_color(elev, slope_deg, normal_north, water):
    rock = np.array([0.34, 0.32, 0.28], np.float32)
    moss = np.array([0.16, 0.26, 0.13], np.float32)
    grass = np.array([0.22, 0.32, 0.13], np.float32)
    dry = np.array([0.38, 0.34, 0.18], np.float32)
    fell = np.array([0.40, 0.36, 0.26], np.float32)
    sand = np.array([0.55, 0.48, 0.32], np.float32)
    snow = np.array([0.86, 0.88, 0.90], np.float32)
    sea = np.array([0.08, 0.20, 0.22], np.float32)
    color = np.broadcast_to(rock, elev.shape + (3,)).copy()
    grass_w = np.clip((28.0 - slope_deg) / 18.0, 0.0, 1.0) * np.clip((elev - 8.0) / 40.0, 0.0, 1.0)
    grass_w *= np.clip((220.0 - elev) / 80.0, 0.0, 1.0)
    color = color * (1 - grass_w[..., None]) + grass * grass_w[..., None]
    dry_w = np.clip((18.0 - slope_deg) / 12.0, 0.0, 1.0) * np.clip((elev - 40.0) / 30.0, 0.0, 1.0)
    dry_w *= np.clip((140.0 - elev) / 50.0, 0.0, 1.0) * (1.0 - grass_w)
    color = color * (1 - dry_w[..., None]) + dry * dry_w[..., None]
    fell_w = np.clip((16.0 - slope_deg) / 12.0, 0.0, 1.0) * np.clip((elev - 180.0) / 70.0, 0.0, 1.0)
    fell_w *= np.clip((540.0 - elev) / 80.0, 0.0, 1.0)
    color = color * (1 - fell_w[..., None]) + fell * fell_w[..., None]
    moss_w = np.clip((slope_deg - 34.0) / 12.0, 0.0, 1.0) * np.clip((78.0 - slope_deg) / 12.0, 0.0, 1.0)
    moss_w *= np.clip((normal_north - 0.12) / 0.35, 0.0, 1.0)
    color = color * (1 - moss_w[..., None]) + moss * moss_w[..., None]
    snow_w = np.clip((elev - 560.0) / 35.0, 0.0, 1.0) * np.clip((34.0 - slope_deg) / 14.0, 0.0, 1.0)
    snow_w *= np.clip((0.35 - normal_north) / 0.55, 0.0, 1.0)
    color = color * (1 - snow_w[..., None]) + snow * snow_w[..., None]
    beach = (elev > -1.0) & (elev < 9.0) & (slope_deg < 22.0) & ~water
    color = np.where(beach[..., None], sand, color)
    color = np.where(water[..., None], sea, color)
    return np.clip(color, 0.0, 1.0)


def shade(color, normal, to_sun, fog):
    ndotl = np.clip((normal * to_sun).sum(axis=-1), 0.0, 1.0)
    sky = 0.18 + 0.10 * np.clip(normal[..., 2], 0.0, 1.0)
    sun = np.array([1.0, 0.95, 0.86], np.float32)
    wrap = np.clip(ndotl * 0.85 + 0.15, 0.0, 1.0)
    lit = color * (sky[..., None] + wrap[..., None] * 1.05 * sun)
    haze = np.array([0.74, 0.78, 0.80], np.float32)
    return np.clip(lit * (1 - fog[..., None]) + haze * fog[..., None], 0.0, 1.0)


def to_srgb(linear):
    return (np.clip(linear, 0.0, 1.0) ** (1.0 / 2.2) * 255.0).astype(np.uint8)


def thalweg_polyline(z, span_x, span_y, stride=16):
    idx = np.argmin(z, axis=0)
    xs = np.linspace(0.0, span_x, z.shape[1])
    ys = idx / (z.shape[0] - 1) * span_y
    zs = z[idx, np.arange(z.shape[1])]
    return xs[::stride], ys[::stride], zs[::stride]


def meters(z, span_x, span_y, col, row):
    x = col / (z.shape[1] - 1) * span_x
    y = row / (z.shape[0] - 1) * span_y
    return float(x), float(y), float(z[row, col])


def column_row(z, span_x, span_y, x_m, y_m):
    col = int(np.clip(round(x_m / span_x * (z.shape[1] - 1)), 0, z.shape[1] - 1))
    row = int(np.clip(round(y_m / span_y * (z.shape[0] - 1)), 0, z.shape[0] - 1))
    return col, row


def stand(z, span_x, span_y, x_m, y_m, look_x, look_y, look_z):
    col, row = column_row(z, span_x, span_y, x_m, y_m)
    ground = float(z[row, col])
    eye = np.array([x_m, y_m, ground + 1.7], np.float32)
    target = np.array([look_x, look_y, look_z], np.float32)
    return eye, target


def views(z, span_x, span_y, guide: np.ndarray):
    rows, cols = z.shape
    dx = span_x / (cols - 1)
    dy = span_y / (rows - 1)

    def u_col(u):
        return int(np.clip(round(u * (cols - 1)), 0, cols - 1))

    shots = []
    a, b = u_col(0.06), u_col(0.19)
    tr, tc = np.unravel_index(int(np.argmin(z[:, a:b])), z[:, a:b].shape)
    tc += a
    tarn_x, tarn_y, bottom = meters(z, span_x, span_y, tc, tr)
    level = bottom + 40.0
    shore = tr
    for r in range(tr, 1, -1):
        if z[r, tc] > level + 2.0:
            shore = r
            break
    stand_row = max(1, shore - int(round(28.0 / dy)))
    x, y, _h = meters(z, span_x, span_y, tc, stand_row)
    look_x = max(40.0, tarn_x - 160.0)
    look_y = min(span_y - 50.0, tarn_y + 700.0)
    lc, lr = column_row(z, span_x, span_y, look_x, look_y)
    eye, target = stand(z, span_x, span_y, x, y, look_x, look_y, float(z[lr, lc]) + 8.0)
    shots.append(("01_alpine_cirque.png", "冰斗 · 南岸看向北壁", eye, target))

    col = u_col(0.29)
    row = int(np.argmin(guide[:, col]))
    bank = int(np.clip(row + int(round(48.0 / dy)), 0, rows - 1))
    x, y, _h = meters(z, span_x, span_y, col, bank)
    look_col = u_col(0.39)
    look_row = int(np.argmin(guide[:, look_col]))
    lx, ly, lz = meters(z, span_x, span_y, look_col, look_row)
    eye, target = stand(z, span_x, span_y, x, y, lx, ly, lz + 16.0)
    shots.append(("02_glacial_outwash.png", "融水 · 河滩向下游", eye, target))

    col = u_col(0.51)
    row = int(np.argmin(guide[:, col]))
    floor_h = float(guide[row, col])
    talus = row
    for r in range(row, 1, -1):
        if guide[r, col] > floor_h + 36.0:
            talus = r
            break
    x, y, _h = meters(z, span_x, span_y, col, talus)
    look_col = u_col(0.60)
    look_row = int(np.argmin(guide[:, look_col]))
    lx, ly, lz = meters(z, span_x, span_y, look_col, look_row)
    eye, target = stand(z, span_x, span_y, x, y, lx, min(span_y - 30.0, ly + 60.0), lz + 4.0)
    shots.append(("03_basalt_canyon.png", "峡谷 · 南坡望下游", eye, target))

    ka, kb = u_col(0.70), u_col(0.78)
    r0, r1 = int(rows * 0.42), int(rows * 0.72)
    bump = guide - box_blur(guide, 64)
    band = bump[r0:r1, ka:kb]
    kr, kc = np.unravel_index(int(np.argmax(band)), band.shape)
    kr += r0
    kc += ka
    kx, ky, kz = meters(z, span_x, span_y, kc, kr)
    cam_col = max(1, kc - int(round(280.0 / dx)))
    cam_row = int(np.clip(kr - int(round(160.0 / dy)), 0, rows - 1))
    x, y, _h = meters(z, span_x, span_y, cam_col, cam_row)
    eye, target = stand(z, span_x, span_y, x, y, kx, ky, kz + 2.0)
    shots.append(("04_wind_meadow.png", "草甸 · 看向东侧小丘", eye, target))

    # The scarp falls steeper than a 75° view from the lip can take in.
    # Stand on the platform below and look back up the face.
    y_row = int(np.clip(round(0.48 * (rows - 1)), 0, rows - 1))
    step = max(1, int(round(28.0 / dx)))
    c0, c1 = u_col(0.87), u_col(0.93)
    strip = z[y_row, c0 : c1 - step] - z[y_row, c0 + step : c1]
    lip = c0 + int(np.argmax(strip))
    beach = min(cols - 2, lip + int(round(180.0 / dx)))
    for c in range(lip, min(cols - 2, lip + int(round(260.0 / dx)))):
        if z[y_row, c] < 6.5:
            beach = min(cols - 2, c + int(round(18.0 / dx)))
            break
    x, y, ground = meters(z, span_x, span_y, beach, y_row)
    look_row = int(np.clip(y_row + int(round(340.0 / dy)), 0, rows - 1))
    lx, ly, crest_z = meters(z, span_x, span_y, max(1, lip - int(round(12.0 / dx))), look_row)
    eye, target = stand(z, span_x, span_y, x, y, lx, ly, ground + 0.62 * (crest_z - ground))
    shots.append(("05_coastal_cliffs.png", "海岸 · 滩头回看崖壁", eye, target))
    return shots


def raymarch(surface, coarse, span_x, span_y, eye, target):
    forward = target - eye
    forward = forward / np.linalg.norm(forward)
    up = np.array([0.0, 0.0, 1.0], np.float32)
    right = np.cross(forward, up)
    right = right / np.linalg.norm(right)
    cam_up = np.cross(right, forward)
    half_w = math.tan(math.radians(75.0) * 0.5)
    half_h = half_w * (H / W)
    xs = (np.arange(W, dtype=np.float32) + 0.5) / W * 2.0 - 1.0
    ys = 1.0 - (np.arange(H, dtype=np.float32) + 0.5) / H * 2.0
    sx, sy = np.meshgrid(xs, ys)
    direction = (
        forward[None, None, :]
        + right[None, None, :] * (sx * half_w)[..., None]
        + cam_up[None, None, :] * (sy * half_h)[..., None]
    )
    direction /= np.maximum(np.linalg.norm(direction, axis=2, keepdims=True), 1e-6)
    ox, oy, oz = (np.float32(v) for v in eye)
    dx, dy, dz = direction[..., 0], direction[..., 1], direction[..., 2]
    t = np.full((H, W), 1.2, np.float32)
    hit = np.zeros((H, W), np.bool_)
    alive = np.ones((H, W), np.bool_)
    for _ in range(280):
        px = ox + dx * t
        py = oy + dy * t
        inside = alive & (px >= 0) & (px <= span_x) & (py >= 0) & (py <= span_y)
        height = sample(coarse, px, py, span_x, span_y)
        pz = oz + dz * t
        gap = pz - height
        struck = inside & (gap < 0.6)
        hit |= struck
        alive &= ~struck
        alive &= (px > -40) & (px < span_x + 40) & (py > -40) & (py < span_y + 40)
        step = np.clip(np.abs(gap) * np.float32(0.55), 1.0, 24.0)
        t = np.where(alive, t + step, t)
        if not alive.any():
            break
    lo = np.maximum(t - 24.0, 0.3)
    hi = t
    refine = hit.copy()
    for _ in range(8):
        mid = (lo + hi) * 0.5
        px = ox + dx * mid
        py = oy + dy * mid
        pz = oz + dz * mid
        height = sample(surface, px, py, span_x, span_y)
        under = refine & (pz <= height)
        hi = np.where(under, mid, hi)
        lo = np.where(under, lo, mid)
    t = np.where(hit, hi, t)
    px = ox + dx * t
    py = oy + dy * t
    return px, py, t, hit, direction


def render_perspective(z, surface, coarse, nrm, span_x, span_y, eye, target, to_sun):
    px, py, dist, hit, direction = raymarch(surface, coarse, span_x, span_y, eye, target)
    elev = sample(z, px, py, span_x, span_y)
    cap = sample(surface, px, py, span_x, span_y)
    water = hit & (cap > elev + 0.18)
    normal = sample(nrm, px, py, span_x, span_y)
    up = np.zeros_like(normal)
    up[..., 2] = 1.0
    normal = np.where(water[..., None], up, normal)
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-6)
    slope = np.degrees(np.arccos(np.clip(normal[..., 2], -1.0, 1.0)))
    color = surface_color(elev, slope, normal[..., 1], water)
    ndv = np.clip(-(direction * normal).sum(axis=-1), 0.0, 1.0)
    fres = 0.03 + 0.42 * (1.0 - ndv) ** 3
    glaze = np.array([0.62, 0.72, 0.74], np.float32)
    color = np.where(water[..., None], color * (1 - fres[..., None]) + glaze * fres[..., None], color)
    tau = 0.0011 * dist * np.exp(-np.clip(np.where(water, cap, elev), 0.0, None) / 140.0)
    fog = np.where(hit, 1.0 - np.exp(-tau), 1.0)
    lit = shade(color, normal, to_sun, fog)
    up_amt = np.clip(direction[..., 2] * 0.5 + 0.5, 0.0, 1.0)
    sky = np.empty((H, W, 3), np.float32)
    sky[..., 0] = 0.55 + 0.14 * (1.0 - up_amt)
    sky[..., 1] = 0.64 + 0.08 * (1.0 - up_amt)
    sky[..., 2] = 0.72 + 0.02 * up_amt
    rgb = np.where(hit[..., None], lit, sky)
    print(f"  hit {float(hit.mean()):.0%}  water {float(water.mean()):.0%}")
    return to_srgb(rgb)


def font(size):
    return ImageFont.truetype(FONT, max(11, int(round(size * W / 1920))))


def px(value, axis):
    scale = W / 1920.0 if axis == "x" else H / 1080.0
    return int(round(value * scale))


def bin_mean(grid, out_h, out_w):
    y_idx = np.minimum((np.arange(grid.shape[0]) * out_h // grid.shape[0]), out_h - 1)
    x_idx = np.minimum((np.arange(grid.shape[1]) * out_w // grid.shape[1]), out_w - 1)
    bins = (y_idx[:, None] * out_w + x_idx[None, :]).ravel()
    total = np.bincount(bins, weights=grid.ravel().astype(np.float64), minlength=out_h * out_w)
    count = np.bincount(bins, minlength=out_h * out_w)
    return (total / np.maximum(count, 1)).reshape(out_h, out_w).astype(np.float32)


def draw_overview(z, line_z, water_mask, nrm, span_x, span_y, to_sun, cameras):
    canvas = Image.new("RGB", (W, H), (18, 20, 22))
    draw = ImageDraw.Draw(canvas)
    draw.text((px(48, "x"), px(28, "y")), "Cairn Reach", font=font(42), fill=(232, 228, 214))
    draw.text(
        (px(48, "x"), px(78, "y")),
        "8 km × 2 km  ·  08:00 山体阴影  ·  构图预览，不是虚幻成片",
        font=font(22),
        fill=(180, 186, 184),
    )
    map_w, map_h = px(1760, "x"), px(430, "y")
    origin = (px(80, "x"), px(150, "y"))
    small = bin_mean(z, map_h, map_w)
    sn = np.stack([bin_mean(nrm[..., channel], map_h, map_w) for channel in range(3)], axis=2)
    sn /= np.maximum(np.linalg.norm(sn, axis=2, keepdims=True), 1e-6)
    slope = np.degrees(np.arccos(np.clip(sn[..., 2], -1.0, 1.0)))
    water = bin_mean(water_mask.astype(np.float32), map_h, map_w) > 0.45
    color = surface_color(small, slope, sn[..., 1], water)
    ndotl = np.clip((sn * to_sun).sum(-1), 0.0, 1.0)
    lit = color * (0.28 + ndotl * 0.85)[..., None]
    u = np.linspace(0, 1, lit.shape[1], dtype=np.float32)[None, :]
    haze = np.array([0.70, 0.74, 0.75], np.float32)
    lit = lit * (1 - 0.18 * u[..., None]) + haze * (0.18 * u[..., None])
    img = Image.fromarray(to_srgb(lit), "RGB").resize((map_w, map_h), Image.Resampling.BILINEAR)
    canvas.paste(img, origin)

    def to_px(x_m, y_m):
        sx = origin[0] + x_m / span_x * map_w
        sy = origin[1] + (1.0 - y_m / span_y) * map_h
        return sx, sy

    xs, ys, zs = thalweg_polyline(line_z, span_x, span_y, 8)
    river = [to_px(x, y) for x, y, h in zip(xs, ys, zs) if h < 8 or x < span_x * 0.93]
    if len(river) > 2:
        draw.line(river, fill=(120, 186, 196), width=2)
    smooth = np.convolve(ys, np.ones(21) / 21.0, mode="same")
    route = []
    for x, y, h in zip(xs, smooth, zs):
        if h < 2.0:
            continue
        yy = min(span_y - 30.0, max(30.0, y + 45.0))
        route.append(to_px(x, yy))
    if len(route) > 2:
        draw.line(route, fill=(232, 214, 150), width=2)
    shore_x = span_x * 0.93
    for x, y, h in zip(xs, ys, zs):
        if h <= 0.5:
            shore_x = x
            break
    a = to_px(shore_x, 40)
    b = to_px(shore_x, span_y - 40)
    draw.line([a, b], fill=(190, 206, 204), width=2)

    for _key, label, u0, u1, _rgb in BIOMES:
        x0, _ = to_px(u0 * span_x, 0)
        x1, _ = to_px(u1 * span_x, 0)
        draw.line([(x0, origin[1]), (x0, origin[1] + map_h)], fill=(40, 44, 46), width=1)
        draw.text(((x0 + x1) / 2 - px(24, "x"), origin[1] + px(8, "y")), label, font=font(20), fill=(248, 244, 232))
    for _name, title, eye, _target in cameras:
        sx, sy = to_px(float(eye[0]), float(eye[1]))
        r = 7
        draw.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(232, 120, 70), outline=(20, 16, 12))
        draw.text((sx + 10, sy - 12), title.split("·")[0].strip(), font=font(16), fill=(255, 236, 220))

    legend_y = origin[1] + map_h + px(28, "y")
    draw.text((px(80, "x"), legend_y), "淡黄线  建议步行（河谷北岸）", font=font(20), fill=(232, 214, 150))
    draw.text((px(460, "x"), legend_y), "青线  谷线 / 河道", font=font(20), fill=(140, 186, 194))
    draw.text((px(760, "x"), legend_y), "竖线  海岸，海平面 0 m", font=font(20), fill=(190, 206, 204))
    draw.text((px(1120, "x"), legend_y), "橙点  五张透视的机位", font=font(20), fill=(232, 140, 96))
    nx, ny = to_px(span_x - 180, span_y - 80)
    draw.polygon([(nx, ny - 28), (nx - 8, ny), (nx + 8, ny)], fill=(232, 228, 214))
    draw.line([(nx, ny), (nx, ny + 26)], fill=(232, 228, 214), width=2)
    draw.text((nx - 10, ny + 30), "北", font=font(18), fill=(232, 228, 214))
    return canvas


def caption(image: np.ndarray, title: str, eye: np.ndarray) -> Image.Image:
    pic = Image.fromarray(image, "RGB")
    bar_h = max(36, px(64, "y"))
    veil = Image.new("RGBA", (W, bar_h), (12, 14, 16, 150))
    pic.paste(Image.alpha_composite(Image.new("RGBA", (W, bar_h), (0, 0, 0, 0)), veil), (0, H - bar_h), veil)
    pen = ImageDraw.Draw(pic)
    pen.text((px(28, "x"), H - bar_h + px(16, "y")), title, font=font(22), fill=(236, 232, 220))
    pen.text(
        (W - px(560, "x"), H - bar_h + px(18, "y")),
        f"眼高 1.7 m   {eye[0] / 1000:.2f} km E   {eye[1] / 1000:.2f} km N   {eye[2]:.0f} m",
        font=font(18),
        fill=(196, 200, 196),
    )
    return pic


def write_html(z, span_x, span_y, cameras, facts):
    nx, ny = 512, 128
    small = z[np.linspace(0, z.shape[0] - 1, ny).astype(int)][:, np.linspace(0, z.shape[1] - 1, nx).astype(int)]
    # Decimetres fit the 786 m crest in int16. Centimetres overflow past 327 m.
    dm = np.round(np.clip(small * 10.0, -32767, 32767)).astype("<i2")
    payload = base64.b64encode(dm.tobytes()).decode("ascii")
    spots = []
    for _file, title, eye, target in cameras:
        forward = target - eye
        yaw = math.degrees(math.atan2(float(forward[1]), float(forward[0])))
        spots.append(
            {
                "name": title.split("·")[0].strip(),
                "x": round(float(eye[0]), 1),
                "y": round(float(eye[1]), 1),
                "yaw": round(yaw, 1),
            }
        )
    html = HTML_TEMPLATE
    html = html.replace("__B64__", payload)
    html = html.replace("__SPOTS__", json.dumps(spots, ensure_ascii=False))
    html = html.replace("__SPANX__", f"{span_x:.1f}").replace("__SPANY__", f"{span_y:.1f}")
    html = html.replace("__NX__", str(nx)).replace("__NY__", str(ny))
    html = html.replace("__SHORE__", f"{facts['shore_x']:.1f}")
    html = html.replace("__TARNX__", f"{facts['tarn_x']:.1f}")
    html = html.replace("__TARNY__", f"{facts['tarn_y']:.1f}")
    html = html.replace("__TARNZ__", f"{facts['tarn_z']:.2f}")
    html = html.replace("__TARNR__", f"{facts['tarn_r']:.1f}")
    HTML.write_text(html, encoding="utf-8")
    print(f"wrote {HTML.relative_to(ROOT)} ({HTML.stat().st_size} bytes)")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8" />
<title>Cairn Reach greybox</title>
<style>
  html, body { margin: 0; height: 100%; background: #121416; color: #e6e2d4; font-family: "Segoe UI", "PingFang SC", sans-serif; overflow: hidden; }
  canvas { display: block; width: 100%; height: 100%; }
  #hud { position: fixed; left: 16px; top: 16px; width: min(320px, calc(100vw - 32px)); padding: 14px 16px; background: rgba(14,16,18,.78); border-radius: 8px; }
  h1 { font-size: 18px; font-weight: 500; margin: 0 0 8px; }
  p, label { font-size: 13px; line-height: 1.45; margin: 6px 0; color: #c8ccc8; }
  button { margin: 4px 6px 0 0; padding: 6px 10px; background: #2a3032; color: #eee8d8; border: 0; border-radius: 4px; cursor: pointer; }
  button:hover { background: #3a4446; }
  input[type="range"] { width: 100%; }
  #readout { font-variant-numeric: tabular-nums; color: #efe8d4; }
  #note { position: fixed; right: 16px; bottom: 16px; max-width: min(360px, calc(100vw - 32px)); font-size: 12px; color: #b7bdb8; background: rgba(14,16,18,.72); padding: 10px 12px; border-radius: 8px; }
</style>
</head>
<body>
<div id="hud">
  <h1>Cairn Reach</h1>
  <p>点击画面锁定鼠标。WASD 行走，Shift 加快，Esc 释放鼠标。</p>
  <div id="jumps"></div>
  <label>时间 <span id="hour">08:00</span></label>
  <input id="time" type="range" min="0" max="24" step="0.1" value="8" />
  <div>
    <button data-weather="clear">晴天</button>
    <button data-weather="fog">晨雾</button>
    <button data-weather="rain">阴雨</button>
  </div>
  <p id="readout">—</p>
</div>
<div id="note">Terrain &amp; Composition Greybox Preview（仅用于地形构图与光影预演，非 UE 5.5 最终 3A 渲染画质）</div>
<script src="https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.min.js"></script>
<script>
const SPAN_X = __SPANX__;
const SPAN_Y = __SPANY__;
const NX = __NX__;
const NY = __NY__;
const SPOTS = __SPOTS__;
const SHORE = __SHORE__;
const TARN = { x: __TARNX__, y: __TARNY__, z: __TARNZ__, r: __TARNR__ };
const raw = Uint8Array.from(atob("__B64__"), c => c.charCodeAt(0));
const dm = new Int16Array(raw.buffer, raw.byteOffset, raw.byteLength / 2);
function heightAt(x, y) {
  const fx = Math.min(NX - 1.001, Math.max(0, x / SPAN_X * (NX - 1)));
  const fy = Math.min(NY - 1.001, Math.max(0, y / SPAN_Y * (NY - 1)));
  const x0 = Math.floor(fx), y0 = Math.floor(fy);
  const tx = fx - x0, ty = fy - y0;
  const h = (ix, iy) => dm[iy * NX + ix] / 10;
  return h(x0, y0) * (1 - tx) * (1 - ty) + h(x0 + 1, y0) * tx * (1 - ty)
       + h(x0, y0 + 1) * (1 - tx) * ty + h(x0 + 1, y0 + 1) * tx * ty;
}
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9aa7ad);
scene.fog = new THREE.FogExp2(0xb7c0c2, 0.00055);
const camera = new THREE.PerspectiveCamera(75, innerWidth / innerHeight, 0.2, 20000);
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
document.body.appendChild(renderer.domElement);
const positions = new Float32Array(NX * NY * 3);
const colors = new Float32Array(NX * NY * 3);
const indices = [];
for (let iy = 0; iy < NY; iy++) {
  for (let ix = 0; ix < NX; ix++) {
    const x = ix / (NX - 1) * SPAN_X;
    const north = iy / (NY - 1) * SPAN_Y;
    const h = dm[iy * NX + ix] / 10;
    const i = iy * NX + ix;
    positions[i * 3] = x;
    positions[i * 3 + 1] = h;
    positions[i * 3 + 2] = north;
    const hx = (ix + 1 < NX ? dm[iy * NX + ix + 1] / 10 : h);
    const hy = (iy + 1 < NY ? dm[(iy + 1) * NX + ix] / 10 : h);
    const dx = SPAN_X / (NX - 1), dy = SPAN_Y / (NY - 1);
    const slope = Math.atan(Math.hypot((hx - h) / dx, (hy - h) / dy)) * 180 / Math.PI;
    const northN = Math.max(-1, Math.min(1, -(hy - h) / dy));
    let r = 0.34, g = 0.32, b = 0.28;
    if (h < 0.15) { r = 0.05; g = 0.16; b = 0.18; }
    else if (h > 560 && slope < 34 && northN < 0.2) { r = 0.86; g = 0.88; b = 0.90; }
    else if (slope > 34 && slope < 78 && northN > 0.15) { r = 0.16; g = 0.26; b = 0.13; }
    else if (slope < 22 && h > 12 && h < 220) { r = 0.22; g = 0.32; b = 0.13; }
    else if (h < 9 && slope < 20) { r = 0.55; g = 0.48; b = 0.32; }
    colors[i * 3] = r; colors[i * 3 + 1] = g; colors[i * 3 + 2] = b;
    if (ix < NX - 1 && iy < NY - 1) {
      const a = i, c = i + 1, d = i + NX, e = d + 1;
      indices.push(a, d, c, c, d, e);
    }
  }
}
const geo = new THREE.BufferGeometry();
geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
geo.setIndex(indices);
geo.computeVertexNormals();
const mesh = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ vertexColors: true }));
scene.add(mesh);
const waterMat = new THREE.MeshLambertMaterial({ color: 0x1a4c56, transparent: true, opacity: 0.92, side: THREE.DoubleSide });
const seaW = Math.max(10, SPAN_X - SHORE);
const sea = new THREE.Mesh(new THREE.PlaneGeometry(seaW, SPAN_Y), waterMat);
sea.rotation.x = -Math.PI / 2;
sea.position.set(SHORE + seaW / 2, 0.2, SPAN_Y / 2);
scene.add(sea);
const tarn = new THREE.Mesh(new THREE.CircleGeometry(TARN.r, 64), waterMat.clone());
tarn.material.color.setHex(0x245860);
tarn.rotation.x = -Math.PI / 2;
tarn.position.set(TARN.x, TARN.z, TARN.y);
scene.add(tarn);
const hemi = new THREE.HemisphereLight(0xc5d0d2, 0x3a342c, 0.55);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff1dc, 1.35);
sun.position.set(-800, 500, 0);
scene.add(sun);
const jumps = document.getElementById("jumps");
SPOTS.forEach((spot, index) => {
  const button = document.createElement("button");
  button.textContent = spot.name;
  button.onclick = () => teleport(index);
  jumps.appendChild(button);
});
const weather = { clear: [0xbfd0d4, 0.00018, 1.55], fog: [0xb7c0c2, 0.0007, 0.9], rain: [0x9aa3a4, 0.00115, 0.45] };
document.querySelectorAll("[data-weather]").forEach(button => {
  button.onclick = () => {
    const [color, density, intensity] = weather[button.dataset.weather];
    scene.fog.color.setHex(color);
    scene.background.setHex(color);
    scene.fog.density = density;
    sun.intensity = intensity;
  };
});
let yaw = SPOTS[0].yaw * Math.PI / 180;
let pitch = -0.08;
const keys = {};
addEventListener("keydown", e => { keys[e.code] = true; if (e.code === "Escape") document.exitPointerLock(); });
addEventListener("keyup", e => { keys[e.code] = false; });
renderer.domElement.addEventListener("click", () => renderer.domElement.requestPointerLock());
addEventListener("mousemove", e => {
  if (document.pointerLockElement !== renderer.domElement) return;
  yaw -= e.movementX * 0.0022;
  pitch -= e.movementY * 0.0022;
  pitch = Math.max(-1.2, Math.min(1.2, pitch));
});
function teleport(index) {
  const spot = SPOTS[index];
  camera.position.set(spot.x, heightAt(spot.x, spot.y) + 1.7, spot.y);
  yaw = spot.yaw * Math.PI / 180;
  pitch = -0.06;
}
function applySun() {
  const hours = Number(document.getElementById("time").value);
  const hh = Math.floor(hours);
  const mm = Math.round((hours - hh) * 60) % 60;
  document.getElementById("hour").textContent = String(hh).padStart(2, "0") + ":" + String(mm).padStart(2, "0");
  const solar = Math.min(1, Math.max(0, (hours - 6) / 12));
  const ang = -Math.PI * solar;
  const fx = Math.cos(ang), fz = Math.sin(ang);
  sun.position.set(-fx * 2000, -fz * 2000, 0);
  const kelvin = 4800 + 1000 * Math.sin(Math.min(1, Math.max(0, solar)) * Math.PI);
  const t = kelvin / 100;
  let r, g, b;
  if (t <= 66) { r = 255; g = 99.47 * Math.log(t) - 161.12; }
  else { r = 329.7 * Math.pow(t - 60, -0.133); g = 288.12 * Math.pow(t - 60, -0.0755); }
  b = t >= 66 ? 255 : (t <= 19 ? 0 : 138.52 * Math.log(t - 10) - 305.04);
  sun.color.setRGB(Math.min(1, r / 255), Math.min(1, Math.max(0, g / 255)), Math.min(1, Math.max(0, b / 255)));
}
document.getElementById("time").addEventListener("input", applySun);
teleport(0);
applySun();
let last = performance.now();
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  const speed = (keys.ShiftLeft || keys.ShiftRight) ? 18 : 6;
  let mx = 0, my = 0;
  const fx = Math.cos(yaw), fz = Math.sin(yaw);
  if (keys.KeyW) { mx += fx; my += fz; }
  if (keys.KeyS) { mx -= fx; my -= fz; }
  if (keys.KeyA) { mx -= fz; my += fx; }
  if (keys.KeyD) { mx += fz; my -= fx; }
  const len = Math.hypot(mx, my) || 1;
  if (mx || my) {
    camera.position.x = Math.min(SPAN_X - 2, Math.max(2, camera.position.x + mx / len * speed * dt));
    camera.position.z = Math.min(SPAN_Y - 2, Math.max(2, camera.position.z + my / len * speed * dt));
  }
  camera.position.y = heightAt(camera.position.x, camera.position.z) + 1.7;
  camera.lookAt(
    camera.position.x + Math.cos(pitch) * Math.cos(yaw),
    camera.position.y + Math.sin(pitch),
    camera.position.z + Math.cos(pitch) * Math.sin(yaw)
  );
  const elev = camera.position.y - 1.7;
  document.getElementById("readout").textContent =
    "E " + (camera.position.x / 1000).toFixed(2) + " km   N " + (camera.position.z / 1000).toFixed(2) +
    " km   海拔 " + elev.toFixed(1) + " m";
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}
addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});
requestAnimationFrame(frame);
</script>
</body>
</html>
"""


def main(argv=None):
    global W, H
    parser = argparse.ArgumentParser(description="Render Cairn Reach greybox previews.")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--only", default="", help="Comma-separated PNG names to render, skipping the rest.")
    args = parser.parse_args(argv)
    W, H = args.width, args.height
    only = {name.strip() for name in args.only.split(",") if name.strip()}
    OUT.mkdir(parents=True, exist_ok=True)
    z, span_x, span_y = load_height()
    print(f"height {z.shape}  range {float(z.min()):.1f}..{float(z.max()):.1f} m")
    guide = smooth_height(z, radius=48, passes=2)
    # A few metres of blur takes the analytic ribs out of the silhouette.
    # Water level still comes from this same landform.
    marched = smooth_height(z, radius=16, passes=2)
    surface, facts = build_surface(marched, span_x, span_y, guide)
    coarse = max_pool(surface, 4)
    print("water", facts)
    to_sun = sun_to(8.0)
    print("sun", to_sun)
    nrm = normals_from(smooth_height(z, radius=36, passes=3), span_x, span_y)
    cameras = views(z, span_x, span_y, guide)
    if not only or "00_overview_biomes.png" in only:
        water_mask = surface > marched + 0.18
        overview = draw_overview(guide, z, water_mask, nrm, span_x, span_y, to_sun, cameras)
        overview_path = OUT / "00_overview_biomes.png"
        overview.save(overview_path, optimize=True)
        print("wrote", overview_path.name)
    for name, title, eye, target in cameras:
        if only and name not in only:
            continue
        print("render", name, "eye", np.round(eye, 1), "target", np.round(target, 1))
        image = render_perspective(marched, surface, coarse, nrm, span_x, span_y, eye, target, to_sun)
        caption(image, title + "  ·  08:00", eye).save(OUT / name, optimize=True)
        print("wrote", name)
    if W == 1920 and H == 1080 and not only:
        write_html(z, span_x, span_y, cameras, facts)


if __name__ == "__main__":
    main()
