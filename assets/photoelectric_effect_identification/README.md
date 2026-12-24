# photoelectric_effect_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/photoelectric_effect_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 光电效应：资产来源和重建

当前任务2.0，唯一科学说明为[任务卡](../../src/phybench/tasks/photoelectric_effect_identification/README.md)。[历史1.6说明](history/README-before-audit-20261120.md)与原静态文件保留。

## 归属与依赖

| 路径/入口 | 用途 | 来源/运行身份 |
| --- | --- | --- |
| layouts/*.usda | 历史审阅布局/演示层，TaskSpec发现元数据 | 实时Studio由插件现场搭建，不用静态层替代状态 |
| textures/* | 历史贴图 | 不换版冒认当前RTX验收 |
| [assets.py](../../src/phybench/tasks/photoelectric_effect_identification/assets.py) | 光电管、光源、逆偏置电源、串联电流表/并联伏表与导线 | 仓库程序化几何、labkit共享InstrumentFace/材质与electrical连接 |
| [isaac_scene.py](../../src/phybench/tasks/photoelectric_effect_identification/isaac_scene.py) | 实时状态与相机入口 | 当前 |
| [audit-source-manifest.json](audit-source-manifest.json) | 源码/协议/资产/验证关联 | 当前本地审查清单 |

本次未改几何或历史纹理，不增加外部图像来源；字体/纹理依赖共享labkit。CPU逐文件依赖检查见批次static-v1.json。

## 重建方法

仓库根PowerShell，CPU需OpenUSD、NumPy、Pillow、SciPy：

```powershell
$env:PYTHONPATH='src;.'
.runtime/audit-remediation312/python.exe runs/experiment-audit-20261119-identification/check_photo_assets.py
python tools/assets/export_bench_layout.py photoelectric_effect_identification
python tools/tasks/scene_check.py plan photoelectric_effect_identification --out runs/photoelectric-scene-plan.json
```

导出器会检查历史布局来源且需Isaac标准纹理；本轮不执行导出去覆盖历史。当前正式运行需Isaac6.0.1、匹配源码和控制端口，并做RTX/每相机读数检查；CPU生成内容不能冒充标准RTX贴图/截图。动态构建器现场消费scene_state，历史静态文件保留摘要。

## 显示与视角

| 部件 | 显示单位/分度 | 视角/送达记证 |
| --- | --- | --- |
| LightSource | f两位x10^14Hz、I两位relative、近似lambda nm | light_source，频率/强度两行 |
| Voltmeter | 偏置.01V | voltmeter，一行 |
| Ammeter | 电流.001nA | ammeter，一行 |
| 装置全景 | 接线/光源/管/仪表 | overview，无完整量化 |

显示取最新实际采集四行；只改控制不重标旧事件。apply_voltage请求三图，准备时按仪表绑定ID，选中且送达才记各自行。半分度读数能力仍须RTX相机验证，历史图和CPU纹理不作替代。

## 版本与验证

科学模型、几何与历史资产未改，工具/送达/验收为2.0；当前[批次报告](../../runs/experiment-audit-20261119-identification/photoelectric_effect_identification/report.md)分别记录CPU、显示oracle、结构、实际绑定纹理与未运行项。RTX、人工读图、真实agent和发布尚未执行。

