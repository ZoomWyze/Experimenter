# double_slit_geometry_identification 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/double_slit_geometry_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 双缝几何辨识资产说明

**Geometric Parameter and Missing-Order Identification in Double-Slit Interference**；task_id=double_slit_geometry_identification，当前2.0开发候选。[科学合同与隐藏梯度](../../src/phybench/tasks/double_slit_geometry_identification/README.md)只在任务卡维护。

## 用途与归属

任务拥有程序化光学台、示意激光光路/放大双缝/光屏与三类仪表。Studio由任务isaac_scene.py现场构建，离线layout仅供审阅，不替代运行状态。固定示意几何不编码隐藏缝宽/间距，不可用作真值测量尺；定量信息只在已记录仪表面。共享器材材质/字体由labkit维护。

## 文件与依赖

| 路径/入口 | 用途 | 来源 | 运行必需 |
| --- | --- | --- | --- |
| layouts/*_scene_layout.usda | 历史离线审阅布局 | 原程序化导出，未在本轮重导出 | Studio不加载 |
| layouts/*_scene_demo.usda | 历史演示层 | 原布局和装饰 | 非科学验收 |
| textures/*.png | 历史仪器/材质贴图 | 原导出内容寻址缓存；未重绘或提升来源认证 | 依实际USD引用 |
| ../../src/phybench/tasks/double_slit_geometry_identification/assets.py | 场景/几何和显示绑定 | 当前源码 | 是 |
| ../../src/phybench/tasks/double_slit_geometry_identification/instrument_panel.py | 控制读数、事件与NN身份原始表 | Pillow在实际渲染运行时生成并绑定物理仪表 | 是 |
| audit-source-manifest.json | 当前源码/资产摘要与协议、验证边界 | 本批次检查脚本 | 可追溯清单 |
| history/README-v1.9.md | 原1.9资产说明全文 | 保留原文，状态为历史 | 否；当前入口为本文 |

依赖NumPy、Pillow、OpenUSD、labkit材质/字体；正式视觉需Isaac Sim6.0.1 RTX。CPU USD检查若报告Isaac内置MDL依赖，应与运行库分开记录，不能用CPU缺库断言RTX故障。旧贴图来源与环境不因当前文档编辑而升级。

## 重建方法

仓库根目录、Windows PowerShell：

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py double_slit_geometry_identification
python tools/tasks/scene_check.py plan double_slit_geometry_identification --out runs/double-slit-scene-check.json
python tools/tasks/scene_check.py drive runs/double-slit-scene-check.json --control http://127.0.0.1:49130/command
```

导出命令使用当前程序化构建器与纹理生成入口；正式标准贴图/截图须在已核验Isaac6.0.1 RTX环境生成。drive依赖已启动且源码/资产/协议一致的Isaac控制端；本轮未启动或重启服务。手工历史布局覆盖需先检查差异并显式选择force。动态cache位于PHYBENCH_STUDIO_CAPTURE_ROOT/instrument-textures/double_slit_geometry_identification，不把宿主CPU面板当成正式截图。

## 仪器显示与视角

| 渲染部件/视角 | 显示与单位 | 身份/限制 |
| --- | --- | --- |
| laser | 已采集波长整数nm，另列当前设置 | EVENT:w，capture_pattern自动 |
| screen_scale | 已采集屏距.01m，另列当前设置 | EVENT:D，capture_pattern自动 |
| pattern_values_1/2/3 | 各27点，y=.2mm格、I=.001；三列九行 | 页头EVENT及每行NN，ID=EVENT:yNN/INN；只接收该页原始记录收据 |
| pattern | 最新完整81点曲线，轴单位和原采集波长/屏距 | 纯曲线不替代原始表，不拼接多事件 |
| overview、slit_plate | 实验台与放大示意双缝 | 不作定量原始证据 |
| instruments | 上述仪表视角集合 | 只对被选中且实际送达模型的原始图记收据 |

改控制不会改写旧图样回读，重开不重采。捕获时绑定事件ID，后续同批采集不能错绑旧帧；送达前图片不支持预测锁定。只有最新图样可重开，agent须自行保留已获得图像。

## 版本、清单与验证

2.0保留科学模型和隐藏梯度，更新事件/样点身份、原始表、控制读数与证据送达。旧layout/贴图保持原内容，不冒称2.0重新导出。当前摘要在audit-source-manifest.json，原输入和本轮CPU/显示oracle/动态USD验证在本地runs/experiment-audit-20261119-identification/double_slit_geometry_identification/。

真实RTX、逐视角人工半分度读数、真实agent和正式seed尚未执行；CPU面板可见、USD依赖可解析或显示oracle通过均不能代替这些验收。模型可见所有题面、工具、错误和仪表文字保持英文，本文为开发文档。

