"""Offline tests using synthetic settings, XML and player processes."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "tv/runtime"
BUILD = ROOT / "tv/build"
sys.path.insert(0, str(RUNTIME))
from tv_config import configure, remote_settings


def load(path):
    loader = SourceFileLoader(path.stem, str(path))
    module = module_from_spec(spec_from_loader(path.stem, loader))
    loader.exec_module(module)
    return module


session = load(RUNTIME / "tv-session")
remote = load(RUNTIME / "lan-remote")
estuary = load(BUILD / "estuary.py")
USER = {"LOCAL_UID": "1000", "LOCAL_GID": "1001"}
LAN = {"KODI_REMOTE_IP": "192.168.50.20", "KODI_REMOTE_CIDR": "192.168.50.0/24"}


class SettingsTests(unittest.TestCase):
    def test_fresh_profile(self):
        env = USER.copy()
        configure(env)
        self.assertEqual(env["TV_AIRPLAY"], "0")
        self.assertFalse(env.get("TV_INTERFACE"))
        self.assertIsNone(remote_settings(env))
        self.assertEqual(env["TV_VIDEO_DECODER"], "avdec_h264")
        sample = dict(line.split("=", 1) for line in (ROOT / "tv/env.example").read_text().splitlines()
                      if line and not line.startswith("#"))
        configure(sample)
        self.assertIsNone(remote_settings(sample))
        self.assertEqual(sample["TV_AIRPLAY"], "0")
        self.assertEqual(sample["TV_INTERFACE"], "")
        compose = (ROOT / "compose.tv.yaml").read_text()
        self.assertTrue(all("${" + name + ":-" in compose for name in sample))
        for flag in ("privileged:", "cap_add:", "/run/dbus", "ports:", "/media"):
            self.assertNotIn(flag, compose)

    def test_invalid_settings(self):
        for change in (
            {"LOCAL_UID": "0"}, {"LOCAL_GID": "00"}, {"TV_AIRPLAY": "1"},
            {"TV_INITIAL_VOLUME": "101"}, {"TV_INITIAL_VOLUME": "-3"}, {"TV_AIRPLAY_SYNC": "other"},
            {"TV_AIRPLAY_LATENCY": "invalid"},
            {"TV_AIRPLAY_PORT": "65534"}, {"TV_INTERFACE": "eth0,eth1"},
            {"TV_MDNS_HOST": "a\npublish-addresses=yes"}, {"TV_CONNECTOR": "../other"},
            {"TV_VIDEO_DECODER": "fakesink ! filesrc"}, {"TV_AUDIO_DEVICE": "a ! b"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                configure({**USER, **change})

    def test_airplay_pipeline(self):
        env = dict(USER, TV_AIRPLAY="1", TV_INTERFACE="eth0", TV_MDNS_HOST="tv-1",
                   TV_NAME="客厅 TV", TV_VIDEO_DECODER="vah264dec", TV_DRM_DRIVER="i915",
                   TV_ALSA_CARD="0", TV_AUDIO_DEVICE="hdmi:CARD=0,DEV=0")
        configure(env)
        self.assertEqual(env["ALSA_CARD"], "0")
        with patch.dict(os.environ, env, clear=True), patch.object(session, "device_id", return_value="test"):
            args = session.receiver_command("42")
        self.assertIn("客厅 TV", args)
        self.assertIn("vah264dec", args)
        self.assertEqual(args[args.index("-vol") + 1], "0.3")
        self.assertEqual(args[args.index("-vsync") + 1], "-vc")
        self.assertIn("leaky=downstream", args[args.index("-vc") + 1])
        self.assertIn("max-size-buffers=30", args[args.index("-vc") + 1])
        self.assertIn("driver-name=i915 connector-id=42", args[args.index("-vs") + 1])
        self.assertTrue(args[args.index("-as") + 1].endswith("device=hdmi:CARD=0,DEV=0"))
        self.assertIn("buffer-time=80000 latency-time=10000", args[args.index("-as") + 1])

    def test_airplay_faster_resume_keeps_clock_sync(self):
        env = dict(USER, TV_AIRPLAY_LATENCY="low", TV_VIDEO_DECODER="vah264dec")
        configure(env)
        with patch.dict(os.environ, env, clear=True), patch.object(session, "device_id", return_value="test"):
            args = session.receiver_command("7")
        self.assertIn("buffer-time=40000 latency-time=5000 discont-wait=0", args[args.index("-as") + 1])
        self.assertEqual(args[args.index("-vsync") + 1], "-vc")
        self.assertIn("max-size-buffers=30", args[args.index("-vc") + 1])
        self.assertIn("vah264dec", args)

    def test_airplay_low_latency_and_initial_volume(self):
        env = dict(USER, TV_AIRPLAY_SYNC="off", TV_INITIAL_VOLUME="47")
        configure(env)
        with patch.dict(os.environ, env, clear=True), patch.object(session, "device_id", return_value="test"):
            args = session.receiver_command("7")
        self.assertEqual(args[args.index("-vol") + 1], "0.47")
        self.assertEqual(args[args.index("-vsync") + 1], "no")

    def test_audio_only_notice(self):
        template = (RUNTIME / "audio-screen.svg").read_text()
        with (patch.dict(os.environ, {"TV_NAME": "Room & TV"}, clear=True),
              patch.object(Path, "read_text", return_value=template),
              patch.object(session.ET, "parse", side_effect=FileNotFoundError)):
            svg = session.audio_screen()
        self.assertIn("Room & TV", "".join(ET.fromstring(svg).itertext()))

    def test_remote_fails_closed(self):
        for ip, network in (
            ("", "10.0.0.0/24"), ("10.0.0.1", ""), ("0.0.0.0", "0.0.0.0/0"),
            ("192.168.50.1", "0.0.0.0/0"), ("10.0.0.1", "10.1.0.0/24"),
            ("10.0.0.0", "10.0.0.0/24"), ("10.0.0.255", "10.0.0.0/24"),
            ("127.0.0.1", "127.0.0.0/8"), ("::1", "::/0"),
        ):
            with self.subTest(ip=ip, network=network), self.assertRaises(ValueError):
                remote_settings({"KODI_REMOTE_IP": ip, "KODI_REMOTE_CIDR": network})

    def test_peer_and_event_filter(self):
        _, network = remote_settings(LAN)
        for peer in ("192.168.50.0", "192.168.50.255", "192.168.51.2", "127.0.0.1"):
            self.assertFalse(remote.permitted(peer, network))
        output = Mock()
        listeners = Mock()
        listeners.owns.return_value = False
        events = remote.Events(output, network, listeners)
        data = b"XBMC" + bytes(28)
        events.datagram_received(data, ("192.168.51.3", 1234))
        for packet in (b"XBMC", bytes(32), data + bytes(1024)):
            events.datagram_received(packet, ("192.168.50.3", 1234))
        listeners.owns.assert_not_called()
        events.datagram_received(data, ("192.168.50.3", 1234))
        output.send.assert_not_called()
        listeners.owns.return_value = True
        events.datagram_received(data, ("192.168.50.3", 1234))
        output.send.assert_called_once_with(data)

    def test_only_forward_to_current_kodi_sockets(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            proc = Path(directory)
            (proc / "net").mkdir()
            (proc / "fd").mkdir()
            for table, port, state in (("tcp", 8080, "0A"), ("udp", 9777, "07")):
                with self.subTest(table=table):
                    (proc / "net" / table).write_text(
                        f"0: 0100007F:{port:04X} 00000000:0000 {state} 0:0 0:0 0 1000 0 1234\n"
                        f"1: 00000000:{port:04X} 00000000:0000 {state} 0:0 0:0 0 1000 0 5678\n")
                    listeners = remote.KodiListeners(proc)
                    fd = proc / "fd" / str(port)
                    fd.touch()
                    with patch.object(remote.os, "readlink", return_value="socket:[5678]"):
                        self.assertFalse(listeners.owns(port))
                    with patch.object(remote.os, "readlink", return_value="socket:[1234]"):
                        self.assertTrue(listeners.owns(port))
                    with patch.object(remote.os, "readlink", side_effect=FileNotFoundError):
                        self.assertFalse(listeners.owns(port))


class HandoffTests(unittest.TestCase):
    def test_wait_for_both_renderers(self):
        env = dict(USER, **LAN, TV_AIRPLAY="1", TV_INTERFACE="eth0")
        configure(env)
        log = []
        selector = Mock()
        handlers = {}

        def launch(command, **kwargs):
            name = Path(command[0]).name
            if name == "kodi.bin":
                self.assertEqual(kwargs["env"]["LD_LIBRARY_PATH"], "/opt/kodi-discovery")
            log.append("start " + name)
            process = Mock()
            process.poll.return_value = None
            process.terminate.side_effect = lambda: log.append("stop " + name)
            return process

        def register(sig, handler):
            handlers[sig] = handler

        def requests():
            for kind, event in (("VIDEO", b"+"), ("AUDIO", b"+"), ("VIDEO", b"-"), ("AUDIO", b"-")):
                key = Mock(data=kind)
                key.fileobj.recv.return_value = event
                log.append(event.decode() + kind)
                yield [(key, None)]
                if event == b"+":
                    key.fileobj.sendall.assert_called_once_with(b"+")
            handlers[session.signal.SIGTERM](None, None)
            yield []

        selector.select.side_effect = requests()
        with (patch.dict(os.environ, env, clear=True),
              patch.object(session.os, "geteuid", return_value=1000),
              patch.object(session.os, "umask"),
              patch.object(session.signal, "signal", side_effect=register),
              patch.object(session, "note"),
              patch.object(session, "start_receiver", side_effect=lambda *args: launch(["uxplay"])),
              patch.object(session, "connected_output", return_value="5"),
              patch.object(session.selectors, "DefaultSelector", return_value=selector),
              patch.object(session.time, "monotonic", side_effect=iter(range(20))),
              patch.object(session.subprocess, "Popen", side_effect=launch)):
            session.main()
        self.assertEqual(log, [
            "start uxplay", "start kodi.bin", "start lan-remote", "+VIDEO",
            "stop lan-remote", "stop kodi.bin", "+AUDIO", "-VIDEO", "-AUDIO",
            "start kodi.bin", "start lan-remote", "stop lan-remote", "stop uxplay", "stop kodi.bin",
        ])


class BuildTests(unittest.TestCase):
    def test_estuary_changes_only_default_text_filenames(self):
        xml = """<fonts><fontset id="Default">
          <font><name>title</name><filename>NotoSans-Bold.ttf</filename><size>26</size><style>bold</style></font>
          <font><filename>Roboto-Regular.ttf</filename></font>
          <font><filename>NotoMono-Regular.ttf</filename></font>
          <font><filename>monochrome-icons.ttf</filename></font>
          <font><name>Icons</name><filename>Roboto-Regular.ttf</filename></font>
          <font><filename>Weather.ttf</filename></font>
          </fontset><fontset id="Arial"><font><filename>Roboto-Regular.ttf</filename></font></fontset></fonts>"""
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path = Path(directory) / "Font.xml"
            path.write_text(xml)
            self.assertEqual(estuary.patch_fonts(path), 3)
            expected = ET.fromstring(xml)
            for item in expected.findall("./fontset[@id='Default']/font/filename")[:3]:
                item.text = "arial.ttf"
            self.assertEqual(ET.tostring(ET.parse(path).getroot()), ET.tostring(expected))

    def test_addons_and_pins(self):
        addons = (BUILD / "tv-addons.txt").read_text().split()
        self.assertEqual(len(addons), 76)
        self.assertEqual(len(set(addons)), 76)
        self.assertTrue({"inputstream.ffmpegdirect", "audiodecoder.openmpt"} <= set(addons))
        version = json.loads((ROOT / ".github/kodi-release-map.json").read_text())["stable_kodi_version"]
        dockerfile = (ROOT / "Dockerfile.tv").read_text()
        self.assertIn("= " + version + ";", dockerfile)
        self.assertNotIn(".tar", dockerfile)
        for line in dockerfile.splitlines():
            if line.startswith("ADD "):
                self.assertRegex(line, r"^ADD https://github\.com/[\w./-]+\.git#[a-f0-9]{40} ")

    def test_python_syntax(self):
        ET.parse(RUNTIME / "audio-screen.svg")
        for path in [*BUILD.glob("*.py"), *RUNTIME.glob("*")]:
            if path.is_file() and path.suffix not in {".conf", ".svg"}:
                compile(path.read_text(), str(path), "exec")
