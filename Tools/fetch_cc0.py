#!/usr/bin/env python3
"""Download the Cairn CC0 starter set and write Docs/AssetManifest.md.

Default resolution is 4K. Pass --res 2k or --res 1k for a preview pass.
PBR maps prefer PNG and fall back to JPG. 8K files and EXR files are never
downloaded. HDRIs are 4K Radiance .hdr, because a JPG cannot light a scene.

Run with --resolve-only to refresh the manifest and catalog without writing
payloads. Payloads land in ContentSource/ and are gitignored; the catalog is not.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST = REPO_ROOT / "ContentSource"
MANIFEST_PATH = REPO_ROOT / "Docs" / "AssetManifest.md"
CATALOG_PATH = REPO_ROOT / "Docs" / "catalog.json"
USER_AGENT = "CairnFetch/0.1 (scenic project; CC0 download)"
ALLOWED_RES = ("1k", "2k", "4k")
POLYHAVEN_MAPS = ("Diffuse", "nor_gl", "Rough", "AO", "Displacement")

# id, biome, unreal asset name, note
POLY_TEXTURES = (
    ("forrest_ground_01", "alpine", "T_Alpine_ForestFloor", "Poly Haven spells the slug forrest."),
    ("forest_ground_04", "alpine", "T_Alpine_NeedleDuff", "Pine-forest collection."),
    ("forest_leaves_04", "alpine", "T_Alpine_LeafLitter", "Pine-forest collection."),
    ("pine_bark", "alpine", "T_Alpine_PineBark", ""),
    ("rocky_trail", "alpine", "T_Alpine_Trail", "Pine-forest collection."),
    ("snow_02", "alpine", "T_Alpine_Snow", "Natural snow, not a road."),
    ("ganges_river_pebbles", "glacial", "T_Glacial_Pebbles", ""),
    ("dry_river_pebbles", "glacial", "T_Glacial_DryPebbles", ""),
    ("river_small_rocks", "glacial", "T_Glacial_Cobble", ""),
    ("brown_mud_02", "glacial", "T_Glacial_Silt", ""),
    ("gravel_ground_01", "glacial", "T_Glacial_Outwash", ""),
    ("mossy_rock", "canyon", "T_Canyon_MossRock", ""),
    ("lichen_rock", "canyon", "T_Canyon_Lichen", ""),
    ("rock_face_03", "canyon", "T_Canyon_Face", "Verdant trail collection."),
    ("dark_rock", "canyon", "T_Canyon_DarkRock", ""),
    ("rocks_ground_01", "canyon", "T_Canyon_Talus", ""),
    ("grass_ground", "meadow", "T_Meadow_Grass", ""),
    ("withered_grass", "meadow", "T_Meadow_Withered", ""),
    ("dry_ground_01", "meadow", "T_Meadow_DryGround", ""),
    ("aerial_grass_rock", "meadow", "T_Meadow_GrassRock", ""),
    ("coast_sand_rocks_02", "coast", "T_Coast_SandRock", ""),
    ("coast_sand_01", "coast", "T_Coast_Sand", ""),
    ("low_tide_rocks", "coast", "T_Coast_LowTide", ""),
    ("cliff_side", "coast", "T_Coast_Cliff", ""),
    ("damp_beach_sand", "coast", "T_Coast_WetSand", ""),
    ("weathered_planks", "shared", "T_Wood_WeatheredPlanks", "Footbridge deck."),
    ("wood_floor_deck", "shared", "T_Wood_Deck", "Second wood physical material."),
)

POLY_MODELS = (
    ("pine_tree_01", "alpine", "SM_Alpine_Pine_01", "Masked twigs: test Nanite foliage before enabling it on the whole mesh."),
    ("fir_tree_01", "alpine", "SM_Alpine_Fir_01", "Masked twigs: same Nanite caution as the pine."),
    ("pine_sapling_medium", "alpine", "SM_Alpine_Sapling_M", ""),
    ("pine_sapling_small", "alpine", "SM_Alpine_Sapling_S", ""),
    ("pine_roots", "alpine", "SM_Alpine_Roots", "Nanite. Sink into the landscape with RVT."),
    ("tree_stump_01", "alpine", "SM_Alpine_Stump_01", "Nanite."),
    ("tree_stump_02", "alpine", "SM_Alpine_Stump_02", "Nanite."),
    ("dead_tree_trunk", "alpine", "SM_Alpine_Snag_01", "Nanite."),
    ("dry_branches_medium_01", "alpine", "SM_Alpine_Branches", ""),
    ("fern_02", "alpine", "SM_Alpine_Fern", "Masked. Do not force Nanite if the cards break."),
    ("moss_01", "canyon", "SM_Canyon_MossClump", "Shaded wall only."),
    ("grass_medium_01", "meadow", "SM_Meadow_Grass_01", "Masked ground cover."),
    ("grass_medium_02", "meadow", "SM_Meadow_Grass_02", "Masked ground cover."),
    ("rock_moss_set_01", "canyon", "SM_Canyon_MossRocks_01", "Nanite."),
    ("rock_moss_set_02", "canyon", "SM_Canyon_MossRocks_02", "Nanite."),
    ("boulder_01", "glacial", "SM_Glacial_Boulder", "Nanite."),
    ("rock_09", "canyon", "SM_Canyon_Boulder", "Nanite."),
    ("rock_07", "meadow", "SM_Meadow_Rock", "Nanite."),
    ("rock_face_01", "canyon", "SM_Canyon_Face", "Nanite hero cliff."),
    ("root_cluster_01", "alpine", "SM_Alpine_RootCluster", "Nanite."),
    ("coast_rocks_05", "coast", "SM_Coast_Rocks", "Nanite."),
    ("coastal_cliff_01", "coast", "SM_Coast_Cliff_01", "Nanite. Steepens the heightfield scarp."),
    ("coastal_cliff_02", "coast", "SM_Coast_Cliff_02", "Nanite."),
    ("sand_rocks_small_01", "coast", "SM_Coast_SandRocks", "Nanite."),
    ("coast_line_01", "coast", "SM_Coast_Shoreline", "Nanite."),
)

POLY_HDRIS = (
    ("overcast_soil_puresky", "shared", "HDR_Sky_Overcast", "Primary overcast lighting HDRI. Pure sky."),
    ("snow_field_puresky", "alpine", "HDR_Sky_SnowOvercast", "Cirque overcast. Pure sky."),
    ("rogland_overcast", "meadow", "HDR_Sky_OpenOvercast", "Open overcast, low contrast."),
    ("pine_picnic", "alpine", "HDR_Ref_PineInterior", "Forest interior reference. Not the sun."),
    ("schachen_forest", "alpine", "HDR_Ref_ForestOvercast", "Second forest reference. Not the sun."),
)

AMBIENT_MATERIALS = (
    ("Rock064", "canyon", "T_Canyon_ACG_MossRock", "surface-photogrammetry"),
    ("Rock063", "coast", "T_Coast_ACG_Cliff", "surface-photogrammetry"),
    ("Ground037", "alpine", "T_Alpine_ACG_ForestFloor", "surface-photogrammetry"),
    ("Ground106", "glacial", "T_Glacial_ACG_ForestMud", "surface-photogrammetry"),
    ("Snow015", "alpine", "T_Alpine_ACG_Snow", "surface-photogrammetry"),
    ("Gravel043", "glacial", "T_Glacial_ACG_Gravel", "surface-photogrammetry"),
    ("Bark014", "alpine", "T_Alpine_ACG_Bark", "surface-photogrammetry"),
    ("ScatteredLeaves009", "alpine", "T_Alpine_ACG_Leaves", "surface-photogrammetry"),
)

POLICY = """# Cairn asset manifest

This file is regenerated by `python3 Tools/fetch_cc0.py --resolve-only`.
Edit the catalog in that script, not the tables below.

## What is allowed into the project

Photographic and photogrammetry sources only. Linear albedo stays inside the ranges in `Docs/ArtBible.md`. No AI-generated textures, no AI meshes, no teal-orange grade.

| Source | License | How it enters the project |
| --- | --- | --- |
| [Poly Haven](https://polyhaven.com/license) | CC0 1.0 | `Tools/fetch_cc0.py` downloads 4K PNG maps (JPG fallback), glTF, and 4K `.hdr`. |
| [ambientCG](https://docs.ambientcg.com/license/) | CC0 1.0 | The script downloads the `4K-JPG` zip of materials whose API technique is `surface-photogrammetry`. Procedural ambientCG materials are not in the catalog. |
| USGS 3DEP | US public domain | Clip a GeoTIFF and run `Tools/prepare_height.py --geotiff`. |
| Copernicus DEM GLO-30 | Copernicus Free and Open | Same height tool. Prefer this over FABDEM, which is non-commercial. |
| Fab / Megascans | Fab Standard, account required | Download in the editor with the Fab plugin into `/Game/Art/Megascans`. Do not commit the raw scans to this git repo. |
| Sonniss #GameAudioGDC | [Royalty-free EULA](https://sonniss.com/gdc-bundle-license/) | You download it yourself. The license forbids redistributing the files as a sound library, so they are not in git. |
| Freesound | Per-file. This project accepts CC0 only. | Search with the CC0 filter, field recordings, no music. Confirm the license on the file page before import. |

BBC RemArc sound effects are not used. Electric Dreams is a technique reference only; its content is not copied.

## Import paths

Textures become `/Game/Art/Terrain/<Biome>/<AssetName>_{D,N,R,H,AO}`.
Opaque scanned meshes become `/Game/Art/Meshes/<Biome>/<AssetName>` and are marked Nanite unless the note says the mesh is masked.
HDRIs become `/Game/Art/HDRI/<AssetName>`. They light reference captures. The playable sky is Sky Atmosphere plus volumetric clouds, not a purple sunset HDRI.

Normals from Poly Haven must be the OpenGL `nor_gl` set. Do not import `nor_dx`.

## Default download

```
python3 Tools/fetch_cc0.py
python3 Tools/fetch_cc0.py --res 2k
python3 Tools/fetch_cc0.py --resolve-only
python3 Tools/fetch_cc0.py --only pine_bark
```

`--res` accepts `1k`, `2k`, and `4k`. `8k` textures and EXR files are rejected.

Poly Haven stores some glTF geometry buffers under a path that contains `/gltf/8k/` even when the requested texture set is 4K. Those `.bin` files are the mesh the 4K glTF references, not 8K texture maps. The script downloads them so the glTF stays intact. It still refuses 8K texture resolutions and every EXR.

## Resolved files
"""


def request_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"Failed to read {url}: {last_error}")


def choose_file(record: dict, preferred: str) -> dict | None:
    if preferred in record:
        return record[preferred]
    if preferred == "png" and "jpg" in record:
        return record["jpg"]
    return None


def poly_texture_files(asset_id: str, res: str) -> list[dict]:
    payload = request_json(f"https://api.polyhaven.com/files/{asset_id}")
    found = []
    for map_name in POLYHAVEN_MAPS:
        maps = payload.get(map_name)
        if not isinstance(maps, dict) or res not in maps:
            if map_name in ("Diffuse", "nor_gl"):
                raise SystemExit(f"{asset_id} has no {res} {map_name}")
            continue
        chosen = choose_file(maps[res], "png")
        if chosen is None:
            raise SystemExit(f"{asset_id} {map_name} has neither png nor jpg at {res}")
        url = chosen["url"]
        if url.lower().endswith(".exr") or "/8k/" in url.lower():
            raise SystemExit(f"Refusing EXR or 8K url {url}")
        found.append(
            {
                "role": map_name,
                "url": url,
                "bytes": chosen.get("size"),
                "md5": chosen.get("md5"),
                "format": "png" if url.lower().endswith(".png") else "jpg",
            }
        )
    return found


def poly_model_files(asset_id: str, res: str) -> list[dict]:
    payload = request_json(f"https://api.polyhaven.com/files/{asset_id}")
    gltf_res = payload.get("gltf", {}).get(res, {}).get("gltf")
    if not gltf_res:
        raise SystemExit(f"{asset_id} has no {res} glTF")
    files = [
        {
            "role": "gltf",
            "relative": Path(gltf_res["url"]).name,
            "url": gltf_res["url"],
            "bytes": gltf_res.get("size"),
            "md5": gltf_res.get("md5"),
        }
    ]
    for relative, item in (gltf_res.get("include") or {}).items():
        url = item["url"]
        if url.lower().endswith(".exr"):
            continue
        files.append(
            {
                "role": "include",
                "relative": relative,
                "url": url,
                "bytes": item.get("size"),
                "md5": item.get("md5"),
            }
        )
    return files


def poly_hdri_file(asset_id: str, res: str) -> list[dict]:
    payload = request_json(f"https://api.polyhaven.com/files/{asset_id}")
    hdr = payload.get("hdri", {}).get(res, {}).get("hdr")
    if not hdr:
        raise SystemExit(f"{asset_id} has no {res} hdr")
    if hdr["url"].lower().endswith(".exr"):
        raise SystemExit(f"Refusing EXR for {asset_id}")
    return [
        {
            "role": "hdri",
            "url": hdr["url"],
            "bytes": hdr.get("size"),
            "md5": hdr.get("md5"),
            "format": "hdr",
        }
    ]


def ambient_file(asset_id: str, res: str, map_format: str) -> list[dict]:
    payload = request_json(
        "https://ambientcg.com/api/v3/assets"
        f"?id={asset_id}&include=downloads,technique,title,url"
    )
    assets = payload.get("assets") or []
    if not assets:
        raise SystemExit(f"ambientCG has no asset {asset_id}")
    asset = assets[0]
    technique = asset.get("technique")
    if technique != "surface-photogrammetry":
        raise SystemExit(f"{asset_id} technique is {technique}, not surface-photogrammetry")
    attribute = f"{res.upper()}-{'PNG' if map_format == 'png' else 'JPG'}"
    match = next((item for item in asset.get("downloads") or [] if item.get("attributes") == attribute), None)
    if match is None:
        raise SystemExit(f"{asset_id} has no {attribute} download")
    return [
        {
            "role": "zip",
            "url": match["url"],
            "bytes": match.get("size"),
            "md5": None,
            "format": attribute,
            "page": asset.get("url"),
            "technique": technique,
        }
    ]


def ue_path(kind: str, biome: str, asset_name: str) -> str:
    if kind == "texture":
        return f"/Game/Art/Terrain/{biome}/{asset_name}"
    if kind == "model":
        return f"/Game/Art/Meshes/{biome}/{asset_name}"
    if kind == "hdri":
        return f"/Game/Art/HDRI/{asset_name}"
    return f"/Game/Art/Terrain/{biome}/{asset_name}"


def resolve_catalog(res: str, map_format: str, only: str | None) -> list[dict]:
    catalog: list[dict] = []

    def keep(asset_id: str) -> bool:
        return only is None or only == asset_id

    for asset_id, biome, name, note in POLY_TEXTURES:
        if not keep(asset_id):
            continue
        catalog.append(
            {
                "source": "Poly Haven",
                "license": "CC0 1.0",
                "page": f"https://polyhaven.com/a/{asset_id}",
                "id": asset_id,
                "kind": "texture",
                "biome": biome,
                "ue_path": ue_path("texture", biome, name),
                "note": note,
                "files": poly_texture_files(asset_id, res),
            }
        )
    for asset_id, biome, name, note in POLY_MODELS:
        if not keep(asset_id):
            continue
        catalog.append(
            {
                "source": "Poly Haven",
                "license": "CC0 1.0",
                "page": f"https://polyhaven.com/a/{asset_id}",
                "id": asset_id,
                "kind": "model",
                "biome": biome,
                "ue_path": ue_path("model", biome, name),
                "note": note,
                "files": poly_model_files(asset_id, res),
            }
        )
    for asset_id, biome, name, note in POLY_HDRIS:
        if not keep(asset_id):
            continue
        catalog.append(
            {
                "source": "Poly Haven",
                "license": "CC0 1.0",
                "page": f"https://polyhaven.com/a/{asset_id}",
                "id": asset_id,
                "kind": "hdri",
                "biome": biome,
                "ue_path": ue_path("hdri", biome, name),
                "note": note,
                "files": poly_hdri_file(asset_id, res),
            }
        )
    for asset_id, biome, name, note in AMBIENT_MATERIALS:
        if not keep(asset_id):
            continue
        files = ambient_file(asset_id, res, map_format)
        catalog.append(
            {
                "source": "ambientCG",
                "license": "CC0 1.0",
                "page": files[0].get("page") or f"https://ambientcg.com/a/{asset_id}",
                "id": asset_id,
                "kind": "texture",
                "biome": biome,
                "ue_path": ue_path("texture", biome, name),
                "note": note,
                "files": files,
            }
        )
    if not catalog:
        raise SystemExit(f"--only {only} matched nothing in the catalog")
    return catalog


def dest_for(root: Path, entry: dict, res: str, file_info: dict) -> Path:
    asset_id = entry["id"]
    if entry["source"] == "ambientCG":
        return root / "ambientcg" / asset_id / f"{asset_id}_{file_info['format']}.zip"
    kind = entry["kind"]
    if kind == "texture":
        suffix = "png" if file_info["format"] == "png" else "jpg"
        return root / "polyhaven" / "textures" / asset_id / res / f"{asset_id}_{file_info['role']}.{suffix}"
    if kind == "hdri":
        return root / "polyhaven" / "hdris" / asset_id / f"{asset_id}_{res}.hdr"
    relative = file_info.get("relative") or Path(file_info["url"]).name
    return root / "polyhaven" / "models" / asset_id / res / relative


def display_path(dest: Path) -> str:
    try:
        return str(dest.relative_to(REPO_ROOT))
    except ValueError:
        return str(dest)


def download(url: str, dest: Path, expected_md5: str | None, expected_size: int | None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and expected_size and dest.stat().st_size == expected_size:
        if expected_md5 is None or hashlib.md5(dest.read_bytes()).hexdigest() == expected_md5:
            print(f"keep {display_path(dest)}")
            return
    temporary = dest.with_suffix(dest.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=180) as response, temporary.open("wb") as handle:
                while True:
                    chunk = response.read(1024 * 256)
                    if not chunk:
                        break
                    handle.write(chunk)
            break
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            temporary.unlink(missing_ok=True)
            time.sleep(1.5 * (attempt + 1))
    else:
        raise SystemExit(f"Failed to download {url}: {last_error}")
    data = temporary.read_bytes()
    if expected_md5 and hashlib.md5(data).hexdigest() != expected_md5:
        temporary.unlink(missing_ok=True)
        raise SystemExit(f"MD5 mismatch for {url}")
    temporary.replace(dest)
    print(f"got  {display_path(dest)} ({dest.stat().st_size} bytes)")


def write_manifest(catalog: list[dict], res: str) -> None:
    lines = [POLICY, "", f"Resolution requested: **{res}**. Generated entries: {len(catalog)}.", ""]
    total = 0
    for entry in catalog:
        lines.append(f"### {entry['id']}")
        lines.append("")
        lines.append(f"- Source: {entry['source']} ({entry['license']})")
        lines.append(f"- Page: {entry['page']}")
        lines.append(f"- Biome: {entry['biome']}")
        lines.append(f"- Unreal path: `{entry['ue_path']}`")
        if entry["note"]:
            lines.append(f"- Note: {entry['note']}")
        lines.append("")
        for file_info in entry["files"]:
            size = file_info.get("bytes") or 0
            total += size
            lines.append(
                f"- `{file_info['role']}` {size} bytes — {file_info['url']}"
            )
        lines.append("")
    lines.append(f"Catalog payload if every file is fetched: {total / (1024 * 1024):.1f} MiB.")
    lines.append("")
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text("\n".join(lines), encoding="utf-8")
    CATALOG_PATH.write_text(json.dumps({"resolution": res, "assets": catalog}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {MANIFEST_PATH.relative_to(REPO_ROOT)} and {CATALOG_PATH.relative_to(REPO_ROOT)}")
    print(f"Resolved payload {total / (1024 * 1024):.1f} MiB across {len(catalog)} assets.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--res", default="4k", help="1k, 2k, or 4k. 8k is rejected. Default: 4k.")
    parser.add_argument("--map-format", choices=("png", "jpg"), default="png", help="Preferred PBR map format. Default: png.")
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--only", help="Download or resolve a single asset id.")
    parser.add_argument("--resolve-only", action="store_true", help="Write the manifest and catalog, do not download.")
    args = parser.parse_args()
    res = args.res.lower()
    if res not in ALLOWED_RES:
        raise SystemExit(f"--res {args.res} is not allowed. Use 1k, 2k, or 4k. 8K EXR is intentionally unsupported.")
    catalog = resolve_catalog(res, args.map_format, args.only)
    write_manifest(catalog, res)
    if args.resolve_only:
        return
    for entry in catalog:
        for file_info in entry["files"]:
            download(file_info["url"], dest_for(args.dest, entry, res, file_info), file_info.get("md5"), file_info.get("bytes"))


if __name__ == "__main__":
    main()
