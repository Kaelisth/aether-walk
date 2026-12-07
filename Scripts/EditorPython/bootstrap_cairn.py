"""Build the Cairn Reach map inside the Unreal Editor.

Run after the Cairn module has compiled:

    UnrealEditor-Cmd.exe Cairn.uproject -ExecutePythonScript=<repo>/Scripts/EditorPython/bootstrap_cairn.py

Or, with the editor open: Tools > Execute Python Script, and choose this file.

The script duplicates the OpenWorld template to /Game/Maps/CairnReach, builds
materials, physical materials, the weather collection, and the footstep MetaSounds.
UE 5.5 Python cannot create a Landscape. Import cairn_reach.r16 by hand with
Enable Edit Layers checked, then run the script again. The second run assigns the
terrain material, the runtime virtual texture, and the water zones.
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


def make_factory(*class_names):
    for name in class_names:
        factory_class = getattr(unreal, name, None)
        if factory_class is not None:
            return factory_class()
    fail(f"Missing asset factory. Tried: {', '.join(class_names)}")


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
        factory = make_factory("DataLayerAssetFactory", "DataLayerFactory")
        asset = get_or_create(asset_tools, name, folder, unreal.DataLayerAsset, factory)
        if not hasattr(subsystem, "create_data_layer_instance"):
            fail("DataLayerEditorSubsystem.create_data_layer_instance is missing. This script targets UE 5.5.")
        try:
            subsystem.create_data_layer_instance(asset)
            log(f"Data layer instance {name}")
        except Exception as exc:
            text = str(exc).lower()
            if "already" in text or "exist" in text or "duplicate" in text:
                log(f"Data layer instance {name} is already in the level.")
            else:
                fail(f"create_data_layer_instance({name}) failed: {exc}")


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


def landscape_import_steps(root: str, contract: dict) -> str:
    heightmap = os.path.join(root, "ContentSource", "dem", "cairn_reach.r16")
    return (
        "UE 5.5 Python cannot create a Landscape. Import the heightfield, then run this script again.\n"
        "1. Open Landscape mode and choose Import from File. Do not use Create New.\n"
        "2. Heightmap File: "
        f"{heightmap}\n"
        "   Enable Edit Layers: checked. Water carving cannot turn this on after the landscape exists.\n"
        f"   Section Size: {int(contract['section_size'])}. "
        f"Sections Per Component: {int(contract['sections_per_component'])}. "
        f"Number of Components: {int(contract['components_x'])} x {int(contract['components_y'])}.\n"
        f"   Scale X = Y = {float(contract['scale_xy_cm'])}, Z = {float(contract['z_scale_cm'])}.\n"
        "   Leave Flip Y Axis unchecked. Row 0 of the file is the south edge.\n"
        "3. Click Import. Save the level. Run Scripts/EditorPython/bootstrap_cairn.py again.\n"
        "   The second run assigns M_CairnTerrain, RVT_CairnTerrain, and the Water Zones."
    )


def configure_existing_landscape(landscape, material, rvt) -> None:
    if not set_prop(landscape, ("landscape_material",), material):
        fail("Could not assign M_CairnTerrain to the landscape.")
    try:
        current = list(landscape.get_editor_property("runtime_virtual_textures"))
    except Exception:
        current = []
    if rvt not in current:
        current.append(rvt)
        if not set_prop(landscape, ("runtime_virtual_textures",), current):
            fail("Could not add RVT_CairnTerrain to the landscape.")
    layers_on = None
    for prop in ("b_can_have_layers_content", "can_have_layers_content"):
        try:
            layers_on = landscape.get_editor_property(prop)
            break
        except Exception:
            continue
    if layers_on is False:
        warn("This landscape was imported without Enable Edit Layers. Water will not carve it. Reimport.")
    else:
        log("Landscape material and runtime virtual texture are assigned.")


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
    for actor in subsystem.get_all_level_actors():
        if actor.get_actor_label() == name:
            log(f"{name} is already in the level.")
            return actor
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
        make_factory("RuntimeVirtualTextureFactory"),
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
    source_pins = (source_pin,) if source_pin else ("", "RGB", "Result", "Output")
    dest_pins = dest_pin if isinstance(dest_pin, (tuple, list)) else (dest_pin,)
    for pin in source_pins:
        for target in dest_pins:
            if unreal.MaterialEditingLibrary.connect_material_expressions(source, pin, dest, target):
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


def build_terrain_material(asset_tools, mpc):
    factory = unreal.MaterialFactoryNew()
    material = get_or_create(asset_tools, "M_CairnTerrain", "/Game/Art/Materials", unreal.Material, factory)
    lib = unreal.MaterialEditingLibrary
    lib.delete_all_material_expressions(material)
    set_prop(material, ("b_used_with_landscape", "used_with_landscape"), True)

    uv = expr(material, unreal.MaterialExpressionTextureCoordinate, -1800, 0)
    tiling = scalar_param(material, "HexTiling", 8.0, -1800, 160)
    scaled_uv = multiply(material, uv, "", tiling, "", -1600, 80)
    ddx = expr(material, unreal.MaterialExpressionDDX, -1400, 220)
    ddy = expr(material, unreal.MaterialExpressionDDY, -1400, 340)
    connect(scaled_uv, "", ddx, "")
    connect(scaled_uv, "", ddy, "")
    hex_class = unreal.MaterialExpressionCairnHexTiling
    hex_node = expr(material, hex_class, -1500, 0)
    connect(uv, "", hex_node, "UV")
    connect(tiling, "", hex_node, "Tiling")
    derivative = getattr(unreal.TextureMipValueMode, "TMVM_DERIVATIVE", None)
    if derivative is None:
        fail("TextureMipValueMode.TMVM_DERIVATIVE is missing. Hex samples need derivative mips.")

    samples = []
    for index, pin in enumerate(("UV0", "UV1", "UV2")):
        sample = expr(material, unreal.MaterialExpressionTextureSampleParameter2D, -1100, index * 180)
        set_prop(sample, ("parameter_name",), "T_Albedo")
        if derivative is not None:
            set_prop(sample, ("mip_value_mode",), derivative)
        connect(hex_node, pin, sample, ("UVs", "Coordinates"))
        # Derivatives of the unoffset UV * Tiling. The hashed hex UVs must not drive the mip.
        connect(ddx, "", sample, ("DDX(UVs)", "DDX", "CoordinatesDX"))
        connect(ddy, "", sample, ("DDY(UVs)", "DDY", "CoordinatesDY"))
        weight = component_mask(material, hex_node, "", (index == 0, index == 1, index == 2, False), -800, index * 180)
        samples.append(multiply(material, sample, "RGB", weight, "", -600, index * 180))
    summed = add(material, samples[0], "", samples[1], "", -360, 80)
    summed = add(material, summed, "", samples[2], "", -180, 80)

    soil = expr(material, unreal.MaterialExpressionConstant3Vector, -360, 360)
    set_prop(soil, ("constant",), unreal.LinearColor(0.09, 0.075, 0.05, 1.0))
    use_scan = expr(material, unreal.MaterialExpressionStaticSwitchParameter, 40, 200)
    set_prop(use_scan, ("parameter_name",), "UseScannedAlbedo")
    set_prop(use_scan, ("default_value",), False)
    connect(soil, "", use_scan, "False")
    connect(summed, "", use_scan, "True")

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
    lib.delete_all_material_expressions(material)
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


def editor_world():
    subsystem = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if subsystem is None:
        fail("UnrealEditorSubsystem is not available.")
    return subsystem.get_editor_world()


def save_current_level() -> None:
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if levels is not None and hasattr(levels, "save_current_level"):
        levels.save_current_level()
        return
    unreal.EditorLoadingAndSavingUtils.save_current_level()


def open_map() -> None:
    map_path = "/Game/Maps/CairnReach"
    template = "/Engine/Maps/Templates/OpenWorld"
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if levels is None:
        fail("LevelEditorSubsystem is not available.")
    if unreal.EditorAssetLibrary.does_asset_exist(map_path):
        levels.load_level(map_path)
        log("Loaded existing CairnReach.")
        return
    if not unreal.EditorAssetLibrary.does_directory_exist("/Game/Maps"):
        unreal.EditorAssetLibrary.make_directory("/Game/Maps")
    duplicated = unreal.EditorAssetLibrary.duplicate_asset(template, map_path)
    if not duplicated:
        fail(f"Could not duplicate {template} to {map_path}.")
    levels.load_level(map_path)
    log("Created CairnReach by duplicating the OpenWorld template. World Partition is already enabled.")


def _first(value):
    if isinstance(value, tuple):
        return value[0]
    return value


def _class_name(namespace: str, name: str, variant: str):
    class_name = unreal.MetaSoundFrontendClassName()
    set_prop(class_name, ("namespace",), namespace)
    set_prop(class_name, ("name",), name)
    set_prop(class_name, ("variant",), variant)
    return class_name


def _add_metasound_node(builder, namespace: str, name: str, variant: str):
    added = builder.add_node_by_class_name(_class_name(namespace, name, variant))
    return _first(added)


def _connect_audio(builder, node, output_name: str, destination) -> None:
    output = _first(builder.find_node_output_by_name(node, output_name))
    builder.connect_nodes(output, destination)


def build_metasound(asset_name: str, folder: str, frequency: float, one_shot: bool) -> None:
    path = f"{folder}/{asset_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        log(f"{asset_name} already exists.")
        return
    subsystem = unreal.get_engine_subsystem(unreal.MetaSoundBuilderSubsystem)
    if subsystem is None or not hasattr(subsystem, "create_source_builder"):
        warn("MetaSoundBuilderSubsystem.create_source_builder is unavailable. Footstep assets were not created.")
        return
    if not unreal.EditorAssetLibrary.does_directory_exist(folder):
        unreal.EditorAssetLibrary.make_directory(folder)
    created = subsystem.create_source_builder(
        unreal.Name(asset_name),
        unreal.MetaSoundBuilderNodeOutputHandle(),
        unreal.MetaSoundBuilderNodeInputHandle(),
        [unreal.MetaSoundBuilderNodeInputHandle()],
        unreal.MetaSoundOutputAudioFormat.MONO,
        one_shot,
    )
    builder = _first(created)
    audio_inputs = created[3] if isinstance(created, tuple) and len(created) > 3 else []
    if not audio_inputs:
        warn(f"{asset_name}: builder did not return an audio output. The graph is in Docs/MetaSounds_Audio.md.")
        return
    sine = _add_metasound_node(builder, "UE", "Sine", "Audio")
    frequency_input = _first(builder.find_node_input_by_name(sine, "Frequency"))
    if hasattr(builder, "set_node_input_default"):
        try:
            builder.set_node_input_default(frequency_input, float(frequency))
        except Exception as exc:
            warn(f"{asset_name}: frequency default was not set ({exc}).")
    _connect_audio(builder, sine, "Audio", audio_inputs[0])
    options = unreal.MetaSoundBuilderOptions()
    set_prop(options, ("name",), unreal.Name(asset_name))
    set_prop(options, ("b_force_unique_class_name", "force_unique_class_name"), False)
    built = builder.build(None, options) if hasattr(builder, "build") else None
    document = _first(built) if built is not None else None
    if document is None:
        warn(f"{asset_name}: MetaSound builder did not return an asset.")
        return
    source = document.get_path_name().split(".")[0]
    if source != path and unreal.EditorAssetLibrary.does_asset_exist(source):
        unreal.EditorAssetLibrary.rename_asset(source, path)
    log(f"MetaSound {path} ({frequency:.0f} Hz, one_shot={one_shot}).")


def create_audio() -> None:
    footsteps = (
        ("MS_Footstep_Gravel", 180.0),
        ("MS_Footstep_WetMud", 90.0),
        ("MS_Footstep_Grass", 140.0),
        ("MS_Footstep_ShallowWater", 220.0),
        ("MS_Footstep_Wood", 160.0),
        ("MS_Footstep_Snow", 110.0),
        ("MS_Footstep_Rock", 200.0),
        ("MS_Footstep_Needles", 240.0),
    )
    try:
        for name, frequency in footsteps:
            build_metasound(name, "/Game/Audio/Footsteps", frequency, True)
        for name, frequency in (
            ("MS_Bed_Wind", 70.0),
            ("MS_Bed_Water", 55.0),
            ("MS_Bed_Birds", 880.0),
            ("MS_Bed_Rain", 400.0),
        ):
            build_metasound(name, "/Game/Audio/Ambience", frequency, False)
    except Exception as exc:
        warn(
            "MetaSound builder stopped early. The node-by-node graph is in Docs/MetaSounds_Audio.md. "
            f"Error: {exc}"
        )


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
    open_map()
    world = editor_world()
    create_data_layers(asset_tools)
    create_hlod(asset_tools, world)
    create_physical_materials(asset_tools)
    mpc = create_mpc(asset_tools)
    rvt = create_rvt(asset_tools)
    terrain = build_terrain_material(asset_tools, mpc)
    build_foliage_material(asset_tools, mpc)
    create_audio()
    place_post_process()
    place_atmosphere()

    landscape = find_landscape()
    if landscape is None:
        warn(landscape_import_steps(root, contract))
        save_current_level()
        unreal.EditorAssetLibrary.save_directory("/Game/Art")
        unreal.EditorAssetLibrary.save_directory("/Game/Audio")
        unreal.EditorAssetLibrary.save_directory("/Game/Maps")
        log("Materials are ready. Import the heightfield, then run the script again for water and the landscape material.")
        return

    configure_existing_landscape(landscape, terrain, rvt)
    heights, width, height = read_heights_cm(root, contract)
    samples = thalweg_samples(heights, width, height, float(contract["scale_xy_cm"]))
    place_water_zones(samples)
    place_water_bodies(samples)

    save_current_level()
    unreal.EditorAssetLibrary.save_directory("/Game/Art")
    unreal.EditorAssetLibrary.save_directory("/Game/Audio")
    unreal.EditorAssetLibrary.save_directory("/Game/Maps")
    log("Cairn Reach bootstrap finished.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
