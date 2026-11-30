# Arduino Alvik — Explore & Report Web Dashboard (Chrome)

A self-contained JavaScript dashboard and matching MicroPython HTTP/JSON firmware that replaces the FireBeetle 2 ESP32 + ST7789 TFT receiver (`exploreAndReport.ino` / `icon.h`) and ESP-NOW link with direct Wi-Fi control and telemetry in **Google Chrome**.

- **Printable PDF Guide:** [Alvik_Explore_Report_Operators_Guide.pdf](Alvik_Explore_Report_Operators_Guide.pdf) (architecture, safety, LED guide, 13-step verification checklist, troubleshooting)
- **Automated Test Suite:** [test_dashboard.py](test_dashboard.py) (standard-library `unittest` suite covering HTTP API, MicroPython firmware, and frontend assets)

All original files in `exploreAndReport/` (`exploreReport.py`, `exploreAndReport.ino`, `icon.h`) remain untouched.

## Original vs. Web Dashboard

| Feature | Original (`exploreAndReport/`) | Web Dashboard (`exploreAndReport/webDashboard/`) |
| --- | --- | --- |
| Receiver hardware | FireBeetle 2 ESP32 + 320×240 TFT | Any PC/tablet/phone running Chrome |
| Transport | ESP-NOW (unidirectional CSV) | Wi-Fi HTTP/JSON (bidirectional, AP or STA) |
| Telemetry shown | Battery, floor color, elapsed time, turns | All 4 KPIs + 5-zone ToF radar, 3 IR sensors, live chart, LEDs, Wi-Fi status, CSV log |
| Control | Physical `OK` button only | Start/Stop Explore, Manual D-pad, WASD/Arrows, rotations, LEDs, live speed & safety tuning |

---

## Quick Start (3 Ways)

### 1. Instant Browser Demo (No Hardware or Server Needed)
1. Open [index.html](index.html) directly in Chrome (`file:///.../exploreAndReport/webDashboard/index.html`).
2. Click **Demo Mode** in the header bar.
3. Try **Start Explore**, **WASD / Arrow keys**, rotations, LED swatches, sliders, and **Export CSV**.

### 2. Local Python Mock Server (Test Full HTTP/JSON Flow)
Requires Python 3 (standard library only):

```bash
cd exploreAndReport/webDashboard
python mock_alvik_server.py
```

Open `http://127.0.0.1:8080/` in Chrome (auto-connects on load). Use `--host 0.0.0.0 --port 8080` if connecting from another device on your LAN.

### 3. Deploy on Arduino Alvik
Using **Arduino Lab for MicroPython** connected to your Alvik over USB-C:

1. **Choose Wi-Fi mode** in [alvik_dashboard_server.py](alvik_dashboard_server.py):
   - **AP Hotspot (default):** Leave `WIFI_SSID = ""`. Alvik creates a Wi-Fi network named `Alvik-Dashboard` (password `alvik1234`) and serves at `http://192.168.4.1/`.
   - **Join Home/Lab Wi-Fi (STA):** Set `WIFI_SSID` and `WIFI_PASSWORD` at the top of `alvik_dashboard_server.py`. If STA fails after 12 seconds, it automatically falls back to AP mode.
2. **Upload files to Alvik flash (`/`)**:
   - Upload `alvik_dashboard_server.py`.
   - Optionally also upload `index.html`, `styles.css`, and `app.js` so Alvik serves the full dashboard directly at `http://<ip>/` (zero internet access required). If you skip uploading the frontend assets, open your local `index.html` in Chrome and point **Robot URL** to `http://<ip>`.
3. **Run it**:
   - Run `alvik_dashboard_server.py` directly in Arduino Lab and check the Serial REPL for the printed IP address, **or** auto-start on boot by putting this in `main.py`:
     ```python
     import alvik_dashboard_server
     alvik_dashboard_server.run()
     ```
4. **Open in Chrome**:
   - Connect your computer to `Alvik-Dashboard` (in AP mode) or the same Wi-Fi network (in STA mode) and open `http://192.168.4.1/` (or the printed STA IP).
   - You can still press Alvik's physical **OK** touch button to start Explore mode or **Cancel (X)** for an immediate emergency stop.

---

## Running the Automated Tests

No external Python packages (`pip install`) are required. From the repository root or `exploreAndReport/webDashboard/`, run:

```bash
python test_dashboard.py -v
```

This verifies:
- **`TestMockAlvikServerHTTP`**: Real loopback HTTP/JSON requests (`GET` static assets, `OPTIONS` CORS/Private-Network headers, `/api/telemetry`, `/api/mode`, `/api/drive`, `/api/leds`, `/api/config` clamping, `/api/reset`, `/api/stop`, and error handling).
- **`TestMicroPythonFirmware`**: Unit tests of `alvik_dashboard_server.py` against stubbed MicroPython modules (`arduino_alvik`, `network`, `ubinascii`, `time.ticks_*`) covering AP Wi-Fi setup, split-packet TCP `Content-Length` reassembly, Explore obstacle turns & reports, manual drive watchdog, touch buttons, and 5-zone distance ordering.
- **`TestAssetsAndSyntax`**: Presence of all required bundle files, offline classic `<script>` loading in `index.html`, and `node --check app.js` syntax validation (if Node.js is installed).

---

## Keyboard Shortcuts

| Key | Action |
| --- | --- |
| `W` / `ArrowUp` | Drive forward (hold) |
| `S` / `ArrowDown` | Drive backward (hold) |
| `A` / `ArrowLeft` | Turn left in place (hold) |
| `D` / `ArrowRight` | Turn right in place (hold) |
| `Space` / `Escape` | Emergency Stop |
| `E` | Toggle Explore / Idle |

---

## REST API Endpoints

All `/api/*` endpoints include `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Private-Network: true` CORS headers.

| Method | Path | Request Body / Notes | Response |
| --- | --- | --- | --- |
| `GET` | `/` | Serves `index.html` (or inline fallback) | HTML |
| `GET` | `/api/telemetry` | Live state snapshot (`mode`, `moving`, `battery`, `color`, `distance`, `line`, `elapsed`, `turns`, `illuminator`, `leds`, `config`, `wifi`, `uptime`, `events`) | JSON |
| `POST` | `/api/mode` | `{"mode": "explore" \| "manual" \| "idle", "reset": false}` | `{"ok": true, "mode": ...}` |
| `POST` | `/api/drive` | `{"action": "forward" \| "backward" \| "left" \| "right" \| "stop" \| "rotate", "speed": 35, "angle": 90, "duration_ms": 900}` or `{"left": 20, "right": 20, "duration_ms": 900}` | `{"ok": true, "moving": ...}` |
| `POST` | `/api/leds` | `{"left": [r,g,b], "right": [r,g,b], "illuminator": true}` (channels `0` or `1`) | `{"ok": true, "leds": ..., "illuminator": ...}` |
| `POST` | `/api/config` | Any subset of `safe_distance` (`5..80`), `explore_speed` (`10..70`), `manual_speed` (`10..80`), `report_interval` (`2..120`) | `{"ok": true, "config": ...}` |
| `POST` | `/api/reset` | Resets `turns`, `elapsed`, and event log | `{"ok": true}` |
| `POST` | `/api/stop` | Emergency brake, switches to `idle`, turns LEDs & illuminator off | `{"ok": true}` |
| `OPTIONS` | `/*` | Preflight CORS / Private Network Access | `204 No Content` |

---

## Attribution & License

This web dashboard extension builds directly on the original **Explore and Report** experiment created by **Roni Bandini** (`@RoniBandini`, Copyright © 2024 Roni Bandini) in **[Arduino Alvik Experiments](https://github.com/ronibandini/Alvik)** under the **MIT License** (see the root [LICENSE](../../LICENSE) file).

Original *Explore and Report* resources by Roni Bandini:
- **Repository:** https://github.com/ronibandini/Alvik
- **Medium Article:** [Arduino Alvik: explorar y reportar a pantalla remota](https://bandini.medium.com/explorar-y-reportar-con-arduino-alvik-b48b54f4e73c)
- **DFRobot Tutorial:** [Remote info display for Arduino Alvik Robot](https://community.dfrobot.com/makelog-314384.html)
- **Video Demo:** [Exploración con Arduino Alvik — YouTube](https://www.youtube.com/watch?v=IJTo_KIfSOI)
