#!/usr/bin/env bash
set -Eeuo pipefail

log() {
  printf '[entrypoint] %s\n' "$*"
}

die() {
  printf '[entrypoint] error: %s\n' "$*" >&2
  exit 1
}

require_integer() {
  local name="$1"
  local value="$2"

  [[ "$value" =~ ^[0-9]+$ ]] || die "${name} must be an integer, got: ${value}"
}

ensure_group_gid() {
  local target_gid="$1"
  local existing_group
  local current_gid

  if getent group "${target_gid}" >/dev/null 2>&1; then
    existing_group="$(getent group "${target_gid}" | cut -d: -f1)"
    printf '%s' "${existing_group}"
  elif getent group kodi >/dev/null 2>&1; then
    current_gid="$(getent group kodi | cut -d: -f3)"
    if [[ "${current_gid}" != "${target_gid}" ]]; then
      groupmod -o -g "${target_gid}" kodi
    fi
    printf 'kodi'
  else
    groupadd -o -g "${target_gid}" kodi
    printf 'kodi'
  fi
}

ensure_user_uid_gid() {
  local target_uid="$1"
  local target_group="$2"

  if id kodi >/dev/null 2>&1; then
    usermod -o -u "${target_uid}" -g "${target_group}" -d /config -s /usr/sbin/nologin kodi
  else
    useradd -o -u "${target_uid}" -g "${target_group}" -d /config -M -s /usr/sbin/nologin kodi
  fi
}

add_device_groups() {
  local path gid group_name
  local -A seen=()
  # Docker creates root-owned parent directories. Only the character devices
  # carry the host's actual video, render, audio and input group IDs.
  for path in /dev/dri/card* /dev/dri/renderD* /dev/snd/* /dev/input/event* /dev/input/js* /dev/cec*; do
    [[ -c "${path}" ]] || continue
    gid="$(stat -c '%g' "${path}")"
    [[ "${gid}" != 0 && -z "${seen[${gid}]:-}" ]] || continue
    seen[${gid}]=1
    if ! group_name="$(getent group "${gid}" | cut -d: -f1)"; then
      group_name="kodi-device-${gid}"
      groupadd -g "${gid}" "${group_name}"
    fi
    usermod -a -G "${group_name}" kodi
  done
}

drm_connected() {
  local connector card status
  for connector in /sys/class/drm/card*-*; do
    card="${connector##*/}"
    [[ -c "/dev/dri/${card%%-*}" && -r "${connector}/status" ]] || continue
    if read -r status < "${connector}/status" && [[ "${status}" == connected ]]; then
      return 0
    fi
  done
  return 1
}

print_command() {
  local -a argv=("$@")

  printf '[entrypoint] command:'
  printf ' %q' "${argv[@]}"
  printf '\n'
}

resolve_kodi_executable() {
  local backend="$1"
  local explicit_executable="${KODI_EXECUTABLE:-}"
  local -a candidates=()
  local candidate

  if [[ -n "${explicit_executable}" ]]; then
    if command -v "${explicit_executable}" >/dev/null 2>&1; then
      printf '%s' "${explicit_executable}"
      return 0
    fi
    die "KODI_EXECUTABLE is set but not found in PATH: ${explicit_executable}"
  fi

  case "${backend}" in
    x11)
      candidates=(kodi-x11 kodi)
      ;;
    wayland)
      candidates=(kodi-wayland kodi)
      ;;
    drm)
      # Signal the player directly. The upstream shell wrapper can exit on
      # SIGTERM before the child has saved the profile and released DRM.
      candidates=(/usr/local/lib/kodi/kodi.bin kodi-gbm kodi kodi-standalone)
      ;;
    *)
      die "unsupported backend while resolving Kodi executable: ${backend}"
      ;;
  esac

  for candidate in "${candidates[@]}"; do
    if command -v "${candidate}" >/dev/null 2>&1; then
      printf '%s' "${candidate}"
      return 0
    fi
  done

  die "unable to find a Kodi executable for backend ${backend}; tried: ${candidates[*]}"
}

if [[ $# -gt 0 ]]; then
  exec "$@"
fi

KODI_VIDEO_BACKEND="${KODI_VIDEO_BACKEND:-x11}"
KODI_AUDIO_BACKEND="${KODI_AUDIO_BACKEND:-alsa}"
KODI_RENDERER="${KODI_RENDERER:-auto}"
KODI_EXTRA_ARGS="${KODI_EXTRA_ARGS:-}"
KODI_DRY_RUN="${KODI_DRY_RUN:-0}"
KODI_DRM_WAIT="${KODI_DRM_WAIT:-0}"
KODI_EXECUTABLE="${KODI_EXECUTABLE:-}"
LOCAL_UID="${LOCAL_UID:-}"
LOCAL_GID="${LOCAL_GID:-}"
WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}"

case "${KODI_VIDEO_BACKEND}" in
  x11|wayland|drm)
    ;;
  *)
    die "KODI_VIDEO_BACKEND must be one of: x11, wayland, drm"
    ;;
esac

case "${KODI_AUDIO_BACKEND}" in
  alsa|pulseaudio|pipewire)
    ;;
  *)
    die "KODI_AUDIO_BACKEND must be one of: alsa, pulseaudio, pipewire"
    ;;
esac

case "${KODI_RENDERER}" in
  auto|software)
    ;;
  *)
    die "KODI_RENDERER must be one of: auto, software"
    ;;
esac

case "${KODI_DRY_RUN}" in
  0|1)
    ;;
  *)
    die "KODI_DRY_RUN must be 0 or 1"
    ;;
esac

case "${KODI_DRM_WAIT}" in
  0|1) ;;
  *) die "KODI_DRM_WAIT must be 0 or 1" ;;
esac

mkdir -p /config /media
export HOME=/config

if [[ "${KODI_VIDEO_BACKEND}" == "x11" ]]; then
  [[ -n "${DISPLAY:-}" ]] || die "DISPLAY must be set for x11 mode"
  if [[ -f /tmp/.docker.xauth ]]; then
    export XAUTHORITY=/tmp/.docker.xauth
  fi
fi

if [[ "${KODI_AUDIO_BACKEND}" == "pulseaudio" && -z "${PULSE_SERVER:-}" && -S /tmp/host-runtime/pulse/native ]]; then
  export PULSE_SERVER=unix:/tmp/host-runtime/pulse/native
fi

if [[ "${KODI_AUDIO_BACKEND}" == "pipewire" && -z "${XDG_RUNTIME_DIR:-}" && -d /tmp/host-runtime ]]; then
  export XDG_RUNTIME_DIR=/tmp/host-runtime
fi

if [[ "${KODI_RENDERER}" == "software" ]]; then
  export LIBGL_ALWAYS_SOFTWARE=1
  export GALLIUM_DRIVER=llvmpipe
fi

declare -a kodi_args
resolved_kodi_executable="$(resolve_kodi_executable "${KODI_VIDEO_BACKEND}")"
kodi_args=("${resolved_kodi_executable}")

case "${KODI_VIDEO_BACKEND}" in
  x11)
    if [[ "${resolved_kodi_executable}" == "kodi" ]]; then
      kodi_args+=(--windowing=x11)
    fi
    ;;
  wayland)
    if [[ "${resolved_kodi_executable}" == "kodi" ]]; then
      kodi_args+=(--windowing=wayland)
    fi
    ;;
  drm)
    case "${resolved_kodi_executable##*/}" in
      kodi|kodi.bin) kodi_args+=(--windowing=gbm --standalone) ;;
      kodi-standalone) kodi_args+=(--windowing=gbm) ;;
      kodi-gbm) kodi_args+=(--standalone) ;;
    esac
    ;;
esac

kodi_args+=("--audio-backend=${KODI_AUDIO_BACKEND}")

if [[ -n "${KODI_EXTRA_ARGS}" ]]; then
  read -r -a extra_args <<< "${KODI_EXTRA_ARGS}"
  kodi_args+=("${extra_args[@]}")
fi

if [[ -n "${LOCAL_UID}" || -n "${LOCAL_GID}" ]]; then
  runtime_group=""
  LOCAL_UID="${LOCAL_UID:-1000}"
  LOCAL_GID="${LOCAL_GID:-1001}"
  require_integer "LOCAL_UID" "${LOCAL_UID}"
  require_integer "LOCAL_GID" "${LOCAL_GID}"
  runtime_group="$(ensure_group_gid "${LOCAL_GID}")"
  ensure_user_uid_gid "${LOCAL_UID}" "${runtime_group}"
  if [[ "$(stat -c '%u:%g' /config)" != "${LOCAL_UID}:${LOCAL_GID}" ]]; then
    chown "${LOCAL_UID}:${LOCAL_GID}" /config
  fi
  add_device_groups
fi

log "video backend: ${KODI_VIDEO_BACKEND}"
log "audio backend: ${KODI_AUDIO_BACKEND}"
log "renderer: ${KODI_RENDERER}"
log "executable: ${resolved_kodi_executable}"

if [[ "${KODI_DRY_RUN}" == "1" ]]; then
  print_command "${kodi_args[@]}"
  exit 0
fi

if [[ "${KODI_VIDEO_BACKEND}" == drm && "${KODI_DRM_WAIT}" == 1 ]]; then
  compgen -G '/dev/dri/card*' >/dev/null || die "DRM requires a mapped /dev/dri/card*"
  if ! drm_connected; then
    log "waiting for a display on a mapped DRM card"
    until drm_connected; do sleep 2; done
  fi
fi

if [[ -n "${LOCAL_UID}" || -n "${LOCAL_GID}" ]]; then
  # An explicit user:group would discard the supplementary device groups.
  exec gosu kodi "${kodi_args[@]}"
fi

log "LOCAL_UID/LOCAL_GID not set; using current uid $(id -u)"
exec "${kodi_args[@]}"
