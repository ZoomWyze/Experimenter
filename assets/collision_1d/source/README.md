# 碰撞装置的语义源层

本目录保留可审查的 USD 语义源：小车标识、光电门标识、光束间距、接触标记与砝码架元数据显式存储，无需外部 DCC 工程即可核对历史装置。当前运行时几何由 `src/phybench/tasks/collision_1d/isaac_scene.py` 构建，标定显示由同包 `instrument_panel.py`、`visual.py` 管理；历史 USD 不替代当前程序化源。
