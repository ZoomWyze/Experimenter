# 重力加速度规律辨识资产

## 资产用途与归属

注册task_id=`gravity`，当前科学候选版本`6.1`。唯一科学任务卡见[任务卡](../../src/phybench/tasks/gravity/README.md)。运行通过[isaac_scene.py](../../src/phybench/tasks/gravity/isaac_scene.py)程序化构建；布局仅供审阅，不替代实时场景。实验台/相机由任务的assets.py或isaac_scene.py维护。

## 文件与依赖

| 路径/类别 | 作用 | 来源或生成器 | 运行必需 |
| --- | --- | --- | --- |
| layouts/ | USD布局与演示叠加，审阅用 | 程序化场景导出或历史组合，逐文件来源见原manifest | 否；发现元数据引用须保留 |
| source/（存在时） | 部件USD及引用 | 历史源资产；依赖通过USD合成解析 | 引用方需要，不能作为缓存删 |
| textures/（存在时） | 仪表/器材图片 | 既有程序化或历史贴图，来源未证实者保留原身份 | 被源码/资产引用者需要 |
| generated/（存在时） | 导出物和生成清单 | 原批次manifest，不是可删缓存 | 按引用保留 |
| result-only-source-manifest.json | 6.0源码/资产关联摘要 | 本轮批次生成；不认证重建或RTX | 6.0历史开发审计入口 |
| audit-source-manifest.json | 5.3历史源码/资产关系 | 原批次保留 | 历史 |
| remediation-source-manifest.json、evidence-alignment-source-manifest.json、prospective-source-manifest.json、outcome-pilot-manifest.json、history/ | 历史生成/协议关系 | 保持原摘要与版本 | 证据保留 |

## 重建方法

在仓库根目录，Python≥3.10、NumPy/Pillow/OpenUSD；正式贴图/截图使用Isaac Sim 6.0.1 RTX。OpenUSD结构检查不需要GPU。布局导出须先审查差异，不覆盖历史冻结资产。原文件职责和生成来源见[历史来源说明](history/README-before-audit-20261118.md)，不把历史数据当当前验收。

```bash
PYTHONPATH=src:. python tools/assets/export_procedural_scene.py gravity
PYTHONPATH=src:. python tools/tasks/scene_check.py plan gravity --out runs/gravity-scene-plan.json
python tools/tasks/scene_check.py drive runs/gravity-scene-plan.json --control http://127.0.0.1:49130/command
```

PowerShell先设`$env:PYTHONPATH='src;.'`再执行python后命令；drive需要已匹配源码的Isaac实例。无独立textures.py时不可调用不存在的任务贴图入口，应使用场景构建器及共享显示组件，在Isaac内生成标准贴图。程序化几何/字体/材质沿用仓库原来源，不新增外部素材许可声明。

## 仪器显示与视角对应

| 运行视角 | 仪器/显示量及单位 |
| --- | --- |
| `overview` | 整台装置 |
| `measurement` | 完整标尺(m)/秒表(s) |
| `measurement_upper` | 标尺上段0.95–2.25 m及秒表 |
| `measurement_lower` | 标尺下段0–1.30 m及秒表 |

高度0.55–2.25 m；苹果150 g；尺2 cm分度、读数采用0.005 m插值网格读象牙色中心指标；秒表0.001 s，释放起时落地停时；序列36帧、30 Hz。每次释放相对时间相位复位是模拟控制器属性。
显示状态由robot_free.py驱动，场景sync映射到仪表部件/动态显示；对应视角与实际采集限制见任务卡第4/7章。布局相机数不等于运行视角数。

## 版本、清单与验证

6.0关联清单为[result-only-source-manifest.json](result-only-source-manifest.json)。历史清单、USD元数据与冻结资产不覆盖。6.0沿用几何/贴图，秒表显示由display.py共同映射，局部异常同步于数值与场景，真实运动不变。结构检查、本地科学与oracle结果见runs/gravity-result-only-20261123/report.md；本轮未运行当前RTX、人工读图、真实agent或远端发布，不能沿用旧通过状态。GPU政策见根AGENTS.md。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。


6.1修改共享秒表事件及科学报告，几何/贴图不变。源码冻结见../../docs/scientific-contracts/gravity.json；6.0清单不认证6.1，当前RTX未运行。
