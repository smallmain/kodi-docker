**English** | [简体中文](README.zh-CN.md)

# Kodi Docker

Run Kodi on Linux with X11, Wayland or DRM/GBM. The general image (`latest`, `main`) includes the official binary add-ons for amd64 and arm64. The [TV image](#tv-over-hdmi) adds HDMI handoff between Kodi and UxPlay, local discovery and optional LAN controls.

## Scope

- Direct HDMI output requires a Linux host.
- DRM/GBM needs a Linux GPU with a free DRM display and a connected monitor. You can start the container over SSH.
- Local builds are intentionally heavy because Kodi and its binary add-ons are compiled from source.

## Features

- Official Kodi source builds with a stable pin for published images
- Build-time version control through `.env` and Compose build args
- Full-feature image with official binary add-ons enabled by default
- Single image, runtime-selectable display backend: `x11`, `wayland`, `drm`
- Runtime-selectable audio backend: `alsa`, `pulseaudio`, `pipewire`
- The DRM override uses Docker’s default seccomp policy and `no-new-privileges`. The amd64 image includes the Intel iHD driver for VA-API decoding.
- Common remote-control ports published in bridge mode while keeping Kodi's official default service state, plus an optional host-network override
- Software rendering fallback through Mesa `llvmpipe`

## Repository Layout

- `Dockerfile`: Ubuntu 24.04 image that resolves an official Kodi release tag and builds Kodi from source
- [`docker/entrypoint.sh`](docker/entrypoint.sh): runtime backend selection, executable resolution, and user mapping
- [`Dockerfile.tv`](Dockerfile.tv) and [`tv/`](tv/) extend a complete Kodi image
- `compose.yaml` and its overrides deploy the general image. [`compose.tv.yaml`](compose.tv.yaml) is standalone
- `.github/workflows`: CI and GHCR publishing

## General Image Quick Start

1. Copy `.env.example` to `.env`.
2. Keep `IMAGE_NAME=ghcr.io/smallmain/kodi-docker` unless you publish a fork under a different registry path.
3. Set `IMAGE_TAG` to the prebuilt image you want to run, such as `main`, `latest`, or an exact release tag.
4. Adjust `LOCAL_UID`, `LOCAL_GID`, display variables, and runtime directory paths for your host.
5. Start the combination you need with the Compose overrides below.

<!-- BEGIN GENERATED RELEASE MATRIX -->

## Image Tags And Kodi Versions

`latest` and `main` share the general image. `tv` extends the same build for direct HDMI playback. Numbered tags identify repository releases.

| Image tag        | Git ref  | Kodi version | Published  |
| ---------------- | -------- | ------------ | ---------- |
| `latest`, `main` | `main`   | `21.3-Omega` | On push    |
| `tv`             | `main`   | `21.3-Omega` | On push    |
| `1.0.0`          | `v1.0.0` | `21.3-Omega` | 2026-03-09 |

<!-- END GENERATED RELEASE MATRIX -->

## TV over HDMI

Use a Linux host with a free DRM display and HDMI audio. The TV session waits for a connected HDMI output, starts Kodi and can receive AirPlay. When UxPlay requests audio or video, the supervisor stops the LAN forwarder and Kodi. It restarts Kodi once both streams release the output. Estuary's Default text styles use Kodi's `arial.ttf` for CJK glyphs, with WenQuanYi Micro Hei as a fallback if the file is missing. The Arial set and icon fonts are preserved.

1. Copy [`tv/env.example`](tv/env.example) to `tv/.env`. Check `cat /proc/asound/pcm` and `grep . /sys/class/drm/card*-HDMI-A-*/status` on the host.
2. Match the devices and non-root IDs below. For keyboard input, add only the relevant `/dev/input/eventN` device and a read-only `/run/udev:/run/udev:ro` mount.
3. Start with the standalone file.

```bash
docker compose --env-file tv/.env -f compose.tv.yaml config
docker compose --env-file tv/.env -f compose.tv.yaml pull
docker compose --env-file tv/.env -f compose.tv.yaml up -d
docker compose --env-file tv/.env -f compose.tv.yaml logs -f kodi-tv
```

| Setting | Use |
| --- | --- |
| `TV_IMAGE`, `TV_CONFIG` | Defaults to `ghcr.io/smallmain/kodi-docker:tv` and an empty named volume `tv-config` mounted at `/config`. Set `TV_CONFIG` to an existing profile directory containing `.kodi/` to reuse it. |
| `LOCAL_UID`, `LOCAL_GID`, `TZ` | Use the profile owner's IDs and time zone. Defaults are `1000`, `1001` and `UTC`. The entrypoint can change ownership of the top directory only. |
| `TV_DRI_DEVICE`, `TV_CONNECTOR` | Map `/dev/dri` or a specific card at the same path. The first connected HDMI port is selected by default. A name like `card0-HDMI-A-1` selects the port to wait for and use in UxPlay. |
| `TV_SOUND_CONTROL`, `TV_SOUND_PCM` | Map one ALSA control node and one playback node. The sample uses `controlC0` and `pcmC0D3p`. |
| `TV_ALSA_CARD`, `TV_AUDIO_DEVICE` | Optional ALSA card name or index and the UxPlay ALSA sink (`default`, e.g. `hdmi:CARD=0,DEV=0` for HDMI). Choose Kodi's output in its audio settings. |
| `TV_DRM_DRIVER`, `TV_VIDEO_DECODER` | UxPlay KMS driver and GStreamer H.264 decoder. Defaults are automatic driver selection and `avdec_h264`. On compatible Intel hardware try `i915` and `vah264dec` with the render node mapped. |
| `KODI_RENDERER`, `KODI_AUDIO_BACKEND`, `KODI_EXTRA_ARGS` | Kodi renderer, audio backend and optional arguments. The example uses `auto` and `alsa`. |
| `TV_INTERFACE`, `TV_MDNS_HOST` | Supply one LAN interface to start container-local D-Bus and IPv4 Avahi. The host label defaults to `kodi-tv` without a domain suffix. |
| `TV_AIRPLAY`, `TV_NAME`, `TV_AIRPLAY_PORT` | Set `TV_AIRPLAY=1` with `TV_INTERFACE` to accept casts. Defaults are off, `Kodi TV` and base port `7200`. |
| `TV_INITIAL_VOLUME` | AirPlay starts at 30 on a scale of 0 to 100 until the first adjustment. The receiver remembers the last setting, including mute, in `/config/.airplay/volume.db`. Kodi volume stays independent. |
| `TV_AIRPLAY_SYNC` | The default `bounded` mode uses the local clock to synchronize audio and video, ignoring stale timestamps. Setting `off` disables timestamp synchronization and may cause drift. |
| `TV_AIRPLAY_LATENCY` | Defaults to `normal`. On a stable LAN, try `low` with `bounded` sync. This reduces the mirroring timing margin from 90 to 30 ms and the ALSA buffer for both mirroring and audio-only playback from 80 to 40 ms. Use `normal` if sound breaks up. |
| `TV_FRAME_STATS` | Set to 1 to log video frame counts about every five seconds, plus audio gaps and skipped packet counts when the stream is interrupted. Defaults to 0. |
| `KODI_REMOTE_IP`, `KODI_REMOTE_CIDR` | Leave both blank to disable the forwarder. To opt in, supply one assigned IPv4 address and its trusted private subnet, e.g. `192.168.50.20` and `192.168.50.0/24`. |

Choose Screen Mirroring in Control Center on an Apple device to share the screen with sound. The audio output selector sends audio only and shows an AirPlay Audio notice on the TV. Some protected video may restrict mirroring. Audio-only playback completes the AirPlay handshake while Kodi releases HDMI. Allow a few seconds for the switch. If a video app sends no sound in this mode, choose Screen Mirroring instead.

The image registers [76 optional add-ons](tv/build/tv-addons.txt), including FFmpeg Direct and OpenMPT. An empty profile works. Back up an existing profile and stop the previous player before reusing it. Kodi retains its service, unknown-source and add-on settings. UxPlay stores its generated identity in `/config/.airplay`. The sample mounts just the profile and selected devices, uses `no-new-privileges` and runs both players as the mapped user.

To reuse an existing Docker volume, leave `TV_CONFIG=tv-config` and replace the top-level `volumes` section in the deployment copy of `compose.tv.yaml` with the following. Substitute your volume name for `kodi-config`.

```yaml
volumes:
  tv-config:
    external: true
    name: kodi-config
```

### TV network access

The TV example uses host networking. Review the services in an existing profile before starting. For UxPlay, limit access with the host firewall to trusted devices on the LAN. Allow mDNS on UDP 5353 and UxPlay's three consecutive TCP and UDP ports (7200–7202 by default). `TV_INTERFACE` selects mDNS announcements. UxPlay accepts connections without a PIN. Its Apple service types stay separate from Kodi's legacy `_kodi-airplay._tcp` and `_kodi-raop._tcp` announcements.

The optional forwarder binds TCP 8080 (HTTP), TCP 9090 (JSON-RPC) and UDP 9777 (EventServer) only on `KODI_REMOTE_IP`, and checks peers against `KODI_REMOTE_CIDR`. The forwarder checks Kodi’s socket ownership through Linux `/proc` and skips traffic when it cannot confirm a local Kodi listener. Reserve these ports for Kodi on the host. This filter applies only to the forwarder. Keep **Allow remote control from applications on other systems** off. Enable only the local services you need in Kodi. For HTTP, set a strong password and require authentication. The TV build confines Kodi's HTTP listener to loopback.

## General Image Compose Layers

The deployment model is `compose.yaml` plus zero or more override files. In practice, users usually choose one display layer, optionally add one audio-runtime layer, and optionally add one network layer.

| Layer         | Required    | File                         | Choices                                    | Purpose                                                                                |
| ------------- | ----------- | ---------------------------- | ------------------------------------------ | -------------------------------------------------------------------------------------- |
| Base          | Yes         | `compose.yaml`               | exactly one                                | Common image, ports, `/config`, `/media`, `/dev/snd`, and environment defaults         |
| Display       | Usually yes | `compose.x11.yaml`           | `x11`                                      | X11 socket, Xauthority mount, `/dev/dri`, `KODI_VIDEO_BACKEND=x11`                     |
| Display       | Usually yes | `compose.wayland.yaml`       | `wayland`                                  | Wayland runtime mount, `/dev/dri`, `KODI_VIDEO_BACKEND=wayland`                        |
| Display       | Usually yes | `compose.drm.yaml`           | `drm`                                      | GBM/DRM mode, `/dev/dri`, `/dev/input`, `/run/udev`, wait for a display at startup |
| Audio Runtime | Optional    | `compose.audio-runtime.yaml` | `pulseaudio` or `pipewire` outside Wayland | Mounts host runtime dir and exports `PULSE_SERVER` / `XDG_RUNTIME_DIR`                 |
| Network       | Optional    | `compose.network-host.yaml`  | `host`                                     | Switches from bridge publishing to host networking                                     |

Rules of thumb:

- Start with `compose.yaml`.
- Add exactly one display layer in normal deployments.
- Add `compose.audio-runtime.yaml` for host audio sockets outside the Wayland layer.
- Add `compose.network-host.yaml` when discovery or LAN control requires host networking.

## Compose Examples

### X11 + ALSA

Before the first run, allow the container to talk to your X server:

```bash
xhost +local:docker
cp .env.example .env
docker compose -f compose.yaml -f compose.x11.yaml pull
docker compose -f compose.yaml -f compose.x11.yaml up -d
```

### Wayland + PipeWire

`compose.wayland.yaml` already mounts the host runtime directory, so PipeWire works without `compose.audio-runtime.yaml` in the common case.

```bash
cp .env.example .env
sed -i 's/^KODI_VIDEO_BACKEND=.*/KODI_VIDEO_BACKEND=wayland/' .env
sed -i 's/^KODI_AUDIO_BACKEND=.*/KODI_AUDIO_BACKEND=pipewire/' .env
docker compose -f compose.yaml -f compose.wayland.yaml pull
docker compose -f compose.yaml -f compose.wayland.yaml up -d
```

### Direct HDMI on a Linux media box

For a host without a desktop, start with DRM and ALSA. This example uses a Docker volume for the profile and exposes only the GPU and HDMI audio devices. Check the card and playback node numbers with `cat /proc/asound/pcm` and adjust both sound device paths below. Map the DRM directory so a kernel update can renumber the GPU.

```bash
docker run -d --name kodi --restart unless-stopped \
  --security-opt no-new-privileges \
  --device /dev/dri:/dev/dri:rw \
  --device /dev/snd/controlC2:/dev/snd/controlC2:rw \
  --device /dev/snd/pcmC2D3p:/dev/snd/pcmC2D3p:rw \
  -e LOCAL_UID="$(id -u)" -e LOCAL_GID="$(id -g)" \
  -e KODI_VIDEO_BACKEND=drm -e KODI_AUDIO_BACKEND=alsa -e KODI_DRM_WAIT=1 \
  --mount type=volume,src=kodi-config,dst=/config \
  ghcr.io/smallmain/kodi-docker:main
```

This example publishes no ports. For a keyboard or remote, map the corresponding input device and mount `/run/udev:/run/udev:ro`. For web control, publish the HTTP port on a trusted LAN address and enable Kodi’s web server with authentication. Bundled optional add-ons remain available under **Add-ons** without prompting on each first launch.

### DRM + PipeWire

For PipeWire, add the host runtime socket via `compose.audio-runtime.yaml`. Omit this layer for direct ALSA playback.

```bash
cp .env.example .env
sed -i 's/^KODI_VIDEO_BACKEND=.*/KODI_VIDEO_BACKEND=drm/' .env
sed -i 's/^KODI_AUDIO_BACKEND=.*/KODI_AUDIO_BACKEND=pipewire/' .env
docker compose \
  -f compose.yaml \
  -f compose.drm.yaml \
  -f compose.audio-runtime.yaml \
  pull
docker compose \
  -f compose.yaml \
  -f compose.drm.yaml \
  -f compose.audio-runtime.yaml \
  up -d
```

### Use Host Networking

Add `compose.network-host.yaml` when you want Kodi to use the host network stack directly for LAN discovery flows and any ports you enable later inside Kodi. This example shows it on top of the common X11 deployment.

```bash
cp .env.example .env
docker compose \
  -f compose.yaml \
  -f compose.x11.yaml \
  -f compose.network-host.yaml \
  pull
docker compose \
  -f compose.yaml \
  -f compose.x11.yaml \
  -f compose.network-host.yaml \
  up -d
```

## Build Locally

To build the TV extension with BuildKit, start from a full general image with the matching stable Kodi ref. The build fetches pinned UxPlay and add-on Git commits and Ubuntu library sources.

```bash
docker buildx build --load -f Dockerfile.tv -t kodi-local:tv \
  --build-arg KODI_BASE=ghcr.io/smallmain/kodi-docker:latest .
```

To build the general image locally, set `KODI_VERSION=21.3-Omega` in `.env` to match the stable release. The local build argument `latest` follows the upstream Kodi feed.

```bash
docker compose build
docker compose up -d
```

Or build and start a specific combination directly:

```bash
docker compose -f compose.yaml -f compose.x11.yaml up -d --build
```

## Variable Matrix

Use this table as the source of truth for `.env`. `Required` means you must set it for the relevant deployment mode; `Conditional` means it is only needed for specific backends or overrides.

| Variable                   | Type       | Required    | Default                         | When to set / Notes                                                                      |
| -------------------------- | ---------- | ----------- | ------------------------------- | ---------------------------------------------------------------------------------------- |
| `KODI_VERSION`             | Build      | Optional    | `latest`                        | Build-time Kodi source version; use an exact upstream tag to pin builds                  |
| `KODI_BUILD_BINARY_ADDONS` | Build      | Optional    | `1`                             | Set `0` to speed up local smoke builds                                                   |
| `KODI_BUILD_JOBS`          | Build      | Optional    | `0`                             | `0` means use all available CPU cores during local builds                                |
| `IMAGE_TAG`                | Common Env | Recommended | `main`                          | Select the prebuilt image tag such as `main`, `latest`, or a release tag                 |
| `LOCAL_UID`                | Common Env | Recommended | `1000`                          | Match the host user ID so `/config` and runtime files are owned correctly                |
| `LOCAL_GID`                | Common Env | Recommended | `1001`                          | Match the host group ID                                                                  |
| `DISPLAY`                  | Common Env | Conditional | `:0`                            | Required for `compose.x11.yaml`                                                          |
| `XAUTHORITY`               | Common Env | Conditional | `/home/your-user/.Xauthority`   | Required for X11 deployments that rely on Xauthority auth                                |
| `WAYLAND_DISPLAY`          | Common Env | Conditional | `wayland-0`                     | Required for `compose.wayland.yaml` unless your compositor already uses the default name |
| `HOST_XDG_RUNTIME_DIR`     | Common Env | Conditional | `/run/user/1000`                | Required for Wayland and for `compose.audio-runtime.yaml`                                |
| `KODI_VIDEO_BACKEND`       | Common Env | Optional    | `x11`                           | `x11`, `wayland`, or `drm`; should match the display layer you selected                  |
| `KODI_DRM_WAIT`            | Common Env | Optional    | `1` in DRM Compose, else `0`      | Wait for a connected display on a mapped card before launching Kodi. Use `0` to skip. |
| `KODI_AUDIO_BACKEND`       | Common Env | Optional    | `alsa`                          | `alsa`, `pulseaudio`, or `pipewire`                                                      |
| `KODI_HTTP_PORT`           | Common Env | Optional    | `8080`                          | Host-side published port for Kodi web server                                             |
| `KODI_JSONRPC_PORT`        | Common Env | Optional    | `9090`                          | Host-side published TCP port used by remote-control clients                              |
| `KODI_EVENTSERVER_PORT`    | Common Env | Optional    | `9777`                          | Host-side published UDP port for EventServer                                             |
| `KODI_SSDP_PORT`           | Common Env | Optional    | `1900`                          | Host-side published UDP port for UPnP/SSDP discovery                                     |
| `TZ`                       | Common Env | Optional    | `UTC`                           | Container timezone                                                                       |
| `KODI_RENDERER`            | Common Env | Optional    | `auto`                          | Set `software` to force Mesa `llvmpipe`                                                  |
| `KODI_EXTRA_ARGS`          | Common Env | Optional    | empty                           | Extra CLI arguments appended to the Kodi command                                         |
| `KODI_EXECUTABLE`          | Common Env | Optional    | empty                           | Override the auto-detected launcher if you need a specific Kodi binary                   |
| `KODI_DRY_RUN`             | Common Env | Optional    | `0`                             | Set `1` to print the final command and exit                                              |
| `IMAGE_NAME`               | Common Env | Optional    | `ghcr.io/smallmain/kodi-docker` | Change only if you publish a fork to another registry path                               |

## Default Ports

Bridge-mode Compose publishes these common ports by default:

- `8080/tcp`
- `9090/tcp`
- `9777/udp`
- `1900/udp`

Fresh profiles keep Kodi’s default service settings. These port mappings take effect when you enable the corresponding service in Kodi.

## Software Rendering

Software rendering is built into the image. When you set `KODI_RENDERER=software`, the entrypoint exports:

- `LIBGL_ALWAYS_SOFTWARE=1`
- `GALLIUM_DRIVER=llvmpipe`

Mesa renders inside the container. The chosen display and audio backends still need their host devices or sockets.

## docker run Example

```bash
docker run --rm \
  --device /dev/snd \
  --device /dev/dri \
  -e DISPLAY="$DISPLAY" \
  -e XAUTHORITY=/tmp/.docker.xauth \
  -e LOCAL_UID="$(id -u)" \
  -e LOCAL_GID="$(id -g)" \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v "$XAUTHORITY:/tmp/.docker.xauth:ro" \
  -v "$PWD/config:/config" \
  -v "$PWD/media:/media" \
  ghcr.io/smallmain/kodi-docker:main
```

## Troubleshooting

- If a local build is too slow for CI or testing, set `KODI_BUILD_BINARY_ADDONS=0` temporarily.
- If X11 fails with authorization errors, confirm `xhost +local:docker` and verify `XAUTHORITY` points to your active Xauthority file.
- If PulseAudio or PipeWire cannot connect, confirm `LOCAL_UID/GID` match the host user and `HOST_XDG_RUNTIME_DIR` points to the active runtime directory such as `/run/user/1000` or `/run/user/0`.
- For a black screen, check `grep . /sys/class/drm/card*-*/status`, then `docker compose logs kodi`. A desktop compositor holding DRM master can block direct output. For local input, verify `/dev/input` and `/run/udev`.
- If hardware rendering fails, try `KODI_RENDERER=software` first to isolate GPU driver issues from display backend issues.

## CI And Publishing

- Run `python3 -B -m unittest discover -s tests -v` and `python3 -B .github/scripts/render_release_matrix.py --check` offline. CI also checks shell scripts, both Dockerfiles and Compose. Pull requests build a cached amd64 smoke image with binary add-on compilation disabled.
- Pushes to `main` build Kodi once per native architecture, using `stable_kodi_version` in [the release map](.github/kodi-release-map.json). The launcher checks run on the full amd64 build. The general manifest publishes as `main` and `latest`.
- Each TV build consumes the matching digest from the same run. The `tv` manifest requires amd64 and includes arm64 when its full build succeeds. Check available platforms with `docker buildx imagetools inspect ghcr.io/smallmain/kodi-docker:tv`.
- Daily upstream checks update the numbered release map and both README files. Automated releases and `v*` tag builds publish only the mapped `X.Y.Z` image tag.

## Sources

- [Official Kodi release feed](https://api.github.com/repos/xbmc/xbmc/releases/latest)
- [Kodi Debian/Ubuntu build guide](https://raw.githubusercontent.com/xbmc/xbmc/master/docs/README.Ubuntu.md)
- [Kodi Linux build guide](https://raw.githubusercontent.com/xbmc/xbmc/master/docs/README.Linux.md)

## License

Repository scripts use the [MIT license](LICENSE). Kodi, [UxPlay](https://github.com/FDH2/UxPlay), the add-ons and other bundled software retain their own licenses.
