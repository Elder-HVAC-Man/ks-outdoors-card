#!/usr/bin/env python3
"""Checks the Outdoors card: generated files are current, every expression
parses (2000 character limit), and the drawing's text fits the card for
several card shapes and states.

    python tools/test.py
"""
import datetime
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import expr_port as ep  # noqa: E402

failures = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


# 1. Generated files are current.
with tempfile.TemporaryDirectory() as temp:
    subprocess.run([sys.executable, str(ROOT / "tools/generate.py"), temp], check=True, capture_output=True)
    for name in ("kiosk-satellite-plugin.json", "assets/cards/outdoors.json"):
        check((Path(temp) / name).read_bytes() == (ROOT / name).read_bytes(), f"{name} matches generate.py")

tpl = json.loads((ROOT / "assets/cards/outdoors.json").read_text(encoding="utf-8"))
man = json.loads((ROOT / "kiosk-satellite-plugin.json").read_text(encoding="utf-8"))
defaults = {s["key"]: s.get("default") for s in man["dashboard"]["cards"][0]["settings"]}

# 2. Every expression parses.
longest = 0


def walk(x):
    global longest
    if isinstance(x, dict):
        for v in x.values():
            walk(v)
    elif isinstance(x, list):
        for v in x:
            walk(v)
    elif isinstance(x, str) and x.startswith("="):
        ep.Parser(x[1:]).parse()
        longest = max(longest, len(x) - 1)


walk(tpl)
check(True, f"every expression parses (longest {longest} of 2000 chars)")


# 3. Evaluate with mock Home Assistant states.
class HAScope(ep.Scope):
    def __init__(self, now, config, states, forecast, w, h):
        super().__init__(now, config, False)
        self.states, self.fc, self.box = states, forecast, {"w": w, "h": h}

    def name(self, n):
        if n == "forecast":
            return self.fc
        if n == "box":
            return self.box
        if n == "entity":
            return {"state": self.states.get(self.config.get("entity"))}
        return super().name(n)

    def call(self, fn, a):
        if fn == "state":
            return self.states.get(a[0])
        if fn == "num":
            return ep.to_num(a[0]) if a and a[0] is not None else None
        if fn == "round":
            x = ep.to_num(a[0])
            return None if x is None else int(x + 0.5) if x >= 0 else -int(-x + 0.5)
        if fn == "floor":
            x = ep.to_num(a[0])
            return None if x is None else math.floor(x)
        if fn == "abs":
            x = ep.to_num(a[0])
            return None if x is None else abs(x)
        if fn == "upper":
            return ep.to_text(a[0]).upper()
        if fn == "max":
            xs = [ep.to_num(v) for v in a if ep.to_num(v) is not None]
            return max(xs) if xs else None
        return super().call(fn, a)


def draw(ops, s, out):
    for op in ops:
        if "visible" in op and not ep.truthy(ep.evaluate(op["visible"], s)):
            continue
        if op["type"] == "repeat":
            for i, item in enumerate(ep.evaluate(op["items"], s) or []):
                draw(op["ops"], ep.Locals(s, {op.get("as", "item"): item, "index": i}), out)
        else:
            out.append({k: ep.evaluate(v, s) for k, v in op.items()})


BASE = {
    "sensor.elder_hvac_man_sensors_temperature": "67.46",
    "sensor.elder_hvac_man_sensors_wind_speed": "4.47",
    "sensor.elder_hvac_man_sensors_wind_cardinal": "sw",
    "weather.forecast_elder_hvac_man": "sunny",
    "alarm_control_panel.panel": "disarmed",
}
FC = [{"temperature": 72.0, "templow": 48.0, "precipitation_probability": 10, "condition": "sunny"}]
NOW = datetime.datetime(2026, 12, 16, 13, 9)


def render(w, h, states=None, fc=FC, **cfg):
    s = HAScope(NOW, {**defaults, **cfg}, {**BASE, **(states or {})}, fc, w, h)
    bg, fg = ep.evaluate(tpl["fill"], s), None
    drawing = tpl["child"]["children"][0]
    if not ep.truthy(ep.evaluate(drawing["visible"], s)):
        return bg, []
    out = []
    draw(drawing["ops"], s, out)
    return bg, out


# Roboto Medium advance widths, in font sizes.
ADV = {" ": 0.25, ":": 0.26, "-": 0.37, "%": 0.73, "\u00b0": 0.38, "L": 0.54, "H": 0.71, "N": 0.71,
       "S": 0.6, "E": 0.56, "W": 0.885, "a": 0.54, "p": 0.56, "m": 0.88, "r": 0.35, "i": 0.25,
       "n": 0.555, "h": 0.555}


def body_width(o):
    return sum(ADV.get(c, 0.57) for c in o["text"]) * o["size"]


def margins(w, ops):
    """Space left of the temperature, between it and the lines, and right of the lines."""
    end = next(o for o in ops if o.get("align") == "end")
    tenth = next(o for o in ops if o.get("align") == "start")
    left = end["x"] - len(end["text"]) * 0.575 * end["size"]
    icon = min(o["cx"] - o["size"] / 2 for o in ops if o["type"] == "icon")
    right = w - max(o["x"] + body_width(o) for o in ops if o["type"] == "text" and "align" not in o)
    return left, icon - (tenth["x"] + 0.4 * end["size"]), right


def fits(w, h, ops):
    ok = True
    for t in ops:
        if t["type"] != "text":
            continue
        big = "align" in t   # the temperature: digits, minus and tenths only
        # Roboto: digits are 0.575 wide and reach -0.37..+0.35 of the size around
        # the line's middle; body text with descenders reaches about +-0.5.
        adv = {"-": 0.37, ".": 0.285}
        width = (sum(adv.get(c, 0.575) for c in t["text"]) * t["size"] if big else body_width(t))
        left = t["x"] - (width if t.get("align") == "end" else 0)
        reach = 0.37 if big else 0.5
        top, bottom = t["y"] - reach * t["size"], t["y"] + reach * t["size"]
        if t.get("align") == "start":   # the tenths stay off the right-hand lines
            ok &= left + width <= min(o["cx"] - o["size"] / 2 for o in ops if o["type"] == "icon")
        ok &= left >= -1 and left + width <= w + 1 and top >= -1 and bottom <= h + 1
    return ok


for w, h, cfg, st in [
    (700, 230, {}, {}), (700, 150, {}, {}), (340, 230, {}, {}), (1000, 300, {"show_time": False}, {}),
    (700, 230, {"split": 40}, {}), (700, 230, {}, {"sensor.elder_hvac_man_sensors_temperature": "-4.2"}),
    (700, 230, {}, {"sensor.elder_hvac_man_sensors_temperature": "104.9"}),
]:
    bg, ops = render(w, h, st, **cfg)
    texts = [o["text"] for o in ops if o["type"] == "text"]
    print(f"      {w}x{h} {cfg or ''}{st and ' temp ' + list(st.values())[0] or ''}: "
          f"bg {bg} | " + " | ".join(f"{o['text']}@{o['size']:.0f}" for o in ops if o["type"] == "text"))
    check(fits(w, h, ops), f"text fits {w}x{h} {cfg or ''}")
    left, gap, right = margins(w, ops)
    check(abs(left - right) <= w * 0.03 and gap >= max(left, right) - 1,
          f"centered: {left:.0f} left, {gap:.0f} between, {right:.0f} right")

bg, ops = render(700, 230)
texts = [o["text"] for o in ops if o["type"] == "text"]
check(texts == ["67", ".5", "F", "1:09 pm", "L 48°  H 72°", "10% rain", "4 mph SW"], f"default text {texts}")
check(bg == "#2e8b57", "disarmed is sea green")
check(render(700, 230, {"alarm_control_panel.panel": "armed_away"})[0] == "#ff0000", "armed_away is red")
check(render(700, 230, {"alarm_control_panel.panel": "arming"})[0] == "#ff0000", "arming is red (not disarmed)")
check(render(700, 230, {"alarm_control_panel.panel": "unavailable"})[0] == "#1e1e1e", "unavailable alarm is the skin card")
check(render(700, 230, {"alarm_control_panel.panel": "armed_home"}, armed_color="#8b0000")[0] == "#8b0000", "armed color setting")
missing = [o["text"] for o in render(700, 230, {"sensor.elder_hvac_man_sensors_temperature": "unavailable",
                                                 "sensor.elder_hvac_man_sensors_wind_speed": None}, fc=[])[1]
           if o["type"] == "text"]
check(missing == ["--", "", "", "1:09 pm", "--", "--", "--"], f"unavailable sensors show -- {missing}")
for raw, want in [("67.96", "68.0"), ("55.22", "55.2"), ("70", "70.0"), ("9.95", "10.0"),
                  ("-0.4", "-0.4"), ("-4.26", "-4.3"), ("0", "0.0"), ("104.9", "104.9")]:
    got = "".join(o["text"] for o in render(700, 230, {"sensor.elder_hvac_man_sensors_temperature": raw})[1]
                  if o["type"] == "text" and "align" in o and o["text"] != "F")
    check(got == want, f"{raw} shows {got}")
tenth, unit = [o for o in ops if o["type"] == "text" and o.get("align") == "start"]
check(unit["size"] < tenth["size"] and unit["y"] + 0.35 * unit["size"] < tenth["y"] - 0.37 * tenth["size"]
      and tenth["x"] < unit["x"] + 0.28 * unit["size"] < tenth["x"] + 0.285 * tenth["size"],
      "small F sits above the decimal point")
icons = [o["icon"] for o in ops if o["type"] == "icon"]
check(icons[1] == "mdi:weather-sunny", f"condition icon {icons}")

if failures:
    raise SystemExit(f"{len(failures)} check(s) failed")
print("All checks passed")
