# solid_state_spinel_preparation — 资产与重建

当前实验版本1.8；本版仅更正公开交付和验收合同，科学模型、场景/资产/显示保持1.7原样。任务自有assets.py/isaac_scene.py只呈现场景，不持有科学真值。依赖labkit、pxr USD、NumPy和Pillow；局部台面原点(0,0,0.47)m，尺寸以m计。

## 源、显示和视角

所有仪表仅使用scene_state中的量化readings、事件标识与公开操作条件；不能从隐藏参数补画理想值。五视角为overview、apparatus、instruments、meter、plot。几何与布线保留，科学显示与读数扰动已更新。

## 本次几何整改

研钵有真实开口及8 mm内底，研杵落在内底；XRD样品盘下缘与抽屉上表面接触；炉门把手有连接支座，前驱体瓶有公开标签。气体吸附仪底面落台，顶部样品接口与机身连接，标签由实体支座承托。

## 当前验收边界

运行时使用当前assets.py构建；layouts为审阅导出，旧导出未重建前不能称本版资产已验收。1.5实际RC7截图、人工与模型成绩保留原身份。当前 CPU/oracle、USD重建、RTX、人工及真实模型各层状态见runs/spinel-audit-20261207/inventory.md；无当前证据的层保持pending。实际Isaac版本按本批记录，不把RC标成正式6.0.1。

## 重建入口

在匹配的Isaac runtime中使用tools/tasks/scene_check.py plan/drive生成同快照原图；如需审阅布局，执行本任务布局导出。源码与必要资产只读挂载，输出写本轮runs独立目录。原版本资产与证据不覆盖。
