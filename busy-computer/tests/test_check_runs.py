import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from check_runs import DESIGN, BASE


class TestDesign(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(round=r, setting=s, busy=k, read=100, write=4 if s == 'three-mid' and k == 2 else 1,
                          work=8, alone=10, p99=5) for r, s, k in sorted(DESIGN)]

    def analyse(self, rows, code):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'sample.jsonl'
            path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            run = subprocess.run([sys.executable, BASE/'analyse.py', path], text=True, capture_output=True)
            self.assertEqual(run.returncode, code, run.stderr)
            if code:
                self.assertNotIn('winner:', run.stdout)
            return run.stdout

    def test_valid_and_no_qualifier(self):
        self.assertIn('winner: three-mid', self.analyse(self.rows, 0))
        self.assertIn('winner: none', self.analyse([dict(r, write=1) for r in self.rows], 0))

    def test_partial(self):
        self.assertIn('39 of 64', self.analyse(self.rows[:39], 2))
        self.analyse([], 2)

    def test_bad_data(self):
        self.analyse(self.rows[1:]+[self.rows[-1]], 1)
        for fields in (dict(write=float('nan')),dict(read=0),dict(round=True),dict(setting='other'),dict(busy=2, alone=0)):
            self.analyse([dict(self.rows[0], **fields)]+self.rows[1:], 1)
