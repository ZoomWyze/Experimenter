# Scientific validation framework

This package is for developer-side validation of the scientific environment. It does not define model-visible task requirements, result tolerances, or required agent procedures.

Adapters provide the physical response, admissible shared parameters, measurement uncertainty, baseline family, and held-out operating conditions. The shared utilities provide joint parameter fitting, a scaled local Jacobian/SVD diagnostic, first-order covariance propagation, and comparable residual summaries. No universal identifiability threshold or task acceptance formula is imposed.

`run_pilots.py` produces private reports for three current formal tasks. The reports include source hashes, registered task versions, L3 and L4 rows, baseline-family refits, parameter recovery, uncertainty diagnostics, held-out checks, and reference-evaluator outcomes. They are development evidence and do not certify RTX delivery, human readability, or real-agent performance. Keep generated reports in versioned `runs/` archives. Regenerate them when the task's scientific model, instrument, evaluator, or source identity changes.

## Methodological references

- Raue, A. et al. “Structural and practical identifiability analysis of partially observed dynamical models by exploiting the profile likelihood.” *Bioinformatics* 25(15), 1923–1929 (2009). [doi:10.1093/bioinformatics/btp358](https://doi.org/10.1093/bioinformatics/btp358). Profile likelihood is a useful follow-up when local rank or a covariance approximation is inconclusive.
- Gutenkunst, R. N. et al. “Universally Sloppy Parameter Sensitivities in Systems Biology Models.” *PLoS Computational Biology* 3(10), e189 (2007). [doi:10.1371/journal.pcbi.0030189](https://doi.org/10.1371/journal.pcbi.0030189). Singular values depend on parameterization and scale, so the report records scaling and avoids interpreting local rank as global uniqueness.
- Joint Committee for Guides in Metrology. *Evaluation of measurement data — Guide to the expression of uncertainty in measurement*, JCGM 100:2008. [BIPM publications](https://www.bipm.org/en/committees/jc/jcgm/publications). The first-order `J U J^T` calculation is reported as a local approximation and must be supplemented when nonlinearity or model discrepancy is material.

The references guide method choice. Task adapters remain responsible for domain-specific physics and the limits of each certificate.
