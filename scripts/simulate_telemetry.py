#!/usr/bin/env python3
"""Hardware-independent telemetry simulator.

Publishes contract-compliant JSON payloads to the MQTT broker, emulating an
ESP32 energy node. This is SOFTWARE SIMULATION ONLY - it produces no real
measurements and must never be reported as physical data.

Usage:
    py scripts/simulate_telemetry.py --broker localhost --port 1883 \
        --username energy_node --password secret --interval 2

    # Dry-run (no broker needed): prints payloads to stdout
    py scripts/simulate_telemetry.py --dry-run --interval 2

Requires paho-mqtt for live publishing:  pip install paho-mqtt
"""

import argparse
import json
import math
import random
import sys
import time
from datetime import datetime, timezone

SCHEMA_VERSION = "1.0"
TOPIC_TELEMETRY = "home/energy/v1/main"
TOPIC_STATUS = "home/energy/v1/node1/status"


def build_payload(device_id: str, sim_seconds: float) -> dict:
    """Generate a plausible simulated reading.

    Values follow a simple daily-ish load curve plus noise. This is NOT a
    physical measurement - it exists only to exercise the pipeline.
    """
    t = sim_seconds
    base_load = 350 + 250 * math.sin(t / 900.0) + 100 * math.sin(t / 120.0)
    base_load = max(60.0, base_load + random.uniform(-30, 30))

    voltage = 230.0 + random.uniform(-3.0, 3.0)
    power_factor = round(random.uniform(0.85, 0.99), 3)
    current = round(base_load / (voltage * power_factor), 2)
    real_power = round(base_load, 1)
    apparent_power = round(real_power / power_factor, 2)
    frequency = round(50.0 + random.uniform(-0.15, 0.15), 2)
    energy_kwh = round(12.0 + t / 3600.0 * (real_power / 1000.0), 3)

    return {
        "schema_version": SCHEMA_VERSION,
        "device_id": device_id,
        "device_name": "Simulated Energy Node",
        "firmware_version": "sim-1.0.0",
        "meter_driver": "simulator",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "time_source": "ntp",
        "uptime_ms": int(t * 1000),
        "wifi": True,
        "measurement_status": "ok",
        "voltage": round(voltage, 1),
        "current": current,
        "real_power": real_power,
        "apparent_power": apparent_power,
        "power_factor": power_factor,
        "frequency": frequency,
        "energy_kwh": energy_kwh,
    }


def build_status(device_id: str) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "device_id": device_id,
        "device_name": "Simulated Energy Node",
        "firmware_version": "sim-1.0.0",
        "meter_driver": "simulator",
        "status": "online",
        "wifi": True,
        "mqtt": True,
        "meter_errors": 0,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "time_source": "ntp",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="MQTT telemetry simulator (no hardware)")
    ap.add_argument("--broker", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--username", default="")
    ap.add_argument("--password", default="")
    ap.add_argument("--client-id", default="sim-energy-node-001")
    ap.add_argument("--device-id", default="energy-node-001")
    ap.add_argument("--topic", default=TOPIC_TELEMETRY)
    ap.add_argument("--status-topic", default=TOPIC_STATUS)
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--dry-run", action="store_true",
                    help="print payloads instead of publishing")
    ap.add_argument("--count", type=int, default=0,
                    help="number of messages (0 = forever)")
    args = ap.parse_args()

    client = None
    if not args.dry_run:
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            print("paho-mqtt not installed. Run: pip install paho-mqtt\n"
                  "Or use --dry-run.", file=sys.stderr)
            return 2
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                             client_id=args.client_id)
        if args.username:
            client.username_pw_set(args.username, args.password)
        client.connect(args.broker, args.port, keepalive=30)
        client.loop_start()
        client.publish(args.status_topic, json.dumps(build_status(args.device_id)),
                       retain=True)
        print(f"[sim] publishing to {args.broker}:{args.port} "
              f"topic={args.topic}")
    else:
        print("[sim] DRY-RUN - no broker connection, printing payloads")

    start = time.monotonic()
    sent = 0
    try:
        while True:
            payload = build_payload(args.device_id, time.monotonic() - start)
            body = json.dumps(payload)
            if args.dry_run:
                print(body, flush=True)
            else:
                client.publish(args.topic, body)
            sent += 1
            if args.count and sent >= args.count:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    finally:
        if client is not None:
            client.loop_stop()
            client.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
