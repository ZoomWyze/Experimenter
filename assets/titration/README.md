# titration 当前资产状态

当前源码任务版本 `3.3`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/titration/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 滴定资产当前入口

## 用途与归属

当前titration 2.0候选，[唯一任务卡](../../src/phybench/tasks/titration/README.md)。程序化独立滴定管、烧杯、搅拌器、七段pH显示、试剂瓶/标签，现场使用TitrationReadoutBench。

## 文件与依赖

| 路径 | 来源/用途 | 运行关系 |
| --- | --- | --- |
| layouts/* | 原静态布局/演示层 | TaskSpec发现，非实时状态替身 |
| textures/* | 原刻度、标签与表面 | 原位保留 |
| generated/* | 原导出清单与图片 | 原生成身份，不重标2.0验收 |
| source/* | 原来源/复建记录 | 原位保留 |
| history/README-before-audit-20261120.md | 原1.17资产说明 | 原输入字节在runs保存 |
| audit-source-manifest.json | 当前源/协议/验证关联 | 本地收尾生成，不等于RTX认证 |

## 重建与实时显示

仓库根目录Python≥3.10、NumPy/Pillow/OpenUSD。[assets.py](../../src/phybench/tasks/titration/assets.py)原几何，[textures.py](../../src/phybench/tasks/titration/textures.py)标签/刻度，[readout_assets.py](../../src/phybench/tasks/titration/readout_assets.py)任务启用的实时弯月面/pH七段几何，[isaac_scene.py](../../src/phybench/tasks/titration/isaac_scene.py)现场同步。

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py titration
python tools/tasks/scene_check.py plan titration --out runs/titration-scene-plan.json
python tools/tasks/scene_check.py drive runs/titration-scene-plan.json --control http://127.0.0.1:49130/command
```

导出前核对差异，不覆盖历史冻结。当前几何/纹理不改；2.0仅将scene_state弯月面绑定与数值轨同一.01mL显示，消除视觉多余连续精度。实际化学滴液仍连续。CPU visual.py是同状态示意，不能当作绑定纹理或RTX图。

## 视角与限制

| 视角 | 显示 | 证据 |
| --- | --- | --- |
| overview | 全景 | 无精确收件 |
| burette | .1mL刻度、.01mL估读凹弯月面底部 | 只收滴定管部分 |
| ph_meter | .01pH七段LCD | 只收pH部分 |
| beaker | 分样/液面/中性颜色 | 无端点颜色或精确快照 |
| readout | 展开前三仪器视角 | 两精确部分齐才成完整快照 |

prepare绑定原快照，图像实际selected+delivered才收件。重看原图、截图失败或未送达不建立独立复测。

## 当前验证身份

[本轮报告](../../runs/experiment-audit-20261119-identification/titration/report.md)分别记录CPU USD/实际弯月面与七段几何、示意图和依赖检查。原生成/RTX身份不改，当前RTX、人工半分度、真实agent与正式seed/发布待验；本批次不启动GPU或重启远程服务。

