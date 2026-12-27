"""Convert Cartographer's *local* odom TF into a velocity estimate for Nav2.
Not encoder odometry; only publishes on fresh transform stamps. No TF broadcast.
"""
import math
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from nav_msgs.msg import Odometry
from tf2_ros import Buffer, TransformListener, TransformException

class ScanOdometry(Node):
    def __init__(self):
        super().__init__("scan_odometry")
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, self)
        self.last = None
        self.publisher = self.create_publisher(Odometry, "/odometry/filtered", 10)
        self.create_timer(0.05, self.tick)
    def tick(self):
        try:
            tf = self.buffer.lookup_transform("odom", "base_footprint", Time())
        except TransformException:
            self.last = None
            return
        t = Time.from_msg(tf.header.stamp)
        age = (self.get_clock().now() - t).nanoseconds / 1e9
        if not 0 <= age < 0.5:
            self.last = None
            return
        p = tf.transform.translation
        q = tf.transform.rotation
        yaw = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
        last = self.last
        current = (t.nanoseconds, p.x, p.y, yaw)
        if last and last[0] == current[0]:
            return
        self.last = current
        if last is None:
            return
        dt = (current[0]-last[0]) / 1e9
        if not 0 < dt <= 0.5:
            return
        dx, dy = current[1]-last[1], current[2]-last[2]
        dyaw = math.atan2(math.sin(yaw-last[3]), math.cos(yaw-last[3]))
        msg = Odometry()
        msg.header.stamp = tf.header.stamp
        msg.header.frame_id, msg.child_frame_id = "odom", "base_footprint"
        msg.pose.pose.position.x, msg.pose.pose.position.y = p.x, p.y
        msg.pose.pose.orientation = q
        msg.twist.twist.linear.x = (math.cos(yaw)*dx+math.sin(yaw)*dy)/dt
        msg.twist.twist.linear.y = (-math.sin(yaw)*dx+math.cos(yaw)*dy)/dt
        msg.twist.twist.angular.z = dyaw/dt
        # Conservative provisional variances; calibrate against ground truth.
        for i in range(6):
            msg.pose.covariance[i*7] = 1.0
            msg.twist.covariance[i*7] = 1.0
        self.publisher.publish(msg)

def main(args=None):
    rclpy.init(args=args)
    node = ScanOdometry()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
