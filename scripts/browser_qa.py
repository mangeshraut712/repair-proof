"""Optional mocked-API browser checks. Requires Playwright + installed Chromium.
Not part of the offline unittest suite; does not validate Meta or Docker.
"""
import json, threading
from time import monotonic
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
ROOT=str(Path(__file__).resolve().parents[1] / 'web')
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=ROOT,**kw)
 def do_GET(self):
  self.path=self.path.replace('/static/','/')
  return super().do_GET()
 def log_message(self,*a): pass
server=HTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
packet={'id':'qa-id','fixture':{'id':'one','title':'Boundary case','category':'repairable','holdout':False},'mode':'replay','provenance':'Authored replay; no live model used.','evidence':[{'id':'L001','text':'<script>window.injected=true</script> AssertionError: 2 != 3'}],'proposal':{'diagnosis':'A boundary is excluded.','evidence_ids':['L001'],'edits':[]},'policy':{'accepted':True,'reasons':[],'diff':'--- a/src/solution.py\n+++ b/src/solution.py\n-    return n\n+    return n + 1'},'verification':{'status':'not_run','reason':'No tests have been executed.'},'metrics':{'latency_ms':1,'tokens':None,'cost':None}}
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True)
 page=browser.new_page(viewport={'width':1440,'height':1100}); errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
 def recorded_packet():
  return {**packet,'mode':'recorded','provenance':'Recorded prior Meta response — no API call','recorded_proof':{'model':'muse-spark-1.3','artifact_sha256':'a'*64,'proposal_sha256':'b'*64,'previous_verification':{'status':'verified','historical':True},'untrusted_text':'<script>window.injected=true</script>'}}
 def api(route):
  url=route.request.url
  if url.endswith('/api/fixtures'): result={'fixtures':[packet['fixture'],{'id':'unsupported','title':'No stored response','category':'repairable','holdout':False}],'live_enabled':False,'sandbox_enabled':False,'recorded_fixture_ids':['one']}
  elif url.endswith('/api/verify'): result={**recorded_packet(),'id':route.request.post_data_json['proposal_id'],'verification':{'status':'unavailable','reason':'Isolation unavailable; execution refused.'}}
  else:
   body=json.loads(route.request.post_data or '{}')
   result=packet
   if body.get('mode')=='recorded':
    result=recorded_packet()
  route.fulfill(status=200,content_type='application/json',body=json.dumps(result))
 # A failed, ambiguous or empty registry must not leave the form advertising a selection.
 for code, payload, label in [(503, {'detail':'Case list unavailable.'}, 'Cases unavailable'),
                              (200, {'fixtures':[{'id':'one','title':'First'},
                                                  {'id':'one','title':'Second'}]}, 'Cases unavailable'),
                              (200, {'fixtures':[{'id':'one','title':'  '}]}, 'Cases unavailable'),
                              (200, {'fixtures':[{'title':'Missing ID'}]}, 'Cases unavailable'),
                              (200, {'fixtures':[]}, 'No cases available')]:
  page.route('**/api/fixtures', lambda route, *, code=code, payload=payload: route.fulfill(
   status=code, content_type='application/json', body=json.dumps(payload)))
  page.goto(f'http://127.0.0.1:{server.server_port}')
  page.wait_for_function("/could not be loaded|No fixtures/.test(document.getElementById('status').textContent)")
  assert page.locator('#fixture').inner_text().strip() == label
  assert page.locator('#fixture').is_disabled() and page.locator('#preview').is_disabled()
  assert page.locator('input[value=replay]').is_disabled()
  assert page.locator('input[value=recorded]').is_disabled()
  assert page.locator('#error').is_visible() == (label == 'Cases unavailable')
  page.unroute('**/api/fixtures')
 page.route('**/api/**',api)
 page.goto(f'http://127.0.0.1:{server.server_port}');page.wait_for_selector('#preview:not([disabled])')
 assert page.locator('input[value=live]').is_disabled()
 assert page.locator('input[value=recorded]').is_checked()
 assert 'Recorded prior Meta response' in page.locator('#recorded-note').inner_text()
 def wait_for_route(routes, expected, button, key):
  # A request event can arrive before the mock callback appends its handle.
  deadline = monotonic() + 5
  while len(routes) == expected and monotonic() < deadline:
   page.wait_for_timeout(10)
  assert len(routes) == expected + 1, (button, key)
  return routes[expected]
 # Releasing a press made while busy must not start another attempt.
 def check_held_press(button, routes):
  for key in ('Space', 'Enter', 'pointer'):
   expected = len(routes)
   with page.expect_request('**/api/' + button):
    page.locator('#' + button).press('Enter')
   route = wait_for_route(routes, expected, button, key)
   if key == 'pointer':
    page.locator('#' + button).scroll_into_view_if_needed()
    box = page.locator('#' + button).bounding_box()
    page.mouse.move(box['x'] + box['width']/2, box['y'] + box['height']/2)
    page.mouse.down()
   else:
    page.keyboard.down(key)
   api(route)
   page.wait_for_function("document.querySelector('.review').getAttribute('aria-busy') === 'false'")
   if key == 'pointer':
    page.mouse.up()
   else:
    if key == 'Enter': page.keyboard.down(key)  # auto-repeat
    page.keyboard.up(key)
   assert page.locator('#' + button).get_attribute('aria-disabled') is None, key
 # Hold the recorded preview so duplicate keyboard activations can be observed.
 pending_previews = []
 page.route('**/api/preview', lambda route: pending_previews.append(route))
 page.locator('#preview').focus()
 with page.expect_request('**/api/preview'):
  page.keyboard.press('Enter')
 assert page.evaluate('document.activeElement.id') == 'preview'
 assert page.locator('#preview').get_attribute('aria-disabled') == 'true'
 page.keyboard.press('Space')
 page.keyboard.press('Enter')
 api(wait_for_route(pending_previews, 0, 'preview', 'initial'))
 page.wait_for_selector('#results:not([hidden])')
 assert page.evaluate('document.activeElement.id') == 'preview'
 page.wait_for_function("document.getElementById('source-badge').textContent === 'RECORDED META PROOF'")
 check_held_press('preview', pending_previews)
 assert len(pending_previews) == 4
 page.unroute('**/api/preview')
 assert 'no API call' in page.locator('#provenance-title').inner_text()
 assert page.locator('#verification-badge').inner_text()=='NOT RUN'
 assert page.locator('#rail-source-state').inner_text()=='RECORDED'
 assert page.locator('#rail-execution-state').inner_text()=='NOT RUN'
 assert 'Historical Docker result' in page.locator('#rail-execution-detail').inner_text()
 assert 'muse-spark-1.3' in page.locator('#recorded-summary').inner_text()
 page.locator('#recorded-details summary').click()
 assert '<script>' in page.locator('#recorded-record').inner_text()
 assert page.evaluate('window.injected') is None
 # An incomplete retry must not mix a new case title with the previous evidence and downloads.
 for change in (
  {'proposal':None}, {'policy':None}, {'evidence':[None]}, {'recorded_proof':None},
  {'verification':{'status':'verified','before':{'exit_code':1},'after':{'exit_code':0}}},
 ):
  partial={**recorded_packet(),'id':'partial','fixture':{**packet['fixture'],'title':'Partial result'},**change}
  page.route('**/api/preview',lambda route: route.fulfill(json=partial),times=1)
  page.click('#preview')
  page.wait_for_function("document.querySelector('.review').getAttribute('aria-busy') === 'false'")
  assert page.locator('#error').is_visible()
  assert page.locator('#case-title').inner_text()=='Boundary case'
  assert page.locator('#download-json').get_attribute('href')=='/api/packet/qa-id?format=json'
 page.check('input[value=replay]');page.click('#preview')
 page.wait_for_function("document.getElementById('source-badge').textContent === 'AUTHORED REPLAY'")
 assert page.locator('#rail-source-state').inner_text()=='AUTHORED REPLAY'
 assert page.evaluate('window.injected') is None
 assert '<script>' in page.locator('#evidence').inner_text()
 # A capped evidence panel must be reachable before the diff even in
 # browsers that skip scroll containers without an explicit tab stop.
 evidence = page.get_by_role('region', name='Sanitized evidence')
 assert evidence.get_attribute('tabindex') == '0'
 evidence.focus()
 assert evidence.evaluate('(panel) => panel === document.activeElement')

 assert page.locator('#verify').is_disabled()
 assert 'Preview only' in page.locator('#verification-reason').inner_text()
 # A new preview should not inherit a previous packet's scroll offsets.
 def review_offsets():
  return page.evaluate("['evidence','diff'].map(id => {const e=document.getElementById(id); return [e.scrollTop,e.scrollLeft]})")
 for packet_id in ('long-first', 'long-second'):
  long_packet = {**packet, 'id':packet_id,
   'evidence':[{'id':f'L{i:03}', 'text':f'{packet_id} row {i}'} for i in range(1, 31)],
   'policy':{**packet['policy'], 'diff':(packet_id + 'x'*200 + '\n')*60}}
  page.route('**/api/preview', lambda route, *, data=long_packet: route.fulfill(json=data), times=1)
  page.click('#preview')
  page.wait_for_function("id => document.getElementById('download-json').href.includes(id)", arg=packet_id)
  if packet_id == 'long-first':
   page.evaluate("['evidence','diff'].forEach(id => document.getElementById(id).scrollTo(5000,5000))")
   evidence_offset, diff_offset = review_offsets()
   assert evidence_offset[0] > 0 and min(diff_offset) > 0
  else:
   assert review_offsets() == [[0, 0], [0, 0]]
 page.check('input[value=recorded]')
 page.select_option('#fixture','unsupported')
 assert page.locator('#preview').is_disabled()
 assert 'No recorded Meta proof' in page.locator('#recorded-note').inner_text()
 page.check('input[value=replay]'); assert page.locator('#results').is_hidden(); assert 'Selection changed' in page.locator('#status').inner_text()
 assert not page.locator('#preview').is_disabled()
 assert 'No recorded Meta proof' in page.locator('#recorded-note').inner_text()
 page.select_option('#fixture','one')
 assert 'Recorded prior Meta response' in page.locator('#recorded-note').inner_text()
 # Explicit opt-in capability is distinct from runtime readiness. Reload enabled.
 def enabled_registry(route):
  route.fulfill(status=200,content_type='application/json',body=json.dumps({'fixtures':[packet['fixture'],{'id':'unsupported','title':'No stored response','category':'repairable','holdout':False}],'live_enabled':False,'sandbox_enabled':True,'recorded_fixture_ids':['one']}))
 page.route('**/api/fixtures',enabled_registry)
 page.reload();page.wait_for_selector('#preview:not([disabled])');page.click('#preview');page.wait_for_selector('#verify:not([disabled])')
 # Keep keyboard users on Verify without sending a second request.
 pending_verifications = []
 page.route('**/api/verify', lambda route: pending_verifications.append(route))
 page.locator('#verify').focus()
 with page.expect_request('**/api/verify'):
  page.keyboard.press('Enter')
 page.wait_for_function("document.getElementById('verification-badge').textContent === 'PENDING'")
 assert page.locator('#verify').get_attribute('aria-disabled') == 'true'
 assert page.evaluate('document.activeElement.id') == 'verify'
 page.keyboard.press('Space')
 page.keyboard.press('Enter')
 api(wait_for_route(pending_verifications, 0, 'verify', 'initial'))
 page.wait_for_function("document.getElementById('verification-badge').textContent === 'UNAVAILABLE'")
 assert page.evaluate('document.activeElement.id') == 'verify'
 assert page.locator('#verify').is_enabled()
 check_held_press('verify', pending_verifications)
 assert page.locator('#verification-badge').inner_text() == 'UNAVAILABLE'
 assert len(pending_verifications) == 4
 page.unroute('**/api/verify')
 assert 'refused' in page.locator('#verification-reason').inner_text()
 assert page.locator('#rail-execution-state').inner_text()=='UNAVAILABLE — NOT RUN'
 # A matching proposal and current failed-before / passed-after evidence are both required.
 verified={'status':'verified','before':{'exit_code':1},'after':{'exit_code':0}}
 for result in [
  {**recorded_packet(),'id':'other','verification':verified},
  {**recorded_packet(),'verification':{'status':'verified'}},
  {**recorded_packet(),'verification':{**verified,'after':{'exit_code':0,'error':'Interrupted'}}},
  {**recorded_packet(),'verification':{**verified,'before':{'exit_code':0}}},
  {**recorded_packet(),'verification':{**verified,'after':{'exit_code':1}}},
  {**recorded_packet(),'policy':{'accepted':False,'diff':'','reasons':['Rejected']},'verification':verified},
 ]:
  page.route('**/api/verify',lambda route: route.fulfill(json=result),times=1)
  page.click('#verify')
  page.wait_for_function("document.querySelector('.review').getAttribute('aria-busy') === 'false'")
  assert page.locator('#verification-badge').inner_text()=='UNKNOWN', result['verification']
  assert page.locator('#rail-execution-state').inner_text()=='UNKNOWN'
  assert page.locator('#download-json').get_attribute('href') is None
  assert page.locator('#verify').is_enabled()
 # A failed rerun must not display an earlier success as the current result.
 for width in (1440, 320):
  page.set_viewport_size({'width':width,'height':900})
  # Start each viewport with the ordinary packet, not the replacement from the prior case.
  page.click('#preview')
  page.wait_for_function("document.getElementById('download-json').getAttribute('href') === '/api/packet/qa-id?format=json'")
  success={**recorded_packet(),'verification':{'status':'verified','reason':'Synthetic success','before':{'exit_code':1},'after':{'exit_code':0}}}
  page.route('**/api/verify',lambda route: route.fulfill(json=success),times=1)
  page.click('#verify')
  page.wait_for_function("document.getElementById('verification-badge').textContent === 'VERIFIED'")
  assert page.locator('#execution-details').is_visible()
  def proof_state():
   return (page.locator('#verification-badge').inner_text(),page.locator('#rail-execution-state').inner_text(),
           page.locator('#execution-details').is_visible(),page.locator('#download-json').get_attribute('href'),
           page.locator('#download-md').get_attribute('href'))
  pending=[]
  def interrupt_verification(route):
   pending.append(proof_state())
   route.fulfill(status=503,json={'detail':'Synthetic service interruption'})
  page.route('**/api/verify',interrupt_verification,times=1)
  page.click('#verify')
  page.wait_for_selector('#error:not([hidden])')
  assert pending == [('PENDING','PENDING',False,None,None)], pending
  assert proof_state() == ('UNKNOWN','UNKNOWN',False,None,None)
  assert page.locator('#verify').is_enabled()
  assert page.locator('#policy-badge').inner_text()=='ACCEPTED'
  assert page.locator('#recorded-summary-panel').is_visible()
  assert page.locator('#execution-record').text_content()==''
  assert page.locator('.downloads').is_hidden()
  if width==320:
   page.click('#preview')
   page.wait_for_function("document.getElementById('verification-badge').textContent === 'NOT RUN'")
   assert page.locator('#download-json').is_visible()
  page.click('#verify')
  page.wait_for_function("document.getElementById('verification-badge').textContent === 'UNAVAILABLE'")
  assert page.locator('#download-json').get_attribute('href')=='/api/packet/qa-id?format=json'
  assert page.locator('#download-md').get_attribute('href')=='/api/packet/qa-id?format=markdown'
  assert page.locator('#error').is_hidden()
  assert page.locator('#download-json').is_visible()
  assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
  # An evicted packet cannot be retried with its old ID. Keep transient failures retryable.
  for body in ('', 'null', '{"detail":"Unknown or expired proposal"}'):
   page.route('**/api/verify',lambda route, *, body=body: route.fulfill(
    status=404,content_type='application/json',body=body),times=1)
   page.locator('#verify').press('Enter')
   page.wait_for_selector('#error:not([hidden])')
   assert page.locator('#verify').is_disabled()
   assert proof_state() == ('EXPIRED','EXPIRED',False,None,None)
   assert page.evaluate('document.activeElement.id') == 'preview'
   assert 'Review this repair' in page.locator('#status').inner_text()
   page.route('**/api/preview',lambda route: route.fulfill(json={**recorded_packet(),'id':'fresh-id'}),times=1)
   page.locator('#preview').press('Enter')
   page.wait_for_selector('#verify:not([disabled])')
   assert page.locator('#download-json').get_attribute('href')=='/api/packet/fresh-id?format=json'
   with page.expect_request('**/api/verify') as fresh:
    page.click('#verify')
   assert fresh.value.post_data_json['proposal_id']=='fresh-id'
   page.wait_for_function("document.getElementById('verification-badge').textContent === 'UNAVAILABLE'")
   assert page.locator('#download-json').get_attribute('href')=='/api/packet/fresh-id?format=json'
 page.set_viewport_size({'width':1440,'height':1100})
 page.screenshot(path='/tmp/repair-proof-desktop.png',full_page=True)
 page.set_viewport_size({'width':320,'height':844});page.screenshot(path='/tmp/repair-proof-mobile.png',full_page=True)
 assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
 packet['policy']={'accepted':False,'reasons':['Forbidden import.'],'diff':''}
 page.click('#preview');page.wait_for_function("document.getElementById('policy-badge').textContent === 'REJECTED'")
 assert page.locator('#verify').is_disabled()
 assert page.locator('#rail-execution-state').inner_text()=='BLOCKED — NOT EXECUTED'
 assert not errors, errors
 print('PASS: replay provenance, live lock, disabled sandbox capability, recorded provenance/history separation and unsupported selection, XSS-safe evidence, sandbox-unavailable state, verification retry and download recovery, rejection blocks verify, mobile overflow, JS console.')
 browser.close()
server.shutdown()
