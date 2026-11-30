#!/usr/bin/env python3
"""Desktop simulator for the Arduino Alvik Explore & Report Web Dashboard.

Built on Roni Bandini — Arduino Alvik Experiments (https://github.com/ronibandini/Alvik), MIT License.

Serves the static dashboard files (index.html, styles.css, app.js) and exposes
the exact same HTTP/JSON API as alvik_dashboard_server.py so the Chrome
dashboard can be exercised without physical robot hardware.
"""

import argparse
import json
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

STATIC_TYPES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}

FLOOR_COLORS = ["WHITE", "LIGHT GREY", "ORANGE", "BLUE", "GREEN", "YELLOW"]


def clamp(val, low, high):
    return max(low, min(high, val))


class SimulatedAlvik:
    """Thread-safe Alvik kinematics and sensor simulator."""

    def __init__(self, host, port):
        self.lock = threading.Lock()
        self.boot_time = time.monotonic()
        self.explore_start = None
        self.last_report = self.boot_time
        self.turn_until = 0.0
        self.manual_deadline = None

        self.mode = "idle"
        self.moving = "stopped"
        self.battery = 92.0
        self.color_idx = 0
        self.center_cm = 56.0
        self.distance = {
            "left": 50.0,
            "center_left": 54.0,
            "center": 56.0,
            "center_right": 55.0,
            "right": 49.0,
        }
        self.line = {"left": 115, "center": 130, "right": 118}
        self.elapsed = 0.0
        self.turns = 0
        self.illuminator = False
        self.leds = {"left": [0, 0, 0], "right": [0, 0, 0]}
        self.config = {
            "safe_distance": 15,
            "explore_speed": 30,
            "manual_speed": 35,
            "report_interval": 15,
        }
        self.wifi = {
            "mode": "MOCK",
            "ssid": "Local-Simulator",
            "ip": f"{host}:{port}",
            "mac": "02:41:4c:56:49:4b",
        }
        self._next_event_id = 1
        self.events = []
        self._add_event(f"Mock Alvik server ready at http://{host}:{port}/")

    def _current_t(self):
        now = time.monotonic()
        if self.explore_start is not None:
            return round(now - self.explore_start, 1)
        return round(now - self.boot_time, 1)

    def _add_event(self, msg):
        self.events.append({"id": self._next_event_id, "t": self._current_t(), "msg": str(msg)})
        self._next_event_id += 1
        if len(self.events) > 25:
            self.events.pop(0)

    def step(self, dt=0.1):
        with self.lock:
            now = time.monotonic()
            drain = 0.004 if self.moving == "stopped" else 0.025
            self.battery = max(10.0, self.battery - drain * dt)

            if self.mode == "explore":
                if self.explore_start is None:
                    self.explore_start = now
                self.elapsed = round(now - self.explore_start, 1)

                if now < self.turn_until:
                    self.moving = "turning"
                    self.center_cm = min(76.0, self.center_cm + 22.0 * dt)
                else:
                    if self.moving == "turning":
                        self.leds = {"left": [0, 1, 0], "right": [0, 1, 0]}
                        self.illuminator = True
                    self.moving = "forward"
                    self.center_cm = max(
                        5.0,
                        self.center_cm - (self.config["explore_speed"] * 0.25 * dt) + random.uniform(-0.5, 0.4),
                    )
                    if self.center_cm <= self.config["safe_distance"]:
                        ang = random.choice([-90, -45, 45, 90])
                        self.turns += 1
                        self.moving = "turning"
                        self.turn_until = now + (abs(ang) / 45.0) * 0.45
                        self.leds = {"left": [1, 0, 0], "right": [1, 0, 0]}
                        self.illuminator = False
                        self._add_event(f"Obstacle at {self.center_cm:.1f} cm -> turn {ang:+d} deg")

                if random.random() < 0.04:
                    self.color_idx = (self.color_idx + 1) % len(FLOOR_COLORS)

                if now - self.last_report >= self.config["report_interval"]:
                    self.last_report = now
                    self._add_event(
                        f"Report: {int(round(self.battery))}%, {FLOOR_COLORS[self.color_idx]}, "
                        f"{self.elapsed:.1f}s, {self.turns} turns"
                    )

            elif self.mode == "manual":
                if self.moving != "stopped" and self.manual_deadline is not None and now >= self.manual_deadline:
                    self.moving = "stopped"
                    self.manual_deadline = None
                if self.moving == "forward":
                    self.center_cm = max(5.0, self.center_cm - 14.0 * dt)
                elif self.moving == "backward":
                    self.center_cm = min(78.0, self.center_cm + 14.0 * dt)
                elif self.moving == "turning":
                    self.center_cm = clamp(self.center_cm + random.uniform(-3.0, 4.0) * dt, 8.0, 78.0)

            base = self.center_cm
            self.distance = {
                "left": round(clamp(base - 4.0 + random.uniform(-1.5, 1.5), 4.0, 80.0), 1),
                "center_left": round(clamp(base - 1.0 + random.uniform(-1.0, 1.0), 4.0, 80.0), 1),
                "center": round(clamp(base, 4.0, 80.0), 1),
                "center_right": round(clamp(base + 1.0 + random.uniform(-1.0, 1.0), 4.0, 80.0), 1),
                "right": round(clamp(base - 3.0 + random.uniform(-1.5, 1.5), 4.0, 80.0), 1),
            }
            self.line = {
                "left": random.randint(105, 145),
                "center": random.randint(110, 160),
                "right": random.randint(105, 145),
            }

    def telemetry(self):
        with self.lock:
            now = time.monotonic()
            return {
                "mode": self.mode,
                "moving": self.moving,
                "battery": int(round(self.battery)),
                "color": FLOOR_COLORS[self.color_idx],
                "distance": dict(self.distance),
                "line": dict(self.line),
                "elapsed": self.elapsed,
                "turns": self.turns,
                "illuminator": self.illuminator,
                "leds": {"left": list(self.leds["left"]), "right": list(self.leds["right"])},
                "config": dict(self.config),
                "wifi": dict(self.wifi),
                "uptime": round(now - self.boot_time, 1),
                "events": list(self.events),
            }

    def set_mode(self, mode, reset_session=False):
        with self.lock:
            now = time.monotonic()
            if mode not in ("explore", "manual", "idle"):
                raise ValueError("mode must be explore, manual, or idle")
            self.mode = mode
            self.manual_deadline = None
            self.turn_until = 0.0
            if mode == "explore":
                if reset_session or self.explore_start is None:
                    self.explore_start = now
                    self.turns = 0
                    self.elapsed = 0.0
                self.last_report = now
                self.moving = "forward"
                self.leds = {"left": [0, 1, 0], "right": [0, 1, 0]}
                self.illuminator = True
                self._add_event("Explore started")
            elif mode == "manual":
                if reset_session:
                    self.turns = 0
                    self.explore_start = None
                    self.elapsed = 0.0
                self.moving = "stopped"
                self.leds = {"left": [0, 0, 1], "right": [0, 0, 1]}
                self._add_event("Manual mode")
            else:
                if reset_session:
                    self.turns = 0
                    self.explore_start = None
                    self.elapsed = 0.0
                self.moving = "stopped"
                self.leds = {"left": [0, 0, 0], "right": [0, 0, 0]}
                self.illuminator = False
                self._add_event("Idle mode")
            return self.mode

    def drive(self, data):
        with self.lock:
            now = time.monotonic()
            dur_ms = clamp(int(data.get("duration_ms") or 1200), 100, 5000)
            self.mode = "manual"
            self.turn_until = 0.0

            if "left" in data and "right" in data:
                l_spd = clamp(float(data["left"]), -80, 80)
                r_spd = clamp(float(data["right"]), -80, 80)
                if l_spd == 0 and r_spd == 0:
                    self.moving = "stopped"
                    self.manual_deadline = None
                elif l_spd > 0 and r_spd > 0:
                    self.moving = "forward"
                    self.manual_deadline = now + dur_ms / 1000.0
                elif l_spd < 0 and r_spd < 0:
                    self.moving = "backward"
                    self.manual_deadline = now + dur_ms / 1000.0
                else:
                    self.moving = "turning"
                    self.manual_deadline = now + dur_ms / 1000.0
                return {"ok": True, "moving": self.moving}

            action = data.get("action")
            if action == "stop":
                self.moving = "stopped"
                self.manual_deadline = None
            elif action == "forward":
                self.moving = "forward"
                self.manual_deadline = now + dur_ms / 1000.0
            elif action == "backward":
                self.moving = "backward"
                self.manual_deadline = now + dur_ms / 1000.0
            elif action in ("left", "right"):
                self.moving = "turning"
                self.manual_deadline = now + dur_ms / 1000.0
            elif action == "rotate":
                deg = int(clamp(round(float(data.get("angle", 90))), -360, 360))
                self.moving = "stopped"
                self.manual_deadline = None
                self.turns += 1
                self.center_cm = clamp(self.center_cm + 10.0, 12.0, 76.0)
                self._add_event(f"Manual rotate {deg:+d} deg")
            else:
                raise ValueError(f"Unsupported action: {action}")
            return {"ok": True, "moving": self.moving, "turns": self.turns}

    def set_leds(self, data):
        with self.lock:
            for side in ("left", "right"):
                if side in data and data[side] is not None:
                    rgb = data[side]
                    if len(rgb) != 3:
                        raise ValueError(f"{side} must have 3 elements")
                    self.leds[side] = [1 if float(c) > 0 else 0 for c in rgb]
            if "illuminator" in data and data["illuminator"] is not None:
                self.illuminator = bool(data["illuminator"])
            return {"ok": True, "leds": self.leds, "illuminator": self.illuminator}

    def update_config(self, data):
        with self.lock:
            changed = False
            if "safe_distance" in data:
                self.config["safe_distance"] = int(clamp(round(float(data["safe_distance"])), 5, 80))
                changed = True
            if "explore_speed" in data:
                self.config["explore_speed"] = int(clamp(round(float(data["explore_speed"])), 10, 70))
                changed = True
            if "manual_speed" in data:
                self.config["manual_speed"] = int(clamp(round(float(data["manual_speed"])), 10, 80))
                changed = True
            if "report_interval" in data:
                self.config["report_interval"] = int(clamp(round(float(data["report_interval"])), 2, 120))
                changed = True
            if changed:
                self._add_event("Config updated")
            return dict(self.config)

    def reset_session(self):
        with self.lock:
            now = time.monotonic()
            self.turns = 0
            self.explore_start = now if self.mode == "explore" else None
            self.last_report = now
            self.elapsed = 0.0
            self.events = []
            self._add_event("Session reset")

    def emergency_stop(self):
        with self.lock:
            self.mode = "idle"
            self.moving = "stopped"
            self.turn_until = 0.0
            self.manual_deadline = None
            self.illuminator = False
            self.leds = {"left": [0, 0, 0], "right": [0, 0, 0]}
            self._add_event("Emergency stop")


class AlvikRequestHandler(BaseHTTPRequestHandler):
    robot: SimulatedAlvik = None  # bound dynamically via server subclass

    def log_message(self, format, *args):
        return

    def _send_cors_headers(self, is_api=False):
        self.send_header("Connection", "close")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        if is_api:
            self.send_header("Cache-Control", "no-cache")

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers(is_api=True)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        path = urlparse(self.path).path
        self.send_response(204)
        self._send_cors_headers(is_api=path.startswith("/api/"))
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path in STATIC_TYPES:
            filename, ctype = STATIC_TYPES[path]
            fpath = os.path.join(BASE_DIR, filename)
            if not os.path.isfile(fpath):
                self._send_json(404, {"ok": False, "error": f"Missing file: {filename}"})
                return
            with open(fpath, "rb") as fp:
                data = fp.read()
            self.send_response(200)
            self._send_cors_headers(is_api=False)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/telemetry":
            self._send_json(200, self.server.robot.telemetry())
            return

        self._send_json(404, {"ok": False, "error": "Route not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/"):
            self._send_json(404, {"ok": False, "error": "Route not found"})
            return

        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return

        if not isinstance(data, dict):
            self._send_json(400, {"ok": False, "error": "JSON body must be an object"})
            return

        try:
            if path == "/api/mode":
                mode = self.server.robot.set_mode(
                    data.get("mode"), reset_session=bool(data.get("reset", False))
                )
                self._send_json(200, {"ok": True, "mode": mode})
                return
            if path == "/api/drive":
                self._send_json(200, self.server.robot.drive(data))
                return
            if path == "/api/leds":
                self._send_json(200, self.server.robot.set_leds(data))
                return
            if path == "/api/config":
                cfg = self.server.robot.update_config(data)
                self._send_json(200, {"ok": True, "config": cfg})
                return
            if path == "/api/reset":
                self.server.robot.reset_session()
                self._send_json(200, {"ok": True})
                return
            if path == "/api/stop":
                self.server.robot.emergency_stop()
                self._send_json(200, {"ok": True})
                return
        except (ValueError, TypeError) as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        self._send_json(404, {"ok": False, "error": "Route not found"})


class MockAlvikHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address, handler_class, robot):
        self.robot = robot
        super().__init__(server_address, handler_class)


def main():
    parser = argparse.ArgumentParser(description="Mock Arduino Alvik Dashboard HTTP Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="HTTP port (default: 8080)")
    args = parser.parse_args()

    robot = SimulatedAlvik(args.host, args.port)
    stop_event = threading.Event()

    def sim_loop():
        while not stop_event.is_set():
            robot.step(0.1)
            time.sleep(0.1)

    sim_thread = threading.Thread(target=sim_loop, daemon=True)
    sim_thread.start()

    server = MockAlvikHTTPServer((args.host, args.port), AlvikRequestHandler, robot)
    print(f"Mock Alvik Dashboard running at http://{args.host}:{args.port}/")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping mock server...")
    finally:
        stop_event.set()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
