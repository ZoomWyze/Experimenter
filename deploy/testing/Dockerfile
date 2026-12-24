ARG ISAAC_IMAGE=nvcr.io/nvidia/isaac-sim:6.0.1
FROM ${ISAAC_IMAGE}
USER isaac-sim
ARG USD_PIP_INDEX_URL=https://pypi.org/simple
RUN /isaac-sim/python.sh -m pip install --no-cache-dir --index-url ${USD_PIP_INDEX_URL} --target /tmp/ai4s-experimenter-test-deps usd-core==26.8
ENV PYTHONPATH=/tmp/ai4s-experimenter-test-deps:/workspace/phybench/src:/workspace/phybench
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
WORKDIR /workspace/phybench
ENTRYPOINT ["/isaac-sim/python.sh"]
