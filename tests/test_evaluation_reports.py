import csv
import io
import json
import shutil
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class EvaluationReportTests(unittest.TestCase):
 def test_holdout_export_requires_the_complete_option(self):
  for output in ("json", "csv"):
   with self.subTest(output=output):
    result = subprocess.run(
     [sys.executable, "-m", "repair_proof.evaluate", "--format", output, "--i"],
     cwd=ROOT, capture_output=True, text=True,
    )
    self.assertEqual(result.returncode, 2)
    self.assertIn("unrecognized arguments: --i", result.stderr)
    self.assertEqual(result.stdout, "")

 def test_csv_matches_default_and_holdout_json(self):
  for flags in ([], ["--include-holdouts"]):
   cmd = [sys.executable, "-m", "repair_proof.evaluate", *flags]
   report = json.loads(subprocess.check_output(cmd, cwd=ROOT))
   output = subprocess.check_output(cmd + ["--format", "csv"], cwd=ROOT, text=True)
   rows = list(csv.DictReader(io.StringIO(output)))
   self.assertEqual(len(rows), report["cases"])
   for actual, expected in zip(rows, report["rows"]):
    self.assertEqual(actual["mode"], "authored_replay_policy_only")
    self.assertEqual(actual["include_holdouts"], json.dumps(report["include_holdouts"]))
    self.assertEqual(json.loads(actual["reasons"]), expected["reasons"])
    for field in ("id", "category"):
     self.assertEqual(actual[field], expected[field])
    for field in ("holdout", "accepted", "citation_ids_valid"):
     self.assertEqual(actual[field], json.dumps(expected[field]))

 def test_csv_writes_one_record_per_line_with_windows_translation(self):
  from repair_proof.evaluate import evaluate, write_csv
  report = evaluate(include_holdouts=True)
  raw = io.BytesIO()
  with io.TextIOWrapper(raw, encoding="utf-8", newline="\r\n") as stream:
   write_csv(report, stream)
   stream.flush()
   data = raw.getvalue()
  self.assertNotIn(b"\r\r\n", data)
  self.assertEqual(len(data.splitlines()), 1 + report["cases"])
  self.assertNotIn(b"", data.splitlines())


 def test_csv_escapes_reason_text_and_excludes_unrelated_fields(self):
  from repair_proof.evaluate import evaluate, write_csv
  report = evaluate()
  row = report["rows"][0]
  row["reasons"] = ['expected "one, two"', 'line one\nline two', 'résumé']
  row["log"] = "omit this log"
  output = io.StringIO(newline="")
  write_csv(report, output)
  self.assertNotIn(row["log"], output.getvalue())
  output.seek(0)
  rows = list(csv.DictReader(output))
  self.assertEqual(len(rows), report["cases"])
  self.assertEqual(json.loads(rows[0]["reasons"]), row["reasons"])

 def test_verify_csv_accepts_either_scope_and_rejects_changed_rows(self):
  from repair_proof.evaluate import evaluate, write_csv
  with tempfile.TemporaryDirectory() as tmp:
   path = Path(tmp) / "results.csv"
   def check(rows, success):
    with path.open("w", encoding="utf-8", newline="") as stream:
     csv.writer(stream).writerows(rows)
    result = subprocess.run(
     [sys.executable, "scripts/verify_evaluations.py", "--csv", str(path)],
     cwd=ROOT, capture_output=True, text=True,
    )
    self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
    self.assertNotIn("Traceback", result.stderr)
    if success:
     self.assertIn("Verified CSV", result.stdout)

   for include in (False, True):
    stream = io.StringIO(newline="")
    write_csv(evaluate(include), stream)
    stream.seek(0)
    header, *rows = csv.reader(stream)
    check([header, *reversed(rows)], True)
   check([], False)
   check([header, *rows[:-1]], False)
   check([header, rows[1], *rows[1:]], False)
   rows[0][1] = "false"
   check([header, *rows], False)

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

 def test_snapshot_rejects_conflicting_fields_in_one_object(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for name in ('docs','repair_proof','scripts'):
    shutil.copytree(ROOT/name, root/name)
   snapshot=root/'docs'/'evaluation-development.json'
   original=json.dumps(json.loads(snapshot.read_text(encoding='utf-8')))
   for field, conflicting in (('"accepted": true', '"accepted": false'),
                              ('"include_holdouts": false', '"include_holdouts": true')):
    with self.subTest(field=field):
     conflict=f'{conflicting}, {field}'
     self.assertIn(field, original)
     snapshot.write_text(original.replace(field, conflict, 1),encoding='utf-8')
     result=subprocess.run(
      [sys.executable,'scripts/verify_evaluations.py'],cwd=root,
      capture_output=True,text=True,
     )
     self.assertEqual(result.returncode,1,result.stdout)
     self.assertIn('Duplicate field in evaluation report: evaluation-development.json',result.stderr)
     self.assertEqual(result.stdout,'')
