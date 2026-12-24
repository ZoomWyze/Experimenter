#!/usr/bin/env bash
# Select one physical GPU from the user's shared-server allocation. No services are mutated.
phybench_select_gpu() {
  local requested="${1:-}" minimum="${PHYBENCH_GPU_MIN_FREE_MB:-8192}"
  local allowed_spec="${PHYBENCH_ALLOWED_GPU_INDICES:-4-7}"
  local inventory index uuid free utilization selected="" best=-1 best_idle=-1
  local processes processes_known=0 gpu pid rest idle
  local -A has_process=() allowed_map=()
  local token start end i
  if [[ ! "$minimum" =~ ^[0-9]+$ ]]; then
    echo 'PHYBENCH_GPU_MIN_FREE_MB must be an integer number of MiB.' >&2
    return 2
  fi
  if [[ ! "$allowed_spec" =~ ^[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*$ ]]; then
    echo "PHYBENCH_ALLOWED_GPU_INDICES must be indices or ranges like '4-7' or '0-3,6'; got '$allowed_spec'." >&2
    return 2
  fi
  IFS=',' read -ra _tokens <<< "$allowed_spec"
  for token in "${_tokens[@]}"; do
    if [[ "$token" == *-* ]]; then
      start="${token%-*}"; end="${token#*-}"
      if (( start > end )); then
        echo "Invalid GPU range in PHYBENCH_ALLOWED_GPU_INDICES: '$token'." >&2
        return 2
      fi
      for (( i = start; i <= end; i++ )); do
        allowed_map[$i]=1
      done
    else
      allowed_map[$token]=1
    fi
  done
  if [[ -n "$requested" && ! "$requested" =~ ^GPU-[A-Za-z0-9-]+$ ]]; then
    echo "Configure a GPU UUID, not an index or all; only physical GPUs ${allowed_spec} are allowed." >&2
    return 2
  fi
  if ! inventory="$(nvidia-smi --query-gpu=index,uuid,memory.free,utilization.gpu --format=csv,noheader,nounits)"; then
    echo 'Cannot inspect GPU occupancy; no container was started.' >&2
    return 2
  fi
  echo 'GPU occupancy before selection (index, UUID, free MiB, utilization %):' >&2
  echo "$inventory" >&2
  # pmon reports both compute and graphics PIDs, including processes at 0% SM.
  if processes="$(nvidia-smi pmon -c 1 2>/dev/null)" &&
      [[ "$processes" =~ \#[[:space:]]*gpu[[:space:]]+pid ]]; then
    processes_known=1
    echo "$processes" >&2
    while read -r gpu pid rest; do
      if [[ "$gpu" =~ ^[0-9]+$ && -n "${allowed_map[$gpu]:-}" && "$pid" =~ ^[0-9]+$ ]] && (( pid > 0 )); then
        has_process[$gpu]=1
      fi
    done <<< "$processes"
  else
    echo 'Process classification unavailable; treat all candidates as shared capacity.' >&2
  fi
  while IFS=, read -r index uuid free utilization; do
    index="${index//[[:space:]]/}"; uuid="${uuid//[[:space:]]/}"
    free="${free//[[:space:]]/}"
    utilization="${utilization//[[:space:]]/}"
    [[ "$index" =~ ^[0-9]+$ && -n "${allowed_map[$index]:-}" && "$free" =~ ^[0-9]+$ ]] || continue
    [[ -z "$requested" || "$uuid" == "$requested" ]] || continue
    idle=0
    if (( processes_known )) && [[ "$utilization" == "0" && -z "${has_process[$index]:-}" ]]; then
      idle=1
    fi
    if (( free >= minimum && (idle > best_idle || (idle == best_idle && free > best)) )); then
      selected="$uuid"; best="$free"; best_idle="$idle"
    fi
  done <<< "$inventory"
  if [[ -z "$selected" ]]; then
    echo "No allowed GPU (${allowed_spec}) meets the configured ${minimum} MiB headroom requirement." >&2
    return 2
  fi
  # Memory is a workload admission floor, not a claim that another service is idle.
  # Full nvidia-smi includes graphics processes as well as compute processes.
  if ! nvidia-smi >&2; then
    echo 'Cannot inspect GPU processes; no container was started.' >&2
    return 2
  fi
  echo "Selected $selected with ${best} MiB free (idle preference=$best_idle); colocated services remain running." >&2
  printf '%s\n' "$selected"
}
