# Cairn 技术设计

引擎是 Unreal Engine 5.5。本文件是 Phase 1 的实现合同。玩法 C++、功能着色器和编辑器 bootstrap 按这里写，不另起一套结构。

## 模块

`Cairn` 是唯一的 Runtime 模块，在 `Cairn.uproject` 里 `LoadingPhase` 为 `PostConfigInit`。

`FCairnModule::StartupModule` 已经把项目的 `Shaders/` 映射到虚拟路径 `/Cairn`。`Shaders/CairnCommon.ush` 提供反照率钳制和哈希。六边形平铺、三平面、距离混合、湿润和风场是独立 ush，由自定义材质表达式引用 `/Cairn/...`。

`M_CairnTerrain` 里三张走 `CairnHexTiling` 的 `TextureSample` 必须把 `MipValueMode` 设为 `Derivative`。`DDX` 和 `DDY` 接的是没有哈希偏移的 `UV * Tiling`。偏移后的 `UV0`/`UV1`/`UV2` 只进 Coordinates。用偏移 UV 的导数会在格子边界把 Mip 等级打爆，接缝会亮一圈。

自定义 `UMaterialExpression` 放在 `Source/Cairn`。类本身参与反射；`Compile`、`GetCaption` 以及 `#include "MaterialCompiler.h"` 放在 `#if WITH_EDITOR` 里。`Cairn.Build.cs` 只在 `Target.bBuildEditor` 时依赖 `UnrealEd` 和 `MaterialEditor`。Game target 不链这些模块，Cook 不会因为编辑器模块报错。

不要新建 `CairnEditor` 模块。`CairnEditor.Target.cs` 只是编辑器目标，里面编的仍是 `Cairn`。

## 地形合同

| 项 | 值 |
| --- | --- |
| 顶点 | 8129 × 2033 |
| Quads | 8128 × 2032 |
| Section Size | 127 |
| Sections Per Component | 2（每组件 254 quads） |
| 组件数 | 32 × 8 |
| 世界尺寸 | 8 km × 2 km |
| 缩放 XY | 98.4251968503937 cm |
| 缩放 Z | 312.5 cm |
| 高度编码 | 16-bit 小端，32768 = 0 m，范围约 ±800 m |
| 行方向 | 行 0 是南缘。导入时不要翻转 Y |

这些数由 `Tools/prepare_height.py` 在启动时断言。8129 可以被 127 和 254 整除，2033 同样可以。不要改回 63 quads 的 2017 行。

当前提交的 `ContentSource/dem/cairn_reach.r16` 是解析峡湾，sidecar 的 `source` 为 `authored_fjord`。实测谷线：冰斗湖面约 535 m，冰坎约 607 m，峡谷谷底约 178 m，草甸约 70 m，海崖顶约 100 m，崖下约 7 m，近海约 -6 m。它是 bootstrap 用的雕塑。正式地形用同一工具吃进裁好的 USGS 3DEP（公有领域）或 Copernicus DEM GLO-30（Free and Open）：

```
python3 Tools/prepare_height.py --geotiff path/to/reach.tif
```

GeoTIFF 需要 `rasterio`。脚本会把整幅图重采样到 8129×2033。长边不在 6–12 km 时会警告，因为一张大区域图直接压进这张网格会丢掉峡谷。

导入时 Landscape 的世界包围盒应为 X `[0, 800000]` cm、Y `[0, 200000]` cm。+X 朝东（向海），+Y 朝北，+Z 朝上。海平面是 0 m。

UE 5.5 的 Python 没有 `LandscapeEditorSubsystem.create_landscape`。高度图在编辑器里导入，分三步：

1. Landscape 模式里选 **Import from File**，不要选 Create New。
2. 文件用 `ContentSource/dem/cairn_reach.r16`。勾选 **Enable Edit Layers**。Section Size 127，Sections Per Component 2，组件数 32×8。缩放 X=Y=`98.4251968503937`，Z=`312.5`。不要翻转 Y。行 0 是南缘。
3. Import 之后再跑 `Scripts/EditorPython/bootstrap_cairn.py`。第二次运行才把 `M_CairnTerrain`、`RVT_CairnTerrain` 和 Water Zone 接到这块地形上。

地图本身从 `/Engine/Maps/Templates/OpenWorld` 复制，World Partition 跟着模板来，不要在 World Settings 上硬改开关。

`DefaultEngine.ini` 里 `ULandscapeSettings.MaxNumberOfLayers` 是 16，`MaxComponents` 是 512，`SideResolutionLimit` 是 8192。32×8 个组件正好 256，上限放在 512，避免卡在默认的 256。

## 水体前置

Water 插件在 5.5 里仍标着 Experimental，但它是本工程的水体路径，不另接来源不明的水插件。

顺序不能反：

1. 创建 Landscape 时打开 Enable Edit Layers。对应属性是 `bCanHaveLayersContent`。这个开关创建之后不能补开，Water 的雕刻笔刷只写编辑层。
2. 放置 `AWaterZone`，再放置 Water Body。水体落在区域外时，水面信息贴图不会记录它。
3. `AWaterZone::ZoneExtent` 的属性注释是 local space 里的 maximum size。按全宽、全高、单位厘米来填，区域中心放在它负责的河段中心。Bootstrap 必须在保存前断言：WaterZone 的世界包围盒包含对应河段的 Landscape 范围，并且每边至少多出 200 m。若实测包围盒只有设定值的一半，说明该版本把数值当成半宽，把数值翻倍后再断言一次。
4. 一条 8 km 的河不要塞进同一个 WaterZone。水信息贴图大约 1 像素对应 1 米时，单区控制在约 2 km，Render Target Resolution 用 2048。建议五段，中心和全尺寸如下（厘米）：

| 区段 | 中心 X, Y | zone_extent |
| --- | --- | --- |
| 冰斗与潭 | 80000, 100000 | 200000, 120000 |
| 辫状融水 | 240000, 100000 | 200000, 140000 |
| 峡谷河流 | 408000, 100000 | 200000, 80000 |
| 草甸溪流 | 584000, 100000 | 180000, 140000 |
| 海岸 | 736000, 100000 | 180000, 240000 |

5. 海岸那段打开 Far Distance Mesh。编辑器路径是 Water Zone → Rendering → Far Distance → Far Distance Mesh Extent。设为至少 800000（8 km，世界单位厘米），让海面接到地平线。远景材质与近岸水体使用同一套吸收色。
6. 内陆河的水面高度沿谷线，不是 0 m。潭水面取冰坎高度附近（当前雕塑约 607 m），谷底水面在两岸之下约 0.4 m。只有海岸水体用 Z = 0。

`r.Water.WaterZoneActor.OverrideNewWaterZoneScale` 保持默认 0。范围由上面的 `zone_extent` 显式设置，不用这个倍率去猜。

## 渲染

`Config/DefaultEngine.ini` 和 `DefaultScalability.ini` 已经写好，这里是必须守住的选择。

- 动态 GI 与反射：Lumen。Hardware Ray Tracing 打开，距离场保留，这样没有光追的 GPU 能走 Software Ray Tracing。光照模式 ini 写的是 `r.Lumen.HardwareRayTracing.LightingMode=2`。第一次打开时看 Project Settings → Rendering → Lumen → Hardware Ray Tracing 的 Lighting Mode 是否为 Hit Lighting，不是就改下拉框，不要猜别的整数。
- 阴影：Virtual Shadow Maps。
- 几何：Nanite 项目开关打开。Landscape 本身不是 Nanite。不透明岩石、悬崖、树干、树根打开 Nanite。带遮罩的草和松针先试 Nanite Foliage，破了就保持传统网格。
- MegaLights 关闭。5.5 里它是实验功能，单太阳场景用不上。
- 抗锯齿：TSR。色调映射：Filmic / ACES（`r.Tonemapper.Quality=5`）。
- 自动曝光：Histogram，并打开 Extend Default Luminance Range。最小 EV100 约 6，最大约 16，补偿 0。摄影模式另加补偿。
- 流送池请求 8192 MB，`r.Streaming.LimitPoolSizeToVRAM=1`。可扩展性默认 Cinematic（组 4）。虚拟纹理池 `r.VT.PoolSizeScale=2`。
- 静态光照关闭。天空是 Sky Atmosphere、体积云和体积雾。Lens Flare 关闭。
- 新灯光默认单位 Lux。晴天太阳作为 Atmosphere Sun Light，约 120000 lux，这是大气层顶的照度，不是把方向光留在模板的 10。

天气状态由 Phase 2 的 `UCairnWeatherSubsystem` 驱动 `MPC_CairnWeather`。标量名固定为：`Wetness`、`RainIntensity`、`WindStrength`、`WindGust`、`PuddleAmount`、`SnowAmount`、`FogDensity`、`CloudCoverage`、`TimeOfDayHours`。

| 状态 | 太阳 lux | 云量 | 湿润 | 风 |
| --- | --- | --- | --- | --- |
| Clear | 120000 | 0.15 | 0.0 | 2 m/s |
| Cirrus | 110000 | 0.35 | 0.0 | 4 m/s |
| ValleyFog | 90000 | 0.25 | 0.15 | 1 m/s |
| Overcast | 35000 | 0.85 | 0.25 | 5 m/s |
| Rain | 18000 | 0.95 | 0.65 | 8 m/s |
| Downpour | 8000 | 1.0 | 1.0 | 14 m/s |

阴天和雨降低太阳，是因为 5.5 的体积云不会把方向光完全吃掉。不要再叠一层蓝紫色天光。

## Phase 2 要落地的类型

这些类现在还不在源码里。名字固定。

- `ACairnGameMode`：默认 Pawn 是 `ACairnCharacter`。
- `ACairnPlayerController`：持有摄影模式开关。
- `ACairnCharacter`：第一人称，水平 FOV 75。巡航 145 cm/s，赶路 260 cm/s。加速度约 450 cm/s²，制动约 600 cm/s²。上坡减速。
- `UCairnCharacterMovement`：坡度速度。`cairn.HeadBob` 默认约 0.6 cm，为 0 时关闭。
- 输入在 C++ 里创建，不先做 uasset。动作：`IA_Move`、`IA_Look`（Axis2D），`IA_Hurry`、`IA_PhotoMode`（Digital）。上下文在 `PawnClientRestart` 加入。
- `UCairnWeatherSubsystem` 和 `ACairnAtmosphereController`：驱动上表、方向光、天光、体积云和指数雾。
- `UCairnPhotoMode`：Slate 面板。焦距、光圈、曝光补偿、快门动态模糊、太阳高度、天气。常态没有 HUD。
- `UCairnFootstepComponent`：按 `EPhysicalSurface` 选脚步。表面类型已在 ini：Gravel、WetMud、Grass、ShallowWater、Wood、Snow、Rock、Needles。
- 调试命令：`Cairn.SetTime`、`Cairn.SetWeather`、`Cairn.Wetness`、`Cairn.HeadBob`。

纯逻辑（天气混合、坡度系数、反照率钳制）用 `Cairn.` 前缀的自动化测试，不依赖关卡。

## PCG

节点级连线文档在 Phase 2 写，写之前对照 5.5 编辑器里的节点标题。规则先固定：

- 采样 Landscape，而不是在体积里均匀撒点。
- 过滤坡度、海拔、到河流样条的距离、法线朝向。树与树之间 Self Pruning，半径约 0.6 倍冠幅。
- 树：坡度 < 25°，离河岸 ≥ 4 m。蕨类在冠下、离干 > 0.4 m、坡度 < 35°。砾石在样条 6 m 内、坡度 < 12°。苔藓在朝北的坡（法线 Y > 0.25）、坡度 40°–80°。雪在海拔 > 600 m、坡度 < 35°、避开朝南坡。
- 生成模式用分区的 Editor Generation，保留碰撞和 HLOD。不要用每帧 Runtime Generation 铺整片森林。
- Exclusion Volume 和英雄样条覆盖程序结果。Data Layer：`DL_Alpine`、`DL_Glacial`、`DL_Canyon`、`DL_Meadow`、`DL_Coast`、`DL_Hero`、`DL_Audio`、`DL_Water`。

## 编辑器脚本还没写

`Scripts/EditorPython/bootstrap_cairn.py` 从 OpenWorld 模板复制出 `/Game/Maps/CairnReach`，并创建材质、物理材质、`MPC_CairnWeather` 和脚步 MetaSound。高度图按上面的三步手工导入。关卡里已经有 Landscape 之后，再跑一次脚本，它会接上地形材质、RVT 和水体。

## 性能

记录用 Unreal Insights：`-trace=cpu,gpu,frame,bookmark`。单帧用 `profilegpu`、`stat gpu`、`stat unit`。Nanite 用 `stat nanite` 和 overdraw 视图。着色器用 Shader Complexity。Lumen 用 `r.Lumen.Visualize`。VSM 用 `r.Shadow.Virtual.Visualize`。流送用 `stat streaming` 和 `ListStreamingTextures`。

先记一帧，再改一个 cvar。不要为了帧时间把 Lumen 或流送池降成低配预设。
