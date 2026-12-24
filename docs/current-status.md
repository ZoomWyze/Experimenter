# 当前源码状态

由 `tools/repository/update_current_status.py` 从 V2 自有身份快照生成；请勿手工维护任务身份。
修改任务后运行该脚本，交接/提交前使用 `--check`。本页只保留当前状态，不转抄历史通过率。

当前正式评测清单 **50 项**：辨识 29、诊断 11、配制 10。
所有任务均实现 L1–L4、cli/visual 双轨；必交 observation_review；验收精度全部私有。
清单与任务身份快照位于 V2 自有数据目录。开发主入口为 [V2 共享实验室](../src/phybench_v2/labs/__init__.py) `2.1.0-p0.dev3`。当前 50 项均由 V2 原生任务模型承载，全部 50 项（含 [SC8 的 8 项](sc8-kernel.md)）已于 2026-12-24 经项目负责人 G01 人工审核通过。
V2 实验须同时记录注册版本、内核版本和实际求解器。开发规则见[实验规范](experiment-spec.md)。

当前身份已经因公开输入合同变更而升级。CPU、显示 oracle、RTX、人工读图、真实 agent、Linux 隔离和发布各层证据必须匹配当前版本及源码；本清单不声明这些层已经通过。

| 任务 / 唯一任务卡 | 类型 | 注册版本 | 档位 | 轨道 | V2 默认求解器 |
| --- | --- | --- | --- | --- | --- |
| [acid_base_liquid_liquid_extraction](v2_tasks/acid_base_liquid_liquid_extraction.md) | preparation | 5.9 | L1/L2/L3/L4 | cli/visual | [AcidBaseExtractionV2Lab](../src/phybench_v2/tasks/acid_base_liquid_liquid_extraction.py) |
| [ammeter_calibration_fault](v2_tasks/ammeter_calibration_fault.md) | diagnosis | 5.8 | L1/L2/L3/L4 | cli/visual | [Ammeter](../src/phybench_v2/tasks/rebuilt.py) |
| [batch_distillation_prep](v2_tasks/batch_distillation_prep.md) | preparation | 5.8 | L1/L2/L3/L4 | cli/visual | [BatchDistillationV2Lab](../src/phybench_v2/tasks/batch_distillation_prep.py) |
| [battery_polarization_diagnosis](v2_tasks/battery_polarization_diagnosis.md) | diagnosis | 1.12 | L1/L2/L3/L4 | cli/visual | [BatteryPolarizationV2Lab](../src/phybench_v2/tasks/battery_polarization_diagnosis.py) |
| [bell_correlation_identification](v2_tasks/bell_correlation_identification.md) | identification | 1.11 | L1/L2/L3/L4 | cli/visual | [BellCorrelationV2Lab](../src/phybench_v2/tasks/bell_correlation_identification.py) |
| [buffer_prep](v2_tasks/buffer_prep.md) | preparation | 7.10 | L1/L2/L3/L4 | cli/visual | [BufferPrepV2Lab](../src/phybench_v2/tasks/buffer_prep.py) |
| [calorimeter_fault_diagnosis](v2_tasks/calorimeter_fault_diagnosis.md) | diagnosis | 5.9 | L1/L2/L3/L4 | cli/visual | [CalorimeterFaultV2Lab](../src/phybench_v2/tasks/calorimeter_fault_diagnosis.py) |
| [calorimetry](v2_tasks/calorimetry.md) | identification | 5.6 | L1/L2/L3/L4 | cli/visual | [CalorimetryV2Lab](../src/phybench_v2/tasks/calorimetry.py) |
| [cantilever_elasticity_identification](v2_tasks/cantilever_elasticity_identification.md) | identification | 4.7 | L1/L2/L3/L4 | cli/visual | [CantileverElasticityV2Lab](../src/phybench_v2/tasks/cantilever_elasticity_identification.py) |
| [circuit](v2_tasks/circuit.md) | identification | 5.8 | L1/L2/L3/L4 | cli/visual | [CircuitV2Lab](../src/phybench_v2/tasks/circuit.py) |
| [collision_1d](v2_tasks/collision_1d.md) | identification | 4.8 | L1/L2/L3/L4 | cli/visual | [Collision](../src/phybench_v2/tasks/rebuilt.py) |
| [column_chromatography_prep](v2_tasks/column_chromatography_prep.md) | preparation | 4.9 | L1/L2/L3/L4 | cli/visual | [Column](../src/phybench_v2/tasks/rebuilt_products.py) |
| [competitive_adsorption_identification](v2_tasks/competitive_adsorption_identification.md) | identification | 5.9 | L1/L2/L3/L4 | cli/visual | [CompetitiveAdsorptionV2Lab](../src/phybench_v2/tasks/competitive_adsorption_identification.py) |
| [conductometric_kinetics](v2_tasks/conductometric_kinetics.md) | identification | 5.10 | L1/L2/L3/L4 | cli/visual | [ConductometricKineticsV2Lab](../src/phybench_v2/tasks/conductometric_kinetics.py) |
| [coupled_assay_diagnosis](v2_tasks/coupled_assay_diagnosis.md) | diagnosis | 5.10 | L1/L2/L3/L4 | cli/visual | [CoupledAssayV2Lab](../src/phybench_v2/tasks/coupled_assay_diagnosis.py) |
| [coupled_mode_identification](v2_tasks/coupled_mode_identification.md) | identification | 5.9 | L1/L2/L3/L4 | cli/visual | [CoupledModeV2Lab](../src/phybench_v2/tasks/coupled_mode_identification.py) |
| [damped_oscillator_identification](v2_tasks/damped_oscillator_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [DampedOscillatorV2Lab](../src/phybench_v2/tasks/damped_oscillator_identification.py) |
| [double_slit_geometry_identification](v2_tasks/double_slit_geometry_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [DoubleSlitGeometryV2Lab](../src/phybench_v2/tasks/double_slit_geometry_identification.py) |
| [electrochemical_impedance_identification](v2_tasks/electrochemical_impedance_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [ElectrochemicalImpedanceV2Lab](../src/phybench_v2/tasks/electrochemical_impedance_identification.py) |
| [enzyme_fractionation_prep](v2_tasks/enzyme_fractionation_prep.md) | preparation | 5.9 | L1/L2/L3/L4 | cli/visual | [EnzymeFractionationV2Lab](../src/phybench_v2/tasks/enzyme_fractionation_prep.py) |
| [enzyme_inhibition_identification](v2_tasks/enzyme_inhibition_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [EnzymeInhibitionV2Lab](../src/phybench_v2/tasks/enzyme_inhibition_identification.py) |
| [friction](v2_tasks/friction.md) | identification | 4.7 | L1/L2/L3/L4 | cli/visual | [FrictionV2Lab](../src/phybench_v2/tasks/friction.py) |
| [fruit_amino_acid_diagnosis](v2_tasks/fruit_amino_acid_diagnosis.md) | diagnosis | 5.8 | L1/L2/L3/L4 | cli/visual | [FruitAminoAcidV2Lab](../src/phybench_v2/tasks/fruit_amino_acid_diagnosis.py) |
| [gas_seal_diagnosis](v2_tasks/gas_seal_diagnosis.md) | diagnosis | 5.9 | L1/L2/L3/L4 | cli/visual | [GasSealDiagnosisV2Lab](../src/phybench_v2/tasks/gas_seal_diagnosis.py) |
| [gravity](v2_tasks/gravity.md) | identification | 7.8 | L1/L2/L3/L4 | cli/visual | [Gravity](../src/phybench_v2/tasks/rebuilt.py) |
| [hall_transport_identification](v2_tasks/hall_transport_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [HallTransportV2Lab](../src/phybench_v2/tasks/hall_transport_identification.py) |
| [hysteresis_memory_identification](v2_tasks/hysteresis_memory_identification.md) | identification | 5.8 | L1/L2/L3/L4 | cli/visual | [HysteresisV2Lab](../src/phybench_v2/tasks/hysteresis_memory_identification.py) |
| [isopentyl_acetate_prep](v2_tasks/isopentyl_acetate_prep.md) | preparation | 5.8 | L1/L2/L3/L4 | cli/visual | [IsopentylAcetateV2Lab](../src/phybench_v2/tasks/isopentyl_acetate_prep.py) |
| [isotope_flux_identification](v2_tasks/isotope_flux_identification.md) | identification | 5.9 | L1/L2/L3/L4 | cli/visual | [IsotopeFluxV2Lab](../src/phybench_v2/tasks/isotope_flux_identification.py) |
| [membrane_transport_identification](v2_tasks/membrane_transport_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [MembraneTransportV2Lab](../src/phybench_v2/tasks/membrane_transport_identification.py) |
| [michelson_refractivity_identification](v2_tasks/michelson_refractivity_identification.md) | identification | 5.6 | L1/L2/L3/L4 | cli/visual | [Michelson](../src/phybench_v2/tasks/rebuilt.py) |
| [nmr_mixture_identification](v2_tasks/nmr_mixture_identification.md) | identification | 5.10 | L1/L2/L3/L4 | cli/visual | [NmrMixtureV2Lab](../src/phybench_v2/tasks/nmr_mixture_identification.py) |
| [opamp_distortion_diagnosis](v2_tasks/opamp_distortion_diagnosis.md) | diagnosis | 6.6 | L1/L2/L3/L4 | cli/visual | [OpampDistortionV2Lab](../src/phybench_v2/tasks/opamp_distortion_diagnosis.py) |
| [ph_meter_fault](v2_tasks/ph_meter_fault.md) | diagnosis | 7.8 | L1/L2/L3/L4 | cli/visual | [Electrode](../src/phybench_v2/tasks/rebuilt.py) |
| [photoelectric_effect_identification](v2_tasks/photoelectric_effect_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [PhotoelectricEffectV2Lab](../src/phybench_v2/tasks/photoelectric_effect_identification.py) |
| [powder_lattice_identification](v2_tasks/powder_lattice_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [PowderLatticeV2Lab](../src/phybench_v2/tasks/powder_lattice_identification.py) |
| [protein_working_solution_prep](v2_tasks/protein_working_solution_prep.md) | preparation | 5.7 | L1/L2/L3/L4 | cli/visual | [ProteinWorkingSolutionV2Lab](../src/phybench_v2/tasks/protein_working_solution_prep.py) |
| [rc_circuit_fault](v2_tasks/rc_circuit_fault.md) | diagnosis | 7.9 | L1/L2/L3/L4 | cli/visual | [RCDiagnosisV2Lab](../src/phybench_v2/tasks/rc_diagnosis_v2.py) |
| [reactor_mixing_diagnosis](v2_tasks/reactor_mixing_diagnosis.md) | diagnosis | 5.9 | L1/L2/L3/L4 | cli/visual | [ReactorMixingV2Lab](../src/phybench_v2/tasks/reactor_mixing_diagnosis.py) |
| [recrystallization_prep](v2_tasks/recrystallization_prep.md) | preparation | 5.7 | L1/L2/L3/L4 | cli/visual | [RecrystallizationV2Lab](../src/phybench_v2/tasks/recrystallization_prep.py) |
| [refraction](v2_tasks/refraction.md) | identification | 7.7 | L1/L2/L3/L4 | cli/visual | [RefractionV2Lab](../src/phybench_v2/tasks/refraction.py) |
| [resistivity_interface_identification](v2_tasks/resistivity_interface_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [ResistivityInterfaceV2Lab](../src/phybench_v2/tasks/resistivity_interface_identification.py) |
| [restriction_map_identification](v2_tasks/restriction_map_identification.md) | identification | 4.8 | L1/L2/L3/L4 | cli/visual | [RestrictionMapV2Lab](../src/phybench_v2/tasks/restriction_map_identification.py) |
| [solid_state_spinel_preparation](v2_tasks/solid_state_spinel_preparation.md) | preparation | 1.12 | L1/L2/L3/L4 | cli/visual | [SolidStateSpinelV2Lab](../src/phybench_v2/tasks/solid_state_spinel_preparation.py) |
| [spectral_mixture_prep](v2_tasks/spectral_mixture_prep.md) | preparation | 7.8 | L1/L2/L3/L4 | cli/visual | [Spectral](../src/phybench_v2/tasks/rebuilt_products.py) |
| [string_resonance_identification](v2_tasks/string_resonance_identification.md) | identification | 5.10 | L1/L2/L3/L4 | cli/visual | [StringResonanceV2Lab](../src/phybench_v2/tasks/string_resonance_identification.py) |
| [thermal_conductivity_identification](v2_tasks/thermal_conductivity_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [ThermalConductivityV2Lab](../src/phybench_v2/tasks/thermal_conductivity_identification.py) |
| [titration](v2_tasks/titration.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [TitrationV2Lab](../src/phybench_v2/tasks/titration.py) |
| [venturi_meter_fault_diagnosis](v2_tasks/venturi_meter_fault_diagnosis.md) | diagnosis | 5.8 | L1/L2/L3/L4 | cli/visual | [Venturi](../src/phybench_v2/tasks/rebuilt.py) |
| [viscoelastic_recovery_identification](v2_tasks/viscoelastic_recovery_identification.md) | identification | 5.7 | L1/L2/L3/L4 | cli/visual | [ViscoelasticRecoveryV2Lab](../src/phybench_v2/tasks/viscoelastic_recovery_identification.py) |
