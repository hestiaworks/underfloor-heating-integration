// A stand-in Home Assistant for tools/preview/preview.mjs: the house on 28 Nov 2026,
// loops set by hand, the boiler linked, Room Thermostat not yet linked.
(() => {
  const now = Date.now() / 1000;
  const loop = (n, name, valve, hold, rooms, extra = {}) => ({
    n, name, valve_type: "no", relay: `switch.under_floor_heating_relay_${n}`, rooms, valve, wanted: hold, reason: "Set by hand on this page",
    rule: "manual", mode: "manual", hold, controllable: false, changed_at: now - 7200, flow: null, share: null, flow_alone: null, unknown_since: null, ...extra,
  });
  const lr = { id: "living_room", name: "Living room / kitchen", source: "rt", temperature: 21.4, target: 22, action: "idle" };
  const data = {
    status: "Heating", season: true, guard: { state: "ok", under_warn_since: null },
    manifold: { supply: 27.2, return: 26.8, delta: 0.4, heat_kw: null, mixing: 38, warn: 43, cut: 48 },
    pump: { plug: null, on: null, speed: 2, start_s: 180, power_on: null },
    problems: [
      { key: "manual_loops", severity: "info", title: "6 of 6 loops set by hand", detail: "Room Thermostat is not linked, so loops open and close only when you set them on this page.", action: null },
      { key: "calibration", severity: "info", title: "Flow not calibrated yet", detail: "Heat figures need the rotameter readings. Run Setup → Calibrate flow.", action: null },
    ],
    loops: [
      loop(1, "Dining", "open", true, [lr]), loop(2, "Sofa", "closed", false, [lr]), loop(3, "Island", "closed", false, [lr]),
      loop(4, "Cooker", "closed", false, [lr]), loop(5, "Loop 5", "open", true, []), loop(6, "Loop 6", "open", true, []),
    ],
    shared: {}, rooms: [lr],
    boiler: { linked: true, flow: 41.2, flame: true, status: "S.04", status_label: "Heating: burner on" },
    floor_minimum: { flow: 42, sent: true }, links: { ebus_boiler: { entry_id: "b", version: "0.1.6" } },
    exercise: { enabled: true, weekday: 6, hour: 11, minutes: 10, last: null, running: false },
    setup: { step: 1 }, settings: { actuator_s: 180 }, isolated: null,
  };
  const config = {
    loops: Object.fromEntries(data.loops.map((l) => [String(l.n), { n: l.n, name: l.name, relay: l.relay, valve_type: "no", rooms: l.rooms.map((r) => r.id), flow_alone: null, flow_all: null }])),
    rooms: { living_room: { id: "living_room", name: "Living room / kitchen", source: "rt", sensor: null, floor_sensor: null, surface_max: 27, order: [2, 1, 3, 4], most_open: 2 } },
    shared: {},
    settings: { min_open_s: 3600, min_closed_s: 1800, actuator_s: 180, pump_plug: null, pump_start_s: 180, pump_stop_s: 180, pump_speed: 2, calibrated_speed: null, mixing: 38, guard_warn: 43, guard_cut: 48, add_below: 1, add_after_s: 7200, rotate: false, window_delay_s: 900, season: true, exercise: { enabled: true, weekday: 6, hour: 11, minutes: 10 } },
    supply: "sensor.under_floor_heating_temperature_supply", ret: "sensor.under_floor_heating_temperature_return",
  };
  window.PREVIEW_DATA = data;
  window.PREVIEW_ANSWERS = { "underfloor_heating/settings/get": config };
  window.PREVIEW_HASS = {
    connection: { subscribeMessage: async (cb) => { window.__push = (patch) => cb({ ...data, ...(patch || {}) }); setTimeout(() => cb(data), 0); return () => {}; } },
    callWS: async (msg) => window.PREVIEW_ANSWERS?.[msg.type] ?? {},
  };
})();
