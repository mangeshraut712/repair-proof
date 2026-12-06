import json
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest import mock

from scripts import verify_manifest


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
