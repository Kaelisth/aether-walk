"""Build the Cairn Reach map inside the Unreal Editor.

Run after the Cairn module has compiled:

    UnrealEditor-Cmd.exe Cairn.uproject -ExecutePythonScript=<repo>/Scripts/EditorPython/bootstrap_cairn.py

Or, with the editor open: Tools > Execute Python Script, and choose this file.

The script creates the World Partition map, imports the 8129x2033 heightfield with
edit layers enabled, places water zones and water bodies, and wires the terrain
and foliage master materials. Re-running it keeps assets that already exist and
does not import a second landscape.
"""

from __future__ import annotations

import array
import json
import os
import sys
import traceback


def repo_root() -> str:
    here = os.path.abspath(os.path.dirname(__file__))
    candidate = os.path.abspath(os.path.join(here, "..", ".."))
    if os.path.isfile(os.path.join(candidate, "Cairn.uproject")):
        return candidate
    raise RuntimeError("Could not find Cairn.uproject next to Scripts/EditorPython.")


def log(message: str) -> None:
    unreal.log(f"[Cairn] {message}")


def warn(message: str) -> None:
    unreal.log_warning(f"[Cairn] {message}")


def fail(message: str) -> None:
    unreal.log_error(f"[Cairn] {message}")
    raise RuntimeError(message)


def set_prop(obj, names, value) -> bool:
    for name in names:
        try:
            obj.set_editor_property(name, value)
            return True
        except Exception:
            continue
    return False


def get_or_create(asset_tools, name: str, folder: str, asset_class, factory):
    path = f"{folder}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    if not unreal.EditorAssetLibrary.does_directory_exist(folder):
        unreal.EditorAssetLibrary.make_directory(folder)
    asset = asset_tools.create_asset(name, folder, asset_class, factory)
    if asset is None:
        fail(f"Could not create {path}")
    return asset


def enable_world_partition(world) -> None:
    settings = world.get_world_settings()
    if set_prop(settings, ("b_enable_world_partition", "enable_world_partition"), True):
        log("World Partition enabled on world settings.")
        return
    partition = None
    try:
        partition = world.get_editor_property("world_partition")
    except Exception:
        partition = None
    if partition is None:
        fail("Could not enable World Partition. The world settings property was rejected.")
    log("World Partition object is already present.")


def create_data_layers(asset_tools) -> None:
    subsystem = unreal.get_editor_subsystem(unreal.DataLayerEditorSubsystem)
    if subsystem is None:
        fail("DataLayerEditorSubsystem is not available.")
    names = (
        "DL_Alpine",
        "DL_Glacial",
        "DL_Canyon",
        "DL_Meadow",
        "DL_Coast",
        "DL_Hero",
        "DL_Audio",
        "DL_Water",
    )
    folder = "/Game/Maps/DataLayers"
    for name in names:
        asset = get_or_create(asset_tools, name, folder, unreal.DataLayerAsset, None)
        created = False
        for method_name in ("add_data_layer", "create_data_layer"):
            method = getattr(subsystem, method_name, None)
            if method is None:
                continue
            try:
                method(asset)
                created = True
                break
            except TypeError:
                try:
                    params = unreal.DataLayerCreationParameters()
                    set_prop(params, ("data_layer_asset",), asset)
                    set_prop(params, ("is_private", "b_is_private"), False)
                    method(params)
                    created = True
                    break
                except Exception as exc:
                    warn(f"{method_name}({name}) failed: {exc}")
            except Exception as exc:
                warn(f"{method_name}({name}) failed: {exc}")
        if not created:
            warn(f"Data layer asset {name} exists at {folder}, but no editor method accepted it.")
        else:
            log(f"Data layer {name}")


def create_hlod(asset_tools, world) -> None:
    hlod_class = getattr(unreal, "WorldPartitionHLODLayer", None) or getattr(unreal, "HLODLayer", None)
    if hlod_class is None:
        fail("Neither WorldPartitionHLODLayer nor HLODLayer is exposed to Python.")
    layer = get_or_create(asset_tools, "HL_Cairn", "/Game/Maps", hlod_class, None)
    settings = world.get_world_settings()
    if not set_prop(settings, ("default_hlod_layer", "hlod_layer"), layer):
        warn("HLOD asset HL_Cairn was created, but World Settings has no default HLOD property.")
    else:
        log("Default HLOD layer is HL_Cairn.")


def load_contract(root: str) -> dict:
    path = os.path.join(root, "ContentSource", "dem", "cairn_reach.json")
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def read_heights_cm(root: str, contract: dict):
    path = os.path.join(root, "ContentSource", "dem", "cairn_reach.r16")
    width = int(contract["width"])
    height = int(contract["height"])
    count = width * height
    raw = array.array("H")
    with open(path, "rb") as handle:
        raw.fromfile(handle, count)
    if sys.byteorder != "little":
        raw.byteswap()
    z_scale = float(contract["z_scale_cm"])
    # World centimeters. 32768 is sea level. Matches prepare_height.py.
    scale = z_scale / 128.0
    return [((value - 32768) * scale) for value in raw], width, height


def find_landscape():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    for actor in actors:
        if isinstance(actor, unreal.Landscape):
            return actor
    return None


def import_landscape(contract: dict, heights_cm, width: int, height: int):
    existing = find_landscape()
    if existing is not None:
        log("Landscape already exists. Leaving the heightfield alone.")
        return existing

    landscapes = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
    if landscapes is None or not hasattr(landscapes, "create_landscape"):
        fail("LandscapeEditorSubsystem.create_landscape is not available in this editor.")

    scale = unreal.Vector(
        float(contract["scale_xy_cm"]),
        float(contract["scale_xy_cm"]),
        float(contract["z_scale_cm"]),
    )
    landscape = landscapes.create_landscape(
        unreal.Vector(400000.0, 100000.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
        scale,
        unreal.IntPoint(int(contract["components_x"]), int(contract["components_y"])),
        int(contract["sections_per_component"]),
        int(contract["section_size"]),
    )
    if landscape is None:
        fail("create_landscape returned None.")

    enabled = set_prop(landscape, ("b_can_have_layers_content", "can_have_layers_content"), True)
    if not enabled:
        fail("Could not enable Landscape edit layers. Water carving requires bCanHaveLayersContent at creation.")
    log("Landscape edit layers are on.")

    written = False
    last_error = None
    for layer_name in ("", "Layer", "Height"):
        try:
            landscapes.set_heightmap_data(landscape, layer_name, heights_cm)
            written = True
            log(f"Heightfield written ({width}x{height}) on layer '{layer_name}'.")
            break
        except Exception as exc:
            last_error = exc
    if not written:
        fail(f"set_heightmap_data failed: {last_error}")

    recenter_landscape(landscape)
    return landscape


def recenter_landscape(landscape) -> None:
    origin, extent = landscape.get_actor_bounds(False)
    minimum = unreal.Vector(origin.x - extent.x, origin.y - extent.y, 0.0)
    # Height values are already centimeters relative to sea level. Do not shift Z.
    delta = unreal.Vector(-minimum.x, -minimum.y, 0.0)
    location = landscape.get_actor_location()
    landscape.set_actor_location(
        unreal.Vector(location.x + delta.x, location.y + delta.y, location.z + delta.z),
        False,
        False,
    )
    origin, extent = landscape.get_actor_bounds(False)
    log(
        "Landscape bounds min "
        f"({origin.x - extent.x:.0f}, {origin.y - extent.y:.0f}) "
        f"max ({origin.x + extent.x:.0f}, {origin.y + extent.y:.0f})."
    )


def thalweg_samples(heights_cm, width: int, height: int, scale_xy: float, stride: int = 64):
    samples = []
    for x in range(0, width, stride):
        best_y = 0
        best_z = 1.0e12
        for y in range(height):
            z = heights_cm[y * width + x]
            if z < best_z:
                best_z = z
                best_y = y
        samples.append((x * scale_xy, best_y * scale_xy, best_z))
    return samples


def spawn(actor_class, location, name: str):
    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = subsystem.spawn_actor_from_class(actor_class, unreal.Vector(location[0], location[1], location[2]))
    if actor is None:
        fail(f"Could not spawn {name}.")
    actor.set_actor_label(name)
    return actor


def zone_covers(zone, points, margin_cm: float) -> bool:
    try:
        extent = zone.get_editor_property("zone_extent")
        full_x = float(extent.x)
        full_y = float(extent.y)
    except Exception:
        return False
    location = zone.get_actor_location()
    min_x = location.x - full_x * 0.5 + margin_cm
    max_x = location.x + full_x * 0.5 - margin_cm
    min_y = location.y - full_y * 0.5 + margin_cm
    max_y = location.y + full_y * 0.5 - margin_cm
    for x, y, _z in points:
        if x < min_x or x > max_x or y < min_y or y > max_y:
            return False
    return True


def place_water_zones(samples) -> None:
    # Full width and height, centimeters. Centers sit on the 8 km reach.
    specs = (
        ("WZ_Tarn", (80000.0, 100000.0, 50000.0), (200000.0, 120000.0), 0.00, 0.20, False),
        ("WZ_Glacial", (240000.0, 100000.0, 40000.0), (200000.0, 140000.0), 0.20, 0.40, False),
        ("WZ_Canyon", (408000.0, 100000.0, 20000.0), (200000.0, 80000.0), 0.40, 0.62, False),
        ("WZ_Meadow", (584000.0, 100000.0, 8000.0), (180000.0, 140000.0), 0.62, 0.84, False),
        ("WZ_Coast", (736000.0, 100000.0, 0.0), (180000.0, 240000.0), 0.84, 1.01, True),
    )
    for name, location, extent, u0, u1, far_mesh in specs:
        zone = spawn(unreal.WaterZone, location, name)
        set_prop(zone, ("zone_extent",), unreal.Vector2D(extent[0], extent[1]))
        set_prop(zone, ("render_target_resolution",), unreal.IntPoint(2048, 2048))
        segment = [sample for sample in samples if u0 * 800000.0 <= sample[0] <= u1 * 800000.0]
        if segment and not zone_covers(zone, segment, 20000.0):
            set_prop(zone, ("zone_extent",), unreal.Vector2D(extent[0] * 2.0, extent[1] * 2.0))
            log(f"{name} extent doubled once. The first value behaved like a half-extent.")
        if segment and not zone_covers(zone, segment, 20000.0):
            fail(f"{name} still does not cover its river samples with a 200 m margin.")
        if far_mesh:
            set_prop(zone, ("far_distance_mesh_extent", "far_distance_mesh_distance"), 800000.0)
        log(f"Water zone {name}")


def write_spline(actor, points, closed: bool) -> None:
    spline = actor.get_component_by_class(unreal.SplineComponent)
    if spline is None:
        fail(f"{actor.get_actor_label()} has no spline.")
    spline.clear_spline_points()
    for point in points:
        spline.add_spline_point(unreal.Vector(point[0], point[1], point[2]), unreal.SplineCoordinateSpace.WORLD, False)
    spline.set_closed_loop(closed, True)
    spline.update_spline()


def place_water_bodies(samples) -> None:
    if len(samples) < 8:
        fail("Not enough thalweg samples to build the river.")
    shore_x = 760000.0
    for x, _y, z in samples:
        if z <= 50.0:
            shore_x = x
            break

    river_points = [(x, y, z + 30.0) for x, y, z in samples if x < shore_x - 4000.0 and z > 80.0]
    river = spawn(unreal.WaterBodyRiver, river_points[0], "WB_River")
    write_spline(river, river_points, False)
    log(f"River spline has {len(river_points)} points.")

    tarn = min(samples, key=lambda sample: sample[2] if sample[0] < 160000.0 else 1.0e12)
    water_z = tarn[2] + 4000.0
    radius = 8000.0
    lake_points = []
    for index in range(8):
        angle = index / 8.0 * 6.28318530718
        lake_points.append((tarn[0] + radius * math_cos(angle), tarn[1] + radius * math_sin(angle), water_z))
    lake = spawn(unreal.WaterBodyLake, lake_points[0], "WB_Tarn")
    write_spline(lake, lake_points, True)
    log(f"Tarn water surface at {water_z / 100.0:.1f} m.")

    ocean_points = [(shore_x, y, 0.0) for y in (20000.0, 50000.0, 100000.0, 150000.0, 180000.0)]
    ocean = spawn(unreal.WaterBodyOcean, ocean_points[0], "WB_Ocean")
    write_spline(ocean, ocean_points, False)
    log(f"Ocean shoreline at x={shore_x / 100.0:.0f} m, z=0.")


def math_cos(angle: float) -> float:
    import math
    return math.cos(angle)


def math_sin(angle: float) -> float:
    import math
    return math.sin(angle)


def create_physical_materials(asset_tools) -> None:
    specs = (
        ("PM_Gravel", unreal.PhysicalSurface.SURFACE_TYPE1),
        ("PM_WetMud", unreal.PhysicalSurface.SURFACE_TYPE2),
        ("PM_Grass", unreal.PhysicalSurface.SURFACE_TYPE3),
        ("PM_ShallowWater", unreal.PhysicalSurface.SURFACE_TYPE4),
        ("PM_Wood", unreal.PhysicalSurface.SURFACE_TYPE5),
        ("PM_Snow", unreal.PhysicalSurface.SURFACE_TYPE6),
        ("PM_Rock", unreal.PhysicalSurface.SURFACE_TYPE7),
        ("PM_Needles", unreal.PhysicalSurface.SURFACE_TYPE8),
    )
    for name, surface in specs:
        factory = unreal.PhysicalMaterialFactoryNew()
        asset = get_or_create(asset_tools, name, "/Game/Art/Physics", unreal.PhysicalMaterial, factory)
        if not set_prop(asset, ("surface_type",), surface):
            fail(f"Could not set surface type on {name}.")
        log(name)


def create_mpc(asset_tools):
    factory = unreal.MaterialParameterCollectionFactoryNew()
    mpc = get_or_create(
        asset_tools,
        "MPC_CairnWeather",
        "/Game/Art/Materials",
        unreal.MaterialParameterCollection,
        factory,
    )
    defaults = (
        ("Wetness", 0.15),
        ("RainIntensity", 0.0),
        ("WindStrength", 1.0),
        ("WindGust", 0.05),
        ("PuddleAmount", 0.05),
        ("SnowAmount", 0.0),
        ("FogDensity", 0.015),
        ("CloudCoverage", 0.25),
        ("TimeOfDayHours", 8.0),
    )
    params = []
    for name, value in defaults:
        param = unreal.CollectionScalarParameter()
        set_prop(param, ("parameter_name",), name)
        set_prop(param, ("default_value",), value)
        params.append(param)
    if not set_prop(mpc, ("scalar_parameters",), params):
        fail("Could not write MPC_CairnWeather scalar parameters.")
    log("MPC_CairnWeather")
    return mpc


def create_rvt(asset_tools):
    rvt = get_or_create(
        asset_tools,
        "RVT_CairnTerrain",
        "/Game/Art/VirtualTextures",
        unreal.RuntimeVirtualTexture,
        None,
    )
    material_type = getattr(unreal, "RuntimeVirtualTextureMaterialType", None)
    if material_type is not None:
        preferred = getattr(material_type, "BASE_COLOR_NORMAL_ROUGHNESS", None)
        if preferred is not None:
            set_prop(rvt, ("material_type",), preferred)
    volume = spawn(unreal.RuntimeVirtualTextureVolume, (400000.0, 100000.0, 0.0), "RVT_CairnVolume")
    component = volume.get_component_by_class(unreal.RuntimeVirtualTextureComponent)
    if component is None:
        fail("Runtime virtual texture volume has no virtual texture component.")
    set_prop(component, ("virtual_texture",), rvt)
    box = volume.get_component_by_class(unreal.BoxComponent)
    if box is not None:
        box.set_box_extent(unreal.Vector(420000.0, 120000.0, 120000.0), False)
    log("RVT_CairnTerrain volume covers the reach.")
    return rvt


def connect(source, source_pin: str, dest, dest_pin: str) -> None:
    pins = (source_pin,) if source_pin else ("", "RGB", "Result", "Output")
    for pin in pins:
        if unreal.MaterialEditingLibrary.connect_material_expressions(source, pin, dest, dest_pin):
            return
    fail(f"Could not connect '{source_pin}' to {dest_pin}.")


def connect_property(source, source_pin: str, material_property) -> None:
    pins = (source_pin,) if source_pin else ("", "RGB", "Result", "Output")
    for pin in pins:
        try:
            if unreal.MaterialEditingLibrary.connect_material_property(source, pin, material_property):
                return
        except Exception:
            continue
    fail(f"Could not connect '{source_pin}' to {material_property}.")


def expr(material, expression_class, x: int, y: int):
    node = unreal.MaterialEditingLibrary.create_material_expression(material, expression_class, x, y)
    if node is None:
        fail(f"Could not create {expression_class}.")
    return node


def scalar_param(material, name: str, default: float, x: int, y: int):
    node = expr(material, unreal.MaterialExpressionScalarParameter, x, y)
    set_prop(node, ("parameter_name",), name)
    set_prop(node, ("default_value",), default)
    return node


def collection_param(material, mpc, name: str, x: int, y: int):
    node = expr(material, unreal.MaterialExpressionCollectionParameter, x, y)
    set_prop(node, ("collection",), mpc)
    set_prop(node, ("parameter_name",), name)
    return node


def component_mask(material, source, source_pin: str, rgba, x: int, y: int):
    node = expr(material, unreal.MaterialExpressionComponentMask, x, y)
    set_prop(node, ("r",), rgba[0])
    set_prop(node, ("g",), rgba[1])
    set_prop(node, ("b",), rgba[2])
    set_prop(node, ("a",), rgba[3])
    connect(source, source_pin, node, "")
    return node


def multiply(material, a, a_pin, b, b_pin, x, y):
    node = expr(material, unreal.MaterialExpressionMultiply, x, y)
    connect(a, a_pin, node, "A")
    connect(b, b_pin, node, "B")
    return node


def add(material, a, a_pin, b, b_pin, x, y):
    node = expr(material, unreal.MaterialExpressionAdd, x, y)
    connect(a, a_pin, node, "A")
    connect(b, b_pin, node, "B")
    return node


def build_terrain_material(asset_tools, mpc, rvt):
    factory = unreal.MaterialFactoryNew()
    material = get_or_create(asset_tools, "M_CairnTerrain", "/Game/Art/Materials", unreal.Material, factory)
    existing = None
    try:
        existing = material.get_editor_property("expressions")
    except Exception:
        existing = None
    if existing:
        log("M_CairnTerrain already has a graph.")
        return material
    set_prop(material, ("b_used_with_landscape", "used_with_landscape"), True)
    lib = unreal.MaterialEditingLibrary

    uv = expr(material, unreal.MaterialExpressionTextureCoordinate, -1800, 0)
    tiling = scalar_param(material, "HexTiling", 8.0, -1800, 160)
    hex_class = unreal.MaterialExpressionCairnHexTiling
    hex_node = expr(material, hex_class, -1500, 0)
    connect(uv, "", hex_node, "UV")
    connect(tiling, "", hex_node, "Tiling")

    samples = []
    for index, pin in enumerate(("UV0", "UV1", "UV2")):
        sample = expr(material, unreal.MaterialExpressionTextureSampleParameter2D, -1100, index * 180)
        set_prop(sample, ("parameter_name",), "T_Albedo")
        connect(hex_node, pin, sample, "UVs")
        weight = component_mask(material, hex_node, "", (index == 0, index == 1, index == 2, False), -800, index * 180)
        samples.append(multiply(material, sample, "RGB", weight, "", -600, index * 180))
    summed = add(material, samples[0], "", samples[1], "", -360, 80)
    summed = add(material, summed, "", samples[2], "", -180, 80)

    soil = expr(material, unreal.MaterialExpressionConstant3Vector, -360, 360)
    set_prop(soil, ("constant",), unreal.LinearColor(0.09, 0.075, 0.05, 1.0))
    use_scan = expr(material, unreal.MaterialExpressionStaticSwitchParameter, 40, 200)
    set_prop(use_scan, ("parameter_name",), "UseScannedAlbedo")
    set_prop(use_scan, ("default_value",), False)
    connect(soil, "", use_scan, "A")
    connect(summed, "", use_scan, "B")

    world = expr(material, unreal.MaterialExpressionWorldPosition, -200, 520)
    camera = expr(material, unreal.MaterialExpressionCameraPositionWS, -200, 680)
    distance = expr(material, unreal.MaterialExpressionDistance, 40, 600)
    connect(world, "", distance, "A")
    connect(camera, "", distance, "B")
    near_cm = scalar_param(material, "MicroDistanceCm", 800.0, -200, 840)
    far_cm = scalar_param(material, "MacroDistanceCm", 8000.0, -200, 980)
    macro = expr(material, unreal.MaterialExpressionConstant3Vector, 40, 820)
    set_prop(macro, ("constant",), unreal.LinearColor(0.07, 0.065, 0.05, 1.0))
    distance_blend = expr(material, unreal.MaterialExpressionCairnDistanceBlend, 280, 520)
    connect(use_scan, "", distance_blend, "NearColor")
    connect(macro, "", distance_blend, "FarColor")
    connect(distance, "", distance_blend, "DistanceCm")
    connect(near_cm, "", distance_blend, "NearCm")
    connect(far_cm, "", distance_blend, "FarCm")

    normal = expr(material, unreal.MaterialExpressionVertexNormalWS, 280, 900)
    roughness = scalar_param(material, "Roughness", 0.82, 280, 1040)
    porosity = scalar_param(material, "Porosity", 0.55, 280, 1160)
    height = scalar_param(material, "Height01", 0.45, 280, 1280)
    wetness = collection_param(material, mpc, "Wetness", 80, 1160)
    puddle = collection_param(material, mpc, "PuddleAmount", 80, 1280)
    wet = expr(material, unreal.MaterialExpressionCairnWetness, 560, 700)
    connect(distance_blend, "", wet, "Albedo")
    connect(roughness, "", wet, "Roughness")
    connect(normal, "", wet, "WorldNormal")
    connect(height, "", wet, "Height01")
    connect(porosity, "", wet, "Porosity")
    connect(wetness, "", wet, "Wetness")
    connect(puddle, "", wet, "PuddleAmount")

    connect_property(wet, "", unreal.MaterialProperty.MP_BASE_COLOR)
    connect_property(wet, "RoughnessOut", unreal.MaterialProperty.MP_ROUGHNESS)
    connect_property(normal, "", unreal.MaterialProperty.MP_NORMAL)

    rvt_out = expr(material, unreal.MaterialExpressionRuntimeVirtualTextureOutput, 900, 700)
    set_prop(rvt_out, ("virtual_texture",), rvt)
    connect(wet, "", rvt_out, "BaseColor")
    connect(wet, "RoughnessOut", rvt_out, "Roughness")

    lib.recompile_material(material)
    lib.layout_material_expressions(material)
    log("M_CairnTerrain")

    instance_factory = unreal.MaterialInstanceConstantFactoryNew()
    instance = get_or_create(
        asset_tools,
        "MI_CairnTerrain",
        "/Game/Art/Materials",
        unreal.MaterialInstanceConstant,
        instance_factory,
    )
    lib.set_material_instance_parent(instance, material)
    return material


def build_foliage_material(asset_tools, mpc):
    lib = unreal.MaterialEditingLibrary
    factory = unreal.MaterialFactoryNew()
    material = get_or_create(asset_tools, "M_CairnFoliageTrunk", "/Game/Art/Materials", unreal.Material, factory)
    existing = None
    try:
        existing = material.get_editor_property("expressions")
    except Exception:
        existing = None
    if existing:
        log("M_CairnFoliageTrunk already has a graph.")
        return material
    set_prop(material, ("two_sided", "b_two_sided"), True)

    albedo = expr(material, unreal.MaterialExpressionConstant3Vector, -200, 0)
    set_prop(albedo, ("constant",), unreal.LinearColor(0.045, 0.055, 0.03, 1.0))
    connect_property(albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = scalar_param(material, "Roughness", 0.78, -200, 160)
    connect_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    world = expr(material, unreal.MaterialExpressionWorldPosition, -900, 360)
    obj = expr(material, unreal.MaterialExpressionObjectPositionWS, -900, 520)
    delta = expr(material, unreal.MaterialExpressionSubtract, -640, 420)
    connect(world, "", delta, "A")
    connect(obj, "", delta, "B")
    local_z = component_mask(material, delta, "", (False, False, True, False), -420, 420)
    bounds = expr(material, unreal.MaterialExpressionObjectBounds, -900, 700)
    bounds_z = component_mask(material, bounds, "", (False, False, True, False), -420, 700)
    divided = expr(material, unreal.MaterialExpressionDivide, -180, 540)
    connect(local_z, "", divided, "A")
    connect(bounds_z, "", divided, "B")
    height = expr(material, unreal.MaterialExpressionSaturate, 20, 540)
    connect(divided, "", height, "")

    strength = collection_param(material, mpc, "WindStrength", -180, 760)
    gust = collection_param(material, mpc, "WindGust", -180, 900)
    time_node = expr(material, unreal.MaterialExpressionTime, -180, 1040)
    wind = expr(material, unreal.MaterialExpressionCairnWind, 260, 640)
    connect(world, "", wind, "WorldPosition")
    connect(obj, "", wind, "ObjectPosition")
    connect(height, "", wind, "Height01")
    connect(strength, "", wind, "Strength")
    connect(gust, "", wind, "Gust")
    connect(time_node, "", wind, "TimeSeconds")
    connect_property(wind, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    lib.recompile_material(material)
    lib.layout_material_expressions(material)
    instance = get_or_create(
        asset_tools,
        "MI_CairnFoliageTrunk",
        "/Game/Art/Materials",
        unreal.MaterialInstanceConstant,
        unreal.MaterialInstanceConstantFactoryNew(),
    )
    lib.set_material_instance_parent(instance, material)
    log("M_CairnFoliageTrunk")
    return material


def place_post_process() -> None:
    volume = spawn(unreal.PostProcessVolume, (400000.0, 100000.0, 20000.0), "PPV_Cairn")
    set_prop(volume, ("b_unbound", "unbound"), True)
    try:
        settings = volume.get_editor_property("settings")
    except Exception:
        warn("Post process volume spawned, but its settings struct could not be read.")
        return
    assignments = {
        "override_auto_exposure_bias": True,
        "auto_exposure_bias": 0.0,
        "override_auto_exposure_min_brightness": True,
        "auto_exposure_min_brightness": 6.0,
        "override_auto_exposure_max_brightness": True,
        "auto_exposure_max_brightness": 16.0,
        "override_bloom_intensity": True,
        "bloom_intensity": 0.2,
        "override_bloom_threshold": True,
        "bloom_threshold": 2.0,
        "override_vignette_intensity": True,
        "vignette_intensity": 0.2,
        "override_lens_flare_intensity": True,
        "lens_flare_intensity": 0.0,
    }
    for name, value in assignments.items():
        try:
            setattr(settings, name, value)
        except Exception:
            warn(f"Post process field {name} was not set.")
    set_prop(volume, ("settings",), settings)
    log("Unbound post process: EV100 6 to 16, bloom 0.2, vignette 0.2.")


def place_atmosphere() -> None:
    atmosphere_class = getattr(unreal, "CairnAtmosphereController", None)
    if atmosphere_class is None:
        warn("CairnAtmosphereController is not loaded. Compile the Cairn module and run the script again.")
        return
    spawn(atmosphere_class, (0.0, 0.0, 0.0), "CairnAtmosphere")
    log("Placed CairnAtmosphere.")


def open_map(asset_tools) -> None:
    map_path = "/Game/Maps/CairnReach"
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if unreal.EditorAssetLibrary.does_asset_exist(map_path):
        levels.load_level(map_path)
        log("Loaded existing CairnReach.")
        return
    if not unreal.EditorAssetLibrary.does_directory_exist("/Game/Maps"):
        unreal.EditorAssetLibrary.make_directory("/Game/Maps")
    levels.new_level(map_path)
    log("Created /Game/Maps/CairnReach.")


def main() -> None:
    global unreal
    try:
        import unreal as unreal_module
    except ImportError as exc:
        raise SystemExit("Run bootstrap_cairn.py inside the Unreal Editor.") from exc
    unreal = unreal_module

    root = repo_root()
    contract = load_contract(root)
    if int(contract["width"]) != 8129 or int(contract["height"]) != 2033:
        fail(f"Height contract is {contract['width']}x{contract['height']}, expected 8129x2033.")

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    open_map(asset_tools)
    world = unreal.EditorLevelLibrary.get_editor_world()
    enable_world_partition(world)
    create_data_layers(asset_tools)
    create_hlod(asset_tools, world)

    heights, width, height = read_heights_cm(root, contract)
    landscape = import_landscape(contract, heights, width, height)
    samples = thalweg_samples(heights, width, height, float(contract["scale_xy_cm"]))
    place_water_zones(samples)
    place_water_bodies(samples)
    create_physical_materials(asset_tools)
    mpc = create_mpc(asset_tools)
    rvt = create_rvt(asset_tools)
    terrain = build_terrain_material(asset_tools, mpc, rvt)
    build_foliage_material(asset_tools, mpc)
    if landscape is not None:
        set_prop(landscape, ("landscape_material",), terrain)
    place_post_process()
    place_atmosphere()

    unreal.EditorLevelLibrary.save_current_level()
    unreal.EditorAssetLibrary.save_directory("/Game/Art")
    unreal.EditorAssetLibrary.save_directory("/Game/Maps")
    log("Cairn Reach bootstrap finished.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
