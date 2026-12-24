# The base is the viewer built from deploy/web-viewer/Dockerfile. Its address and ports are
# rewritten here, whatever values it was built with.
ARG BASE_VIEWER_IMAGE=phybench-web-viewer:1.14.2
FROM ${BASE_VIEWER_IMAGE}

ARG ISAACSIM_HOST=127.0.0.1
ARG ISAACSIM_SIGNAL_PORT=49101
ARG ISAACSIM_STREAM_PORT=47999

USER root
RUN sed -i -E \
      -e "s/(signalingServer|mediaServer):\"[^\"]*\"/\\1:\"${ISAACSIM_HOST}\"/g" \
      -e "s/signalingPort:[0-9][0-9e]*/signalingPort:${ISAACSIM_SIGNAL_PORT}/g" \
      -e "s/mediaPort:[0-9][0-9e]*/mediaPort:${ISAACSIM_STREAM_PORT}/g" \
      /app/dist/assets/*.js \
    && sed -i -e "s/object-fit:contain/object-fit:cover/g" /app/dist/assets/*.css \
    && grep -R -q "signalingServer:\"${ISAACSIM_HOST}\"" /app/dist/assets/*.js \
    && grep -R -q "signalingPort:${ISAACSIM_SIGNAL_PORT}" /app/dist/assets/*.js \
    && grep -R -q "mediaPort:${ISAACSIM_STREAM_PORT}" /app/dist/assets/*.js \
    && grep -R -q "object-fit:cover" /app/dist/assets/*.css
USER appuser
