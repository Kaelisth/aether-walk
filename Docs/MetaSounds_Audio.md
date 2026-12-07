# 脚步与环境声

`UCairnFootstepComponent` 每走 72 cm 向下做一次可见性射线，读物理材质的 `SurfaceType`，再播放对应的 MetaSound。音高用步数的小数哈希落在 0.96–1.04，音量从 20 cm/s 的 0.35 到 260 cm/s 的 1。衰减是自然滚降，1600 cm 听不见。

表面和资产：

| SurfaceType | 材质 | 资产 |
| --- | --- | --- |
| SurfaceType1 | `PM_Gravel` | `/Game/Audio/Footsteps/MS_Footstep_Gravel` |
| SurfaceType2 | `PM_WetMud` | `/Game/Audio/Footsteps/MS_Footstep_WetMud` |
| SurfaceType3 | `PM_Grass` | `/Game/Audio/Footsteps/MS_Footstep_Grass` |
| SurfaceType4 | `PM_ShallowWater` | `/Game/Audio/Footsteps/MS_Footstep_ShallowWater` |
| SurfaceType5 | `PM_Wood` | `/Game/Audio/Footsteps/MS_Footstep_Wood` |
| SurfaceType6 | `PM_Snow` | `/Game/Audio/Footsteps/MS_Footstep_Snow` |
| SurfaceType7 | `PM_Rock` | `/Game/Audio/Footsteps/MS_Footstep_Rock` |
| SurfaceType8 | `PM_Needles` | `/Game/Audio/Footsteps/MS_Footstep_Needles` |

射线没有打到物理材质时用草地。站立速度低于 20 cm/s，或者人不在地上，不计步。

## 脚本已经创建的声音

`bootstrap_cairn.py` 用 5.5 的 `MetaSoundBuilderSubsystem.create_source_builder` 建这些资产。脚步是 One Shot，环境床不是。

每条脚步是一个 `UE.Sine.Audio`，频率按下表，输出接到图的 Audio Out。八种表面的音高不同，组件一接上就能听出踩的是哪一种。换成野外录音时删掉这颗正弦，按下一节重接，不要和正弦叠在一起。

| 资产 | 正弦频率 Hz | 听感应是 |
| --- | --- | --- |
| Gravel | 180 | 短、硬 |
| WetMud | 90 | 低、闷 |
| Grass | 140 | 软 |
| ShallowWater | 220 | 薄 |
| Wood | 160 | 空 |
| Snow | 110 | 钝 |
| Rock | 200 | 更硬 |
| Needles | 240 | 细、碎 |

环境床在 `/Game/Audio/Ambience/`：`MS_Bed_Wind` 70 Hz，`MS_Bed_Water` 55 Hz，`MS_Bed_Birds` 880 Hz，`MS_Bed_Rain` 400 Hz。同样是正弦，循环。真正的声床按下一节替换。

## 换成录音之后的脚步图

每个 `MS_Footstep_*` 用同一张图，只换 Wave Asset 和一组数。

1. 输入 `On Play`，One Shot。
2. **Wave Player**。Wave Asset 用一条 CC0 或你自己从 Sonniss 下载的单步录音。Sonniss 的文件不要提交进 git。
3. **AD Envelope**，触发接 `On Play`。
   - Gravel / Rock：Attack 2 ms，Decay 90 ms。
   - WetMud：Attack 8 ms，Decay 180 ms。
   - Grass / Needles：Attack 4 ms，Decay 140 ms。
   - ShallowWater：Attack 2 ms，Decay 220 ms。
   - Wood：Attack 3 ms，Decay 160 ms。
   - Snow：Attack 10 ms，Decay 200 ms。
4. **Multiply**（Audio）：Wave Player 乘包络。
5. **Pitch Shift**，随机范围对应 C++ 里的 0.96–1.04。MetaSound 里用一个 `Random (Uniform)` 接到 Pitch Shift 的 Semitones，范围 `-0.7` 到 `0.7`。C++ 还会再乘一次 0.96–1.04，所以这里的随机要小，避免两层叠成明显的变调。
6. 输出接到 `Audio Out`。增益 0 dB。不要加混响，空间靠衰减组件。

## 分层环境床

四条床同时播，音量由 MPC 驱动。在关卡里放四个 Ambient Sound，衰减关掉（2D 床），再加一条 3D 的水声绑在 `WB_River` 上。

| 床 | 资产 | 音量 |
| --- | --- | --- |
| 风 | `MS_Bed_Wind` | `WindStrength / 14`，上限 0 dB 对应 14 m/s |
| 水，远 | `MS_Bed_Water` | 恒定 -18 dB，只保留最低的一条溪流底噪 |
| 鸟 | `MS_Bed_Birds` | 太阳高度大于 0.2 且 `RainIntensity < 0.3` 时 -12 dB，否则静音 |
| 雨 | `MS_Bed_Rain` | `RainIntensity` 从 0 到 -6 dB |

`MS_Bed_Wind` 的图：

1. 三条 **Wave Player**，Loop。针叶、开阔地、峡谷各一条风。不要用音乐。
2. 三条的音量用玩家位置的 X 做交叉淡化：0–1600 m 针叶，1600–4960 m 从针叶交到峡谷，4960–8000 m 从峡谷交到开阔地。交叉宽度 200 m。
3. **Low Pass**，截止频率 `lerp(800, 4000, WindGust)`。阵风打开高频。
4. 输出增益再乘 `WindStrength / 14`。

`MS_Bed_Water` 的 3D 版本另做 `MS_River_Close`：

- Wave Player，Loop，一条近处流水。
- 衰减最小距离 200 cm，最大 4000 cm。
- 遮挡用引擎的默认 occlusion。峡谷拐弯之后溪流应明显变小。

`MS_Bed_Birds`：

- 两到四条短鸣叫，Wave Player 不循环。
- **Trigger Repeat**，间隔 `Random (Uniform)` 8–25 s。
- 每条鸣叫之后接 2 秒 Silence，避免连成铃声。
- 雨一大就不要触发。在图里用一个 `RainIntensity` 输入，大于 0.3 时把重复间隔乘 100。

`MS_Bed_Rain`：

- 一条树冠雨和一条开阔地雨，按和风一样的 X 交叉。
- 增益 `RainIntensity`。骤雨是 0 dB，小雨约 -18 dB（0.2 的强度）。

C++ 侧不播这些床。床是关卡里的 Ambient Sound。脚步才是组件播的。
