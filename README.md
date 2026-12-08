# Cairn

下面六张图由 `Tools/render_previews.py` 直接读取 `ContentSource/dem/cairn_reach.r16` 生成，用来在网页上检查分区、路线和五个机位。这是灰盒预览，不是虚幻里的成片。浏览器里走动打开 `Tools/terrain_preview.html`。

![8 km 分区与路线](Docs/previews/00_overview_biomes.png)

![冰斗](Docs/previews/01_alpine_cirque.png)

![融水](Docs/previews/02_glacial_outwash.png)

![峡谷](Docs/previews/03_basalt_canyon.png)

![草甸](Docs/previews/04_wind_meadow.png)

![海岸](Docs/previews/05_coastal_cliffs.png)

Cairn（雾岭）是一条 8 公里的峡湾步行。从冰斗、融水溪、玄武岩峡谷、草甸，走到海岸。没有战斗，没有 HUD。

工程里已经有第一人称行走、天气、摄影模式、地形和树干材质，以及编辑器里的建图脚本。设计合同在 `Docs/TDD.md`，画面标准在 `Docs/ArtBible.md`。PCG 和脚印在 `Docs/PCG_CairnReach.md` 与 `Docs/RVT_Interaction.md`。天气、水体和 Niagara 在 `Docs/Weather_Water_VFX.md`。脚步和环境声在 `Docs/MetaSounds_Audio.md`。性能命令在 `Docs/Profiling.md`。1 公里标杆区的验收清单在 `Docs/AntiAI_VisualAudit.md`。

## 环境

- Unreal Engine **5.5**
- Visual Studio 2022，Windows SDK，勾选“使用 C++ 的游戏开发”
- 目标机器按电影级画质准备，显存 24 GB 这一档。流送池请求 8 GB，显存不够时会被夹住，避免设备丢失
- 需要 DX12 和 Shader Model 6 才能走硬件光追。工程同时保留 SM5，方便打开编辑器

## 打开工程

1. 安装 UE 5.5，版本要和启动器里的 5.5 一致。
2. 右键 `Cairn.uproject`，Generate Visual Studio project files。或在引擎目录执行：

```
Engine\Build\BatchFiles\Build.bat CairnEditor Win64 Development -Project="<本仓库>\Cairn.uproject" -WaitMutex
```

3. 编译的是 **CairnEditor 目标**。游戏模块只有 `Cairn`，没有第二个编辑器模块。
4. 编译完成后执行 `Scripts/EditorPython/bootstrap_cairn.py`。它从 OpenWorld 模板复制出 `/Game/Maps/CairnReach`。然后按脚本打印的三步，在 Landscape 模式里勾选 Enable Edit Layers，导入 `ContentSource/dem/cairn_reach.r16`。再跑一次脚本，它才会接上地形材质、RVT 和水体。

Linux 编辑器对应的命令是 `Engine/Build/BatchFiles/Linux/Build.sh CairnEditor Linux Development -Project="<本仓库>/Cairn.uproject" -WaitMutex`。

编译之后在编辑器里运行 `Scripts/EditorPython/bootstrap_cairn.py`，或：

```
UnrealEditor-Cmd.exe Cairn.uproject -ExecutePythonScript="<本仓库>/Scripts/EditorPython/bootstrap_cairn.py"
```

行走是 WASD，按住 Shift 赶路，P 打开摄影模式。头顶晃动用控制台 `cairn.HeadBob 0` 关掉。天气用 `Cairn.SetWeather ValleyFog`，时间用 `Cairn.SetTime 8`，湿润用 `Cairn.Wetness 0.4`。自动化测试过滤器是 `Cairn.`。

## 本机工具

```
pip install -r Tools/requirements.txt
python3 Tools/prepare_height.py
python3 Tools/fetch_cc0.py --resolve-only
python3 Tools/fetch_cc0.py
python3 Tools/fetch_cc0.py --res 2k
```

`prepare_height.py` 写出 `ContentSource/dem/cairn_reach.r16`，尺寸 **8129×2033**。这是 127 quads 的地形，不是 63 quads。旁边的 json 里有缩放、海平面和分段高程。已有 GeoTIFF 时：

```
python3 Tools/prepare_height.py --geotiff path/to/reach.tif
```

读 GeoTIFF 需要额外安装 `rasterio`。

`fetch_cc0.py` 默认下载 **4K** PNG。不下载 8K 贴图，不下载 EXR。天空 HDRI 用 4K 的 `.hdr`。`--res 2k` 是预览档。只刷新清单、不下载文件时加 `--resolve-only`。按当前目录整包下载大约 10.5 GiB，其中松树和悬崖的 glTF 占大头。glTF 的几何 `.bin` 在 Poly Haven 上放在带 `gltf/8k` 的路径里，即使用的是 4K 贴图；那是网格，不是 8K 贴图。

下载下来的贴图和模型在 `ContentSource/polyhaven` 与 `ContentSource/ambientcg`，被 git 忽略。高度图在 `ContentSource/dem`，会提交。

## 配置里已经定下的事

- Lumen，硬件光追优先，距离场保留作软件回退
- Virtual Shadow Maps、Nanite、虚拟纹理、TSR、ACES
- 纹理池 8192 MB，并限制在显存以内
- 可扩展性默认 Cinematic
- MegaLights 关闭
- 物理表面：碎石、湿泥、草、浅水、木、雪、岩、针叶
- 打包使用 pak、IoStore 和 Oodle

细节和水体、PCG 的顺序在 `Docs/TDD.md`。

## 目录

```
Cairn.uproject
Config/                 渲染、画质、打包
Source/Cairn/           Runtime 模块，PostConfigInit，映射 /Cairn 着色器目录
Shaders/CairnCommon.ush 反照率钳制和哈希
ContentSource/dem/      8129×2033 高度图
Tools/                  高度图和 CC0 下载
Docs/                   TDD、美术圣经、资产清单
.cursor/rules/          后续对话要遵守的工程规则
```
