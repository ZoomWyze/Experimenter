# Isaac Sim WebRTC deployment

Temporary restriction: do not use physical GPUs 0–7 on `117.50.205.170` or upload or synchronize project files, release snapshots, or evaluation artifacts to that server until the user explicitly lifts the restriction. The instructions below apply after it is lifted.

The service renders Agent Studio scenes using Isaac Sim 6.0.1. Read AGENTS.md and docs/deployment.md before starting it. make studio can start it automatically.

start.sh loads host-local .env defaults. ISAACSIM_VISIBLE_GPUS must be a GPU UUID or blank. Blank first considers physical GPUs 4–7 with sufficient memory, zero utilization and no compute/graphics PIDs in pmon; among those it chooses the largest free memory. If none qualify, it chooses the largest available shared capacity. If pmon cannot classify processes, all candidates are treated as shared. An explicit UUID preserves the requested binding even when another GPU is idle. Existing services remain running. PHYBENCH_GPU_MIN_FREE_MB is the workload admission floor (default8192MiB), not a reservation or proof of future availability.

Only the selected UUID is exposed with Docker device and NVIDIA_VISIBLE_DEVICES; container-local renderer index is0. Physical0–3 remain reserved. CPU viewers use NVIDIA_VISIBLE_DEVICES=void. Never expose all GPUs.

Use unique container names/ports for a new instance: start.sh replaces only the configured Isaac/viewer names. Preserve worker1/2 on physical4/5 when recreating them, by configuring their existing UUIDs. Do not restart other services to make capacity.

The runtime discovers task isaac_scene.py modules. assets/src/deploy are mounted read-only; runs holds outputs. Ready health requires the runtime READY marker. Startup may take several minutes.
