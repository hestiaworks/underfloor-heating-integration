// A stand-in Home Assistant for tools/preview/preview.mjs: the house on 28 Nov 2026,
// loops set by hand, the boiler linked, Room Thermostat not yet linked.
(() => {
  const now = Date.now() / 1000;
  const loop = (n, name, valve, hold, rooms, extra = {}) => ({
    n, name, valve_type: "no", relay: `switch.under_floor_heating_relay_${n}`, rooms, valve, wanted: hold, reason: "Set by hand on this page",
    rule: "manual", mode: "manual", hold, controllable: false, changed_at: now - 7200, flow: null, share: null, unknown_since: null, ...extra,
  });
  const lr = { id: "living_room", name: "Living room", source: "rt", temperature: 21.4, target: 22, action: "idle" };
  const data = {
    status: "Heating", season: true, guard: { state: "ok", under_warn_since: null },
    manifold: { supply: 27.2, return: 26.8, delta: 0.4, heat_kw: null, mixing: 38, warn: 43, cut: 48 },
    pump: { plug: null, on: null, speed: 2, start_s: 180, power_on: null },
    problems: [
      { key: "manual_loops", severity: "info", title: "6 of 6 loops set by hand", detail: "Room Thermostat is not linked, so loops open and close only when you set them on this page.", action: null },
      { key: "calibration", severity: "info", title: "Flow not calibrated yet", detail: "Heat figures need the rotameter readings. Run Setup → Calibrate flow.", action: null },
    ],
    loops: [
      loop(1, "North", "open", true, [lr]), loop(2, "Centre", "closed", false, [lr]), loop(3, "South", "closed", false, [lr]),
      loop(4, "East", "closed", false, [lr]), loop(5, "Loop 5", "open", true, []), loop(6, "Loop 6", "open", true, []),
    ],
    shared: {}, rooms: [lr],
    boiler: { linked: true, flow: 41.2, flame: true, status: "S.04", status_label: "Heating: burner on" },
    floor_minimum: { flow: 42, sent: true }, links: { ebus_boiler: { entry_id: "b", version: "0.1.6" } },
    exercise: { enabled: true, weekday: 6, hour: 11, minutes: 10, last: null, running: false },
    setup: { finished: [1, 2] }, settings: { actuator_s: 180 }, isolated: null, calibrated: true,
  };
  const config = {
    loops: Object.fromEntries(data.loops.map((l) => [String(l.n), { n: l.n, name: l.name, relay: l.relay, valve_type: "no", rooms: l.rooms.map((r) => r.id) }])),
    rooms: { living_room: { id: "living_room", name: "Living room", source: "rt", sensor: null, floor_sensor: null, surface_max: 27, order: [2, 1, 3, 4], most_open: 2, window_sensor: "binary_sensor.living_room_window" } },
    shared: {},
    settings: { min_open_s: 3600, min_closed_s: 1800, actuator_s: 180, pump_plug: null, pump_start_s: 180, pump_stop_s: 180, pump_speed: 2, flow_one: {}, flow_all: {}, cal_loop: 1, mixing: 38, guard_warn: 43, guard_cut: 48, add_below: 1, add_after_s: 7200, rotate: false, window_pause: true, window_delay_s: 900, surface_limit: false, season: true, floor_margin: 4, ask_mode: "auto", ask_fixed: null, ask_days: 3, ask_max: 55, exercise: { enabled: true, weekday: 6, hour: 11, minutes: 10 } },
    supply: "sensor.under_floor_heating_temperature_supply", ret: "sensor.under_floor_heating_temperature_return",
  };
  // A week of history: loops 1 and 6 open most days, the pump with them.
  const iso = (dAgo) => { const d = new Date(Date.now() - dAgo * 86400000); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const midnight = new Date(); midnight.setHours(0, 0, 0, 0);
  const t0 = midnight.getTime() / 1000 - 6 * 86400, t1 = now;
  const days = [6, 5, 4, 3, 2, 1, 0].map((a, i) => ({ date: iso(a), open_min: { 1: 600 + i * 20, 2: 120, 5: 700, 6: 1300 }, pump_min: 700, kwh: 14 + (i % 3) * 3 }));
  const spans = (n) => { const out = []; for (let d = 0; d < 7; d++) { const base = t0 + d * 86400; if (n === 6) out.push([base, base + 86400 - 3600]); else if (n !== 3 && n !== 4) out.push([base + 5 * 3600, base + (n === 2 ? 7 : 13) * 3600]); } return out.filter(([s]) => s < t1).map(([s, e]) => [s, Math.min(e, t1)]); };
  const history = {
    range: [iso(6), iso(0)], compare: "previous", base_range: [iso(13), iso(7)], days,
    kpis: { kwh_per_day: 17, pump_hours: 11.7, open_hours: {} }, base_kpis: { kwh_per_day: 15, pump_hours: 10.2, open_hours: {} },
    log: [{ t: now - 7200, what: "Loop 1 · North opened", why: "Set by hand on this page", source: "Underfloor", loop: 1, open: true },
          { t: now - 3600, what: "Loop 2 · Centre closed", why: "Set by hand on this page", source: "Underfloor", loop: 2, open: false }],
    timeline: Object.fromEntries([1, 2, 3, 4, 5, 6].map((n) => [String(n), spans(n)])), start_t: t0, end_t: t1, first_day: iso(20),
  };
  const pts = [];
  for (let t = t0 + 300; t <= t1; t += 300) { const h = new Date(t * 1000).getHours(); const on = h >= 5 && h < 13; pts.push({ t, sup: on ? 37.5 + Math.sin(t / 900) : 26 + Math.sin(t / 5000), ret: on ? 31 : 25.5, pump: on }); }
  data.isolated = 1; data.isolated_since = now - 360;
  data.rooms = data.rooms.concat([{ id: "entryway", name: "Entryway", source: "local", sensor: null }, { id: "toilet", name: "Toilet", source: "local", sensor: "sensor.hall_temperature", temperature: 19.8 }]);
  // How warm the floor asks the boiler: four temperatures seen, 42 chosen.
  const lv = [{ asked: 40, supply: 35.2, hours: 3 }, { asked: 42, supply: 36.4, hours: 9 }, { asked: 44, supply: 36.6, hours: 4 }, { asked: 46, supply: 36.7, hours: 2.5 }];
  data.ask = { mode: "auto", flow: 42, state: "worked_out", worked: "worked_out", chosen: 42, best: 36.7, levels: lv, computed_at: now - 3 * 3600,
    start: now - 3 * 86400, since: null, days: 3, max: 55, fixed: 42, starting: 42, mixing: 38, check: null };
  const askAt = (t) => { const h = new Date(t * 1000).getHours() + new Date(t * 1000).getMinutes() / 60; return h >= 6.5 && h < 8 ? 46 : h >= 17 && h < 22 ? 44 : 42; };
  const apts = [];
  for (let t = Math.floor((now - 86400) / 60) * 60; t <= now; t += 60) { const a = askAt(t), i = t / 60; const sup = Math.min(36.7, 30.6 + (a - 32) * 0.58) - 0.6 + 0.5 * Math.sin(i * 1.9) + 0.25 * Math.sin(i * 0.37); apts.push({ t, sup: Math.round(sup * 10) / 10, ret: Math.round((sup - 4.6) * 10) / 10, ask: a, pump: false }); }
  window.PREVIEW_DATA = data;
  config.settings.flow_one = { "1": 1.2, "2": 1.9 };
  window.PREVIEW_ANSWERS = { "underfloor_heating/settings/get": config, "underfloor_heating/history": history,
    "underfloor_heating/chart": { start: t0, end: t1, step: 5, points: pts },
    "underfloor_heating/ask/chart": { start: Math.floor((now - 86400) / 60) * 60, end: Math.floor(now / 60) * 60, step: 1, points: apts } };
  const st = (id, name, attrs = {}, state = "off") => [id, { entity_id: id, state, attributes: { friendly_name: name, ...attrs } }];
  const states = Object.fromEntries([
    ...[1, 2, 3, 4, 5, 6].map((n) => st(`switch.under_floor_heating_relay_${n}`, `Under Floor Heating Relay_${n}`)),
    st("switch.manifold_pump_plug", "Manifold pump plug"), st("switch.kettle", "Kettle"),
    st("sensor.under_floor_heating_temperature_supply", "Supply", { device_class: "temperature" }, "27.2"),
    st("sensor.under_floor_heating_temperature_return", "Return", { device_class: "temperature" }, "26.8"),
    st("sensor.hall_temperature", "Hall temperature", { device_class: "temperature" }, "19.8"),
    st("binary_sensor.living_room_window", "Living room window", { device_class: "window" }),
    st("binary_sensor.front_door", "Front door", { device_class: "door" }, "on"),
  ]);
  window.PREVIEW_HASS = {
    states,
    connection: { subscribeMessage: async (cb) => { window.__push = (patch) => cb({ ...data, ...(patch || {}) }); setTimeout(() => cb(data), 0); return () => {}; } },
    callWS: async (msg) => window.PREVIEW_ANSWERS?.[msg.type] ?? {},
  };
})();
