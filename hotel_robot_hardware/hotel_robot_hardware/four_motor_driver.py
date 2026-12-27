"""Opt-in bench driver for four unencoded DC motors on two dual H-bridges.
No odometry is fabricated from commands. External E-stop/power cut required.
"""
import json
import math
from pathlib import Path
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from .protocol import mix

class FourMotorDriver(Node):
    def __init__(self):
        super().__init__("four_motor_driver")
        self.declare_parameter("driver_config", "")
        self.declare_parameter("command_topic", "/manual_cmd_vel")
        path = self.get_parameter("driver_config").value
        if not path:
            raise ValueError("Explicit commissioned driver configuration required")
        config = json.loads(Path(path).read_text())
        if config.get("commissioned") is not True or config.get("interface") != "pwm_in1_in2":
            raise ValueError("Motor configuration must be commissioned and use the supported interface")
        self.track = config["track_m"]
        self.speed = config["measured_max_speed_mps"]
        self.duty = config["max_duty"]
        mix(0, 0, self.track, self.speed, self.duty)
        channels = config["channels"]
        if sorted(c["wheel"] for c in channels) != ["fl", "fr", "rl", "rr"]:
            raise ValueError("Exactly four wheel channels required")
        pins = [c[k] for c in channels for k in ("enable", "in1", "in2")]
        if any(type(p) is not int or not 0 <= p <= 27 for p in pins) or len(set(pins)) != 12:
            raise ValueError("Require 12 distinct BCM GPIO pins")
        if any(type(c["invert"]) is not bool for c in channels):
            raise ValueError("Define calibrated direction for each channel")
        from gpiozero import DigitalOutputDevice, PWMOutputDevice
        self.devices = []
        self.outputs = []
        try:
            for c in channels:
                en = PWMOutputDevice(c["enable"], initial_value=0)
                self.devices.append(en)
                a = DigitalOutputDevice(c["in1"], initial_value=False)
                self.devices.append(a)
                b = DigitalOutputDevice(c["in2"], initial_value=False)
                self.devices.append(b)
                self.outputs.append((c, en, a, b))
        except Exception:
            for dev in self.devices:
                dev.close()
            raise
        self.last_cmd = 0
        self.command = (0.0, 0.0)
        self.create_subscription(Twist, self.get_parameter("command_topic").value, self.receive, 1)
        self.create_timer(0.05, self.update)
    def receive(self, msg):
        try:
            self.command = mix(msg.linear.x, msg.angular.z, self.track, self.speed, self.duty)
            self.last_cmd = time.monotonic()
        except ValueError:
            self.command = (0.0, 0.0)
            self.last_cmd = 0
    def update(self):
        left, right = self.command if time.monotonic() - self.last_cmd < 0.25 else (0., 0.)
        for c, en, a, b in self.outputs:
            value = left if c["wheel"] in ("fl", "rl") else right
            if c["invert"]:
                value = -value
            # Disable before changing direction; zero means coasting (driver dependent).
            forward, reverse = value > 0, value < 0
            if a.value != forward or b.value != reverse:
                en.value = 0
                a.value, b.value = forward, reverse
            en.value = abs(value)
    def destroy_node(self):
        for _, en, a, b in self.outputs:
            en.value = 0
            a.off(); b.off()
        for dev in self.devices:
            dev.close()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = FourMotorDriver()
        rclpy.spin(node)
    finally:
        if node:
            node.destroy_node()
        rclpy.try_shutdown()
