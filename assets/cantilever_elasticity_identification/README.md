# cantilever_elasticity_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/cantilever_elasticity_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 悬臂梁辨识资产

## 资产用途与归属

cantilever_elasticity_identification 2.0开发候选，自有程序化梁台。科学/证据当前入口为[任务卡](../../src/phybench/tasks/cantilever_elasticity_identification/README.md)。Studio现场由assets.py构建，layouts为审阅导出，不替代动态状态。

## 文件与依赖

| 路径/类别 | 作用 | 来源或生成器 | 运行必需 |
| --- | --- | --- | --- |
| layouts/*_scene_layout.usda | 注册审阅布局 | export_bench_layout.py / assets.py | 元数据与审阅 |
| layouts/*_scene_demo.usda | 历史演示 | 原导出层 | 非验收证据 |
| textures/ | InstrumentFace字体与表面贴图 | instrument_face.py、asset_finish.py及原export-manifest | 动态现场构建解析/生成对应资源 |
| export-manifest.json | 原导出身份 | 原生成器 | 历史保留，不重标当前RTX |
| audit-source-manifest.json | 当前源码/协议/资产关联 | 本轮摘要 | 审查来源，非重新渲染证明 |

## 重建方法

仓库根目录，Python≥3.10、numpy/Pillow、usd-core26.8；正式RTX环境Isaac Sim6.0.1，实际字体/纹理由当前InstrumentFace生成器解析。几何来自仓库assets.py，未引入外部手工模型。

```bash
python tools/assets/export_bench_layout.py cantilever_elasticity_identification
python tools/tasks/scene_check.py plan cantilever_elasticity_identification --out runs/cantilever-commands.json
python tools/tasks/scene_check.py drive runs/cantilever-commands.json --control http://127.0.0.1:49130/command
```

PowerShell先设PYTHONPATH包含src和仓库根目录；本轮未重写原静态布局或纹理。drive需要匹配当前源码的RTX服务，未执行。

## 仪器显示与视角对应

| 视角 | 显示/单位/分度 | 动态入口与限制 |
| --- | --- | --- |
| caliper | 宽/厚mm，.01mm | 两条仪表文本；数值同精度 |
| length_scale | 长度mm，1mm | set_length对应文本 |
| load_cell | 载荷N，.01N | set_load对应文本 |
| dial_gauge | 零点/增量位移mm，.01mm，0–12mm | 卸载与采集动态文本；坏表不改变物理梁形 |
| beam | 实际形变/夹持/探头接触 | 由physical_tip_deflection_mm及clamp_tip_deflection_mm合成，梁弯曲+夹持线性转动 |
| overview | 全台布局 | 不计定量证据 |

原实现以错误表读数直接变形梁，现分离真实几何与仪表显示；梁形由PL³弹性分量与PL²夹持分量合成。端部探头保持表面接触，静态几何未新增。图像身份与成功模型送达由任务lab维护。

## 版本、清单与验证

当前[audit-source-manifest.json](audit-source-manifest.json)关联2.0；静态USD与纹理保留原export-manifest身份，未伪造重新生成。动态梁形与公开位移量程变化须当前RTX/人工/真实agent验收，本轮未运行。结构与开发oracle见[报告](../../runs/experiment-audit-20261119-identification/cantilever_elasticity_identification/report.md)，旧说明见[输入](../../runs/experiment-audit-20261119-identification/cantilever_elasticity_identification/asset-before.md)。

