# battery_polarization_diagnosis — 资产与重建

当前实验版本1.8；本版仅补齐私有验收覆盖，场景源码和资产与1.7相同。任务自有assets.py/isaac_scene.py只呈现场景，不持有科学真值。依赖labkit、pxr USD、NumPy和Pillow；局部台面原点(0,0,0.47)m，尺寸以m计。

## 源、显示和视角

所有仪表仅使用scene_state中的量化readings、事件标识与公开操作条件；不能从隐藏参数补画理想值。五视角为overview、apparatus、instruments、meter、plot。几何与布线保留；仪表公开显示预负载、静置及测试段命令，曲线横轴明确为测试段时间。

## 本次几何整改

水平电芯由双环座承托，正负接触片接到实体支撑端子；导线半径2 mm，长松弛段中心在局部z=0.042 m、绝缘外缘接触台面z=0.040 m，负载侧短上升段由固定夹支撑。电芯和连接模块更换均交换装配/备件位置，电芯备件下缘接触托盘。路线与端子由wiring.py统一定义，USD保留centerline/terminal/supportZ属性供独立接触审查。

## 当前验收边界

运行时使用当前assets.py构建；layouts为审阅导出。1.5、1.6、1.7截图和模型成绩保持原身份。1.8与1.7的显示输入和场景逐项摘要相同，但不将旧图重标为新快照采集；当前逐层证据见runs/pilot3-coverage-20261207/inventory.md。实际Isaac版本按本批记录，不把RC标成正式6.0.1。

## 重建入口

在匹配的Isaac runtime中使用tools/tasks/scene_check.py plan/drive生成同快照原图；如需审阅布局，执行本任务布局导出。源码与必要资产只读挂载，输出写本轮runs独立目录。原版本资产与证据不覆盖。
