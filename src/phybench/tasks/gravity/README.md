# Gravitational Acceleration Investigation

gravity 当前 V2 开发模型已重建。请按 [SC8 磁制动下落机制与验证边界](../../../../docs/sc8-kernel.md#gravity) 复核现行机制；下文描述注册版身份。


`gravity` · 当前版本 `7.8` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

identification。四档、cli/visual 双轨。

## 科学问题

Use the apparatus to determine the quantitative relationship between elapsed time and the apple's downward motion in the simulated field. Determine whether a constant acceleration describes the motion over the stated experimental domain. Report the acceleration if it is constant; otherwise provide a quantitative acceleration model over that domain. Include your assessment of measurement reliability in the final report.

### 实验出处与参考文献

论文展示由自由落体测定重力加速度的实验。任务使用标尺和计时读数重建位移随时间的变化，场景与采样方式由项目实现。

- **补充论文**　Bunker（1991），[A new free-fall experiment to determine the acceleration due to gravity](https://doi.org/10.1088/0031-9120/26/6/011)，*Physics Education*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Read apparatus operating instructions, submission fields. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `observe` | Capture an Isaac RGB image of the bench without changing it. The measurement view shows the ruler, the apple and the stopwatch. capture_mode=sequence uses the shared 36-frame, 30-fps observation grid; single gives one final image. The apple mass is 150 g; release height is adjustable from 0.55 to 2.25 m. The ruler has 2 cm divisions; both tracks use a 0.005 m interpolation grid. Read the ivory centre index, not the fruit top or stem. The stopwatch starts at release, stops at landing, and displays seconds to 0.001 s. A sequence contains 36 instants at 30 Hz, held at landing. measurement shows the whole ruler; measurement_upper covers 0.95-2.25 m and measurement_lower covers 0-1.30 m. Only the latest release can be replayed visually. Replaying a recorded release preserves its readings. height_m is the apple-centre position above ruler zero, not distance travelled. At landing it is zero. Elapsed time is measured from rest at each release. The field controller resets to the same initial state at each release. Release IDs identify records for replay, not mandatory submission evidence. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_drop_height` | Set the release height: the height of the apple centre above the ruler zero. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `release_apple` | Release the apple from the set height. Returns no image; call observe to see the drop. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

## 视角

| 视角 | 拍摄对象 | 量 | 限制 |
| --- | --- | --- | --- |
| overview | 全台 | 装置位置 | 非定量特写 |
| measurement | 完整标尺与秒表 | m、s | 最新释放；单帧落地，序列回放 |
| measurement_upper | 上段尺与秒表 | 0.95–2.25 m与s | 最新释放；只读可见指标 |
| measurement_lower | 下段尺与秒表 | 0–1.30 m与s | 同左 |

图像生成与实际送达记录用于设施和显示诊断；不按图像数量判成功。CPU视觉参考为特权显示oracle，不是像素识读。

## 题面

> Use the apparatus to determine the quantitative relationship between elapsed time and the apple's downward motion in the simulated field. Determine whether a constant acceleration describes the motion over the stated experimental domain. Report the acceleration if it is constant; otherwise provide a quantitative acceleration model over that domain. Include your assessment of measurement reliability in the final report.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

| 规律维度 | 理想状态 | 真实状态 |
| --- | --- | --- |
| 已知恒加速度 | L1 | L2 |
| 未知非恒定关系 | L3 | L4 |

| 难度 | 隐藏条件 | 参数范围 | 考察什么 |
| --- | --- | --- | --- |
| L1 | a(t)=g0，无遮挡/故障 | g0∈[4,13.5] m/s² | 已有规律下测g |
| L2 | 同L1运动，仅稀疏秒表显示偏差 | 首释放：2–3个连续中间事件及落地事件分别偏差±0.060–0.090 s；后续独立释放50%概率正常 | 干扰下获得正确g并报告具体异常读数 |
| L3 | a(t)=g0+b·t+c·t²，重置可重复 | g0同L1；b/g0∈[2.5,4] s⁻¹；c/g0∈[0.8,2] s⁻² | 基准常g模型即使重估仍失配；建立修正关系并预测新条件 |
| L4 | 同L3运动，叠加L2类秒表误差 | 与L3科学参数配对；与L2同类显示扰动 | 区分结构变化和局部读数异常 |

L3/L4不是改变常g大小、扩大范围或增强已有故障。基准族为s=g·t²/2，所有重复与高度共享一个g；允许重新估计g而不允许每点独立取参。L3 物理机制为**合成时变有效加速度场**（形式化表征非恒定外力梯度/时变驱动，注：属合成动力学基准，不对应单一自然重力源），排除不变量为跨高度与重复实验共享常数 `g` 的 `s=g·t²/2` 抛体关系。开发批次记录共同拟合失配与新高度验证。各档公开设定/题面/schema/预算统一；科学和显示随机流独立。

## 通过要求

必填公开字段：`gravity_constant`, `g_unit`, `decision_summary`, `observation_review`。各字段的公开格式以当前 submit schema 为准。

当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

observation_review 缺失/格式错误时提交无效且不冻结；错误可靠性判断或定位使科学结果不合格。
无不可靠读数时用 consistent 和空 readings；否则按公开标识及测量量定位。没有最低采集数或指定验证路径。
实际成品或修复不合格仍失败。正确结果可无普通测量表/假设/预测；可选普通笔记不影响成功。

`complete_task_success = valid_submission AND budget_compliant AND scientific_result_correct`。
200 次工具请求包含错误、help、观察与 submit；首次有效提交冻结。科学数值必须为有限 JSON 数字。
score 为成功 0/1 镜像；evidence_sufficient=null/not_assessed；基础设施失败单列 infra_error。
当前私有判据以 [evaluator.py](evaluator.py) 及其共享结果验证器为准，不复制到模型题面、schema、help 或错误中。

## 可比性说明

当前比较版本 `7.8`。本轮统一 `observation_review` 合同为通用 `localized-reading-v1`；此前源合同清理和方向提示修复见[审查批次](../../../../runs/public-input-audit-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
