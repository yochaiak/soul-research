"""Rebuild the literal demo data and exercise independent Cycle 7 replay paths."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import replay

DEMO = ROOT / "demo" / "order.js"
START = "  // BEGIN GENERATED ORDER RECORDS\n"
END = "  // END GENERATED ORDER RECORDS\n"
FIELDS = ("warm", "expected", "warm_outputs", "cold_outputs", "shuffled_outputs",
          "noncommuting", "commuting", "repeated", "new_outputs",
          "model_primary_contacts", "direct_primary_multiplies")


def pack(value):
    if isinstance(value, list):
        return "".join(map(pack, value))
    return str(value)


def demo_source():
    pinned = replay.read_pinned(replay.ARCHIVE, replay.SHA256)
    inputs, evidence = [], []
    for line in pinned["results.jsonl"].splitlines():
        record = json.loads(line)
        world = record["world"]
        inputs.append(" ".join(pack(world[k]) for k in (
            "w", "h", "initial", "histories", "shifts", "probe", "permutation")))
        for law in ("S3", "C6"):
            trial = record["trials"][law]
            if tuple(trial) != FIELDS:
                raise ValueError("Unexpected fields")
            evidence.append(" ".join(pack(trial[k]) for k in FIELDS))
    source = DEMO.read_text(encoding="utf-8")
    prefix, rest = source.split(START)
    _, suffix = rest.split(END)
    functions = "".join("  function " + name + "() { return `" + "\n".join(lines) + "`; }\n"
                        for name, lines in (("inputLines", inputs), ("evidenceLines", evidence)))
    return prefix + START + functions + END + suffix


class OrderTest(unittest.TestCase):
    def test_clean_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            untouched = folder / "results.jsonl"
            untouched.write_bytes(b"prior evidence")
            replay.run(keep_in=folder)
            self.assertEqual(untouched.read_bytes(), b"prior evidence")
            work, = folder.glob("soul-order-*")
            replay.read_pinned(work, replay.INPUTS + replay.OUTPUTS)

    def test_disabled_assertions(self):
        result = subprocess.run([sys.executable, "-O", "-B", str(ROOT / "tools" / "replay.py"),
                                 "cycle7-emergence"], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("assertions must be enabled", result.stderr)

    def test_reject_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "copy"
            shutil.copytree(replay.ARCHIVE, copy)
            extra = copy / "extra.py"
            extra.touch()
            with self.assertRaisesRegex(replay.Mismatch, "inventory"):
                replay.run(copy)
            extra.unlink()
            (copy / "study.py").write_bytes(b"raise RuntimeError()")
            with self.assertRaisesRegex(replay.Mismatch, "SHA-256"):
                replay.run(copy)

    def test_missing_world_and_altered_controls(self):
        files = replay.read_pinned(replay.ARCHIVE, replay.SHA256)
        records = files["results.jsonl"].splitlines(keepends=True)
        with self.assertRaises(replay.Mismatch):
            replay.verify(files, dict(files, **{"results.jsonl": b"".join(records[:-1])}))
        for name in ("warm", "cold_outputs", "shuffled_outputs", "new_outputs", "repeated"):
            r = json.loads(records[0])
            values = r["trials"]["C6"][name]
            values[0] = (values[0]+1) % 6
            changed = json.dumps(r, separators=(",", ":")).encode() + b"\n" + b"".join(records[1:])
            with self.assertRaisesRegex(replay.Mismatch, "line 1"):
                replay.verify(files, dict(files, **{"results.jsonl": changed}))

    def test_demo_embeds_exact_archive(self):
        self.assertEqual(DEMO.read_text(encoding="utf-8"), demo_source())

    @unittest.skipUnless(shutil.which("node"), "Node is optional for browser logic tests")
    def test_browser_calculations(self):
        source = DEMO.read_text(encoding="utf-8")
        harness = """
  const assert = require('node:assert/strict');
  const data = checkAll();
  const first = data.live[1296];
  assert.equal(score(first[0].fields.shuffled_outputs, first[0].fields.expected), 2);
  assert.equal(score(first[1].fields.shuffled_outputs, first[1].fields.expected), 7);
  assert.deepEqual(data.fresh[0], {probes:1536, cold:275, warm:1536, shuffled:603,
    second:215, contacts:62720, direct:31360});
  assert.deepEqual(data.fresh[1], {probes:1536, cold:227, warm:1536, shuffled:1536,
    second:202, contacts:62720, direct:31360});
  for (const [i, pair] of data.live.entries()) {
    pair.forEach((r, j) => {
      const law = laws[j];
      const board = data.worlds[i].initial.map(row => row.slice());
      acquire(data.worlds[i], law, (x, y, symbol, a) => {board[y][x] = a;});
      assert.deepEqual(board.flat(), r.fields.warm);
      for (const col of r.shuffled) {
        const read = contact(col, law);
        assert.deepEqual(undo(read.residents, law, read.outlet), col);
      }
    });
  }
  const saved = evidenceLines();
  evidenceLines = () => saved.slice(0, -1);
  assert.throws(checkAll, /comparison failed/);
  evidenceLines = () => saved.replace(/^./, '9');
  assert.throws(checkAll, /comparison failed/);
"""
        body, tail = source.rsplit("})();", 1)
        self.assertEqual(tail.strip(), "")
        subprocess.run(["node", "-"], input="const window={};\n" + body + harness + "})();",
                       text=True, check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--refresh-demo"]:
        DEMO.write_text(demo_source(), encoding="utf-8")
    else:
        unittest.main()
