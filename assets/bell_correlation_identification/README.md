# bell_correlation_identification — 资产与重建

当前实验版本1.7。任务自有assets.py/isaac_scene.py只呈现场景，不持有科学真值。依赖labkit、pxr USD、NumPy和Pillow；局部台面原点(0,0,0.47)m，尺寸以m计。

## 源、显示和视角

所有仪表仅使用scene_state中的量化readings、事件标识与公开操作条件；不能从隐藏参数补画理想值。五视角为overview、apparatus、instruments、meter、plot。Alice侧相位延迟器位于Alice镜与分析器之间，新增补偿器位于Bob镜与分析器之间，两者均有实体支撑；仪表显示phase_deg与retardance_deg命令，数值只来自公开操作状态。

## 本次几何整改

源/镜/分析器/探测器的轴高为局部z=0.220 m；脚座连接探测器与光学板，低位光学支撑轨由源/反射镜/分析器/探测器结构支撑。保持原计数真值与分析器动作，不通过USD另算概率。

## 当前验收边界

运行时使用当前assets.py构建；layouts为审阅导出，旧导出未重建前不能称本版资产已验收。1.5实际RC7截图、人工与模型成绩保留原身份。1.7 CPU/oracle、USD重建、RTX、人工及真实模型各层状态见runs/pilot3-coverage-20261207/inventory.md；无当前证据的层保持pending。实际Isaac版本按本批记录，不把RC标成正式6.0.1。

## 重建入口

在匹配的Isaac runtime中使用tools/tasks/scene_check.py plan/drive生成同快照原图；如需审阅布局，执行本任务布局导出。源码与必要资产只读挂载，输出写本轮runs独立目录。原版本资产与证据不覆盖。
