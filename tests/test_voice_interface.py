import json
import os
from pathlib import Path
import sys
import threading
import unittest
import urllib.request
import urllib.error
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'hotel_robot_delivery'), str(ROOT/'vapi_llm_interface')]
from hotel_robot_delivery.workflow import Registry, DeliveryWorkflow
from hotel_robot_delivery.intake import RequestIntake
from hotel_robot_delivery.local_intent import interpretation_schema, interpret
from vapi_llm_interface.voice_tools import VoiceTools
from vapi_llm_interface.webhook import make_server
from vapi_llm_interface.guest_app import make_app

def registry():
    return Registry({'floor': 1, 'items': ['towel', 'water'],
                     'rooms':[{'active':True,'name':'Room 101','floor':1,'tag_id':1,'tag_size_m':.09,'pose':[1,1,0]},
                              {'active':True,'name':'Room 201','floor':2,'tag_id':2,'tag_size_m':.09,'pose':[1,2,0]}],
                     'service_desk_pose':[0,0,0]})
def envelope(tid, name, args, call='test-call'):
    return {'message':{'type':'tool-calls','call':{'id':call},'toolCallList':[
        {'id':tid,'function':{'name':name,'arguments':args}}]}}
def outcome(res):
    return json.loads(res['results'][0]['result'])
ORDER={'room':'Room 101','item':'towel','quantity':2}

class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.r=registry()
        self.workflow=DeliveryWorkflow(self.r)
        self.intake=RequestIntake(self.workflow)
        self.now=100
        self.submissions=0
        def submit(key, fields):
            self.submissions += 1
            accepted, msg, _ = self.intake.submit(key,json.dumps(fields),self.now)
            return accepted,msg
        self.tools=VoiceTools(self.r, lambda text, r: {'intent':'deliver', **ORDER}, submit,
                              allow_submission=True, clock=lambda:self.now)
    def prepare(self, tid='prep', name='prepare_delivery', args=ORDER):
        return outcome(self.tools.handle(envelope(tid,name,args)))
    def test_confirmation_and_retry_are_gated(self):
        preview=self.prepare()
        self.assertEqual(self.workflow.state,'IDLE')
        token=preview['preview_token']
        missing=self.tools.handle(envelope('wrong','submit_delivery',{'preview_token':token,'confirmed':False}))
        self.assertIn('error',missing['results'][0])
        payload=envelope('submit','submit_delivery',{'preview_token':token,'confirmed':True})
        self.assertEqual(outcome(self.tools.handle(payload))['state'],'AWAITING_STAFF')
        self.assertEqual(self.workflow.state,'AWAITING_CONFIRMATION')
        self.assertEqual(outcome(self.tools.handle(payload))['state'],'AWAITING_STAFF')
        self.assertEqual(self.submissions,1)
        self.assertIn('error',self.tools.handle(envelope('again','submit_delivery',{'preview_token':token,'confirmed':True}))['results'][0])
    def test_preview_call_binding_and_expiry(self):
        token=self.prepare()['preview_token']
        for call, tid in [('other-call','cross'),('test-call','expired')]:
            if tid=='expired':
                self.now+=301
            result=self.tools.handle(envelope(tid,'submit_delivery',{'preview_token':token,'confirmed':True},call))
            self.assertIn('error',result['results'][0])
        self.assertEqual(self.submissions,0)
    def test_preview_only_and_bad_orders(self):
        self.tools.allow_submission=False
        token=self.prepare()['preview_token']
        result=outcome(self.tools.handle(envelope('s','submit_delivery',{'preview_token':token,'confirmed':True})))
        self.assertEqual(result['state'],'PREVIEW_ONLY')
        self.assertEqual(self.submissions,0)
        for i, fields in enumerate([dict(ORDER,room='Room 201'),dict(ORDER,quantity=True),dict(ORDER,quantity=7),dict(ORDER,item='unknown'),dict(ORDER,pose=[0,0,0])]):
            result=self.tools.handle(envelope(str(i),'prepare_delivery',fields))
            self.assertIn('error',result['results'][0])
    def test_llm_interpretation_tool(self):
        result=self.prepare(name='interpret_delivery',args={'transcript':'Bring 2 towels to room 101'})
        self.assertEqual(result['order'],{'intent':'deliver',**ORDER})
        self.assertEqual(self.workflow.state,'IDLE')
    def test_service_intake_replay(self):
        raw=json.dumps({'intent':'deliver',**ORDER})
        self.assertEqual(self.intake.submit('k',raw,0)[::2],(True,True))
        self.assertEqual(self.intake.submit('k',raw,1)[::2],(True,False))
        self.assertFalse(self.intake.submit('k',json.dumps({'intent':'deliver',**dict(ORDER,quantity=1)}),2)[0])
    def test_local_schema_and_mock_ollama(self):
        self.assertNotIn('Room 201',interpretation_schema(self.r)['properties']['room']['enum'])
        from io import BytesIO
        reply=BytesIO(json.dumps({'response':json.dumps({'intent':'deliver',**ORDER})}).encode())
        with patch('hotel_robot_delivery.local_intent.urllib.request.urlopen',return_value=reply) as mock:
            self.assertEqual(interpret('two towels room 101',self.r),{'intent':'deliver',**ORDER})
            body=json.loads(mock.call_args[0][0].data)
            self.assertEqual(body['model'],'tinyllama')
            self.assertIsInstance(body['format'],dict)
        with self.assertRaises(ValueError):
            interpret('text',self.r,url='https://evil.invalid/api/generate')
    def test_http_real_loopback(self):
        secret='unit-test-very-long-secret-token'
        with make_server(0,secret,self.tools) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                url=f'http://127.0.0.1:{server.server_port}/vapi_webhook'
                data=json.dumps(envelope('p','prepare_delivery',ORDER)).encode()
                def send(token):
                    request=urllib.request.Request(url,data=data,headers={'Content-Type':'application/json','X-Vapi-Secret':token})
                    return urllib.request.urlopen(request,timeout=2)
                with self.assertRaises(urllib.error.HTTPError) as err:
                    send('bad')
                self.assertEqual(err.exception.code,401)
                with send(secret) as result:
                    self.assertEqual(outcome(json.load(result))['order']['item'],'towel')
            finally:
                server.shutdown()
                thread.join(timeout=2)
    def test_revised_preview_invalidates_previous_token(self):
        first=self.prepare()['preview_token']
        second=self.prepare(tid='revise',args=dict(ORDER,quantity=3))['preview_token']
        self.assertNotEqual(first,second)
        result=self.tools.handle(envelope('old','submit_delivery',{'preview_token':first,'confirmed':True}))
        self.assertIn('error',result['results'][0])
    def test_guest_app_http_flow(self):
        secret='guest-test-very-long-access-token'
        with make_app(0,secret,self.r,lambda x,r:{'intent':'deliver',**ORDER},self.tools.submit,True,ROOT/'vapi_llm_interface/web') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def post(path,body,auth=secret):
                req=urllib.request.Request(base+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-App-Token':auth})
                with urllib.request.urlopen(req,timeout=2) as response:
                    return json.load(response)
            try:
                with urllib.request.urlopen(base) as response:
                    self.assertIn(b'HotelBot',response.read())
                with self.assertRaises(urllib.error.HTTPError) as err:
                    post('/api/options',{},'wrong')
                self.assertEqual(err.exception.code,401)
                opts=post('/api/options',{})
                self.assertEqual(opts['rooms'],['Room 101'])
                self.assertFalse(opts['voice_enabled'])
                preview=post('/api/tool',{'session':'local','id':'p','name':'prepare_delivery','args':ORDER})
                self.assertEqual(self.workflow.state,'IDLE')
                result=post('/api/tool',{'session':'local','id':'s','name':'submit_delivery',
                            'args':{'confirmed':True,'preview_token':preview['preview_token']}})
                self.assertEqual(result['state'],'AWAITING_STAFF')
                self.assertEqual(self.workflow.state,'AWAITING_CONFIRMATION')
            finally:
                server.shutdown()
                thread.join(timeout=2)
    def test_no_direct_motion_or_physical_submission(self):
        bridge=(ROOT/'vapi_llm_interface/vapi_llm_interface/vapi_ros_bridge_node.py').read_text()
        self.assertNotIn('NavigateToPose',bridge)
        self.assertNotIn('/cmd_vel',bridge)
        physical=(ROOT/'hotel_robot_navigation/launch/robot_system.launch.py').read_text()
        self.assertIn("'allow_submission': False",physical)
        self.assertIn("'enable_voice': 'false'",physical)
    def test_vapi_config_matches_handler(self):
        data=json.loads((ROOT/'vapi_llm_interface/config/vapi_tools.example.json').read_text())
        self.assertEqual({d['function']['name'] for d in data},{'prepare_delivery','interpret_delivery','submit_delivery'})
        self.assertTrue(all(x['server']['credentialId']=='YOUR-VAPI-CREDENTIAL-ID' for x in data))

if __name__=='__main__':
    unittest.main()
