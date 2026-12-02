# The CoThinker image for compose.yaml: one Dockerfile for every CoThinker
# service. Build arguments, set by compose.yaml:
#   STT_ENGINE  replay (default) | speechmatics-eu | whisper-local: which
#               speech recognition packages the stt image carries
#               (deploy/stt_engine.py refuses an engine whose packages are absent)
#   TAP         1 = Chromium and the listen-only tap's packages (profile jitsi)
# The base image is pinned by digest; tests/test_compose_file.py refuses a
# FROM line without one.
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/*
COPY deploy/requirements-runtime.txt deploy/
RUN pip install -r deploy/requirements-runtime.txt

ARG STT_ENGINE=replay
ARG TAP=0
COPY deploy/requirements-whisper.txt deploy/requirements-tap.txt deploy/
COPY stt/requirements-vserver.txt stt/
RUN set -eu; \
    pkgs=""; \
    if [ "$STT_ENGINE" != "replay" ]; then pkgs="$pkgs libsamplerate0 libportaudio2"; fi; \
    if [ "$TAP" = "1" ]; then pkgs="$pkgs chromium"; fi; \
    if [ -n "$pkgs" ]; then \
      apt-get update; apt-get install -y --no-install-recommends $pkgs; rm -rf /var/lib/apt/lists/*; \
    fi; \
    if [ "$STT_ENGINE" != "replay" ]; then pip install --prefer-binary -r stt/requirements-vserver.txt; fi; \
    if [ "$STT_ENGINE" = "whisper-local" ]; then pip install -r deploy/requirements-whisper.txt; fi; \
    if [ "$TAP" = "1" ]; then pip install -r deploy/requirements-tap.txt; fi

COPY . .
RUN useradd --create-home --uid 10001 cothinker \
 && mkdir -p /data /models stt/logs \
 && chown cothinker /data /models stt/logs
USER cothinker
