# Arduino Alvik — Explore & Report Web Dashboard Server (MicroPython)
# Replaces ESP-NOW + TFT with a non-blocking Wi-Fi HTTP/JSON server
# for direct control and live telemetry in Chrome.
#
# Built on Roni Bandini — Arduino Alvik Experiments (https://github.com/ronibandini/Alvik), MIT License.

import gc
import json
import network
import os
import random
import select
import socket
import time
import ubinascii
from arduino_alvik import ArduinoAlvik

# ---------------------------------------------------------------------------
# Wi-Fi & Server Configuration
# ---------------------------------------------------------------------------
# Leave WIFI_SSID empty to start immediately in Access Point (hotspot) mode,
# or fill in your router credentials to join your local Wi-Fi (with automatic
# fallback to AP mode if connection fails).
WIFI_SSID = ""
WIFI_PASSWORD = ""

AP_SSID = "Alvik-Dashboard"
AP_PASSWORD = "alvik1234"  # Must be at least 8 characters for WPA2
HTTP_PORT = 80

DEFAULT_CONFIG = {
    "safe_distance": 15,    # cm (clamped 5..80)
    "explore_speed": 30,    # RPM (clamped 10..70)
    "manual_speed": 35,     # RPM (clamped 10..80)
    "report_interval": 15,  # seconds (clamped 2..120)
}

TURN_MS_PER_45_DEG = 450
MANUAL_WATCHDOG_DEFAULT_MS = 1200
MAX_EVENTS = 25
MAX_HTTP_HEADER_BYTES = 4096
MAX_HTTP_BODY_BYTES = 4096
EXPLORE_TURN_ANGLES = (-90, -45, 45, 90)

FALLBACK_HTML = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Alvik Dashboard</title>
<style>body{font-family:system-ui,sans-serif;background:#0b1020;color:#e2e8f0;padding:2rem;line-height:1.5}
code{background:#1e293b;padding:.15rem .4rem;border-radius:4px;color:#22d3ee}</style>
</head>
<body>
<h1>Arduino Alvik API Online</h1>
<p><code>alvik_dashboard_server.py</code> is running, but <code>index.html</code> was not found on the Alvik filesystem.</p>
<p>Upload <code>index.html</code>, <code>styles.css</code>, and <code>app.js</code> alongside this script, or open your local <code>index.html</code> in Chrome and connect to this robot's IP address.</p>
<p>Live telemetry endpoint: <a href="/api/telemetry" style="color:#22d3ee">/api/telemetry</a></p>
</body></html>"""


def clamp(val, low, high):
    if val < low:
        return low
    if val > high:
        return high
    return val


def format_mac(raw_mac):
    try:
        return ubinascii.hexlify(raw_mac, ":").decode()
    except TypeError:
        hex_str = ubinascii.hexlify(raw_mac).decode()
        return ":".join(hex_str[i:i + 2] for i in range(0, len(hex_str), 2))


def setup_wifi(alvik):
    """Connect to STA Wi-Fi if configured, otherwise start AP hotspot."""
    sta = network.WLAN(network.STA_IF)
    if WIFI_SSID:
        sta.active(True)
        sta.connect(WIFI_SSID, WIFI_PASSWORD)
        print("Connecting to Wi-Fi:", WIFI_SSID)
        deadline = time.ticks_add(time.ticks_ms(), 12000)
        led_on = False
        while not sta.isconnected() and time.ticks_diff(deadline, time.ticks_ms()) > 0:
            led_on = not led_on
            alvik.left_led.set_color(0, 0, 1 if led_on else 0)
            alvik.right_led.set_color(0, 0, 1 if led_on else 0)
            time.sleep_ms(250)

        if sta.isconnected():
            alvik.left_led.set_color(0, 1, 0)
            alvik.right_led.set_color(0, 1, 0)
            ip = sta.ifconfig()[0]
            mac = format_mac(sta.config("mac"))
            return {
                "mode": "STA",
                "ssid": WIFI_SSID,
                "ip": ip,
                "mac": mac,
                "_iface": sta,
            }
        print("STA connection timed out; falling back to AP mode.")
        sta.active(False)

    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    try:
        ap.config(
            ssid=AP_SSID,
            password=AP_PASSWORD,
            authmode=getattr(network, "AUTH_WPA_WPA2_PSK", 3),
        )
    except TypeError:
        ap.config(essid=AP_SSID, password=AP_PASSWORD)

    ip = ap.ifconfig()[0]
    mac = format_mac(ap.config("mac"))
    alvik.left_led.set_color(0, 0, 1)
    alvik.right_led.set_color(0, 0, 1)
    return {
        "mode": "AP",
        "ssid": AP_SSID,
        "ip": ip,
        "mac": mac,
        "_iface": ap,
    }


class AlvikController:
    """Manages Alvik sensors, non-blocking Explore/Manual motion, and state."""

    def __init__(self, alvik, wifi_info):
        self.alvik = alvik
        self.wifi = {
            "mode": wifi_info["mode"],
            "ssid": wifi_info["ssid"],
            "ip": wifi_info["ip"],
            "mac": wifi_info["mac"],
        }
        self._iface = wifi_info.get("_iface")
        self.config = dict(DEFAULT_CONFIG)

        now = time.ticks_ms()
        self.boot_ms = now
        self.explore_start_ms = None
        self.last_report_ms = now
        self.turn_end_ms = None
        self.manual_deadline_ms = None
        self.flash_end_ms = None

        self.mode = "idle"  # "idle", "explore", "manual"
        self.explore_substate = "driving"  # "driving", "turning"
        self.moving = "stopped"
        self.turns = 0
        self.elapsed = 0.0

        self.illuminator = False
        self.leds = {"left": [0, 0, 0], "right": [0, 0, 0]}

        self.battery = 0
        self.color = "UNKNOWN"
        self.distance = {
            "left": 0.0,
            "center_left": 0.0,
            "center": 0.0,
            "center_right": 0.0,
            "right": 0.0,
        }
        self.line = {"left": 0, "center": 0, "right": 0}

        self._prev_ok = False
        self._prev_cancel = False
        self._next_event_id = 1
        self.events = []

        self.set_leds(left=[0, 0, 0], right=[0, 0, 0], illuminator=False)
        self.add_event("Alvik ready (" + self.wifi["mode"] + " at " + self.wifi["ip"] + ")")

    def _current_time_s(self, now=None):
        if now is None:
            now = time.ticks_ms()
        if self.explore_start_ms is not None:
            return round(time.ticks_diff(now, self.explore_start_ms) / 1000.0, 1)
        return round(time.ticks_diff(now, self.boot_ms) / 1000.0, 1)

    def add_event(self, message, now=None):
        entry = {
            "id": self._next_event_id,
            "t": self._current_time_s(now),
            "msg": str(message),
        }
        self._next_event_id += 1
        self.events.append(entry)
        if len(self.events) > MAX_EVENTS:
            self.events.pop(0)

    def _normalize_rgb(self, rgb):
        return [
            1 if float(rgb[0]) > 0 else 0,
            1 if float(rgb[1]) > 0 else 0,
            1 if float(rgb[2]) > 0 else 0,
        ]

    def set_leds(self, left=None, right=None, illuminator=None):
        if left is not None:
            norm_l = self._normalize_rgb(left)
            self.leds["left"] = norm_l
            self.alvik.left_led.set_color(norm_l[0], norm_l[1], norm_l[2])
        if right is not None:
            norm_r = self._normalize_rgb(right)
            self.leds["right"] = norm_r
            self.alvik.right_led.set_color(norm_r[0], norm_r[1], norm_r[2])
        if illuminator is not None:
            state = bool(illuminator)
            self.illuminator = state
            self.alvik.set_illuminator(state)

    def set_both_leds(self, rgb):
        self.set_leds(left=rgb, right=rgb)

    def sample_sensors(self):
        try:
            self.battery = int(self.alvik.get_battery_charge())
        except Exception:
            pass

        try:
            self.color = str(self.alvik.get_color_label())
        except Exception:
            pass

        try:
            d_l, d_cl, d_c, d_cr, d_r = self.alvik.get_distance()
            self.distance = {
                "left": round(float(d_l), 1),
                "center_left": round(float(d_cl), 1),
                "center": round(float(d_c), 1),
                "center_right": round(float(d_cr), 1),
                "right": round(float(d_r), 1),
            }
        except Exception:
            pass

        try:
            l_ir, c_ir, r_ir = self.alvik.get_line_sensors()
            self.line = {
                "left": int(l_ir),
                "center": int(c_ir),
                "right": int(r_ir),
            }
        except Exception:
            pass

    def start_explore(self, reset_session=False):
        now = time.ticks_ms()
        if reset_session or self.explore_start_ms is None:
            self.turns = 0
            self.explore_start_ms = now
            self.elapsed = 0.0
        self.mode = "explore"
        self.explore_substate = "driving"
        self.manual_deadline_ms = None
        self.turn_end_ms = None
        self.last_report_ms = now
        self.set_leds(left=[0, 1, 0], right=[0, 1, 0], illuminator=True)
        self.add_event("Explore started", now)

    def set_mode(self, new_mode, reset_session=False):
        now = time.ticks_ms()
        if new_mode == "explore":
            self.start_explore(reset_session=reset_session)
            return

        self.alvik.brake()
        self.moving = "stopped"
        self.turn_end_ms = None
        self.manual_deadline_ms = None
        self.explore_substate = "driving"
        self.mode = new_mode

        if reset_session:
            self.turns = 0
            self.explore_start_ms = None
            self.elapsed = 0.0

        if new_mode == "manual":
            self.set_leds(left=[0, 0, 1], right=[0, 0, 1])
            self.add_event("Manual mode", now)
        else:
            self.set_leds(left=[0, 0, 0], right=[0, 0, 0], illuminator=False)
            self.add_event("Idle mode", now)

    def emergency_stop(self):
        now = time.ticks_ms()
        self.alvik.brake()
        self.mode = "idle"
        self.explore_substate = "driving"
        self.moving = "stopped"
        self.turn_end_ms = None
        self.manual_deadline_ms = None
        self.flash_end_ms = None
        self.set_leds(left=[0, 0, 0], right=[0, 0, 0], illuminator=False)
        self.add_event("Emergency stop", now)

    def reset_session(self):
        now = time.ticks_ms()
        self.turns = 0
        self.explore_start_ms = now if self.mode == "explore" else None
        self.last_report_ms = now
        self.elapsed = 0.0
        self.events = []
        self.add_event("Session reset", now)

    def drive_wheels(self, left_spd, right_spd, duration_ms=None):
        now = time.ticks_ms()
        left_spd = int(clamp(round(left_spd), -80, 80))
        right_spd = int(clamp(round(right_spd), -80, 80))
        if duration_ms is None:
            duration_ms = MANUAL_WATCHDOG_DEFAULT_MS
        duration_ms = int(clamp(int(duration_ms), 100, 5000))

        self.mode = "manual"
        self.explore_substate = "driving"
        self.turn_end_ms = None

        if left_spd == 0 and right_spd == 0:
            self.alvik.brake()
            self.moving = "stopped"
            self.manual_deadline_ms = None
            return

        self.alvik.set_wheels_speed(left_spd, right_spd)
        if left_spd > 0 and right_spd > 0:
            self.moving = "forward"
        elif left_spd < 0 and right_spd < 0:
            self.moving = "backward"
        else:
            self.moving = "turning"
        self.manual_deadline_ms = time.ticks_add(now, duration_ms)

    def drive_action(self, action, speed=None, angle=None, duration_ms=None):
        now = time.ticks_ms()
        spd = self.config["manual_speed"] if speed is None else float(speed)
        spd = clamp(spd, 10, 80)

        if action == "stop":
            self.drive_wheels(0, 0, duration_ms)
            return
        if action == "forward":
            self.drive_wheels(spd, spd, duration_ms)
            return
        if action == "backward":
            self.drive_wheels(-spd, -spd, duration_ms)
            return
        if action == "left":
            self.drive_wheels(-spd, spd, duration_ms)
            return
        if action == "right":
            self.drive_wheels(spd, -spd, duration_ms)
            return
        if action == "rotate":
            deg = 90 if angle is None else int(clamp(round(float(angle)), -360, 360))
            self.mode = "manual"
            self.explore_substate = "driving"
            self.turn_end_ms = None
            self.manual_deadline_ms = None
            self.alvik.brake()
            self.alvik.rotate(deg, "deg")
            self.alvik.brake()
            self.moving = "stopped"
            self.turns += 1
            self.add_event("Manual rotate {:+d} deg".format(deg), now)
            return
        raise ValueError("Unsupported action: " + str(action))

    def update_config(self, payload):
        updated = {}
        if "safe_distance" in payload:
            self.config["safe_distance"] = int(clamp(round(float(payload["safe_distance"])), 5, 80))
            updated["safe_distance"] = self.config["safe_distance"]
        if "explore_speed" in payload:
            self.config["explore_speed"] = int(clamp(round(float(payload["explore_speed"])), 10, 70))
            updated["explore_speed"] = self.config["explore_speed"]
        if "manual_speed" in payload:
            self.config["manual_speed"] = int(clamp(round(float(payload["manual_speed"])), 10, 80))
            updated["manual_speed"] = self.config["manual_speed"]
        if "report_interval" in payload:
            self.config["report_interval"] = int(clamp(round(float(payload["report_interval"])), 2, 120))
            updated["report_interval"] = self.config["report_interval"]
        if updated:
            self.add_event("Config updated")
        return self.config

    def _check_touch_buttons(self, now):
        try:
            ok_pressed = bool(self.alvik.get_touch_ok())
        except Exception:
            ok_pressed = False
        try:
            cancel_pressed = bool(self.alvik.get_touch_cancel())
        except Exception:
            cancel_pressed = False

        if cancel_pressed and not self._prev_cancel:
            self.emergency_stop()
        elif ok_pressed and not self._prev_ok:
            if self.mode != "explore":
                self.start_explore(reset_session=True)

        self._prev_ok = ok_pressed
        self._prev_cancel = cancel_pressed

    def step(self):
        now = time.ticks_ms()
        self._check_touch_buttons(now)
        self.sample_sensors()

        if self.explore_start_ms is not None and self.mode == "explore":
            self.elapsed = round(time.ticks_diff(now, self.explore_start_ms) / 1000.0, 1)

        if self.flash_end_ms is not None and time.ticks_diff(now, self.flash_end_ms) >= 0:
            self.flash_end_ms = None
            if self.mode == "explore":
                if self.explore_substate == "turning":
                    self.set_both_leds([1, 0, 0])
                else:
                    self.set_both_leds([0, 1, 0])

        if self.mode == "explore":
            if self.explore_substate == "turning":
                if self.turn_end_ms is not None and time.ticks_diff(now, self.turn_end_ms) >= 0:
                    self.alvik.brake()
                    self.explore_substate = "driving"
                    self.turn_end_ms = None
                    self.moving = "stopped"
                    self.set_leds(left=[0, 1, 0], right=[0, 1, 0], illuminator=True)
            else:
                center_dist = self.distance["center"]
                if center_dist > self.config["safe_distance"]:
                    spd = self.config["explore_speed"]
                    self.alvik.set_wheels_speed(spd, spd)
                    self.moving = "forward"
                    if not self.illuminator:
                        self.set_leds(illuminator=True)
                    if self.flash_end_ms is None and self.leds["left"] != [0, 1, 0]:
                        self.set_both_leds([0, 1, 0])
                else:
                    self.alvik.brake()
                    self.turns += 1
                    angle = EXPLORE_TURN_ANGLES[random.randint(0, len(EXPLORE_TURN_ANGLES) - 1)]
                    turn_spd = max(20, min(self.config["explore_speed"], 45))
                    if angle > 0:
                        self.alvik.set_wheels_speed(-turn_spd, turn_spd)
                    else:
                        self.alvik.set_wheels_speed(turn_spd, -turn_spd)
                    duration_ms = int(abs(angle) / 45 * TURN_MS_PER_45_DEG)
                    self.turn_end_ms = time.ticks_add(now, duration_ms)
                    self.explore_substate = "turning"
                    self.moving = "turning"
                    self.set_leds(left=[1, 0, 0], right=[1, 0, 0], illuminator=False)
                    self.add_event(
                        "Obstacle at {:.1f} cm -> turn {:+d} deg".format(center_dist, angle),
                        now,
                    )

            report_ms = self.config["report_interval"] * 1000
            if time.ticks_diff(now, self.last_report_ms) >= report_ms:
                self.last_report_ms = now
                self.set_both_leds([0, 1, 1])
                self.flash_end_ms = time.ticks_add(now, 400)
                self.add_event(
                    "Report: {}%, {}, {:.1f}s, {} turns".format(
                        self.battery, self.color, self.elapsed, self.turns
                    ),
                    now,
                )

        elif self.mode == "manual":
            if (
                self.moving != "stopped"
                and self.manual_deadline_ms is not None
                and time.ticks_diff(now, self.manual_deadline_ms) >= 0
            ):
                self.alvik.brake()
                self.moving = "stopped"
                self.manual_deadline_ms = None

    def build_telemetry(self):
        now = time.ticks_ms()
        return {
            "mode": self.mode,
            "moving": self.moving,
            "battery": self.battery,
            "color": self.color,
            "distance": self.distance,
            "line": self.line,
            "elapsed": self.elapsed,
            "turns": self.turns,
            "illuminator": self.illuminator,
            "leds": self.leds,
            "config": self.config,
            "wifi": self.wifi,
            "uptime": round(time.ticks_diff(now, self.boot_ms) / 1000.0, 1),
            "events": self.events,
        }


# ---------------------------------------------------------------------------
# HTTP Parsing, CORS, Static Asset Streaming & JSON Routing
# ---------------------------------------------------------------------------
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}

STATUS_TEXT = {
    200: "OK",
    204: "No Content",
    400: "Bad Request",
    404: "Not Found",
    405: "Method Not Allowed",
    500: "Internal Server Error",
}


def build_headers(status_code, content_type=None, content_length=None, is_api=False):
    reason = STATUS_TEXT.get(status_code, "OK")
    lines = [
        "HTTP/1.1 {} {}".format(status_code, reason),
        "Connection: close",
        "Access-Control-Allow-Origin: *",
        "Access-Control-Allow-Methods: GET, POST, OPTIONS",
        "Access-Control-Allow-Headers: Content-Type",
        "Access-Control-Allow-Private-Network: true",
    ]
    if is_api:
        lines.append("Cache-Control: no-cache")
    if content_type:
        lines.append("Content-Type: " + content_type)
    if content_length is not None:
        lines.append("Content-Length: " + str(content_length))
    return ("\r\n".join(lines) + "\r\n\r\n").encode("utf-8")


def send_all(conn, data):
    view = memoryview(data)
    sent = 0
    total = len(data)
    while sent < total:
        n = conn.send(view[sent:])
        if not n:
            raise OSError("Socket send returned 0")
        sent += n


def send_json(conn, status_code, payload):
    body = json.dumps(payload).encode("utf-8")
    headers = build_headers(
        status_code,
        content_type="application/json; charset=utf-8",
        content_length=len(body),
        is_api=True,
    )
    send_all(conn, headers)
    send_all(conn, body)


def send_static_file(conn, filename, content_type):
    try:
        size = os.stat(filename)[6]
        headers = build_headers(200, content_type=content_type, content_length=size)
        send_all(conn, headers)
        with open(filename, "rb") as fp:
            while True:
                chunk = fp.read(1024)
                if not chunk:
                    break
                send_all(conn, chunk)
        return True
    except OSError:
        return False


def read_http_request(conn):
    """Read HTTP request headers and complete body using Content-Length."""
    buf = b""
    header_end = -1
    while header_end == -1:
        chunk = conn.recv(1024)
        if not chunk:
            break
        buf += chunk
        header_end = buf.find(b"\r\n\r\n")
        if len(buf) > MAX_HTTP_HEADER_BYTES and header_end == -1:
            return None, None, b"", "Headers too large"

    if header_end == -1:
        return None, None, b"", "Incomplete HTTP request"

    header_bytes = buf[:header_end]
    body = buf[header_end + 4:]

    try:
        header_text = header_bytes.decode("utf-8")
    except Exception:
        return None, None, b"", "Invalid header encoding"

    lines = header_text.split("\r\n")
    if not lines:
        return None, None, b"", "Empty request line"

    parts = lines[0].split(" ")
    if len(parts) < 2:
        return None, None, b"", "Malformed request line"

    method = parts[0].upper()
    raw_path = parts[1]
    path = raw_path.split("?", 1)[0]

    content_length = 0
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            if k.strip().lower() == "content-length":
                try:
                    content_length = int(v.strip())
                except ValueError:
                    return None, None, b"", "Invalid Content-Length"
                break

    if content_length < 0 or content_length > MAX_HTTP_BODY_BYTES:
        return None, None, b"", "Body size out of range"

    while len(body) < content_length:
        needed = content_length - len(body)
        chunk = conn.recv(min(1024, needed))
        if not chunk:
            break
        body += chunk

    if len(body) > content_length and content_length > 0:
        body = body[:content_length]

    return method, path, body, None


def parse_json_body(body):
    if not body:
        return {}
    return json.loads(body.decode("utf-8"))


def handle_client(conn, controller):
    try:
        conn.settimeout(0.5)
        method, path, body, err = read_http_request(conn)
        if err:
            if err != "Incomplete HTTP request":
                send_json(conn, 400, {"ok": False, "error": err})
            return

        if method == "OPTIONS":
            send_all(conn, build_headers(204, is_api=path.startswith("/api/")))
            return

        if method == "GET" and path in STATIC_FILES:
            filename, ctype = STATIC_FILES[path]
            if send_static_file(conn, filename, ctype):
                return
            if path in ("/", "/index.html"):
                fb = FALLBACK_HTML.encode("utf-8")
                send_all(conn, build_headers(200, "text/html; charset=utf-8", len(fb)))
                send_all(conn, fb)
                return
            send_json(conn, 404, {"ok": False, "error": "Asset not found: " + filename})
            return

        if method == "GET" and path == "/api/telemetry":
            send_json(conn, 200, controller.build_telemetry())
            return

        if method == "POST" and path.startswith("/api/"):
            try:
                data = parse_json_body(body)
            except Exception as exc:
                send_json(conn, 400, {"ok": False, "error": "Invalid JSON: " + str(exc)})
                return

            if not isinstance(data, dict):
                send_json(conn, 400, {"ok": False, "error": "JSON body must be an object"})
                return

            if path == "/api/mode":
                new_mode = data.get("mode")
                if new_mode not in ("explore", "manual", "idle"):
                    send_json(conn, 400, {"ok": False, "error": "mode must be explore, manual, or idle"})
                    return
                controller.set_mode(new_mode, reset_session=bool(data.get("reset", False)))
                send_json(conn, 200, {"ok": True, "mode": controller.mode})
                return

            if path == "/api/drive":
                duration_ms = data.get("duration_ms")
                if "left" in data and "right" in data:
                    try:
                        l_spd = float(data["left"])
                        r_spd = float(data["right"])
                    except Exception:
                        send_json(conn, 400, {"ok": False, "error": "Invalid wheel speeds"})
                        return
                    controller.drive_wheels(l_spd, r_spd, duration_ms=duration_ms)
                    send_json(conn, 200, {"ok": True, "moving": controller.moving})
                    return

                action = data.get("action")
                if not action:
                    send_json(conn, 400, {"ok": False, "error": "Provide action or left/right speeds"})
                    return
                try:
                    controller.drive_action(
                        action,
                        speed=data.get("speed"),
                        angle=data.get("angle"),
                        duration_ms=duration_ms,
                    )
                except ValueError as exc:
                    send_json(conn, 400, {"ok": False, "error": str(exc)})
                    return
                send_json(conn, 200, {"ok": True, "moving": controller.moving, "turns": controller.turns})
                return

            if path == "/api/leds":
                left = data.get("left")
                right = data.get("right")
                illuminator = data.get("illuminator")
                try:
                    if left is not None and len(left) != 3:
                        raise ValueError("left must have 3 elements")
                    if right is not None and len(right) != 3:
                        raise ValueError("right must have 3 elements")
                    controller.set_leds(left=left, right=right, illuminator=illuminator)
                except Exception as exc:
                    send_json(conn, 400, {"ok": False, "error": str(exc)})
                    return
                send_json(conn, 200, {"ok": True, "leds": controller.leds, "illuminator": controller.illuminator})
                return

            if path == "/api/config":
                try:
                    cfg = controller.update_config(data)
                except Exception as exc:
                    send_json(conn, 400, {"ok": False, "error": str(exc)})
                    return
                send_json(conn, 200, {"ok": True, "config": cfg})
                return

            if path == "/api/reset":
                controller.reset_session()
                send_json(conn, 200, {"ok": True})
                return

            if path == "/api/stop":
                controller.emergency_stop()
                send_json(conn, 200, {"ok": True})
                return

        send_json(conn, 404, {"ok": False, "error": "Route not found"})
    except Exception as exc:
        try:
            send_json(conn, 500, {"ok": False, "error": str(exc)})
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def create_server_socket(port=HTTP_PORT):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", port))
    srv.listen(5)
    return srv


def run():
    alvik = ArduinoAlvik()
    alvik.begin()

    wifi_info = setup_wifi(alvik)
    controller = AlvikController(alvik, wifi_info)

    srv = create_server_socket(HTTP_PORT)
    poller = select.poll()
    poller.register(srv, select.POLLIN)

    print("==========================================")
    print("Arduino Alvik Web Dashboard Server Ready")
    print("Wi-Fi Mode :", wifi_info["mode"])
    print("SSID       :", wifi_info["ssid"])
    print("MAC        :", wifi_info["mac"])
    print("Open URL   : http://" + wifi_info["ip"] + "/")
    print("==========================================")

    last_gc_ms = time.ticks_ms()

    try:
        while True:
            events = poller.poll(20)
            if events:
                for _ in range(3):
                    try:
                        srv.settimeout(0)
                        conn, _addr = srv.accept()
                    except OSError:
                        break
                    finally:
                        try:
                            srv.settimeout(None)
                        except Exception:
                            pass
                    handle_client(conn, controller)

            controller.step()

            now = time.ticks_ms()
            if time.ticks_diff(now, last_gc_ms) >= 5000:
                gc.collect()
                last_gc_ms = now
    except KeyboardInterrupt:
        print("Shutting down Alvik Dashboard Server...")
    finally:
        try:
            alvik.stop()
        except Exception:
            pass
        try:
            srv.close()
        except Exception:
            pass


if __name__ == "__main__":
    run()
