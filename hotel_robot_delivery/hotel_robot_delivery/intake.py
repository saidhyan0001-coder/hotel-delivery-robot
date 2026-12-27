"""Idempotent, bounded service intake for acknowledged delivery proposals."""
from collections import OrderedDict
import json

class RequestIntake:
    def __init__(self, workflow, capacity=512):
        self.workflow = workflow
        self.capacity = capacity
        self.results = OrderedDict()

    def submit(self, key, raw_json, now):
        if not isinstance(key, str) or not 1 <= len(key) <= 128:
            return False, "Invalid request identifier", False
        if len(raw_json) > 2048:
            return False, "Request is too large", False
        try:
            fields = self.workflow.registry.validate(json.loads(raw_json))
        except (ValueError, TypeError, KeyError):
            return False, "Request does not match the active room and item registry", False
        if key in self.results:
            previous, accepted, message = self.results[key]
            if fields != previous:
                return False, "Request identifier already used for different order", False
            return accepted, message, False
        try:
            self.workflow.submit(fields, now)
            accepted, message = True, "Request received; staff confirmation and loading are required."
        except ValueError as exc:
            accepted, message = False, str(exc)
        self.results[key] = (fields, accepted, message)
        if len(self.results) > self.capacity:
            self.results.popitem(last=False)
        return accepted, message, accepted
