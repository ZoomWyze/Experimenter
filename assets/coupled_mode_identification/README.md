# coupled_mode_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/coupled_mode_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 耦合模态辨识：资产说明

**English name:** Modal Identification in Partially Observed Coupled Oscillators；任务`coupled_mode_identification`，开发候选2.0。科学合同见[任务卡](../../src/phybench/tasks/coupled_mode_identification/README.md)。

## 用途、文件与依赖

| 入口 | 用途/来源 | 运行要求 |
| --- | --- | --- |
| `layouts/coupled_mode_identification_scene_layout.usda` | 注册离线审阅层，旧导出身份保留 | 实时Studio由任务scene插件构建 |
| `layouts/coupled_mode_identification_scene_demo.usda` | 引用审阅层的相机、光照和背景 | 不控制科学状态 |
| `textures/` | 既有导出显示/材质，未因改文档重绘 | 原来源按历史身份解释 |
| 本任务`assets.py`、`instrument_panel.py`、`isaac_scene.py` | 复用circuit公共环境，新建导轨、小车、弹簧、封闭附件与仪表 | 当前程序化构建、动态显示入口 |
| `audit-source-manifest.json` | 当前源/协议/配置/资产SHA-256清单 | 检测漂移，不是渲染认证 |

几何单位米、Z向上。所有档位同附件外壳；未绘隐藏结构或答案。共享台面由原所有者维护，未改变共享器材或其他任务场景。

## 重建

从仓库根目录，PowerShell先设`$env:PYTHONPATH='src;.'`：

```powershell
python tools/assets/export_bench_layout.py coupled_mode_identification
python tools/tasks/scene_check.py plan coupled_mode_identification --out runs/coupled-mode-commands.json
python tools/tasks/scene_check.py drive runs/coupled-mode-commands.json --control http://127.0.0.1:49130/command
```

CPU结构检查需Python≥3.10、OpenUSD、NumPy、Pillow。drive需已运行且匹配快照的Isaac控制端口。正式贴图与截图为Isaac Sim6.0.1 RTX；不把宿主Pillow产物称作官方RTX纹理或截图。导出器消费已有标准纹理，缺图应在Isaac重建；手工布局覆盖前核对差异并按需显式force。本任务没有独立textures.py。

## 仪器与视角

`dual_displacement`为两探头四分量mm、0.001分度，每行印完整本局reading ID；只有此特写为原始视觉证据。2.0面板由instrument_panel.py生成、InstrumentFace绑定动态纹理。`response_plot`仅呈现已获频率/探头1同相值；`instruments`组合两者，`coupled_carts`拍装置，`overview`拍全景。驱动/砝码面板显示公开控制设定。原始科学数值只能来自lab事件，渲染不重新求科学真值。

## 清单与验证

当前manifest关联2.0源与资产；旧两布局未重新导出，不能认证新版仪表ID已在RTX可读。本轮动态USD、依赖、五机位与Pillow纹理证据归runs/experiment-audit-20261119-identification/coupled_mode_identification/，真实RTX逐视角、人工半分度和真实模型仍待执行。历史1.5说明保留在`history/README-v1.5.md`，不作为当前权威入口。

