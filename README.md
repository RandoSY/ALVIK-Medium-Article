# 🤖 Arduino Alvik Experiments

**Programs, hardware extensions, AI experiments, communications, sensing, autonomous navigation, and self-charging prototypes for the Arduino Alvik robot.**

This repository contains a collection of projects created to explore and extend the capabilities of the **Arduino Alvik** beyond its default examples.

> **New Extension (`exploreAndReport/`) — Built on [Roni Bandini's Arduino Alvik Experiments](https://github.com/ronibandini/Alvik) (MIT License, Copyright © 2024 Roni Bandini):**
> *All original experiments and `LICENSE` by Roni Bandini are preserved intact.*
> * 🌐 **[Chrome Wi-Fi Web Dashboard & MicroPython Server](exploreAndReport/webDashboard/)** — replaces the FireBeetle 2 TFT + ESP-NOW receiver with live ToF radar, manual drive, LED tuning, CSV export, and a local `mock_alvik_server.py` simulator
> * 📄 **[Getting Started & Operator's Guide (6-Page PDF)](exploreAndReport/webDashboard/Alvik_Explore_Report_Operators_Guide.pdf)** — architecture diagrams, safety precautions, LED guide, and printable 13-step verification checklist
> * 🧪 **[Automated Test Suite (`test_dashboard.py`)](exploreAndReport/webDashboard/test_dashboard.py)** — zero-dependency `unittest` suite (`python exploreAndReport/webDashboard/test_dashboard.py -v`)
> * ✍️ **[Medium Article & Screenshots](exploreAndReport/mediumArticle/)** — full walkthrough with high-resolution screenshots and a rich-text copy helper

The projects combine **MicroPython**, **Arduino/C++**, ESP-NOW, Edge Impulse, external ESP32 boards, sensors, displays, 3D-printed accessories, Telegram notifications, computer vision, and autonomous navigation.

Experiments include:

* 🚗 obstacle avoidance and parking detection
* 📡 remote telemetry over ESP-NOW
* 🎮 wireless remote control
* 👁️ computer vision with Edge Impulse
* 💨 smoke and methane detection
* 🥃 object delivery and spinning games
* 🪩 programmable light shows
* 🎤 sound-reactive movement
* 🔋 autonomous wireless charging

---

## ✨ Highlights

* 🤖 Arduino Alvik robotics platform
* 🐍 MicroPython
* ⚙️ Arduino / C++
* 📡 ESP-NOW communication
* 👁️ Edge Impulse computer vision
* 📷 XIAO ESP32S3 Sense camera
* 🖥️ remote TFT telemetry
* 🌐 Wi-Fi and Telegram integration
* 🎨 RGB and onboard LED control
* 📏 Time-of-Flight obstacle detection
* 🌈 floor color detection
* ➖ line sensors
* 🎤 external sound sensor
* 💨 environmental sensors
* 🔋 battery monitoring
* ⚡ wireless charging prototype
* 🖨️ 3D-printed accessories
* 📜 MIT licensed

---

# 🧠 Arduino Alvik

The **Arduino Alvik** is a compact educational and maker robotics platform built around two main processors:

```text
Arduino Nano ESP32
      │
      │ ESP32-S3
      │ User programs
      │ MicroPython / Arduino
      ▼
Alvik onboard core
      │
      │ STM32 Arm Cortex-M4
      ▼
Sensors + Motors + LEDs
```

Important built-in hardware includes:

* Arduino Nano ESP32
* STM32 Arm Cortex-M4 robot core
* Wi-Fi
* Bluetooth LE
* VL53L7CX multizone Time-of-Flight distance sensor
* RGB color sensor
* 6-axis accelerometer and gyroscope
* 3-element line-following array
* 7 touch buttons
* 2 RGB LEDs
* motors with encoders
* rechargeable 18650 Li-ion battery
* servo connector
* Grove I2C
* Qwiic I2C
* LEGO® Technic connectors
* M3 mounting points

Official documentation:

**[Arduino Alvik — Documentation](https://docs.arduino.cc/hardware/alvik/)**

**[Arduino Alvik — Education resources](https://www.arduino.cc/education/alvik)**

---

# 📁 Repository structure

```text
Alvik/
├── AICam/
│   ├── alvikAiCam4.ino
│   ├── alvikCamReceive.py
│   ├── alvikMacAddress.py
│   └── ei-alvik-robot-vision-arduino-1.0.31.zip
│
├── autocharge/
│   ├── autoCharge20.py
│   └── readme.txt
│
├── discoLights/
│   └── alvikDiscoLights.py
│
├── drinks/
│   ├── Readme.txt
│   ├── drinkDelivery.py
│   └── drinkGame.py
│
├── exploreAndReport/
│   ├── exploreAndReport.ino
│   ├── exploreReport.py
│   └── icon.h
│
├── micDance/
│   └── micDance.py
│
├── obstacles/
│   └── obstacles.py
│
├── smokegas/
│   ├── Alvik.py
│   ├── icon.h
│   ├── receiver1.ino
│   └── sender2.ino
│
├── LICENSE
└── README.md
```

---

# 🗂️ Projects

|  # | Project                           | Main technologies                                    |
| -: | --------------------------------- | ---------------------------------------------------- |
|  1 | 🚗 Obstacle avoidance and parking | MicroPython, ToF, color sensor, Telegram             |
|  2 | 📡 Explore and report             | MicroPython, ESP-NOW, ESP32, TFT                     |
|  3 | 🎮 Remote control                 | ESP-NOW, ESP32, joystick                             |
|  4 | 👁️ Computer vision               | XIAO ESP32S3 Sense, Edge Impulse, ESP-NOW            |
|  5 | 💨 Smoke and methane detection    | ESP32-C6, environmental sensors, TFT                 |
|  6 | 🥃 Delivery and spinning game     | MicroPython, ToF, color sensor                       |
|  7 | 🪩 Disco Lights                   | Alvik LEDs, Nano ESP32 LEDs                          |
|  8 | 🎤 Mic Dance                      | microphone module, GPIO, movement                    |
|  9 | 🔋 Autocharge                     | line following, ToF, color sensor, wireless charging |

---

# 1. 🚗 Obstacle Avoidance + Parking Detection

Folder:

```text
obstacles/
```

Main file:

```text
obstacles.py
```

This project explores several built-in Alvik features in one autonomous routine.

The robot:

1. waits for the `OK` touch button
2. drives forward
3. reads the center Time-of-Flight distance
4. avoids obstacles with randomized rotations
5. monitors the floor color
6. stops when it reaches the configured parking color
7. calculates elapsed time
8. optionally sends a Telegram message

---

## Distance configuration

The source uses:

```python
safeDistance = 10
```

and reads:

```python
distance_l, distance_cl, distance_c, distance_r, distance_cr = alvik.get_distance()
```

The center reading is used for obstacle avoidance.

If:

```text
distance > 10
```

the robot continues forward.

Otherwise it stops and rotates.

---

## Parking detection

The destination color is:

```python
parkingColor = 'ORANGE'
```

The robot continuously calls:

```python
alvik.get_color_label()
```

When orange is detected:

```text
ORANGE
   ↓
Brake
   ↓
Calculate elapsed time
   ↓
Telegram notification
```

---

## Telegram

Configure:

```python
WIFI_NETWORK = ''
WIFI_PASSWORD = ''

telegramBot = ""
telegramChatId = ""
```

Telegram can be disabled with:

```python
telegramEnabled = 0
```

The notification includes the time required to reach the parking area.

---

## Demo

**[▶️ Obstacle avoidance and parking — YouTube](https://www.youtube.com/watch?v=65dEOCcai88)**

---

# 2. 📡 Explore and Report

Folder:

```text
exploreAndReport/
```

Files:

```text
exploreReport.py
exploreAndReport.ino
icon.h
```

This project adds a remote telemetry station.

Alvik autonomously explores the environment while periodically sending information to another ESP32 using **ESP-NOW**.

```text
Arduino Alvik
     │
     │ ESP-NOW
     ▼
FireBeetle ESP32
     │
     ▼
320×240 TFT
```

---

## Data transmitted

The MicroPython code sends a CSV-style message containing:

```text
Battery charge
Floor color
Elapsed time
Number of turns
```

The actual payload is built from:

```python
alvik.get_battery_charge()
alvik.get_color_label()
time.time() - start
turns
```

and transmitted with:

```python
e.send(peer, message)
```

Conceptually:

```text
87,ORANGE,43.2,6
```

---

## Receiver

The ESP32 receiver:

1. listens for ESP-NOW packets
2. parses the comma-separated data
3. displays the values on a TFT screen

A receiver MAC address must be configured in the Alvik MicroPython script.

---

## Hardware

* Arduino Alvik
* FireBeetle 2 ESP32
* 320×240 TFT display with GDI connector

---

## Demo

**[▶️ Exploración con Arduino Alvik — YouTube](https://www.youtube.com/watch?v=IJTo_KIfSOI)**

---

# 3. 🎮 Vintage Remote Control

A separate experiment adapts an old remote-control enclosure to control Alvik wirelessly.

The original controller mechanics were replaced with:

* ESP32
* analog joystick
* two analog axes
* digital push button
* ESP-NOW

```text
Vintage remote
     │
     ▼
Joystick
 X / Y / button
     │
     ▼
ESP32
     │
     │ ESP-NOW
     ▼
Arduino Alvik
     │
     ▼
Movement commands
```

The transmitter maps joystick coordinates to movement commands and only sends updates when the command changes, reducing unnecessary ESP-NOW traffic.

The button is used as a stop command in the documented version.

The current `main` branch documents this project in the repository README and demo links, but does not contain a dedicated remote-control source folder.

### Demo

**[▶️ Arduino Alvik remote control — X](https://x.com/RoniBandini/status/1806058170176979165/video/1)**

### Article

**[Arduino Alvik: control remoto — Medium](https://bandini.medium.com/arduino-alvik-control-remoto-4a4285e609b5)**

---

# 4. 👁️ Computer Vision with Edge Impulse

Folder:

```text
AICam/
```

This project adds computer vision using a:

**Seeed Studio XIAO ESP32S3 Sense**

with its onboard camera.

The camera performs local inference using an **Edge Impulse** model and sends detection results to Alvik over ESP-NOW.

```text
Camera frame
     │
     ▼
XIAO ESP32S3 Sense
     │
     ▼
Edge Impulse
     │
     ├── Police → 1
     │
     └── Ball   → 2
     │
     ▼
ESP-NOW
     │
     ▼
Arduino Alvik
```

---

## Model

The repository includes:

```text
ei-alvik-robot-vision-arduino-1.0.31.zip
```

The model was trained to recognize:

```text
police
ball
```

The training dataset originally contained approximately 110 images.

---

## Current confidence threshold

The camera firmware uses:

```cpp
float detectionConfidence = 0.85;
```

The detection IDs are:

```cpp
police → 1
ball   → 2
```

and are transmitted through:

```cpp
esp_now_send(...)
```

---

## Configure the Alvik MAC address

Before uploading the camera firmware, run:

```text
alvikMacAddress.py
```

and configure:

```cpp
uint8_t broadcastAddress[] = {
    0x00, 0x00, 0x00,
    0x00, 0x00, 0x00
};
```

with the Nano ESP32 MAC address.

---

## Alvik response

The receiving script:

```text
alvikCamReceive.py
```

listens for ESP-NOW packets.

### Police detected

```text
Detection: police
       ↓
Red LEDs
       ↓
Turn left
```

The current code turns for:

```python
turnLeft(6)
```

### Ball detected

```text
Detection: ball
       ↓
Blue LEDs
       ↓
Turn right
```

using:

```python
turnRight(3)
```

---

## Logging

Events are stored locally in:

```text
log.txt
```

with a timestamp.

Example:

```text
14:32:04 Msg received
14:32:04 Police
```

---

## Demo

**[▶️ Computer Vision for Alvik — YouTube](https://www.youtube.com/shorts/LUumWXJNUPo)**

---

# 5. 💨 Smoke and Methane Detection

Folder:

```text
smokegas/
```

This project combines Alvik with external environmental sensors and two additional ESP32-C6 boards.

Architecture:

```text
Smoke / methane sensors
          │
          ▼
Beetle ESP32-C6 Mini
          │
          │ ESP-NOW
          ▼
FireBeetle ESP32-C6
          │
          ▼
320×240 TFT display

Arduino Alvik
     │
     └── autonomous navigation
```

The project contains three main programs:

```text
Alvik.py
sender2.ino
receiver1.ino
```

### `Alvik.py`

Controls the robot and performs obstacle avoidance.

### `sender2.ino`

Reads environmental sensors and sends measurements over ESP-NOW.

### `receiver1.ino`

Receives the sensor information and displays it on the remote screen.

---

## Tutorial

**[Smoke and Methane Detection with Alvik Robot and FireBeetle 2 ESP32-C6 — DFRobot Maker Community](https://community.dfrobot.com/makelog-314460.html)**

Chinese-language publication:

**[基于智能检测烟雾和甲烷气体的机器人 Alvik — DFRobot Maker Community](https://mc.dfrobot.com.cn/thread-320212-1-1.html)**

---

## Demo

**[▶️ Smoke and methane detection — YouTube](https://www.youtube.com/watch?v=1zJ7J2P-mLE)**

---

# 6. 🥃 Delivery and Spinning Game

Folder:

```text
drinks/
```

Contains two different programs:

```text
drinkDelivery.py
drinkGame.py
```

A 3D-printable platform can be mounted on top of Alvik to carry a small cup or similar object.

The same mechanics can be used for non-alcoholic drinks, snacks, game pieces, or other lightweight objects.

---

## 🎯 Spinning game

File:

```text
drinkGame.py
```

Pressing the Alvik `OK` button starts a random rotation.

The current source randomly selects:

```python
direction = random.randint(1, 2)
rotationTime = random.randint(5, 15)
rotationSpeed = random.randint(20, 50)
```

The resulting behavior is:

```text
Press OK
   ↓
Random direction
   ↓
Random speed
   ↓
Random duration
   ↓
Stop
```

The robot effectively behaves like a physical random selector.

---

## 🚚 Delivery mode

File:

```text
drinkDelivery.py
```

Alvik navigates while avoiding obstacles until it reaches a floor area with the configured destination color.

Current values:

```python
parkingColor = 'WHITE'
safeDistance = 7
```

When the white destination is reached:

```text
WHITE detected
      ↓
Brake
      ↓
Delivery complete
```

---

## 3D-printable support

**[Alvik spirits support — Cults3D](https://cults3d.com/en/3d-model/gadget/alvik-spirits-support)**

Files:

```text
Bebidas.stl
PinA.stl
```

The support is designed for both:

* spinning games
* object/drink delivery

---

## Demo

**[▶️ Alvik delivery / spinning game — X](https://x.com/RoniBandini/status/1815857923043508464/video/1)**

---

# 7. 🪩 Disco Lights

Folder:

```text
discoLights/
```

File:

```text
alvikDiscoLights.py
```

This experiment accesses multiple available lighting systems on Alvik and the Nano ESP32.

It controls:

* Alvik left RGB LED
* Alvik right RGB LED
* Alvik onboard illuminator
* Nano ESP32 RGB channels
* Nano ESP32 builtin LED

---

## Nano ESP32 pins

The source directly accesses:

```python
pin1 = machine.Pin(0, machine.Pin.OUT)
pin2 = machine.Pin(45, machine.Pin.OUT)
pin3 = machine.Pin(46, machine.Pin.OUT)
pin4 = machine.Pin(48, machine.Pin.OUT)
```

The script creates randomized RGB combinations while moving the robot forward and backward.

Default behavior parameters:

```python
mySpeed = 80
myDelay = 0.3
```

---

## Demo

**[▶️ Alvik Disco Lights — YouTube](https://www.youtube.com/shorts/WcmamM-N6j0)**

---

# 8. 🎤 Mic Dance

Folder:

```text
micDance/
```

File:

```text
micDance.py
```

This project adds a simple sound module to make Alvik react to detected beats.

The digital microphone/sound-module output is connected to:

```python
sound = machine.Pin(
    47,
    machine.Pin.IN,
    machine.Pin.PULL_UP
)
```

The default movement configuration is:

```python
mySpeed = 80
myDelay = 0.25
```

---

## Dance sequence

Every detected sound pulse advances through a four-step movement pattern:

```text
Beat 1 → turn right
Beat 2 → turn left
Beat 3 → reverse turn right
Beat 4 → reverse turn left
          ↓
        repeat
```

Random LED states are generated at the same time.

The project therefore combines:

* sound detection
* GPIO input
* robot movement
* Alvik RGB LEDs
* Nano ESP32 RGB LED
* onboard illumination

---

## Hardware connection

The project was built using the Nano ESP32 GPIO directly.

The digital sound sensor input is connected to:

```text
GPIO 47
```

Verify your Alvik/Nano ESP32 hardware revision and pin mapping before soldering directly to the board.

---

## Article

**[Micrófono para el Arduino Alvik — Medium](https://bandini.medium.com/micr%C3%B3fono-para-el-arduino-alvik-68122f10d67e)**

---

## Demo

**[▶️ Alvik Mic Dance — YouTube](https://www.youtube.com/shorts/u5XpsL5_-AA)**

---

# 9. 🔋 Autonomous Self-Charging Prototype

Folder:

```text
autocharge/
```

Main file:

```text
autoCharge20.py
```

The goal is to allow Alvik to:

```text
Explore autonomously
        │
        ▼
Monitor battery
        │
        ▼
Battery below threshold?
        │
        ▼
Search for charging path
        │
        ▼
Follow black line
        │
        ▼
Detect charging station
        │
        ▼
Wireless charging
        │
        ▼
Undock
        │
        ▼
Resume navigation
```

The design was inspired by the autonomous robotic tortoises developed by **William Grey Walter** in the late 1940s.

---

## Built-in sensors only

Navigation to the charger uses Alvik's existing sensors:

### Obstacle avoidance

```python
alvik.get_distance()
```

### Charging-path detection

```python
alvik.get_line_sensors()
```

### Final docking position

```python
alvik.get_color_label()
```

### Battery monitoring

```python
alvik.get_battery_charge()
```

No additional navigation sensor is required.

---

## Current configuration

The current `autoCharge20.py` uses:

```python
safeDistance = 10
kp = 50.0

lineSpeed = 15
standardSpeed = 30

chargingTime = 8
lineLimit = 250

batteryLimit = 30

alwaysCharge = 0
testMode = 0
```

The final charging-station color is:

```python
endPathColor1 = "LIGHT GREY"
```

---

## Line following

The charging path uses proportional control.

The three line sensors are read with:

```python
ir_left, ir_center, ir_right = alvik.get_line_sensors()
```

A line position error is calculated and multiplied by:

```python
kp = 50.0
```

The wheel speeds are then adjusted:

```text
left  = lineSpeed - correction
right = lineSpeed + correction
```

and constrained to:

```text
-20 ... +20
```

---

## Lost-line recovery

If Alvik leaves the charging path, the:

```python
searchPath()
```

routine rotates the robot while searching for the line.

After 20 unsuccessful checks, it abandons the search and returns to standard navigation.

---

## Charging routine

The current code enters charging mode when:

```text
battery < 30%
```

and waits until:

```python
alvik.get_battery_charge() >= 99
```

before undocking.

It then:

```text
Backs away
    ↓
Turns
    ↓
Returns to autonomous navigation
```

---

## Wireless charger

The build uses a short-range:

```text
5 V / 1 A wireless charger
```

with a 12 V transmitter input.

The receiver is connected to the Nano ESP32 power input.

The charging dock contains the transmitter beneath a 3D-printed alignment structure.

---

## Tutorial

**[Building a Self-Charging Alvik — Hackster.io](https://www.hackster.io/roni-bandini/building-a-self-charging-alvik-6daed7)**

**[Arduino Alvik self-charging — Medium](https://bandini.medium.com/arduino-alvik-self-charging-a5c1ba0fb876)**

---

## 3D-printable dock

**[Alvik autocharge — Cults3D](https://cults3d.com/en/3d-model/gadget/alvik-autocharge)**

---

# 🚀 Getting started

## 1. Clone the repository

```bash
git clone https://github.com/ronibandini/Alvik.git
cd Alvik
```

---

# 🐍 MicroPython setup

Most of the Alvik-side projects use:

```python
from arduino_alvik import ArduinoAlvik
```

Official library:

**[arduino/arduino-alvik-mpy](https://github.com/arduino/arduino-alvik-mpy)**

---

## Arduino Lab for MicroPython

Arduino provides **Arduino Lab for MicroPython** for:

* serial connection
* file upload/download
* filesystem management
* REPL access
* running scripts

**[Arduino Lab for MicroPython](https://labs.arduino.cc/en/labs/micropython)**

---

## Upload a project

For a project such as:

```text
obstacles/obstacles.py
```

connect Alvik over USB-C and upload the file to its filesystem.

To start automatically when the robot boots, edit:

```text
main.py
```

and import the desired program.

Example:

```python
import obstacles
```

For autocharge:

```python
import autoCharge20
```

Only configure one autonomous startup program at a time unless the scripts have been explicitly designed to run together.

---

# 🔄 Update Alvik firmware and library

Arduino provides a dedicated procedure for updating the robot firmware and libraries:

**[Update firmware and libraries for Arduino Alvik](https://support.arduino.cc/hc/en-us/articles/18309882557724-Update-firmware-and-libraries-for-Arduino-Alvik)**

The official MicroPython library can also be installed through `mip`:

```python
import mip

mip.install(
    'github:arduino/arduino-alvik-mpy'
)
```

---

# ⚙️ Arduino / C++ projects

Several experiments also contain Arduino sketches for companion ESP32 boards:

```text
AICam/alvikAiCam4.ino
exploreAndReport/exploreAndReport.ino
smokegas/sender2.ino
smokegas/receiver1.ino
```

These should be opened separately in Arduino IDE and compiled for the appropriate ESP32 target.

Do not upload these companion-board sketches to Alvik unless the particular project documentation explicitly requires it.

---

# 📡 ESP-NOW

Several projects use ESP-NOW because the Alvik main controller is based on ESP32-S3.

Typical architecture:

```text
Arduino Alvik / Nano ESP32
          │
          │ ESP-NOW
          ▼
External ESP32
```

ESP-NOW is used in:

* Explore and Report
* Remote Control
* Computer Vision
* Smoke and Gas Detection

Peer MAC addresses must usually be configured before uploading.

---

# 🧩 Useful Alvik API calls

The repository demonstrates many parts of the Alvik MicroPython API.

### Start

```python
alvik = ArduinoAlvik()
alvik.begin()
```

### Wheels

```python
alvik.set_wheels_speed(left, right)
```

### Brake

```python
alvik.brake()
```

### Rotate

```python
alvik.rotate(90, 'deg')
```

### Distance

```python
alvik.get_distance()
```

### Line sensors

```python
alvik.get_line_sensors()
```

### Color

```python
alvik.get_color_label()
```

### Battery

```python
alvik.get_battery_charge()
```

### Touch buttons

```python
alvik.get_touch_ok()
alvik.get_touch_cancel()
```

### RGB LEDs

```python
alvik.left_led.set_color(r, g, b)
alvik.right_led.set_color(r, g, b)
```

### Illuminator

```python
alvik.set_illuminator(True)
```

---

# 🔬 Ideas for extending the repository

1. **🧭 Add autonomous mapping** — combine wheel encoders, IMU, and ToF data to build a simple occupancy map and navigate toward named destinations.

2. **📷 Integrate a newer vision module** — replace the separate ESP-NOW camera architecture with a current Grove/I2C/UART-compatible AI vision module where appropriate.

3. **🤝 Multi-Alvik coordination** — use ESP-NOW or Wi-Fi for robot-to-robot telemetry, cooperative exploration, or swarm experiments.

---

# 📰 External references

## 🗞️ Arduino

### “Catch me if you can!” — How Alvik learns to dodge trouble with AI, featuring Roni Bandini

**[Read the Arduino article](https://blog.arduino.cc/2024/09/16/catch-me-if-you-can-how-alvik-learns-to-dodge-trouble-with-ai-featuring-roni-bandini/)**

Arduino published a dedicated feature on September 16, 2024 covering several projects from this repository.

The article documents:

* XIAO ESP32S3 Sense integration
* Edge Impulse computer vision
* LEGO police detection
* ESP-NOW
* 3D-printed camera supports
* vintage remote-control adaptation
* object/drink delivery

It also identifies Roni Bandini as an **Arduino Alvik Star**.

---

## 🤖 Arduino Alvik project gallery

The official Arduino Alvik product pages feature:

> **Alvik, the cruiser — Creator: Roni Bandini**

**[Arduino Alvik](https://store.arduino.cc/pages/alvik)**

---

# 🛠️ Hackster.io

## Computer Vision (and more) for Alvik Robot

**[Computer Vision (and more) for Alvik Robot — Hackster.io](https://www.hackster.io/roni-bandini/computer-vision-and-more-for-alvik-robot-06030d)**

The project tutorial covers:

* XIAO ESP32S3 Sense
* Edge Impulse training
* approximately 110 training images
* ESP-NOW configuration
* Alvik MAC discovery
* camera mounting
* MicroPython receiver
* police and ball detection
* event logging
* remote-control and telemetry projects

Published July 8, 2024.

---

## Building a Self-Charging Alvik

**[Building a Self-Charging Alvik — Hackster.io](https://www.hackster.io/roni-bandini/building-a-self-charging-alvik-6daed7)**

Published May 6, 2025.

The project documents:

* autonomous battery monitoring
* obstacle avoidance
* charging-path detection
* proportional line following
* docking
* wireless power transfer
* 3D-printed charging base
* automatic undocking

---

# 📰 DFRobot Maker Community

## Remote info display for Arduino Alvik Robot

**[Remote info display for Arduino Alvik Robot](https://community.dfrobot.com/makelog-314384.html)**

The project uses:

* Arduino Alvik
* FireBeetle 2
* 320×240 TFT display
* ESP-NOW

to transmit battery, floor-color, timing, and exploration information to a remote display.

---

## Smoke and methane detection with FireBeetle 2 ESP32-C6 and Alvik robot

**[Smoke and methane detection](https://community.dfrobot.com/makelog-314460.html)**

The project combines:

* autonomous Alvik navigation
* Beetle ESP32-C6 Mini
* smoke/methane sensing
* FireBeetle 2 ESP32-C6
* remote TFT display
* ESP-NOW

---

## Chinese-language publication

**[基于智能检测烟雾和甲烷气体的机器人 Alvik](https://mc.dfrobot.com.cn/thread-320212-1-1.html)**

DFRobot's Chinese maker community also published the smoke/methane Alvik project and links to the corresponding source folder in this repository.

---

# ✍️ Medium

## Arduino Alvik collection

**[Arduino Alvik — Medium collection](https://bandini.medium.com/list/arduino-alvik-d40b2a80577e)**

The collection includes articles about:

* parking detection
* remote telemetry
* remote control
* computer vision
* drink delivery
* LED experiments
* microphone input
* self-charging

---

## Buscar estacionamiento y reportar por Telegram

**[Arduino Alvik: buscar estacionamiento y reportar por Telegram](https://bandini.medium.com/robot-arduino-alvik-en-espa%C3%B1ol-045ad1db9ae4)**

---

## Explorar y reportar a pantalla remota

**[Arduino Alvik: explorar y reportar a pantalla remota](https://bandini.medium.com/explorar-y-reportar-con-arduino-alvik-b48b54f4e73c)**

---

## Control remoto

**[Arduino Alvik: control remoto](https://bandini.medium.com/arduino-alvik-control-remoto-4a4285e609b5)**

---

## Mic Dance

**[Micrófono para el Arduino Alvik](https://bandini.medium.com/micr%C3%B3fono-para-el-arduino-alvik-68122f10d67e)**

---

## Alvik Star

**[Alvik Star — Medium](https://bandini.medium.com/alvik-star-4fd23fa15253)**

The article summarizes the collection of Alvik experiments and the Arduino Alvik Star recognition.

---

# 🌏 Community references

## Melbourne MicroPython Meetup

The May 2025 Melbourne MicroPython Meetup news roundup included the **Self-Charging Arduino Alvik Robot** and linked to the detailed Hackster tutorial.

**[Melbourne MicroPython Meetup — May 2025](https://melbournemicropythonmeetup.github.io/May-2025-Meetup/)**

---

# 🖨️ 3D-printable parts

## Autocharge dock

**[Alvik autocharge — Cults3D](https://cults3d.com/en/3d-model/gadget/alvik-autocharge)**

Charging-station structure for the autonomous wireless-charging experiment.

---

## Object / drink support

**[Alvik spirits support — Cults3D](https://cults3d.com/en/3d-model/gadget/alvik-spirits-support)**

Contains:

```text
Bebidas.stl
PinA.stl
```

for the delivery and spinning-game projects.

---

# 🎥 Videos

| Project                      | Demo                                                              |
| ---------------------------- | ----------------------------------------------------------------- |
| Obstacle avoidance / parking | [YouTube](https://www.youtube.com/watch?v=65dEOCcai88)            |
| Explore and Report           | [YouTube](https://www.youtube.com/watch?v=IJTo_KIfSOI)            |
| Remote Control               | [X](https://x.com/RoniBandini/status/1806058170176979165/video/1) |
| Computer Vision              | [YouTube](https://www.youtube.com/shorts/LUumWXJNUPo)             |
| Smoke / methane              | [YouTube](https://www.youtube.com/watch?v=1zJ7J2P-mLE)            |
| Delivery / spinning game     | [X](https://x.com/RoniBandini/status/1815857923043508464/video/1) |
| Disco Lights                 | [YouTube](https://www.youtube.com/shorts/WcmamM-N6j0)             |
| Mic Dance                    | [YouTube](https://www.youtube.com/shorts/u5XpsL5_-AA)             |

---

# 📚 Useful references

* **[Arduino Alvik Documentation](https://docs.arduino.cc/hardware/alvik/)**
* **[Arduino Alvik learning resources](https://www.arduino.cc/education/alvik)**
* **[Arduino Alvik MicroPython Library](https://github.com/arduino/arduino-alvik-mpy)**
* **[Arduino Lab for MicroPython](https://labs.arduino.cc/en/labs/micropython)**
* **[Arduino MicroPython documentation](https://docs.arduino.cc/micropython)**
* **[Edge Impulse](https://edgeimpulse.com/)**
* **[ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/network/esp_now.html)**

---

# 🔗 You may also be interested in...

Other projects by **Roni Bandini** involving robotics, embedded Machine Learning, and unconventional physical interfaces.

## 👁️🗂️ PunchedCards

**Computer-vision recognition of punched-card-inspired patterns using Edge Impulse and LattePanda IOTA.**

Another project centered on training and deploying an Edge Impulse visual model.

**[github.com/ronibandini/PunchedCards](https://github.com/ronibandini/PunchedCards)**

---

## 🤖🎭 Animatronic Head

**Arduino-controlled animatronic head with servo-driven eyes, head, and mouth.**

A mechanical robotics project focused on movement and physical interaction.

**[github.com/ronibandini/AnimatronicHead](https://github.com/ronibandini/AnimatronicHead)**

---

## 🔔👁️ AI Camera Doorbell

**ESP32-S3 camera doorbell combining local Edge Impulse inference, speech recognition, LLM logic, Telegram, and relay control.**

Another ESP32-S3 and Edge Impulse project that extends embedded hardware with local Machine Learning.

**[github.com/ronibandini/aicamdoorbell](https://github.com/ronibandini/aicamdoorbell)**

---

# ⚠️ Hardware and safety notes

## Nano ESP32 GPIO

Some projects directly access or solder to Nano ESP32 GPIO pins.

Verify:

* the current Nano ESP32 pin mapping
* which pins are already used internally by Alvik
* voltage compatibility
* your exact hardware revision

before attaching external hardware.

---

## Wireless charging

The autocharge project modifies the Alvik power path.

Use:

* regulated supplies
* correct polarity
* suitable current ratings
* insulated wiring
* mechanically secure connections

Disconnect power before soldering.

---

## Robot movement

Several programs start autonomous movement after pressing the `OK` button or immediately after startup.

Test with sufficient free space and keep fragile objects, cables, stairs, pets, and hands outside the robot's path.

---

## Environmental sensors

The smoke and methane project is an experimental sensing platform.

Do not use it as a certified fire, gas-leak, or life-safety alarm.

---

# 📜 License

This repository is released under the **MIT License**.

See [`LICENSE`](LICENSE) for details.

---

# 👤 Author

**Roni Bandini**

Maker, AI developer, electronic artist and writer.

* 🐙 GitHub: **[@ronibandini](https://github.com/ronibandini)**
* 💼 LinkedIn: **[Roni Bandini](https://www.linkedin.com/in/ronibandini/)**
* 📸 Instagram: **[@ronibandini](https://www.instagram.com/ronibandini/)**
* 🐦 X: **[@RoniBandini](https://x.com/RoniBandini)**
* ✍️ Medium: **[bandini.medium.com](https://bandini.medium.com/)**
* 🛠️ Hackster: **[Roni Bandini](https://www.hackster.io/roni-bandini)**

Contributions, forks, Alvik experiments, alternative sensors, new behaviors, and robotics extensions are welcome.
