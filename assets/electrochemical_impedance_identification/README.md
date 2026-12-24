# electrochemical_impedance_identification 当前资产状态

当前源码任务版本 `3.0`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/electrochemical_impedance_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 电化学阻抗辨识资产

任务electrochemical_impedance_identification，2.0开发候选；科学/证据合同见[唯一任务卡](../../src/phybench/tasks/electrochemical_impedance_identification/README.md)。家具复用[circuit](../circuit/README.md)，自有三电极池、引线、工作站与三仪表；不复制共享家具。

## 文件与依赖

| 路径 | 作用与来源 | 运行必需 |
| --- | --- | --- |
| [assets.py](../../src/phybench/tasks/electrochemical_impedance_identification/assets.py)及[isaac_scene.py](../../src/phybench/tasks/electrochemical_impedance_identification/isaac_scene.py) | 现场程序构建和显示同步 | 是 |
| [instrument_panel.py](../../src/phybench/tasks/electrochemical_impedance_identification/instrument_panel.py) | 只呈现已记录三元组及EVENT/ID规则，不重算科学真值 | 是 |
| layouts/两层USD | 1.4历史审阅/演示导出，TaskSpec登记；实时插件不加载以替代状态 | 发现/审阅 |
| textures/ | 历史贴图，不提升为当前RTX认证 | 按共享构建器实际加载 |
| export-manifest.json | 原导出身份，不改写原摘要 | 来源追溯 |
| audit-source-manifest.json | 本次2.0源码/文档/资产摘要与状态 | 审查追溯 |
| [history/README-v1.4.md](history/README-v1.4.md) | 原1.4说明全文与状态声明 | 历史追溯 |

## 重建

从仓库根目录，Python≥3.10，NumPy/SciPy/Pillow/OpenUSD；标准纹理和真实截图在Isaac Sim6.0.1 RTX环境生成。PowerShell：

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py electrochemical_impedance_identification
python tools/tasks/scene_check.py plan electrochemical_impedance_identification --out runs/impedance-scene-commands.json
python tools/tasks/scene_check.py drive runs/impedance-scene-commands.json --control http://127.0.0.1:49130/command
```

导出需已有标准贴图，未匹配来源/手工布局不可盲目覆盖；drive需另行授权并使用匹配源码的已运行服务。本轮不启动服务，不重导出历史USD/贴图；CPU动态图层输出至runs批次，用于结构和面板检查，不声称正式RTX资产。没有任务textures.py，不调用不存在的生成器。字体/材质来自共享labkit，不能伪称全部手绘资产可程序重建。

## 仪器与视角映射

impedance_meter为1024×512物理屏：频率.0001Hz、实/虚部.1ohm、符号和单位、EVENT与:f/r/i完整ID构造、采集时连接/幅度。读取最新完整事件，最新不完整清空，不拼旧图。electrode_cell显示当前频率/幅度和.1s时钟，改变设置不覆盖已采阻抗。nyquist_plot画Re/-Im；bode_plot只画模值对log10频率。overview和曲线不是原始证据。instruments展开原始表与Nyquist。全部显示来自lab已记录状态，无隐藏真值或难度文字。

## 版本与验收

audit-source-manifest.json为2.0本地源码关联，历史export-manifest与layouts保留原身份。原始文件字节及迁移表保存在本地runs/experiment-audit-20261119-identification批次。当前CPU/OpenUSD及数值/显示oracle本地验收通过，167 prim/6视角/独立120局；结果归批次报告。真实RTX逐视角、人工半分度核读、实际模型、正式种子和发布未运行，历史截图不作本次认证。

