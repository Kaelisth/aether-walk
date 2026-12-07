#!/usr/bin/env python3
"""Build the Cairn Reach heightfield for Unreal Engine 5.5.

The grid is 8129 by 2033 vertices. That is 127 quads per section, 2 sections
per component, 32 by 8 components. At a uniform XY scale the world is exactly
8 km by 2 km.

The default surface is an authored fjord sculpture: cirque, tarn, glacial
trough, canyon, meadow, and a coastal scarp. It is not a noise field. Pass
--geotiff to resample a real DEM onto the same grid. The sidecar JSON records
which source was written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

WIDTH = 8129
HEIGHT = 2033
QUADS_X = WIDTH - 1
QUADS_Y = HEIGHT - 1
SECTION_SIZE = 127
SECTIONS_PER_COMPONENT = 2
QUADS_PER_COMPONENT = SECTION_SIZE * SECTIONS_PER_COMPONENT
COMPONENTS_X = QUADS_X // QUADS_PER_COMPONENT
COMPONENTS_Y = QUADS_Y // QUADS_PER_COMPONENT

WORLD_SIZE_X_CM = 800_000.0
WORLD_SIZE_Y_CM = 200_000.0
SCALE_XY_CM = WORLD_SIZE_X_CM / QUADS_X
Z_SCALE_CM = 312.5
RAW_MID = 32768
METERS_PER_RAW = Z_SCALE_CM / 128.0 / 100.0
ELEVATION_LIMIT_M = 790.0

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW = REPO_ROOT / "ContentSource" / "dem" / "cairn_reach.r16"
DEFAULT_JSON = REPO_ROOT / "ContentSource" / "dem" / "cairn_reach.json"
DEFAULT_PREVIEW = REPO_ROOT / "ContentSource" / "dem" / "cairn_reach_preview.png"

BIOMES = (
    {"id": "alpine", "name": "Alpine cirque", "u0": 0.00, "u1": 0.20},
    {"id": "glacial", "name": "Glacial outwash", "u0": 0.20, "u1": 0.40},
    {"id": "canyon", "name": "Basalt canyon", "u0": 0.40, "u1": 0.62},
    {"id": "meadow", "name": "Wind meadow", "u0": 0.62, "u1": 0.84},
    {"id": "coast", "name": "Coastal scarp", "u0": 0.84, "u1": 1.00},
)


def assert_grid() -> None:
    if (SECTION_SIZE * SECTIONS_PER_COMPONENT * COMPONENTS_X) + 1 != WIDTH:
        raise SystemExit("X resolution is not a 127/254 landscape.")
    if (SECTION_SIZE * SECTIONS_PER_COMPONENT * COMPONENTS_Y) + 1 != HEIGHT:
        raise SystemExit("Y resolution is not a 127/254 landscape.")
    if COMPONENTS_X != 32 or COMPONENTS_Y != 8:
        raise SystemExit(f"Expected 32x8 components, got {COMPONENTS_X}x{COMPONENTS_Y}.")
    scale_y = WORLD_SIZE_Y_CM / QUADS_Y
    if abs(SCALE_XY_CM - scale_y) > 1e-6:
        raise SystemExit("XY scale is not square; 8 km by 2 km would stretch.")


def smoothstep(x: np.ndarray) -> np.ndarray:
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def meters_to_raw(meters: np.ndarray) -> np.ndarray:
    raw = RAW_MID + meters / METERS_PER_RAW
    return np.clip(np.rint(raw), 0, 65535).astype(np.uint16)


def raw_to_meters(raw: np.ndarray) -> np.ndarray:
    return (raw.astype(np.float64) - RAW_MID) * METERS_PER_RAW


def sample_u(z: np.ndarray, u: float, v: float) -> float:
    x = int(round(u * QUADS_X))
    y = int(round(v * QUADS_Y))
    x = max(0, min(QUADS_X, x))
    y = max(0, min(QUADS_Y, y))
    return float(z[y, x])


def authored_meters() -> np.ndarray:
    """Analytic fjord. +X is east, toward the sea. +Y is north.

    Row 0 is the south edge. The wall on that side faces north and is the
    shaded, moss-bearing wall.
    """
    ys, xs = np.mgrid[0:HEIGHT, 0:WIDTH]
    u = xs.astype(np.float64) / QUADS_X
    v = ys.astype(np.float64) / QUADS_Y

    center = (
        0.50
        + 0.046 * np.sin(2.0 * math.pi * (u * 1.12 + 0.04))
        + 0.020 * np.sin(2.0 * math.pi * (u * 2.65 + 0.55))
    )
    center = np.clip(center, 0.26, 0.74)

    bed = np.interp(
        u,
        [0.00, 0.05, 0.11, 0.155, 0.195, 0.32, 0.46, 0.58, 0.70, 0.82, 0.875, 0.892, 0.900, 0.94, 1.00],
        [640, 610, 575, 548, 610, 420, 205, 128, 74, 60, 98, 102, 8, 2.4, -28],
    )
    half = np.interp(
        u,
        [0.00, 0.07, 0.15, 0.21, 0.36, 0.50, 0.62, 0.76, 0.86, 0.90, 0.95, 1.00],
        [0.045, 0.18, 0.25, 0.15, 0.19, 0.052, 0.070, 0.27, 0.18, 0.07, 0.40, 0.48],
    )
    shoulder = np.interp(
        u,
        [0.00, 0.12, 0.24, 0.42, 0.58, 0.74, 0.86, 0.93, 1.00],
        [70, 150, 190, 240, 280, 62, 34, 6, 0],
    )

    signed = v - center
    abs_d = np.abs(signed)
    span = np.where(
        signed >= 0.0,
        np.maximum(1.0 - (center + half), 1e-3),
        np.maximum(center - half, 1e-3),
    )
    wall_t = np.clip((abs_d - half) / span, 0.0, 1.0)
    on_floor = abs_d <= half
    sunny = signed >= 0.0

    talus_frac = np.where(sunny, 0.42, 0.15)
    talus_t = np.clip(wall_t / talus_frac, 0.0, 1.0)
    cliff_t = np.clip((wall_t - talus_frac) / np.maximum(1.0 - talus_frac, 1e-3), 0.0, 1.0)
    talus_share = np.where(sunny, 0.50, 0.15)
    talus_h = shoulder * talus_share * smoothstep(talus_t)
    cliff_power = np.where(sunny, 1.35, 0.48)
    cliff_curve = 1.0 - np.power(1.0 - cliff_t, cliff_power)
    cliff_h = shoulder * (1.0 - talus_share) * cliff_curve

    channel_depth = np.interp(
        u,
        [0.0, 0.18, 0.34, 0.52, 0.74, 0.88, 1.0],
        [2.4, 3.6, 1.8, 5.2, 1.2, 0.7, 0.3],
    )
    norm = np.clip(abs_d / np.maximum(half, 1e-3), 0.0, 1.0)
    floor_z = bed - channel_depth * (1.0 - norm * norm)
    wall_z = bed + talus_h + cliff_h
    z = np.where(on_floor, floor_z, wall_z)

    glacial = smoothstep((u - 0.22) / 0.03) * (1.0 - smoothstep((u - 0.38) / 0.03))
    bars = 1.5 * np.sin(2.0 * math.pi * (u * 14.0 + 0.15)) * np.sin(2.0 * math.pi * (v * 8.0))
    bars *= glacial * on_floor * np.clip((norm - 0.2) / 0.45, 0.0, 1.0)
    z = z + bars

    tarn = np.exp(-((u - 0.118) ** 2) / 0.00095 - ((v - center) ** 2) / 0.0095) * 34.0
    z = z - tarn

    knoll = np.exp(
        -((u - 0.73) ** 2) / (2.0 * 0.016 ** 2)
        - ((v - (center + 0.15)) ** 2) / (2.0 * 0.028 ** 2)
    )
    z = z + knoll * 22.0 * (1.0 - smoothstep((u - 0.80) / 0.04))

    for side in (-1.0, 1.0):
        cone_v = center + side * (half + 0.015)
        cone = np.exp(-((u - 0.575) ** 2) / 0.00048 - ((v - cone_v) ** 2) / 0.0014)
        z = z + cone * 16.0

    rib = np.sin(u * 78.0 + 1.3) * np.sin(v * 36.0 + u * 8.0)
    z = z + rib * 4.5 * np.sqrt(np.clip(wall_t, 0.0, 1.0)) * (~on_floor)

    micro = (
        0.45 * np.sin(xs * 0.41 + 0.2) * np.sin(ys * 0.27)
        + 0.22 * np.sin(xs * 1.13 + ys * 0.33)
        + 0.14 * np.sin(ys * 1.9 + 0.4)
    )
    z = z + np.where(on_floor, micro * 0.22, micro)

    offshore = np.interp(u, [0.91, 0.95, 0.975, 1.0], [1.2, 1.6, -8.0, -30.0])
    headland = shoulder * 0.55 * (1.0 - smoothstep((u - 0.908) / 0.025)) * smoothstep(wall_t)
    blend = smoothstep((u - 0.914) / 0.018)
    z = (1.0 - blend) * z + blend * (offshore + headland)
    return z.astype(np.float32)


def floor_width_m(z: np.ndarray, u: float) -> float:
    x = int(round(u * QUADS_X))
    column = z[:, x]
    bed = float(np.min(column))
    inside = column < (bed + 18.0)
    return float(np.count_nonzero(inside)) * SCALE_XY_CM / 100.0


def validate(z: np.ndarray, source: str) -> dict:
    problems: list[str] = []
    if z.shape != (HEIGHT, WIDTH):
        problems.append(f"shape {z.shape} is not {(HEIGHT, WIDTH)}")
    zmin = float(np.min(z))
    zmax = float(np.max(z))
    if zmax >= ELEVATION_LIMIT_M or zmin <= -ELEVATION_LIMIT_M:
        problems.append(f"elevation {zmin:.1f}..{zmax:.1f} m exceeds the ±{ELEVATION_LIMIT_M:.0f} m raw range")
    if float(np.std(z)) < 60.0:
        problems.append("heightfield is too flat to be the reach")

    tarn = sample_u(z, 0.118, 0.50)
    lip = sample_u(z, 0.195, 0.50)
    sea = sample_u(z, 0.97, 0.50)
    scarp_top = sample_u(z, 0.888, 0.50)
    scarp_toe = sample_u(z, 0.902, 0.50)
    if source == "authored_fjord":
        if tarn > lip - 15.0:
            problems.append(f"tarn {tarn:.1f} m is not held below the lip {lip:.1f} m")
        if tarn < sea + 400.0:
            problems.append(f"cirque {tarn:.1f} m is not high enough above the sea {sea:.1f} m")
        if scarp_top - scarp_toe < 40.0:
            problems.append(f"coastal scarp only drops {scarp_top - scarp_toe:.1f} m")
        canyon_w = floor_width_m(z, 0.50)
        meadow_w = floor_width_m(z, 0.72)
        if canyon_w >= meadow_w:
            problems.append(f"canyon floor {canyon_w:.0f} m is not narrower than the meadow {meadow_w:.0f} m")
        y0 = int(round(0.72 * QUADS_Y))
        x0 = int(round(0.72 * QUADS_X))
        patch = z[y0 - 16 : y0 + 16, x0 - 16 : x0 + 16]
        if float(np.std(patch)) > 12.0:
            problems.append("meadow floor carries mountain-scale noise")

        south = z[8:40, int(round(0.52 * QUADS_X))]
        north = z[-40:-8, int(round(0.52 * QUADS_X))]
        south_slope = float(np.max(np.abs(np.diff(south.astype(np.float64)))))
        north_slope = float(np.max(np.abs(np.diff(north.astype(np.float64)))))
        if south_slope <= north_slope:
            problems.append("shaded south wall is not steeper than the sunny north wall")
    else:
        canyon_w = floor_width_m(z, 0.50)
        meadow_w = floor_width_m(z, 0.72)
        south_slope = 0.0
        north_slope = 0.0

    stations = []
    for u in (0.02, 0.118, 0.195, 0.30, 0.50, 0.72, 0.888, 0.902, 0.97):
        stations.append(
            {
                "u": u,
                "x_m": round(u * WORLD_SIZE_X_CM / 100.0, 1),
                "thalweg_m": round(sample_u(z, u, 0.50), 2),
            }
        )
    report = {
        "min_m": round(zmin, 2),
        "max_m": round(zmax, 2),
        "std_m": round(float(np.std(z)), 2),
        "tarn_m": round(tarn, 2),
        "lip_m": round(lip, 2),
        "scarp_top_m": round(scarp_top, 2),
        "scarp_toe_m": round(scarp_toe, 2),
        "sea_m": round(sea, 2),
        "canyon_floor_width_m": round(floor_width_m(z, 0.50), 1),
        "meadow_floor_width_m": round(floor_width_m(z, 0.72), 1),
        "stations": stations,
    }
    if problems:
        for item in problems:
            print(f"FAIL {item}", file=sys.stderr)
        raise SystemExit(1)
    return report


def write_r16(path: Path, raw: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw.astype("<u2").tofile(path)
    expected = WIDTH * HEIGHT * 2
    if path.stat().st_size != expected:
        raise SystemExit(f"{path} is {path.stat().st_size} bytes, expected {expected}")


def write_preview(path: Path, z: np.ndarray) -> None:
    from PIL import Image

    step = 4
    small = z[::step, ::step].astype(np.float64)
    cell = (SCALE_XY_CM / 100.0) * step
    dz_dy, dz_dx = np.gradient(small, cell)
    slope = np.hypot(dz_dx, dz_dy)
    aspect = np.arctan2(dz_dy, -dz_dx)
    zenith = math.radians(42.0)
    azimuth = math.radians(315.0)
    shade = np.cos(zenith) * np.cos(np.arctan(slope)) + np.sin(zenith) * np.sin(np.arctan(slope)) * np.cos(
        azimuth - aspect
    )
    shade = np.clip(shade, 0.0, 1.0)
    lo = float(np.percentile(small, 2))
    hi = float(np.percentile(small, 98))
    height_t = np.clip((small - lo) / max(hi - lo, 1e-3), 0.0, 1.0)
    # Hypsometric tint, then multiply by hillshade so the valley, scarp, and walls stay readable.
    red = 0.18 + 0.72 * height_t
    green = 0.22 + 0.48 * height_t
    blue = 0.28 + 0.12 * (1.0 - height_t)
    lit = 0.35 + 0.65 * shade
    red *= lit
    green *= lit
    blue *= lit
    water = small < 0.0
    red = np.where(water, 0.05, red)
    green = np.where(water, 0.14, green)
    blue = np.where(water, 0.28, blue)
    rgb = np.stack([red, green, blue], axis=-1)
    image = Image.fromarray((np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def resample_geotiff(path: Path, vertical_unit: str) -> np.ndarray:
    try:
        import rasterio
        from rasterio.enums import Resampling
    except ImportError as exc:
        raise SystemExit(
            "Reading a GeoTIFF needs rasterio. Install it with: pip install rasterio\n"
            f"Original error: {exc}"
        ) from exc

    with rasterio.open(path) as src:
        band = src.read(1, out_shape=(HEIGHT, WIDTH), resampling=Resampling.bilinear).astype(np.float64)
        nodata = src.nodata
        bounds = src.bounds
        transform = src.transform
        width_m = abs(bounds.right - bounds.left)
        height_m = abs(bounds.top - bounds.bottom)
        if src.crs is not None and src.crs.is_geographic:
            mid_lat = math.radians((bounds.top + bounds.bottom) * 0.5)
            width_m = width_m * 111_320.0 * math.cos(mid_lat)
            height_m = height_m * 110_540.0
        print(
            f"GeoTIFF {path.name}: crs={src.crs} size={src.width}x{src.height} "
            f"resampled span≈{width_m / 1000.0:.2f} km by {height_m / 1000.0:.2f} km"
        )
        if transform is not None and (width_m < 6_000.0 or width_m > 12_000.0):
            print(
                "WARNING: the raster's long span is outside 6–12 km. "
                "Clip it to the reach before import if this was a regional tile.",
                file=sys.stderr,
            )
    if nodata is not None:
        band = np.where(band == nodata, np.nan, band)
    if np.isnan(band).any():
        fill = np.nanmedian(band)
        band = np.where(np.isnan(band), fill, band)
    if vertical_unit == "feet":
        band = band * 0.3048
    return band.astype(np.float32)


def write_sidecar(path: Path, source: str, raw: np.ndarray, report: dict, extra: dict) -> None:
    digest = hashlib.sha256(raw.astype("<u2").tobytes()).hexdigest()
    payload = {
        "source": source,
        "width": WIDTH,
        "height": HEIGHT,
        "quads_x": QUADS_X,
        "quads_y": QUADS_Y,
        "section_size": SECTION_SIZE,
        "sections_per_component": SECTIONS_PER_COMPONENT,
        "components_x": COMPONENTS_X,
        "components_y": COMPONENTS_Y,
        "world_size_x_cm": WORLD_SIZE_X_CM,
        "world_size_y_cm": WORLD_SIZE_Y_CM,
        "scale_xy_cm": SCALE_XY_CM,
        "z_scale_cm": Z_SCALE_CM,
        "raw_midpoint": RAW_MID,
        "endian": "little",
        "row_order": "Y major, X minor. Row 0 is the south edge (north-facing shaded wall). Do not flip Y on import.",
        "axes": "+X east toward the sea, +Y north, +Z up. Sea level is 0 m.",
        "import": {
            "format": "r16",
            "section_size": SECTION_SIZE,
            "sections_per_component": SECTIONS_PER_COMPONENT,
            "number_of_components": {"x": COMPONENTS_X, "y": COMPONENTS_Y},
            "scale_cm": {"x": SCALE_XY_CM, "y": SCALE_XY_CM, "z": Z_SCALE_CM},
            "enable_edit_layers": True,
        },
        "biomes": [
            {
                **biome,
                "x_m": [round(biome["u0"] * 8000.0, 1), round(biome["u1"] * 8000.0, 1)],
            }
            for biome in BIOMES
        ],
        "sha256": digest,
        "report": report,
        **extra,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build(meters: np.ndarray, source: str, raw_path: Path, json_path: Path, preview_path: Path, extra: dict) -> None:
    report = validate(meters, source)
    raw = meters_to_raw(meters)
    roundtrip = raw_to_meters(raw)
    if float(np.max(np.abs(roundtrip - meters))) > 0.05:
        raise SystemExit("16-bit quantization moved a sample by more than 5 cm")
    write_r16(raw_path, raw)
    write_preview(preview_path, meters)
    write_sidecar(json_path, source, raw, report, extra)
    print(
        f"Wrote {raw_path} ({raw_path.stat().st_size} bytes), {preview_path.name}, {json_path.name}. "
        f"Elevation {report['min_m']}..{report['max_m']} m."
    )
    for station in report["stations"]:
        print(f"  u={station['u']:.3f}  x={station['x_m']:.0f} m  thalweg={station['thalweg_m']:.1f} m")


def main() -> None:
    assert_grid()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_RAW, help="16-bit little-endian raw path")
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--preview", type=Path, default=DEFAULT_PREVIEW)
    parser.add_argument("--geotiff", type=Path, help="Real DEM to resample. Requires rasterio.")
    parser.add_argument("--vertical-unit", choices=("meters", "feet"), default="meters")
    parser.add_argument("--authored", action="store_true", help="Force the analytic fjord even if habits change.")
    args = parser.parse_args()

    if args.geotiff:
        meters = resample_geotiff(args.geotiff, args.vertical_unit)
        source = "geotiff"
        extra = {"geotiff": str(args.geotiff), "vertical_unit": args.vertical_unit}
    else:
        meters = authored_meters()
        source = "authored_fjord"
        extra = {
            "authored_note": (
                "Analytic sculpture for bootstrap. Replace or blend with a clipped public DEM: "
                "USGS 3DEP (public domain) or Copernicus DEM GLO-30 (Free and Open)."
            )
        }
    build(meters, source, args.out, args.json, args.preview, extra)


if __name__ == "__main__":
    main()
