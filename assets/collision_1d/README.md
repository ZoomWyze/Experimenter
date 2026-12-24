# collision_1d 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/collision_1d/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 一维碰撞资产来源与重建

归属 `collision_1d`，当前任务2.0开发候选。科学/证据合同唯一入口为[任务卡](../../src/phybench/tasks/collision_1d/README.md)。

## 文件与依赖

| 路径 | 用途 | 来源与运行关系 |
| --- | --- | --- |
| `layouts/collision_1d_scene_layout.usda` | 注册审阅布局 | 程序化场景导出；不是运行时状态替代物 |
| `layouts/*demo*.usda`、`source/` | 原始来源/历史演示 | 原位保留，按原身份解释 |
| `generated/` | 既有程序化产物 | 不当作可删除缓存 |
| `audit-source-manifest.json` | 2.0源码/配置/资产SHA-256 | 本轮当前清单；明确RTX未运行 |

实时场景由[isaac_scene.py](../../src/phybench/tasks/collision_1d/isaac_scene.py)拥有，沿用共享实验台，装置上移0.47m；本轮未改静态几何。轨面/车轮/接触缓冲器和原有来源保留。材质和字体来自仓库labkit，不新增外部图片或许可证来源。

## 重建

仓库根目录、Python≥3.10、numpy/Pillow/usd-core；PowerShell先设置 `$env:PYTHONPATH='src;.'`：

```powershell
python tools/assets/export_procedural_scene.py collision_1d
python tools/tasks/scene_check.py plan collision_1d --out runs/collision-commands.json
python tools/tasks/scene_check.py drive runs/collision-commands.json --control http://127.0.0.1:49130/command
```

最后一步需要已有且匹配源码的Isaac Sim6.0.1服务；本轮没有启动服务器或运行drive。导出仅用于结构审阅，不能替代RTX。动态PNG由仪器代码写入runs/instrument-textures/collision_1d，源资产目录不写运行缓存。

## 显示映射

[instrument_panel.py](../../src/phybench/tasks/collision_1d/instrument_panel.py)和[visual.py](../../src/phybench/tasks/collision_1d/visual.py)将已经采集的记录映射到mass/coast/photogates；overview只作装置与真实动力学回放。质量2g分度、滑行0.01m/s分度，统一半分度量化；时间数字六位小数。事件行采用24pt标签以容纳episode前缀；数值不藏在视觉回执。局部计时显示异常不改变私有真实出射速度。

## 版本与验证

2.0更新动态显示身份与量化，未重新导出静态布局。CPU仪表图、USD依赖及显示oracle分开记录于runs/experiment-audit-20261119-identification/collision_1d/。旧来源和历史结果未覆盖。当前RTX逐视角图、人工半分度核读及真实模型行为未运行；本地PNG看图不是Isaac成像证明。

