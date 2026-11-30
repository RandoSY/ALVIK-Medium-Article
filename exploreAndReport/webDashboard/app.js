/* Arduino Alvik Explore & Report Chrome Dashboard
 * Built on Roni Bandini — Arduino Alvik Experiments (https://github.com/ronibandini/Alvik), MIT License.
 */
(function () {
  "use strict";

  var MAX_RADAR_CM = 80;
  var RADAR_CX = 180;
  var RADAR_CY = 182;
  var RADAR_MAX_R = 150;
  var RADAR_MIN_R = 18;
  var RADAR_HALF_DEG = 10.5;
  var RADAR_ZONES = [
    { key: "left", angleDeg: -50, label: "L" },
    { key: "center_left", angleDeg: -25, label: "CL" },
    { key: "center", angleDeg: 0, label: "C" },
    { key: "center_right", angleDeg: 25, label: "CR" },
    { key: "right", angleDeg: 50, label: "R" }
  ];

  var LED_PALETTE = [
    { name: "Off", rgb: [0, 0, 0], css: "#1e293b" },
    { name: "Red", rgb: [1, 0, 0], css: "#ef4444" },
    { name: "Green", rgb: [0, 1, 0], css: "#10b981" },
    { name: "Blue", rgb: [0, 0, 1], css: "#3b82f6" },
    { name: "Yellow", rgb: [1, 1, 0], css: "#eab308" },
    { name: "Cyan", rgb: [0, 1, 1], css: "#22d3ee" },
    { name: "Magenta", rgb: [1, 0, 1], css: "#d946ef" },
    { name: "White", rgb: [1, 1, 1], css: "#f8fafc" }
  ];

  var FLOOR_COLORS = {
    "WHITE": "#f8fafc",
    "BLACK": "#0f172a",
    "RED": "#ef4444",
    "GREEN": "#10b981",
    "BLUE": "#3b82f6",
    "YELLOW": "#facc15",
    "ORANGE": "#f97316",
    "LIGHT GREY": "#cbd5e1",
    "LIGHT GRAY": "#cbd5e1",
    "DARK GREY": "#475569",
    "DARK GRAY": "#475569",
    "GREY": "#64748b",
    "GRAY": "#64748b",
    "CYAN": "#22d3ee",
    "MAGENTA": "#d946ef",
    "PURPLE": "#a855f7",
    "BROWN": "#92400e",
    "PINK": "#f472b6"
  };

  var MAX_CHART_POINTS = 60;
  var MAX_CSV_ROWS = 2000;

  var state = {
    connected: false,
    demoMode: false,
    pollTimer: null,
    pollRateMs: 400,
    inFlightController: null,
    failCount: 0,
    baseUrl: "",
    latestTelemetry: null,
    chartHistory: [],
    csvRows: [],
    clearedBeforeEventId: 0,
    activeDriveAction: null,
    driveKeepAliveTimer: null,
    activeKeys: {},
    isAdjustingConfig: false,
    configDebounceTimer: null,
    irPeak: 1000,
    radarEls: {},
    demo: null
  };

  var el = {};

  function byId(id) {
    return document.getElementById(id);
  }

  function cacheElements() {
    var ids = [
      "connDot", "connLabel", "connRtt", "robotUrl", "connectBtn", "demoBtn",
      "emergencyStopBtn", "kpiBattery", "batteryBar", "kpiColorLabel",
      "kpiColorSwatch", "kpiElapsed", "kpiElapsedSec", "kpiTurns", "modePill",
      "movingPill", "radarTracks", "radarBeams", "radarSafeRing", "radarLabels",
      "irLeftBar", "irLeftVal", "irCenterBar", "irCenterVal", "irRightBar",
      "irRightVal", "btnModeExplore", "btnModeManual", "btnModeIdle", "btnReset",
      "syncLeds", "illuminatorToggle", "leftLedSwatches", "rightLedSwatches",
      "cfgSafeDist", "valSafeDist", "cfgExploreSpd", "valExploreSpd",
      "cfgManualSpd", "valManualSpd", "cfgReportInt", "valReportInt",
      "pollRateSelect", "applyConfigBtn", "netMode", "netSsid", "netIp",
      "netMac", "netUptime", "telemetryChart", "clearLogBtn", "exportCsvBtn",
      "eventLog"
    ];
    for (var i = 0; i < ids.length; i++) {
      el[ids[i]] = byId(ids[i]);
    }
  }

  function clamp(val, low, high) {
    return Math.max(low, Math.min(high, val));
  }

  function normalizeBaseUrl(raw) {
    var s = String(raw || "").trim();
    if (!s) {
      return "http://192.168.4.1";
    }
    if (!/^https?:\/\//i.test(s)) {
      s = "http://" + s;
    }
    return s.replace(/\/+$/, "");
  }

  function formatDuration(seconds) {
    var total = Math.max(0, Math.floor(seconds || 0));
    var mins = Math.floor(total / 60);
    var secs = total % 60;
    return (mins < 10 ? "0" : "") + mins + ":" + (secs < 10 ? "0" : "") + secs;
  }

  function setConnectionStatus(kind, label, rttMs) {
    el.connDot.className = "status-dot" + (kind ? " " + kind : "");
    el.connLabel.textContent = label;
    el.connRtt.textContent = rttMs !== null && rttMs !== undefined ? Math.round(rttMs) + " ms" : "-- ms";
  }

  // -------------------------------------------------------------------------
  // SVG 5-Zone Obstacle Radar
  // -------------------------------------------------------------------------
  function polarToXY(angleFromTopDeg, radius) {
    var rad = (angleFromTopDeg - 90) * Math.PI / 180;
    return {
      x: RADAR_CX + radius * Math.cos(rad),
      y: RADAR_CY + radius * Math.sin(rad)
    };
  }

  function buildSectorPath(centerDeg, halfDeg, radius) {
    if (radius <= 0.5) {
      return "";
    }
    var p1 = polarToXY(centerDeg - halfDeg, radius);
    var p2 = polarToXY(centerDeg + halfDeg, radius);
    return (
      "M " + RADAR_CX + " " + RADAR_CY +
      " L " + p1.x.toFixed(1) + " " + p1.y.toFixed(1) +
      " A " + radius.toFixed(1) + " " + radius.toFixed(1) + " 0 0 1 " +
      p2.x.toFixed(1) + " " + p2.y.toFixed(1) + " Z"
    );
  }

  function buildArcPath(startDeg, endDeg, radius) {
    var p1 = polarToXY(startDeg, radius);
    var p2 = polarToXY(endDeg, radius);
    return (
      "M " + p1.x.toFixed(1) + " " + p1.y.toFixed(1) +
      " A " + radius.toFixed(1) + " " + radius.toFixed(1) + " 0 0 1 " +
      p2.x.toFixed(1) + " " + p2.y.toFixed(1)
    );
  }

  function initRadarSvg() {
    var ns = "http://www.w3.org/2000/svg";
    el.radarTracks.innerHTML = "";
    el.radarBeams.innerHTML = "";
    el.radarLabels.innerHTML = "";

    for (var i = 0; i < RADAR_ZONES.length; i++) {
      var z = RADAR_ZONES[i];

      var track = document.createElementNS(ns, "path");
      track.setAttribute("d", buildSectorPath(z.angleDeg, RADAR_HALF_DEG, RADAR_MAX_R));
      el.radarTracks.appendChild(track);

      var beam = document.createElementNS(ns, "path");
      beam.setAttribute("d", buildSectorPath(z.angleDeg, RADAR_HALF_DEG, RADAR_MIN_R));
      beam.setAttribute("fill", "rgba(34, 211, 238, 0.3)");
      beam.setAttribute("stroke", "#22d3ee");
      beam.setAttribute("stroke-width", "1.5");
      el.radarBeams.appendChild(beam);

      var labelPos = polarToXY(z.angleDeg, RADAR_MAX_R + 14);
      var txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", labelPos.x.toFixed(1));
      txt.setAttribute("y", labelPos.y.toFixed(1));
      txt.textContent = z.label + " --";
      el.radarLabels.appendChild(txt);

      state.radarEls[z.key] = { beam: beam, text: txt, zone: z };
    }
  }

  function updateRadar(distObj, safeDistance) {
    var safeR = clamp((safeDistance / MAX_RADAR_CM) * RADAR_MAX_R, RADAR_MIN_R, RADAR_MAX_R);
    el.radarSafeRing.setAttribute("d", buildArcPath(-62, 62, safeR));

    for (var i = 0; i < RADAR_ZONES.length; i++) {
      var z = RADAR_ZONES[i];
      var cm = Number(distObj && distObj[z.key]);
      if (!isFinite(cm)) {
        cm = 0;
      }
      var clampedCm = clamp(cm, 0, MAX_RADAR_CM);
      var r = RADAR_MIN_R + (clampedCm / MAX_RADAR_CM) * (RADAR_MAX_R - RADAR_MIN_R);

      var fill = "rgba(16, 185, 129, 0.28)";
      var stroke = "#10b981";
      if (cm <= safeDistance) {
        fill = "rgba(239, 68, 68, 0.36)";
        stroke = "#ef4444";
      } else if (cm <= safeDistance * 1.6) {
        fill = "rgba(245, 158, 11, 0.34)";
        stroke = "#f59e0b";
      }

      var item = state.radarEls[z.key];
      item.beam.setAttribute("d", buildSectorPath(z.angleDeg, RADAR_HALF_DEG, r));
      item.beam.setAttribute("fill", fill);
      item.beam.setAttribute("stroke", stroke);
      item.text.textContent = Math.round(cm) + "cm";
    }
  }

  // -------------------------------------------------------------------------
  // LED Swatch UI
  // -------------------------------------------------------------------------
  function buildLedSwatches(container, side) {
    container.innerHTML = "";
    for (var i = 0; i < LED_PALETTE.length; i++) {
      (function (entry) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "led-swatch";
        btn.title = entry.name;
        btn.style.backgroundColor = entry.css;
        btn.setAttribute("data-rgb", entry.rgb.join(","));
        btn.addEventListener("click", function () {
          var payload = {};
          if (el.syncLeds.checked) {
            payload.left = entry.rgb;
            payload.right = entry.rgb;
          } else {
            payload[side] = entry.rgb;
          }
          sendCommand("/api/leds", payload);
        });
        container.appendChild(btn);
      })(LED_PALETTE[i]);
    }
  }

  function updateLedSwatches(leds) {
    if (!leds) {
      return;
    }
    var sides = [
      { el: el.leftLedSwatches, rgb: leds.left || [0, 0, 0] },
      { el: el.rightLedSwatches, rgb: leds.right || [0, 0, 0] }
    ];
    for (var s = 0; s < sides.length; s++) {
      var target = sides[s].rgb.join(",");
      var buttons = sides[s].el.querySelectorAll(".led-swatch");
      for (var i = 0; i < buttons.length; i++) {
        buttons[i].classList.toggle("active", buttons[i].getAttribute("data-rgb") === target);
      }
    }
  }

  // -------------------------------------------------------------------------
  // Canvas Telemetry Chart (ToF Center + Battery)
  // -------------------------------------------------------------------------
  function renderChart() {
    var canvas = el.telemetryChart;
    if (!canvas) {
      return;
    }
    var rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) {
      return;
    }
    var dpr = window.devicePixelRatio || 1;
    var w = Math.floor(rect.width * dpr);
    var h = Math.floor(rect.height * dpr);
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }

    var ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    var cw = rect.width;
    var ch = rect.height;
    var padL = 36;
    var padR = 34;
    var padT = 14;
    var padB = 20;
    var plotW = Math.max(10, cw - padL - padR);
    var plotH = Math.max(10, ch - padT - padB);

    ctx.clearRect(0, 0, cw, ch);

    // Grid lines
    ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
    ctx.lineWidth = 1;
    ctx.font = "10px Consolas, monospace";
    ctx.fillStyle = "rgba(148, 163, 184, 0.75)";
    for (var g = 0; g <= 4; g++) {
      var valCm = g * 20;
      var y = padT + plotH - (valCm / MAX_RADAR_CM) * plotH;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(padL + plotW, y);
      ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText(String(valCm), padL - 6, y + 3);
      ctx.textAlign = "left";
      ctx.fillText(String(g * 25) + "%", padL + plotW + 5, y + 3);
    }

    var pts = state.chartHistory;
    if (!pts.length) {
      ctx.fillStyle = "rgba(148, 163, 184, 0.65)";
      ctx.textAlign = "center";
      ctx.font = "12px system-ui, sans-serif";
      ctx.fillText("Waiting for telemetry samples...", cw / 2, ch / 2);
      return;
    }

    // Safe distance dashed threshold
    var safeCm = state.latestTelemetry && state.latestTelemetry.config
      ? Number(state.latestTelemetry.config.safe_distance)
      : 15;
    var safeY = padT + plotH - (clamp(safeCm, 0, MAX_RADAR_CM) / MAX_RADAR_CM) * plotH;
    ctx.save();
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 1.3;
    ctx.beginPath();
    ctx.moveTo(padL, safeY);
    ctx.lineTo(padL + plotW, safeY);
    ctx.stroke();
    ctx.restore();

    var denom = Math.max(1, pts.length - 1);

    // Battery line (%)
    ctx.beginPath();
    for (var b = 0; b < pts.length; b++) {
      var bx = padL + (pts.length === 1 ? plotW : (b / denom) * plotW);
      var by = padT + plotH - (clamp(pts[b].battery, 0, 100) / 100) * plotH;
      if (b === 0) {
        ctx.moveTo(bx, by);
      } else {
        ctx.lineTo(bx, by);
      }
    }
    ctx.strokeStyle = "rgba(16, 185, 129, 0.8)";
    ctx.lineWidth = 1.6;
    ctx.stroke();

    // Center ToF fill + line
    ctx.beginPath();
    for (var i = 0; i < pts.length; i++) {
      var x = padL + (pts.length === 1 ? plotW : (i / denom) * plotW);
      var yVal = padT + plotH - (clamp(pts[i].center, 0, MAX_RADAR_CM) / MAX_RADAR_CM) * plotH;
      if (i === 0) {
        ctx.moveTo(x, yVal);
      } else {
        ctx.lineTo(x, yVal);
      }
    }
    ctx.strokeStyle = "#22d3ee";
    ctx.lineWidth = 2.2;
    ctx.stroke();

    ctx.lineTo(padL + plotW, padT + plotH);
    ctx.lineTo(padL, padT + plotH);
    ctx.closePath();
    var grad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
    grad.addColorStop(0, "rgba(34, 211, 238, 0.25)");
    grad.addColorStop(1, "rgba(34, 211, 238, 0.0)");
    ctx.fillStyle = grad;
    ctx.fill();
  }

  // -------------------------------------------------------------------------
  // Telemetry Rendering & CSV Log
  // -------------------------------------------------------------------------
  function renderEvents(events) {
    if (!Array.isArray(events)) {
      return;
    }
    var visible = [];
    for (var i = events.length - 1; i >= 0; i--) {
      if (events[i].id > state.clearedBeforeEventId) {
        visible.push(events[i]);
      }
    }
    if (!visible.length) {
      el.eventLog.innerHTML = '<div class="log-empty">No events yet.</div>';
      return;
    }
    el.eventLog.innerHTML = "";
    for (var j = 0; j < visible.length; j++) {
      var ev = visible[j];
      var row = document.createElement("div");
      row.className = "log-entry";

      var tSpan = document.createElement("span");
      tSpan.className = "log-time";
      tSpan.textContent = Number(ev.t).toFixed(1) + "s";

      var mSpan = document.createElement("span");
      mSpan.className = "log-msg";
      mSpan.textContent = ev.msg;

      row.appendChild(tSpan);
      row.appendChild(mSpan);
      el.eventLog.appendChild(row);
    }
  }

  function updateTelemetryUI(t) {
    state.latestTelemetry = t;

    // Battery KPI
    var bat = clamp(Number(t.battery) || 0, 0, 100);
    el.kpiBattery.textContent = Math.round(bat) + "%";
    el.batteryBar.style.width = bat + "%";
    el.batteryBar.className = "progress-fill" + (bat < 25 ? " low" : bat < 50 ? " warn" : "");

    // Floor color KPI
    var colorName = String(t.color || "UNKNOWN").toUpperCase();
    el.kpiColorLabel.textContent = colorName;
    el.kpiColorSwatch.style.backgroundColor = FLOOR_COLORS[colorName] || "#334155";

    // Elapsed & Turns KPIs
    var elapsed = Number(t.elapsed) || 0;
    el.kpiElapsed.textContent = formatDuration(elapsed);
    el.kpiElapsedSec.textContent = elapsed.toFixed(1) + " s";
    el.kpiTurns.textContent = String(t.turns || 0);

    var mode = String(t.mode || "idle").toLowerCase();
    var moving = String(t.moving || "stopped").toUpperCase();
    el.modePill.textContent = mode.toUpperCase();
    el.modePill.className = "pill " + (mode === "explore" ? "explore" : mode === "manual" ? "manual" : "");
    el.movingPill.textContent = moving;

    el.btnModeExplore.className = "btn btn-mode" + (mode === "explore" ? " active-explore" : "");
    el.btnModeManual.className = "btn btn-mode" + (mode === "manual" ? " active-manual" : "");
    el.btnModeIdle.className = "btn btn-mode" + (mode === "idle" ? " active-idle" : "");

    // Radar + IR line sensors
    var safeDist = t.config && t.config.safe_distance ? Number(t.config.safe_distance) : 15;
    updateRadar(t.distance || {}, safeDist);

    var line = t.line || {};
    var irVals = [Number(line.left) || 0, Number(line.center) || 0, Number(line.right) || 0];
    state.irPeak = Math.max(state.irPeak, irVals[0], irVals[1], irVals[2], 1000);
    el.irLeftVal.textContent = String(irVals[0]);
    el.irCenterVal.textContent = String(irVals[1]);
    el.irRightVal.textContent = String(irVals[2]);
    el.irLeftBar.style.width = clamp((irVals[0] / state.irPeak) * 100, 0, 100).toFixed(1) + "%";
    el.irCenterBar.style.width = clamp((irVals[1] / state.irPeak) * 100, 0, 100).toFixed(1) + "%";
    el.irRightBar.style.width = clamp((irVals[2] / state.irPeak) * 100, 0, 100).toFixed(1) + "%";

    // LEDs & Illuminator
    el.illuminatorToggle.checked = Boolean(t.illuminator);
    updateLedSwatches(t.leds);

    // Config sliders (only overwrite when user isn't dragging)
    if (t.config && !state.isAdjustingConfig) {
      el.cfgSafeDist.value = t.config.safe_distance;
      el.valSafeDist.textContent = t.config.safe_distance + " cm";
      el.cfgExploreSpd.value = t.config.explore_speed;
      el.valExploreSpd.textContent = t.config.explore_speed + " RPM";
      el.cfgManualSpd.value = t.config.manual_speed;
      el.valManualSpd.textContent = t.config.manual_speed + " RPM";
      el.cfgReportInt.value = t.config.report_interval;
      el.valReportInt.textContent = t.config.report_interval + " s";
    }

    // Network footer
    var wifi = t.wifi || {};
    el.netMode.textContent = wifi.mode || "--";
    el.netSsid.textContent = wifi.ssid || "--";
    el.netIp.textContent = wifi.ip || "--";
    el.netMac.textContent = wifi.mac || "--";
    el.netUptime.textContent = (Number(t.uptime) || 0).toFixed(1) + "s";

    // Chart + CSV history
    var centerCm = t.distance ? Number(t.distance.center) || 0 : 0;
    state.chartHistory.push({ center: centerCm, battery: bat });
    if (state.chartHistory.length > MAX_CHART_POINTS) {
      state.chartHistory.shift();
    }
    renderChart();

    state.csvRows.push([
      new Date().toISOString(),
      mode,
      moving,
      Math.round(bat),
      colorName,
      centerCm.toFixed(1),
      elapsed.toFixed(1),
      String(t.turns || 0)
    ]);
    if (state.csvRows.length > MAX_CSV_ROWS) {
      state.csvRows.shift();
    }

    renderEvents(t.events);
  }

  function exportCsv() {
    if (!state.csvRows.length) {
      return;
    }
    var lines = ["timestamp,mode,moving,battery,color,center_cm,elapsed_s,turns"];
    for (var i = 0; i < state.csvRows.length; i++) {
      lines.push(state.csvRows[i].map(function (cell) {
        var text = String(cell);
        return text.indexOf(",") !== -1 ? '"' + text.replace(/"/g, '""') + '"' : text;
      }).join(","));
    }
    var blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    var stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
    a.href = url;
    a.download = "alvik-telemetry-" + stamp + ".csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  // -------------------------------------------------------------------------
  // Built-in Demo / Simulator Mode (Runs Offline in Chrome)
  // -------------------------------------------------------------------------
  function createDemoSim() {
    return {
      mode: "idle",
      moving: "stopped",
      battery: 94.0,
      colorIndex: 0,
      colors: ["WHITE", "LIGHT GREY", "ORANGE", "BLUE", "GREEN", "YELLOW"],
      centerCm: 54.0,
      distance: { left: 48.0, center_left: 52.0, center: 54.0, center_right: 51.0, right: 47.0 },
      line: { left: 118, center: 124, right: 112 },
      elapsed: 0.0,
      turns: 0,
      illuminator: false,
      leds: { left: [0, 0, 0], right: [0, 0, 0] },
      config: { safe_distance: 15, explore_speed: 30, manual_speed: 35, report_interval: 15 },
      wifi: { mode: "DEMO", ssid: "Browser-Simulator", ip: "127.0.0.1", mac: "de:mo:al:vi:k0:01" },
      uptime: 0.0,
      turnTicksLeft: 0,
      manualStopAtMs: 0,
      lastReportElapsed: 0,
      nextEventId: 2,
      events: [{ id: 1, t: 0.0, msg: "Demo simulator started" }]
    };
  }

  function demoAddEvent(msg) {
    var d = state.demo;
    d.events.push({ id: d.nextEventId++, t: Number(d.elapsed.toFixed(1)), msg: msg });
    if (d.events.length > 25) {
      d.events.shift();
    }
  }

  function stepDemoSim(dtSec) {
    var d = state.demo;
    d.uptime += dtSec;
    d.battery = Math.max(12, d.battery - (d.moving === "stopped" ? 0.005 : 0.03) * dtSec);

    if (d.mode === "explore") {
      d.elapsed += dtSec;
      if (d.turnTicksLeft > 0) {
        d.turnTicksLeft -= 1;
        d.moving = "turning";
        d.centerCm = Math.min(76, d.centerCm + 8);
        if (d.turnTicksLeft === 0) {
          d.moving = "forward";
          d.leds = { left: [0, 1, 0], right: [0, 1, 0] };
          d.illuminator = true;
        }
      } else {
        d.moving = "forward";
        d.centerCm = Math.max(6, d.centerCm - (d.config.explore_speed * 0.18 * dtSec) + (Math.random() - 0.45) * 1.4);
        if (d.centerCm <= d.config.safe_distance) {
          var angles = [-90, -45, 45, 90];
          var ang = angles[Math.floor(Math.random() * angles.length)];
          d.turns += 1;
          d.turnTicksLeft = 3;
          d.moving = "turning";
          d.leds = { left: [1, 0, 0], right: [1, 0, 0] };
          d.illuminator = false;
          demoAddEvent("Obstacle at " + d.centerCm.toFixed(1) + " cm -> turn " + (ang > 0 ? "+" : "") + ang + " deg");
        }
      }

      if (Math.random() < 0.08) {
        d.colorIndex = (d.colorIndex + 1) % d.colors.length;
      }

      if (d.elapsed - d.lastReportElapsed >= d.config.report_interval) {
        d.lastReportElapsed = d.elapsed;
        demoAddEvent(
          "Report: " + Math.round(d.battery) + "%, " + d.colors[d.colorIndex] + ", " +
          d.elapsed.toFixed(1) + "s, " + d.turns + " turns"
        );
      }
    } else if (d.mode === "manual") {
      if (d.moving !== "stopped" && Date.now() > d.manualStopAtMs) {
        d.moving = "stopped";
      }
      if (d.moving === "forward") {
        d.centerCm = Math.max(5, d.centerCm - 2.5);
      } else if (d.moving === "backward") {
        d.centerCm = Math.min(78, d.centerCm + 2.5);
      } else if (d.moving === "turning") {
        d.centerCm = clamp(d.centerCm + (Math.random() - 0.35) * 6, 8, 78);
      }
    }

    var base = d.centerCm;
    d.distance = {
      left: Number(clamp(base - 4 + (Math.random() - 0.5) * 6, 4, 80).toFixed(1)),
      center_left: Number(clamp(base - 1 + (Math.random() - 0.5) * 4, 4, 80).toFixed(1)),
      center: Number(clamp(base, 4, 80).toFixed(1)),
      center_right: Number(clamp(base + 1 + (Math.random() - 0.5) * 4, 4, 80).toFixed(1)),
      right: Number(clamp(base - 3 + (Math.random() - 0.5) * 6, 4, 80).toFixed(1))
    };

    var irBase = d.colors[d.colorIndex] === "BLACK" ? 680 : 120;
    d.line = {
      left: Math.round(irBase + Math.random() * 40),
      center: Math.round(irBase + Math.random() * 60),
      right: Math.round(irBase + Math.random() * 40)
    };

    return {
      mode: d.mode,
      moving: d.moving,
      battery: Math.round(d.battery),
      color: d.colors[d.colorIndex],
      distance: d.distance,
      line: d.line,
      elapsed: Number(d.elapsed.toFixed(1)),
      turns: d.turns,
      illuminator: d.illuminator,
      leds: d.leds,
      config: Object.assign({}, d.config),
      wifi: d.wifi,
      uptime: Number(d.uptime.toFixed(1)),
      events: d.events.slice()
    };
  }

  function handleDemoCommand(path, payload) {
    var d = state.demo;
    if (path === "/api/mode") {
      d.mode = payload.mode || "idle";
      if (d.mode === "explore") {
        if (payload.reset || d.elapsed === 0) {
          d.turns = 0;
          d.elapsed = 0;
          d.lastReportElapsed = 0;
        }
        d.leds = { left: [0, 1, 0], right: [0, 1, 0] };
        d.illuminator = true;
        demoAddEvent("Explore started");
      } else if (d.mode === "manual") {
        d.moving = "stopped";
        d.leds = { left: [0, 0, 1], right: [0, 0, 1] };
        demoAddEvent("Manual mode");
      } else {
        d.moving = "stopped";
        d.leds = { left: [0, 0, 0], right: [0, 0, 0] };
        d.illuminator = false;
        demoAddEvent("Idle mode");
      }
    } else if (path === "/api/drive") {
      d.mode = "manual";
      var act = payload.action;
      if (act === "stop") {
        d.moving = "stopped";
      } else if (act === "rotate") {
        var ang = Number(payload.angle) || 90;
        d.turns += 1;
        d.moving = "stopped";
        d.centerCm = clamp(d.centerCm + 12, 12, 76);
        demoAddEvent("Manual rotate " + (ang > 0 ? "+" : "") + ang + " deg");
      } else {
        d.moving = act === "forward" || act === "backward" ? act : "turning";
        d.manualStopAtMs = Date.now() + (Number(payload.duration_ms) || 1200);
      }
    } else if (path === "/api/leds") {
      if (Array.isArray(payload.left)) {
        d.leds.left = payload.left.slice();
      }
      if (Array.isArray(payload.right)) {
        d.leds.right = payload.right.slice();
      }
      if (typeof payload.illuminator === "boolean") {
        d.illuminator = payload.illuminator;
      }
    } else if (path === "/api/config") {
      if (payload.safe_distance !== undefined) d.config.safe_distance = clamp(Number(payload.safe_distance), 5, 80);
      if (payload.explore_speed !== undefined) d.config.explore_speed = clamp(Number(payload.explore_speed), 10, 70);
      if (payload.manual_speed !== undefined) d.config.manual_speed = clamp(Number(payload.manual_speed), 10, 80);
      if (payload.report_interval !== undefined) d.config.report_interval = clamp(Number(payload.report_interval), 2, 120);
      demoAddEvent("Config updated");
    } else if (path === "/api/reset") {
      d.turns = 0;
      d.elapsed = 0;
      d.lastReportElapsed = 0;
      d.events = [];
      state.clearedBeforeEventId = 0;
      demoAddEvent("Session reset");
    } else if (path === "/api/stop") {
      d.mode = "idle";
      d.moving = "stopped";
      d.turnTicksLeft = 0;
      d.illuminator = false;
      d.leds = { left: [0, 0, 0], right: [0, 0, 0] };
      demoAddEvent("Emergency stop");
    }
    updateTelemetryUI(stepDemoSim(0));
  }

  // -------------------------------------------------------------------------
  // HTTP Client & Non-Overlapping Poller
  // -------------------------------------------------------------------------
  function sendCommand(path, payload) {
    if (state.demoMode) {
      handleDemoCommand(path, payload || {});
      return Promise.resolve({ ok: true });
    }
    if (!state.baseUrl) {
      return Promise.resolve(null);
    }
    var controller = new AbortController();
    var timer = setTimeout(function () {
      controller.abort();
    }, 2500);

    return fetch(state.baseUrl + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {}),
      signal: controller.signal
    })
      .then(function (res) {
        if (!res.ok) {
          throw new Error("HTTP " + res.status);
        }
        return res.json();
      })
      .then(function (data) {
        if (path !== "/api/drive") {
          pollOnce(true);
        }
        return data;
      })
      .catch(function (err) {
        if (err && err.name !== "AbortError") {
          setConnectionStatus("reconnecting", "Cmd failed", null);
        }
        return null;
      })
      .finally(function () {
        clearTimeout(timer);
      });
  }

  function scheduleNextPoll() {
    clearTimeout(state.pollTimer);
    if (!state.connected && !state.demoMode) {
      return;
    }
    state.pollTimer = setTimeout(function () {
      pollOnce(false);
    }, state.pollRateMs);
  }

  function pollOnce(oneShot) {
    if (state.demoMode) {
      var snap = stepDemoSim(state.pollRateMs / 1000);
      setConnectionStatus("demo", "Demo Simulator", 1);
      updateTelemetryUI(snap);
      if (!oneShot) {
        scheduleNextPoll();
      }
      return;
    }

    if (!state.connected) {
      return;
    }
    if (state.inFlightController) {
      return;
    }

    var controller = new AbortController();
    state.inFlightController = controller;
    var timeoutId = setTimeout(function () {
      controller.abort();
    }, 2500);
    var t0 = performance.now();

    fetch(state.baseUrl + "/api/telemetry", {
      method: "GET",
      cache: "no-store",
      signal: controller.signal
    })
      .then(function (res) {
        if (!res.ok) {
          throw new Error("HTTP " + res.status);
        }
        return res.json();
      })
      .then(function (data) {
        var rtt = performance.now() - t0;
        state.failCount = 0;
        setConnectionStatus("connected", "Connected", rtt);
        updateTelemetryUI(data);
      })
      .catch(function () {
        state.failCount += 1;
        if (state.failCount >= 3) {
          setConnectionStatus("error", "Offline / Retrying", null);
        } else {
          setConnectionStatus("reconnecting", "Reconnecting...", null);
        }
      })
      .finally(function () {
        clearTimeout(timeoutId);
        state.inFlightController = null;
        if (!oneShot && state.connected && !state.demoMode) {
          scheduleNextPoll();
        }
      });
  }

  function connect() {
    stopDemo();
    state.baseUrl = normalizeBaseUrl(el.robotUrl.value);
    el.robotUrl.value = state.baseUrl;
    try {
      localStorage.setItem("alvik_url", state.baseUrl);
    } catch (e) {}

    state.connected = true;
    state.failCount = 0;
    el.connectBtn.textContent = "Disconnect";
    setConnectionStatus("reconnecting", "Connecting...", null);
    pollOnce(false);
  }

  function disconnect() {
    state.connected = false;
    clearTimeout(state.pollTimer);
    if (state.inFlightController) {
      state.inFlightController.abort();
      state.inFlightController = null;
    }
    stopDriveKeepAlive(false);
    el.connectBtn.textContent = "Connect";
    if (!state.demoMode) {
      setConnectionStatus("", "Disconnected", null);
    }
  }

  function startDemo() {
    disconnect();
    state.demoMode = true;
    state.demo = createDemoSim();
    state.chartHistory = [];
    state.clearedBeforeEventId = 0;
    el.demoBtn.classList.add("active");
    el.demoBtn.textContent = "Exit Demo";
    pollOnce(false);
  }

  function stopDemo() {
    if (!state.demoMode) {
      return;
    }
    state.demoMode = false;
    clearTimeout(state.pollTimer);
    stopDriveKeepAlive(false);
    el.demoBtn.classList.remove("active");
    el.demoBtn.textContent = "Demo Mode";
    if (!state.connected) {
      setConnectionStatus("", "Disconnected", null);
    }
  }

  // -------------------------------------------------------------------------
  // Manual Drive Keep-Alive & Keyboard Shortcuts
  // -------------------------------------------------------------------------
  function highlightDpad(action) {
    var btns = document.querySelectorAll("[data-drive]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].classList.toggle("active", btns[i].getAttribute("data-drive") === action);
    }
  }

  function startDriveKeepAlive(action) {
    if (action === "stop") {
      stopDriveKeepAlive(true);
      highlightDpad("stop");
      setTimeout(function () {
        if (state.activeDriveAction === null) {
          highlightDpad(null);
        }
      }, 150);
      return;
    }

    if (state.activeDriveAction === action) {
      return;
    }
    clearInterval(state.driveKeepAliveTimer);
    state.activeDriveAction = action;
    highlightDpad(action);

    var speed = Number(el.cfgManualSpd.value) || 35;
    sendCommand("/api/drive", { action: action, speed: speed, duration_ms: 900 });

    state.driveKeepAliveTimer = setInterval(function () {
      if (state.activeDriveAction === action) {
        var spd = Number(el.cfgManualSpd.value) || 35;
        sendCommand("/api/drive", { action: action, speed: spd, duration_ms: 900 });
      }
    }, 250);
  }

  function stopDriveKeepAlive(sendStopPacket) {
    var wasDriving = state.activeDriveAction !== null;
    state.activeDriveAction = null;
    clearInterval(state.driveKeepAliveTimer);
    state.driveKeepAliveTimer = null;
    highlightDpad(null);
    if (sendStopPacket && (wasDriving || state.connected || state.demoMode)) {
      sendCommand("/api/drive", { action: "stop" });
    }
  }

  function emergencyStop() {
    state.activeKeys = {};
    stopDriveKeepAlive(false);
    sendCommand("/api/stop", {});
  }

  function bindEvents() {
    el.connectBtn.addEventListener("click", function () {
      if (state.connected) {
        disconnect();
      } else {
        connect();
      }
    });

    el.robotUrl.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        connect();
      }
    });

    el.demoBtn.addEventListener("click", function () {
      if (state.demoMode) {
        stopDemo();
      } else {
        startDemo();
      }
    });

    el.emergencyStopBtn.addEventListener("click", emergencyStop);

    el.btnModeExplore.addEventListener("click", function () {
      sendCommand("/api/mode", { mode: "explore" });
    });
    el.btnModeManual.addEventListener("click", function () {
      sendCommand("/api/mode", { mode: "manual" });
    });
    el.btnModeIdle.addEventListener("click", function () {
      sendCommand("/api/mode", { mode: "idle" });
    });
    el.btnReset.addEventListener("click", function () {
      state.clearedBeforeEventId = 0;
      sendCommand("/api/reset", {});
    });

    // D-pad Pointer Events
    var dpadBtns = document.querySelectorAll("[data-drive]");
    for (var i = 0; i < dpadBtns.length; i++) {
      (function (btn) {
        var action = btn.getAttribute("data-drive");
        btn.addEventListener("pointerdown", function (e) {
          e.preventDefault();
          startDriveKeepAlive(action);
        });
        btn.addEventListener("pointerup", function () {
          if (action !== "stop") {
            stopDriveKeepAlive(true);
          }
        });
        btn.addEventListener("pointercancel", function () {
          if (action !== "stop") {
            stopDriveKeepAlive(true);
          }
        });
        btn.addEventListener("pointerleave", function () {
          if (action !== "stop" && state.activeDriveAction === action) {
            stopDriveKeepAlive(true);
          }
        });
      })(dpadBtns[i]);
    }

    // One-shot rotation buttons
    var rotBtns = document.querySelectorAll("[data-rotate]");
    for (var r = 0; r < rotBtns.length; r++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var angle = Number(btn.getAttribute("data-rotate"));
          sendCommand("/api/drive", { action: "rotate", angle: angle });
        });
      })(rotBtns[r]);
    }

    // Illuminator toggle
    el.illuminatorToggle.addEventListener("change", function () {
      sendCommand("/api/leds", { illuminator: el.illuminatorToggle.checked });
    });

    // Config sliders
    var sliderDefs = [
      { input: el.cfgSafeDist, badge: el.valSafeDist, unit: " cm" },
      { input: el.cfgExploreSpd, badge: el.valExploreSpd, unit: " RPM" },
      { input: el.cfgManualSpd, badge: el.valManualSpd, unit: " RPM" },
      { input: el.cfgReportInt, badge: el.valReportInt, unit: " s" }
    ];

    function pushConfig() {
      sendCommand("/api/config", {
        safe_distance: Number(el.cfgSafeDist.value),
        explore_speed: Number(el.cfgExploreSpd.value),
        manual_speed: Number(el.cfgManualSpd.value),
        report_interval: Number(el.cfgReportInt.value)
      });
    }

    for (var s = 0; s < sliderDefs.length; s++) {
      (function (def) {
        def.input.addEventListener("input", function () {
          state.isAdjustingConfig = true;
          def.badge.textContent = def.input.value + def.unit;
        });
        def.input.addEventListener("change", function () {
          state.isAdjustingConfig = false;
          clearTimeout(state.configDebounceTimer);
          state.configDebounceTimer = setTimeout(pushConfig, 120);
        });
      })(sliderDefs[s]);
    }

    el.applyConfigBtn.addEventListener("click", function () {
      state.isAdjustingConfig = false;
      pushConfig();
    });

    el.pollRateSelect.addEventListener("change", function () {
      state.pollRateMs = Number(el.pollRateSelect.value) || 400;
      if (state.connected || state.demoMode) {
        scheduleNextPoll();
      }
    });

    el.clearLogBtn.addEventListener("click", function () {
      if (state.latestTelemetry && Array.isArray(state.latestTelemetry.events)) {
        var evs = state.latestTelemetry.events;
        if (evs.length) {
          state.clearedBeforeEventId = evs[evs.length - 1].id;
        }
        renderEvents(evs);
      } else {
        el.eventLog.innerHTML = '<div class="log-empty">Log cleared.</div>';
      }
    });

    el.exportCsvBtn.addEventListener("click", exportCsv);

    // Keyboard Controls
    var KEY_MAP = {
      "KeyW": "forward",
      "ArrowUp": "forward",
      "KeyS": "backward",
      "ArrowDown": "backward",
      "KeyA": "left",
      "ArrowLeft": "left",
      "KeyD": "right",
      "ArrowRight": "right"
    };

    window.addEventListener("keydown", function (e) {
      var active = document.activeElement;
      var tag = active ? active.tagName : "";
      var inField = tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA";

      if (e.code === "Escape") {
        e.preventDefault();
        emergencyStop();
        return;
      }
      if (inField) {
        return;
      }

      if (e.code === "Space") {
        e.preventDefault();
        emergencyStop();
        return;
      }

      if (e.code === "KeyE" && !e.repeat) {
        e.preventDefault();
        var currentMode = state.latestTelemetry ? state.latestTelemetry.mode : "idle";
        sendCommand("/api/mode", { mode: currentMode === "explore" ? "idle" : "explore" });
        return;
      }

      var action = KEY_MAP[e.code];
      if (action) {
        e.preventDefault();
        state.activeKeys[e.code] = action;
        startDriveKeepAlive(action);
      }
    });

    window.addEventListener("keyup", function (e) {
      if (!state.activeKeys[e.code]) {
        return;
      }
      delete state.activeKeys[e.code];
      var remainingCodes = Object.keys(state.activeKeys);
      if (remainingCodes.length > 0) {
        startDriveKeepAlive(state.activeKeys[remainingCodes[remainingCodes.length - 1]]);
      } else {
        stopDriveKeepAlive(true);
      }
    });

    window.addEventListener("blur", function () {
      state.activeKeys = {};
      if (state.activeDriveAction !== null) {
        stopDriveKeepAlive(true);
      }
    });

    window.addEventListener("resize", renderChart);
  }

  // -------------------------------------------------------------------------
  // Boot Initialization
  // -------------------------------------------------------------------------
  function init() {
    cacheElements();
    initRadarSvg();
    buildLedSwatches(el.leftLedSwatches, "left");
    buildLedSwatches(el.rightLedSwatches, "right");
    bindEvents();
    renderChart();

    var proto = window.location.protocol;
    if (proto === "http:" || proto === "https:") {
      el.robotUrl.value = window.location.origin;
      connect();
    } else {
      var saved = "";
      try {
        saved = localStorage.getItem("alvik_url") || "";
      } catch (e) {}
      el.robotUrl.value = saved || "http://192.168.4.1";
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
