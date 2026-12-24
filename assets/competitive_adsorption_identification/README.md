# competitive_adsorption_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/competitive_adsorption_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 竞争吸附资产来源与重建

当前科学任务版本`2.0`，权威[任务卡](../../src/phybench/tasks/competitive_adsorption_identification/README.md)与[源码摘要](audit-source-manifest.json)。资产说明只负责来源和重建，不复制科学验收阈值。

## 资产与运行归属

[布局](layouts/competitive_adsorption_identification_scene_layout.usda)及[演示层](layouts/competitive_adsorption_identification_scene_demo.usda)保留历史几何，尚未以2.0导出替换；Studio从[assets.py](../../src/phybench/tasks/competitive_adsorption_identification/assets.py)及[isaac_scene.py](../../src/phybench/tasks/competitive_adsorption_identification/isaac_scene.py)现场构建。[任务专属面板](../../src/phybench/tasks/competitive_adsorption_identification/instrument_panel.py)将本局ID、时间、浓度排为五行，防止共享三列窄表裁切长ID。

本轮不改历史静态贴图和几何。三段床、管路、泵及废液瓶来源为仓库程序化构建器；共享材质/字体依赖由源码导入与清单关联。动态面板只接收已生成显示记录，不接收隐藏参数。两张探测器特写分别给出五个时刻；曲线和全景不作为精确浓度证据。

CPU usd-core在两份历史USD布局都无法解析引用的`OmniGlass.mdl`；它由Isaac运行库提供，不是仓库贴图缺失。真实RTX环境中当前引用能否解析和玻璃外观均待本版本验收。

## 重建

从仓库根目录执行`PYTHONPATH=src:. python tools/assets/export_bench_layout.py competitive_adsorption_identification`。需OpenUSD、NumPy、Pillow；真实图像使用项目规定的Isaac RTX环境。CPU运行本轮`runs/experiment-audit-20261119-identification/check_adsorption.py --static-only`可复核布局依赖、任务卡、动态面板与源文件摘要。

## 验证边界和历史

本轮CPU/显示oracle、动态纹理及USD结构结果保存在逐实验审查目录；不代表RTX半分度识读、实际模型图像送达、真实agent难度或功效。2.0相关真实视觉与人工验收状态均待执行。2026-11-12旧RTX和用户查看117张原图的证据归属原版本，完整历史说明保留在[1.2历史材料](history/README-v1.2.md)，未改写原结果或冒认为新版本通过。

