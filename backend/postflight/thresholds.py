"""Every health-check threshold in one place.

All values are STARTING VALUES to tune on real flights (see NOTES.md). Each one says where it
came from. Values marked "unverified" are recalled from PX4 documentation and have not been
checked against the current docs page; confirm them before relying on a flag.
"""

# --- General -------------------------------------------------------------------------------
# Events closer together than this are merged into one (spec).
EVENT_MERGE_GAP_S = 2.0
# vehicle_status.arming_state value meaning "armed". Same in old (INIT=0, STANDBY=1, ARMED=2)
# and new (DISARMED=1, ARMED=2) PX4 enums; verified on both fixtures' message definitions.
ARMED_STATE = 2

# --- Battery sag (spec) --------------------------------------------------------------------
BATTERY_SAG_FRACTION = 0.08  # warn when voltage is >= 8 % below its rolling median (spec)
BATTERY_SAG_WINDOW_S = 5.0  # rolling-median window (spec)
CELL_VOLTAGE_WARN_V = 3.5  # per-cell warn (spec)
CELL_VOLTAGE_FAIL_V = 3.3  # per-cell fail (spec)
BATTERY_MIN_VALID_V = 1.0  # samples at or below this are "no reading", not a sag

# --- Vibration -----------------------------------------------------------------------------
# PX4 vibration-analysis guidance / Flight Review colouring, in m/s^2 (unverified):
# below ~15 good, 15-30 marginal, above 30 bad.
VIBRATION_WARN_M_S2 = 15.0
VIBRATION_FAIL_M_S2 = 30.0
VIBRATION_MIN_DURATION_S = 1.0  # must stay above the threshold this long (spec)
VIBRATION_FALLBACK_WINDOW_S = 1.0  # rolling-std window on sensor_combined accel magnitude

# --- GPS quality (spec) --------------------------------------------------------------------
GPS_GAP_WARN_S = 1.0
GPS_GAP_FAIL_S = 5.0
GPS_MIN_FIX_TYPE = 3  # 3 = 3D fix
GPS_MIN_SATELLITES = 6

# --- Failsafes and log errors --------------------------------------------------------------
WARNING_LEVELS = frozenset({"WARNING"})
ERROR_LEVELS = frozenset({"ERROR", "CRITICAL", "ALERT", "EMERGENCY"})
