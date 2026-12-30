import math
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'hotel_robot_hardware'))
from hotel_robot_hardware.simulation_velocity_guard import inspect_scan, guarded_velocity


class SimulationGuardTest(unittest.TestCase):
    def scan(self, range_value=math.inf, index=180):
        values = [math.inf] * 360
        values[index] = range_value
        return inspect_scan(values, -math.pi, math.pi / 180, 0.12, 12.0, 10.0)

    def test_limits_with_clear_scan(self):
        self.assertEqual(guarded_velocity((0.9, -2.0), 10.0, self.scan(), 10.1),
                         (0.5, -1.0))

    def test_stops_forward_reverse_and_rotation(self):
        for index in (0, 90, 180, 270):
            scan = self.scan(0.15, index)
            for command in ((0.4, 0.0), (-0.4, 0.0), (0.0, 1.0)):
                self.assertEqual(guarded_velocity(command, 10.0, scan, 10.1), (0.0, 0.0))

    def test_slows_in_buffer(self):
        x, z = guarded_velocity((0.4, 0.8), 10.0, self.scan(0.30), 10.1)
        self.assertGreater(x, 0.0)
        self.assertLess(x, 0.4)
        self.assertAlmostEqual(z, 2 * x)

    def test_stops_when_data_invalid_or_stale(self):
        for scan in (None, self.scan(math.nan), self.scan(-math.inf), self.scan(0.01)):
            self.assertEqual(guarded_velocity((0.4, 0.0), 10.0, scan, 10.1), (0.0, 0.0))
        self.assertEqual(guarded_velocity((0.4, 0.0), 10.6, self.scan(), 10.6), (0.0, 0.0))
        self.assertEqual(guarded_velocity((0.4, 0.0), 9.0, self.scan(), 10.1), (0.0, 0.0))
        self.assertEqual(guarded_velocity((math.nan, 0.0), 10.0, self.scan(), 10.1), (0.0, 0.0))
        self.assertIsNone(inspect_scan([math.inf] * 90, 0, math.pi / 180, 0.12, 12., 10.))

    def test_simulation_route_not_physical(self):
        p = ROOT / 'hotel_robot_description/urdf/hotel_robot.urdf.xacro'
        xml = ET.parse(p)
        ns = {'xacro': 'http://www.ros.org/wiki/xacro'}
        ros = xml.find(".//plugin[@name='diff_drive_controller']/ros")
        self.assertEqual(xml.find("xacro:arg[@name='guarded_velocity']", ns).get('default'), 'false')
        self.assertEqual(ros.find("xacro:if/remapping", ns).text, 'cmd_vel:=/cmd_vel_guarded')
        self.assertEqual(ros.find("xacro:unless/remapping", ns).text, 'cmd_vel:=cmd_vel')
        sim = (ROOT / 'hotel_robot_navigation/launch/gazebo_simulation.launch.py').read_text()
        physical = (ROOT / 'hotel_robot_navigation/launch/robot_system.launch.py').read_text()
        self.assertIn("executable='simulation_velocity_guard'", sim)
        self.assertIn("DeclareLaunchArgument('enable_sim_guard', default_value='false'", sim)
        self.assertIn("DeclareLaunchArgument('enable_navigation_deadline', default_value='false'", sim)
        self.assertIn("condition=IfCondition(enable_sim_guard)", sim)
        self.assertNotIn('simulation_velocity_guard', physical)
        self.assertIn("'command_topic': '/manual_cmd_vel'", physical)


if __name__ == '__main__':
    unittest.main()
