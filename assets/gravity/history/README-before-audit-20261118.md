> 历史说明：原文保存于本轮input-documents；以下仅为迁移后修正相对链接。当前入口为[资产README](../README.md)，不使用本历史页确定现行版本。

> 2026-11-18 当前科学候选版本 5.0：新前瞻预测、异常时序与证据门见任务卡。下列旧资产/RTX记录保持原版本含义，不自动升级；本轮沿用计量几何。当前源码及资产对应摘要见 prospective-source-manifest.json；当前版本RTX与人工读图未在本轮执行。

# 自由落体重力规律探究：4.0 资产说明

> 当前任务源码已进入 4.1 开发版，规则见 [开发修复说明](../../../docs/gravity-evidence-v41-development.md)。本资产清单记录 4.0 历史快照，不是当前源码的校验清单；4.1 尚未完成资产重新审计与视觉校准。

本资产包服务于 `gravity` 4.0。科学合同见[任务卡](../../../src/phybench/tasks/gravity/README.md)，题面与证据门控见[4.0 协议](../../../docs/gravity-evidence-v4.md)。开发说明使用中文；模型工具及仪器文字使用英文。

## 资产组成

|文件|用途|
|---|---|
|layouts/gravity_scene_layout.usda|完整装置的离线审阅布局|
|layouts/gravity_scene_demo.usda|历史演示布局，不能代替实时运行场景|
|source/apple.usda|苹果、果梗与叶片|
|source/precision_ruler.usda|标尺部件|
|source/release_module.usda|释放机构|
|source/imaging_rig.usda|相机装饰部件|
|source/calibration_safety.usda|校准与防护组件的层级占位；实体由实时构建器生成|
|source/catch_tray.usda|接收托盘|

八个 USD 均按当前任务更新层元数据，采用米制、Z 向上。图元数量与相机路径以 [outcome-pilot-manifest.json](../outcome-pilot-manifest.json) 的逐文件审计为准，不手工维护容易过期的统计数字。历史清单位于 history/，不表示当前资产状态。

## 实时场景与显示来源

实时几何、材质、标尺、秒表及相机由 [isaac_scene.py](../../../src/phybench/tasks/gravity/isaac_scene.py) 构建，运动与计时显示由 [robot_free.py](../../../src/phybench/tasks/gravity/robot_free.py) 驱动，辅助图像由 [visual.py](../../../src/phybench/tasks/gravity/visual.py) 生成。物理真值属于 model.py，不能通过装置文字、贴图或资产元数据泄露隐藏条件。

本次将资产版本统一至 4.0，并核验已有装置属性；不为协议更新任意改变已校准的仪器几何。静态 USD 不替代实时场景，也不证明秒表和运动动画正确。没有独立任务 textures.py；材质和仪表显示由构建器及共享组件生成。

## 视角、量程与读数

苹果质量 150 g，释放高度 0.55–2.25 m。高度指苹果中心相对尺零点的位置，落地为零；读取象牙色中心指示标，不读果顶或果梗。标尺分度 2 cm，秒表显示分辨率 0.001 s。每次释放提供 36 帧、30 Hz，落地后保持终值，重复回放不产生独立观测。

|运行视角|用途|
|---|---|
|overview|装置全景|
|measurement|完整测量视角|
|measurement_upper|上段读数，保守可读高度 0.95–2.25 m|
|measurement_lower|下段读数，保守可读高度 0–1.30 m|

视觉轨只能回放最近一次释放。读图必须基于苹果中心与相邻刻线均可见的画面。离线 USD 相机不等同于全部运行时视角。

## 与 4.0 任务的对应关系

科学题面只描述探究目标、估计和证据要求；仪器操作放在 help/observe，提交字段和公开阈值放在 submit/help。仪器表面不印机制分类、答案、评测等级或操作顺序。

完整成功要求科学结果正确、证据充分，并满足有效提交及预算。L1/L2 的 g 相对误差容差为 2%；L2 核验仪器异常与正常对照；L3 核验重复出现的非恒定运动，探索性拟合精度仅作诊断。模型自身读图纠错记录于 reading_corrections，不当作仪器故障。证据来自真实获得的显示记录，不通过资产补充隐藏轨迹。

## 更新与结构核验

在安装 OpenUSD 的 Python 环境中，从仓库根目录运行：

```bash
python tools/assets/update_gravity_assets.py
```

该命令更新八个 USD 的版本元数据，逐个重新打开，比较更新前后的场景属性，核验米制和 Z 轴，生成资产及任务源码（含配置、模板和说明）的 SHA-256 清单。旧命令 update_gravity_v3_assets.py 作为兼容入口转发到现行工具，不再把版本退回 3.0。

需要重建离线布局时运行 `PYTHONPATH=src:. python tools/assets/export_procedural_scene.py gravity`，之后重新运行资产更新工具。重建布局属于单独的几何变更，不能自动沿用既有视觉验收。Windows PowerShell 使用 `$env:PYTHONPATH='src;.'`。

## 验收与部署边界

当前清单记录 CPU OpenUSD 结构检查，不能代替真实 RTX 画面、人工识读与真实模型评测。4.0 真实 RTX/模型验收尚未运行；旧截图、视频、3.0 seed 1008 评测及其冻结源码按原版保存，不因本地资产更新而重新认证。

正式部署需冻结当前源码与资产，检查全景、完整尺面、上下近景、释放与落地边界、计时异常及独立复测。服务器用户 GPU 仅可使用物理 4–7，双视觉 worker 固定为 4/5。不得为资产更新修改正在运行的正式评测快照。
