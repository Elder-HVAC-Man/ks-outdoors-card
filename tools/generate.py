"""Generates the Outdoors Card plugin's manifest and card template.

    python tools/generate.py .

The card is one vector drawing so the temperature can be sized to the card
(only a drawing knows its own size, box.w x box.h). The card's background is
the alarm color: disarmed / armed / the skin's card color when the alarm is
unavailable. There is no alarm text or icon on purpose.

The weather entity is the card's own `entity`: Kiosk Satellite fills `forecast`
from it (a separate `forecast_entity` setting left `forecast` empty on 2026.12.23),
and a tap opens its more-info, which is harmless.

Expressions have no variables before Kiosk Satellite 2026.12.10 (`let`), so
values are bound once with one-item `repeat`s, as the Clock & Date Card does.
That keeps the plugin working on 2026.12.3.
"""
import json
import pathlib
import sys

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
VERSION = "0.4.0"

# ── Values read from Home Assistant ───────────────────────────────────
TEMP_N = "num(state(config.temperature))"
# Rounded once, in tenths, so 67.96 carries to 68.0 and -0.4 keeps its sign.
TEMP_10 = f"round({TEMP_N} * 10)"
TEMP_WHOLE = (f"({TEMP_N} == null ? '--' : ({TEMP_10} < 0 ? '-' : '') + "
              f"str(floor(abs({TEMP_10}) / 10)))")
TEMP_TENTH = f"({TEMP_N} == null ? '' : '.' + str(abs({TEMP_10}) % 10))"

ALARM = "state(config.alarm)"
ALARM_OK = f"({ALARM} != null && {ALARM} != 'unavailable' && {ALARM} != 'unknown')"
BG = (f"={ALARM_OK} ? ({ALARM} == 'disarmed' ? (config.disarmed_color ?? '#2e8b57') "
      f": (config.armed_color ?? '#ff0000')) : skin.card")
FG = f"={ALARM_OK} ? '#ffffff' : skin.text"

F0 = "forecast[0]"
HILO = (f"({F0}.temperature == null ? '--' : "
        f"({F0}.templow != null ? 'L ' + round({F0}.templow) + '°  ' : '') + "
        f"'H ' + round({F0}.temperature) + '°')")
RAIN = (f"({F0}.precipitation_probability == null ? '--' : "
        f"round({F0}.precipitation_probability) + '% rain')")
WIND_N = "num(state(config.wind))"
DIR = "(state(config.wind_direction) ?? '')"
WIND = (f"({WIND_N} == null ? '--' : round({WIND_N}) + ' mph' + "
        f"((len({DIR}) > 0 && len({DIR}) <= 3) ? ' ' + upper({DIR}) : ''))")
TIME = "lower(time(now))"

COND = "k[2]"  # bound once below
ICONS = [
    ("sunny", "mdi:weather-sunny"), ("clear-night", "mdi:weather-night"),
    ("partlycloudy", "mdi:weather-partly-cloudy"), ("cloudy", "mdi:weather-cloudy"),
    ("rainy", "mdi:weather-rainy"), ("pouring", "mdi:weather-pouring"),
    ("lightning", "mdi:weather-lightning"), ("lightning-rainy", "mdi:weather-lightning-rainy"),
    ("snowy", "mdi:weather-snowy"), ("snowy-rainy", "mdi:weather-snowy-rainy"),
    ("hail", "mdi:weather-hail"), ("fog", "mdi:weather-fog"), ("windy", "mdi:weather-windy"),
]
COND_ICON = "'mdi:thermometer'"
for cond, icon in reversed(ICONS):
    COND_ICON = f"({COND} == '{cond}' ? '{icon}' : {COND_ICON})"

# [icon, text, average character width in font sizes (Roboto), for centering]
LINE_TIME = f"['mdi:clock-outline', {TIME}, 0.53]"
LINE_HILO = f"['cond', {HILO}, 0.44]"  # icon looked up in the icon op
LINE_RAIN = f"['mdi:umbrella-outline', {RAIN}, 0.49]"
LINE_WIND = f"['mdi:weather-windy', {WIND}, 0.57]"
LINES = (f"(config.show_time ? [{LINE_TIME}, {LINE_HILO}, {LINE_RAIN}, {LINE_WIND}] "
         f": [{LINE_HILO}, {LINE_RAIN}, {LINE_WIND}])")

# ── Layout, in the drawing's own pixels ───────────────────────────────
# Roboto semibold: digits 0.575 of the font size.
# Body text averages about 0.55 per character. Each right-hand line is
# 1.45 font sizes tall, with an icon 1.15 wide and a 0.45 gap before the text.
# The tenths are small, on the big digits' baseline, with no degree sign: ".5" is
# 0.855 of its own size wide, so at 0.46 it takes 0.4 of the big size. A text's
# middle is 0.3415 of its size above its baseline.
# A small "F" (UNIT, of the big size) sits over the tenths digit, its top level
# with the big digits' top (digits reach 0.37 of their size above their middle).
#   k = [whole degrees, lines, weather condition, tenths]
#   m = [pad, left width, temperature size, line size]
#   c = [where the big digits end and the tenths start, left edge of the lines]
# Sizes come from the left/right split. The width left over (FREE) is then shared
# 30% left, 40% between the temperature and the lines, 30% right, so the group is
# centered in the card.
PAD = "(box.h * 0.07)"
GAP = "(box.w * 0.05)"  # kept free when sizing the lines
LEFT_W = f"(box.w * clamp(num(config.split ?? 50), 30, 70) / 100)"
TENTH_W, TENTH, MID = 0.4, 0.46, 0.3415
UNIT = 0.28
# Centered over the tenths digit: past the point (0.285) plus half a digit, less half an F (0.56).
UNIT_X = round(TENTH * (0.285 + 0.575 / 2) - UNIT * 0.56 / 2, 4)
UNIT_Y = round(0.37 * (1 - UNIT), 4)
T_W = f"(len(k[0]) * 0.575 + {TENTH_W})"
MAXC = ("max(len(k[1][0][1]), len(k[1][1][1]), len(k[1][2][1]), "
        "len(k[1][3] != null ? k[1][3][1] : ''))")
T_SIZE = f"clamp(min((box.h - 2 * {PAD}) / 0.78, ({LEFT_W} - 2 * {PAD}) / {T_W}), 10, 600)"
L_SIZE = (f"clamp(min((box.h - 2 * {PAD}) / (len(k[1]) * 1.45), "
          f"(box.w - {LEFT_W} - {GAP} - {PAD}) / (1.6 + {MAXC} * 0.55)), 8, 90)")

P, LW, TS, LS = "m[0]", "m[1]", "m[2]", "m[3]"
TX, RX = "c[0]", "c[1]"
LH = f"({LS} * 1.45)"
TEXT_W = ("max(" + ", ".join(f"len(k[1][{i}][1]) * k[1][{i}][2]" for i in range(3)) +
          ", k[1][3] != null ? len(k[1][3][1]) * k[1][3][2] : 0)")
FREE = f"(box.w - {T_W} * {TS} - (1.6 + {TEXT_W}) * {LS})"
TX0 = f"{FREE} * 0.3 + ({T_W} - {TENTH_W}) * {TS}"
RX0 = f"{FREE} * 0.7 + {T_W} * {TS}"
Y0 = f"((box.h - len(k[1]) * {LH}) / 2)"

drawing = {
    "type": "vector",
    # Reading now.minute keeps the clock line current; nothing else ticks.
    "visible": "=!config.show_time || now.minute >= 0",
    "ops": [{
        "type": "repeat", "as": "k",
        "items": f"=[[{TEMP_WHOLE}, {LINES}, entity.state, {TEMP_TENTH}]]",
        "ops": [{
            "type": "repeat", "as": "m",
            "items": f"=[[{PAD}, {LEFT_W}, {T_SIZE}, {L_SIZE}]]",
            "ops": [{
              "type": "repeat", "as": "c",
              "items": f"=[[{TX0}, {RX0}]]",
              "ops": [
                {"type": "text", "text": "=k[0]", "weight": "semibold", "fill": FG,
                 "size": f"={TS}", "align": "end", "baseline": "middle",
                 "x": f"={TX}", "y": "=box.h / 2"},
                {"type": "text", "text": "=k[3]", "weight": "semibold", "fill": FG,
                 "size": f"={TS} * {TENTH}", "align": "start", "baseline": "middle",
                 "x": f"={TX}", "y": f"=box.h / 2 + {TS} * {round(MID * (1 - TENTH), 4)}"},
                {"type": "text", "text": "=k[3] == '' ? '' : 'F'", "weight": "semibold", "fill": FG,
                 "size": f"={TS} * {UNIT}", "align": "start", "baseline": "middle",
                 "x": f"={TX} + {TS} * {UNIT_X}", "y": f"=box.h / 2 - {TS} * {UNIT_Y}"},
                {"type": "repeat", "as": "ln", "items": "=k[1]", "ops": [
                    {"type": "icon", "icon": f"=ln[0] == 'cond' ? {COND_ICON} : ln[0]", "fill": FG, "size": f"={LS} * 1.15",
                     "cx": f"={RX} + {LS} * 0.6",
                     "cy": f"={Y0} + (index + 0.5) * {LH}"},
                    {"type": "text", "text": "=ln[1]", "fill": FG, "size": f"={LS}",
                     "weight": "=index == 0 && config.show_time ? 'semibold' : 'medium'",
                     "baseline": "middle", "x": f"={RX} + {LS} * 1.6",
                     "y": f"={Y0} + (index + 0.5) * {LH}"},
                ]},
              ],
            }],
        }],
    }],
}

template = {
    "type": "box",
    "shell": False,
    "padding": 0,
    "radius": "=size.radius",
    "clip": True,
    "fill": BG,
    "animate": 400,
    "border": "skin.border",
    "border_width": 1,
    "child": {"type": "stack", "children": [drawing]},
}

ent = lambda key, name, domains, default: {
    "key": key, "type": "entity", "name": name, "domains": domains, "default": default}

manifest = {
    "schemaVersion": 1,
    "apiVersion": 1,
    "id": "ks-outdoors-card",
    "name": "Outdoors Card",
    "version": VERSION,
    "minAndroidSdk": 24,
    "minAppVersion": "2026.12.3",
    "description": ("A big outdoor temperature readable across the room, with the time, today's "
                    "low and high, rain chance and wind. The background follows the alarm. No code."),
    "author": "Elder-HVAC-Man",
    "license": "MIT",
    "icon": "icon.png",
    "capabilities": ["dashboard.card"],
    "settings": [],
    "dashboard": {"cards": [{
        "key": "outdoors",
        "name": "Outdoors",
        "description": "Big outdoor temperature with time, low/high, rain and wind; background follows the alarm.",
        "icon": "mdi:thermometer",
        "group": "information",
        "template": "cards/outdoors.json",
        "size": {"columns": 12, "rows": 3},
        "settings": [
            ent("temperature", "Temperature", ["sensor"], "sensor.elder_hvac_man_sensors_temperature"),
            ent("entity", "Weather (forecast)", ["weather"], "weather.forecast_elder_hvac_man"),
            ent("wind", "Wind speed", ["sensor"], "sensor.elder_hvac_man_sensors_wind_speed"),
            ent("wind_direction", "Wind direction", ["sensor"], "sensor.elder_hvac_man_sensors_wind_cardinal"),
            ent("alarm", "Alarm (sets the background)", ["alarm_control_panel"], "alarm_control_panel.panel"),
            {"key": "disarmed_color", "type": "color", "name": "Disarmed color", "default": "#2e8b57"},
            {"key": "armed_color", "type": "color", "name": "Armed color", "default": "#ff0000"},
            {"key": "show_time", "type": "switch", "name": "Show the time", "default": True},
            {"key": "split", "type": "number", "name": "Temperature width (%)",
             "min": 30, "max": 70, "step": 5, "default": 50},
        ],
    }]},
}

(OUT / "assets" / "cards").mkdir(parents=True, exist_ok=True)
(OUT / "assets" / "cards" / "outdoors.json").write_text(json.dumps(template, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
(OUT / "kiosk-satellite-plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

# The app's manifest limits (PluginManifest.kt, as the Clock & Date Card checks them).
card = manifest["dashboard"]["cards"][0]
assert len(card["name"]) <= 40 and len(card["description"]) <= 120, len(card["description"])
assert len(card["settings"]) <= 24
for s in card["settings"]:
    assert len(s["name"]) <= 40, s
assert len(json.dumps(template)) <= 65536
print("template bytes:", len(json.dumps(template)))
