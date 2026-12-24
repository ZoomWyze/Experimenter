# restriction_map_identification 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/restriction_map_identification/README.md) · [整改报告](../../runs/experiment-audit-20261124-restriction-map-result-only/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 限制性酶切图谱资产

## 资产用途与归属

任务restriction_map_identification，当前候选2.0。[唯一任务卡](../../src/phybench/tasks/restriction_map_identification/README.md)。复用circuit家具/材料，任务构建器拥有凝胶槽、蓝光胶、反应架、切胶托盘和动态显示，真实位点不生成可见几何。

## 文件与依赖

| 路径 | 用途/来源 | 运行关系 |
| --- | --- | --- |
| layouts/* | 原静态审阅/演示层 | TaskSpec发现元数据，Studio动态构建不以静态层替代 |
| textures/* | 原28张历史贴图 | USD引用者保留，非可删缓存；未知来源不提升为Isaac标准纹理 |
| audit-source-manifest.json | 当前源码/协议/资产关联 | 本轮结束生成，不冒充RTX认证 |
| history/README-before-audit-20261120.md | 原1.5说明 | 历史入口及原边界 |

## 重建方法

仓库根目录，Python≥3.10、OpenUSD、NumPy、Pillow。[assets.py](../../src/phybench/tasks/restriction_map_identification/assets.py)与[isaac_scene.py](../../src/phybench/tasks/restriction_map_identification/isaac_scene.py)现场构建，无独立textures.py。正式读数截图使用同快照Isaac Sim 6.0.1 RTX；CPU绑定贴图仅验证结构和内容。

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py restriction_map_identification
python tools/tasks/scene_check.py plan restriction_map_identification --out runs/restriction-scene-plan.json
python tools/tasks/scene_check.py drive runs/restriction-scene-plan.json --control http://127.0.0.1:49130/command
```

导出前核查差异，不覆盖冻结历史。drive要求已启动且匹配快照的服务；本批次不启动GPU或重启服务。程序几何/字体/材料来源以源码导入和历史说明为准。

## 仪表与视角

| 视角 | 动态显示 | 证据限制 |
| --- | --- | --- |
| overview / instruments | 组合台面 | 无精确读数收件 |
| reaction_rack | 管数/库存 | 公开状态 |
| recovery_station | 回收率0.80与泳道数 | 公开状态 |
| gel | 当前单泳道迁移位置与条带信号示意 | 定性定位，不认证光标半分度 |
| band_table | 真实USD绑定1024×512距离mm/质量ng表，均一位小数 | 完整表实际选中并送达才记证 |

表格按片段长度递增排列，展示泳道身份；旧图绑定原事件，切胶不回写历史图。表格容量27峰，超过容量必须显式失败，不截断后给未显示行记证。当前有效域的最大实际峰数见批次。原静态层和28张纹理不改，本批次动态USD/贴图另存runs。

## 身份与验证

[当前批次报告](../../runs/experiment-audit-20261119-identification/restriction_map_identification/report.md)关联源码清单与CPU视角/纹理。2.0去掉隐藏表格截断并显示泳道身份，几何保留；历史静态结构检查不能自动认证当前动态显示。RTX、人工半分度核读、真实agent、正式seed和发布待验。[原说明](history/README-before-audit-20261120.md)保持历史身份。

