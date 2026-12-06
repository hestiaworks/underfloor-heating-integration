"""Every default the module starts with. Times in seconds, temperatures in °C."""

DOMAIN = "underfloor_heating"
VERSION = "0.6.3"
PAGE_MODULE_URL = f"/{DOMAIN}/frontend/underfloor-heating-page.js?v={VERSION}"

LOOPS = (1, 2, 3, 4, 5, 6)
DEFAULT_RELAYS = {n: f"switch.under_floor_heating_relay_{n}" for n in LOOPS}
DEFAULT_SUPPLY = "sensor.under_floor_heating_temperature_supply"
DEFAULT_RETURN = "sensor.under_floor_heating_temperature_return"
VALVE_TYPES = ("no", "nc")
DEFAULT_VALVE_TYPE = "no"  # normally open: relay on = loop closed

MIN_OPEN_S = 3600
MIN_CLOSED_S = 1800
ACTUATOR_S = 180
MISMATCH_S = 60
UNKNOWN_PROBLEM_S = 300
RESEND_GAP_S = 60

PUMP_START_S = 180
PUMP_STOP_S = 180
PUMP_SPEED = 2

MIXING = 38
FLOOR_MARGIN = 4
# Adaptive floor request, counted from the mixing valve's setting (its knob reads high):
ASK_WANT_UNDER = 3  # floor water wanted
ASK_START_OVER = 8  # first ask
ASK_MIN_OVER = 3  # never ask less
GUARD_WARN_MARGIN = 5
GUARD_CUT_MARGIN = 10
GUARD_RECOVER_S = 600

SURFACE_MAX = 27
SURFACE_MAX_BATHROOM = 29
SURFACE_HYST = 1

ADD_BELOW = 1.0
ADD_AFTER_S = 7200
SHARED_MARGIN = 1.5
WINDOW_DELAY_S = 900
STALE_DEMAND_S = 600

RENEW_S = 60
REQUEST_TTL = 600
FLOOR_SOURCE = f"{DOMAIN}.floor_minimum"
FLOOR_LABEL = "Floor loops"

EXERCISE = {"enabled": True, "weekday": 6, "hour": 11, "minutes": 10}  # Sundays 11:00, 10 min a loop

LOG_DAYS = 30
DAYS_KEEP = 400
KW_PER_LPM_K = 0.0697  # 4.186 kJ/(kg·K) ÷ 60 s, 1 l ≈ 1 kg

MIN_VERSIONS = {"ebus_boiler": "0.1.0", "room_thermostat": "0.24.0"}
AREAS_FROM = "0.24.0"  # Room Thermostat publishes its rooms' areas from this version
# Settings · Linked modules: below FLOW_FROM nothing flows between the two (Update needed); a linked
# module older than NEWER still works, and the row says what updating it adds.
FLOW_FROM = {"ebus_boiler": "0.1.0", "room_thermostat": "0.22.0"}
NEWER = {"room_thermostat": (AREAS_FROM, "rooms from Home Assistant areas")}
MODULE_NAMES = {"ebus_boiler": "Boiler", "room_thermostat": "Room Thermostat"}

SIGNAL_UPDATE = f"{DOMAIN}_update"

STORE_KEY = DOMAIN
STORE_VERSION = 1

PAGE_COMPONENT = "underfloor-heating-page"
PAGE_URL_PATH = "underfloor-heating"
