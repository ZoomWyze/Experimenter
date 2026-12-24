# thermal_conductivity_identification 当前资产状态

当前源码任务版本 `3.2`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/thermal_conductivity_identification/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 热导率辨识资产

## 用途与归属

thermal_conductivity_identification当前候选2.0，[唯一任务卡](../../src/phybench/tasks/thermal_conductivity_identification/README.md)。独立米制绝热杆、加热器、冷端散热器、五热电偶与五显示面；没有地下或隐藏本构可见标记。

## 文件与依赖

| 路径 | 用途/来源 | 运行关系 |
| --- | --- | --- |
| layouts/* | 原审阅/演示静态层 | TaskSpec资产发现，Studio动态搭建 |
| textures/*、export-manifest.json | 原生成贴图/说明/身份 | 原位保留，非缓存，不重标当前通过 |
| audit-source-manifest.json | 当前源/协议/资产关联 | 审查完成生成，非RTX认证 |
| history/README-before-audit-20261120.md | 原1.6说明 | 历史边界 |

## 重建方法

仓库根目录，Python≥3.10、NumPy、Pillow、OpenUSD。[assets.py](../../src/phybench/tasks/thermal_conductivity_identification/assets.py)程序构建，[isaac_scene.py](../../src/phybench/tasks/thermal_conductivity_identification/isaac_scene.py)绑定原测量。共享InstrumentFace生成1024×512纹理，无独立任务textures.py。

```powershell
$env:PYTHONPATH='src;.'
python tools/assets/export_bench_layout.py thermal_conductivity_identification
python tools/tasks/scene_check.py plan thermal_conductivity_identification --out runs/thermal-scene-plan.json
python tools/tasks/scene_check.py drive runs/thermal-scene-plan.json --control http://127.0.0.1:49130/command
```

导出前核对差异，不覆盖冻结历史。标准读数核验用同源Isaac Sim6.0.1 RTX，CPU绑定图只验证结构/内容。本批次不启动GPU、不重启服务；原几何/材质来源见历史与构建器。

## 仪表和视角

| 视角 | 动态内容 | 证据范围 |
| --- | --- | --- |
| overview | 全景 | 无精确收件 |
| heater | 当前设置功率/稳态状态 | 控制状态 |
| power_meter | 原采样功率.1W | 一行 |
| temperature_values | 原采样0/50/100mm温度.1°C | 三行 |
| temperature_values_2 | 原采样150/200mm温度.1°C | 两行 |
| thermocouple_array | 五点趋势，caption绑定原实测功率 | 不替精确表 |

同一事件的三图实际选中送达才分别收件；切换功率时heater更新，原温度和功率/plot保持原采样。2.0仅修plot原先混用当前设定功率的问题，几何/静态层/贴图不改。

## 当前身份与验证

[批次报告](../../runs/experiment-audit-20261119-identification/thermal_conductivity_identification/report.md)记录源manifest、CPU实际绑定图、视角/依赖。原生成/RTX身份不改；当前RTX、人工半分度、真实agent、正式seed与发布待验。

