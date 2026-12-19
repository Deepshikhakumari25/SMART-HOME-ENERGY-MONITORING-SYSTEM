"""Temporary verification helper: subscribe to the public Wokwi test broker
and dump telemetry published by the Wokwi-simulated node.

This is NOT part of the application - it is a throwaway check used to
verify that the Wokwi ESP32 firmware publishes schema-v1 telemetry.
"""
import json
import sys
import time

import paho.mqtt.client as mqtt

BROKER = "broker.hivemq.com"
PORT = 1883
TOPICS = ["home/energy/v1/#"]
DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 90.0

seen = []


def on_connect(client, userdata, flags, rc, properties=None):
    print(f"[sub] connected rc={rc}", flush=True)
    for t in TOPICS:
        client.subscribe(t)
        print(f"[sub] subscribed {t}", flush=True)


def on_message(client, userdata, msg):
    payload = msg.payload.decode("utf-8", "replace")
    print(f"\n===== {msg.topic} =====", flush=True)
    print(payload, flush=True)
    try:
        seen.append((msg.topic, json.loads(payload)))
    except Exception:
        pass


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="wokwi-verify-sub")
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT, keepalive=30)
client.loop_start()

deadline = time.time() + DURATION
try:
    while time.time() < deadline:
        time.sleep(0.5)
finally:
    client.loop_stop()
    client.disconnect()

telemetry = [p for t, p in seen if t == "home/energy/v1/main"]
status = [p for t, p in seen if t != "home/energy/v1/main"]
wokwi = [p for p in telemetry if p.get("device_id") == "wokwi-energy-node-001"]
print(f"\n===== SUMMARY =====")
print(f"messages={len(seen)} telemetry={len(telemetry)} status={len(status)} wokwi_node={len(wokwi)}")
if wokwi:
    print("sample telemetry:")
    print(json.dumps(wokwi[-1], indent=2)[:3000])
