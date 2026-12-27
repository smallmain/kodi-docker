#!/usr/bin/env bash
set -euo pipefail
image="${1:?Pass an amd64 Kodi image reference}"

docker run --rm --network none \
  --security-opt no-new-privileges \
  -e KODI_VIDEO_BACKEND=drm -e KODI_DRM_WAIT=1 \
  -e LOCAL_UID=1000 -e LOCAL_GID=1001 -e KODI_DRY_RUN=1 \
  "$image" bash -eo pipefail -c '
    for start in 1 2; do
      entrypoint.sh | grep -Fx "[entrypoint] command: /usr/local/lib/kodi/kodi.bin --windowing=gbm --standalone --audio-backend=alsa"
    done
    test "$(gosu kodi id -G)" = 1001
    test "$(stat -c %u:%g /config)" = 1000:1001
    test "$(stat -c %u:%g /media)" = 0:0
    kodi --help | grep -F "gbm"
    dpkg-query -W intel-media-va-driver
  '

docker run --rm --network none \
  -e DISPLAY=:0 \
  -e LOCAL_UID=1000 \
  -e LOCAL_GID=1001 \
  -e KODI_DRY_RUN=1 \
  "$image"

docker run --rm --network none \
  -e DISPLAY=:0 \
  -e LOCAL_UID=1000 \
  -e LOCAL_GID=1001 \
  -e KODI_AUDIO_BACKEND=pulseaudio \
  -e KODI_RENDERER=software \
  -e KODI_DRY_RUN=1 \
  "$image"

docker run --rm --network none \
  -e KODI_VIDEO_BACKEND=wayland \
  -e WAYLAND_DISPLAY=wayland-0 \
  -e LOCAL_UID=1000 \
  -e LOCAL_GID=1001 \
  -e KODI_AUDIO_BACKEND=pipewire \
  -e KODI_DRY_RUN=1 \
  "$image"

docker run --rm --network none \
  -e KODI_VIDEO_BACKEND=drm \
  -e LOCAL_UID=1000 \
  -e LOCAL_GID=1001 \
  -e KODI_DRY_RUN=1 \
  "$image"

docker run --rm --network none \
  -e KODI_VIDEO_BACKEND=drm \
  -e KODI_AUDIO_BACKEND=pipewire \
  -e KODI_RENDERER=software \
  -e LOCAL_UID=1000 \
  -e LOCAL_GID=1001 \
  -e KODI_DRY_RUN=1 \
  "$image"
