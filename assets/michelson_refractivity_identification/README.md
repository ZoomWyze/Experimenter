# michelson_refractivity_identification 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/michelson_refractivity_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 迈克耳孙折射率资产

当前2.0，科学/验收见[任务卡](../../src/phybench/tasks/michelson_refractivity_identification/README.md)。

## 来源与用途

[assets.py](../../src/phybench/tasks/michelson_refractivity_identification/assets.py)自有程序化光学台、导轨、激光器、分束器、镜架/气室与三显示屏；依赖仓库geometry、asset_finish和InstrumentFace/MaterialLibrary，字体来源遵循共享仪表面。历史静态贴图保持原来源与字节身份。

| 路径/依赖 | 用途 |
| --- | --- |
| layouts/*.usda | 历史正式审阅/演示导出；非实时场景替代品 |
| textures/ | 原静态依赖，未重绘 |
| [isaac_scene.py](../../src/phybench/tasks/michelson_refractivity_identification/isaac_scene.py) | 运行时按当前源码构建 |
| [audit-source-manifest.json](audit-source-manifest.json) | 当前源码/协议/本地证据关联 |
| [旧README](history/README-before-audit-20261120.md) | 历史1.9资产和验收状态 |

## 显示与视角

pressure_gauge显示当前控制压力；temperature_meter最新采集温度；fringe_screen包含最新采集P/T/N，调压后仍标实际原采集压力，唯一完整读数记证视角；overview看装置。2.0修复旧条纹随新压力重标，几何不改；动态屏只消费已记录显示，不绘真值答案。ID与方向在工具身份记录，视觉元数据无读数。

## 重建

仓库根PowerShell设置`$env:PYTHONPATH='src;.'`，CPU需OpenUSD/NumPy/Pillow：

```powershell
.runtime/audit-remediation312/python.exe runs/experiment-audit-20261119-identification/check_michelson_assets.py
```

脚本另存runs下动态USD/实际绑定纹理，原布局不覆盖。Isaac Sim 6.0.1 RTX运行场景插件；正式导出使用`python tools/assets/export_bench_layout.py michelson_refractivity_identification`，已有输出先审查再显式覆盖。没有任务独立textures.py，不调用虚构模块。

## 身份与状态

当前CPU动态绑定、依赖及四视角检查见[批次报告](../../runs/experiment-audit-20261119-identification/michelson_refractivity_identification/report.md)。历史USD/静态纹理未修改，不重标新版通过。RTX、人工相机读数和真实agent待验；CPU纹理查看不替代真实渲染与模型识读。

