# membrane_transport_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/membrane_transport_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 膜输运资产

当前2.0，科学与验收以[任务卡](../../src/phybench/tasks/membrane_transport_identification/README.md)为准。

## 归属与来源

任务[assets.py](../../src/phybench/tasks/membrane_transport_identification/assets.py)复用[coupled_assay_diagnosis实验台](../../src/phybench/tasks/coupled_assay_diagnosis/assets.py)、仓库geometry与InstrumentFace；自有泵、600mL供液瓶、.10×.10m膜池、质量收集器与管路由程序构建。历史静态贴图保留来源与字节身份，不声称重新生成。

| 文件/依赖 | 用途 |
| --- | --- |
| layouts/*.usda | 原审阅/演示导出；实时Studio由源码搭建 |
| textures/ | 历史静态依赖，保持原身份 |
| [isaac_scene.py](../../src/phybench/tasks/membrane_transport_identification/isaac_scene.py) | 当前运行场景插件 |
| [display.py](../../src/phybench/tasks/membrane_transport_identification/display.py) | 从显示事件生成两仪表三行英文单位读数 |
| [audit-source-manifest.json](audit-source-manifest.json) | 当前源码、协议与本地验证关联清单 |
| [历史说明](history/README-before-audit-20261120.md) | 原1.5资产状态，不能认证2.0 |

## 显示与视角

pressure_flow显示压力bar、供液流量mL/min、供液电导mS/cm；chemistry_balance显示渗透电导mS/cm、质量g、时间min；response_plot只画质量事件散点。overview全台、membrane_cell膜池。只有两精确仪表对应各3通道实际送达才记证，曲线不能代替原始行。动态屏只读取已记录显示；几何与膜面积保持，显示ID改版不重新标历史布局。

## 重建

从仓库根PowerShell先`$env:PYTHONPATH='src;.'`，CPU需OpenUSD/NumPy/Pillow：

```powershell
.runtime/audit-remediation312/python.exe runs/experiment-audit-20261119-identification/check_membrane_assets.py
```

脚本在runs另存动态USD和实际绑定纹理，不覆盖历史布局。正式场景由Isaac Sim 6.0.1 RTX运行；共享OmniGlass.mdl需运行库。正式导出用`python tools/assets/export_bench_layout.py membrane_transport_identification`，已有文件需审查差异后显式覆盖；不存在独立任务textures.py。

## 身份与验收

本轮CPU依赖、相机与动态实际绑定纹理检查见[报告](../../runs/experiment-audit-20261119-identification/membrane_transport_identification/report.md)。原USD/静态贴图未修改；CPU纹理可读不代表真实RTX相机可读。RTX、人工半分度核读、真实agent与发布待验，原1.5 L1模型成绩不作为2.0完成证据。

