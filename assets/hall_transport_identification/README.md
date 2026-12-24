# hall_transport_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/hall_transport_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 霍尔输运辨识资产

## 资产用途与归属

任务hall_transport_identification当前2.0；[唯一科学任务卡](../../src/phybench/tasks/hall_transport_identification/README.md)。运行由assets.py/isaac_scene.py现场构建，复用circuit环境、共享几何、导线与InstrumentFace屏。正式历史布局是审阅元数据，不能替代运行状态。

## 文件与依赖

| 文件/类别 | 作用 | 来源/生成器 | 运行必需 |
| --- | --- | --- | --- |
| layouts/*layout.usda | 旧版冻结审阅导出 | generation-manifest.json所记RC运行时 | 发现元数据；在线由源码构建 |
| layouts/*demo.usda | 历史演示叠加 | 原导出/组合 | 演示引用时保留 |
| textures/ | 标准家具、数字屏历史贴图 | 原生成清单；不改变来源身份 | 被几何引用者必需 |
| generation-manifest.json | 原生成环境和摘要 | 原批次；不重标2.0 | 历史证据 |
| audit-source-manifest.json | 2.0源码/资产对应 | 当前审查批次 | 开发入口 |
| history/ | 历史说明 | 原README保留并标记历史 | 证据与来源 |

## 重建方法

工作目录仓库根，Python≥3.10、NumPy/Pillow/OpenUSD；正式渲染用Isaac Sim6.0.1 RTX。字体在CPU和RTX环境可能不同，CPU动态纹理只能核查内容/绑定。动态屏由InstrumentFace在渲染运行时按公开显示内容生成并以内容哈希防缓存；没有独立任务textures.py。

```bash
PYTHONPATH=src:. python tools/assets/export_bench_layout.py hall_transport_identification
PYTHONPATH=src:. python tools/tasks/scene_check.py plan hall_transport_identification --out runs/hall-scene-plan.json
python tools/tasks/scene_check.py drive runs/hall-scene-plan.json --control http://127.0.0.1:49130/command
```

PowerShell先设$env:PYTHONPATH='src;.'。正式导出须在匹配的渲染环境并审查差异，不能覆盖历史冻结层。CPU可复建至runs，命令见本批次check_hall_assets.py；drive须已有匹配Isaac服务。本轮无外部素材或新增授权声明，历史贴图来源按原清单；[原始说明](history/README-before-audit-20261120.md)保留RC版本事实。

## 仪器显示与视角对应

| 视角 | 几何/显示 |
| --- | --- |
| overview | 全台布局、磁体、线圈、样品和双屏 |
| sample_contacts | 12×4×0.5mm条及六触点、引线；支架与认证样品分开 |
| instruments | 1024×512数字屏显示最近B(T)、I(mA)、Vx/Vy(mV)，均0.001分度 |
| transport_plot | 已采集Vy随B散点，标注变化I，不作为精确四原始值 |

仅displayed与events驱动屏，隐藏模型不直接进入图片；准备捕获时绑定对应显示事件，成功选图送达才记证据。操作设置只返回公开控制值，采集自动两屏。数值轨读相同舍入事件。

## 版本、清单与验证

2.0源码/资产关系见[audit-source-manifest.json](audit-source-manifest.json)；原generation-manifest保持原字节。正式布局/贴图未覆盖，CPU程序化导出、图像解码、纹理内容及依赖在runs/experiment-audit-20261119-identification/hall_transport_identification单列。当前RTX全视角、人工半分度和真实agent未验，不沿用历史通过标签。共享服务器GPU政策见根AGENTS.md。

