SHELL := /usr/bin/env bash
TASK ?= refraction
SEED ?= 0
DIFFICULTY ?=
IMAGE ?= nvcr.io/nvidia/isaac-sim:6.0.1
TEST_IMAGE ?= ai4s-experimenter-tests:isaac-5.0-usd-26.8
TEST_LAYER ?= all
PYTHON ?= python3

.PHONY: tasks task-info task-check repo-check verify new-task task-layout task-textures isaac-stop isaac-status studio studio-stop studio-status robot-free robot-free-smoke robot-free-all-smoke robot-free-video robot-free-all-video formal-l1 unit media-deps

tasks:
	PYTHONPATH=src python3 -m phybench.tasks list

task-info:
	PYTHONPATH=src python3 -m phybench.tasks show "$(TASK)"

task-check:
	PYTHONPATH=src python3 -m phybench.tasks check all --root "$(CURDIR)"

repo-check:
	python3 tools/repository/check_repository.py --root "$(CURDIR)"

.PHONY: plugin-check
plugin-check:
	PYTHONPATH=src:. "$(PYTHON)" -m tools.repository.check_capabilities

verify: task-check plugin-check repo-check unit

new-task:
	@if [ "$(origin TASK)" = file ] || [ -z "$(TITLE)" ]; then echo "Usage: make new-task TASK=pendulum TITLE='Pendulum experiment' [BENCH=titration]" >&2; exit 2; fi
	PYTHONPATH=src python3 tools/tasks/scaffold_experiment.py "$(TASK)" --title "$(TITLE)" $(if $(BENCH),--bench "$(BENCH)") --root "$(CURDIR)"

# Export assets/<task>/layouts/<task>_scene_layout.usda from the task's assets.py (needs uv).
task-layout:
	@if [ "$(origin TASK)" = file ]; then echo "Usage: make task-layout TASK=<id> [FORCE=1]" >&2; exit 2; fi
	PYTHONPATH=src uv run --no-project --with usd-core==26.8 --with numpy --with pillow \
		python tools/assets/export_bench_layout.py "$(TASK)" --root "$(CURDIR)" $(if $(FORCE),--force)

# Render assets/<task>/textures/ from the task's textures.py inside the Isaac image (needs Docker).
# Kit runs as root in the image; the files are handed back to the calling user even on failure.
task-textures:
	@if [ "$(origin TASK)" = file ]; then echo "Usage: make task-textures TASK=<id>" >&2; exit 2; fi
	docker run --rm --user root --network none --entrypoint bash -e NVIDIA_VISIBLE_DEVICES=void -e PYTHONPATH=/w/src -e PYTHONDONTWRITEBYTECODE=1 \
		-v "$(CURDIR):/w" $(IMAGE) \
		-c '/isaac-sim/python.sh /w/tools/assets/render_task_textures.py "$$0" --root /w; s=$$?; chown -R "$$1" "/w/assets/$$0" 2>/dev/null; exit $$s' \
		"$(TASK)" "$$(id -u):$$(id -g)"

isaac-stop:
	./deploy/isaac-webrtc/stop.sh

isaac-status:
	./deploy/isaac-webrtc/status.sh

studio:
	./deploy/agent-studio/start.sh

studio-stop:
	./deploy/agent-studio/stop.sh

studio-status:
	./deploy/agent-studio/status.sh

robot-free:
	PHYBENCH_TASK=$(TASK) PHYBENCH_SEED=$(SEED) PHYBENCH_DIFFICULTY=$(DIFFICULTY) CANDIDATE="$(CANDIDATE)" ./scripts/run_robot_free.sh

robot-free-smoke:
	PHYBENCH_TASK=$(TASK) PHYBENCH_SEED=$(SEED) PHYBENCH_DIFFICULTY=$(DIFFICULTY) ./scripts/run_robot_free.sh

robot-free-all-smoke:
	@for task in $$(PYTHONPATH=src python3 -m phybench.robot_free list); do \
		PHYBENCH_TASK="$$task" PHYBENCH_SEED=$(SEED) ./scripts/run_robot_free.sh || exit $$?; \
	done

robot-free-video:
	PHYBENCH_TASK=$(TASK) PHYBENCH_SEED=$(SEED) PHYBENCH_DIFFICULTY=$(DIFFICULTY) RECORD_VIDEO=1 CANDIDATE="$(CANDIDATE)" ./scripts/run_robot_free.sh

robot-free-all-video:
	@for task in $$(PYTHONPATH=src python3 -m phybench.robot_free list --capability replay); do \
		PHYBENCH_TASK="$$task" PHYBENCH_SEED=$(SEED) RECORD_VIDEO=1 ./scripts/run_robot_free.sh || exit $$?; \
	done

formal-l1:
	@if [ -z "$$PHYBENCH_STUDIO_ACCESS_TOKEN" ]; then echo "Set PHYBENCH_STUDIO_ACCESS_TOKEN" >&2; exit 2; fi
	@if [ -z "$(PROCESS_BASELINE)" ]; then echo "Set PROCESS_BASELINE to the passing anchor baseline JSON" >&2; exit 2; fi
	PYTHONPATH=src:. "$(PYTHON)" -m tools.evaluation.run_studio_benchmark \
		--base-url "$(or $(STUDIO_URL),http://127.0.0.1:8098)" \
		--difficulty L1 --seed "$(or $(FORMAL_SEED),1000)" --process-baseline "$(PROCESS_BASELINE)" \
		--output "$(or $(FORMAL_OUTPUT),runs/formal-l1)"

.PHONY: test-image unit-cpu unit-isolation
test-image:
	docker build --build-arg ISAAC_IMAGE=$(IMAGE) -f deploy/testing/Dockerfile -t $(TEST_IMAGE) .

unit:
	docker run --rm --network none --cap-drop=ALL --security-opt=no-new-privileges -e NVIDIA_VISIBLE_DEVICES=void \
		-e PHYBENCH_STUDIO_ACCESS_TOKEN=test-token-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx \
		-v "$(CURDIR)/src:/workspace/phybench/src:ro" \
		-v "$(CURDIR)/tests:/workspace/phybench/tests:ro" \
		-v "$(CURDIR)/tools:/workspace/phybench/tools:ro" \
		-v "$(CURDIR)/docs:/workspace/phybench/docs:ro" \
		-v "$(CURDIR)/assets:/workspace/phybench/assets:ro" \
		-v "$(CURDIR)/deploy:/workspace/phybench/deploy:ro" \
		-v "$(CURDIR)/scripts:/workspace/phybench/scripts:ro" \
		--tmpfs /workspace/phybench/runs:rw,mode=1777 \
		$(TEST_IMAGE) tools/testing/run_unit.py --layer $(TEST_LAYER)

unit-cpu:
	$(MAKE) unit TEST_LAYER=cpu

unit-isolation:
	$(MAKE) unit TEST_LAYER=isolation

media-deps:
	mkdir -p .runtime/media-python
	@if PYTHONPATH=.runtime/media-python python3 -c 'import imageio_ffmpeg' >/dev/null 2>&1; then \
		echo "media dependency already installed"; exit 0; \
	fi; \
	media_pip="$$(command -v pip3 || command -v pip || true)"; \
	if [[ -z "$$media_pip" ]]; then \
		echo "No pip executable found; install ffmpeg on the host instead." >&2; exit 2; \
	fi; \
	"$$media_pip" install --upgrade --target .runtime/media-python 'imageio-ffmpeg>=0.6'
