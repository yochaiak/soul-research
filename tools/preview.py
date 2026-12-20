"""Serve only this reviewed static preview, on this computer."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,unquote
import mimetypes,sys,re,webbrowser

ROOT=Path(__file__).resolve().parents[1]
FILES=[
  "CITATION.cff",
  "CODE_OF_CONDUCT.md",
  "CONTRIBUTING.md",
  "GOVERNANCE.md",
  "LICENSE",
  "MAINTAINERS.md",
  "README.md",
  "RELEASE.md",
  "RIGHTS.md",
  "SECURITY.md",
  "SUPPORT.md",
  "THIRD_PARTY_NOTICES.md",
  "art/handoff.svg",
  "art/soul-engine.png",
  "art/soul-research.png",
  "art/soul.png",
  "art/souldex.png",
  "artifacts/soul-engine-source.tar.gz",
  "artifacts/soul_wasm.wasm",
  "catalog/cycle11.json",
  "catalog/cycle12.json",
  "catalog/cycle15.json",
  "catalog/cycle16.json",
  "catalog/cycle17.json",
  "catalog/cycle18.json",
  "catalog/cycle19.json",
  "catalog/cycle20.json",
  "catalog/cycle21.json",
  "catalog/studies.json",
  "common.css",
  "common.js",
  "cycle-15.html",
  "cycle-16.html",
  "cycle-17.html",
  "cycle-18.html",
  "cycle-19.html",
  "cycle-20.html",
  "cycle-21.html",
  "data/composition-grade.json",
  "data/costs.js",
  "data/costs.json",
  "data/cycle13-sources.json",
  "data/cycle14-sources.json",
  "data/fields-grade.json",
  "data/fields-replay.json",
  "data/fields.js",
  "data/fields.json",
  "data/input-grade.json",
  "data/long-grade.json",
  "data/memory-grade.json",
  "data/mixed-grade.json",
  "data/procedure-economical-protocol.md",
  "data/procedure-economical-protocol.md.html",
  "data/procedure-protocol.md",
  "data/procedure-protocol.md.html",
  "data/prompt-grade.json",
  "data/proofs.js",
  "data/proofs.json",
  "data/questions.js",
  "data/questions.json",
  "data/scope-grade.json",
  "data/sources.json",
  "data/timings.json",
  "data/trial131.js",
  "data/trial131.json",
  "data/word.js",
  "data/word.json",
  "demo/environment.js",
  "demo/index.html",
  "demo/order.js",
  "demo/session.js",
  "demo/styles.css",
  "demo/verifier.js",
  "demo/view.js",
  "docs/ARCHITECTURE.md",
  "docs/CAPABILITIES.md",
  "docs/TEACHING.md",
  "docs/brand/architecture.svg",
  "docs/brand/banner.svg",
  "docs/browser-verifier.md",
  "docs/corrections.md",
  "docs/earlier.md",
  "docs/first-run.md",
  "docs/limitations.md",
  "docs/lineage.md",
  "docs/order.md",
  "docs/reproduction.md",
  "docs/site-record.md",
  "examples/read_trial.py",
  "films.html",
  "films/questions.jpg",
  "films/questions.md",
  "films/questions.md.html",
  "films/questions.mp4",
  "films/questions.vtt",
  "films/soul.jpg",
  "films/soul.md",
  "films/soul.md.html",
  "films/soul.mp4",
  "films/soul.vtt",
  "films/souldex.jpg",
  "films/souldex.md",
  "films/souldex.md.html",
  "films/souldex.mp4",
  "films/souldex.vtt",
  "home.css",
  "index.html",
  "media/comparison.png",
  "media/failure.png",
  "media/handoff.png",
  "media/opening.png",
  "media/removed.png",
  "media/run.json",
  "media/transcript.md",
  "media/transcript.md.html",
  "media/transfer.mp4",
  "media/transfer.vtt",
  "notices/rust-1.97.1/COPYRIGHT-library.html",
  "notices/rust-1.97.1/compiler-builtins-LICENSE.txt",
  "notices/rust-1.97.1/dlmalloc-0.2.13/LICENSE-APACHE.txt",
  "notices/rust-1.97.1/dlmalloc-0.2.13/LICENSE-MIT.txt",
  "notices/rust-1.97.1/inventory.json",
  "notices/rust-1.97.1/libm-LICENSE.txt",
  "notices/rust-1.97.1/licenses/Apache-2.0.txt",
  "notices/rust-1.97.1/licenses/BSD-2-Clause.txt",
  "notices/rust-1.97.1/licenses/LLVM-exception.txt",
  "notices/rust-1.97.1/licenses/MIT.txt",
  "notices/rust-1.97.1/licenses/Unicode-3.0.txt",
  "payback.html",
  "payback.js",
  "proofs.css",
  "proofs.js",
  "questions.css",
  "questions.html",
  "questions.js",
  "reading.css",
  "record.css",
  "reports/composition.md",
  "reports/composition.md.html",
  "reports/economics.md",
  "reports/economics.md.html",
  "reports/fields.md",
  "reports/fields.md.html",
  "reports/interaction.md",
  "reports/interaction.md.html",
  "reports/prompt.md",
  "reports/prompt.md.html",
  "reports/rendering.md",
  "reports/rendering.md.html",
  "research/cycle10_emergence/audit.json",
  "research/cycle10_emergence/context_challenge/memory-audit-corrected.json",
  "research/cycle10_emergence/context_challenge/memory-audit.json",
  "research/cycle10_emergence/context_challenge/protocol.md",
  "research/cycle10_emergence/context_challenge/warm-parity.json",
  "research/cycle10_emergence/protocol.md",
  "research/cycle10_emergence/summary.json",
  "research/cycle10_generalization/audit-results.json",
  "research/cycle10_generalization/protocol.md",
  "research/cycle7_emergence/account.json",
  "research/cycle7_emergence/account.py",
  "research/cycle7_emergence/audit.json",
  "research/cycle7_emergence/audit.py",
  "research/cycle7_emergence/freeze.json",
  "research/cycle7_emergence/law.py",
  "research/cycle7_emergence/oracle.py",
  "research/cycle7_emergence/protocol.md",
  "research/cycle7_emergence/report.md",
  "research/cycle7_emergence/results.jsonl",
  "research/cycle7_emergence/seed.json",
  "research/cycle7_emergence/study.py",
  "research/cycle7_emergence/summary.json",
  "research/cycle9_generalization/challenge/audit-results.json",
  "research/cycle9_generalization/challenge/protocol.md",
  "retrieval.css",
  "retrieval.html",
  "retrieval.js",
  "science.html",
  "site/controls.js",
  "site/mark.svg",
  "site/soul.css",
  "site/trace.js",
  "soul-demo.html",
  "studies.css",
  "studies/budget/dev/journal.jsonl",
  "studies/budget/dev/summary.json",
  "studies/budget/dev/trials.jsonl",
  "studies/budget/formal/journal.jsonl",
  "studies/budget/formal/summary.json",
  "studies/budget/formal/trials.jsonl",
  "studies/budget/protocol.md",
  "studies/budget/registration.json",
  "studies/budget/report.md",
  "studies/budget/study.py",
  "studies/learning/FINDINGS.md",
  "studies/learning/README.md",
  "studies/learning/build_view.py",
  "studies/learning/check_comparators.py",
  "studies/learning/comparators.py",
  "studies/learning/dev/journal.jsonl",
  "studies/learning/dev/summary.json",
  "studies/learning/dev/trials.jsonl",
  "studies/learning/explore.html",
  "studies/learning/formal/journal.jsonl",
  "studies/learning/formal/summary.json",
  "studies/learning/formal/trials.jsonl",
  "studies/learning/independent.py",
  "studies/learning/preview.py",
  "studies/learning/protocol.md",
  "studies/learning/registration.json",
  "studies/learning/repeat.py",
  "studies/learning/replay/journal.jsonl",
  "studies/learning/replay/summary.json",
  "studies/learning/replay/trials.jsonl",
  "studies/learning/retrospective/audit.py",
  "studies/learning/retrospective/results.json",
  "studies/learning/study.py",
  "studies/learning/view.html.in",
  "studies/transfer/dev-01/journal.jsonl",
  "studies/transfer/dev-01/receipt.json",
  "studies/transfer/dev-01/summary.json",
  "studies/transfer/dev-01/trials.jsonl",
  "studies/transfer/dev-02-replay/journal.jsonl",
  "studies/transfer/dev-02-replay/receipt.json",
  "studies/transfer/dev-02-replay/summary.json",
  "studies/transfer/dev-02-replay/trials.jsonl",
  "studies/transfer/dev-02/journal.jsonl",
  "studies/transfer/dev-02/receipt.json",
  "studies/transfer/dev-02/summary.json",
  "studies/transfer/dev-02/trials.jsonl",
  "studies/transfer/formal-01/journal.jsonl",
  "studies/transfer/formal-01/receipt.json",
  "studies/transfer/formal-01/summary.json",
  "studies/transfer/formal-01/trials.jsonl",
  "studies/transfer/freeze-01/consumed",
  "studies/transfer/freeze-01/freeze.json",
  "studies/transfer/protocol.md",
  "studies/transfer/replay-01/journal.jsonl",
  "studies/transfer/replay-01/receipt.json",
  "studies/transfer/replay-01/summary.json",
  "studies/transfer/replay-01/trials.jsonl",
  "studies/transfer/report.md",
  "support.css",
  "support.html",
  "support.js",
  "tests/live.mjs",
  "tests/test_browser.py",
  "tests/test_build_demo.py",
  "tests/test_order.py",
  "tools/build_demo.py",
  "tools/check.py",
  "tools/check_catalog.py",
  "tools/check_learning.py",
  "tools/panel.py",
  "tools/panel_math.py",
  "tools/preview.py",
  "tools/release.py",
  "tools/replay.py",
  "tools/replay_wasm.mjs",
  "tools/replay_wasm.py",
  "tools/site_trace.py",
  "tools/source_kit.py",
  "tools/verify_browser.py",
  "tools/verify_transfer.py",
  "transfer.js",
  "updates.html",
  "walk18.css",
  "walk18.js",
  "walk19.css",
  "walk19.js",
  "walk20.css",
  "walk20.js",
  "walk21.css",
  "walk21.js",
  "word.html",
  "word.js"
]
def allowed():return {'/'+p:ROOT/p for p in FILES}
if __name__=='__main__':
    files=allowed()
    class Static(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_HEAD(self):self.serve(False)
        def do_GET(self):self.serve(True)
        def serve(self,body):
            if self.headers.get('Host')!='127.0.0.1:%d'%self.server.server_port:return self.send_error(403)
            if self.headers.get('Sec-Fetch-Site','none') not in ('same-origin','none') and self.headers.get('Sec-Fetch-Mode')!='navigate':return self.send_error(403)
            path=unquote(urlsplit(self.path).path)
            if path=='/':path='/soul-demo.html'
            if path.endswith('/'):path+='index.html'
            p=files.get(path)
            if not p or p.resolve()!=p or not p.is_file():return self.send_error(404)
            n=p.stat().st_size
            start,end=0,n-1
            sub=self.headers.get('Range')
            if sub:
                m=re.fullmatch(r'bytes=(\d*)-(\d*)',sub)
                if not m or not any(m.groups()) or len(sub)>64:return self.send_error(416)
                if not m[1]:start=max(0,n-int(m[2]))
                else:
                    start=int(m[1])
                    if m[2]:end=min(end,int(m[2]))
                if start>end:return self.send_error(416)
            self.send_response(206 if sub else 200)
            if sub:self.send_header('Content-Range',f'bytes {start}-{end}/{n}')
            typ=mimetypes.guess_type(p.name)[0] or 'text/plain'
            if p.suffix in ('.md','.rs','.jsonl','.sha256','.yaml','.py','.toml'):typ='text/plain'
            if p.suffix=='.gz':typ='application/gzip'
            if p.suffix=='.vtt':typ='text/vtt'
            if typ.startswith('text/'):typ+='; charset=utf-8'
            self.send_header('Content-Type',typ)
            self.send_header('Content-Length',str(end-start+1))
            self.send_header('Accept-Ranges','bytes')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; img-src 'self' data:; worker-src 'self' blob:; media-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            if body:
                try:
                    with p.open('rb') as h:
                        h.seek(start)
                        while start<=end:
                            block=h.read(min(end-start+1,128*1024))
                            if not block:break
                            self.wfile.write(block)
                            start+=len(block)
                except (BrokenPipeError,ConnectionResetError):pass
    with ThreadingHTTPServer(('127.0.0.1',0),Static) as http:
        url=f'http://127.0.0.1:{http.server_port}/'
        print(url,flush=True)
        if '--open' in sys.argv:webbrowser.open(url)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
