"""Vapi tool protocol and preview/confirmation logic independent of HTTP and ROS."""
from collections import OrderedDict
import hashlib
import json
import secrets
import time

class VoiceTools:
    def __init__(self, registry, interpret, submit, allow_submission=False, clock=time.monotonic):
        self.registry, self.interpret, self.submit = registry, interpret, submit
        self.allow_submission, self.clock = allow_submission, clock
        self.previews, self.cache = OrderedDict(), OrderedDict()

    def handle(self, payload):
        message = payload.get('message') if isinstance(payload, dict) else None
        if not isinstance(message, dict) or message.get('type') != 'tool-calls':
            return {'results': []}
        calls = message.get('toolCallList')
        call = message.get('call')
        call_id = call.get('id') if isinstance(call, dict) else None
        if not isinstance(calls, list) or not 1 <= len(calls) <= 8:
            raise ValueError('Expected one to eight tool calls')
        results = []
        for tool in calls:
            if not isinstance(tool, dict) or not isinstance(tool.get('id'), str) or not 1 <= len(tool['id']) <= 128:
                raise ValueError('Missing valid tool call ID')
            tid = tool['id']
            if not isinstance(call_id, str) or not 1 <= len(call_id) <= 128:
                results.append({'toolCallId': tid, 'error': 'Missing call identity'})
                continue
            key = (call_id, tid)
            # Retried identical calls always return their original outcome.
            fingerprint = hashlib.sha256(json.dumps(tool, sort_keys=True).encode()).hexdigest()
            if key in self.cache:
                old, result = self.cache[key]
                results.append(result if old == fingerprint else {'toolCallId': tid, 'error': 'Conflicting tool retry'})
                continue
            try:
                fn = tool['function']
                args = fn['arguments']
                if isinstance(args, str):
                    args = json.loads(args)
                if not isinstance(args, dict):
                    raise ValueError('Invalid tool arguments')
                result = {'toolCallId': tid, 'result': json.dumps(self.execute(call_id, tid, fn['name'], args),
                                                                 separators=(',', ':'))}
            except (KeyError, TypeError, ValueError, OSError):
                result = {'toolCallId': tid, 'error': 'Unable to process request. Ask guest for clarification or contact staff.'}
            self.cache[key] = (fingerprint, result)
            if len(self.cache) > 512:
                self.cache.popitem(last=False)
            results.append(result)
        return {'results': results}

    def execute(self, call_id, tool_id, name, args):
        now = self.clock()
        for token in list(self.previews):
            if self.previews[token][2] <= now:
                del self.previews[token]
        if name in ('prepare_delivery', 'interpret_delivery'):
            if name == 'prepare_delivery':
                if set(args) != {'room', 'item', 'quantity'}:
                    raise ValueError('Expected room, item, quantity')
                fields = self.registry.validate({'intent': 'deliver', **args})
            else:
                if set(args) != {'transcript'}:
                    raise ValueError('Expected transcript')
                fields = self.registry.validate(self.interpret(args['transcript'], self.registry))
            for previous in list(self.previews):
                if self.previews[previous][0] == call_id:
                    del self.previews[previous]
            token = secrets.token_urlsafe(24)
            self.previews[token] = (call_id, fields, now + 300)
            if len(self.previews) > 256:
                self.previews.popitem(last=False)
            return {'state': 'PREVIEW_ONLY', 'order': fields, 'preview_token': token,
                    'message': 'Read back the exact order. Ask the guest to confirm it before submitting.'}
        if name == 'submit_delivery':
            if set(args) != {'preview_token', 'confirmed'} or args['confirmed'] is not True:
                raise ValueError('Explicit confirmation required')
            token = args['preview_token']
            if not isinstance(token, str) or token not in self.previews:
                raise ValueError('Expired or missing preview')
            owner, fields, _ = self.previews[token]
            if owner != call_id:
                raise ValueError('Preview belongs to another call')
            if not self.allow_submission:
                return {'state': 'PREVIEW_ONLY', 'message': 'Hardware voice mode accepts proposals only. Contact staff.'}
            # Consume before submitting so concurrent or repeated tool calls cannot create two orders.
            del self.previews[token]
            request_id = hashlib.sha256((call_id + ':' + token).encode()).hexdigest()
            accepted, message = self.submit(request_id, fields)
            return {'state': 'ACK_UNKNOWN' if accepted is None else ('AWAITING_STAFF' if accepted else 'NOT_ACCEPTED'),
                    'message': message}
        raise ValueError('Unknown tool')
