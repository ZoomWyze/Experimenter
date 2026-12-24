"""Experiments under construction (scaffolded but not yet passing the shared tests).

Add a new task here right after `make new-task`; remove it once test_task_conformance and
test_level_blind pass for it.  The shared tests skip the tasks listed here.
"""

# Registration is not acceptance: tasks below still need their admission gates.
# RTX/release evidence is tracked separately in dated development reports.
IN_PROGRESS: set[str] = set()

# 2026-12-03: three frontier tasks passed selected conformance/level-blind,
# 480 reference cells, 90 additional quantum variants and the ECE view repair.
# runs/new-experiment-frontier-integration-20261203 records the separate
# pending RTX, human review, real-agent and candidate-isolation admission.

# 2026-11-12: isopentyl_acetate_prep passed targeted shared conformance and
# level-blind tests (29 targeted tests total); real-model/RTX admission is separate.

# 2026-11-10: 24 tasks admitted after shared contract and level-blind checks.
# 2026-11-12: six continuation tasks admitted to default shared checks.
# Target tests passed; unrelated incomplete registration and full-suite gaps remain.
# Evidence and independent acceptance gaps: docs/development-status.md.

# 2026-12-02: three research pilots passed targeted conformance/level-blind;
# asset/RTX/human/model admission and solid-state difficulty remain separate.
