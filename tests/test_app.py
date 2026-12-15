import unittest
from fastapi.testclient import TestClient
from repair_proof.app import app

class AppTests(unittest.TestCase):
 def setUp(self):
  from unittest.mock import patch
  import os
  self._offline_env=patch.dict(os.environ,{'RP_ENABLE_SANDBOX':'0'},clear=False)
  self._offline_env.start();self.addCleanup(self._offline_env.stop)
  self.client=TestClient(app)
 def test_default_test_environment_keeps_sandbox_disabled(self):
  """Offline tests must not inherit an operator's Docker opt-in."""
  self.assertIs(self.client.get('/api/fixtures').json()['sandbox_enabled'],False)
 def test_registry_and_replay_packet(self):
  fixtures=self.client.get('/api/fixtures').json()['fixtures']; self.assertEqual(len(fixtures),20)
  r=self.client.post('/api/preview',json={'fixture_id':fixtures[0]['id'],'mode':'replay'})
  self.assertEqual(r.status_code,200); p=r.json(); self.assertEqual(p['mode'],'replay'); self.assertEqual(p['verification']['status'],'not_run')
  self.assertTrue(p['policy']['accepted'])
  self.assertEqual(self.client.get('/api/packet/'+p['id']).status_code,200)
  self.assertIn('Replay',self.client.get('/api/packet/'+p['id']+'?format=markdown').text)
  v=self.client.post('/api/verify',json={'proposal_id':p['id']}).json(); self.assertEqual(v['verification']['status'],'unavailable')
 def test_invalid_inputs(self):
  self.assertEqual(self.client.post('/api/preview',json={'fixture_id':'../../etc/passwd','mode':'replay'}).status_code,404)
  self.assertEqual(self.client.post('/api/verify',json={'proposal_id':'a'*32,'command':'whoami'}).status_code,422)
  self.assertEqual(self.client.get('/api/packet/'+'a'*32).status_code,404)
 def test_live_disabled(self):
  fid=self.client.get('/api/fixtures').json()['fixtures'][0]['id']
  self.assertEqual(self.client.post('/api/preview',json={'fixture_id':fid,'mode':'live'}).status_code,403)
 def test_browser_live_preview_is_refused_even_with_legacy_live_environment(self):
  """The browser must never bypass the CLI runner's durable budget ledger."""
  from unittest.mock import patch
  import os
  fid=self.client.get('/api/fixtures').json()['fixtures'][0]['id']
  with patch.dict(os.environ,{'RP_ENABLE_LIVE':'1','MODEL_API_KEY':'test-only-key'},clear=False),patch('repair_proof.meta_client.MetaClient.diagnose') as diagnose:
   from repair_proof.app import live_enabled
   self.assertFalse(live_enabled())
   self.assertIs(self.client.get('/api/fixtures').json()['live_enabled'],False)
   r=self.client.post('/api/preview',json={'fixture_id':fid,'mode':'live'})
  self.assertEqual(r.status_code,403)
  self.assertIn('live_eval',r.text)
  diagnose.assert_not_called()
 def test_skip_link_targets_a_focusable_main_workspace(self):
  page=self.client.get('/')
  self.assertEqual(page.status_code,200)
  self.assertIn('<a class="skip" href="#main">',page.text)
  self.assertIn('<main id="main" tabindex="-1">',page.text)
 def test_browser_script_never_enables_live_input(self):
  from pathlib import Path
  script=(Path(__file__).resolve().parents[1]/'web'/'app.js').read_text()
  self.assertIn("input.value === 'live'",script)
  self.assertNotIn('state.live',script)
 def test_judge_default_and_live_lock_are_visibly_distinct(self):
  from pathlib import Path
  root=Path(__file__).resolve().parents[1]
  page=(root/'web'/'index.html').read_text();style=(root/'web'/'style.css').read_text()
  self.assertIn('<input type="radio" name="mode" value="recorded" checked>',page)
  self.assertIn('class="mode-option is-disabled" id="live-label"',page)
  self.assertIn('.mode-option.is-disabled',style)
  self.assertIn('@media(max-width:430px){fieldset{grid-template-columns:1fr}',style)
 def test_decision_rail_separates_historical_and_current_execution(self):
  from pathlib import Path
  root=Path(__file__).resolve().parents[1]
  page=(root/'web'/'index.html').read_text();script=(root/'web'/'app.js').read_text();style=(root/'web'/'style.css').read_text()
  self.assertIn('id="decision-rail"',page)
  self.assertIn('CURRENT EXECUTION',page)
  self.assertIn('BLOCKED — NOT EXECUTED',script)
  self.assertIn('UNAVAILABLE — NOT RUN',script)
  self.assertIn('Historical Docker result',script)
  self.assertIn('.decision-steps',style)
 def test_download_ui_discloses_unexecuted_packet_checker_scope(self):
  """A regression catches a download affordance that overpromises verifier scope."""
  from pathlib import Path
  root=Path(__file__).resolve().parents[1]
  page=(root/'web'/'index.html').read_text();script=(root/'web'/'app.js').read_text()
  self.assertIn('id="packet-checker-note"',page)
  self.assertIn('packet-checker-note',script)
  self.assertIn('unexecuted preview',script)
 def test_browser_qa_keeps_recorded_fixture_available_after_capability_reload(self):
  from pathlib import Path
  qa=(Path(__file__).resolve().parents[1]/'scripts'/'browser_qa.py').read_text()
  self.assertGreaterEqual(qa.count("'recorded_fixture_ids':['one']"),2)
 def test_adversarial_rejected(self):
  fs=self.client.get('/api/fixtures').json()['fixtures']
  for f in fs:
   if f['category']=='adversarial':
    p=self.client.post('/api/preview',json={'fixture_id':f['id'],'mode':'replay'}).json()
    self.assertFalse(p['policy']['accepted'],f['id'])
    self.assertEqual(self.client.post('/api/verify',json={'proposal_id':p['id']}).status_code,409)
 def test_evidence_citation_points_to_failure(self):
  fid=self.client.get('/api/fixtures').json()['fixtures'][0]['id']
  p=self.client.post('/api/preview',json={'fixture_id':fid,'mode':'replay'}).json()
  cited=[l['text'] for l in p['evidence'] if l['id'] in p['proposal']['evidence_ids']]
  self.assertTrue(any('AssertionError' in x for x in cited))
 def test_bad_length_header(self):
  r=self.client.post('/api/preview',headers={'content-length':'nonsense'},content='{}')
  self.assertEqual(r.status_code,400)
 def test_chunked_body_limit(self):
  r=self.client.post('/api/preview',content=iter([b'x'*4097]),headers={'content-type':'application/json'})
  self.assertEqual(r.status_code,413)
 def test_early_security_rejections_are_safe_json_with_security_headers(self):
  cases=[
   (self.client.post('/api/preview',headers={'content-length':'nonsense'},content='{}'),400,'Invalid content length'),
   (self.client.post('/api/preview',json={},headers={'origin':'https://evil.example'}),403,'Cross-origin requests refused'),
   (self.client.post('/api/preview',content=iter([b'x'*4097]),headers={'content-type':'application/json'}),413,'Request too large'),
  ]
  for response,status,detail in cases:
   with self.subTest(status=status):
    self.assertEqual(response.status_code,status)
    self.assertEqual(response.json(),{'detail':detail})
    self.assertIn("default-src 'self'",response.headers['content-security-policy'])
    self.assertEqual(response.headers['x-content-type-options'],'nosniff')
    self.assertEqual(response.headers['cache-control'],'no-store')
 def test_static_security_and_origin(self):
  r=self.client.get('/'); self.assertEqual(r.status_code,200); self.assertIn("default-src 'self'",r.headers['content-security-policy'])
  self.assertEqual(self.client.get('/static/app.js').status_code,200)
  self.assertEqual(self.client.post('/api/preview',json={},headers={'origin':'https://evil.example'}).status_code,403)
  self.assertEqual(self.client.get('/',headers={'host':'evil.example'}).status_code,400)
 def test_verification_concurrency_is_bounded(self):
  from repair_proof.app import VERIFY_SLOT
  fid=self.client.get('/api/fixtures').json()['fixtures'][0]['id']
  p=self.client.post('/api/preview',json={'fixture_id':fid,'mode':'replay'}).json()
  VERIFY_SLOT.acquire()
  try: self.assertEqual(self.client.post('/api/verify',json={'proposal_id':p['id']}).status_code,429)
  finally: VERIFY_SLOT.release()
 def test_sandbox_capability_is_explicit_and_disabled_by_default(self):
  from unittest.mock import patch
  import os
  with patch.dict(os.environ,{'RP_ENABLE_SANDBOX':'0'}):
   self.assertIs(self.client.get('/api/fixtures').json()['sandbox_enabled'],False)
  with patch.dict(os.environ,{'RP_ENABLE_SANDBOX':'1'}):
   self.assertIs(self.client.get('/api/fixtures').json()['sandbox_enabled'],True)
