# 新增与迁移实验

当前规则见[实验规范](experiment-spec.md)，注册身份见[生成状态页](current-status.md)。当前入口不保留往轮状态；历史原文已归档。

## 1. 定位与科学设计

读取 AGENTS.md、git status、实验注册和相近装置，优先复用已有实验台。以任务卡先写清最终科学问题、私有验收误差、仪器精度与二维格：L1 已知/理想，L2 已知/真实，L3 未知/理想，L4 未知/真实。默认完整实现四档；仅用户明确缩减范围或确有未完成缺口时单列，不把 L4 预留算作完成。

L3 不能只是参数偏移、扩大范围或增强已有故障。开发端必须以独立重复或跨条件数据证明 L1 模型即使重估允许参数也不能共同解释观测，修正解释能预测域内新条件。这不生成参评 agent 的过程门。

现有骨架生成入口按仓库 Makefile：

```bash
make new-task TASK=pendulum TITLE="Pendulum experiment"
make new-task TASK=acid_strength TITLE="Acid strength" BENCH=titration
```

生成后登记 tests/unit/task_status.py 的 IN_PROGRESS；该名单不隔离生产场景。任务卡固定八章，唯一入口 src/phybench/tasks/<task>/README.md。科学答案留开发文档，不打包到 agent 输入。脚手架必须提供 `contract.py`，并把当前任务版本声明成检查器可识别的字段。开发占位需在冻结前替换成可执行合同；正式任务范围仍由 `tools/evaluation/formal_50_tasks.json` 控制。

## 2. 实现数值与结果合同

- spec.py：任务版本、evaluation_protocol=scientific-result-only-v1、condition_protocol=law-observation-2x2-v1、实际已实现 difficulties。
- model.py：公共设定仅依赖 seed；科学随机流依赖规律轴，异常随机流独立。L1/L2、L3/L4 同 seed 同动作真实状态配对。
- robot_free.py：公开工具及 help、量化显示、独立采集与回放；异常固定到事件，新采集可有正常对照。使用 OutcomeLabMixin 冻结提交。
- evaluator.py：验证必要结果的类型/单位/有限数、真实目标与私有验收误差，调用 core/result_only.result；不调用旧 finalize、assess_evidence、enforce_report 或 prospective 门。
- 实验特有的科学检查与私有观测定位留在任务插件中；新任务不要向 core 添加按任务 ID 分支。定位通过 lab 的 `private_measurement_targets()` 提供，结果构造器负责通用预算、状态和协议字段。
- 诊断/配制验真实初始故障及必要修复/产品终态，不只比较自报数字。函数答案可在公开域内新条件验精度，不强制 agent 先预测。
- measurements、reasoning 等普通诊断字段可选且不参与成功。observation_review 是必填科学结果：先检查公开格式，再验收判断与定位是否正确。
- reference_solve 使用仪器显示和公共工具；视觉用特权显示时明确 oracle。可采用不同实验策略，不强制先假设或特定测量次数。

数值候选隔离见 [数值隔离](numerical-isolation.md)，本地参考通过不代表候选可读隐藏源码。

## 3. 视觉接口与场景

VisualLab 继承科学 lab，以 observe 替代 read_*；操作回执不夹带读数真值。help、schema 与方法白名单一致，题面两轨相同。仪器单位、分度、操作域、真实修复目标和结果格式放 help/submit；验收精度、误差公式及评分边界只留私有 evaluator。系统提示由协议选择，不复制旧假设顺序或证据规则。

scene_state 是仅送 Isaac 的私有渲染状态。场景与数值共享受扰动显示事件、量化和时间语义。图像选择/送达仍记录，用于基础设施与显示诊断，不是结果成功条件。

场景入口 create_scene(context)，对象实现 task_id、root_path、overview_camera、reset、sync、apply_tool、camera_view、update_animation；序列回放实现 begin_capture_replay、capture_at、end_capture_replay。不得修改其他实验或共用房间。单场景构造/动画异常可影响共享 runtime，先在独立实例验证。

capture_request 可返回 single、views（1–8 机位）或 sequence（如 36 帧/30 Hz）；只能声明实际可读视角。几何按实际尺寸放 z=0.47 m 台面，材质和程序网格复用 labkit。贴图版本变化升级缓存身份；新布局导出前核对手工/共享引用。

```bash
make task-textures TASK=pendulum
make task-layout TASK=pendulum
PYTHONPATH=src:. python tools/tasks/scene_check.py plan pendulum --views overview --out runs/pendulum-plan.json
python tools/tasks/scene_check.py drive runs/pendulum-plan.json --control http://127.0.0.1:49130/command
```

只在确有对应贴图/布局生成器时执行这些命令。当前项目视觉验收环境按[实验规范](experiment-spec.md)使用 Isaac Sim 6.0.1 RC.7 RTX；运行记录必须包含实际完整构建版本与镜像摘要，不能把 RC 记录写成正式 6.0.1 验收。GPU、容器名和端口选择遵循 AGENTS.md 与 [部署规范](deployment.md)。不使用默认共享实例名称覆盖活动服务；本地索引 0 不代表物理 GPU 0。每个视角在模型实际收到分辨率下人工检查刻度、遮挡与黑帧。

## 4. 验证与收尾

1. 测全部已实现档位的数值/特权显示 oracle、同 seed 配对、异常固定与恢复、基准最佳重拟合失配和修正解释新条件成功。
2. 测最终结果错误、格式/误差边界、真实产品不合格、预算和冻结；正确结果零测量/无证据/无预测应通过，错误普通可选笔记不改成功；可靠性结果缺失/错误应拒绝或失败。
3. 独立开发 seed、替代策略与猜测基线；开发0–999，正式≥1000。不要规定所有随机正确答案也必须失败。
4. 同步任务卡、配置/资产说明、模板/索引、UI 与消费者。按元数据验证新旧协议兼容，不顺带改未迁移任务科学结论。
5. 显式运行定向与共享检查：PHYBENCH_CONFORMANCE_TASKS=<task>，见 [开发流程](development.md)。移出 IN_PROGRESS 只表示进入默认共享测试，不意味着 RTX 或发布完成。
6. 当前 RTX、人工读数、真实 agent 双轨及发布各自记状态；录制 L1 演示沿用 tools/tasks/record_demo.py，特权参考录像不冒充模型发现过程。

新任务从1.0起，已有任务不得重置版本。合并/发布前完成范围内 make verify 与代码审查；缺少环境明确列未运行项。保留完整历史结果，不混合任务版本。具体文件归属见 [文件管理](file-hygiene.md)。
