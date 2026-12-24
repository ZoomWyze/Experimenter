# 程序化源与来源说明

几何入口：`src/phybench/tasks/conductometric_kinetics/assets.py`；实时状态入口为同包 `isaac_scene.py`。

复用滴定实验的家具、玻璃器皿与 labkit；新增恒温装置、双电极池、认证标准标签和电导/温度/体积显示。单位为米、Z 向上，运行时直接构建此程序化源。

从仓库根目录执行（Python 至少 3.10，安装 OpenUSD、NumPy、Pillow）：

```bash
PYTHONPATH=src:. python tools/assets/export_preparation_diagnosis.py conductometric_kinetics
```

该专用导出器会重建便携审阅层、复制所需贴图并生成 SHA-256 清单，可能改变当前布局的组合方式；重建前保留原清单并检查差异。宿主输出属于结构草稿，不是标准贴图或视觉验收。正式生成要求 Isaac Sim 6.0.1；历史 Isaac 5.0、RC 或 CPU 产物保留其实际来源，不能改写来源冒充重新生成。完整清单与逐视角验证步骤见[资产说明](../README.md)。
