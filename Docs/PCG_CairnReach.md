# Cairn Reach PCG

This is the graph to build by hand in the UE 5.5 PCG editor. The bootstrap script does not create it. Node titles below are the 5.5 palette names. If a title was renamed, use the operation in the same bullet. Do not replace any of this with a uniform density scatter.

Create one PCG graph per biome, plus the shared river exclusion. Save them under `/Game/PCG/`.

| Graph | Data layer | Static mesh spawner output |
| --- | --- | --- |
| `PCG_Alpine_Trees` | `DL_Alpine` | `SM_Alpine_Pine_01`, `SM_Alpine_Fir_01` |
| `PCG_Alpine_Understory` | `DL_Alpine` | `SM_Alpine_Fern`, `SM_Alpine_Branches` |
| `PCG_Glacial_Rock` | `DL_Glacial` | `SM_Glacial_Boulder` |
| `PCG_Canyon_Moss` | `DL_Canyon` | `SM_Canyon_MossClump`, `SM_Canyon_MossRocks_01` |
| `PCG_Meadow_Grass` | `DL_Meadow` | `SM_Meadow_Grass_01`, `SM_Meadow_Grass_02` |
| `PCG_Coast_Rock` | `DL_Coast` | `SM_Coast_Rocks`, `SM_Coast_Cliff_01` |

Generation mode on every graph actor: **Generate On Load**, partitioned with the World Partition grid. Not Runtime Generation. Runtime generation does not keep collision or HLOD.

Seed on the graph settings: `48291`. Do not leave it at 0 if you duplicate the graph. A duplicate gets `48291 + biome index` (alpine 0, glacial 1, canyon 2, meadow 3, coast 4).

## Shared inputs

1. **Get Landscape Data**. No inputs. Output pin `Landscape`.
2. **Get Actor Data**. Actor Filter: the placed `WB_River`. Select `Spline`. Output pin `Spline`.
3. **Spline Sampler** on that spline.
   - Input pin `Spline` ← Get Actor Data `Spline`.
   - Mode: `Interior`.
   - Bounds: X `400`, Y `400`, Z `200` (centimeters). That is the 4 m bank.
   - Output pin `Spline Points`.
4. A second **Spline Sampler** for gravel, same spline, Bounds X/Y `600` (6 m), Z `150`.

Hero override: an actor of class **PCG Exclusion Volume** or a closed spline tagged `HeroExclude`, sampled the same way and subtracted at the end. The volume wins over the graph.

## Trees (`PCG_Alpine_Trees`)

Altitude gate for this graph: world Z from `50000` cm to `65000` cm (500–650 m). Other biomes change only this gate:

| Graph | World Z min cm | World Z max cm |
| --- | --- | --- |
| Alpine trees | 50000 | 65000 |
| Glacial rock | 18000 | 50000 |
| Canyon moss | 8000 | 25000 |
| Meadow grass | 4000 | 12000 |
| Coast rock | -500 | 12000 |

Graph, in order:

1. **Surface Sampler**
   - Input `Surface` ← Get Landscape Data `Landscape`.
   - Points Per Squared Meter: `0.015`.
   - Point Extents: `(300, 300, 800)`.
   - Looseness: `0.15`.
   - Output `Points`.
2. **Projection**
   - Input `Points` ← Surface Sampler.
   - Input `Surface` ← Landscape.
   - Project to `Surface`.
3. **Transform Points**
   - Set `$Density` from the projected points unchanged.
   - Scale Min `(0.85, 0.85, 0.85)`, Scale Max `(1.25, 1.25, 1.35)`.
   - Rotation Min Z `0`, Max Z `360`.
4. **Normal To Density**
   - Input points ← Transform Points.
   - Normal: `(0, 0, 1)`.
   - Offset: `0`.
   - Strength: `1`.
   - Density Mode: `Set`.
   - Flat ground (normal aligned with up) becomes density near 1. A 25° slope is `cos(25°) = 0.906`.
5. **Density Filter**
   - Lower Bound: `0.906`.
   - Upper Bound: `1`.
   - Invert: off.
   - This keeps slope under 25°.
6. Altitude. **Attribute Filter** is the 5.5 node. If the palette shows **Filter Attributes** instead, use that. It is not a second density.
   - Attribute: `$Position.Z`.
   - Min: the biome minimum from the table.
   - Max: the biome maximum.
   - Filter: `Inside`.
7. **Difference** against the 4 m river sampler.
   - Input `Source` ← altitude filter.
   - Input `Difference` ← 4 m Spline Sampler.
   - Density Function: `Binary`.
   - Mode: `Discrete`.
   - Points whose bounds overlap the spline volume are removed. That is the 4 m bank exclusion.
8. **Self Pruning**
   - Pruning Type: `Large to Small`.
   - Comparison: `Extents`.
   - Radius Similarity Factor: `0.6`.
   - The 300 cm extent times 0.6 is the crown spacing. Do not also run a uniform cull.
9. **Static Mesh Spawner**
   - Mesh entries: pine weight `0.62`, fir weight `0.38`.
   - Override collision: on.
   - The spawner actor’s Data Layer is `DL_Alpine`.

## Ferns under the canopy (`PCG_Alpine_Understory`)

Use the tree points after Self Pruning as `Trees`. Do not run another full-landscape scatter at tree density.

1. **Surface Sampler** at `0.4` points per square meter, extents `(15, 15, 10)`.
2. **Normal To Density**, normal `(0, 0, 1)`, Density Mode `Set`.
3. **Density Filter** Lower `0.819` (cos 35°), Upper `1`. Slope under 35°.
4. **Intersection**
   - Source: the filtered fern candidates.
   - Other: a **Transform Points** copy of `Trees` whose extents are multiplied to `(1.5, 1.5, 1)` of the crown (450 cm if the tree extent is 300).
   - Keeps ferns inside the canopy disc.
5. **Difference** against a second copy of `Trees` with extents `(40, 40, 80)` cm.
   - Density Function: `Binary`.
   - Removes the 0.4 m trunk disc.
6. **Static Mesh Spawner**: fern weight `0.75`, dry branches `0.25`. Data Layer `DL_Alpine`.

## Moss (`PCG_Canyon_Moss`)

Moss is the north-facing shaded wall. +Y is north. The south side of the valley has normals pointing +Y.

1. **Surface Sampler**, `0.2` points per square meter, extents `(40, 40, 20)`.
2. Slope band. **Normal To Density**, normal `(0, 0, 1)`, Density Mode `Set`.
3. **Density Filter** Lower `0.174` (cos 80°), Upper `0.766` (cos 40°).
   - That is slope from 40° to 80°. Flats and overhangs drop out.
4. Aspect. Second **Normal To Density** on a duplicate of the sampler, normal `(0, 1, 0)`, Density Mode `Set`.
5. **Density Filter** Lower `0.25`, Upper `1`.
   - Keeps `Normal.Y > 0.25`, the shaded face.
6. **Intersection** of the slope-band points and the aspect points.
7. **Difference** against the 4 m river sampler, same Binary / Discrete settings as the trees.
8. Spawner: `SM_Canyon_MossClump` weight `0.7`, `SM_Canyon_MossRocks_01` weight `0.3`. Data Layer `DL_Canyon`.

## Gravel

1. **Surface Sampler**, `0.8` points per square meter, extents `(12, 12, 8)`.
2. **Normal To Density** `(0, 0, 1)`, then **Density Filter** Lower `0.978` (cos 12°), Upper `1`. Slope under 12°.
3. **Intersection** with the 6 m spline sampler, not the 4 m one.
4. Spawner: `SM_Glacial_Boulder` at scale 0.15–0.4, plus the pebble textures are a material on those meshes, not a second scatter of the hero boulder. Data Layer `DL_Glacial` inside the glacial Z range, `DL_Canyon` inside the canyon Z range. Use two graph actors with the altitude filter, not one graph that ignores elevation.

## Curvature

PCG has no curvature node. Build it from four projections.

1. Start from the fern or moss points, call them `P`.
2. Four **Transform Points**, each adding one offset to `$Position` and nothing else:
   - `+200` cm X
   - `-200` cm X
   - `+200` cm Y
   - `-200` cm Y
3. **Projection** of each offset set back onto the landscape. Output the point `$Position.Z`.
4. **Attribute Math** (palette: Attribute > Attribute Math; older graphs called this Metadata Math Op):
   - `Curvature = (Z(+x) + Z(-x) + Z(+y) + Z(-y) - 4 * Z(P)) / 160000`
   - 160000 is `4 * 200²` in centimeters. The unit is 1/cm.
5. **Attribute Filter** on `Curvature`:
   - Ferns and leaf litter: Min `-1`, Max `-0.00015` (concave, holds water and litter).
   - Moss already has the aspect test. Intersect it with Min `-1`, Max `0` so moss does not sit on convex noses.
   - Gravel bars: Max `0.0002`, and only inside the 6 m river band. Convex bars in the braid stay rock, not grass.

## Snow

Only on `PCG_Alpine_Trees`’s landscape, as its own spawner or a material-driven layer. Do not spawn a snow mesh on the coast.

1. **Surface Sampler**, low density `0.05`, extents `(80, 80, 10)`.
2. **Attribute Filter** `$Position.Z` Min `60000` (600 m).
3. **Normal To Density** `(0, 0, 1)`, **Density Filter** Lower `0.819` (slope under 35°).
4. South-facing rejection: **Normal To Density** with normal `(0, -1, 0)`. **Density Filter** Upper `0.15`. `Normal.Y` negative is the sunny face. Drop those points.
5. There is no snow static mesh in the CC0 set. Drive `SnowAmount` on `M_CairnTerrain` from a vertex-painted or PCG-written weight, and use `T_Alpine_Snow` when `UseScannedAlbedo` is enabled. Do not scatter a white card.

## What the graph actor still needs

- Graph actor bounds cover only that biome’s kilometre, not the whole 8 km.
- Data Layer matches the table.
- HLOD layer `HL_Cairn`.
- After a graph cooks, walk the boundary between two biomes. If a pine stands in the meadow Z band, the altitude filter is on the wrong pin. The filter’s input is the points, and the output of the filter is what Self Pruning receives.
