# enzyme_inhibition_identification 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/enzyme_inhibition_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 酶抑制辨识资产

当前任务[enzyme_inhibition_identification 2.0](../../src/phybench/tasks/enzyme_inhibition_identification/README.md)。唯一科学合同/验收在任务目录，本说明只管来源、重建与显示映射。

## 资产用途与归属

运行时由[assets.py](../../src/phybench/tasks/enzyme_inhibition_identification/assets.py)复用[titration工作台](../titration/README.md)的家具/环境、共享InstrumentFace和几何库，新增光度计、比色皿架、移液分配器、储液瓶与三屏。Isaac插件[isaac_scene.py](../../src/phybench/tasks/enzyme_inhibition_identification/isaac_scene.py)现场构建，审阅布局不是运行时科学真值。未新增外部商业图像；历史贴图来源依原清单，不提升为新标准Isaac纹理。

## 文件与依赖

| 路径/类别 | 作用 | 来源/生成器 | 运行必需 |
| --- | --- | --- | --- |
| layouts/*.usda | 1.5历史布局/演示快照 | 原导出，不重认证为2.0 | 元数据登记、离线审阅；运行现场构建 |
| textures/ | 历史贴图与共享材质依赖 | 原素材，保留 | 按实际USD/构建器引用 |
| export-manifest.json（若存在） | 原导出身份 | 保留原内容 | 历史清单 |
| audit-source-manifest.json | 2.0源码/配置/资产关联 | 当前审查生成SHA-256 | 本地身份，不证明RTX |
| history/README-v1.5.md | 原资产说明 | 迁移前全文+历史声明 | 历史，不作当前合同 |

## 重建方法

仓库根，Python≥3.10；CPU需要OpenUSD/NumPy/Pillow/SciPy；真实渲染Isaac Sim 6.0.1 RTX。PowerShell先设置`$env:PYTHONPATH='src;.'`：

```powershell
python tools/assets/export_bench_layout.py enzyme_inhibition_identification
python tools/tasks/scene_check.py plan enzyme_inhibition_identification --out runs/enzyme-scene-commands.json
python tools/tasks/scene_check.py drive runs/enzyme-scene-commands.json --control http://127.0.0.1:49130/command
```

导出器消费现有标准贴图，需检查现存导出差异再显式force；本轮保留旧布局，没有冒称重新RTX导出。drive需用户环境已有匹配源码的Isaac服务，不在本地整改中重启服务。本任务无textures.py；动态数值屏由[instrument_panel.py](../../src/phybench/tasks/enzyme_inhibition_identification/instrument_panel.py)经InstrumentFace.set_image绑定。不能在宿主补画官方Isaac贴图；CPU动态仪表核对仅验证程序绑定。

## 仪表与视角

| 视角 | 部件/显示 | 更新与限制 |
| --- | --- | --- |
| kinetic_values | 三对t/A，EVENT/逐点ID、皿与采集S/I/时窗 | 最新完整动力学，.1s/.0001AU；中间缺行/跨事件清空，不拼接 |
| spectrophotometer | 最新标准一行或末点一行 | 单行身份，不能当完整曲线 |
| reaction_trace | 最新量化后曲线 | 上下文，不给原始数值收据 |
| sample_rack | 当前皿和精确控制体积 | 操作状态，非产物测量 |
| overview / instruments | 台面 / 自动仪表组合 | overview不计关键原始证据；instruments拆特写 |

显示的不是拟合参数或隐藏类型，标准后旧动力学表与当前标准屏可以不同EVENT；按各自最新类型绑定。所有计证图必须匹配捕获、被选入且模型请求成功收到；几何或PNG存在不算送达。

## 版本、清单与验证

当前46项回归、独立120/120及CPU动态结构检查通过；232prim/6视角，OmniGlass.mdl需Isaac运行库解析。证据归本地runs/experiment-audit-20261119-identification。原始输入71文件快照与摘要保留；当前源码/资产身份使用audit-source-manifest.json，旧布局/贴图不因改版本号冒充重新生成。真正RTX逐视角截图、人工半分度核读、真实agent、正式seed和发布均待验。本轮几何不改，仅仪表显示协议与校验变更；CPU绑定面板不能代替真实视觉通过。

