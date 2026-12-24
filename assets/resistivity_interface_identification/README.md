# resistivity_interface_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/resistivity_interface_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 电阻率界面辨识资产

## 资产用途与归属

任务resistivity_interface_identification，当前候选2.0，[唯一科学任务卡](../../src/phybench/tasks/resistivity_interface_identification/README.md)。室外米制地表测线、19电极和实体控制台，由任务assets.py继承circuit材料/仪器表面现场构建，无地下真实界面可见几何。

## 文件与依赖

| 路径 | 用途/来源 | 运行关系 |
| --- | --- | --- |
| layouts/* | 历史静态布局/演示层，原generation-manifest身份 | TaskSpec发现/审阅，不替代Studio动态构建 |
| textures/* | 原导出或程序化历史贴图，保留来源 | 被USD/材料引用者必需，非缓存 |
| generation-manifest.json | 原生成身份 | 历史留存，不因文档整改重标 |
| audit-source-manifest.json | 当前2.0源码/协议/资产关联 | 本次审查入口，不冒充RTX认证 |
| history/README-before-audit-20261120.md | 原说明含早期RC运行与人工范围 | 历史证据，保持原科学边界 |

## 重建方法

仓库根目录，Python≥3.10/NumPy/Pillow/OpenUSD。当前几何和仪器绑定由[assets.py](../../src/phybench/tasks/resistivity_interface_identification/assets.py)、[isaac_scene.py](../../src/phybench/tasks/resistivity_interface_identification/isaac_scene.py)维护；无独立textures.py。标准截图使用匹配快照的Isaac Sim 6.0.1 RTX，CPU绑定纹理只能证明内容与结构。

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py resistivity_interface_identification
python tools/tasks/scene_check.py plan resistivity_interface_identification --out runs/resistivity-scene-plan.json
python tools/tasks/scene_check.py drive runs/resistivity-scene-plan.json --control http://127.0.0.1:49130/command
```

导出前检查差异，不能覆盖冻结历史；本批次动态构建另存runs。CPU重建不启动GPU，服务与GPU政策见根AGENTS.md。原字体/网格/材质来自仓库构建器，历史来源详见[原说明](history/README-before-audit-20261120.md)。

## 显示与视角

| 视角 | 动态源/单位 | 限制 |
| --- | --- | --- |
| overview | 室外地表测线/控制台 | 无地下真值，不记仪表证据 |
| electrode_layout | 当前公开A/M/N/B连接位置m | 操作设定，不重标旧采集 |
| instruments | 最近一次实际c/a/I/V，m/m/mA/mV，三位小数 | 四行完整显示；实际选中送达才记证 |
| sounding_plot | 采集V/I ohm对间距m散点，混合中心/极性及未去偏移 | 不连接成误导测深曲线，不替代四行读数 |

InstrumentFace是真实USD绑定1024×512图；选择面板与导线随控制更新，仪表必须保持原采集设置。原显示异常保留到新acquire，重开图不重抽值。每行长随机ID在工具回执，图中显示科学值而非挤入长ID。

## 当前身份与验证

当前[audit-source-manifest.json](audit-source-manifest.json)与[批次](../../runs/experiment-audit-20261119-identification/resistivity_interface_identification/report.md)关联。原静态USD/贴图不改；CPU动态USD/纹理输出另存批次，记录实际依赖、视角和查看情况。历史RC RTX与人工查看不能自动认证2.0；当前RTX、人工半分度、真实agent及正式评测待验。科学三维离散化历史审计按原身份保留，不将预测容差宣传为全连续域误差定理。

