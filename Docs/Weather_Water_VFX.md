# 天气、水体与微生态

运行时由 `UCairnWeatherSubsystem` 混合预设，再交给 `ACairnAtmosphereController` 和 `MPC_CairnWeather`。默认是 8:00 的谷地雾。太阳 lux 再乘太阳高度：6:00 和 18:00 为 0，正午为 1。高度为 0 时方向光降到 0.3 lux，当作月光。色温从地平线 4800 K 到正午 5800 K，不走烛光色。

混合速度是每秒 0.05，一整段天气大约 20 秒。`Cairn.SetWeather` 的名字是 `Clear`、`Cirrus`、`ValleyFog`（或 `Fog`）、`Overcast`、`Rain`、`Downpour`。

## 预设

| 状态 | 太阳 lux | 云量 | 湿润 | 风 m/s | 阵风 | 雨 | 雾密度 | 积水 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Clear | 120000 | 0.15 | 0.00 | 2 | 0.10 | 0.00 | 0.002 | 0.00 |
| Cirrus | 110000 | 0.35 | 0.00 | 4 | 0.20 | 0.00 | 0.003 | 0.00 |
| ValleyFog | 90000 | 0.25 | 0.15 | 1 | 0.05 | 0.00 | 0.015 | 0.05 |
| Overcast | 35000 | 0.85 | 0.25 | 5 | 0.35 | 0.00 | 0.008 | 0.10 |
| Rain | 18000 | 0.95 | 0.65 | 8 | 0.55 | 0.55 | 0.020 | 0.45 |
| Downpour | 8000 | 1.00 | 1.00 | 14 | 0.85 | 1.00 | 0.035 | 1.00 |

`SnowAmount` 在这些预设里都是 0。雪是海拔和坡向的问题，写在 `Docs/PCG_CairnReach.md`，不要做成一种全球天气。

MPC 标量名就是上表的字段：`Wetness`、`RainIntensity`、`WindStrength`、`WindGust`、`PuddleAmount`、`SnowAmount`、`FogDensity`、`CloudCoverage`、`TimeOfDayHours`。

方向光是 Atmosphere Sun Light，光源张角 0.5357°，关掉 Light Shaft Bloom。雾的体积反照率是 `(214, 218, 216)`。下雨时散射色收到 `(0.62, 0.64, 0.63)`，不是蓝色雾。

## 水体

脚本在地形已经导入之后放置五段 Water Zone 和三条水体。`zone_extent` 先按全宽全高填写。如果河上的采样点没有落在区域边缘以内 200 m，脚本把 extent 翻倍再测一次，用来区分“全尺寸”和“半尺寸”两种解释。

| 水体 | 水面高度 | 说明 |
| --- | --- | --- |
| `WB_Tarn` | 潭底 + 40 m | 闭合样条，半径 80 m。必须低于冰坎（约 607 m），否则湖水翻过坎。 |
| `WB_River` | 谷线 + 0.3 m | 只画到海岸线前 40 m，并且谷线高于 0.8 m 的部分。0.3 m 落在河槽里，低于两岸。 |
| `WB_Ocean` | 0 m | 岸线取谷线第一次降到 0.5 m 的 X。远岸网格在 `WZ_Coast` 上，Far Distance Mesh Extent = 800000 cm。 |

每段水体打开这些项，数值固定：

- Water Body → Wave：无程序大浪。河的波浪振幅 0。海的 Gerstner 振幅最大 12 cm，波长 8–18 m，陡度 0.15。
- Water Body → Terrain：Curve Falloff 400 cm，Channel Depth 80 cm。Edit Layers 必须已经打开，否则这一项不雕刻。
- 材质吸收：浅水 `(0.18, 0.22, 0.16)`，深水 `(0.02, 0.05, 0.04)`。散射 `(0.04, 0.06, 0.04)`。不要用纯蓝。
- River Flow：流速 80–180 cm/s，峡谷段用高值，草甸用低值。Flowmap 沿样条切线，不要用一张重复的噪声当流向。
- 泡沫只出现在速度大于 140 cm/s 或岸线 1.5 m 以内。泡沫颜色 `(0.72, 0.74, 0.70)`，不透明上限 0.35。
- 湿润带：水体向外 2–6 m，把 `PuddleAmount` 和 `Wetness` 在材质里再乘一个岸线遮罩。遮罩用到样条的距离，6 m 处为 0，2 m 处为 1。

`r.Water.WaterZoneActor.OverrideNewWaterZoneScale` 保持 0。

## Niagara

四个系统，都读 MPC 的 User 参数。数量是整段 8 km 的上限，不是玩家身边的上限。玩家周围 40 m 以外的发射器直接停。

| 系统 | 路径 | 同时存活 | 生命周期 | 生成 |
| --- | --- | --- | --- | --- |
| `NS_LeafFall` | `/Game/VFX/NS_LeafFall` | 80 | 6–10 s | 每秒 4，乘 `WindStrength / 8` |
| `NS_ForestDust` | `/Game/VFX/NS_ForestDust` | 40 | 8 s | 每秒 2，只在 `FogDensity < 0.01` 且没有雨时 |
| `NS_FallMist` | `/Game/VFX/NS_FallMist` | 24 | 3 s | 绑在瀑布样条上，每秒 6 |
| `NS_DistantBirds` | `/Game/VFX/NS_DistantBirds` | 6 | 20 s | 每分钟 1 只，高度 40–80 m，距离相机至少 60 m |
| `NS_Insects` | `/Game/VFX/NS_Insects` | 12 | 4 s | 每秒 1，只在草甸，太阳高度大于 0.4，没有雨 |

共同设置：

- GPU 模拟，边界用固定盒，不要每帧无限大。落叶盒 40 m，尘 20 m，雾 8 m，鸟 200 m，虫 8 m。
- User 参数：`WindStrength`、`WindGust`、`RainIntensity`。不要在发射器里写死风速。
- 落叶网格用 `SM_Alpine_Branches` 的一张叶片，缩放 0.02–0.05。颜色从树皮反照率取，不另做亮绿。
- 尘的粒子大小 1–2 cm，不透明度上限 0.15。
- 瀑布雾的不透明度上限 0.25，颜色 `(0.75, 0.77, 0.74)`。
- 鸟是 3 个三角面的剪影，不透明度 1，不带拖尾。
- 虫不发光。Emissive 为 0。

雨本身用体积材质和 `NS` 的少量雨丝，不要满屏卡片。雨丝上限 200，长度 8 cm，只在 `RainIntensity > 0.2` 时发射，速率 `RainIntensity * 40` 每秒。
