# nmr_mixture_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/nmr_mixture_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 核磁混合物：资产来源与重建

当前动态入口对应任务2.5。唯一科学/验收说明为[任务卡](../../src/phybench/tasks/nmr_mixture_identification/README.md)，历史2.4说明见[history](history/README-before-audit-20261120.md)。

## 用途与文件

| 路径 | 用途/来源 | 运行状态 |
| --- | --- | --- |
| layouts/*.usda | 历史程序化审阅布局/演示层 | TaskSpec发现元数据，实时Studio不以静态层替代采集状态 |
| textures/* | 历史共享与仪表纹理，保留原身份 | 不提升为当前RTX验收 |
| [assets.py](../../src/phybench/tasks/nmr_mixture_identification/assets.py) | 拥有NMR磁体/样品/显示屏，复用CircuitBench实验台、labkit geometry/InstrumentFace | 当前动态几何/纹理 |
| [isaac_scene.py](../../src/phybench/tasks/nmr_mixture_identification/isaac_scene.py) | 实时任务场景入口 | 当前 |
| [audit-source-manifest.json](audit-source-manifest.json) | 当前源码/资产/协议/本地验证关联 | 当前审查清单 |

几何由仓库程序生成，字体与纹理由共享labkit提供；无新外部图片或授权来源。历史布局、原有贴图本次不改，依赖逐项记录于批次static-v2.json。

## 重建

仓库根PowerShell执行；宿主Python需OpenUSD、NumPy、Pillow、SciPy。CPU结构和实际绑定内容检查：

```powershell
$env:PYTHONPATH='src;.'
.runtime/audit-remediation312/python.exe runs/experiment-audit-20261119-identification/check_nmr_assets_v2.py
python tools/assets/export_bench_layout.py nmr_mixture_identification
python tools/tasks/scene_check.py plan nmr_mixture_identification --out runs/nmr-scene-plan.json
```

导出器需预先在Isaac生成标准贴图，并有历史布局来源保护；本轮不运行该导出去覆盖历史资产。正式Isaac6.0.1重建需匹配源码、控制端口、RTX与逐视角读图，不能以CPU贴图冒充。实时入口现场构建几何并消费scene_state，静态布局只用于审阅。不得覆盖历史结果或使用其他任务快照替代。

## 显示与视角

| 动态部件 | 显示 | 视角/证据 |
| --- | --- | --- |
| spectrum | signed六窗积分曲线，a.u. | spectrum；仅曲线不记完整量化 |
| correlation_map | 六窗逐项.1a.u.表及实际事件a/t/b/d | correlation_map；选中且送达才记六条 |
| SampleState | MIXTURE LOADED等中性状态 | sample_rack；无隐藏标签 |
| 双表组合 | 两张图 | instruments；只送达数值表才记六条 |
| 全景 | 光学台、磁体、样品 | overview；不记完整谱 |

表头绑定实际采集事件；改变当前控制不重标旧谱。生成器写实际绑定的1024×512贴图并关联源版本，CPU只证明内容和USD依赖，不能证明相机距离、遮挡或半分度可读。

## 当前与历史边界

审查材料与可重建脚本见[批次报告](../../runs/experiment-audit-20261119-identification/nmr_mixture_identification/report.md)。当前geometry未改，动态caption补恢复延迟并修复事件归属，旧静态图不换版冒认。当前RTX、人工核读和真实agent未运行；历史RC截图仅保留历史身份。正式环境需要Isaac运行时材质库，CPU依赖结果单列。

