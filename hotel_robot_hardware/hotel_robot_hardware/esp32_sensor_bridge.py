"""Read newline-delimited USB serial telemetry; publish only real, valid measurements."""
import time
import serial
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, Range
from .protocol import decode_packet

class SensorBridge(Node):
    def __init__(self):
        super().__init__("esp32_sensor_bridge")
        for key, value in {"port": "", "baudrate": 115200, "min_range": 0.02,
                           "max_range": 2.0, "field_of_view": 0.26,
                           "accel_variance": 0.1, "gyro_variance": 0.01}.items():
            self.declare_parameter(key, value)
        self.port = self.get_parameter("port").value
        if not self.port:
            raise ValueError("Specify the ESP32 serial device by stable USB path")
        self.connection = None
        self.next_attempt = 0
        self.buffer = bytearray()
        self.last_warning = 0
        self.imu = self.create_publisher(Imu, "/imu/data_raw", qos_profile_sensor_data)
        self.ranges = [self.create_publisher(Range, "/ultrasonic/" + side, qos_profile_sensor_data)
                       for side in ("front_left", "front_right")]
        self.create_timer(0.02, self.poll)
    def disconnect(self):
        if self.connection:
            self.connection.close()
        self.connection = None
        self.buffer.clear()
        self.next_attempt = time.monotonic() + 2
    def poll(self):
        if self.connection is None:
            if time.monotonic() < self.next_attempt:
                return
            try:
                self.connection = serial.Serial(self.port, self.get_parameter("baudrate").value, timeout=0)
                self.connection.reset_input_buffer()
            except (serial.SerialException, OSError):
                self.disconnect()
            return
        try:
            self.buffer.extend(self.connection.read(2048))
            while b"\n" in self.buffer:
                line, _, tail = self.buffer.partition(b"\n")
                self.buffer = bytearray(tail)
                if len(line) > 512:
                    continue
                try:
                    self.publish_packet(decode_packet(line))
                except (ValueError, KeyError, TypeError, UnicodeError):
                    if time.monotonic() - self.last_warning > 5:
                        self.get_logger().warn("Invalid ESP32 packet discarded")
                        self.last_warning = time.monotonic()
            if len(self.buffer) > 512:
                self.buffer.clear()
        except (serial.SerialException, OSError):
            self.disconnect()
    def publish_packet(self, data):
        stamp = self.get_clock().now().to_msg()
        for value, pub, frame in zip((data["left_m"], data["right_m"]), self.ranges,
                                     ("ultrasonic_fl_link", "ultrasonic_fr_link")):
            lower = self.get_parameter("min_range").value
            upper = self.get_parameter("max_range").value
            if value is None or not lower <= value <= upper:
                continue  # unknown is not a free-space observation
            msg = Range()
            msg.header.stamp, msg.header.frame_id = stamp, frame
            msg.radiation_type = Range.ULTRASOUND
            msg.field_of_view = self.get_parameter("field_of_view").value
            msg.min_range, msg.max_range, msg.range = lower, upper, value
            pub.publish(msg)
        if data["gyro_radps"] is not None:
            msg = Imu()
            msg.header.stamp, msg.header.frame_id = stamp, "imu_link"
            msg.orientation_covariance[0] = -1.0  # raw MPU, no orientation estimate
            msg.linear_acceleration.x, msg.linear_acceleration.y, msg.linear_acceleration.z = data["accel_mps2"]
            msg.angular_velocity.x, msg.angular_velocity.y, msg.angular_velocity.z = data["gyro_radps"]
            for idx in (0, 4, 8):
                msg.linear_acceleration_covariance[idx] = self.get_parameter("accel_variance").value
                msg.angular_velocity_covariance[idx] = self.get_parameter("gyro_variance").value
            self.imu.publish(msg)
    def destroy_node(self):
        self.disconnect()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = SensorBridge()
        rclpy.spin(node)
    finally:
        if node:
            node.destroy_node()
        rclpy.try_shutdown()
