"""Exercise the lab builder's registered input checks in a renamed checkout."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from build_demo import verify_research_inputs


class RegisteredInputs(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'Research sources' / 'soul-research-main'
        self.other = self.root.with_name('soul-research')
        freeze = ROOT / 'studies/transfer/freeze-01/freeze.json'
        self.revision = json.loads(freeze.read_bytes())['revision']
        self.files = [Path(k.removeprefix('soul-research/')) for k in self.revision
                      if k.startswith('soul-research/')]
        self.assertEqual(len(self.files), 4)
        for name in self.files:
            (self.root / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, self.root / name)

    def test_renamed_copy_needs_no_sibling(self):
        verify_research_inputs(self.revision, self.root)
        self.assertFalse(self.other.exists())

    def test_only_this_checkout_counts(self):
        shutil.copytree(self.root, self.other)
        for name in self.files:
            with self.subTest(file=name):
                (self.root / name).write_bytes(b'changed copy')
                with self.assertRaisesRegex(ValueError, 'Registered input changed'):
                    verify_research_inputs(self.revision, self.root)
                shutil.copyfile(ROOT / name, self.root / name)
                (self.other / name).write_bytes(b'changed sibling')
                verify_research_inputs(self.revision, self.root)
                shutil.copyfile(ROOT / name, self.other / name)

    def test_missing_input_or_external_link(self):
        shutil.copytree(self.root, self.other)
        local = self.root / self.files[0]
        local.unlink()
        with self.assertRaisesRegex(ValueError, 'Registered input changed'):
            verify_research_inputs(self.revision, self.root)
        local.symlink_to(self.other / self.files[0])
        with self.assertRaisesRegex(ValueError, 'Registered input changed'):
            verify_research_inputs(self.revision, self.root)


if __name__ == '__main__':
    unittest.main()
