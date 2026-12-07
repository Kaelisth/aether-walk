# 性能捕捉

先记一帧，再改一个 cvar。不要为了帧时间关掉 Lumen，也不要把纹理池降成低配预设。池子已经会在显存不够时被 `r.Streaming.LimitPoolSizeToVRAM` 夹住。

目标机器按 24 GB 显存、电影级画质。默认流送池请求 8192 MB。

## Unreal Insights

编辑器或独立进程加上：

```
-trace=cpu,gpu,frame,bookmark
```

启动 Insights 后打开生成的 `.utrace`。先看 GameThread 和 GPU 两条。山谷雾和骤雨各抓一段 10 秒，玩家以 145 cm/s 走过 30 m。两次抓取用同一个镜头高度。

书签可以在控制台打：

```
Trace.Bookmark AlpineStart
Trace.Bookmark CanyonStart
```

## 单帧

控制台：

```
stat unit
stat gpu
profilegpu
stat rhi
```

`profilegpu` 的结果看 Lumen Reflections、Lumen Screen Probe Gather、Volumetric Cloud、Virtual Shadow Map、Translucency。云和雾变厚时，只比较这两项有没有涨，不要连着改别的开关。

## 着色器与 Nanite

视口 Lit 旁的视图模式：

- Shader Complexity。地形近景允许偏绿到黄。整片悬崖如果是红的，先看是不是三平面把三张 4K 都采满了。
- Nanite Visualization → Overdraw。重叠的草卡片会在这里亮。草的密度上限在 `Docs/PCG_CairnReach.md`，不要再加一层均匀撒点。
- Nanite Visualization → Triangles。英雄悬崖应在近处仍有细三角，远处应合掉。

控制台：

```
stat nanite
```

看 `NaniteDrawBin` 和光栅化的三角形数。树干和岩石应走 Nanite。带遮罩的草如果 Overdraw 很高，保持传统网格，不要强行打开 Nanite Foliage。

## Lumen 与虚拟阴影

```
r.Lumen.Visualize 1
r.Lumen.Visualize.Mode 1
```

模式 1 看屏幕探针。探针在雾里发灰是正常的。如果整面岩壁是一块平坦的颜色、没有接触暗部，先确认 Hardware Ray Tracing 的 Lighting Mode 在项目设置里是 Hit Lighting，对应 ini 的 `r.Lumen.HardwareRayTracing.LightingMode=2`。

关掉可视化：

```
r.Lumen.Visualize 0
```

虚拟阴影：

```
r.Shadow.Virtual.Visualize 1
```

看悬崖和树干的缓存页有没有在走动时整页失效。树的 World Position Offset 会让阴影页更新。风大的时候这一项会涨，属于预期。关掉：

```
r.Shadow.Virtual.Visualize 0
```

## 纹理

```
stat streaming
ListStreamingTextures
stat virtualtexturing
```

`ListStreamingTextures` 按体积排序。一张不该在近景出现的 8K 贴图会顶掉地形。本工程的拉取脚本拒绝 8K。如果列表里出现 8K，它不是从 `fetch_cc0.py` 来的。

虚拟纹理池是 `r.VT.PoolSizeScale=2`，和 `r.Streaming.PoolSize` 不是同一个池。脚印不更新时，先看 `stat virtualtexturing` 里有没有持续的 page upload，再去查 RVT 体积是不是包住了玩家。
