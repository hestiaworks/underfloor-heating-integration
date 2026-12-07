# Underfloor heating

A Home Assistant integration for a water underfloor heating manifold: six loop
valves switched by relays, an optional smart plug on the manifold pump, and
supply and return temperature sensors after the mixing valve.

It runs the loops safely on its own, asks the boiler for enough flow while the
floor is drawing water, and opens loops by room once
[Room Thermostat](https://github.com/hestiaworks/room-thermostat) tells it
which rooms want heat. It adds a sidebar page, *Underfloor heating*, with the
manifold now, its history and its settings.

## What it does

- **Loops by hand.** Every loop has Open / Closed on the page, kept across
  restarts. On its first start the module moves nothing: each loop starts in
  the state its relay reports.
- **Loops by room.** With Room Thermostat linked, a loop follows its rooms
  once a room has sent its demand and you choose *Auto*:
  - a room with several loops opens them in order, up to a limit, adding the
    next one only when the room stays behind;
  - a loop shared by several rooms opens for the coldest and closes early when
    any room overheats;
  - a loop can be *always open in the heating season* (along a cold window,
    say): it then closes only when its room is clearly over target, and takes
    no place in the room's order;
  - minimum open and closed times, window pauses and frost protection apply.
- **Supply guard.** In case the mixing valve fails: a warning above the
  mixing valve + 5 °C, and every loop closes above + 10 °C until the supply has
  stayed under the warning for 10 minutes.
- **Boiler temperature for the floor.** While a loop is open, the linked boiler
  ([Boiler (eBUS)](https://github.com/hestiaworks/ebus-boiler-integration))
  is asked for warm enough water. *Adaptive* watches the floor water after the
  mixing valve and keeps it at the temperature you want: a step up while it
  falls short, a step down after a few checks above. A value that holds is
  remembered for that number of open loops and asked at once when that many
  are open again. Minutes the boiler spends on hot water for the taps are not
  counted. Every step and its reason is listed on Now. *Fixed* always asks one
  value.
- **Pump.** With a plug chosen, the pump starts a few minutes after the first
  valve opens and stops after the last closes. Once a week out of the heating
  season every valve and the pump are exercised.
- **Valves, not relays.** Normally open and normally closed actuators are both
  supported, per loop. The page always shows the valve. If Zigbee drops, a valve
  shows *Unknown* and its wanted state is sent again when the board returns.
- **History.** When each loop was open, the manifold temperatures, heat into
  the floor (≈, from rotameter readings) and every decision with its reason,
  also in the Home Assistant logbook. Pick 24 h, 7 d, 30 d or custom days, and
  compare with the period before or the same days last year. Every chart moves
  and zooms (‹ − + ›, drag, pinch, Ctrl/⌘ + wheel), reads the moment you tap,
  and switches series on and off from its legend.
- **Problems.** Each problem is also a `binary_sensor` with device class
  `problem` and a `severity` attribute (`critical`, `warning`, `info`).

## Loops heat Home Assistant areas

Each loop lists the Home Assistant areas it heats (Settings → Loops → Edit →
Heats). An area that belongs to a Room Thermostat room with floor heating is
decided by that room. Any other area is decided by its own rule: its own
temperature sensor and a target, following another area, or kept warm all
heating season. Upgrading changes nothing until you confirm the suggested areas
and save; a loop without areas keeps working on its old rooms. Needs Room
Thermostat 0.24 or newer.

## Install

In Home Assistant's Marketplace (HACS), add this repository as a custom
repository of type *Integration*, install *Underfloor heating*, restart, then
add the integration under Settings → Devices & services. The form asks for the
six relays and the two manifold sensors.

Then open *Underfloor heating* in the sidebar and run *Set up*: hardware, pump
and timing, finding which loop heats which room, flow calibration, and linking
the other modules. Every step can be skipped and finished later.

## Services

| Service | What it does |
| --- | --- |
| `underfloor_heating.set_loop` | Set a loop to `auto`, `open` or `closed` (admin) |
| `underfloor_heating.set_room_demand` | Room Thermostat tells the floor whether a room wants heat |
| `underfloor_heating.link` / `unlink` | Link or unlink another heating module |

Every one of these services refuses a non-admin user. Other modules and
automations (which call with no user) and admins may call them, so a script,
Node-RED flow or AppDaemon app that calls them must run as an admin user or
from an automation. Settings · Linked modules shows each module, what goes each
way, the last request and both versions.

## Development

```sh
python -m pytest -q
NODE_PATH=<dir with playwright> node tools/preview/preview.mjs --tab Now --out /tmp/ufh
```
