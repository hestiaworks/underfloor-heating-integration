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
    loops: Object.fromEntries(data.loops.map((l) => [String(l.n), { n: l.n, name: l.name, relay: l.relay, valve_type: "no", always_open: l.n === 1, rooms: l.rooms.map((r) => r.id),
      areas: { 1: ["living_room"], 2: ["living_room"], 3: ["living_room"], 4: ["laundry", "toilet", "hallway"], 5: [], 6: ["bathroom"] }[l.n] }])),
    area_rules: { bathroom: { mode: "sensor", sensor: "sensor.bathroom_inside_switch_device_temperature", target: 21 },
      laundry: { mode: "sensor", sensor: "sensor.boiler_outlet_device_temperature", target: 21 },
      toilet: { mode: "follow", follow_area: "hallway" }, hallway: { mode: "sensor", sensor: "sensor.entryway_door_switch_device_temperature", target: 21 } },
    rooms: { living_room: { id: "living_room", name: "Living room", source: "rt", sensor: null, floor_sensor: null, surface_max: 27, order: [2, 1, 3, 4], most_open: 2, window_sensor: "binary_sensor.living_room_window" } },
    shared: {},
    settings: { min_open_s: 3600, min_closed_s: 1800, actuator_s: 180, pump_plug: null, pump_start_s: 180, pump_stop_s: 180, pump_speed: 2, flow_one: {}, flow_all: {}, cal_loop: 1, mixing: 38, guard_warn: 43, guard_cut: 48, add_below: 1, add_after_s: 7200, rotate: false, window_pause: true, window_delay_s: 900, surface_limit: false, season: true, floor_margin: 4, ask_mode: "adaptive", ask_fixed: null, ask_want: 29, ask_close: 0.5, ask_start: 40, ask_min: 35, ask_max: 45, ask_step: 2, ask_check_s: 1200, ask_down_checks: 2, always_margin: 0.5, exercise: { enabled: true, weekday: 6, hour: 11, minutes: 10 } },
    supply: "sensor.under_floor_heating_temperature_supply", ret: "sensor.under_floor_heating_temperature_return",
  };
  // History for whatever range is asked: loops 1 and 6 open most days, the pump with them; with a
  // comparison, the earlier period's days, timeline and chart points (a little cooler) on the same buckets.
  const isoAt = (t) => { const d = new Date(t * 1000); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const iso = (dAgo) => isoAt(now - dAgo * 86400);
  const midnightOf = (isoDay) => new Date(`${isoDay}T00:00`).getTime() / 1000;
  const window_ = (msg) => {
    if (msg.span === "24h") { const end = Math.floor(now / 60) * 60; return { first: isoAt(end - 86400), last: iso(0), start: end - 86400, end, rolling: true }; }
    // Two moments: a window of hours, compared as the rolling 24 h are.
    if (typeof msg.start === "number") { const end = Math.min(msg.end, now); return { first: isoAt(msg.start), last: isoAt(end - 1), start: msg.start, end, rolling: true }; }
    const n = { "7d": 7, "30d": 30 }[msg.span];
    const first = n ? iso(n - 1) : msg.start, last = n ? iso(0) : msg.end;
    return { first, last, start: midnightOf(first), end: Math.min(midnightOf(last) + 86400, now), rolling: false };
  };
  // custom: whole days from the first day picked, or the same hours ending on the day picked.
  const customShift = (w, msg) => (w.rolling ? Math.round((midnightOf(isoAt(w.end - 1)) - midnightOf(msg.compare_end)) / 86400) * 86400
    : midnightOf(w.first) - midnightOf(msg.compare_start));
  const shiftOf = (w, kind, msg = {}) => (kind === "custom" ? customShift(w, msg) : kind === "last_year" ? 364 * 86400 : w.rolling ? w.end - w.start : Math.round((midnightOf(w.last) + 86400 - midnightOf(w.first)) / 86400) * 86400);
  const dayStats = (t, warm) => { const i = Math.floor(t / 86400); return { date: isoAt(t), open_min: { 1: 600 + (i % 7) * 20, 2: 120, 5: 700, 6: 1300 }, pump_min: 700 - (warm ? 0 : 90), kwh: (warm ? 14 : 11) + (i % 3) * 3 }; };
  const daysOf = (first, last, warm) => { const out = []; for (let t = midnightOf(first) + 43200; isoAt(t) <= last; t += 86400) out.push(dayStats(t, warm)); return out; };
  const spansOf = (t0, t1, late) => Object.fromEntries([1, 2, 3, 4, 5, 6].map((n) => {
    const out = [];
    for (let d = midnightOf(isoAt(t0)); d < t1; d += 86400) {
      if (n === 6) out.push([d, d + 86400 - 3600]);
      else if (n !== 3 && n !== 4) out.push([d + (5 + late) * 3600, d + ((n === 2 ? 7 : 13) + late) * 3600]);
    }
    return [String(n), out.map(([a, b]) => [Math.max(a, t0), Math.min(b, t1)]).filter(([a, b]) => b > a)];
  }));
  const history = (msg) => {
    const w = window_(msg);
    const kind = msg.compare && msg.compare !== "none" ? msg.compare : null;
    const sh = kind ? shiftOf(w, kind, msg) : 0;
    const bFirst = kind ? isoAt(midnightOf(w.first) + 43200 - sh) : null, bLast = kind ? isoAt(midnightOf(w.last) + 43200 - sh) : null;
    const days = daysOf(w.first, w.last, true), baseDays = kind ? daysOf(bFirst, bLast, false) : [];
    const avg = (xs, f) => xs.length ? Math.round((xs.reduce((a, d) => a + f(d), 0) / xs.length) * 100) / 100 : null;
    return {
      range: [w.first, w.last], span: msg.span || null, compare: kind || "none", base_range: kind ? [bFirst, bLast] : null, days,
      kpis: { kwh_per_day: avg(days, (d) => d.kwh), pump_hours: avg(days, (d) => d.pump_min / 60), open_hours: {} },
      base_kpis: kind ? { kwh_per_day: avg(baseDays, (d) => d.kwh), pump_hours: avg(baseDays, (d) => d.pump_min / 60), open_hours: {} } : null,
      base_days: baseDays, base_timeline: kind ? spansOf(w.start - sh, w.end - sh, 1) : null,
      base_start_t: kind ? w.start - sh : null, base_end_t: kind ? w.end - sh : null,
      log: [{ t: now - 7200, what: "Loop 1 · North opened", why: "Set by hand on this page", source: "Underfloor", loop: 1, open: true },
            { t: now - 3600, what: "Loop 2 · Centre closed", why: "Set by hand on this page", source: "Underfloor", loop: 2, open: false }],
      timeline: spansOf(w.start, w.end, 0), start_t: w.start, end_t: w.end, first_day: iso(40),
    };
  };
  const stepOf = (minutes) => (minutes <= 2880 ? 1 : minutes <= 11520 ? 5 : minutes <= 44640 ? 15 : 60);
  const mani = (start, end, step, cool) => {
    const pts = [];
    for (let t = start + step * 60; t < end + step * 60; t += step * 60) { t = Math.min(t, end); const h = new Date(t * 1000).getHours(); const on = h >= 5 && h < 13; pts.push({ t, sup: Math.round(((on ? 37.5 + Math.sin(t / 900) : 26 + Math.sin(t / 5000)) - cool) * 10) / 10, ret: (on ? 31 : 25.5) - cool, pump: on }); }
    return pts;
  };
  const chart = (msg) => {
    const w = window_(msg);
    const step = stepOf((w.end - w.start) / 60);
    const sh = msg.compare ? shiftOf(w, msg.compare, msg) : 0;
    return { start: w.start, end: w.end, step, points: mani(w.start, w.end, step, 0),
      compare: msg.compare ? { kind: msg.compare, start: w.start - sh, end: w.end - sh, step, points: mani(w.start - sh, w.end - sh, step, 1.5) } : null };
  };
  data.isolated = 1; data.isolated_since = now - 360;
  data.rooms = data.rooms.concat([{ id: "entryway", name: "Entryway", source: "local", sensor: null }, { id: "toilet", name: "Toilet", source: "local", sensor: "sensor.hall_temperature", temperature: 19.8 }]);
  // Boiler temperature for the floor: Adaptive, holding 40 °C with the floor water inside the band.
  const d0 = new Date(); d0.setHours(0, 0, 0, 0); const at = (h, m) => d0.getTime() / 1000 + h * 3600 + m * 60;
  const steps = [[at(0, 5), 40, "start", "Loop 6 · Window side opened: started at 40 °C"], [at(0, 30), 40, "hold", "Floor water 29.0 °C, within 28.5–29.5"],
    [at(2, 30), 44, "remembered", "Loops 1, 3 opened: 4 open, back to 44 °C, which held before"], [at(2, 55), 44, "hold", "Floor water 29.2 °C, within 28.5–29.5"],
    [at(3, 15), 40, "remembered", "Loops 1, 3 closed: 2 open, back to 40 °C, which held before"]].filter((x) => x[0] < now).map(([t, flow, kind, why]) => ({ t, flow, kind, why }));
  data.ask = { mode: "adaptive", flow: 40, fixed: 42, mixing: 38, adaptive: { phase: "holding", flow: 40, last: 29.3, above: 1, short_since: null, memory: { 2: 40, 4: 44 }, hot_water: true,
    next_at: now + 9 * 60, window: 29.2, steps, want: 29, close: 0.5, low: 35, high: 45, step: 2, check_s: 1200, down_checks: 2 } };
  const askAt = (t) => { const h = new Date(t * 1000).getHours() + new Date(t * 1000).getMinutes() / 60; return h >= 2.5 && h < 2.95 ? 38 : 40; };
  const askPts = (start, end, step, cool) => {
    const out = [];
    for (let t = start + step * 60; t < end + step * 60; t += step * 60) { t = Math.min(t, end); const a = askAt(t) - (cool ? 2 : 0), i = t / 60; const sup = 29.1 + (a - 40) * 0.5 + 0.5 * Math.sin(i * 1.9) + 0.25 * Math.sin(i * 0.37); out.push({ t, sup: Math.round(sup * 10) / 10, ret: Math.round((sup - 3.2) * 10) / 10, ask: a, pump: false }); }
    return out;
  };
  const askChart = (msg) => {
    let start, end, sh;
    if (msg.hours) { end = Math.floor(now / 60) * 60; start = end - msg.hours * 3600; sh = msg.compare === "custom" ? customShift({ rolling: true, end }, msg) : msg.compare === "last_year" ? 364 * 86400 : msg.hours * 3600; }
    else { const w = window_(msg); start = w.start; end = w.end; sh = shiftOf(w, msg.compare || "previous", msg); }
    const step = stepOf((end - start) / 60);
    return { start, end, step, points: askPts(start, end, step, false),
      compare: msg.compare ? { kind: msg.compare, start: start - sh, end: end - sh, step, points: askPts(start - sh, end - sh, step, true) } : null };
  };
  window.PREVIEW_DATA = data;
  config.settings.flow_one = { "1": 1.2, "2": 1.9 };
  // Linked modules: window.PREVIEW_LINKS picks what the section shows — "all" (default), "none" (the
  // second module not linked), "missing" (the second not installed), "update" (the first too old), "newer" (the first linked, with what updating it adds).
  // Link and Unlink are recorded in window.PREVIEW_LINK_CALLS and change what the next load shows;
// window.PREVIEW_UNLINK_FAILS makes Unlink fail as when the other module refuses.
  const linksPreview = (self, version, others, linkTypes, unlinkType) => {
    const unlinked = new Set();
    const linked = new Set();
    const calls = (window.PREVIEW_LINK_CALLS = []);
    const out = {
      [`${self}/links`]: () => {
        const mode = window.PREVIEW_LINKS || "all";
        return { self, version, modules: others.map(([domain, ver, needs, facts], i) => {
          let state = mode === "none" && i === 1 ? "none" : mode === "missing" && i === 1 ? "missing" : mode === "update" && i === 0 ? "update" : "linked";
          if (unlinked.has(domain)) state = "none";
          if (linked.has(domain)) state = "linked";
          return { domain, state, version: state === "missing" ? null : state === "update" ? "0.1.9" : ver,
            needs: state === "update" ? "0.1.12" : null,
          newer: mode === "newer" && i === 0 ? { version: "9.9.0", what: "something new" } : null,
            facts: { ...facts, at: typeof facts.at === "number" ? Date.now() / 1000 - facts.at : null } };
        }) };
      },
      [unlinkType]: (msg) => {
      calls.push(["unlink", msg.domain]);
      if (window.PREVIEW_UNLINK_FAILS) throw { code: "refused", message: `${msg.domain} did not unlink: busy` };
      unlinked.add(msg.domain); linked.delete(msg.domain); return { unlinked: msg.domain }; },
    };
    for (const [type, domainOf] of linkTypes) {
      out[type] = (msg) => { const d = domainOf(msg); calls.push(["link", d]); linked.add(d); unlinked.delete(d); return { linked: d }; };
    }
    return out;
  };
  const areaInfo = { rt_update: false, suggested: null, areas: [
    { id: "bathroom", name: "Bathroom", room: null, sensors: ["sensor.bathroom_inside_switch_device_temperature"] },
    { id: "hallway", name: "Entryway", room: null, sensors: ["sensor.entryway_door_switch_device_temperature"] },
    { id: "living_room", name: "Living Room", room: { id: "living_room", name: "Living room" }, sensors: ["sensor.living_room_ac_temperature"] },
    { id: "toilet", name: "Toilet", room: null, sensors: ["sensor.toilet_inside_switch_device_temperature"] },
    { id: "laundry", name: "Utility Room", room: null, sensors: ["sensor.boiler_outlet_device_temperature"] }] };
  window.PREVIEW_ANSWERS = { "underfloor_heating/settings/get": config, "underfloor_heating/areas": areaInfo, "underfloor_heating/history": history,
    "underfloor_heating/chart": chart, "underfloor_heating/ask/chart": askChart };
  Object.assign(window.PREVIEW_ANSWERS, linksPreview("underfloor_heating", "0.5.4", [["room_thermostat", "0.24.4", "0.24.0", { at: 8, count: 4 }],
    ["ebus_boiler", "0.1.21", "0.1.0", { at: 20, flow: 42 }]], [["underfloor_heating/link", (m) => m.domain]], "underfloor_heating/unlink"));
  const st = (id, name, attrs = {}, state = "off") => [id, { entity_id: id, state, attributes: { friendly_name: name, ...attrs } }];
  const states = Object.fromEntries([
    ...[1, 2, 3, 4, 5, 6].map((n) => st(`switch.under_floor_heating_relay_${n}`, `Under Floor Heating Relay_${n}`)),
    st("switch.manifold_pump_plug", "Manifold pump plug"), st("switch.kettle", "Kettle"),
    st("sensor.under_floor_heating_temperature_supply", "Supply", { device_class: "temperature" }, "27.2"),
    st("sensor.under_floor_heating_temperature_return", "Return", { device_class: "temperature" }, "26.8"),
    st("sensor.hall_temperature", "Hall temperature", { device_class: "temperature" }, "19.8"),
    st("binary_sensor.living_room_window", "Living room window", { device_class: "window" }),
    st("binary_sensor.front_door", "Front door", { device_class: "door" }, "on"),
    st("sensor.living_room_ac_temperature", "Living Room AC Temperature", { device_class: "temperature", unit_of_measurement: "°C" }, "22"),
    st("sensor.boiler_outlet_device_temperature", "Boiler Outlet Температура", { device_class: "temperature", unit_of_measurement: "°C" }, "33"),
    st("sensor.toilet_inside_switch_device_temperature", "Toilet Inside Switch Температура", { device_class: "temperature", unit_of_measurement: "°C" }, "23"),
    st("sensor.entryway_door_switch_device_temperature", "Entryway Door Switch Температура", { device_class: "temperature", unit_of_measurement: "°C" }, "20"),
    st("sensor.bathroom_inside_switch_device_temperature", "Bathroom Inside Switch Температура", { device_class: "temperature", unit_of_measurement: "°C" }, "24"),
  ]);
  const entities = Object.fromEntries(["boiler_outlet", "toilet_inside_switch", "entryway_door_switch", "bathroom_inside_switch"]
    .map((k) => [`sensor.${k}_device_temperature`, { entity_id: `sensor.${k}_device_temperature`, entity_category: "diagnostic" }]));
  window.PREVIEW_HASS = {
    states, entities,
    areas: Object.fromEntries(areaInfo.areas.map((a) => [a.id, { area_id: a.id, name: a.name }])),
    connection: { subscribeMessage: async (cb) => { window.__push = (patch) => cb({ ...data, ...(patch || {}) }); setTimeout(() => cb(data), 0); return () => {}; } },
    config: { time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone },
    callWS: async (msg) => { const a = window.PREVIEW_ANSWERS?.[msg.type]; return typeof a === "function" ? a(msg) : a ?? {}; },
  };
})();
