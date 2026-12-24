# 资产来源

本实验资产由项目自有程序几何生成，无外部模型、外部贴图或第三方器材网格。源入口为 src/phybench/tasks/string_resonance_identification/assets.py；仪器字形使用 labkit 公共字体工具。弦实验的相位图源为同目录 textures.py。

source 保存来源说明；generated 保存程序生成的仪器贴图及摘要；layouts 保存组合 USD。动态几何和显示只能由 lab.scene_state() 驱动；不得把隐藏真值写进标签。
