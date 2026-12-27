"""Vapi + TinyLlama voice ordering bridge. Only the validated intake service can queue a task."""
import functools
import json
import os
import threading

import rclpy
from rclpy.node import Node
from hotel_robot_delivery.local_intent import interpret
from hotel_robot_delivery.workflow import Registry
from hotel_robot_interfaces.srv import SubmitDelivery
from .voice_tools import VoiceTools
from .webhook import make_server
from .guest_app import make_app
from ament_index_python.packages import get_package_share_directory

class VapiRosBridgeNode(Node):
    def __init__(self):
        super().__init__('vapi_ros_bridge_node')
        for key, default in [('registry_file', ''), ('webhook_port', 8080),
                             ('ollama_model', 'tinyllama'), ('ollama_timeout_s', 15.0),
                             ('allow_submission', False), ('enable_guest_app', False), ('guest_app_port', 8081)]:
            self.declare_parameter(key, default)
        registry = Registry.load(self.get_parameter('registry_file').value)
        secret = os.environ.get('VAPI_WEBHOOK_SECRET', '')
        allow = self.get_parameter('allow_submission').value
        if allow and not self.get_parameter('use_sim_time').value:
            raise RuntimeError('Physical Vapi mode is proposal-only')
        self.client = self.create_client(SubmitDelivery, '/delivery/submit')
        local = functools.partial(interpret, model=self.get_parameter('ollama_model').value,
                                  timeout=self.get_parameter('ollama_timeout_s').value)
        tools = VoiceTools(registry, local, self.submit, allow_submission=allow)
        self.app_server = None
        self.app_thread = None
        self.server = make_server(self.get_parameter('webhook_port').value, secret, tools)
        if self.get_parameter('enable_guest_app').value:
            try:
                self.app_server = make_app(self.get_parameter('guest_app_port').value,
                    os.environ.get('HOTEL_APP_TOKEN', ''), registry, local, self.submit, allow,
                    os.path.join(get_package_share_directory('vapi_llm_interface'), 'web'),
                    os.environ.get('VAPI_PUBLIC_KEY', ''), os.environ.get('VAPI_ASSISTANT_ID', ''))
                self.app_thread = threading.Thread(target=self.app_server.serve_forever, daemon=True)
                self.app_thread.start()
            except Exception:
                self.server.server_close()
                raise
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.get_logger().info('Authenticated Vapi bridge listening on loopback; no actuator access.')

    def submit(self, key, fields):
        if not self.client.wait_for_service(timeout_sec=1.0):
            return False, 'Delivery manager unavailable; contact staff.'
        req = SubmitDelivery.Request()
        req.request_id, req.request_json = key, json.dumps(fields)
        future = self.client.call_async(req)
        done = threading.Event()
        future.add_done_callback(lambda _: done.set())
        if not done.wait(3.0):
            return None, 'Delivery manager acknowledgement unknown; check with staff before retrying.'
        try:
            result = future.result()
            return bool(result.accepted), result.message
        except Exception:
            return None, 'Delivery manager acknowledgement unavailable; contact staff.'

    def destroy_node(self):
        if self.app_server:
            self.app_server.shutdown()
            self.app_thread.join(timeout=2.0)
            self.app_server.server_close()
        self.server.shutdown()
        self.thread.join(timeout=2.0)
        self.server.server_close()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = VapiRosBridgeNode()
        rclpy.spin(node)
    finally:
        if node:
            node.destroy_node()
        rclpy.try_shutdown()
