import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest import mock

from scripts import verify_manifest


class ManifestReadCommandTests(unittest.TestCase):
 def test_invalid_utf8_is_reported_for_verify_and_write(self):
  with tempfile.TemporaryDirectory() as tmp:
   root = Path(tmp)
   script = root / 'scripts' / 'verify_manifest.py'
   script.parent.mkdir()
   script.write_bytes(Path(verify_manifest.__file__).read_bytes())
   manifest = root / 'SOURCE_MANIFEST.json'
   before = b'{"files_sha256": {}, "note": "\xff"}'
   manifest.write_bytes(before)
   for args in ([], ['--write']):
    with self.subTest(args=args):
     result = subprocess.run(
      [sys.executable, str(script), *args], capture_output=True, text=True,
     )
     self.assertEqual(result.returncode, 1)
     self.assertEqual(result.stdout, '')
     self.assertEqual(result.stderr, 'Unable to read SOURCE_MANIFEST.json.\n')
     self.assertEqual(manifest.read_bytes(), before)
     self.assertEqual(set(root.iterdir()), {script.parent, manifest})

 def test_verify_reports_unreadable_tracked_file(self):
  error = StringIO()
  with tempfile.TemporaryDirectory() as tmp:
   root = Path(tmp)
   source = root / 'tracked.txt'
   source.touch()
   (root / 'SOURCE_MANIFEST.json').write_text(
    json.dumps({'files_sha256': {source.name: '0' * 64}}), encoding='utf-8',
   )
   with mock.patch.object(verify_manifest, 'ROOT', root), \
        mock.patch.object(verify_manifest, 'tracked_paths', return_value={source.name}), \
        mock.patch.object(Path, 'read_bytes', side_effect=PermissionError('denied')), \
        redirect_stderr(error):
    self.assertEqual(verify_manifest.main([]), 1)
  self.assertEqual(error.getvalue(), 'Unable to read tracked file: tracked.txt\n')


class ManifestWriteCommandTests(unittest.TestCase):
 def test_write_reports_disk_failure_without_traceback(self):
  error = StringIO()
  failure = OSError(28, 'No space left on device')
  with tempfile.TemporaryDirectory() as tmp:
   root = Path(tmp)
   manifest = root / 'SOURCE_MANIFEST.json'
   before = json.dumps({'files_sha256': {}})
   manifest.write_text(before, encoding='utf-8')
   with mock.patch.object(verify_manifest, 'ROOT', root), \
        mock.patch.object(verify_manifest, 'tracked_paths', return_value=set()), \
        mock.patch.object(verify_manifest.os, 'replace', side_effect=failure), \
        redirect_stderr(error):
    self.assertEqual(verify_manifest.main(['--write']), 1)
   self.assertEqual(manifest.read_text(encoding='utf-8'), before)
   self.assertEqual(list(root.iterdir()), [manifest])
  self.assertEqual(
   error.getvalue(), 'Unable to write SOURCE_MANIFEST.json: No space left on device.\n',
  )
