# Social & Screenshot Assets

All images in this folder are **real captures/compositions** — no
fabricated UI, no fake data presented as physical measurements.

## LinkedIn/ — actual application captures + portfolio cards

| File | Source | Dimensions |
|---|---|---|
| `react-overview.png` | React dashboard, Energy Overview page (live simulator telemetry) | 1600×950 |
| `react-intelligence.png` | React dashboard, AI Intelligence page (live mode) | 1600×1100 |
| `react-devices.png` | React dashboard, Devices & System page | 1600×950 |
| `grafana-dashboard.png` | Grafana "Energy Overview" dashboard | 1600×950 |
| `fastapi-swagger.png` | FastAPI Swagger UI (`/docs`) | 1600×950 |

Additional verified captures in the same folder
(`intelligence-demo.png`, `intelligence-demo-forecast.png`,
`intelligence-live-insufficient.png`, `grafana-login.png`,
`homeassistant-login.png`, `wokwi-*.png` simulation captures).

**Honest-data notes**
- React/Grafana screenshots show **simulator-generated telemetry**
  (`meter_driver="simulator"`) — not physical meter readings.
- `intelligence-demo*.png` shows the **synthetic demonstration
  dataset** — metrics describe the generator, not real-world accuracy.
- No Home Assistant UI screenshot is included (interactive login
  required); HA integration is verified via MQTT entities/automations.

## Instagram/ — 5-slide carousel (1080×1350)

| File | Content |
|---|---|
| `slide-01-project-intro.png` | Project introduction: IoT + AI + smart energy monitoring |
| `slide-02-architecture.png` | SDM120 → RS-485 → ESP32 → MQTT → backend → dashboards → AI/ML; hardware labelled "not validated" |
| `slide-03-live-dashboard.png` | Real React dashboard screenshot; simulator telemetry disclosed |
| `slide-04-ai-intelligence.png` | Real Intelligence demo screenshot; synthetic-data disclosure |
| `slide-05-tech-stack.png` | ESP32, Python, FastAPI, MQTT, React, InfluxDB, Grafana, Home Assistant, scikit-learn + repo URL |

## LinkedIn/ — portfolio cards (1200×627)

| File | Content |
|---|---|
| `project-overview.png` | Architecture chain + validation-pending disclosure + repo URL |
| `energy-dashboard.png` | Real dashboard screenshot + metric highlights |
| `ai-intelligence.png` | Real Intelligence screenshot + ML capabilities + tech stack |

## Regenerating

```bash
python scripts/make_social_assets.py   # requires Pillow + the screenshots above
```

## Physical hardware disclosure (all assets)

ESP32 firmware and the SDM120 Modbus driver are implemented and
compile-verified; **physical hardware validation is pending**. All
telemetry shown is simulator- or synthetic-generated. Mains wiring
requires a qualified electrician. See `docs/HARDWARE_VALIDATION_STATUS.md`.
