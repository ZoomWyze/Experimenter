# damped_oscillator_identification 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/damped_oscillator_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 阻尼振子辨识资产

task_id=`damped_oscillator_identification`；当前2.0开发候选。[唯一任务卡](../../src/phybench/tasks/damped_oscillator_identification/README.md)负责科学/证据规则，此处只维护资产来源、依赖与重建。

## 文件与归属

| 路径/类别 | 作用 | 来源与当前性 | 运行必需 |
| --- | --- | --- | --- |
| [assets.py](../../src/phybench/tasks/damped_oscillator_identification/assets.py) | 独立质量块/弹簧/传感器/仪表台与机位 | 仓库程序化网格；当前2.0 | 是，运行时现场构建 |
| [instrument_panel.py](../../src/phybench/tasks/damped_oscillator_identification/instrument_panel.py) | 数值、单位、ID和九点表 | 公共量化显示记录；运行时Pillow字体 | 是 |
| `layouts/` | 静态审阅布局与demo | 旧版导出，未重新生成；不冒充2.0快照 | 否，TaskSpec发现元数据 |
| `textures/` | 旧布局引用的内容寻址仪表贴图 | 保留原文件/来源与摘要，不因文档修改重认证 | 仅供旧布局组合 |
| [audit-source-manifest.json](audit-source-manifest.json) | 当前源码、协议与资产摘要 | 本轮CPU审查，不是RTX通过证明 | 来源记录 |
| [history/README-v1.7.md](history/README-v1.7.md) | 旧资产说明原文 | 历史1.7，当前入口为本文件 | 否 |

运行时由[isaac_scene.py](../../src/phybench/tasks/damped_oscillator_identification/isaac_scene.py)使用共享labkit构建器；材质/字体依赖按实际导入与USD依赖检查。静态布局相机不等于实时所有视角。外部OmniGlass.mdl若出现在依赖结果，须在Isaac解析，不以CPU环境缺库判已通过。

## 重建方法

从仓库根目录，Python≥3.10及numpy/scipy/Pillow；CPU结构检查使用OpenUSD26.8，正式生成与读数验收用Isaac Sim6.0.1 RTX。

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py damped_oscillator_identification
python tools/tasks/scene_check.py plan damped_oscillator_identification --out runs/damped-commands.json
python tools/tasks/scene_check.py drive runs/damped-commands.json --control http://127.0.0.1:49130/command
```

导出消费已有标准纹理，正式缺图须在匹配Isaac运行时重建；覆盖手工布局先检查差异再显式使用--force。控制端必须已有匹配源码、资产与协议的Isaac实例。此任务无textures.py，不调用不存在的模块。本轮本地动态资产导出到runs审查批次，未覆盖旧layouts或标准textures。

## 仪表与视角

发生器和运动传感器分别显示最新受迫事件的频率/F/k与响应/相位，每项印本局ID；控制设置另列，重设不改变旧读数。decay_values是最新九点18项完整表，decay_plot只画同一条包络。response_plot只呈当前选中驱动幅度的已采集点，不连接不同幅度或绘制隐藏真值。overview是装置示意，物理mm→m的包络端点不表示相位分辨瞬态，弹簧顶锚固定。

动态显示入口为set_state/camera_view；数值分度和原始证据视角见任务卡第4/7章。图片只有实际选中并进入成功模型请求后才记收据；本地查看Pillow面板不等于真实RTX可读。全部七个公开视角与相机来源均由当前assets.py定义。

## 版本、清单与验证

2.0改变运行时仪表、位移示意和证据合同。当前manifest关联实际源码和协议，旧静态资产保留原摘要/历史边界。CPU动态USD组合、图像解码/面板文字与依赖结果位于runs/experiment-audit-20261119-identification/damped_oscillator_identification/；真实RTX、人工半分度核读、真实模型双轨及发布未执行。旧1.7文档和截图不自动升级。

