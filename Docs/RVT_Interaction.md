# RVT, footprints, and foliage contact

The bootstrap creates `RVT_CairnTerrain` and a volume that covers the reach. After a landscape is in the level, the script assigns that asset on the landscape and wires Base Color and Roughness into the Runtime Virtual Texture Output node. The output node has no virtual-texture property. The footprint writer below is still built by hand.

`UCairnFootstepComponent` already traces the ground and plays the surface sound. It does not draw the print. The print is a mesh the material writes into the runtime virtual texture.

## RVT asset

`/Game/Art/VirtualTextures/RVT_CairnTerrain`

| Property | Value |
| --- | --- |
| Virtual Texture material type | Base Color, Normal, Roughness |
| Size of each tile | 128 |
| Remove low mips | off |
| Continuous Update | on, while you are standing on a print. Off for a baked pass. |

The volume `RVT_CairnVolume` is centered at `(400000, 100000, 0)` cm with box extent `(420000, 120000, 120000)`. If you move the landscape, move this volume with it. A mesh outside the volume does not write and does not sample.

On the landscape actor, **Runtime Virtual Textures** includes `RVT_CairnTerrain`. Draw in Virtual Texture is on for the landscape.

## Landscape output (already connected by bootstrap)

`M_CairnTerrain` has **Runtime Virtual Texture Output**.

| Pin on the RVT Output | Source |
| --- | --- |
| `BaseColor` | Cairn Wetness main output |
| `Roughness` | Cairn Wetness `RoughnessOut` |

Do not also connect the dry albedo. The virtual texture should show the wet result, or rocks that sample it will ignore puddles.

## Sampling the terrain onto a rock

On `M_CairnRock` (duplicate `MI_CairnTerrain`’s parent logic, or add these nodes beside the hex blend):

1. **Runtime Virtual Texture Sample**
   - Virtual Texture: `RVT_CairnTerrain`
   - Material Type: Base Color, Normal, Roughness
2. World Position goes to the sample automatically. Do not feed a triplanar UV into this node.
3. **Lerp**
   - `A`: the rock’s own hex-blended albedo
   - `B`: RVT Sample `BaseColor`
   - `Alpha`: a **Vertex Normal WS** mask. Component Mask `B` (Z), then **Saturate** of `Normal.Z * 4 - 1`. Only the underside and the contact ring pick up the ground.
4. Lerp output → Base Color.
5. Same mask lerps roughness from the rock roughness to the RVT `Roughness`.

That is the blend that stops a boulder reading as a sticker. The contact is the RVT, not a second decal under every rock.

## Footprint writer

Create `/Game/Art/Materials/M_CairnFootprint`. Blend Mode **Opaque**. Shading Model **Unlit**. Two Sided off. Used with Static Mesh on.

Nodes:

1. **Texture Coordinate** UV.
2. **Constant** `0.5`. Subtract UV from it, **Length**. That is the radius in UV space.
3. **SmoothStep**
   - Min: `0.15`
   - Max: `0.48`
   - Value: the length
   - Invert by **One Minus** so the center is 1 and the edge is 0. Call this `PrintMask`.
4. **Runtime Virtual Texture Sample** of `RVT_CairnTerrain`, same as the rock.
5. **Lerp** base color from the sampled terrain color toward `terrain * 0.72` by `PrintMask`. A print is darker, not a black circle.
6. **Lerp** roughness from the sampled roughness toward `0.35` by `PrintMask * Wetness`.
   - Wetness is a **Collection Parameter** on `MPC_CairnWeather`, parameter `Wetness`.
7. **Runtime Virtual Texture Output**
   - `BaseColor` ← darkened lerp
   - `Roughness` ← roughness lerp

The writer mesh is a plane, 70 cm by 40 cm, one triangle pair, pivot at the center. Nanite off. Collision off. Cast Shadow off. The plane sits 2 cm above the hit point, normal aligned to the impact normal.

`UCairnFootstepComponent` does not spawn it yet. Spawn it from a Blueprint or a later C++ change at the trace hit, with a life of 45 seconds, and destroy it. While it exists and Draw in Virtual Texture is on, the landscape under it shows the print. When the mesh is destroyed, the next RVT update returns the landscape’s own output, so the print fades without a second render target.

Mesh settings that have to be true or the print never appears:

| Setting | Value |
| --- | --- |
| Draw in Virtual Texture | on |
| Virtual Texture | `RVT_CairnTerrain` |
| Render CustomDepth | off |
| Actor Data Layer | `DL_Hero` |

## Foliage pushed by the player

Do not hinge a tree in PCG. The trunk material `M_CairnFoliageTrunk` already writes **Cairn Wind** into World Position Offset. The player push is a second offset added to that, only within 80 cm.

On `M_CairnFoliageTrunk`:

1. **Actor Position WS** is the foliage instance origin. **Camera Position WS** is the player eye, close enough for a walk. Subtract, **Component Mask** RG, **Length**. That distance is in centimeters.
2. **SmoothStep** Min `40`, Max `80`, then **One Minus**. Call it `Push`.
3. Direction: normalize the RG of `(ActorPosition - CameraPosition)`.
4. **Multiply** direction by `Push * 6` (6 cm at the tip when you are inside the radius).
5. Multiply by the same Height01 the wind node already uses (local Z over object bounds Z, saturated). Roots stay put.
6. **Add** this float3 to the Cairn Wind output. The sum goes to **World Position Offset**.

The wind function remains the weather motion. The push is only the extra 6 cm. If both pins are connected to World Position Offset, only the last connection survives. They have to be added first.

Grass cards use the same graph with the 6 cm replaced by 12 cm and Height01 taken from UV.V (0 at the root of the card, 1 at the tip). Do not run this on the cliff Nanite meshes. They should not bend.
