# 可编辑程序化源与接线说明

几何入口：`src/phybench/tasks/ammeter_calibration_fault/assets.py`；实时状态由同包 `isaac_scene.py` 同步。复用仓库内实验室几何、材质和贴图，没有新增外部模型。重建命令从仓库根目录执行：

```bash
PYTHONPATH=src:. python tools/assets/export_preparation_diagnosis.py ammeter_calibration_fault
```

生成布局供 USD 查看器审阅。宿主生成贴图不等于指定 Isaac 环境的字形与 RTX 验收；发布前在 Isaac Sim 6.0.1 中重建并记录运行环境。

接线由任务本地 `wiring.py` 按米制路径点、有界二次圆角和 1.7 mm 绝缘层半径构建。电源、参考电表、标准电阻与分流器均有接线柱；导线采用连续切向曲线落至台面，交叉处以短支撑弯曲表示。这是静态几何，不模拟电缆动力学。几何测试检查台面支撑，以及共用接点之外的成对绝缘间隙。
