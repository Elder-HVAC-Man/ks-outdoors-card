# Outdoors Card

A Kiosk Satellite native-dashboard card, built for our wall tablets: a big outdoor
temperature you can read across the room, to the tenth (a small F over the decimal point), with the time, today's low and high, the
rain chance and the wind beside it. The card's background is the alarm's color:
sea green while disarmed, red for any other state, and the skin's normal card
color if the alarm is unavailable. The temperature and the lines are centered in the
card as one group. No code: a card template Kiosk Satellite draws itself.

Needs Kiosk Satellite 2026.12.3 or later.

## Settings

| Setting | Default |
| --- | --- |
| Temperature | `sensor.elder_hvac_man_sensors_temperature` |
| Weather (forecast) | `weather.forecast_elder_hvac_man` (daily low/high, rain chance, condition icon; the card's own entity, so a tap opens it) |
| Wind speed / direction | `sensor.elder_hvac_man_sensors_wind_speed` / `_wind_cardinal` |
| Alarm (sets the background) | `alarm_control_panel.panel` |
| Disarmed / Armed color | `#2e8b57` / `#ff0000` |
| Show the time | on |
| Temperature width (%) | 50: how much of the card the big number gets |

A missing or unavailable value shows `--`.

## Development

Edit `tools/generate.py`, not the JSON.

```sh
python tools/generate.py .   # writes the manifest and assets/cards/outdoors.json
python tools/test.py         # parses every expression and checks the text fits
python tools/build.py        # writes dist/ks-outdoors-card-<version>.zip
```

Test on a kiosk with **Plugin Manager > Developer Tools > Install from ZIP**.
`tools/expr_port.py` and `tools/build.py` come from datguytml/ks-clockdate-card (MIT).
