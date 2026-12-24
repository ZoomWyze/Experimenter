# viscoelastic_recovery_identification 当前资产状态

当前源码任务版本 `3.2`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/viscoelastic_recovery_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 黏弹性恢复辨识：当前资产入口

任务viscoelastic_recovery_identification，2.0本地候选；[任务卡](../../src/phybench/tasks/viscoelastic_recovery_identification/README.md)、[当前构建器](../../src/phybench/tasks/viscoelastic_recovery_identification/assets.py)。复用CircuitBench环境与InstrumentFace，任务自有夹具/试样几何；CPU不替代RTX。

| 路径 | 用途与来源 | 运行必要性 |
| --- | --- | --- |
| layouts/*.usda | 原审阅布局/演示，原位保留 | 运行由isaac_scene现场构建 |
| textures/* | 22份原静态贴图，来源身份保留 | 依赖由构建器解析 |
| audit-source-manifest.json | 2.0源码/资产/本地验证身份 | 审查导航 |
| history/README-before-audit-20261120.md | [历史说明](history/README-before-audit-20261120.md) | 历史，不作为新验收 |

displacement_gauge读取同一固定采样的F .001N、t .01s、dx .0001mm；response_plot只画当前样已采显示点；specimen_label显示当前样ID/标称尺寸。换力/等待保留旧仪表，换样后旧仪表仍保留、当前样plot清空、label更新。overview/specimen/instruments及两个表面相机由camera_view解析；只有gauge图实际selected/delivered建立证据收件。

从仓库根目录，在Python≥3.10、NumPy/Pillow/OpenUSD环境设置PYTHONPATH=src;.后运行 `python tools/assets/export_bench_layout.py viscoelastic_recovery_identification` 导出审阅布局；覆盖前先审查差异。CPU动态状态验证：`python runs/experiment-audit-20261119-identification/check_recovery_assets.py`。正式运行需匹配源码的Isaac Sim 6.0.1 RTX，通过任务isaac_scene同步已采状态；不能用CPU图片重标原官方贴图。

model.py/assets.py及原layouts/textures字节保留；本轮动态USD/实际绑定纹理另存runs。当前[本轮报告](../../runs/experiment-audit-20261119-identification/viscoelastic_recovery_identification/report.md)区分CPU结构/贴图、真实RTX、人工半分度和agent状态。未执行的项目不算通过；不将历史1.4布局相机冒充实时全部视角。

