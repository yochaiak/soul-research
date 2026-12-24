"""End-to-end local checks. No services or other checkout required."""
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]


def run(*args):
    subprocess.run(args,cwd=ROOT,check=True)


def python(*args):
    run(sys.executable,'-B',*args)


if __name__=='__main__':
    if sys.version_info<(3,11) or not __debug__:
        sys.exit('Use Python 3.11+ with assertions enabled.')
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)/'soul-demo.html'
        receipt=Path(tmp)/'receipts.json'
        python('tools/check_catalog.py','--regrade')
        python('tools/replay_wasm.py')
        python('tools/check_learning.py')
        python('tools/site_trace.py','--check')
        python('tools/verify_browser.py','media/run.json')
        python('tests/test_order.py')
        python('tools/replay.py','cycle7-emergence')
        python('tests/test_build_demo.py')
        python('tests/test_site.py')
        python('tools/study_library.py','--check')
        python('tools/build_demo.py','--out',dest)
        if dest.read_bytes()!=(ROOT/'soul-demo.html').read_bytes():
            sys.exit('Bundled lab differs from source')
        run('node','tests/live.mjs',receipt)
        python('tools/verify_browser.py',receipt)
        python('tests/test_browser.py',receipt)
        print('Verified source build',hashlib.sha256(dest.read_bytes()).hexdigest())
