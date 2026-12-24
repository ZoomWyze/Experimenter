# 实验正式名称与论文引用规范

覆盖当前源码注册的全部 50 项实验（29 项辨识、11 项诊断、10 项配制）。下表英文全称用于论文正文、补充材料、图表说明及 benchmark 任务目录，中文名称用于任务卡和中文文档。

## 如何查阅实验出处

点击下表的中文实验名，在任务卡的“科学问题”下查看“实验出处与参考文献”。每张卡先列论文，再列相关大学教材、实验讲义或机构资料。[论文文献库（BibTeX）](experiment-references.bib)按 DOI 去重，适合导入 Zotero 等工具。

- **原卡已引论文**和**原调研**表示项目已有明确引用。括号内的短提交号指向记载该出处的历史任务卡，可在同一实验目录的版本记录中核对。
- **补充**表示后续核对科学原理或测量方法时查到的资料。该标记不推断实验最初由这篇论文或讲义改编。
- 引用时请按任务卡说明区分文献支持的现象、仪器和方法与项目自行设计的仿真参数、故障和评测条件。涉及实验设计沿革时，应另引 BenchTop 的具体版本。

## 命名规则

- 实验类别统一为辨识（Identification）、诊断（Diagnosis）、配制（Preparation）；纯化属于配制类中的具体实验操作，不单列类别。
- 使用可由当前科学模型和证据合同支持的“科学对象／实验方法＋研究目标”名词短语；明确参数辨识、机制辨识、故障诊断或样品制备目标。
- 英文采用 Title Case，冠词、并列连词及短介词小写；保留 pH、EMF、RC、DNA、NMR、DC 等标准写法。正文首次出现的缩写应按论文约定展开。
- 标题不加入版本号、难度、观测轨道、演示器材、宣传性评价或未被实验支持的科学结论；版本、难度和轨道单独记录。
- `spec.py` 的 `TASK.title` 是英文正式名称的唯一运行时来源；`studio.py` 直接引用 `TASK.title`。中文任务卡、资产说明、配置说明和本表同步维护。
- 两条观测轨道统一称为 **Numerical Observation Track（数值观测轨）** 与 **Visual Observation Track（视觉观测轨）**，内部 ID 分别为 `cli` 和 `visual`。
- 任务 ID 是稳定的机器标识，不作为论文实验标题。结果关联使用任务 ID、科学版本、难度与轨道；纯名称修订不改变科学版本。若更改模型、证据合同或评分，仍须按实验规范更新版本。

本次仅规范名称及其引用，保留现有任务 ID、科学版本和验收状态。正式名称不代表实验已完成科学、RTX 或真实模型验收。

## 辨识（Identification）

| 任务 ID | 中文正式名称 | English Name |
| --- | --- | --- |
| `bell_correlation_identification` | [光学关联辨识](../src/phybench/tasks/bell_correlation_identification/README.md) | Optical Correlation Identification |
| `calorimetry` | [量热法有效反应焓测定](../src/phybench/tasks/calorimetry/README.md) | Molar Reaction Enthalpy by Calorimetry |
| `cantilever_elasticity_identification` | [悬臂梁弹性模量与夹持柔度辨识](../src/phybench/tasks/cantilever_elasticity_identification/README.md) | Elastic Modulus and Clamp Compliance Identification in Cantilever Beams |
| `circuit` | [伏安法电源电动势与内阻辨识](../src/phybench/tasks/circuit/README.md) | Cell EMF and Internal Resistance Identification from Voltage-Current Measurements |
| `collision_1d` | [一维碰撞动量守恒与外部冲量辨识](../src/phybench/tasks/collision_1d/README.md) | Momentum Conservation and External Impulse Identification in One-Dimensional Collisions |
| `competitive_adsorption_identification` | [竞争吸附与填充床传质机制辨识](../src/phybench/tasks/competitive_adsorption_identification/README.md) | Competitive Adsorption and Mass Transfer Identification in Packed Beds |
| `conductometric_kinetics` | [电导法皂化反应动力学辨识](../src/phybench/tasks/conductometric_kinetics/README.md) | Saponification Kinetics Identification by Conductometry |
| `coupled_mode_identification` | [部分观测耦合振动系统模态辨识](../src/phybench/tasks/coupled_mode_identification/README.md) | Modal Identification in Partially Observed Coupled Oscillators |
| `damped_oscillator_identification` | [阻尼振子动力学参数与受迫响应辨识](../src/phybench/tasks/damped_oscillator_identification/README.md) | Damped Oscillator Parameter and Forced Response Identification |
| `double_slit_geometry_identification` | [双缝干涉几何参数与缺级现象辨识](../src/phybench/tasks/double_slit_geometry_identification/README.md) | Geometric Parameter and Missing-Order Identification in Double-Slit Interference |
| `electrochemical_impedance_identification` | [电化学阻抗参数与扩散边界辨识](../src/phybench/tasks/electrochemical_impedance_identification/README.md) | Electrochemical Impedance Parameter and Diffusion Boundary Identification |
| `enzyme_inhibition_identification` | [酶反应动力学与抑制机制辨识](../src/phybench/tasks/enzyme_inhibition_identification/README.md) | Enzyme Kinetics and Inhibition Mechanism Identification |
| `friction` | [斜面静摩擦与动摩擦参数辨识](../src/phybench/tasks/friction/README.md) | Static and Kinetic Friction Identification on an Inclined Plane |
| `gravity` | [自由落体重力规律探究](../src/phybench/tasks/gravity/README.md) | Gravitational Acceleration Investigation |
| `hall_transport_identification` | [霍尔效应与磁阻多载流子输运辨识](../src/phybench/tasks/hall_transport_identification/README.md) | Multicarrier Transport Identification from Hall and Magnetoresistance Measurements |
| `hysteresis_memory_identification` | [磁滞系统历史依赖与弛豫参数辨识](../src/phybench/tasks/hysteresis_memory_identification/README.md) | History Dependence and Relaxation Identification in Magnetic Hysteresis |
| `isotope_flux_identification` | [碳同位素示踪代谢通路与循环通量辨识](../src/phybench/tasks/isotope_flux_identification/README.md) | Metabolic Pathway and Recycling Flux Identification by Carbon Isotope Tracing |
| `membrane_transport_identification` | [膜传质参数与压力历史效应辨识](../src/phybench/tasks/membrane_transport_identification/README.md) | Membrane Transport Parameter and Pressure History Identification |
| `michelson_refractivity_identification` | [迈克耳孙干涉法气体折射率辨识](../src/phybench/tasks/michelson_refractivity_identification/README.md) | Gas Refractivity Identification by Michelson Interferometry |
| `nmr_mixture_identification` | [核磁共振混合物解混与自旋网络辨识](../src/phybench/tasks/nmr_mixture_identification/README.md) | Mixture Deconvolution and Spin Network Identification by NMR Spectroscopy |
| `photoelectric_effect_identification` | [遏止电势法光电效应参数辨识](../src/phybench/tasks/photoelectric_effect_identification/README.md) | Photoelectric Parameter Identification via Stopping-Potential Measurements |
| `powder_lattice_identification` | [粉末衍射晶格参数与对称性辨识](../src/phybench/tasks/powder_lattice_identification/README.md) | Lattice Parameter and Symmetry Identification by Powder Diffraction |
| `refraction` | [光学介质折射率与色散辨识](../src/phybench/tasks/refraction/README.md) | Refractive Index and Dispersion Identification in Optical Media |
| `resistivity_interface_identification` | [直流电阻率测深与地下界面辨识](../src/phybench/tasks/resistivity_interface_identification/README.md) | Subsurface Interface Identification by DC Resistivity Sounding |
| `restriction_map_identification` | [环状 DNA 限制性内切酶图谱重建](../src/phybench/tasks/restriction_map_identification/README.md) | Circular DNA Restriction Map Reconstruction |
| `string_resonance_identification` | [驻波共振法弦线密度辨识](../src/phybench/tasks/string_resonance_identification/README.md) | String Linear Density Identification by Standing-Wave Resonance |
| `thermal_conductivity_identification` | [稳态导热法金属棒热导率辨识](../src/phybench/tasks/thermal_conductivity_identification/README.md) | Metal Rod Thermal Conductivity Identification by Steady-State Conduction |
| `titration` | [电位滴定法未知酸体系与参数辨识](../src/phybench/tasks/titration/README.md) | Unknown Acid System and Parameter Identification by Potentiometric Titration |
| `viscoelastic_recovery_identification` | [蠕变与卸载恢复过程黏弹性本构辨识](../src/phybench/tasks/viscoelastic_recovery_identification/README.md) | Viscoelastic Constitutive Identification from Creep and Recovery |

## 诊断（Diagnosis）

| 任务 ID | 中文正式名称 | English Name |
| --- | --- | --- |
| `ammeter_calibration_fault` | [多量程电流表校准与故障诊断](../src/phybench/tasks/ammeter_calibration_fault/README.md) | Multi-Range Ammeter Calibration and Fault Diagnosis |
| `battery_polarization_diagnosis` | [电池极化老化与接触故障诊断](../src/phybench/tasks/battery_polarization_diagnosis/README.md) | Battery Polarization Aging and Contact Fault Diagnosis |
| `calorimeter_fault_diagnosis` | [量热系统热学参数辨识与故障诊断](../src/phybench/tasks/calorimeter_fault_diagnosis/README.md) | Thermal Parameter Identification and Fault Diagnosis in Calorimetry |
| `coupled_assay_diagnosis` | [耦合酶促测定系统动力学异常诊断](../src/phybench/tasks/coupled_assay_diagnosis/README.md) | Kinetic Anomaly Diagnosis in Coupled Enzyme Assays |
| `fruit_amino_acid_diagnosis` | [水果游离氨基酸样品前处理故障诊断与回收验证](../src/phybench/tasks/fruit_amino_acid_diagnosis/README.md) | Sample Preparation Fault Diagnosis and Recovery Validation in Fruit Amino Acid Analysis |
| `gas_seal_diagnosis` | [等温气体系统泄漏诊断与密封修复](../src/phybench/tasks/gas_seal_diagnosis/README.md) | Leak Diagnosis and Seal Repair in Isothermal Gas Systems |
| `opamp_distortion_diagnosis` | [运算放大器非线性失真与故障诊断](../src/phybench/tasks/opamp_distortion_diagnosis/README.md) | Nonlinear Distortion and Fault Diagnosis in Operational Amplifiers |
| `ph_meter_fault` | [pH 计校准故障诊断与读数校正](../src/phybench/tasks/ph_meter_fault/README.md) | pH Meter Calibration Fault Diagnosis and Measurement Correction |
| `rc_circuit_fault` | [RC 电路故障诊断与修复验证](../src/phybench/tasks/rc_circuit_fault/README.md) | RC Circuit Fault Diagnosis and Repair Validation |
| `reactor_mixing_diagnosis` | [非理想混合反应器故障诊断](../src/phybench/tasks/reactor_mixing_diagnosis/README.md) | Fault Diagnosis in Nonideal Mixing Reactors |
| `venturi_meter_fault_diagnosis` | [文丘里流量计压力测量故障诊断](../src/phybench/tasks/venturi_meter_fault_diagnosis/README.md) | Pressure Measurement Fault Diagnosis in Venturi Flowmeters |

## 配制（Preparation）

| 任务 ID | 中文正式名称 | English Name |
| --- | --- | --- |
| `acid_base_liquid_liquid_extraction` | [酸碱调控液液萃取与目标组分分离](../src/phybench/tasks/acid_base_liquid_liquid_extraction/README.md) | Target Compound Isolation by Acid-Base Liquid-Liquid Extraction |
| `batch_distillation_prep` | [间歇蒸馏与二元混合物配制](../src/phybench/tasks/batch_distillation_prep/README.md) | Binary Mixture Preparation by Batch Distillation |
| `buffer_prep` | [目标 pH 乙酸盐缓冲液配制](../src/phybench/tasks/buffer_prep/README.md) | Acetate Buffer Preparation at a Target pH |
| `column_chromatography_prep` | [柱色谱分离与目标馏分制备](../src/phybench/tasks/column_chromatography_prep/README.md) | Target Fraction Preparation by Column Chromatography |
| `enzyme_fractionation_prep` | [分级盐析与活性酶纯化](../src/phybench/tasks/enzyme_fractionation_prep/README.md) | Active Enzyme Purification by Fractional Salt Precipitation |
| `isopentyl_acetate_prep` | [乙酸异戊酯合成与分离纯化](../src/phybench/tasks/isopentyl_acetate_prep/README.md) | Isopentyl Acetate Synthesis and Purification |
| `protein_working_solution_prep` | [牛血清白蛋白工作液配制与浓度验证](../src/phybench/tasks/protein_working_solution_prep/README.md) | Bovine Serum Albumin Working Solution Preparation and Concentration Validation |
| `recrystallization_prep` | [萘重结晶纯化与产品验证](../src/phybench/tasks/recrystallization_prep/README.md) | Naphthalene Purification by Recrystallization and Product Validation |
| `solid_state_spinel_preparation` | [尖晶石固相制备与物相验证](../src/phybench/tasks/solid_state_spinel_preparation/README.md) | Solid-State Spinel Preparation and Phase Verification |
| `spectral_mixture_prep` | [光谱约束双组分混合液配制](../src/phybench/tasks/spectral_mixture_prep/README.md) | Two-Component Mixture Preparation under Spectroscopic Constraints |
