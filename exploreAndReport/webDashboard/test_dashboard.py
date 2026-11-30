#!/usr/bin/env python3
"""Zero-dependency automated test suite for the Arduino Alvik Web Dashboard.

Built on Roni Bandini — Arduino Alvik Experiments (https://github.com/ronibandini/Alvik), MIT License.

Run from anywhere with Python 3:
    python exploreAndReport/webDashboard/test_dashboard.py -v
"""

import binascii
import json
import os
import select
import shutil
import subprocess
import sys
import threading
import time
import types
import unittest
import urllib.error
import urllib.request

WEB_DIR = os.path.dirname(os.path.abspath(__file__))
if WEB_DIR not in sys.path:
    sys.path.insert(0, WEB_DIR)

import mock_alvik_server  # noqa: E402


class TestMockAlvikServerHTTP(unittest.TestCase):
    """End-to-end HTTP/JSON tests against the desktop MockAlvikHTTPServer."""

    @classmethod
    def setUpClass(cls):
        cls.robot = mock_alvik_server.SimulatedAlvik("127.0.0.1", 0)
        cls.stop_event = threading.Event()

        def sim_loop():
            while not cls.stop_event.is_set():
                cls.robot.step(0.05)
                time.sleep(0.05)

        cls.sim_thread = threading.Thread(target=sim_loop, daemon=True)
        cls.sim_thread.start()

        cls.server = mock_alvik_server.MockAlvikHTTPServer(
            ("127.0.0.1", 0), mock_alvik_server.AlvikRequestHandler, cls.robot
        )
        port = cls.server.server_address[1]
        cls.robot.wifi["ip"] = f"127.0.0.1:{port}"
        cls.base_url = f"http://127.0.0.1:{port}"

        cls.srv_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.srv_thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.stop_event.set()
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self._req("POST", "/api/stop", {})
        self._req("POST", "/api/reset", {})
        self._req(
            "POST",
            "/api/config",
            {
                "safe_distance": 15,
                "explore_speed": 30,
                "manual_speed": 35,
                "report_interval": 15,
            },
        )

    def _req(self, method, path, body=None, raw_bytes=None):
        if raw_bytes is not None:
            data = raw_bytes
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
        else:
            data = None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(
            self.base_url + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                return resp.status, hdrs, resp.read()
        except urllib.error.HTTPError as exc:
            try:
                hdrs = {k.lower(): v for k, v in exc.headers.items()}
                return exc.code, hdrs, exc.read()
            finally:
                exc.close()

    def test_static_assets_served(self):
        expected = [
            ("/", "text/html", b"ALVIK"),
            ("/index.html", "text/html", b"app.js"),
            ("/styles.css", "text/css", b"--bg:"),
            ("/app.js", "application/javascript", b"MAX_RADAR_CM"),
        ]
        for path, ctype, marker in expected:
            st, hdrs, body = self._req("GET", path)
            self.assertEqual(st, 200, path)
            self.assertIn(ctype, hdrs.get("content-type", ""), path)
            self.assertIn(marker, body, path)

    def test_cors_and_private_network_preflight(self):
        st, hdrs, _ = self._req("OPTIONS", "/api/telemetry")
        self.assertEqual(st, 204)
        self.assertEqual(hdrs.get("access-control-allow-origin"), "*")
        self.assertEqual(hdrs.get("access-control-allow-private-network"), "true")
        self.assertIn("POST", hdrs.get("access-control-allow-methods", ""))

    def test_telemetry_schema(self):
        st, hdrs, raw = self._req("GET", "/api/telemetry")
        self.assertEqual(st, 200)
        self.assertEqual(hdrs.get("cache-control"), "no-cache")
        data = json.loads(raw.decode("utf-8"))
        for key in (
            "mode",
            "moving",
            "battery",
            "color",
            "distance",
            "line",
            "elapsed",
            "turns",
            "illuminator",
            "leds",
            "config",
            "wifi",
            "uptime",
            "events",
        ):
            self.assertIn(key, data)
        for zone in ("left", "center_left", "center", "center_right", "right"):
            self.assertIn(zone, data["distance"])
        for ir in ("left", "center", "right"):
            self.assertIn(ir, data["line"])

    def test_mode_transitions_and_validation(self):
        for target in ("explore", "manual", "idle"):
            st, _, raw = self._req("POST", "/api/mode", {"mode": target})
            self.assertEqual(st, 200)
            self.assertEqual(json.loads(raw)["mode"], target)
            telem = json.loads(self._req("GET", "/api/telemetry")[2])
            self.assertEqual(telem["mode"], target)

        st, _, _ = self._req("POST", "/api/mode", {"mode": "turbo"})
        self.assertEqual(st, 400)

    def test_drive_actions_raw_wheels_and_rotate(self):
        cases = [
            ({"action": "forward", "speed": 40, "duration_ms": 900}, "forward"),
            ({"action": "backward", "speed": 30, "duration_ms": 900}, "backward"),
            ({"action": "left", "speed": 30, "duration_ms": 900}, "turning"),
            ({"action": "right", "speed": 30, "duration_ms": 900}, "turning"),
            ({"left": 25, "right": 25, "duration_ms": 900}, "forward"),
            ({"action": "stop"}, "stopped"),
        ]
        for payload, expected_moving in cases:
            st, _, raw = self._req("POST", "/api/drive", payload)
            self.assertEqual(st, 200, payload)
            self.assertEqual(json.loads(raw)["moving"], expected_moving, payload)

        before = json.loads(self._req("GET", "/api/telemetry")[2])["turns"]
        st, _, raw = self._req("POST", "/api/drive", {"action": "rotate", "angle": 90})
        res = json.loads(raw)
        self.assertEqual(st, 200)
        self.assertEqual(res["moving"], "stopped")
        self.assertEqual(res["turns"], before + 1)

    def test_leds_config_clamping_reset_and_stop(self):
        st, _, _ = self._req(
            "POST",
            "/api/leds",
            {"left": [1, 0, 1], "right": [0, 1, 1], "illuminator": True},
        )
        self.assertEqual(st, 200)
        telem = json.loads(self._req("GET", "/api/telemetry")[2])
        self.assertEqual(telem["leds"], {"left": [1, 0, 1], "right": [0, 1, 1]})
        self.assertTrue(telem["illuminator"])

        st, _, _ = self._req("POST", "/api/leds", {"left": [1, 0]})
        self.assertEqual(st, 400)

        st, _, raw = self._req(
            "POST",
            "/api/config",
            {
                "safe_distance": 999,
                "explore_speed": 1,
                "manual_speed": 500,
                "report_interval": 0,
            },
        )
        self.assertEqual(st, 200)
        self.assertEqual(
            json.loads(raw)["config"],
            {
                "safe_distance": 80,
                "explore_speed": 10,
                "manual_speed": 80,
                "report_interval": 2,
            },
        )

        st, _, _ = self._req("POST", "/api/reset", {})
        self.assertEqual(st, 200)
        telem = json.loads(self._req("GET", "/api/telemetry")[2])
        self.assertEqual(telem["turns"], 0)
        self.assertEqual(telem["elapsed"], 0.0)

        st, _, _ = self._req("POST", "/api/stop", {})
        self.assertEqual(st, 200)
        telem = json.loads(self._req("GET", "/api/telemetry")[2])
        self.assertEqual(telem["mode"], "idle")
        self.assertEqual(telem["moving"], "stopped")
        self.assertFalse(telem["illuminator"])
        self.assertEqual(telem["leds"], {"left": [0, 0, 0], "right": [0, 0, 0]})

    def test_malformed_json_and_404(self):
        st, _, _ = self._req("POST", "/api/config", raw_bytes=b"{not-json")
        self.assertEqual(st, 400)
        st, _, _ = self._req("GET", "/api/does-not-exist")
        self.assertEqual(st, 404)


class _DummyLed:
    def __init__(self):
        self.color = (0, 0, 0)

    def set_color(self, r, g, b):
        self.color = (r, g, b)


class _DummyAlvik:
    def __init__(self):
        self.left_led = _DummyLed()
        self.right_led = _DummyLed()
        self.wheels = (0, 0)
        self.braked = 0
        self.illuminator = False
        self.dist = (40.0, 42.0, 45.0, 43.0, 41.0)
        self.line = (120, 140, 110)
        self.battery = 88
        self.color = "ORANGE"
        self.ok = False
        self.cancel = False
        self.rotations = []

    def begin(self):
        return None

    def brake(self):
        self.braked += 1
        self.wheels = (0, 0)

    def stop(self):
        self.brake()

    def get_battery_charge(self):
        return self.battery

    def get_color_label(self):
        return self.color

    def get_distance(self):
        return self.dist

    def get_line_sensors(self):
        return self.line

    def get_touch_ok(self):
        return self.ok

    def get_touch_cancel(self):
        return self.cancel

    def rotate(self, deg, unit):
        self.rotations.append((deg, unit))

    def set_illuminator(self, state):
        self.illuminator = bool(state)

    def set_wheels_speed(self, left, right):
        self.wheels = (left, right)


class _FakeSocket:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.sent = bytearray()
        self.closed = False

    def settimeout(self, _timeout):
        return None

    def recv(self, size):
        if not self.chunks:
            return b""
        chunk = self.chunks.pop(0)
        if len(chunk) > size:
            self.chunks.insert(0, chunk[size:])
            return chunk[:size]
        return chunk

    def send(self, data):
        self.sent.extend(data)
        return len(data)

    def close(self):
        self.closed = True


class TestMicroPythonFirmware(unittest.TestCase):
    """Unit tests for alvik_dashboard_server.py using stubbed MicroPython modules."""

    @classmethod
    def setUpClass(cls):
        cls._fake_now = [1000]
        cls._orig_modules = {
            k: sys.modules.get(k) for k in ("ubinascii", "network", "arduino_alvik")
        }
        cls._orig_time_attrs = {
            k: getattr(time, k, None)
            for k in ("ticks_ms", "ticks_diff", "ticks_add", "sleep_ms")
        }
        cls._orig_poll = getattr(select, "poll", None)

        time.ticks_ms = lambda: cls._fake_now[0]
        time.ticks_diff = lambda a, b: a - b
        time.ticks_add = lambda a, b: a + b
        time.sleep_ms = lambda _ms: None
        if not hasattr(select, "poll"):
            select.poll = lambda: None

        ubinascii = types.ModuleType("ubinascii")

        def _hexlify(raw, sep=None):
            h = binascii.hexlify(raw)
            if sep is None:
                return h
            s = h.decode()
            return sep.join(s[i : i + 2] for i in range(0, len(s), 2)).encode()

        ubinascii.hexlify = _hexlify
        sys.modules["ubinascii"] = ubinascii

        network = types.ModuleType("network")
        network.STA_IF = 0
        network.AP_IF = 1
        network.AUTH_WPA_WPA2_PSK = 3

        class _DummyWLAN:
            def __init__(self, _mode):
                self._active = False

            def active(self, val=None):
                if val is not None:
                    self._active = val
                return self._active

            def isconnected(self):
                return False

            def connect(self, *_args):
                return None

            def config(self, *args, **_kwargs):
                if args and args[0] == "mac":
                    return b"\xaa\xbb\xcc\xdd\xee\xff"
                return None

            def ifconfig(self):
                return ("192.168.4.1", "255.255.255.0", "192.168.4.1", "192.168.4.1")

        network.WLAN = _DummyWLAN
        sys.modules["network"] = network

        arduino_alvik = types.ModuleType("arduino_alvik")
        arduino_alvik.ArduinoAlvik = _DummyAlvik
        sys.modules["arduino_alvik"] = arduino_alvik

        import alvik_dashboard_server

        cls.srv = alvik_dashboard_server

    @classmethod
    def tearDownClass(cls):
        for name, mod in cls._orig_modules.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod
        for attr, orig in cls._orig_time_attrs.items():
            if orig is None:
                if hasattr(time, attr):
                    delattr(time, attr)
            else:
                setattr(time, attr, orig)
        if cls._orig_poll is None and hasattr(select, "poll"):
            delattr(select, "poll")
        elif cls._orig_poll is not None:
            select.poll = cls._orig_poll

    def setUp(self):
        self.__class__._fake_now[0] = 1000
        self.alvik = _DummyAlvik()
        self.wifi = self.srv.setup_wifi(self.alvik)
        self.ctrl = self.srv.AlvikController(self.alvik, self.wifi)

    def _run_http(self, chunks):
        sock = _FakeSocket(chunks)
        self.srv.handle_client(sock, self.ctrl)
        self.assertTrue(sock.closed)
        hdr, body = bytes(sock.sent).split(b"\r\n\r\n", 1)
        return hdr.decode("utf-8"), body

    def test_wifi_ap_setup_and_cors(self):
        self.assertEqual(self.wifi["mode"], "AP")
        self.assertEqual(self.wifi["ip"], "192.168.4.1")
        self.assertEqual(self.wifi["mac"], "aa:bb:cc:dd:ee:ff")

        hdr, _ = self._run_http([b"OPTIONS /api/telemetry HTTP/1.1\r\nHost: alvik\r\n\r\n"])
        self.assertIn("204 No Content", hdr)
        self.assertIn("Access-Control-Allow-Origin: *", hdr)
        self.assertIn("Access-Control-Allow-Private-Network: true", hdr)

    def test_split_packet_post_config_and_static_streaming(self):
        payload = json.dumps(
            {"safe_distance": 20, "explore_speed": 99, "report_interval": 5}
        ).encode("utf-8")
        req1 = (
            b"POST /api/config HTTP/1.1\r\nHost: alvik\r\nContent-Length: "
            + str(len(payload)).encode("utf-8")
            + b"\r\n\r\n"
            + payload[:10]
        )
        hdr, body = self._run_http([req1, payload[10:25], payload[25:]])
        self.assertIn("200 OK", hdr)
        cfg = json.loads(body.decode("utf-8"))["config"]
        self.assertEqual(cfg["safe_distance"], 20)
        self.assertEqual(cfg["explore_speed"], 70)
        self.assertEqual(cfg["report_interval"], 5)

        sock = _FakeSocket([])
        ok = self.srv.send_static_file(
            sock, os.path.join(WEB_DIR, "index.html"), "text/html; charset=utf-8"
        )
        self.assertTrue(ok)
        self.assertIn(b"ALVIK", bytes(sock.sent))

    def test_explore_obstacle_turn_report_and_watchdog(self):
        self.ctrl.update_config({"safe_distance": 20, "explore_speed": 40, "report_interval": 5})
        self.ctrl.start_explore(reset_session=True)
        self.__class__._fake_now[0] += 500
        self.ctrl.step()
        self.assertEqual(self.ctrl.moving, "forward")
        self.assertEqual(self.alvik.wheels, (40, 40))
        self.assertTrue(self.alvik.illuminator)

        self.alvik.dist = (40.0, 22.0, 12.0, 25.0, 41.0)
        self.__class__._fake_now[0] += 100
        self.ctrl.step()
        self.assertEqual(self.ctrl.turns, 1)
        self.assertEqual(self.ctrl.moving, "turning")
        self.assertEqual(self.alvik.left_led.color, (1, 0, 0))

        self.__class__._fake_now[0] += 5000
        self.ctrl.step()
        self.assertEqual(self.ctrl.explore_substate, "driving")
        self.assertTrue(any("Report:" in e["msg"] for e in self.ctrl.events))

        self.ctrl.drive_action("forward", speed=50, duration_ms=500)
        self.assertEqual(self.ctrl.mode, "manual")
        self.assertEqual(self.alvik.wheels, (50, 50))
        self.__class__._fake_now[0] += 600
        self.ctrl.step()
        self.assertEqual(self.ctrl.moving, "stopped")
        self.assertEqual(self.alvik.wheels, (0, 0))

    def test_touch_buttons_leds_and_telemetry_order(self):
        self.alvik.ok = True
        self.ctrl.step()
        self.assertEqual(self.ctrl.mode, "explore")
        self.alvik.ok = False
        self.alvik.cancel = True
        self.ctrl.step()
        self.assertEqual(self.ctrl.mode, "idle")
        self.assertEqual(self.ctrl.moving, "stopped")
        self.alvik.cancel = False

        self.alvik.dist = (11.1, 22.2, 33.3, 44.4, 55.5)
        self.ctrl.step()
        hdr, body = self._run_http([b"GET /api/telemetry HTTP/1.1\r\nHost: alvik\r\n\r\n"])
        self.assertIn("200 OK", hdr)
        telem = json.loads(body.decode("utf-8"))
        self.assertEqual(
            telem["distance"],
            {
                "left": 11.1,
                "center_left": 22.2,
                "center": 33.3,
                "center_right": 44.4,
                "right": 55.5,
            },
        )

        led_body = json.dumps({"left": [1, 0, 1], "illuminator": True}).encode("utf-8")
        hdr, _ = self._run_http(
            [
                b"POST /api/leds HTTP/1.1\r\nContent-Length: "
                + str(len(led_body)).encode("utf-8")
                + b"\r\n\r\n"
                + led_body
            ]
        )
        self.assertIn("200 OK", hdr)
        self.assertEqual(self.alvik.left_led.color, (1, 0, 1))
        self.assertTrue(self.alvik.illuminator)


class TestAssetsAndSyntax(unittest.TestCase):
    """Verifies required bundle files, offline script loading, and JS syntax."""

    def test_bundle_files_exist(self):
        required = (
            "alvik_dashboard_server.py",
            "index.html",
            "styles.css",
            "app.js",
            "mock_alvik_server.py",
            "Alvik_Explore_Report_Operators_Guide.pdf",
            "README.md",
        )
        for name in required:
            path = os.path.join(WEB_DIR, name)
            self.assertTrue(os.path.isfile(path), f"Missing required file: {name}")

    def test_index_html_uses_classic_script(self):
        with open(os.path.join(WEB_DIR, "index.html"), "r", encoding="utf-8") as fp:
            html = fp.read()
        self.assertIn('href="styles.css"', html)
        self.assertIn('<script src="app.js" defer></script>', html)
        self.assertNotIn('type="module"', html)

    def test_javascript_syntax_with_node(self):
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node is not installed on PATH")
        res = subprocess.run(
            [node_bin, "--check", os.path.join(WEB_DIR, "app.js")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
