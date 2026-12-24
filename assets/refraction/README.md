# refraction 当前资产状态

当前源码任务版本 `5.1`，L1–L4＋仅最终结果验收。动态显示由当前lab的受扰采集事件驱动，两轨同源。复用既有装置、相机与仪表，不重建静态USD/纹理；本轮没有RTX、人工可读性或真实agent验收。既有manifest/hash保持原身份，不能作为当前协议通过证明。

[当前任务卡](../../src/phybench/tasks/refraction/README.md) · [全量审查报告](../../runs/experiment-audit-20261124-identification-comprehensive/report.md)。

[本轮L4实际场景CPU构造/同步](../../runs/experiment-audit-20261124-identification-repairs/l4-scenes-final/matrix.json)。OmniGlass.mdl属于Isaac标准MDL运行库依赖，已有UsdPreviewSurface后备；本地usd-core未解析不能判成仓库丢文件，运行库/RTX状态仍待实测。

## 历史来源与重建资料（保留原身份）

以下为整改前的来源、依赖、生成入口及历史验证说明；其中旧科学/证据/版本说法仅描述历史状态，当前合同以任务卡及源码为准。

# 介质折射率规律辨识资产

## 资产用途与归属

注册task_id=`refraction`，当前科学候选版本`4.3`。唯一科学任务卡见[任务卡](../../src/phybench/tasks/refraction/README.md)。运行通过[isaac_scene.py](../../src/phybench/tasks/refraction/isaac_scene.py)程序化构建；布局仅供审阅，不替代实时场景。实验台/相机由任务的assets.py或isaac_scene.py维护。

## 文件与依赖

| 路径/类别 | 作用 | 来源或生成器 | 运行必需 |
| --- | --- | --- | --- |
| layouts/ | USD布局与演示叠加，审阅用 | 程序化场景导出或历史组合，逐文件来源见原manifest | 否；发现元数据引用须保留 |
| source/（存在时） | 部件USD及引用 | 历史源资产；依赖通过USD合成解析 | 引用方需要，不能作为缓存删 |
| textures/（存在时） | 仪表/器材图片 | 既有程序化或历史贴图，来源未证实者保留原身份 | 被源码/资产引用者需要 |
| generated/（存在时） | 导出物和生成清单 | 原批次manifest，不是可删缓存 | 按引用保留 |
| audit-source-manifest.json | 当前源码/资产关联摘要 | 本轮审查脚本；不认证重新生成 | 开发审计入口 |
| prospective-source-manifest.json、outcome-pilot-manifest.json、history/ | 历史生成/协议关系 | 保持原摘要与版本 | 证据保留 |

## 重建方法

在仓库根目录，Python≥3.10、NumPy/Pillow/OpenUSD；正式贴图/截图使用Isaac Sim 6.0.1 RTX。OpenUSD结构检查不需要GPU。布局导出须先审查差异，不覆盖历史冻结资产。原文件职责和生成来源见[历史来源说明](history/README-before-audit-20261118.md)，不把历史数据当当前验收。

```bash
PYTHONPATH=src:. python tools/assets/export_procedural_scene.py refraction
PYTHONPATH=src:. python tools/tasks/scene_check.py plan refraction --out runs/refraction-scene-plan.json
python tools/tasks/scene_check.py drive runs/refraction-scene-plan.json --control http://127.0.0.1:49130/command
```

PowerShell先设`$env:PYTHONPATH='src;.'`再执行python后命令；drive需要已匹配源码的Isaac实例。无独立textures.py时不可调用不存在的任务贴图入口，应使用场景构建器及共享显示组件，在Isaac内生成标准贴图。程序化几何/字体/材质沿用仓库原来源，不新增外部素材许可声明。

## 仪器显示与视角对应

| 运行视角 | 仪器/显示量及单位 |
| --- | --- |
| `overview` | 整台装置 |
| `measurement` | 光路量角器(°) |

量角器2°分度；法线为角度零点，入射5–75°；450/532/650 nm，双向入射；正常显示角σ=0.14°。数值坐标来自同一带噪显示光线，不是隐藏真值。
显示状态由robot_free.py驱动，场景sync映射到仪表部件/动态显示；对应视角与实际采集限制见任务卡第4/7章。布局相机数不等于运行视角数。

## 版本、清单与验证

当前关联清单[audit-source-manifest.json](audit-source-manifest.json)，[4.2历史清单](evidence-alignment-source-manifest.json)保留原身份；原[历史整改清单](remediation-source-manifest.json)保留。新清单保存源码、协议及资产内容摘要。历史清单不覆盖，USD原生成元数据不改成当前科学版本。静态布局/原贴图未改；运行场景动态状态去掉潜在正常角幽灵射线，CPU程序化场景另存批次；本批次CPU检查记录于runs/experiment-audit-20261119-identification/refraction，原CPU检查见runs/experiment-audit-20261118-six-pilots，RTX、人工半分度读数、真实agent本轮未运行，不能沿用历史通过状态。GPU政策与服务边界见根AGENTS.md。

显示角度在robot_free.py量化至0.5°网格，数值坐标与RGB光线共享该显示角；2°分度未更改。发光即冻结，坐标重复回放不重新抽噪；measurement图准备绑定原ID，实际选择送达才计证。

