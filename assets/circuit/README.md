# circuit 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/circuit/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 电源辨识资产

## 资产用途与归属

circuit 2.0开发候选；自有电学实验台。科学合同唯一入口为[任务卡](../../src/phybench/tasks/circuit/README.md)。本目录布局供审阅，Studio由assets.py实时构建；几何/贴图本轮未改变，不将历史RTX或manifest认证为新版。

## 文件与依赖

| 路径/类别 | 作用 | 来源或生成器 | 运行必需 |
| --- | --- | --- | --- |
| layouts/circuit_scene_layout.usda | 注册审阅布局 | tools/assets/export_bench_layout.py | 元数据/审阅，运行时不加载 |
| layouts/circuit_scene_demo.usda | 历史演示 | 原始导出层 | 非验收入口 |
| textures/*.png | 表盘、背景纹理 | tasks/circuit/textures.py | 实时构建器生成/解析相应纹理 |
| generated/ | 历史导出与manifest | 参照目录中原始manifest | 保留，不作为可删缓存 |
| audit-source-manifest.json | 本轮源码/资产关联 | 本轮摘要工具 | 审查证据，不是RTX证明 |

## 重建方法

仓库根目录运行；Python≥3.10，numpy、Pillow和usd-core 26.8。正式纹理须Isaac Sim 6.0.1环境，字体以原生成器解析结果为准；几何为本仓库程序化创建，外部依赖以USD解析结果为准。

```bash
python tools/assets/export_bench_layout.py circuit
python tools/tasks/scene_check.py plan circuit --out runs/circuit-commands.json
python tools/tasks/scene_check.py drive runs/circuit-commands.json --control http://127.0.0.1:49130/command
```

PowerShell先设置PYTHONPATH为src与仓库根目录；缺标准贴图时不得在宿主重绘后冒充官方纹理。纹理调用签名见[textures.py](../../src/phybench/tasks/circuit/textures.py)，实时构建见[assets.py](../../src/phybench/tasks/circuit/assets.py)。drive仅适用已匹配源码的RTX服务，本轮未运行。

## 仪器显示与视角对应

| 视角 | 显示量/单位 | 分度/插值 | 动态入口 |
| --- | --- | --- | --- |
| voltmeter | V | 0.1 V / 0.01 V | isaac_scene.py→textures.needle_angle_deg |
| ammeter | A | 0.02 A / 0.002 A | 同上 |
| meters | 双表，拆成两个仪表特写 | 同上 | capture_request |
| rheostat | 公开负载2–20 Ω | 滑片位置 | scene_state→isaac_scene.py |
| overview | 器材布置 | 不计读数证据 | camera_view |

只认实际送达的双表图像；数值与视觉指针共享量化显示事件。

## 版本、清单与验证

当前关联：[audit-source-manifest.json](audit-source-manifest.json)。原generated/manifest.json保留原身份；当前源码/协议2.0，几何未重建，结构检查和真实视觉分别记。新版RTX、人工读图与真实模型未运行，详见[批次报告](../../runs/experiment-audit-20261119-identification/circuit/report.md)。旧说明保留于[输入归档](../../runs/experiment-audit-20261119-identification/circuit/asset-before.md)。

