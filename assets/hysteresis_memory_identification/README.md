# hysteresis_memory_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/hysteresis_memory_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 磁滞辨识资产

实验 `hysteresis_memory_identification`，当前任务2.0；科学合同唯一入口是[任务卡](../../src/phybench/tasks/hysteresis_memory_identification/README.md)。

## 用途、文件与依赖

| 文件/目录 | 用途 | 来源和运行关系 |
| --- | --- | --- |
| layouts/*layout.usda | 历史审阅布局 | TaskSpec发现入口；运行时由程序化构建器现场构建 |
| layouts/*demo.usda | 历史演示层 | 保留来源身份，不替代运行验收 |
| textures/ | 原有23张PNG | 保留历史资源及引用，不因本轮更新重标来源 |
| [assets.py](../../src/phybench/tasks/hysteresis_memory_identification/assets.py) | 磁芯、连续绕线、仪器与动态面板 | 复用[circuit实验台](../circuit/README.md)、labkit几何与InstrumentFace |
| [isaac_scene.py](../../src/phybench/tasks/hysteresis_memory_identification/isaac_scene.py) | 运行时场景适配 | 读取scene_state已记录显示，不读取科学真值绘图 |
| [audit-source-manifest.json](audit-source-manifest.json) | 当前源码/资产摘要与验证范围 | 本轮关联清单，不改变历史USD身份 |
| [history/README-before-audit-20261120.md](history/README-before-audit-20261120.md) | 1.8原资产说明 | 历史保留 |

## 重建

仓库根目录，Python≥3.10，CPU结构需OpenUSD/NumPy/Pillow；正式RTX环境按项目规范Isaac Sim 6.0.1。PowerShell：

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py hysteresis_memory_identification
python tools/assets/audit_experiment_assets.py --output runs/hysteresis-asset-check
python tools/tasks/scene_check.py plan hysteresis_memory_identification --out runs/hysteresis-commands.json
```

导出可能覆盖布局前先核查差异，保留现有历史资产；本轮CPU验证另存runs内。没有任务textures.py，仪器由InstrumentFace动态生成，不能调用不存在的模块。真实场景drive须已有匹配版本的Isaac控制端；本轮未启动。

## 显示与视角

flux_meter：H(A/m)整数和B(T)四位小数，18行分页，仅当前段；hysteresis_scope：同段近似H/B曲线；coil_sample：样品连接状态。overview和instruments用于布局/组合视角。每次新采集重置页0，页1显示18–35，页2显示36；真实证据只计实际选图送达的flux_meter页。绕线几何、正负极性及器材摆放未改。

## 当前版本与验证边界

2.0修改合同、记录身份/送达、独立参考状态与验收；正式USD/历史纹理不改。CPU新建完整实验台并保存实际绑定的分页异常/对照纹理，结果见[审查报告](../../runs/experiment-audit-20261119-identification/hysteresis_memory_identification/report.md)。CPU纹理检查不等于RTX视角半分度可读验收，真实RTX、人工核读和真实agent均未执行。当前关联清单与历史原件分别保留，不把更新版本字符串作为验收。

