> 历史说明：原文保存于本轮input-documents；以下仅为迁移后修正相对链接。当前入口为[资产README](../README.md)，不使用本历史页确定现行版本。

> 2026-11-18 当前科学候选版本 4.0：新前瞻预测、异常时序与证据门见任务卡。下列旧资产/RTX记录保持原版本含义，不自动升级；本轮沿用计量几何。当前源码及资产对应摘要见 prospective-source-manifest.json；当前版本RTX与人工读图未在本轮执行。

# 光学介质折射率与色散辨识：资产开发说明

**English name:** Refractive Index and Dispersion Identification in Optical Media

本说明对应注册任务 `refraction`，任务版本 `3.0`。规范依据为[实验开发规范 §5](../../../docs/experiment-spec.md#5-场景与资产)，科学合同与评分见[中文任务卡](../../../src/phybench/tasks/refraction/README.md)。

## 资产清单

| 目录 | 当前文件量 |
| --- | --- |
| `layouts` | 2 个文件 |
| `source` | 1 个文件 |

- [当前审阅布局](../layouts/refraction_scene_layout.usda)：OpenUSD 合成后有 784 个几何图元、3 个相机；米制、Z 向上、默认根节点 `/World`。
- [演示层](../layouts/refraction_scene_demo.usda)：独立于正式运行场景，装饰、相机和光照不构成科学验收。
- 导出/来源清单：本目录没有独立 manifest；本轮审查 inventory/usd/images JSON 记录文件和摘要。。清单描述的是生成时快照，不因本轮编辑文档而自动认证为最新源码。
- 全部文件、字节大小、USD 与图片 SHA-256 见本轮资产总表（本地证据，未随源码分发）。原有图片未重绘，来源未知的历史贴图不提升为标准 Isaac 贴图。

## 生成与运行

实际生成与显示源码：[isaac_scene.py](../../../src/phybench/tasks/refraction/isaac_scene.py)、[robot_free.py](../../../src/phybench/tasks/refraction/robot_free.py)、[visual.py](../../../src/phybench/tasks/refraction/visual.py)。几何来自本仓库程序化构建器；材质、字体和共享器材的依赖以源码导入与导出清单为准，科学参考资料见任务卡。

`TaskSpec.stage_path` 当前登记 `assets/refraction/layouts/refraction_scene_layout.usda`；`assets_dir` 登记 `assets/refraction`。这是资产发现/审阅元数据；Studio 由任务场景插件现场构建，不加载本目录的布局替代实时状态。科学真值属于模型，图片只能呈现已记录的显示状态，不能从资产读出隐藏参数。

## 视角与读数

下表从当前 Studio `observe` 公开枚举核对；相机是否实际覆盖读数仍须截图验收。观察不会自动产生独立复测。

| 视角 | 画面内容 |
| --- | --- |
| `measurement` | 标定测量窗口 |
| `overview` | 装置全景、器材位置与当前状态 |

各仪器最小分度、单位、关键事件与匹配容差见任务卡“关键读数”；具体格式和位置映射由本任务显示代码控制。须在模型实际收到的分辨率下达到半个最小分度；缩略图、静态贴图和 CPU 重开均不能证明可读。离线布局相机不等同于运行时 `camera_view` 全部入口。

## 重建与验证

从仓库根目录执行，Python 至少 3.10；CPU 结构检查需 OpenUSD、NumPy、Pillow。标准贴图和正式截图使用 Isaac Sim 6.0.1 RTX；历史 RC/CPU 产物按其原清单单列。

```bash
PYTHONPATH=src:.python tools/assets/export_procedural_scene.py refraction
PYTHONPATH=src:.python tools/assets/audit_experiment_assets.py --output runs/asset-compliance-local
PYTHONPATH=src:.python tools/tasks/scene_check.py plan refraction --out runs/refraction-commands.json
python tools/tasks/scene_check.py drive runs/refraction-commands.json --control http://127.0.0.1:49130/command
```

该导出器复用实时场景的程序化图元接口，仅生成结构审阅快照。仪表动态显示仍须在实际 Isaac 场景中检查。本包没有 `textures.py`；通过上文构建器的共享贴图/仪表面实现重建，不调用不存在的任务贴图模块。Windows PowerShell 先设置 `$env:PYTHONPATH='src;.'`，再执行代码块中 `python` 后的命令；`drive` 需要已启动且匹配源码的 Isaac 控制端口。对 L1–L3、关键边界和每个实际视角分别检查黑帧、遮挡、反光、单位、刻度、异常及独立复测。所有源、配置和资产必须来自同一冻结快照。

## 验收状态

2026-11-11 本轮完成 CPU 文件、图像解码与 OpenUSD 组合结构审查；逐文件结果见审查报告（本地证据，未随源码分发）。本轮未执行真实 RTX 逐视角截图、人工半分度核读和完整双轨发布验收；历史证据的版本、种子及运行环境应单独核对。纯色材质不强制要求 UV，缺 PhysX 刚体不代表分析模型驱动的实验故障。

模型可见的题面、工具、返回、错误信息和仪器文字仍须英文；本中文文档面向开发者。运行画面或科学评分的变更须按实验开发规范登记版本并重新验收；文档和离线布局检查不能替代发布验收。

## 当前资产结构与来源

折射任务采用混合资产边界：

- `source/` 拥有光学平台、量角器、半圆块、激光外壳、标签和 PBR 材质的程序化生成的 USD 几何；旧 Blender 计划不作为现有源文件；
- `generated/` 预留给扁平化或打包后的 USD 输出；
- `layouts/` 保存任务 spec 引用的稳定装配入口；
- 动态的入射、反射、透射以及可选的鬼影光线由 Isaac 场景插件根据私有 `scene_state` 生成，绝不作为真值写入资产。

基准真值来自 `phybench.tasks.refraction.model`，不是 RTX 材质折射。玻璃着色纯粹是视觉效果，因此渲染设置无法改变得分。

2026-11-11：测量相机后移 0.03 m，离线布局从更新的程序化源重新导出；CPU 视锥覆盖回归见审查报告，真实 RTX 核读待验。

## 2026-11-16 结果协议试点

历史2.0采用scientific-outcome-v1。公共验收与工具合同已更新，几何、量程、仪器文字及计量读数面继续复用本目录资产。资产中不写流程门控、隐藏等级或真值；重建不应将这些内容加入贴图。场景状态仍由唯一科学模型驱动。

`outcome-pilot-manifest.json` 记录本轮逐文件核对的资产摘要与协议版本；它不改写generated/manifest.json中的历史生成来源，不声称重新进行了RTX渲染。已有视频与截图属于其原版本。当前版本需独立执行RTX读数验收与真实模型评测。

## 当前 3.0 资产合同

科学结果与证据充分性同时核验；题面、工具合同、参考策略和证据读取接口已同步。几何、材质与显示量程未改变，故复用原 USD/贴图，不伪称重新渲染。outcome-pilot-manifest.json 固定当前源码与资产哈希；history/ 保留旧清单。3.0 真实 RTX、人工读图及模型评测状态为未运行；CPU 显示 oracle 不是视觉验收。

详细要求见[五项实验 3.0 协议](../../../docs/five-experiment-evidence-v3.md)。
