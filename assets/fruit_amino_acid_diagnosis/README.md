# Sample Preparation Fault Diagnosis and Recovery Validation in Fruit Amino Acid Analysis：当前资产

当前科学合同4.1；[唯一当前任务卡](../../src/phybench/tasks/fruit_amino_acid_diagnosis/README.md)。

## 当前资产与来源

萃取分数门0.01、保留分数门0.015；3..7项响应分母；实际native库存/无加标产品仍独立验收。

运行时仍由任务isaac_scene/create_scene和程序化bench构建；canonical审阅入口为layouts/fruit_amino_acid_diagnosis_scene_layout.usda。当前便携导出位于generated/diagnosis-4.0-d0cacf1ddec9/，包含bench.usdc、内容摘要PNG和真实文件manifest。旧generated目录及本批before中的原布局均保留，不修改旧清单冒充新验收。

## 精度与事件

PrecisionFace仅消费已量化/受扰事件；当前数值轨不读取未受扰真值。pH额外标准液、酶促早期采样、运放相位/服务节点及电流表数字读回都与真实操作/状态连接。静态USD为空装置，不携带隐藏档位/真值答案；动态事件贴图QA保存在runs批次，不打包给agent。

## 重建与验证

仓库根目录使用Python3.12、NumPy、Pillow12、OpenUSD26.8；真实渲染仍使用Isaac Sim6.0.1。新的内容身份目录禁止覆盖，重建工具会写新目录和canonical引用。

```powershell
.runtime/audit-remediation312/python.exe tools/assets/diagnosis_remediation_assets.py export --tasks fruit_amino_acid_diagnosis --output runs/<new-batch>/asset-rebuild
.runtime/audit-remediation312/python.exe tools/assets/diagnosis_remediation_assets.py audit --tasks fruit_amino_acid_diagnosis --seed 71 --output runs/<new-batch>/display-audit
```

命令需在源码未改变的固定副本执行；已有同源码生成目录不覆盖。第一条是真实CPU/USD重建，第二条运行L4参考操作并检查当前纹理排版与事件。它们不是RTX截图或人工盲读，主机字体也不自动继承Isaac容器像素身份。OmniGlass.mdl属于Isaac运行时材料依赖，当前CPU无法替代其运行时解析。

当前导出矩阵、L4场景、纹理页及未验层见[本批报告](../../runs/experiment-audit-20261124-diagnosis-remediation/report.md)。物理GPU4–7占用时不占用0–3，也不修改共享服务；当前RTX/盲读/真实agent/发布单列未验。

当前科学任务版本4.1仅修改函数提交/验收与必要参考解；几何、视角和动态读数通道沿用上轮4.0/6.0资产。上轮导出/纹理证据不重标为本轮RTX或新重建。[本轮科学复核](../../runs/experiment-audit-20261124-diagnosis-deep-five/report.md)。
