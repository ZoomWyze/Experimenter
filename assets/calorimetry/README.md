# calorimetry 当前资产状态

当前源码任务版本 `3.2`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，本地生成v4反应物A/B标签及刻度候选，并同步审阅USD引用；未在Isaac环境重建；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/calorimetry/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

本轮资产构建身份见[本地构建记录](../../runs/experiment-audit-20261124-identification-repairs/calorimetry-asset-build.json)。旧v3与历史manifest保留。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 量热辨识资产

## 资产用途与归属

calorimetry 2.0开发候选；自有电学实验台。科学合同唯一入口为[任务卡](../../src/phybench/tasks/calorimetry/README.md)。本目录布局供审阅，Studio由assets.py实时构建；几何/贴图本轮未改变，不将历史RTX或manifest认证为新版。

## 文件与依赖

| 路径/类别 | 作用 | 来源或生成器 | 运行必需 |
| --- | --- | --- | --- |
| layouts/calorimetry_scene_layout.usda | 注册审阅布局 | tools/assets/export_bench_layout.py | 元数据/审阅，运行时不加载 |
| layouts/calorimetry_scene_demo.usda | 历史演示 | 原始导出层 | 非验收入口 |
| textures/*.png | 温度计刻度、背景纹理 | tasks/calorimetry/textures.py | 实时构建器生成/解析相应纹理 |
| generated/ | 历史导出与manifest | 参照目录中原始manifest | 保留，不作为可删缓存 |
| OmniGlass.mdl（外部运行库） | 透明玻璃MDL材质 | labkit/usd.py使用Isaac标准模块；本地usd-core不提供 | 真实RTX需解析，当前未验证 |
| audit-source-manifest.json | 本轮源码/资产关联 | 本轮摘要工具 | 审查证据，不是RTX证明 |

## 重建方法

仓库根目录运行；Python≥3.10，numpy、Pillow和usd-core 26.8。正式纹理须Isaac Sim 6.0.1环境，字体以原生成器解析结果为准；几何为本仓库程序化创建，外部依赖以USD解析结果为准。

```bash
python tools/assets/export_bench_layout.py calorimetry
python tools/tasks/scene_check.py plan calorimetry --out runs/calorimetry-commands.json
python tools/tasks/scene_check.py drive runs/calorimetry-commands.json --control http://127.0.0.1:49130/command
```

PowerShell先设置PYTHONPATH为src与仓库根目录；缺标准贴图时不得在宿主重绘后冒充官方纹理。纹理调用签名见[textures.py](../../src/phybench/tasks/calorimetry/textures.py)，实时构建见[assets.py](../../src/phybench/tasks/calorimetry/assets.py)。drive仅适用已匹配源码的RTX服务，本轮未运行。

## 仪器显示与视角对应

| 视角 | 显示量/单位 | 分度/插值 | 动态入口 |
| --- | --- | --- | --- |
| thermometer | °C液柱顶端 | .2°C / .05°C | isaac_scene.py→textures.scale_position_m |
| calorimeter | 混合杯/搅拌 | 状态 | scene_state→isaac_scene.py |
| overview | 器材布置 | 不计读数证据 | camera_view |

place_thermometer、mix、wait自动液柱特写。仅在被选中图像实际进入成功模型请求后记证据；数值显示与液柱共享.05°C网格。室温16–28°C及完整反应温升均在10–50°C量程内。

## 版本、清单与验证

当前关联：[audit-source-manifest.json](audit-source-manifest.json)。原generated/manifest.json保留原身份；当前源码2.0、证据协议calorimetry-prospective-v1，几何未重建，结构检查和真实视觉分别记。新版RTX、人工读图与真实模型未运行，详见[批次报告](../../runs/experiment-audit-20261119-identification/calorimetry/report.md)。旧说明保留于[输入归档](../../runs/experiment-audit-20261119-identification/calorimetry/asset-before.md)。

本地USD可合成，仓库贴图/引用解析；OmniGlass.mdl在两层中需要Isaac运行库，不是仓库缺失文件，也不代表已验证运行库可解析。当前RTX材质/视觉仍待验收；CPU预览不替代透明玻璃外观。

