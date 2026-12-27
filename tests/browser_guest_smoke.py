"""Optional real-browser smoke test; needs Playwright + Chromium. Uses synthetic state only."""
import json
import threading
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from test_voice_interface import registry, ORDER
from hotel_robot_delivery.workflow import DeliveryWorkflow
from hotel_robot_delivery.intake import RequestIntake
from vapi_llm_interface.guest_app import make_app
from playwright.sync_api import sync_playwright
def main():
    r=registry()
    flow=DeliveryWorkflow(r)
    intake=RequestIntake(flow)
    token='browser-test-local-token-12345678'
    def submit(key,fields):
        accepted,msg,_=intake.submit(key,json.dumps(fields),1)
        return accepted,msg
    with make_app(0,token,r,lambda t,reg:{'intent':'deliver',**ORDER},submit,True,ROOT/'vapi_llm_interface/web') as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={'width':1000,'height':900})
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(f'http://127.0.0.1:{server.server_port}')
                page.locator('#token').fill(token)
                page.get_by_role('button',name='Connect').click()
                page.locator('#room').select_option('Room 101')
                page.locator('#item').select_option('towel')
                page.locator('#qty').fill('2')
                page.locator('#prepare').click()
                page.locator('#preview').wait_for(state='visible')
                assert page.locator('#pr-qty').inner_text()=='2'
                assert flow.state=='IDLE'
                page.locator('#confirm').click()
                page.wait_for_function("document.querySelector('#status').innerText.includes('staff confirmation')")
                assert flow.state=='AWAITING_CONFIRMATION'
                assert not errors,errors
                # Also ensure the responsive mobile layout fits the viewport.
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                browser.close()
            print('Browser smoke: login, order selection, preview, confirmed intake, mobile layout passed.')
        finally:
            server.shutdown()
            thread.join(timeout=2)
if __name__=='__main__':
    main()
