"""Conservative, simulation-only final velocity filter for HotelBot.

Reference design idea: Wren delivery robot's final command gate (JaisalJain,
Apache-2.0, review link in docs/wren-comparison.md). This implementation is
original and tailored to HotelBot's illustrative 0.35 m square simulator.
Not a physical safety controller.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ScanClearance:
    received: float
    nearest_box_distance: float


def inspect_scan(ranges, start_angle, increment, range_min, range_max, received,
                 laser_x=0.08):
    """Return minimum obstacle distance from the base's square footprint.

    Coordinates assume the Gazebo-only forward-shifted laser_frame in the URDF.
    No partial scans, invalid readings or unknown frame are treated as clear.
    A positive infinity is LaserScan's conventional no-return value.
    """
    if (not all(math.isfinite(v) for v in
                (start_angle, increment, range_min, range_max, received, laser_x)) or
            not 0.0 < increment <= math.radians(5.0) or not 0.0 <= range_min < range_max or
            len(ranges) < 72 or increment * len(ranges) < 2 * math.pi - 2 * increment or
            increment * len(ranges) > 2 * math.pi + 2 * increment):
        return None
    closest = math.inf
    for i, radius in enumerate(ranges):
        if radius == math.inf:
            continue
        if not math.isfinite(radius) or not range_min <= radius <= range_max:
            return None
        angle = start_angle + i * increment
        dx = max(abs(laser_x + radius * math.cos(angle)) - 0.175, 0.0)
        dy = max(abs(radius * math.sin(angle)) - 0.175, 0.0)
        closest = min(closest, math.hypot(dx, dy))
    return ScanClearance(received, closest)


def guarded_velocity(command, command_received, scan, now,
                     max_linear=0.5, max_angular=1.0,
                     scan_timeout=0.5, command_timeout=0.35,
                     stop_clearance=0.12, slow_clearance=0.32):
    """Select a bounded velocity; stop on stale commands/scans or nearby returns."""
    if (command is None or command_received is None or scan is None or
            not all(math.isfinite(v) for v in (*command, command_received,
                                               scan.received, now)) or
            not 0 <= now - command_received <= command_timeout or
            not 0 <= now - scan.received <= scan_timeout):
        return 0.0, 0.0
    if not scan.nearest_box_distance > stop_clearance:
        return 0.0, 0.0
    ratio = 1.0
    if scan.nearest_box_distance < slow_clearance:
        ratio = (scan.nearest_box_distance - stop_clearance) / (slow_clearance - stop_clearance)
    linear, angular = command
    return (max(-max_linear, min(max_linear, linear)) * ratio,
            max(-max_angular, min(max_angular, angular)) * ratio)


def main(args=None):
    # Keep policy independent of ROS so deterministic regression tests can run
    # on machines without Humble or Gazebo. Import ROS only for the node entry point.
    import time
    import rclpy
    from rclpy.clock import Clock, ClockType
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from geometry_msgs.msg import Twist
    from sensor_msgs.msg import LaserScan

    class SimulationGuard(Node):
        def __init__(self):
            super().__init__('simulation_velocity_guard')
            if not self.get_parameter('use_sim_time').value:
                raise RuntimeError("This filter is only for the HotelBot Gazebo simulator")
            self.command = self.command_received = self.scan = None
            self.create_subscription(Twist, '/cmd_vel', self.on_command, 1)
            self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)
            self.pub = self.create_publisher(Twist, '/cmd_vel_guarded', 1)
            # Steady timer still expires commands if Gazebo pauses.
            self.create_timer(0.05, self.tick, clock=Clock(clock_type=ClockType.STEADY_TIME))

        def on_command(self, msg):
            values = (msg.linear.x, msg.linear.y, msg.linear.z,
                      msg.angular.x, msg.angular.y, msg.angular.z)
            self.command = ((msg.linear.x, msg.angular.z)
                            if all(math.isfinite(v) for v in values) else None)
            self.command_received = time.monotonic()

        def on_scan(self, msg):
            if msg.header.frame_id != 'laser_frame':
                self.scan = None
                return
            stamp = msg.header.stamp.sec + 1e-9 * msg.header.stamp.nanosec
            now = self.get_clock().now().nanoseconds * 1e-9
            if not 0 <= now - stamp <= 0.5:
                self.scan = None
                return
            self.scan = inspect_scan(msg.ranges, msg.angle_min, msg.angle_increment,
                                     msg.range_min, msg.range_max, time.monotonic())

        def tick(self):
            linear, angular = guarded_velocity(
                self.command, self.command_received, self.scan, time.monotonic())
            msg = Twist()
            msg.linear.x, msg.angular.z = linear, angular
            self.pub.publish(msg)

    rclpy.init(args=args)
    node = None
    try:
        node = SimulationGuard()
        rclpy.spin(node)
    finally:
        if node is not None:
            try:
                node.pub.publish(Twist())
            finally:
                node.destroy_node()
        rclpy.try_shutdown()
