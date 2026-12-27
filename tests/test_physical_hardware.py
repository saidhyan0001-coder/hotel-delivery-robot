import sys
import json
from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hotel_robot_hardware"))
from hotel_robot_hardware.protocol import decode_packet, mix

class PhysicalHardwareTests(unittest.TestCase):
    def test_serial_packet(self):
        packet = decode_packet(b'{"v":1,"left_m":0.5,"right_m":null,"accel_mps2":[0,0,9.81],"gyro_radps":[0,0,0.1]}')
        self.assertEqual(packet["left_m"], 0.5)
        self.assertIsNone(packet["right_m"])
        self.assertEqual(packet["gyro_radps"], (0.0, 0.0, 0.1))
    def test_bad_packet(self):
        for line in ('{}', '{"v":1,"left_m":NaN,"right_m":null,"accel_mps2":null,"gyro_radps":null}',
                     '{"v":1,"left_m":-1,"right_m":null,"accel_mps2":null,"gyro_radps":null}'):
            with self.assertRaises((ValueError, KeyError)):
                decode_packet(line)
    def test_mix(self):
        self.assertEqual(mix(0,0,0.3,0.5,0.4), (0,0))
        self.assertAlmostEqual(mix(0.5,0,0.3,0.5,0.4)[0], 0.4)
        left, right = mix(0,1,0.3,0.5,0.4)
        self.assertAlmostEqual(left, -right)
        self.assertLess(left, 0)
        self.assertLessEqual(max(map(abs, mix(1,3,0.3,0.5,0.4))), 0.4)
    def test_x2_profile(self):
        data = yaml.safe_load((ROOT / "hotel_robot_navigation/config/ydlidar_x2.yaml").read_text())
        p = data["ydlidar_ros2_driver_node"]["ros__parameters"]
        self.assertEqual((p["baudrate"],p["sample_rate"],p["frame_id"]), (115200,3,"laser_frame"))
        self.assertTrue(p["isSingleChannel"])
    def test_reference_pin_map(self):
        config = json.loads((ROOT / "hotel_robot_navigation/config/motor_channels.example.json").read_text())
        pins = [c[k] for c in config["channels"] for k in ("enable", "in1", "in2")]
        self.assertEqual(len(set(pins)), 12)
        self.assertFalse(config["commissioned"])
        self.assertIsNone(config["measured_max_speed_mps"])
        firmware = (ROOT / "firmware/esp32_sensors/esp32_sensors.ino").read_text()
        self.assertIn("WIRING_VERIFIED = false", firmware)
        self.assertIn("SDA_PIN = 21, SCL_PIN = 22", firmware)

    def test_physical_motion_is_opt_in_and_isolated(self):
        source = (ROOT / "hotel_robot_navigation/launch/robot_system.launch.py").read_text()
        self.assertIn("'enable_motors': 'false'", source)
        self.assertIn("'enable_navigation': 'false'", source)
        self.assertIn("'command_topic': '/manual_cmd_vel'", source)
        self.assertNotIn("motor_encoder_driver_node", source)
        cfg = (ROOT / "hotel_robot_navigation/config/cartographer_x2_mapping.lua").read_text()
        self.assertIn("use_odometry = false", cfg)
        self.assertIn("provide_odom_frame = true", cfg)

if __name__ == "__main__":
    unittest.main()
