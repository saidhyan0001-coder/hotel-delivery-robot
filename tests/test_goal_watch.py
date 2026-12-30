import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'hotel_robot_delivery'))
from hotel_robot_delivery.goal_watch import GoalWatch
from hotel_robot_delivery.workflow import DeliveryWorkflow
from test_report_workflow import active_registry, request


class GoalWatchTests(unittest.TestCase):
    def test_single_flight_and_stale_results(self):
        watch = GoalWatch(5.0)
        first = watch.start(0)
        with self.assertRaises(RuntimeError):
            watch.start(1)
        self.assertTrue(watch.accepts(first))
        self.assertIsNone(watch.expired(4.99))
        self.assertEqual(watch.expired(5), first)
        self.assertTrue(watch.close(first))
        second = watch.start(6)
        self.assertNotEqual(first, second)
        self.assertFalse(watch.accepts(first))
        self.assertFalse(watch.close(first))
        self.assertTrue(watch.accepts(second))

    def test_deadline_is_opt_in(self):
        watch = GoalWatch(None)
        token = watch.start(0)
        self.assertIsNone(watch.expired(10_000))
        self.assertTrue(watch.accepts(token))

    def test_timeout_does_not_mark_delivery_or_return(self):
        for return_leg in (False, True):
            workflow = DeliveryWorkflow(active_registry())
            workflow.submit(request(), 0)
            workflow.event('confirm', 1)
            workflow.event('loaded', 2)
            if return_leg:
                workflow.event('failed', 3)
            workflow.event('navigation_timeout', 10)
            self.assertEqual(workflow.state, 'STAFF_REQUIRED')
            self.assertEqual(workflow.outcome, 'NAVIGATION_TIMEOUT_STAFF_REQUIRED')
            for late_event in ('arrived', 'verified', 'picked_up', 'returned'):
                with self.assertRaises(ValueError):
                    workflow.event(late_event, 11)
