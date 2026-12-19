"""Generate Instagram (1080x1350) and LinkedIn (1200x627) portfolio cards.

All images embed REAL application screenshots captured from the running
system. No fabricated UI. Dark navy + emerald theme.
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_IG = os.path.join(ROOT, "screenshots", "Instagram")
OUT_LI = os.path.join(ROOT, "screenshots", "LinkedIn")

NAVY = (11, 18, 32)        # #0B1220
NAVY2 = (15, 20, 36)       # #0F1420
CARD = (23, 30, 46)        # #171E2E
EMERALD = (16, 185, 129)   # #10B981
EMERALD_LT = (52, 211, 153)  # #34D399
WHITE = (230, 235, 245)
MUTED = (139, 150, 173)
AMBER = (240, 180, 41)
PURPLE = (139, 92, 246)

REPO = "github.com/Deepshikhakumari25/SMART-HOME-ENERGY-MONITORING-SYSTEM"

FONTS = {
    "title": r"C:\Windows\Fonts\arialbd.ttf",
    "body": r"C:\Windows\Fonts\arial.ttf",
    "bold": r"C:\Windows\Fonts\arialbd.ttf",
}
_font_cache = {}

def font(kind, size):
    key = (kind, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(FONTS[kind], size)
    return _font_cache[key]

def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def draw_wrapped(draw, xy, text, fnt, fill, max_w, leading=None):
    leading = leading or int(fnt.size * 1.35)
    y = xy[1]
    for line in wrap(draw, text, fnt, max_w):
        draw.text((xy[0], y), line, font=fnt, fill=fill)
        y += leading
    return y

def paste_fit(canvas, img_path, box, radius=14):
    """Paste screenshot scaled to fit box (x,y,w,h), centered."""
    im = Image.open(img_path).convert("RGB")
    bw, bh = box[2], box[3]
    scale = min(bw / im.width, bh / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    x = box[0] + (bw - nw) // 2
    y = box[1] + (bh - nh) // 2
    # rounded corner mask
    mask = Image.new("L", (nw, nh), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, nw - 1, nh - 1], radius=radius, fill=255)
    canvas.paste(im, (x, y), mask)
    return (x, y, nw, nh)

def header(draw, W, kicker, title, sub=None):
    draw.text((60, 56), kicker, font=font("bold", 20), fill=EMERALD)
    y = draw_wrapped(draw, (60, 92), title, font("title", 52), WHITE, W - 120)
    if sub:
        draw_wrapped(draw, (60, y + 8), sub, font("body", 24), MUTED, W - 120)

def footer(draw, W, H, text, color=MUTED, size=18):
    draw.text((60, H - 64), text, font=font("body", size), fill=color)

def chip(draw, xy, text, fill=EMERALD, fg=NAVY, size=20):
    f = font("bold", size)
    w = draw.textlength(text, font=f) + 36
    h = size + 22
    draw.rounded_rectangle([xy[0], xy[1], xy[0] + w, xy[1] + h], radius=h // 2, fill=fill)
    draw.text((xy[0] + 18, xy[1] + 8), text, font=f, fill=fg)
    return w

# ---------------------------------------------------------------- slides

def slide_intro():
    W, H = 1080, 1350
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    # accent bar
    d.rectangle([0, 0, W, 10], fill=EMERALD)
    header(d, W,
           "SMART HOME ENERGY · IoT + AI",
           "AI-Enabled Smart Home\nEnergy Monitoring System",
           "End-to-end pipeline: meter → MQTT → backend → dashboards → ML")
    # flow chips vertical
    steps = [
        ("SDM120 meter", "Modbus RTU energy metering", AMBER),
        ("ESP32 node", "firmware compiled · flash pending", AMBER),
        ("MQTT telemetry", "Mosquitto · auth + ACLs + TLS", EMERALD_LT),
        ("FastAPI + SQLite", "REST API · ML pipeline", EMERALD_LT),
        ("React · Grafana · HA", "live dashboards", EMERALD_LT),
        ("AI intelligence", "forecast · anomalies · insights", PURPLE),
    ]
    y = 430
    for name, desc, col in steps:
        d.rounded_rectangle([60, y, W - 60, y + 92], radius=14, fill=CARD)
        d.rectangle([60, y, 72, y + 92], fill=col)
        d.text((96, y + 16), name, font=font("bold", 26), fill=WHITE)
        d.text((96, y + 50), desc, font=font("body", 20), fill=MUTED)
        y += 110
    d.text((60, y + 16), "Hardware validation: PENDING — simulated telemetry only",
           font=font("bold", 20), fill=AMBER)
    footer(d, W, H, REPO, MUTED, 18)
    c.save(os.path.join(OUT_IG, "slide-01-project-intro.png"))


def slide_arch():
    W, H = 1080, 1350
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 10], fill=EMERALD)
    header(d, W, "SYSTEM ARCHITECTURE",
           "From meter to intelligence",
           "Physical layer implemented in firmware — validation pending")
    chain = [
        ("SDM120", "energy meter", "hw"),
        ("RS-485", "isolated link", "hw"),
        ("ESP32", "Wi-Fi node", "hw"),
        ("MQTT", "Mosquitto", "sw"),
        ("Backend", "FastAPI+SQLite", "sw"),
        ("Dashboards", "React·Grafana·HA", "sw"),
        ("AI/ML", "forecast+anomaly", "ai"),
    ]
    colors = {"hw": AMBER, "sw": EMERALD_LT, "ai": PURPLE}
    y = 420
    for i, (name, desc, kind) in enumerate(chain):
        col = colors[kind]
        d.rounded_rectangle([60, y, W - 60, y + 96], radius=14, fill=CARD,
                            outline=col, width=2)
        d.text((92, y + 14), name, font=font("title", 34), fill=col)
        d.text((92, y + 56), desc, font=font("body", 20), fill=MUTED)
        tag = {"hw": "HARDWARE · not validated", "sw": "SOFTWARE · verified",
               "ai": "ML · synthetic demo"}[kind]
        d.text((W - 92 - d.textlength(tag, font=font("body", 16)), y + 40),
               tag, font=font("body", 16), fill=col)
        if i < len(chain) - 1:
            d.polygon([(W // 2 - 8, y + 104), (W // 2 + 8, y + 104),
                       (W // 2, y + 118)], fill=EMERALD_LT)
        y += 132
    footer(d, W, H,
           "ESP32 firmware + SDM120 Modbus driver implemented & compile-verified · "
           "physical testing pending · mains work = qualified electrician",
           AMBER, 18)
    c.save(os.path.join(OUT_IG, "slide-02-architecture.png"))


def slide_dashboard():
    W, H = 1080, 1350
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 10], fill=EMERALD)
    header(d, W, "LIVE ENERGY DASHBOARD",
           "Real-time telemetry, honestly labelled",
           "React SPA · FastAPI REST · MQTT → SQLite pipeline")
    paste_fit(c, os.path.join(ROOT, "screenshots", "LinkedIn",
                              "react-overview.png"),
              (60, 320, W - 120, 780))
    y = 1140
    for t in ["Energy monitoring", "Live power metrics", "Device status"]:
        w = chip(d, (60, y), t, EMERALD)
        # position next chip
        # simple: draw sequentially using returned width
        # (recompute x manually below)
        y += 0  # placeholder
    # draw chips in a row properly
    x = 60
    y = 1140
    for t in ["Energy monitoring", "Live power metrics", "Device status"]:
        f = font("bold", 20)
        w = d.textlength(t, font=f) + 36
        d.rounded_rectangle([x, y, x + w, y + 42], radius=21, fill=EMERALD)
        d.text((x + 18, y + 10), t, font=f, fill=NAVY)
        x += w + 16
    d.text((60, 1210),
           "Telemetry source: SIMULATOR (meter_driver=\"simulator\") — not a physical meter",
           font=font("bold", 19), fill=AMBER)
    footer(d, W, H, REPO, MUTED, 18)
    c.save(os.path.join(OUT_IG, "slide-03-live-dashboard.png"))


def slide_ai():
    W, H = 1080, 1350
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 10], fill=PURPLE)
    header(d, W, "AI INTELLIGENCE",
           "Forecasting · anomalies · recommendations",
           "Same ML pipeline — demo mode runs on isolated synthetic data")
    paste_fit(c, os.path.join(ROOT, "screenshots", "LinkedIn",
                              "intelligence-demo.png"),
              (60, 320, W - 120, 760))
    x, y = 60, 1120
    for t in ["24 h forecast", "Anomaly detection", "Insights", "Synthetic demo"]:
        f = font("bold", 20)
        w = d.textlength(t, font=f) + 36
        d.rounded_rectangle([x, y, x + w, y + 42], radius=21, fill=PURPLE)
        d.text((x + 18, y + 10), t, font=f, fill=WHITE)
        x += w + 16
    d.text((60, 1196),
           "SYNTHETIC DEMONSTRATION DATA — metrics describe the generator, "
           "NOT real-world accuracy",
           font=font("bold", 18), fill=AMBER)
    footer(d, W, H, REPO, MUTED, 18)
    c.save(os.path.join(OUT_IG, "slide-04-ai-intelligence.png"))


def slide_stack():
    W, H = 1080, 1350
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 10], fill=EMERALD)
    header(d, W, "TECHNOLOGY STACK",
           "Full-stack IoT + ML engineering",
           "Firmware to dashboard, all open-source")
    stack = [
        ("Firmware", "C++ · PlatformIO · Arduino · ESP32 · Modbus RTU · OTA"),
        ("Messaging", "MQTT · Mosquitto · ACLs · TLS"),
        ("Backend", "Python · FastAPI · Pydantic · SQLite"),
        ("ML", "scikit-learn · HistGradientBoosting · IQR anomaly fences"),
        ("Data", "InfluxDB · Telegraf"),
        ("Frontend", "React · TypeScript · Vite · Vitest"),
        ("Ops", "Docker Compose · Grafana · Home Assistant · GitHub Actions-ready CI"),
    ]
    y = 380
    for cat, items in stack:
        d.text((60, y), cat.upper(), font=font("bold", 22), fill=EMERALD_LT)
        d.text((60, y + 34), items, font=font("body", 24), fill=WHITE)
        y += 100
    d.rounded_rectangle([60, y + 10, W - 60, y + 110], radius=16,
                        fill=CARD, outline=EMERALD, width=2)
    d.text((90, y + 40), "github.com/Deepshikhakumari25/", font=font("bold", 26),
           fill=WHITE)
    d.text((90, y + 78), "SMART-HOME-ENERGY-MONITORING-SYSTEM", font=font("bold", 26),
           fill=EMERALD_LT)
    footer(d, W, H, "Physical hardware validation pending — simulated telemetry verified",
           AMBER, 18)
    c.save(os.path.join(OUT_IG, "slide-05-tech-stack.png"))

# ------------------------------------------------------------- linkedin

def li_overview():
    W, H = 1200, 627
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 8], fill=EMERALD)
    d.text((56, 48), "PROJECT OVERVIEW", font=font("bold", 20), fill=EMERALD)
    d.text((56, 84), "AI-Enabled Smart Home Energy Monitoring", font=font("title", 44), fill=WHITE)
    d.text((56, 150), "ESP32 + SDM120 Modbus → MQTT → FastAPI → React · Grafana · Home Assistant → ML",
           font=font("body", 22), fill=MUTED)
    steps = ["SDM120 meter", "RS-485", "ESP32", "MQTT", "FastAPI+SQLite",
             "React", "Grafana", "Home Assistant", "AI/ML"]
    x, y = 56, 250
    for i, s in enumerate(steps):
        col = AMBER if i < 3 else (PURPLE if i == len(steps) - 1 else EMERALD_LT)
        f = font("bold", 18)
        w = d.textlength(s, font=f) + 28
        d.rounded_rectangle([x, y, x + w, y + 40], radius=20, fill=CARD, outline=col, width=2)
        d.text((x + 14, y + 9), s, font=f, fill=col)
        x += w + 12
        if x > W - 160:
            x = 56
            y += 58
    d.text((56, 520), "Firmware + SDM120 driver implemented & compile-verified · physical validation PENDING · simulated telemetry",
           font=font("bold", 19), fill=AMBER)
    d.text((56, 560), REPO, font=font("body", 20), fill=MUTED)
    c.save(os.path.join(OUT_LI, "project-overview.png"))


def li_dashboard():
    W, H = 1200, 627
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    paste_fit(c, os.path.join(ROOT, "screenshots", "LinkedIn",
                              "react-overview.png"),
              (56, 30, 760, 567))
    d.text((860, 80), "LIVE ENERGY DASHBOARD", font=font("bold", 22), fill=EMERALD)
    d.text((860, 120), "Real-time telemetry", font=font("title", 38), fill=WHITE)
    for i, t in enumerate(["Energy monitoring", "Power metrics (V/A/W/VA/PF/Hz)",
                           "Cumulative kWh", "Device status"]):
        d.text((860, 190 + i * 52), "• " + t, font=font("body", 21), fill=MUTED)
    d.text((860, 430), "Source: simulator-labelled", font=font("bold", 19), fill=AMBER)
    d.text((860, 460), "MQTT telemetry — not a", font=font("body", 18), fill=MUTED)
    d.text((860, 484), "physical meter", font=font("body", 18), fill=MUTED)
    d.text((860, 560), REPO, font=font("body", 17), fill=MUTED)
    c.save(os.path.join(OUT_LI, "energy-dashboard.png"))


def li_ai():
    W, H = 1200, 627
    c = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(c)
    paste_fit(c, os.path.join(ROOT, "screenshots", "LinkedIn",
                              "intelligence-demo.png"),
              (56, 30, 700, 567))
    d.text((800, 70), "AI INTELLIGENCE", font=font("bold", 22), fill=PURPLE)
    d.text((800, 108), "Forecast + detect + advise", font=font("title", 36), fill=WHITE)
    for i, t in enumerate(["24 h energy forecast (HGB)",
                           "Anomaly detection (IQR fences)",
                           "Rule-based recommendations",
                           "Isolated synthetic demo mode"]):
        d.text((800, 185 + i * 50), "• " + t, font=font("body", 20), fill=MUTED)
    d.text((800, 420), "SYNTHETIC DEMO DATA —", font=font("bold", 18), fill=AMBER)
    d.text((800, 444), "not real-world accuracy", font=font("bold", 18), fill=AMBER)
    stack = "ESP32 · Python · FastAPI · MQTT · React · InfluxDB · Grafana · Home Assistant · scikit-learn"
    d.text((800, 500), stack, font=font("body", 15), fill=EMERALD_LT)
    d.text((800, 560), REPO, font=font("body", 16), fill=MUTED)
    c.save(os.path.join(OUT_LI, "ai-intelligence.png"))


def main():
    os.makedirs(OUT_IG, exist_ok=True)
    os.makedirs(OUT_LI, exist_ok=True)
    slide_intro(); slide_arch(); slide_dashboard(); slide_ai(); slide_stack()
    li_overview(); li_dashboard(); li_ai()
    print("generated:")
    for d_ in (OUT_IG, OUT_LI):
        for f in sorted(os.listdir(d_)):
            p = os.path.join(d_, f)
            print(" ", p, Image.open(p).size)

if __name__ == "__main__":
    main()
