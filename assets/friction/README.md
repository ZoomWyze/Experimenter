# friction 当前资产状态

当前源码任务版本 `3.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/friction/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 摩擦实验资产

归属friction2.0开发候选。[当前任务卡](../../src/phybench/tasks/friction/README.md)负责科学规则；本目录只解释资产来源、显示与重建。

## 文件与依赖

| 路径 | 作用与来源 | 运行关系 |
| --- | --- | --- |
| layouts/ | 原程序化导出的结构审阅布局、演示层 | TaskSpec发现/审阅；不替代Studio实时插件 |
| source/、generated/ | 保留原始和生成历史层 | 原引用保留，不删除、不改为新验收 |
| [isaac_scene.py](../../src/phybench/tasks/friction/isaac_scene.py) | 原实时斜面、滑块、砝码盘及运动几何 | Studio现场构建；本轮未改变几何 |
| [instrument_panel.py](../../src/phybench/tasks/friction/instrument_panel.py)、[visual.py](../../src/phybench/tasks/friction/visual.py) | 当前动态仪表PNG和绑定面 | 显示事件驱动；运行产物写runs/instrument-textures/friction |
| audit-source-manifest.json | 本轮源码/资产摘要、协议与验证范围 | 审查收尾生成；不把旧布局重标成新RTX证据 |
| [历史资产说明](history/README-v1.16.md) | 原1.16说明 | 包含已失效6m描述，仅存历史 |

共享材质/字体来自仓库labkit与Isaac运行环境；几何为程序化图元。CPU检查使用usd-core、numpy、Pillow；RTX使用项目当前Isaac Sim 6.0.1。具体未解析材质按清单列出，不以CPU组合代替Isaac依赖验证。

## 重建

仓库根目录，PowerShell先设置 `$env:PYTHONPATH='src;.'`，使用具备上述依赖的Python：

```powershell
python tools/assets/export_procedural_scene.py friction
python tools/tasks/scene_check.py plan friction --out runs/friction-commands.json
```

export会重建审阅布局；须在需要输出更新时运行，不能覆盖历史冻结证据。本轮另在审查目录构建动态USD和PNG而不改原layouts。真实截图使用已匹配源码的Isaac控制端；本轮未启动、重启或部署服务。

## 显示与视角

inclination_dial保留0.5deg/div角盘并新增0.001deg数字；static_motion显示完整ID、质量、命令角和moving判决；stroboscopic_motion十行均显示完整事件ID和索引、0.000001s时间、0.0001m位置及位移尺。overview保留实际1m行程对应原几何比例，回放插值已采轨迹，不是新试验。重新配置后载具回释放端。

真实接触几何、砝码盘与胶囊定位仍由原scene维护。图像仅呈现已获得的事件，不显示隐藏参数或档位；最新仪器记录重复渲染不重新抽样。

## 版本和验收

当前资产显示版本friction-assets-2.0；几何保持原内容，数字显示改变须新做真实RTX可读性检查。本轮CPU结构和4张绑定纹理检查通过；RTX、人工与真实agent均未验收。[当前manifest](audit-source-manifest.json)记录实际结果；历史贴图、布局、早期检查不自动继承为2.0通过。

