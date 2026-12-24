# string_resonance_identification 当前资产状态

当前源码任务版本 `3.2`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/string_resonance_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 弦共振辨识资产

## 用途与归属

string_resonance_identification当前候选2.0，[唯一任务卡](../../src/phybench/tasks/string_resonance_identification/README.md)。独立米制光学导轨、固定节点、点驱动、载荷滑台、双相相机和三行计量屏；无机器人。科学六模态驱动已记录显示，资产不暴露密度或难度。

## 文件与依赖

| 路径 | 用途/来源 | 运行关系 |
| --- | --- | --- |
| layouts/* | 原静态审阅与演示层 | TaskSpec发现元数据，Studio动态构建 |
| textures/* | 原8张纹理 | 原USD引用保留，非可删缓存 |
| generated/manifest.json、generated/textures/* | 原生成身份与3贴图 | 历史重建/引用资产，身份不改 |
| source/README.md | 原资产来源 | 原位保留 |
| audit-source-manifest.json | 当前源/协议/资产关联 | 审查完成写入，非RTX认证 |
| history/README-before-audit-20261120.md | 原1.10正文 | 历史证据入口 |

## 重建方法

仓库根目录，Python≥3.10、OpenUSD、NumPy、Pillow。[assets.py](../../src/phybench/tasks/string_resonance_identification/assets.py)构建几何，[textures.py](../../src/phybench/tasks/string_resonance_identification/textures.py)生成1600×1800相位仪表纹理，[isaac_scene.py](../../src/phybench/tasks/string_resonance_identification/isaac_scene.py)绑定显示状态。

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py string_resonance_identification
python tools/tasks/scene_check.py plan string_resonance_identification --out runs/string-scene-plan.json
python tools/tasks/scene_check.py drive runs/string-scene-plan.json --control http://127.0.0.1:49130/command
```

导出前核查差异，不能覆盖冻结历史。正式读数核验使用同源Isaac Sim 6.0.1 RTX；CPU绑定纹理仅结构和内容，本批次不启动GPU或重启服务。几何/字体来源及原生成身份详见历史与source说明。

## 仪表和视角

| 视角 | 绑定内容 | 证据范围 |
| --- | --- | --- |
| overview / string_profile | 全景/25点弦曲线 | 无精确读数收件 |
| generator / tension_meter / length_scale | 1024×512 f/F/L三行屏 | .2Hz/.02N/.002m，同一原采样三行 |
| string_phase_0 / string_phase_90 | 各1600×1800原相位曲线与完整25点表 | 对应相全部行 |
| string_phase_0_table / string_phase_90_table | 同纹理的表格特写，含样品身份 | .02mm分度、带符号两位小数、index00..24 |
| instruments | 展开generator及两相table三特写 | 按实际选中送达的子图记证 |

prepare绑定原记录，切换控制不重写仪表数值；相位屏只显示该次y0/y90。notebook不会改原图，也不补送达。当前几何/静态贴图/相位生成器保留，运行CPU导出另存runs。

## 当前身份和验证

[批次报告](../../runs/experiment-audit-20261119-identification/string_resonance_identification/report.md)与audit-source-manifest关联CPU结构、绑定纹理和源版本。原generated manifest/历史RTX不能自动认证2.0。当前RTX、人工半分度核读、真实agent双轨区分、正式seed和发布待验。

