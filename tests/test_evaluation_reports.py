import json
import shutil
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class EvaluationReportTests(unittest.TestCase):
 def test_published_evaluation_reports_match_the_offline_evaluator(self):
  result=subprocess.run(
   [sys.executable,'scripts/verify_evaluations.py'],cwd=ROOT,
   capture_output=True,text=True,check=False,
  )
  self.assertEqual(result.returncode,0,result.stderr)
  self.assertIn('Verified 2 evaluation reports.',result.stdout)

 def test_evaluation_cli_help_only_prints_usage(self):
  result=subprocess.run(
   [sys.executable,'scripts/verify_evaluations.py','--help'],cwd=ROOT,
   capture_output=True,text=True,check=False,
  )
  self.assertEqual(result.returncode,0,result.stderr)
  self.assertIn('usage:',result.stdout)
  self.assertNotIn('Verified 2 evaluation reports.',result.stdout)

 def test_evaluation_cli_rejects_unknown_arguments(self):
  result=subprocess.run(
   [sys.executable,'scripts/verify_evaluations.py','--write'],cwd=ROOT,
   capture_output=True,text=True,check=False,
  )
  self.assertEqual(result.returncode,2,result.stderr)
  self.assertIn('unrecognized arguments: --write',result.stderr)
  self.assertEqual(result.stdout,'')

 def test_malformed_fixture_id_reports_error_without_traceback(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for name in ('docs','repair_proof','scripts'):
    shutil.copytree(ROOT/name, root/name)
   snapshot=root/'docs'/'evaluation-development.json'
   report=json.loads(snapshot.read_text(encoding='utf-8'))
   for malformed_id in ([], 123, None):
    with self.subTest(fixture_id=malformed_id):
     report['rows'][0]['id']=malformed_id
     snapshot.write_text(json.dumps(report),encoding='utf-8')
     result=subprocess.run(
      [sys.executable,'scripts/verify_evaluations.py'],cwd=root,
      capture_output=True,text=True,check=False,
     )
     self.assertEqual(result.returncode,1,result.stderr)
     self.assertEqual(
      result.stderr,
      'Evaluation verification failed: Invalid fixture rows: evaluation-development.json\n',
     )

 def test_snapshot_preserves_json_types_but_ignores_key_order(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for name in ('docs','repair_proof','scripts'):
    shutil.copytree(ROOT/name, root/name)
   snapshot=root/'docs'/'evaluation-development.json'
   report=json.loads(snapshot.read_text(encoding='utf-8'))
   snapshot.write_text(json.dumps(dict(reversed(list(report.items())))),encoding='utf-8')
   result=subprocess.run(
    [sys.executable,'scripts/verify_evaluations.py'],cwd=root,
    capture_output=True,text=True,check=False,
   )
   self.assertEqual(result.returncode,0,result.stderr)

   row=report['rows'][0]
   for field,wrong_type in (('accepted',1),('holdout',0)):
    with self.subTest(field=field):
     original=row[field]
     self.assertIs(type(original),bool)
     row[field]=wrong_type
     snapshot.write_text(json.dumps(report),encoding='utf-8')
     result=subprocess.run(
      [sys.executable,'scripts/verify_evaluations.py'],cwd=root,
      capture_output=True,text=True,check=False,
     )
     self.assertEqual(result.returncode,1,result.stderr)
     self.assertEqual(
      result.stderr,
      'Evaluation verification failed: Evaluation report differs from current evaluator: evaluation-development.json\n',
     )
     row[field]=original
