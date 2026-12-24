# isotope_flux_identification 当前资产状态

当前源码任务版本 `4.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/isotope_flux_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 同位素通量辨识资产

对应任务3.0；唯一科学/验收说明见[任务卡](../../src/phybench/tasks/isotope_flux_identification/README.md)。

## 用途与来源

任务[assets.py](../../src/phybench/tasks/isotope_flux_identification/assets.py)继承[CircuitBench](../../src/phybench/tasks/circuit/assets.py)的程序化实验台、材质与光照，通过共享InstrumentFace构建动态显示。自有质谱装置和12位样份架由仓库geometry生成；Pillow/字体来源遵循共享仪表面实现。标准静态贴图仍保留原身份和来源限制。

| 路径/依赖 | 作用与运行关系 |
| --- | --- |
| layouts/*.usda | 历史审阅/演示导出；不是Studio实时场景的替代品 |
| textures/ | 原有静态共享贴图，保留字节，不伪称重新生成 |
| [isaac_scene.py](../../src/phybench/tasks/isotope_flux_identification/isaac_scene.py) | 运行时按当前源码搭建和更新 |
| [audit-source-manifest.json](audit-source-manifest.json) | 当前源码、协议、运行证据的关联清单 |
| [旧说明](history/README-before-audit-20261120.md) | 历史2.3资产与验收状态 |

## 显示与视角

isotope_cluster为近似谱图；fragment_spectrum为M+0到保留碳数的整数count表，表头使用实际采集channel和本局公共事件ID。tracer_rack显示最近制备模式和样份数；12个瓶位对应12样份容量。overview/instruments为组合视图；只有实际选中并送达的fragment_spectrum能记精确bin证据。set_state仅消费不可变显示事件，不用真值参数画答案。

## 重建

从仓库根PowerShell设置`$env:PYTHONPATH='src;.'`，Python需NumPy、Pillow、OpenUSD。CPU动态审阅命令：

```powershell
.runtime/audit-remediation312/python.exe runs/experiment-audit-20261119-identification/check_isotope_assets.py
```

脚本另存runs下USD和实际绑定纹理，保留原布局字节。正式运行由Isaac Sim 6.0.1 RTX和场景插件完成；共享OmniGlass.mdl需该运行库。正式导出使用`python tools/assets/export_bench_layout.py isotope_flux_identification`，已有文件需先审查差异再显式覆盖。

## 身份和验证

3.0改六瓶示意为12位、修复切换channel后旧谱表被误标；科学分度和绘图数据源不变。本轮CPU检查逐视角相机、USD依赖与实际绑定纹理；RTX、人工相机半分度核读及真实agent待验。CPU纹理查看只验证内容与绑定，不能充当真实RTX图像。原历史资产不因当前manifest而自动通过新版验收，运行证据见[批次报告](../../runs/experiment-audit-20261119-identification/isotope_flux_identification/report.md)。

