"""Pure, testable Phase 2 workflow. Does not command actuators or authorize real handoff."""
import json
import math
from dataclasses import dataclass
from pathlib import Path


def finite_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def pose(v):
    if not isinstance(v, list) or len(v) != 3 or not all(finite_number(x) for x in v):
        raise ValueError("A surveyed [x, y, yaw] pose is required")
    return tuple(v)


@dataclass(frozen=True)
class Room:
    name: str
    floor: int
    tag_id: int
    tag_size_m: float
    pose: tuple


class Registry:
    def __init__(self, data):
        self.floor = data['floor']
        self.items = set(data['items'])
        self.rooms = {}
        ids = set()
        for entry in data['rooms']:
            if not entry.get('active'):
                continue
            name, floor, tag, size = (entry['name'], entry['floor'], entry['tag_id'], entry['tag_size_m'])
            if (not isinstance(name, str) or not name or name in self.rooms or
                    type(floor) is not int or type(tag) is not int or not 0 <= tag < 587 or tag in ids or
                    not finite_number(size) or size <= 0):
                raise ValueError("Invalid or duplicate active registry entry")
            self.rooms[name] = Room(name, floor, tag, size, pose(entry['pose']))
            ids.add(tag)
        self.base = pose(data['service_desk_pose']) if data.get('service_desk_pose') is not None else None

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text()))

    def validate(self, fields):
        if not isinstance(fields, dict) or set(fields) != {'intent', 'room', 'item', 'quantity'}:
            raise ValueError("Supply exactly intent, room, item and quantity")
        if fields['intent'] != 'deliver':
            raise ValueError("Use explicit cancel/status events, not model motion commands")
        if not isinstance(fields['room'], str) or fields['room'] not in self.rooms:
            raise ValueError("Unknown, inactive or ambiguous room")
        if not isinstance(fields['item'], str) or fields['item'] not in self.items:
            raise ValueError("Item is not permitted")
        if type(fields['quantity']) is not int or not 1 <= fields['quantity'] <= 5:
            raise ValueError("Quantity must be 1–5")
        if self.rooms[fields['room']].floor != self.floor:
            raise ValueError("Multi-floor/elevator workflow is not implemented")
        if self.base is None:
            raise ValueError("Configure a surveyed service desk pose first")
        return dict(fields)


class DeliveryWorkflow:
    def __init__(self, registry):
        self.registry = registry
        self.state = 'IDLE'
        self.request = None
        self.history = []
        self.outcome = None

    def transition(self, new, timestamp):
        self.state = new
        self.history.append({'state': new, 'timestamp_s': timestamp})

    def submit(self, fields, now):
        if self.state != 'IDLE':
            raise ValueError("A request is already active")
        self.request = self.registry.validate(fields)
        self.history = []
        self.outcome = None
        self.transition('AWAITING_CONFIRMATION', now)

    def event(self, event, now):
        expected = {
            ('AWAITING_CONFIRMATION', 'confirm'): 'AWAITING_LOADING',
            ('AWAITING_LOADING', 'loaded'): 'NAVIGATING',
            ('NAVIGATING', 'arrived'): 'VERIFYING_ROOM',
            ('VERIFYING_ROOM', 'verified'): 'AWAITING_PICKUP',
            ('AWAITING_PICKUP', 'picked_up'): 'RETURNING',
            ('RETURNING', 'returned'): 'IDLE',
        }
        if event == 'cancel' and self.state in ('AWAITING_CONFIRMATION', 'AWAITING_LOADING'):
            self.outcome = 'CANCELLED'
            self.transition('IDLE', now)
            return
        if event == 'picked_up' and self.state == 'AWAITING_PICKUP':
            self.outcome = 'DELIVERED'
        if event == 'failed' and self.state in ('NAVIGATING', 'VERIFYING_ROOM', 'AWAITING_PICKUP'):
            self.outcome = 'ESCALATED_TO_STAFF'
            self.transition('RETURNING', now)
            return
        if event == 'navigation_timeout' and self.state in ('NAVIGATING', 'RETURNING'):
            # No new drive while the earlier action may still be running.
            self.outcome = 'NAVIGATION_TIMEOUT_STAFF_REQUIRED'
            self.transition('STAFF_REQUIRED', now)
            return
        if event == 'return_failed' and self.state == 'RETURNING':
            self.outcome = 'RETURN_FAILED_STAFF_REQUIRED'
            self.transition('STAFF_REQUIRED', now)
            return
        if (self.state, event) not in expected:
            raise ValueError(f"Event {event!r} invalid in {self.state}")
        self.transition(expected[self.state, event], now)
