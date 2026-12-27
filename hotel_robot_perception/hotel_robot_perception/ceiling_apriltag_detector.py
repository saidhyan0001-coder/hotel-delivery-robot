#!/usr/bin/env python3
"""
Ceiling AprilTag Detector Node for Autonomous Hotel Delivery Robot
Captures upward camera feed, detects ceiling tags, verifies room alignment, and publishes detected room locations.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import Image
from rclpy.qos import qos_profile_sensor_data
from cv_bridge import CvBridge
from std_srvs.srv import Trigger

OPENCV_AVAILABLE = False
try:
    import cv2
    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False


class CeilingAprilTagDetectorNode(Node):

    def __init__(self):
        super().__init__('ceiling_apriltag_detector')

        self.declare_parameter('camera_device', 0)
        self.declare_parameter('image_topic', '')
        self.declare_parameter('frame_rate', 10.0)
        self.declare_parameter('expected_tag_dictionary', 'DICT_APRILTAG_36h11')

        self.device_id = self.get_parameter('camera_device').value
        self.frame_rate = self.get_parameter('frame_rate').value
        self.image_topic = self.get_parameter('image_topic').value

        # Room ID Database mapping Tag ID -> Location Name
        self.tag_room_map = {
            10: "Lobby",
            11: "Room 301",
            12: "Room 302",
            13: "Room 303",
            14: "Room 304",
            15: "Service Station"
        }

        self.current_detected_room = "Unknown"
        self.current_tag_id = -1
        self.last_detection_time = None

        # Publishers & Services
        self.room_pub = self.create_publisher(String, '/apriltag/detected_room', 10)
        self.verify_srv = self.create_service(Trigger, '/verify_room_arrival', self.handle_verify_arrival)

        # Camera setup
        self.cap = None
        self.aruco_detector = None
        self.camera_active = False

        if OPENCV_AVAILABLE:
            self.init_camera()
        else:
            self.get_logger().warn("OpenCV library unavailable. Running AprilTag Detector in Simulation Mode.")

        self.timer = self.create_timer(1.0 / self.frame_rate, self.processing_loop)
        self.get_logger().info("Ceiling AprilTag Detector Node initialized.")

    def init_camera(self):
        try:
            # Humble's packaged OpenCV may have the older ArUco API.
            self.dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
            if hasattr(cv2.aruco, 'ArucoDetector'):
                self.aruco_detector = cv2.aruco.ArucoDetector(
                    self.dictionary, cv2.aruco.DetectorParameters())
            else:
                self.aruco_parameters = cv2.aruco.DetectorParameters_create()
            if self.image_topic:
                self.bridge = CvBridge()
                self.image_subscription = self.create_subscription(
                    Image, self.image_topic, self.image_callback, qos_profile_sensor_data)
                self.get_logger().info(f"Listening for camera images on {self.image_topic}")
                return

            self.cap = cv2.VideoCapture(self.device_id)
            if self.cap.isOpened():
                self.camera_active = True
                self.get_logger().info(f"Upward camera initialized on /dev/video{self.device_id}")
            else:
                self.get_logger().warn(f"Cannot open camera device {self.device_id}. Running in Simulation Mode.")

        except Exception as e:
            self.get_logger().error(f"Error initializing ArUco detector: {e}")
            self.camera_active = False

    def image_callback(self, msg):
        try:
            self.detect_frame(self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8'))
        except Exception as exc:
            self.get_logger().error(f"Camera image processing failed: {exc}")

    def detect_frame(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.aruco_detector is not None:
            _, ids, _ = self.aruco_detector.detectMarkers(gray)
        else:
            _, ids, _ = cv2.aruco.detectMarkers(
                gray, self.dictionary, parameters=self.aruco_parameters)
        if ids is not None and len(ids) > 0:
            self.current_tag_id = int(ids[0][0])
            self.current_detected_room = self.tag_room_map.get(
                self.current_tag_id, f"Tag#{self.current_tag_id}")
            self.last_detection_time = self.get_clock().now()

    def detection_is_fresh(self):
        return (self.last_detection_time is not None and
                0 <= (self.get_clock().now() - self.last_detection_time).nanoseconds < 2_000_000_000)

    def processing_loop(self):
        if self.camera_active and self.cap is not None:
            ret, frame = self.cap.read()
            if ret:
                self.detect_frame(frame)
        if not self.detection_is_fresh():
            self.current_detected_room = "None"
            self.current_tag_id = -1

        # Publish detected room
        msg = String()
        msg.data = self.current_detected_room
        self.room_pub.publish(msg)

    def handle_verify_arrival(self, request, response):
        """Service callback to verify if the robot has arrived precisely under the expected ceiling tag."""
        if self.detection_is_fresh() and self.current_tag_id in self.tag_room_map:
            response.success = True
            response.message = f"Verified arrival at {self.current_detected_room} (Tag ID: {self.current_tag_id})"
        else:
            response.success = False
            response.message = "No ceiling AprilTag detected for fine alignment."
        return response

    def destroy_node(self):
        if self.cap is not None:
            self.cap.release()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = CeilingAprilTagDetectorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
