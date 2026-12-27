"""Launch the actual browser frontend with a synthetic registry, no ROS or robot.
This is strictly preview-only; typed LLM interpretation requires local Ollama.
"""
import argparse
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'hotel_robot_delivery'), str(ROOT / 'vapi_llm_interface')]
from hotel_robot_delivery.workflow import Registry
from hotel_robot_delivery.local_intent import interpret
from vapi_llm_interface.guest_app import make_app

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8081)
    args = parser.parse_args()
    registry = Registry({
        'floor': 1,
        'items': ['towel', 'water', 'toiletries', 'packed food', 'parcel'],
        'rooms': [
            {'active': True, 'name': 'Demo Room 101', 'floor': 1, 'tag_id': 1, 'tag_size_m': .1, 'pose': [0,0,0]},
            {'active': True, 'name': 'Demo Room 102', 'floor': 1, 'tag_id': 2, 'tag_size_m': .1, 'pose': [0,0,0]},
        ],
        'service_desk_pose': [0,0,0],
    })
    token = secrets.token_urlsafe(32)
    def no_submit(*args):
        raise RuntimeError('Preview mode cannot submit')
    with make_app(args.port, token, registry, interpret, no_submit, False, ROOT / 'vapi_llm_interface/web') as server:
        print(f'Preview only: http://127.0.0.1:{server.server_port}/\nTemporary access token: {token}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=='__main__':
    main()
