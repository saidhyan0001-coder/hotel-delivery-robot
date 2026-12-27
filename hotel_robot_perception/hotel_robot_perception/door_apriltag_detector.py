"""Forward door camera, AprilTag 36h11 decoding; calibrated distance or unknown."""
import json
import math
from pathlib import Path

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image
from std_msgs.msg import String


class DoorAprilTagDetector(Node):
    def __init__(self):
        super().__init__('door_apriltag_detector')
        self.declare_parameter('image_topic', '/front_camera/image_raw')
        self.declare_parameter('camera_info_topic', '/front_camera/camera_info')
        self.declare_parameter('registry_file', '')
        self.tag_sizes = {}
        registry = self.get_parameter('registry_file').value
        if registry:
            for room in json.loads(Path(registry).read_text())['rooms']:
                if room.get('active') and room.get('tag_id') is not None and room.get('tag_size_m'):
                    self.tag_sizes[int(room['tag_id'])] = float(room['tag_size_m'])
        self.bridge = CvBridge()
        self.camera_info = None
        aruco = cv2.aruco
        self.dictionary = aruco.getPredefinedDictionary(aruco.DICT_APRILTAG_36h11)
        self.detector = (aruco.ArucoDetector(self.dictionary, aruco.DetectorParameters())
                         if hasattr(aruco, 'ArucoDetector') else None)
        self.parameters = aruco.DetectorParameters_create() if self.detector is None else None
        self.pub = self.create_publisher(String, '/tag_detections', 10)
        self.create_subscription(CameraInfo, self.get_parameter('camera_info_topic').value,
                                 self.on_camera_info, qos_profile_sensor_data)
        self.create_subscription(Image, self.get_parameter('image_topic').value,
                                 self.on_image, qos_profile_sensor_data)

    def on_camera_info(self, info):
        self.camera_info = info

    def distance(self, corners, tag_id, image):
        info = self.camera_info
        size = self.tag_sizes.get(tag_id)
        if (not size or info is None or not info.k[0] or not info.k[4] or
                info.width != image.width or info.height != image.height or
                info.header.frame_id != image.header.frame_id):
            return None
        half = size / 2
        points = np.array([[-half, half, 0], [half, half, 0],
                           [half, -half, 0], [-half, -half, 0]], dtype=np.float64)
        valid, _, translation = cv2.solvePnP(points, corners.reshape(4, 2).astype(np.float64),
                                             np.array(info.k).reshape(3, 3), np.array(info.d),
                                             flags=cv2.SOLVEPNP_IPPE_SQUARE)
        if not valid or float(translation[2, 0]) <= 0:
            return None
        distance = float(np.linalg.norm(translation))
        return distance if math.isfinite(distance) else None

    def on_image(self, image):
        result = []
        try:
            gray = cv2.cvtColor(self.bridge.imgmsg_to_cv2(image, 'bgr8'), cv2.COLOR_BGR2GRAY)
            if self.detector is not None:
                corners, ids, _ = self.detector.detectMarkers(gray)
            else:
                corners, ids, _ = cv2.aruco.detectMarkers(gray, self.dictionary,
                                                           parameters=self.parameters)
            if ids is not None:
                for tag_corners, tag_id in zip(corners, ids.flatten()):
                    tag_id = int(tag_id)
                    result.append({'id': tag_id, 'distance_m': self.distance(tag_corners, tag_id, image)})
        except (cv2.error, ValueError, RuntimeError) as exc:
            self.get_logger().warn(f'Door image processing failed: {exc}')
        stamp = image.header.stamp.sec + image.header.stamp.nanosec / 1e9
        self.pub.publish(String(data=json.dumps({'frame_s': stamp, 'detections': result}, allow_nan=False)))


def main(args=None):
    rclpy.init(args=args)
    node = DoorAprilTagDetector()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()
