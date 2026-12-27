"""Versioned sensor packet decoding and open-loop skid-steer mixing; no ROS dependency."""
import json
import math

def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)

def decode_packet(line):
    packet = json.loads(line)
    if not isinstance(packet, dict) or packet.get("v") != 1:
        raise ValueError("unsupported packet version")
    result = {}
    for key in ("left_m", "right_m"):
        value = packet[key]
        result[key] = None if value is None else number(value)
        if result[key] is not None and result[key] <= 0:
            raise ValueError("invalid distance")
    for key in ("accel_mps2", "gyro_radps"):
        value = packet[key]
        if value is not None:
            if not isinstance(value, list) or len(value) != 3:
                raise ValueError("expected XYZ vector")
            value = tuple(number(x) for x in value)
        result[key] = value
    if (result["accel_mps2"] is None) != (result["gyro_radps"] is None):
        raise ValueError("partial IMU vector")
    return result

def mix(linear, angular, track_m, max_speed_mps, max_duty):
    linear, angular, track_m, max_speed_mps, max_duty = map(number, (linear, angular, track_m, max_speed_mps, max_duty))
    if track_m <= 0 or max_speed_mps <= 0 or not 0 < max_duty <= 1:
        raise ValueError("invalid calibrated drive limits")
    left = linear - angular * track_m / 2
    right = linear + angular * track_m / 2
    scale = max(max_speed_mps, abs(left), abs(right))
    return left / scale * max_duty, right / scale * max_duty
