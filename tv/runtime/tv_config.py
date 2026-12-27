"""Validate TV settings before starting daemons or opening sockets."""
import ipaddress
import re

DEFAULTS = {
    "TV_NAME": "Kodi TV",
    "TV_AIRPLAY": "0",
    "TV_INITIAL_VOLUME": "30",
    "TV_AIRPLAY_SYNC": "bounded",
    "TV_AIRPLAY_LATENCY": "normal",
    "TV_AIRPLAY_PORT": "7200",
    "TV_MDNS_HOST": "kodi-tv",
    "TV_VIDEO_DECODER": "avdec_h264",
    "TV_AUDIO_DEVICE": "default",
}

LAN_RANGES = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def remote_settings(env):
    ip, cidr = env.get("KODI_REMOTE_IP"), env.get("KODI_REMOTE_CIDR")
    if not ip and not cidr:
        return None
    if not ip or not cidr or "/" not in cidr:
        raise ValueError("Set both KODI_REMOTE_IP and KODI_REMOTE_CIDR to enable forwarding")
    address = ipaddress.IPv4Address(ip)
    network = ipaddress.IPv4Network(cidr)
    if not any(network.subnet_of(lan) for lan in LAN_RANGES):
        raise ValueError("KODI_REMOTE_CIDR must be a private IPv4 LAN subnet")
    if not network.network_address < address < network.broadcast_address:
        raise ValueError("KODI_REMOTE_IP must be a usable host in KODI_REMOTE_CIDR")
    return address, network


def configure(env):
    for name, default in DEFAULTS.items():
        env.setdefault(name, default)
    for name in ("LOCAL_UID", "LOCAL_GID"):
        if not re.fullmatch(r"[1-9][0-9]*", env.get(name, "")):
            raise ValueError(f"{name} must be a positive non-root ID")
    remote_settings(env)
    if env.get("TV_ALSA_CARD"):
        env["ALSA_CARD"] = env["TV_ALSA_CARD"]
    patterns = {
        "TV_CONNECTOR": r"card[0-9]+-HDMI-A-[0-9]+",
        "TV_INTERFACE": r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}",
        "TV_MDNS_HOST": r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",
        "TV_AIRPLAY": r"[01]",
        "TV_INITIAL_VOLUME": r"(?:100|[1-9]?[0-9])",
        "TV_AIRPLAY_SYNC": r"bounded|off",
        "TV_AIRPLAY_LATENCY": r"normal|low",
        "TV_DRM_DRIVER": r"[A-Za-z0-9_-]+",
        "TV_VIDEO_DECODER": r"[A-Za-z0-9_]+",
        "TV_ALSA_CARD": r"[A-Za-z0-9_-]+",
        "TV_AUDIO_DEVICE": r"[A-Za-z0-9_.,=:+-]+",
    }
    for name, pattern in patterns.items():
        value = env.get(name, "")
        if (value or name in DEFAULTS) and not re.fullmatch(pattern, value):
            raise ValueError(f"Invalid {name}")
    if env["TV_AIRPLAY"] == "1" and not env.get("TV_INTERFACE"):
        raise ValueError("TV_AIRPLAY=1 requires TV_INTERFACE for mDNS")
    port = env["TV_AIRPLAY_PORT"]
    if not port.isdecimal() or not 1024 <= int(port) <= 65533:
        raise ValueError("TV_AIRPLAY_PORT must be in 1024..65533")
    name = env["TV_NAME"]
    if not name.strip() or name.startswith("-") or not name.isprintable() or len(name.encode()) > 50:
        raise ValueError("TV_NAME must be a printable name of up to 50 UTF-8 bytes")
