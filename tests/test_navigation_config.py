"""Static regression checks; these are not a running ROS/Gazebo test."""
import ast
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

import yaml

ROOT = Path(__file__).resolve().parents[1]


class NavigationConfigurationTests(unittest.TestCase):
    def test_python_and_ros_manifests_parse(self):
        for package in ROOT.glob("hotel_robot_*"):
            for path in package.rglob("*.py"):
                ast.parse(path.read_text(), filename=str(path))
            ET.parse(package / "package.xml")
        for path in (ROOT / "vapi_llm_interface").rglob("*.py"):
            ast.parse(path.read_text(), filename=str(path))

    def test_map_odom_chain(self):
        config_dir = ROOT / "hotel_robot_navigation/config"
        slam = yaml.safe_load((config_dir / "slam.yaml").read_text())["slam_toolbox"]["ros__parameters"]
        ekf = yaml.safe_load((config_dir / "ekf.yaml").read_text())["ekf_filter_node"]["ros__parameters"]
        self.assertEqual(slam["map_frame"], "map")
        self.assertEqual(slam["odom_frame"], ekf["world_frame"])
        self.assertEqual(slam["base_frame"], ekf["base_link_frame"])
        self.assertEqual(slam["scan_topic"], "/scan")
        self.assertGreater(slam["transform_publish_period"], 0.0)
        self.assertTrue(ekf["publish_tf"])
        self.assertEqual(len(ekf["odom0_config"]), 15)
        self.assertEqual(len(ekf["imu0_config"]), 15)
        urdf = ET.parse(ROOT / "hotel_robot_description/urdf/hotel_robot.urdf.xacro")
        self.assertEqual(urdf.find(".//plugin[@name='diff_drive_controller']/publish_odom_tf").text, "false")
        cartographer = (config_dir / "cartographer_2d.lua").read_text()
        self.assertIn('published_frame = "odom"', cartographer)
        self.assertIn('provide_odom_frame = false', cartographer)
        shared = (ROOT / "hotel_robot_navigation/launch/mapping_or_localization.launch.py").read_text()
        self.assertIn("online_async_launch.py", shared)
        self.assertIn("cartographer_occupancy_grid_node", shared)
        self.assertIn("localization_launch.py", shared)
        for launch in ("gazebo_simulation.launch.py", "robot_system.launch.py"):
            source = (ROOT / "hotel_robot_navigation/launch" / launch).read_text()
            self.assertIn("mapping_or_localization.launch.py", source)
            self.assertNotIn("node_vapi_bridge,", source)
            self.assertIn("launch_slam,", source)

    def test_humble_navigation_server_config(self):
        config = yaml.safe_load((ROOT / "hotel_robot_navigation/config/nav2_params.yaml").read_text())
        required = ("controller_server", "smoother_server", "planner_server", "behavior_server",
                    "bt_navigator", "waypoint_follower", "velocity_smoother")
        self.assertTrue(set(required).issubset(config))
        bt = config["bt_navigator"]["ros__parameters"]
        self.assertNotIn("plugin_lib_names", bt)
        self.assertEqual(bt["odom_topic"], "/odometry/filtered")

    def test_ament_python_resources(self):
        for pkg in ("hotel_robot_hardware", "hotel_robot_perception", "hotel_robot_delivery", "vapi_llm_interface"):
            self.assertTrue((ROOT / pkg / "resource" / pkg).is_file())
            tree = ast.parse((ROOT / pkg / "setup.py").read_text())
            setup = next(n for n in ast.walk(tree) if isinstance(n, ast.Call)
                         and isinstance(n.func, ast.Name) and n.func.id == "setup")
            zip_safe = next(k.value for k in setup.keywords if k.arg == "zip_safe")
            self.assertIs(ast.literal_eval(zip_safe), True)


if __name__ == "__main__":
    unittest.main()
