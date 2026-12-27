[English](README.md) | **简体中文**

# Kodi Docker

在 Linux 上使用 Docker 运行 Kodi，支持 X11、Wayland 和 DRM/GBM。通用镜像（`latest`、`main`）包含官方二进制插件，支持 amd64 和 arm64。[电视版](#电视版直连-hdmi) 增加了 Kodi 与 UxPlay 之间的 HDMI 自动切换、服务发现和可选的局域网遥控转发。

## 适用范围

- 仅支持 Linux 宿主机。
- macOS 和 Windows 不支持直接 HDMI 直通输出。
- DRM/GBM 需要宿主机提供可独占的 DRM 显示设备和已连接的显示器。可以通过 SSH 启动容器。
- 自行构建会比较重，因为 Kodi 和二进制 add-on 默认都从源码编译。

## 特性

- 使用 Kodi 官方源码构建，发布版使用固定的稳定版本
- 可通过 `.env` 和 Compose build args 控制 Kodi 版本
- 默认启用官方二进制 add-on 全量构建
- 单镜像，运行时可选显示后端：`x11`、`wayland`、`drm`
- 运行时可选音频后端：`alsa`、`pulseaudio`、`pipewire`
- DRM 覆盖层使用 Docker 默认 seccomp 策略和 `no-new-privileges`。amd64 镜像内置 Intel iHD 驱动，支持 VA-API 硬解。
- `bridge` 模式下默认开放常用远程控制端口，同时保持 Kodi 官方默认服务状态，也保留 `host` 网络覆盖文件
- 支持通过 Mesa `llvmpipe` 回退到软件渲染

## 仓库结构

- `Dockerfile`：基于 Ubuntu 24.04，解析官方 Kodi release tag 并从源码构建
- [`docker/entrypoint.sh`](docker/entrypoint.sh)：运行时后端选择、执行文件解析与 UID/GID 映射
- [`Dockerfile.tv`](Dockerfile.tv) 和 [`tv/`](tv/) 在完整通用镜像上构建电视版
- 通用镜像使用 `compose.yaml` 及其覆盖文件。电视版单独使用 [`compose.tv.yaml`](compose.tv.yaml)
- `.github/workflows`：CI 与 GHCR 发布工作流

## 通用镜像快速开始

1. 复制 `.env.example` 为 `.env`。
2. 默认使用 `IMAGE_NAME=ghcr.io/smallmain/kodi-docker`，除非你要切到自己发布的镜像仓库。
3. 把 `IMAGE_TAG` 设成你要部署的预构建镜像标签，例如 `main`、`latest` 或具体版本 tag。
4. 按宿主机环境修改 `LOCAL_UID`、`LOCAL_GID`、显示相关变量和运行时目录路径。
5. 用下面的 Compose 组合启动你需要的模式。

<!-- BEGIN GENERATED RELEASE MATRIX -->

## 镜像标签与 Kodi 版本

`latest` 与 `main` 指向同一个通用镜像。`tv` 基于同次构建的通用镜像扩展，适合 HDMI 直连。编号标签对应仓库的发布版本。

| 镜像标签         | Git 引用 | Kodi 版本    | 发布时间   |
| ---------------- | -------- | ------------ | ---------- |
| `latest`, `main` | `main`   | `21.3-Omega` | 推送时     |
| `tv`             | `main`   | `21.3-Omega` | 推送时     |
| `1.0.0`          | `v1.0.0` | `21.3-Omega` | 2026-03-09 |

<!-- END GENERATED RELEASE MATRIX -->

## 电视版直连 HDMI

宿主机需要有可独占的 DRM 显示设备和 HDMI 音频输出。电视版会等待 HDMI 连接后启动 Kodi。开启投屏时，UxPlay 请求音频或视频输出后，管理进程会先停止局域网转发和 Kodi。音视频都释放设备后，Kodi 自动恢复。Estuary 的 Default 字体集使用 Kodi 自带的 `arial.ttf` 补齐中日韩文字，文件缺失时使用文泉驿微米黑。原字号、样式、Arial 字体集和图标保持不变。

1. 复制 [`tv/env.example`](tv/env.example) 为 `tv/.env`。在宿主机运行 `cat /proc/asound/pcm` 和 `grep . /sys/class/drm/card*-HDMI-A-*/status` 确认设备。
2. 按下表填写设备路径及非 root 用户和组编号。需要键盘时，只映射对应的 `/dev/input/eventN` 设备并只读挂载 `/run/udev:/run/udev:ro`。
3. 单独使用电视版 Compose 文件启动。

```bash
docker compose --env-file tv/.env -f compose.tv.yaml config
docker compose --env-file tv/.env -f compose.tv.yaml pull
docker compose --env-file tv/.env -f compose.tv.yaml up -d
docker compose --env-file tv/.env -f compose.tv.yaml logs -f kodi-tv
```

| 参数 | 用法 |
| --- | --- |
| `TV_IMAGE`、`TV_CONFIG` | 默认镜像为 `ghcr.io/smallmain/kodi-docker:tv`，使用空的命名卷 `tv-config` 挂载到 `/config`。复用资料时，将 `TV_CONFIG` 设为包含 `.kodi/` 的原目录路径。 |
| `LOCAL_UID`、`LOCAL_GID`、`TZ` | 填写资料卷所有者的用户编号、组编号和时区。默认值为 `1000`、`1001` 和 `UTC`。入口脚本只会调整资料卷顶层目录的所有者。 |
| `TV_DRI_DEVICE`、`TV_CONNECTOR` | 同路径映射 `/dev/dri` 或指定显卡。默认选择首个已连接的 HDMI 接口。可填写 `card0-HDMI-A-1` 指定要等待的接口和 UxPlay 的输出。 |
| `TV_SOUND_CONTROL`、`TV_SOUND_PCM` | 映射一个 ALSA 控制节点和一个播放节点。示例使用 `controlC0` 和 `pcmC0D3p`。 |
| `TV_ALSA_CARD`、`TV_AUDIO_DEVICE` | 可选 ALSA 声卡名或编号，以及 UxPlay 的 ALSA 输出。默认输出为 `default`，HDMI 可填 `hdmi:CARD=0,DEV=0`。Kodi 的输出在其音频设置中选择。 |
| `TV_DRM_DRIVER`、`TV_VIDEO_DECODER` | UxPlay 的 KMS 驱动和 GStreamer H.264 解码器。默认自动选择驱动，使用 `avdec_h264` 软解。兼容的 Intel 平台映射渲染节点后可尝试 `i915` 和 `vah264dec`。 |
| `KODI_RENDERER`、`KODI_AUDIO_BACKEND`、`KODI_EXTRA_ARGS` | Kodi 渲染器、音频后端和可选启动参数。示例使用 `auto` 和 `alsa`。 |
| `TV_INTERFACE`、`TV_MDNS_HOST` | 填写一个局域网接口名后，在容器内启动 D-Bus 和 IPv4 Avahi。主机名默认 `kodi-tv`，省略域名后缀。 |
| `TV_AIRPLAY`、`TV_NAME`、`TV_AIRPLAY_PORT` | 填写 `TV_INTERFACE` 并设置 `TV_AIRPLAY=1` 后接收投屏。默认关闭，播放名为 `Kodi TV`，起始端口为 `7200`。 |
| `TV_INITIAL_VOLUME` | AirPlay 初始音量，取值为 0 到 100，默认 30。调整后记住最近一次音量，包括静音。该值保存在 `/config/.airplay/volume.db`，不影响 Kodi 播放音量。 |
| `TV_AIRPLAY_SYNC` | 默认 `bounded` 用本地时钟对齐音画，忽略异常时间戳。`off` 会关闭时间戳同步，可能导致音画偏移。 |
| `TV_AIRPLAY_LATENCY` | 默认为 `normal`。在稳定的局域网中，建议用 `low` 配合 `bounded`。镜像的音视频同步余量由 90 降至 30 毫秒，镜像和纯音频的 ALSA 缓冲由 80 降至 40 毫秒。如果出现断音可改回 `normal`。 |
| `TV_FRAME_STATS` | 默认 0。设为 1 后，每隔约 5 秒打印镜像的输入、解码、显示和排队数量，并在音频中断或跳包时记录间隔与跳过的包数。 |
| `KODI_REMOTE_IP`、`KODI_REMOTE_CIDR` | 两项留空关闭转发。开启时同时填写宿主机已有的 IPv4 地址及其可信私有网段，例如 `192.168.50.20` 和 `192.168.50.0/24`。 |

在 Apple 设备的控制中心，选择「屏幕镜像」投送画面和声音。音量卡片只切换声音输出，电视会显示 AirPlay 音频提示。受内容保护的视频可能不允许镜像。纯音频模式会在 Kodi 释放 HDMI 时完成 AirPlay 连接，声音可能稍等几秒后才开始。如果某个视频应用在此模式下不发送声音，请使用「屏幕镜像」。

镜像提供 [76 个可选插件](tv/build/tv-addons.txt)，含 FFmpeg Direct 和 OpenMPT。允许空资料卷启动。复用原资料前先备份并停止原播放器。保留已有服务、未知来源及插件设置。UxPlay 生成的接收端身份保存在 `/config/.airplay`。示例只挂载资料卷和指定设备，启用 `no-new-privileges`，两个播放器都以映射后的普通用户运行。

复用已有的 Docker 命名卷时，保持 `TV_CONFIG=tv-config`，将部署用的 `compose.tv.yaml` 顶层 `volumes` 段替换为下方配置，并把 `kodi-config` 改为实际卷名。

```yaml
volumes:
  tv-config:
    external: true
    name: kodi-config
```

### 电视版网络访问

示例使用 host 网络，启动前请检查已有资料卷中开启的服务。建议在宿主机防火墙中只向可信局域网设备放行 mDNS 的 UDP 5353，以及 UxPlay 连续三个 TCP 和 UDP 端口（默认 7200–7202）。`TV_INTERFACE` 控制 mDNS 广播接口。UxPlay 默认免 PIN 接入。投屏开启时，UxPlay 使用标准 Apple 服务类型，Kodi 原有的接收服务分别使用 `_kodi-airplay._tcp` 和 `_kodi-raop._tcp`。

可选转发器只在 `KODI_REMOTE_IP` 监听 TCP 8080（HTTP）、TCP 9090（JSON-RPC）和 UDP 9777（EventServer），按 `KODI_REMOTE_CIDR` 过滤来源。转发器会通过 Linux 的 `/proc` 核对监听套接字是否属于 Kodi，无法确认时跳过转发。请在宿主机上为 Kodi 预留这些端口。过滤仅适用于转发器。保持 Kodi 的“允许来自其他系统的应用程序远程控制”关闭，按需在 Kodi 里启用本机服务。使用 HTTP 时请设置强密码并启用认证。电视版将 Kodi 的 HTTP 监听限制在回环地址。

## 通用镜像 Compose 分层

当前部署模型是 `compose.yaml` 加上若干覆盖文件。实际使用时，通常是固定带上基础层，再选一个显示层，按需叠加音频运行时层和网络层。

| 层级         | 是否必需 | 文件                         | 可选项                                     | 作用                                                                      |
| ------------ | -------- | ---------------------------- | ------------------------------------------ | ------------------------------------------------------------------------- |
| 基础层       | 是       | `compose.yaml`               | 固定一个                                   | 提供通用镜像、端口、`/config`、`/media`、`/dev/snd` 和基础环境变量        |
| 显示层       | 通常需要 | `compose.x11.yaml`           | `x11`                                      | 提供 X11 socket、Xauthority 挂载、`/dev/dri` 和 `KODI_VIDEO_BACKEND=x11`  |
| 显示层       | 通常需要 | `compose.wayland.yaml`       | `wayland`                                  | 提供 Wayland runtime 挂载、`/dev/dri` 和 `KODI_VIDEO_BACKEND=wayland`     |
| 显示层       | 通常需要 | `compose.drm.yaml`           | `drm`                                      | 提供 GBM/DRM 模式、`/dev/dri`、`/dev/input`、`/run/udev` 和启动时等待显示器连接的选项 |
| 音频运行时层 | 可选     | `compose.audio-runtime.yaml` | 非 Wayland 下的 `pulseaudio` 或 `pipewire` | 挂载宿主机 runtime 目录，并导出 `PULSE_SERVER` / `XDG_RUNTIME_DIR`        |
| 网络层       | 可选     | `compose.network-host.yaml`  | `host`                                     | 从 bridge 端口映射切换到 host 网络                                        |

组合规则：

- 先从 `compose.yaml` 开始。
- 正常部署时只选一个显示层。
- 只有当所选音频后端依赖宿主机 runtime 目录，且显示层本身没有提供时，才额外叠加 `compose.audio-runtime.yaml`。
- 只有当 bridge 模式不够用时，才叠加 `compose.network-host.yaml`。

## Compose 示例

### X11 + ALSA

首次运行前，先允许容器访问你的 X Server：

```bash
xhost +local:docker
cp .env.example .env
docker compose -f compose.yaml -f compose.x11.yaml pull
docker compose -f compose.yaml -f compose.x11.yaml up -d
```

### Wayland + PipeWire

`compose.wayland.yaml` 已经挂载宿主机运行时目录，所以常见情况下不需要再叠加 `compose.audio-runtime.yaml`。

```bash
cp .env.example .env
sed -i 's/^KODI_VIDEO_BACKEND=.*/KODI_VIDEO_BACKEND=wayland/' .env
sed -i 's/^KODI_AUDIO_BACKEND=.*/KODI_AUDIO_BACKEND=pipewire/' .env
docker compose -f compose.yaml -f compose.wayland.yaml pull
docker compose -f compose.yaml -f compose.wayland.yaml up -d
```

### Linux 电视盒子直连 HDMI

没有桌面环境时可以使用 DRM 和 ALSA。下例用 Docker 卷保存配置，仅传入显卡及 HDMI 音频设备。先运行 `cat /proc/asound/pcm`，按实际声卡和播放设备编号替换下面两个声音设备路径。映射整个 DRM 目录可以适应系统更新后显卡编号变化。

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

本例未发布端口。使用键盘或遥控器时，传入对应的输入设备并只读挂载 `/run/udev:/run/udev:ro`。使用网页遥控时，将 HTTP 端口绑定到可信的局域网地址，在 Kodi 里设置密码并开启认证和网页服务。首次启动时跳过可选插件的逐项询问，后续可以从“插件”菜单按需启用。

### DRM + PipeWire

使用 PipeWire 时，通过 `compose.audio-runtime.yaml` 挂载宿主机音频服务的运行时目录。直接使用 ALSA 时可省略该层。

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

### 使用 Host 网络

如果你希望 Kodi 直接使用宿主机网络栈，避免后续再考虑额外端口，或者需要更好的局域网发现兼容性，可以叠加 `compose.network-host.yaml`。下面示例基于最常见的 X11 组合：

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

## 自行构建

通过 BuildKit 构建电视版时，使用包含完整插件且 Kodi 版本匹配的通用镜像。构建过程会获取指定提交的 UxPlay 和插件源码，以及 Ubuntu 的库源码。

```bash
docker buildx build --load -f Dockerfile.tv -t kodi-local:tv \
  --build-arg KODI_BASE=ghcr.io/smallmain/kodi-docker:latest .
```

在本地编译通用版时，可在 `.env` 设置 `KODI_VERSION=21.3-Omega` 以匹配发布的稳定版本。本地构建参数 `latest` 跟随 Kodi 官方发布源。

```bash
docker compose build
docker compose up -d
```

或者直接对某个组合执行构建并启动：

```bash
docker compose -f compose.yaml -f compose.x11.yaml up -d --build
```

## 变量矩阵

这张表可以直接对应 `.env`。`必填` 表示该部署方式下必须设置；`条件必填` 表示只有在特定后端或覆盖层下才需要。

| 变量                       | 类型         | 必填性   | 默认值                          | 何时设置 / 说明                                                    |
| -------------------------- | ------------ | -------- | ------------------------------- | ------------------------------------------------------------------ |
| `KODI_VERSION`             | 构建变量     | 可选     | `latest`                        | 本地构建时使用的 Kodi 源码版本；可写成官方精确 tag                 |
| `KODI_BUILD_BINARY_ADDONS` | 构建变量     | 可选     | `1`                             | 设为 `0` 可加快本地 smoke build                                    |
| `KODI_BUILD_JOBS`          | 构建变量     | 可选     | `0`                             | `0` 表示本地构建时自动使用全部 CPU 核心                            |
| `IMAGE_TAG`                | 通用环境变量 | 建议设置 | `main`                          | 选择预构建镜像标签，如 `main`、`latest` 或 release tag             |
| `LOCAL_UID`                | 通用环境变量 | 建议设置 | `1000`                          | 建议改成宿主机用户 UID，避免 `/config` 和运行时文件权限不一致      |
| `LOCAL_GID`                | 通用环境变量 | 建议设置 | `1001`                          | 建议改成宿主机用户 GID                                             |
| `DISPLAY`                  | 通用环境变量 | 条件必填 | `:0`                            | 使用 `compose.x11.yaml` 时需要                                     |
| `XAUTHORITY`               | 通用环境变量 | 条件必填 | `/home/your-user/.Xauthority`   | 使用 X11 且依赖 Xauthority 鉴权时需要                              |
| `WAYLAND_DISPLAY`          | 通用环境变量 | 条件必填 | `wayland-0`                     | 使用 `compose.wayland.yaml` 时需要，除非 compositor 正好也是默认值 |
| `HOST_XDG_RUNTIME_DIR`     | 通用环境变量 | 条件必填 | `/run/user/1000`                | Wayland 或 `compose.audio-runtime.yaml` 场景需要                   |
| `KODI_VIDEO_BACKEND`       | 通用环境变量 | 可选     | `x11`                           | `x11`、`wayland`、`drm`，应与所选显示层一致                        |
| `KODI_DRM_WAIT`            | 通用环境变量 | 可选     | DRM 覆盖层为 `1`，否则为 `0`       | 启动 Kodi 前等待映射的显卡检测到显示器，设为 `0` 跳过等待。         |
| `KODI_AUDIO_BACKEND`       | 通用环境变量 | 可选     | `alsa`                          | `alsa`、`pulseaudio`、`pipewire`                                   |
| `KODI_HTTP_PORT`           | 通用环境变量 | 可选     | `8080`                          | Kodi Web Server 的宿主机映射端口                                   |
| `KODI_JSONRPC_PORT`        | 通用环境变量 | 可选     | `9090`                          | 远程控制客户端使用的 TCP 端口映射                                  |
| `KODI_EVENTSERVER_PORT`    | 通用环境变量 | 可选     | `9777`                          | EventServer 的 UDP 端口映射                                        |
| `KODI_SSDP_PORT`           | 通用环境变量 | 可选     | `1900`                          | UPnP/SSDP 发现流量的 UDP 端口映射                                  |
| `TZ`                       | 通用环境变量 | 可选     | `UTC`                           | 容器时区                                                           |
| `KODI_RENDERER`            | 通用环境变量 | 可选     | `auto`                          | 设为 `software` 可强制使用 Mesa `llvmpipe`                         |
| `KODI_EXTRA_ARGS`          | 通用环境变量 | 可选     | 空                              | 额外追加到 Kodi 启动命令的参数                                     |
| `KODI_EXECUTABLE`          | 通用环境变量 | 可选     | 空                              | 必要时手动指定要启动的 Kodi 可执行文件                             |
| `KODI_DRY_RUN`             | 通用环境变量 | 可选     | `0`                             | 设为 `1` 时只打印最终命令，不真正启动                              |
| `IMAGE_NAME`               | 通用环境变量 | 可选     | `ghcr.io/smallmain/kodi-docker` | 只有在你发布了自己的 fork 镜像时才需要改                           |

## 默认端口

`bridge` 模式下，Compose 默认开放这些常用端口：

- `8080/tcp`
- `9090/tcp`
- `9777/udp`
- `1900/udp`

Kodi 本身对新建 profile 仍保持官方默认服务状态。这里预开放端口只是为了让用户后续在 Kodi 内启用 Web Server、EventServer 或发现类功能时，不需要重建容器。

## 软件渲染

镜像内置软件渲染路径。设置 `KODI_RENDERER=software` 后，入口脚本会导出：

- `LIBGL_ALWAYS_SOFTWARE=1`
- `GALLIUM_DRIVER=llvmpipe`

Mesa 在容器内使用软件渲染。所选显示和音频后端仍需宿主机提供设备或套接字。

## docker run 示例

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

## 常见问题

- 如果本地或 CI 的自行构建太慢，可以临时把 `KODI_BUILD_BINARY_ADDONS=0`。
- 如果 X11 报权限或授权错误，先确认是否执行了 `xhost +local:docker`，并检查 `XAUTHORITY` 是否指向当前会话的 Xauthority 文件。
- 如果 PulseAudio 或 PipeWire 无法连接，确认 `LOCAL_UID/GID` 与宿主机当前用户一致，并且 `HOST_XDG_RUNTIME_DIR` 指向正确的运行时目录，例如 `/run/user/1000` 或 `/run/user/0`。
- 黑屏时运行 `grep . /sys/class/drm/card*-*/status` 和 `docker compose logs kodi`。检查显示器是否连接、桌面合成器是否占用显卡。需要本地输入时，再检查 `/dev/input` 和 `/run/udev`。
- 如果硬件渲染异常，先试 `KODI_RENDERER=software`，把 GPU 驱动问题和显示后端问题分开排查。

## CI 与发布

- 本地可离线运行 `python3 -B -m unittest discover -s tests -v` 和 `python3 -B .github/scripts/render_release_matrix.py --check`。CI 还会检查 shell 脚本、两个 Dockerfile 和 Compose。PR 会使用缓存构建关闭二进制插件编译的 amd64 测试镜像。
- 推送到 `main` 时，按[版本映射](.github/kodi-release-map.json)中的 `stable_kodi_version` 在每个原生架构上各编译一次 Kodi。完整的 amd64 镜像通过启动检查后，发布通用版双架构标签 `main` 和 `latest`。
- 电视版使用同次构建中匹配架构的通用镜像 digest。`tv` 要求 amd64 成功，arm64 完整构建成功后也一同发布。可用 `docker buildx imagetools inspect ghcr.io/smallmain/kodi-docker:tv` 查看实际平台。
- 每日任务检查 Kodi 上游版本，更新编号发布记录和中英文 README。自动发布和 `v*` 标签构建只写入对应的 `X.Y.Z` 镜像标签。

## 参考来源

- [Kodi 官方最新 release API](https://api.github.com/repos/xbmc/xbmc/releases/latest)
- [Kodi Debian/Ubuntu 构建指南](https://raw.githubusercontent.com/xbmc/xbmc/master/docs/README.Ubuntu.md)
- [Kodi Linux 构建指南](https://raw.githubusercontent.com/xbmc/xbmc/master/docs/README.Linux.md)

## 许可证

仓库脚本使用 [MIT 许可证](LICENSE)。Kodi、[UxPlay](https://github.com/FDH2/UxPlay)、插件和其他随附软件保留各自的许可证。
