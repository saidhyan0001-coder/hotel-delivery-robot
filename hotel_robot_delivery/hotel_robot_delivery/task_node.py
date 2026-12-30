"""Optional simulation-only ROS 2 workflow. No real release device or guest messaging."""
import json
import math
import time

import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from std_msgs.msg import String

from hotel_robot_perception.room_verification import RoomVerifier
from .workflow import Registry, DeliveryWorkflow
from .intake import RequestIntake
from .goal_watch import GoalWatch
from hotel_robot_interfaces.srv import SubmitDelivery


class TaskNode(Node):
    def __init__(self):
        super().__init__('delivery_task_manager')
        self.declare_parameter('registry_file', '')
        self.declare_parameter('simulation_only', True)
        self.declare_parameter('required_frames', 3)  # example thresholds; validation pending
        self.declare_parameter('maximum_distance_m', 0.8)
        self.declare_parameter('verification_timeout_s', 15.0)
        self.declare_parameter('pickup_timeout_s', 30.0)
        self.declare_parameter('maximum_retries', 1)
        self.declare_parameter('enable_navigation_deadline', False)
        self.declare_parameter('navigation_timeout_s', 120.0)
        if not self.get_parameter('simulation_only').value or not self.get_parameter('use_sim_time').value:
            raise RuntimeError("Experimental task manager is restricted to simulation")
        self.workflow = DeliveryWorkflow(Registry.load(self.get_parameter('registry_file').value))
        self.intake = RequestIntake(self.workflow)
        self.create_service(SubmitDelivery, '/delivery/submit', self.on_submit)
        self.pub = self.create_publisher(String, '/delivery/status', 10)
        self.create_subscription(String, '/delivery/request', self.on_request, 10)
        self.create_subscription(String, '/delivery/operator_event', self.on_operator_event, 10)
        self.create_subscription(String, '/tag_detections', self.on_tags, 10)
        self.client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.create_timer(0.25, self.check_timeout)
        from rclpy.clock import Clock, ClockType
        deadline = (self.get_parameter('navigation_timeout_s').value
                    if self.get_parameter('enable_navigation_deadline').value else None)
        self.goal_watch = GoalWatch(deadline)
        self.goal_handle = None
        self.create_timer(0.1, self.check_navigation_timeout, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.verifier = None
        self.verification_started = None
        self.wait_until = None
        self.retries = 0
        self.publish()

    def now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def publish(self, reason=None):
        self.pub.publish(String(data=json.dumps({
            'state': self.workflow.state, 'request': self.workflow.request,
            'outcome': self.workflow.outcome, 'reason': reason,
            'history': self.workflow.history
        })))

    def on_request(self, msg):
        try:
            self.workflow.submit(json.loads(msg.data), self.now())
            self.retries = 0
            self.publish('Confirm interpreted request')
        except (ValueError, TypeError, KeyError) as exc:
            self.publish(str(exc))

    def on_submit(self, request, response):
        accepted, message, is_new = self.intake.submit(request.request_id, request.request_json, self.now())
        response.accepted, response.message = accepted, message
        if is_new:
            self.retries = 0
            self.publish('Confirm interpreted request')
        return response

    def on_operator_event(self, msg):
        # Deliberate operator events only. Navigation and verification events are internal.
        if msg.data not in ('confirm', 'loaded', 'picked_up', 'cancel', 'status'):
            return
        if msg.data == 'status':
            self.publish()
            return
        try:
            self.workflow.event(msg.data, self.now())
            self.publish()
            if self.workflow.state == 'NAVIGATING':
                self.send_goal(self.room().pose)
            elif self.workflow.state == 'RETURNING':
                self.send_goal(self.workflow.registry.base)
        except ValueError as exc:
            self.publish(str(exc))

    def room(self):
        return self.workflow.registry.rooms[self.workflow.request['room']]

    def send_goal(self, coordinates):
        if not self.client.server_is_ready():
            self.navigation_failed('Nav2 action server unavailable')
            return
        x, y, yaw = coordinates
        request = NavigateToPose.Goal()
        request.pose.header.frame_id = 'map'
        request.pose.header.stamp = self.get_clock().now().to_msg()
        request.pose.pose.position.x = float(x)
        request.pose.pose.position.y = float(y)
        request.pose.pose.orientation.z = math.sin(yaw / 2)
        request.pose.pose.orientation.w = math.cos(yaw / 2)
        token = self.goal_watch.start(time.monotonic())
        self.goal_handle = None
        try:
            self.client.send_goal_async(request).add_done_callback(
                lambda future: self.goal_response(token, future))
        except Exception as exc:
            # No reliable outcome from dispatch; do not start another trip.
            self.abandon_goal(token, f'Goal dispatch result unknown: {exc}')

    def goal_response(self, token, future):
        try:
            handle = future.result()
        except Exception as exc:
            if self.goal_watch.accepts(token):
                self.abandon_goal(token, f'Goal response unknown: {exc}')
            return
        if not self.goal_watch.accepts(token):
            # A goal accepted after timeout is not evidence of arrival.
            # Best-effort cancel it; never dispatch a replacement automatically.
            if handle.accepted:
                self.cancel_goal(handle)
            return
        if self.goal_watch.expired(time.monotonic()) == token:
            if handle.accepted:
                self.goal_handle = handle
            self.abandon_goal(token, 'Navigation action response after deadline')
            return
        if not handle.accepted:
            self.goal_watch.close(token)
            self.navigation_failed('Goal rejected')
            return
        self.goal_handle = handle
        try:
            handle.get_result_async().add_done_callback(
                lambda result: self.goal_result(token, result))
        except Exception as exc:
            self.abandon_goal(token, str(exc))

    def goal_result(self, token, future):
        if not self.goal_watch.accepts(token):
            return
        if self.goal_watch.expired(time.monotonic()) == token:
            self.abandon_goal(token, 'Navigation action result after deadline')
            return
        try:
            status = future.result().status
        except Exception as exc:
            self.abandon_goal(token, f'Goal outcome unknown: {exc}')
            return
        if status not in (GoalStatus.STATUS_SUCCEEDED, GoalStatus.STATUS_ABORTED,
                           GoalStatus.STATUS_CANCELED):
            self.abandon_goal(token, 'Action reported a nonterminal/unknown status')
            return
        self.goal_watch.close(token)
        self.goal_handle = None
        if status != GoalStatus.STATUS_SUCCEEDED:
            self.navigation_failed('Navigation not successful')
            return
        if self.workflow.state == 'RETURNING':
            self.workflow.event('returned', self.now())
        elif self.workflow.state == 'NAVIGATING':
            self.verification_started = self.now()
            self.workflow.event('arrived', self.verification_started)
            self.verifier = RoomVerifier(
                self.room().tag_id, self.get_parameter('required_frames').value,
                self.get_parameter('maximum_distance_m').value)
            self.wait_until = self.now() + self.get_parameter('verification_timeout_s').value
        self.publish()

    def cancel_goal(self, handle):
        try:
            handle.cancel_goal_async()
        except Exception as exc:
            self.get_logger().error(f'Best-effort cancellation request failed: {exc}')

    def abandon_goal(self, token, reason):
        if not self.goal_watch.close(token):
            return
        if self.goal_handle is not None:
            self.cancel_goal(self.goal_handle)
        self.goal_handle = None
        self.wait_until = None
        self.workflow.event('navigation_timeout', self.now())
        self.publish(f'{reason}; cancellation requested if possible; operator intervention required')

    def check_navigation_timeout(self):
        token = self.goal_watch.expired(time.monotonic())
        if token is not None:
            self.abandon_goal(token, 'Navigation action timed out')

    def navigation_failed(self, reason):
        if self.workflow.state == 'RETURNING':
            self.workflow.event('return_failed', self.now())
            self.publish(reason)
        elif self.workflow.state == 'NAVIGATING':
            self.workflow.event('failed', self.now())
            self.publish(reason)
            self.send_goal(self.workflow.registry.base)

    def on_tags(self, msg):
        if self.workflow.state != 'VERIFYING_ROOM':
            return
        try:
            data = json.loads(msg.data)
            if float(data['frame_s']) < self.verification_started:
                return
            if not self.verifier.observe(data['detections'], float(data['frame_s']), self.now()):
                return
        except (ValueError, TypeError, KeyError, AttributeError):
            return
        self.workflow.event('verified', self.now())
        self.wait_until = self.now() + self.get_parameter('pickup_timeout_s').value
        self.publish('Simulation only: correct room confirmed; await manual pickup confirmation')

    def check_timeout(self):
        if self.wait_until is None or self.now() < self.wait_until:
            return
        self.wait_until = None
        state = self.workflow.state
        if state == 'VERIFYING_ROOM' and self.retries < self.get_parameter('maximum_retries').value:
            self.retries += 1
            self.workflow.transition('NAVIGATING', self.now())
            self.publish('Verification timeout; retry approach, no handoff')
            self.send_goal(self.room().pose)
        elif state in ('VERIFYING_ROOM', 'AWAITING_PICKUP'):
            self.workflow.event('failed', self.now())
            self.publish('Verification/pickup timed out; staff assistance required')
            self.send_goal(self.workflow.registry.base)


def main(args=None):
    rclpy.init(args=args)
    node = TaskNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()
