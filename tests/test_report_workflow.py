import json
import sys
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'hotel_robot_delivery'), str(ROOT / 'hotel_robot_perception')]
from hotel_robot_delivery.workflow import Registry, DeliveryWorkflow
from hotel_robot_perception.room_verification import RoomVerifier


def active_registry():
    return Registry({
        'floor': 1, 'items': ['towel'],
        'rooms': [
            {'name': 'Room 101', 'floor': 1, 'tag_id': 11, 'tag_size_m': 0.09, 'pose': [1, 1, 0], 'active': True},
            {'name': 'Room 201', 'floor': 2, 'tag_id': 21, 'tag_size_m': 0.09, 'pose': [1, 1, 0], 'active': True}
        ],
        'service_desk_pose': [0, 0, 0],
    })


def request(**changes):
    return dict({'intent': 'deliver', 'room': 'Room 101', 'item': 'towel', 'quantity': 2}, **changes)


class WorkflowTests(unittest.TestCase):
    def test_template_refuses_uncommissioned_room(self):
        r = Registry.load(ROOT / 'hotel_robot_navigation/config/room_registry.example.json')
        self.assertEqual(r.rooms, {})
        with self.assertRaises(ValueError):
            r.validate(request())

    def test_validation_rejects_bad_inputs(self):
        r = active_registry()
        self.assertEqual(r.validate(request()), request())
        for bad in [request(room='Room 999'), request(room='Room 201'), request(item='unknown'),
                    request(quantity=0), request(quantity=6), request(quantity=True),
                    request(intent='cancel'), request(quantity=None), request(extra='no')]:
            with self.assertRaises(ValueError):
                r.validate(bad)

    def test_confirmation_and_handoff_gate(self):
        w = DeliveryWorkflow(active_registry())
        w.submit(request(), 0)
        with self.assertRaises(ValueError):
            w.event('loaded', 1)
        w.event('confirm', 1)
        w.event('loaded', 2)
        w.event('arrived', 3)
        with self.assertRaises(ValueError):
            w.event('picked_up', 4)
        w.event('verified', 5)
        w.event('picked_up', 6)
        w.event('returned', 7)
        self.assertEqual((w.state, w.outcome), ('IDLE', 'DELIVERED'))

    def test_failure_escalates_and_never_marks_delivery(self):
        w = DeliveryWorkflow(active_registry())
        w.submit(request(), 0)
        for event, stamp in [('confirm', 1), ('loaded', 2), ('arrived', 3), ('failed', 4)]:
            w.event(event, stamp)
        self.assertEqual((w.state, w.outcome), ('RETURNING', 'ESCALATED_TO_STAFF'))
        w.event('return_failed', 5)
        self.assertEqual(w.state, 'STAFF_REQUIRED')

    def test_verification_requires_consecutive_fresh_frames(self):
        v = RoomVerifier(11, 3, 0.8)
        good = [{'id': 11, 'distance_m': 0.5}]
        self.assertFalse(v.observe(good, 1, 1))
        self.assertFalse(v.observe(good, 1, 1))  # duplicate
        self.assertFalse(v.observe(good, 1.1, 1.1))
        self.assertTrue(v.observe(good, 1.2, 1.2))
        self.assertFalse(v.observe(good, 1.3, 3))  # stale

    def test_verification_rejects_bad_observations(self):
        v = RoomVerifier(11, 1, 0.8)
        for i, bad in enumerate([[], [{'id': 21, 'distance_m': .5}],
                                 [{'id': 11, 'distance_m': None}],
                                 [{'id': 11, 'distance_m': 1.0}],
                                 [{'id': 11, 'distance_m': float('nan')}],
                                 [{'id': 11, 'distance_m': .3}, {'id': 21, 'distance_m': .3}]], start=1):
            self.assertFalse(v.observe(bad, i, i))

    def test_model_uses_two_drive_pairs_and_door_camera(self):
        xml = ET.parse(ROOT / 'hotel_robot_description/urdf/hotel_robot.urdf.xacro')
        plugin = xml.find(".//plugin[@name='diff_drive_controller']")
        self.assertEqual(plugin.findtext('num_wheel_pairs'), '2')
        self.assertEqual(len(plugin.findall('left_joint')), 2)
        self.assertEqual(len(plugin.findall('right_joint')), 2)
        self.assertIsNotNone(xml.find(".//link[@name='front_camera_optical_frame']"))
        self.assertIsNone(xml.find(".//link[@name='ultrasonic_fc_link']"))

if __name__ == '__main__':
    unittest.main()
