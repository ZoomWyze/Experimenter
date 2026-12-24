# column_chromatography_prep：当前资产入口

对应任务版本 `3.1`，`scientific-result-only-v1`，L1–L4。科学合同只见[唯一任务卡](../../src/phybench/tasks/column_chromatography_prep/README.md)；本页不重复旧评分或证据要求。

## 文件与来源

| 目录 | 当前文件数 |
| --- | --- |
| `layouts/` | 2 |
| `textures/` | 14 |

运行源码：[assets.py](../../src/phybench/tasks/column_chromatography_prep/assets.py)、[isaac_scene.py](../../src/phybench/tasks/column_chromatography_prep/isaac_scene.py)、[robot_free.py](../../src/phybench/tasks/column_chromatography_prep/robot_free.py)。`assets/column_chromatography_prep/layouts/column_chromatography_prep_scene_layout.usda` 是注册的审阅布局；Studio 运行时由 `isaac_scene.create_scene` 构造并同步真实显示状态。静态审阅布局与旧 PNG 不认证当前科学版本。

几何和静态贴图沿用既有程序化资产。构建器及复用器材的具体所有者以源码导入为准。生成/关联清单：[audit-source-manifest.json](audit-source-manifest.json)、[export-manifest.json](export-manifest.json)。这些清单保留各自生成时的身份，不因本次文档整理改写。

## 显示与视角

80 mm TLC 板分度 1 mm、位置量化 0.5 mm；检测 0.01 mg、产品组分分数 0.001。正常分度不是已经测得的图像读数误差。数值与视觉共享受扰动、量化且绑定原采集的事件；重看不重抽误差，新采集规则见任务卡。没有图像数量、报告匹配或半分度匹配的成品成功门。

| 公开视角 | 读取对象 |
| --- | --- |
| `overview` | 全台器材与操作状态 |
| `tlc_plate` | TLC 刻度与斑点位置 |
| `column` | 柱与累计洗脱体积 |
| `fraction_rack` | 馏分/产品容器与存量 |
| `detector` | 组分分析屏 |
| `product` | 产品容器、质量或体积显示 |

组合视角须由 `capture_request` 展开到物理相机，不能用离线 USD 的相机数量代替全部公开视角覆盖。

## 重建

在仓库根目录，Python≥3.10、NumPy/SciPy/Pillow/OpenUSD；标准纹理与正式图像使用 Isaac Sim 6.0.1。先审查导出差异，不能覆盖历史冻结布局。

```bash
PYTHONPATH=src:. python tools/assets/export_bench_layout.py column_chromatography_prep
PYTHONPATH=src:. python tools/tasks/scene_check.py plan column_chromatography_prep --out runs/column_chromatography_prep-scene-plan.json
python tools/tasks/scene_check.py drive runs/column_chromatography_prep-scene-plan.json --control http://127.0.0.1:49130/command
```

PowerShell 先设置 `$env:PYTHONPATH='src;.'`。导出器使用已有标准贴图；没有独立 `textures.py` 时使用共享器材/显示构建器在 Isaac 内重建，不调用不存在的模块。`drive` 需要匹配源码且已运行的控制端口；端口示例不是启动或重启共享服务的命令。GPU 选择遵守根 AGENTS.md。

## 当前验证与历史边界

2026-11-25 对当前 L4 实际场景构造、参考操作后的 `scene_state` 同步、全部公开视角的相机分派及注册 USD 依赖做 CPU 检查；证据见[本次报告](../../runs/experiment-remediation-20261125-preparation/report.md)。它证明现有科学系统有仪器/控制接口承载，不证明像素可读或所有异常时刻均已渲染。

当前 RTX、人工盲读、真实 agent 双轨×四档及发布均未运行。`OmniGlass.mdl` 等 Isaac 标准依赖须在该运行时另验；CPU 缺 carb 不等于缺少仓库文件。后续截图覆盖 L1–L4、异常/正常对照、样品身份、遮挡、反光和模型实际收到的分辨率。

旧版本签核、视频、生成清单和旧说明保留其历史身份；本页替换前全文见[本轮原文快照](../../runs/experiment-audit-20261124-preparation-comprehensive/before/assets/column_chromatography_prep/README.md)。本轮没有重建 USD/PNG 或删除资产、冻结证据。

2026-11-25机制深审：product质量事件为0.01mg量化值；既有显示保持同一事件源，无新增几何。 本轮验证仅CPU USD构建/同步与显示纹理签名；重建/相机源仍见该任务assets.py及isaac_scene.py，未进行RTX盲读。详见[新批次](../../runs/experiment-deep-review-20261125-preparation/report.md)。
