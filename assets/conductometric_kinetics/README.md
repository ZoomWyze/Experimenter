# conductometric_kinetics 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/conductometric_kinetics/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 电导法皂化反应动力学辨识：资产说明

**English name:** Saponification Kinetics Identification by Conductometry；任务`conductometric_kinetics`，开发候选2.0。科学合同仅见[当前任务卡](../../src/phybench/tasks/conductometric_kinetics/README.md)。

## 用途与依赖

| 路径/来源 | 作用与归属 | 运行必需 |
| --- | --- | --- |
| `source/` | 原程序化USD源，保留原身份 | 审阅导出来源 |
| `layouts/conductometric_kinetics_scene_layout.usda` | 注册stage_path，离线装置审阅导出 | Studio实际由本任务scene插件现场构建 |
| `layouts/conductometric_kinetics_scene_demo.usda` | 引用布局的灯光、相机及背景 | 演示层，不控制科学状态 |
| `textures/` | 现有纹理；历史来源以原记录为准 | 不冒称本轮重绘或标准化 |
| 本任务`assets.py` / `isaac_scene.py` | 复用titration台面家具，增加电导池及恒温仪表，隐藏不用的滴定显示 | 当前实时构建入口 |
| `audit-source-manifest.json` | 当前文件、配置、协议及SHA-256对应关系 | 检测漂移，不是RTX认证 |

本任务的assets_dir/stage_path现均指向本目录。共享台面仍由原所有者维护，未复制或重构共享几何。OmniGlass.mdl依赖由Isaac材料库解析；宿主USD未解析不视为RTX已通过。

## 重建

从仓库根目录，PowerShell先设置`$env:PYTHONPATH='src;.'`：

```powershell
python tools/assets/export_bench_layout.py conductometric_kinetics
python tools/tasks/scene_check.py plan conductometric_kinetics --out runs/conductometric-commands.json
python tools/tasks/scene_check.py drive runs/conductometric-commands.json --control http://127.0.0.1:49130/command
```

CPU结构检查需Python、OpenUSD、NumPy、Pillow；drive需要已运行且匹配源码的Isaac控制端口。正式纹理与逐视角截图环境为Isaac Sim 6.0.1 RTX。导出覆盖前核对手工布局，按导出器规则显式加force；不因更新说明而自动覆盖历史布局。本任务无独立textures.py；显示由实际构建器及共享仪表面生成。不得用宿主补画冒充Isaac标准纹理。

## 显示与视角

电导表面呈现mS/cm（0.01分度）、计时s（1分度）及各自reading ID，对应`conductivity_meter`；温度面degC（0.1分度）与ID对应`thermometer`。`instruments`组合两幅特写，`dispenser`显示控制体积，`overview`显示台面。新采集驱动动态表面，重开不改事件；本版增加ID文字，未重新导出静态布局或声称真实RTX可读。

## 版本与验证

当前manifest覆盖源和资产；2.0的仪表ID与注册目录变更需重新进行真实RTX逐视角和人工半分度验收。CPU动态USD、依赖与Pillow显示检查单独归入runs/experiment-audit-20261119-identification/conductometric_kinetics/；不代表真实agent评测。历史1.9说明保留于`history/README-v1.9.md`，按原版本解释，不作为当前权威入口。

