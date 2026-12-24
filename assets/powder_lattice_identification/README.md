# powder_lattice_identification 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/powder_lattice_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 粉末晶格：资产归属与重建

当前任务2.0；唯一科学/验收入口为[任务卡](../../src/phybench/tasks/powder_lattice_identification/README.md)。[历史1.1说明](history/README-before-audit-20261120.md)及RC人工查看保留原身份。

## 来源与文件

| 文件/入口 | 用途 | 来源与状态 |
| --- | --- | --- |
| layouts/*.usda | 历史审阅布局/演示层、TaskSpec发现 | 不替代实时采集状态 |
| textures/* | 历史静态贴图 | 保留原摘要，不冒认2.0 RTX |
| [assets.py](../../src/phybench/tasks/powder_lattice_identification/assets.py) | 源罩/测角台/样品/探测器/显示几何 | 复用coupled_assay_diagnosis的台面与仪表框架，本任务拥有衍射装置 |
| [isaac_scene.py](../../src/phybench/tasks/powder_lattice_identification/isaac_scene.py) | 实时构建/状态/相机入口 | 当前 |
| [audit-source-manifest.json](audit-source-manifest.json) | 当前源码/协议/资产/验证关联 | 本地审查清单 |

几何由仓库程序构建，无新外部图像；共享字体/材质/InstrumentFace依赖以源码和批次static-v1.json为准。旧USD/贴图不改；表内容改为短峰序号并加实际事件设置。

## 重建方法

仓库根PowerShell，CPU需要OpenUSD、NumPy、Pillow、SciPy：

```powershell
$env:PYTHONPATH='src;.'
.runtime/audit-remediation312/python.exe runs/experiment-audit-20261119-identification/check_powder_assets.py
python tools/assets/export_bench_layout.py powder_lattice_identification
python tools/tasks/scene_check.py plan powder_lattice_identification --out runs/powder-scene-plan.json
```

导出器有历史层来源保护并需Isaac标准纹理；本轮不导出覆盖历史。正式渲染需Isaac6.0.1和匹配源码/控制端口，逐相机核对；CPU纹理/结构不替代RTX。实时插件现场构建并消费scene_state，历史布局用于审阅。

## 显示与视角

| 显示 | 内容 | 视角/证据 |
| --- | --- | --- |
| peak_readings | 有序p00..p26映射事件回执ID，原始.01deg表；实际sample/λ/角窗/mode表头 | 选中且送达才记完整谱 |
| diffractogram | 位置示意plot，非真实强度/物相份额 | 不记完整量化证据 |
| Settings/装置 | 当前样品/波长/探测器位置 | goniometer，不认证旧峰表 |
| 全景 | 测角台、罩/样品/仪表 | overview，不记完整量化 |

只改控制不重标旧谱。随机长ID不画进表挤占读数，数值表短序号与回执按序绑定；截图准备时绑定事件，延迟选择/送达仍归原谱。

## 当前与历史验证

当前[报告](../../runs/experiment-audit-20261119-identification/powder_lattice_identification/report.md)分别记录CPU、显示oracle、USD/绑定纹理与未运行项。几何不改，历史截图/人工确认仍对应旧快照。当前RTX、人工半分度核读、真实agent与发布未执行；CPU实际绑定内容检查不能代替相机遮挡/分辨率验收。

