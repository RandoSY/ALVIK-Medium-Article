# From ESP-NOW & Tiny TFTs to a Chrome Mission-Control Dashboard: Extending Arduino Alvik with Google Gemini 4 Neon (XHigh)

*How we took an existing 3rd-party Arduino Alvik community experiment, kept the original code intact, and turned it into a live Wi-Fi Chrome dashboard, simulator, and 6-page Operator’s Guide — in a single collaborative session.*

---

If you own an **Arduino Alvik**, you probably fell in love with the same thing I did: it packs an absurd amount of robotics hardware into a palm-sized footprint. Inside that compact frame sit **two processors** — an **Arduino Nano ESP32 (ESP32-S3)** running your MicroPython or Arduino sketches, paired with an **STM32 Arm Cortex-M4 core** handling low-level motor encoders, a 5-zone Time-of-Flight (VL53L7CX) distance array, a floor RGB color sensor, 3 infrared line sensors, 7 capacitive touch buttons, and dual RGB LEDs.

Better yet, the Arduino Alvik ecosystem has an incredible 3rd-party maker community building open-source experiments on top of it — like **Roni Bandini’s** MIT-licensed [*Arduino Alvik Experiments*](https://github.com/ronibandini/Alvik) repository, which collects everything from computer vision with Edge Impulse to wireless self-charging prototypes.

One of my favorite projects in that collection is **[`exploreAndReport/`](https://bandini.medium.com/explorar-y-reportar-con-arduino-alvik-b48b54f4e73c)**: Alvik roams autonomously avoiding obstacles while beaming telemetry every 15 seconds over **ESP-NOW** to a companion **FireBeetle 2 ESP32** wired to a 320×240 TFT screen.

It’s a clever build — **unless you don’t happen to have a spare FireBeetle 2 and SPI TFT display sitting on your desk**, or you want to steer the robot manually, tune speeds on the fly, and export telemetry logs right from your laptop.

So I asked **Google Gemini 4 Neon (XHigh)** a simple question:

> *"Can you generate a JavaScript dashboard to replace the ESP32 Arduino code and control/communicate with the robot that way for Chrome?"*

What happened next showed just how fast, reliable, and genuinely fun AI-assisted robotics development has become when you build thoughtfully on top of existing open-source hardware and community code.

---

## Step 1: Inspecting Before Replacing (And Catching Subtle Bugs Early)

Instead of blindly generating boilerplate, Gemini started by reading the entire repository — every MicroPython file, Arduino sketch, and README — mapping out every `ArduinoAlvik` API call used across the codebase (`get_distance()`, `get_color_label()`, `get_line_sensors()`, `get_battery_charge()`, `set_wheels_speed()`, `rotate()`, `set_illuminator()`, and touch buttons).

Even before writing a line of new code, that inspection uncovered several subtle real-world gotchas hiding in the original `exploreAndReport/` files:

1. **A broken MAC placeholder literal:** `exploreReport.py` had `peer = b'\x00\x00\x0\x00\x00\x00'` (missing a digit in `\x0`), plus `espnow.add_peer()` was called before activating `network.WLAN(network.STA_IF)`.
2. **Blocking callback risk on the ESP32 receiver:** `exploreAndReport.ino` copied all 512 bytes of the struct regardless of packet length and ran SPI TFT drawing + `delay(500)` directly inside the ESP-NOW `OnDataRecv` interrupt callback.
3. **Swapped RGB LED channels & missing cancel check:** `'green'` was sending `(1, 1, 0)` (yellow), `'blue'` was sending `(0, 1, 1)` (cyan), and the main loop used `while True:` instead of checking Alvik’s physical `Cancel (X)` button.
4. **Left-to-right distance unpacking:** `get_distance()` returns five ToF zones; unpacking them cleanly as `(left, center_left, center, center_right, right)` makes a 5-beam visual radar trivial to build.

Just as importantly, we made an explicit architectural choice to **leave all original files in `exploreAndReport/` completely untouched** and place the new browser-powered stack in its own clean subfolder: `exploreAndReport/webDashboard/`.

---

## Step 2: Choosing the Right Transport for Chrome

Here’s the catch with replacing an ESP32 receiver with a web browser: **Google Chrome cannot speak raw ESP-NOW packets.**

Gemini walked through the practical alternatives for talking directly to Alvik’s Nano ESP32:

- **Wi-Fi (HTTP / JSON server on Alvik):** Wireless, zero cables, works directly in Chrome on desktop or phone, and supports either joining your router (**STA mode**) or broadcasting Alvik’s own Wi-Fi hotspot (**AP mode**).
- **Web Bluetooth (BLE):** Wireless with no Wi-Fi config, but requires a custom GATT service and HTTPS/localhost secure context restrictions.
- **Web Serial (USB-C):** Great on the bench, unusable once Alvik is roaming across the floor.

**Wi-Fi HTTP/JSON** was the clear winner. By serving `index.html`, `styles.css`, and `app.js` directly from Alvik’s flash filesystem over port 80 — with zero external CDNs or npm build steps — you can literally walk into a classroom, lab, or living room with **no internet connection**, connect your laptop or phone to the `Alvik-Dashboard` Wi-Fi hotspot, open `http://192.168.4.1/` in Chrome, and start driving.

---

## Step 3: Touring the Chrome Mission-Control Dashboard

Once the backend (`alvik_dashboard_server.py`) and zero-dependency frontend (`index.html`, `styles.css`, `app.js`) came together, the difference compared to a tiny static TFT readout was night and day.

![Full Chrome Mission-Control Dashboard running Explore mode](images/01_dashboard_explore_live.png)
*The full Chrome dashboard running autonomous Explore mode at a 200 ms poll rate: live KPI strip, 5-zone ToF radar, tactile controls, LED & speed tuning, rolling telemetry chart, and timestamped Event Log.*

### 1. The Original TFT Telemetry — Elevated
At the top of the screen, four high-contrast KPI cards replace everything the old 320×240 screen showed — and add live visual context:
- **Battery %** with color-coded progress bar (green ≥ 50%, amber 25–49%, red < 25%).
- **Floor Color** with a live CSS color swatch mapped from Alvik’s `get_color_label()` output (`WHITE`, `LIGHT GREY`, `ORANGE`, `BLUE`, `GREEN`, etc.).
- **Elapsed Time** (`MM:SS` plus tenth-second precision).
- **Turns & State** showing total avoidance/manual rotations alongside live `EXPLORE` / `MANUAL` / `IDLE` and motion pills.

### 2. Live 5-Zone Obstacle Radar, Manual D-Pad & Per-Side RGB Controls
Instead of guessing what Alvik sees from a single printed distance number, the center grid renders a live **SVG 5-zone Time-of-Flight radar** (`L -50°`, `CL -25°`, `C 0°`, `CR +25°`, `R +50°`) alongside all three **IR line-sensor bars**:

![Close-up of the 5-Zone ToF Radar, Manual D-Pad, and Dual LED Controls](images/02_radar_and_controls_closeup.png)
*Close-up in Manual mode: critical red ToF wedges crossing the dashed amber Safe Distance ring, 3-channel IR reflectance bars, tactile D-pad + precision rotation buttons, and independent Cyan/Magenta RGB LED swatches with the bottom Illuminator toggled on.*

- **Color-coded safety zones:** Wedges automatically shift from **green** (`> 1.6× safe_distance`) to **amber** (`≤ 1.6× safe_distance`) to **red** (`≤ safe_distance`), with a dashed amber arc showing the live `safe_distance` threshold.
- **Tactile + Keyboard Drive:** Hold the pointer-friendly on-screen D-pad or press **`W/A/S/D` / Arrow keys** to drive manually, tap **`-90°` / `-45°` / `+45°` / `+90°`** for one-shot precision turns, or press **`E`** to toggle Explore mode.
- **Built-in Safety Watchdog & Dual E-Stop:** While holding a drive key, Chrome refreshes a `duration_ms: 900` keep-alive every `250 ms`. If Wi-Fi drops, a key sticks, or you switch browser tabs (`window.blur`), Alvik automatically brakes within `900–1200 ms`. Pressing **`Space`**, **`Esc`**, the red **`STOP`** button, or Alvik’s physical **`Cancel (X)`** touch button brakes motors and shuts off LEDs immediately.
- **Live Tuning Without Reflashing:** Drag sliders for **Safe Distance** (`5–80 cm`), **Explore Speed** (`10–70 RPM`), **Manual Speed** (`10–80 RPM`), **Report Interval** (`2–120 s`), and browser **Poll Rate** (`200 / 400 / 1000 ms`) — changes take effect immediately on the robot.

### 3. Rolling Telemetry Chart & One-Click CSV Export
At the bottom of the dashboard, a hi-DPI HTML5 `<canvas>` chart plots the last **60 samples** of Center ToF distance (cyan), the dashed amber Safe Limit, and Battery % (green) side-by-side with the **Event & Report Log**:

![Live Telemetry Chart and Event & Report Log with CSV Export](images/03_chart_and_event_log.png)
*Seeing every autonomous Explore avoidance bounce off the dashed Safe Limit line alongside timestamped obstacle turns and periodic `Report:` events — ready to download with one click on **Export CSV**.*

You can clearly see the sawtooth rhythm of Explore mode in real time: Alvik glides forward until Center ToF hits the dashed amber line, logs `"Obstacle at 21.0 cm -> turn -90 deg"`, swings clear, and emits periodic `"Report: 84%, GREEN, 10.1s, 4 turns"` events — all exportable to `alvik-telemetry-<timestamp>.csv`.

### 4. Floor Testing from Your Phone Too
Because the CSS grid collapses cleanly below `1120 px` and `760 px`, the exact same dashboard works on a phone in Chrome while you walk behind Alvik on the floor:

![Responsive Mobile Chrome Layout](images/04_mobile_responsive_view.png)
*Responsive mobile layout in Chrome (`412×880` viewport): status pill, emergency STOP, 2×2 KPI strip, and the live 5-zone ToF radar stay front and center.*

---

## Why It Works Reliably (Not Just in a Pretty Demo)

A dashboard only feels "easy" when the engineering underneath handles real hardware edge cases gracefully:

- **Non-blocking `select.poll()` MicroPython loop:** `alvik_dashboard_server.py` interleaves socket polling (20 ms ticks, handling parallel HTML/CSS/JS fetches cleanly) with robot sensor sampling, non-blocking timed Explore turns, manual watchdog checks, physical `OK`/`Cancel` button edge detection, and periodic `gc.collect()`.
- **Split-packet HTTP body reader:** Browser `POST` headers and JSON payloads often arrive across multiple TCP `recv()` chunks. The MicroPython handler parses `Content-Length` and loops until the entire JSON body arrives instead of failing intermittently.
- **CORS & Chrome Private Network Access headers:** Serving `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Private-Network: true` means you don’t even have to upload the HTML/JS files to Alvik if you don’t want to — you can open `index.html` locally via `file://` in Chrome and connect straight to `http://192.168.4.1`.
- **Non-overlapping `AbortController` polling:** Each telemetry poll waits for the previous request to finish (with a `2500 ms` timeout) before scheduling the next timer, preventing slow Wi-Fi packets from queuing up and stalling Chrome or flooding the ESP32.
- **Hardware-free testing before you touch the robot:** The dashboard ships with both an in-browser **Demo Mode** button (100% offline simulation inside Chrome) and a desktop **`mock_alvik_server.py`** script that implements the full HTTP/JSON API on `127.0.0.1:8080`. We even verified every endpoint end-to-end and unit-tested `alvik_dashboard_server.py` against stubbed `arduino_alvik` and `network` modules before wrapping up.

---

## Bonus: Turning It Into a Field-Ready Operator’s Guide

Code is only half of a great robotics project — especially when you’re taking a robot off the workbench and onto the floor for initial testing.

So as a final step, I asked for a printable getting-started guide to support initial testing. Using Python and ReportLab, we generated **`Alvik_Explore_Report_Operators_Guide.pdf`** — a 6-page vector PDF featuring:

- Architecture diagrams & file upload guide (explicitly flagging `mock_alvik_server.py` as PC-only)
- Flat-floor ToF safety warnings, watchdog timing, and dual Emergency Stop checks
- AP Hotspot vs. STA Wi-Fi instructions and `main.py` auto-start snippet
- 5-zone ToF radar legend and onboard RGB LED color/blink state table
- A printable **13-step phased bench-to-floor verification checklist (`A1–D3`)** with sign-off fields
- A troubleshooting matrix and REST API `curl` cheat sheet

![Preview of the 6-Page Printable Operator's Guide PDF](images/05_operators_guide_preview.png)
*Pages 1 and 5 of `Alvik_Explore_Report_Operators_Guide.pdf`: vector system architecture on the left and a printable 13-step bench-and-floor verification checklist on the right.*

---

## Try It Yourself in 3 Minutes

Whether you already have an Arduino Alvik on your desk or just want to try the dashboard right now:

1. **Instant browser preview (no hardware needed):** Open `exploreAndReport/webDashboard/index.html` in Google Chrome and click **Demo Mode**.
2. **Test the full HTTP stack locally:** Run `python mock_alvik_server.py` inside `exploreAndReport/webDashboard/` and open `http://127.0.0.1:8080/` in Chrome.
3. **Deploy to your Arduino Alvik:**
   - Upload `alvik_dashboard_server.py` (plus `index.html`, `styles.css`, and `app.js` for standalone offline hosting) to `/` using **Arduino Lab for MicroPython**.
   - Leave `WIFI_SSID = ""` to use Alvik’s built-in hotspot (`Alvik-Dashboard` / password `alvik1234`) at `http://192.168.4.1/`, or fill in your Wi-Fi credentials at lines 20–21.
   - Run `alvik_dashboard_server.run()` (or add it to `main.py` for automatic startup on boot), connect in Chrome, and follow the checklist in `Alvik_Explore_Report_Operators_Guide.pdf`.

---

## Final Thoughts

What makes this workflow so exciting isn’t that AI wrote code from a blank slate — it’s how effortlessly **Google Gemini 4 Neon (XHigh)** built **on top of what makers already shared**:

- Respecting the original MIT-licensed Arduino Alvik codebase and keeping `exploreReport.py` intact
- Catching subtle hardware and firmware pitfalls before a wheel ever spun
- Designing around real browser constraints (ESP-NOW → Wi-Fi HTTP/JSON, CORS, Private Network Access, non-overlapping polling)
- Delivering automated verification, two hardware-free simulators, and field-ready PDF documentation alongside the code

If you’ve got an Arduino Alvik sitting on a shelf — or an older microcontroller project wired to a tiny screen you wish you could control from Chrome — give this pattern a try. Standing on the shoulders of open-source makers just got a massive upgrade.

---

### Credits & References
- **Original Author & Repository:** **Roni Bandini** (`@RoniBandini`, Copyright © 2024 Roni Bandini) — [*Arduino Alvik Experiments*](https://github.com/ronibandini/Alvik) (MIT License)
- **Original *Explore and Report* Article & Demos by Roni Bandini:** [Medium Walkthrough](https://bandini.medium.com/explorar-y-reportar-con-arduino-alvik-b48b54f4e73c) · [DFRobot Makelog](https://community.dfrobot.com/makelog-314384.html) · [YouTube Demo](https://www.youtube.com/watch?v=IJTo_KIfSOI)
- **Roni Bandini’s Full Arduino Alvik Series:** [Arduino Alvik Medium Collection](https://bandini.medium.com/list/arduino-alvik-d40b2a80577e)
- **Official Hardware & MicroPython Library:** [Arduino Alvik Documentation](https://docs.arduino.cc/hardware/alvik/) · [`arduino/arduino-alvik-mpy`](https://github.com/arduino/arduino-alvik-mpy)
- **This Extension Repository (Complete Code, Tests & PDF Guide):** [github.com/RandoSY/ALVIK-Medium-Article](https://github.com/RandoSY/ALVIK-Medium-Article) (`exploreAndReport/webDashboard/`, `python exploreAndReport/webDashboard/test_dashboard.py -v`)

### Suggested Medium Tags & Publishing Checklist
- **Suggested Medium Tags (pick up to 5):** `Arduino`, `Robotics`, `MicroPython`, `JavaScript`, `Artificial Intelligence`
- **Before hitting Publish on Medium:**
  1. Drag and drop the 5 PNG files from `exploreAndReport/mediumArticle/images/` directly into the Medium editor at each matching `images/01_...`–`images/05_...` image block above.
  2. Set `01_dashboard_explore_live.png` as your Medium story **Featured Image** so it shines in feeds and previews.
  3. The GitHub repository link ([github.com/RandoSY/ALVIK-Medium-Article](https://github.com/RandoSY/ALVIK-Medium-Article)) is already included in *Credits & References*.
