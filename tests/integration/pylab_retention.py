#!/usr/bin/env python3
"""Real pylab/Pyodide retention probe; all instrumentation lives outside the product.

The page creates native Workers. The constructor observer adds one scalar serial to
each wrapper but stores no Worker references except during the explicit negative
control. Worker CDP sessions are detached before shutdown; measurements return
primitive values without remote object handles. No Memory.prepareForLeakDetection is used
because it would itself terminate Workers and mask product cleanup failures.
"""
from __future__ import annotations

import argparse
import ast
from collections import deque
from datetime import datetime, timezone
from functools import partial
import hashlib
import http.server
import importlib.metadata
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import threading
import time

from playwright.sync_api import sync_playwright, expect


INIT = r"""(() => {
  const NativeWorker = globalThis.Worker;
  globalThis.__pswbRetention = {created: 0, hold: false, held: []};
  const bootMetadata = event => {
    const python = event.data?.[2]?.python;
    if (typeof python === 'string') globalThis.__pswbRetention.python = python;
  };
  globalThis.Worker = new Proxy(NativeWorker, {
    construct(target, args) {
      const worker = Reflect.construct(target, args);
      Object.defineProperty(worker, '__pswbRetentionWorker', {
        value: ++globalThis.__pswbRetention.created
      });
      worker.addEventListener('message', bootMetadata, {once: true});
      if (globalThis.__pswbRetention.hold) {
        worker.__retentionNegativeBuffer = new Uint8Array(4 * 1024 * 1024);
        worker.__retentionNegativeBuffer.fill(77);
        worker.__retentionNegativeArray = new Array(131072).fill(73);
        globalThis.__pswbRetention.held.push(worker);
      }
      return worker;
    }
  });
})();"""


def json_write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def fixture(repo):
    """Read exact recovery fixture constants, without importing the whole test suite."""
    tree = ast.parse((repo / 'tests/integration/pages_browser.py').read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'PylabRecoveryBrowserTests')
    result = {}
    for n in cls.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            if n.targets[0].id in {'RUNTIME', 'LAB', 'RENDERER_OPTIONS'}:
                result[n.targets[0].id] = ast.literal_eval(n.value)
    return result


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class WorkerCDP:
    """Public CDP non-flat session transport, bounded to one live Worker."""
    def __init__(self, browser_cdp, page, target_id):
        self.cdp, self.page = browser_cdp, page
        self.session = self.cdp.send('Target.attachToTarget', {'targetId': target_id, 'flatten': False})['sessionId']
        self.counter = 0
        self.messages = {}
        self.listener = self._received
        self.cdp.on('Target.receivedMessageFromTarget', self.listener)

    def _received(self, event):
        if event['sessionId'] == self.session:
            payload = json.loads(event['message'])
            if 'id' in payload:
                self.messages[payload['id']] = payload

    def send(self, method, params=None, timeout=30):
        if os.environ.get('RETENTION_DEBUG'):
            print('WORKER ' + method, flush=True)
        self.counter += 1
        number = self.counter
        self.cdp.send('Target.sendMessageToTarget', {'sessionId': self.session,
                     'message': json.dumps({'id': number, 'method': method, 'params': params or {}})})
        limit = time.monotonic() + timeout
        while number not in self.messages:
            if time.monotonic() > limit:
                raise TimeoutError(method)
            self.page.wait_for_timeout(10)
        message = self.messages.pop(number)
        if os.environ.get('RETENTION_DEBUG'):
            print('WORKER RESULT ' + json.dumps(message)[:1500], flush=True)
        if 'error' in message:
            raise RuntimeError(message['error'])
        return message.get('result', {})

    def close(self):
        try:
            self.cdp.send('Target.detachFromTarget', {'sessionId': self.session})
        finally:
            self.cdp.remove_listener('Target.receivedMessageFromTarget', self.listener)
            self.messages.clear()

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        try:
            self.close()
        except Exception:
            if error is None:
                raise


def parse_snapshot(path):
    """Find marked Worker wrappers and strong paths, without creating remote handles."""
    data = json.loads(path.read_text())
    meta, strings = data['snapshot']['meta'], data['strings']
    nodes, edges = data['nodes'], data['edges']
    nf, ef = meta['node_fields'], meta['edge_fields']
    width, ew = len(nf), len(ef)
    ntype, nname, nsize, ncount = (nf.index(k) for k in ('type', 'name', 'self_size', 'edge_count'))
    etype, ename, eto = (ef.index(k) for k in ('type', 'name_or_index', 'to_node'))
    types, edge_types = meta['node_types'][ntype], meta['edge_types'][etype]
    count = len(nodes) // width
    offsets = [0] * (count + 1)
    marked = []
    named_workers = []
    cur = 0
    for node in range(count):
        base = node * width
        offsets[node] = cur
        kind = types[nodes[base + ntype]]
        name = strings[nodes[base + nname]]
        if kind in ('object', 'native') and 'Worker' in name:
            named_workers.append({'index': node, 'type': kind, 'name': name, 'self_size': nodes[base + nsize]})
        for k in range(nodes[base + ncount]):
            eb = cur + k * ew
            if edge_types[edges[eb + etype]] == 'property' and strings[edges[eb + ename]] == '__pswbRetentionWorker':
                marked.append(node)
        cur += nodes[base + ncount] * ew
    offsets[count] = cur
    parents = [-1] * count
    parent_edge = [-1] * count
    parents[0] = 0
    todo = deque([0])
    remaining = set(marked)
    while todo and remaining:
        node = todo.popleft()
        for eb in range(offsets[node], offsets[node + 1], ew):
            if edge_types[edges[eb + etype]] == 'weak':
                continue
            dest = edges[eb + eto] // width
            if parents[dest] != -1:
                continue
            parents[dest], parent_edge[dest] = node, eb
            remaining.discard(dest)
            todo.append(dest)
    paths = []
    for target in marked:
        chain, at = [], target
        while at != 0 and parents[at] != -1:
            eb = parent_edge[at]
            kind = edge_types[edges[eb + etype]]
            name = edges[eb + ename] if kind in ('element', 'hidden') else strings[edges[eb + ename]]
            chain.append({'node': strings[nodes[at * width + nname]], 'via': str(name), 'edge_type': kind})
            at = parents[at]
        paths.append({'node_index': target, 'strong_path_found': at == 0, 'path_from_root': list(reversed(chain))})
    return {'file': path.name, 'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'node_count': count, 'marked_worker_wrappers': len(marked), 'marked_worker_paths': paths,
            'worker_named_nodes': named_workers}


class Probe:
    def __init__(self, args):
        self.args = args
        self.output = args.output
        self.output.mkdir(parents=True, exist_ok=True)
        self.started = time.monotonic()
        self.result = {'schema': 'pswb-retention-probe/1', 'started_utc': datetime.now(timezone.utc).isoformat(),
                       'probe_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       'host_python': sys.version, 'playwright_version': importlib.metadata.version('playwright'),
                       'source_sha': subprocess.check_output(['git', '-C', str(args.repo), 'rev-parse', 'HEAD'], text=True).strip(),
                       'conditions': {'warmup_cycles': args.warmup, 'measured_cycles': args.cycles, 'checkpoint_interval': args.checkpoint,
                                      'run_seconds_per_cycle': args.seconds, 'pylab_interval_ms': 100,
                                      'stop_paths': ['synthetic-pagehide', 'python-load-error', 'worker-uncaught-error'],
                                      'gc': 'HeapProfiler.collectGarbage twice, 50 ms apart; no remote object handles retained',
                                      'memory_units': 'bytes', 'negative_control_workers': args.negative},
                       'cycles': [], 'checkpoints': [], 'snapshots': [], 'errors': []}
        self.result['threshold_policy'] = {
            'decided_before_full_run': True,
            'page_js_growth_bytes': 'max(2097152, 8 * last_three_warmup_usedSize_span)',
            'page_backing_growth_bytes': 262144,
            'page_embedder_growth_bytes': 1048576,
            'worker_js_span_bytes': 1048576,
            'worker_backing_span_bytes': 262144,
            'wasm_capacity': 'identical positive byteLength for each sampled fresh Worker',
            'stopped_targets_and_marked_wrappers': 0,
            'stopped_listeners': 'equal to warmed baseline',
            'stopped_dom_nodes_growth': 8,
            'negative_backing_delta': 'N * 4194304 bytes, with 65536 bytes downward tolerance',
            'negative_js_delta': 'at least N * 409600 bytes (each Smi array uses approximately 524288 bytes)',
            'negative_released_js_growth_max_bytes': 524288,
            'negative_released_backing_growth_max_bytes': 65536,
            'rationale': ('Three-cycle calibration observed 169476 bytes page JS growth, invariant 102 stopped listeners, '
                          '30 MiB fresh Worker Wasm capacity and a +4194239-byte 4 MiB negative control. '
                          'Budgets are conservative regression envelopes above calibration noise, not statistical proof '
                          'or a declaration that smaller retained growth is safe. All trends remain reported.')}
        self.events = {'created': [], 'destroyed': []}

    def flush(self):
        self.result['elapsed_seconds'] = round(time.monotonic() - self.started, 3)
        self.result['worker_target_events'] = self.events
        json_write(self.output / 'results.json', self.result)

    def workers(self):
        return [t for t in self.bcdp.send('Target.getTargets')['targetInfos'] if t['type'] == 'worker']

    def wait_workers(self, expected):
        until = time.monotonic() + 10
        while True:
            targets = self.workers()
            if len(targets) == expected:
                return targets
            if time.monotonic() > until:
                raise AssertionError({'expected_worker_targets': expected, 'targets': targets})
            self.page.wait_for_timeout(20)

    def gc(self, cdp):
        cdp.send('HeapProfiler.collectGarbage')
        self.page.wait_for_timeout(50)
        cdp.send('HeapProfiler.collectGarbage')

    def worker_measure(self):
        target = self.wait_workers(1)[0]
        with WorkerCDP(self.bcdp, self.page, target['targetId']) as worker:
            sample = worker.send('Runtime.evaluate', {'expression': 'globalThis.__pswbWasmBytes', 'returnByValue': True})
            wasm = sample['result']['value']
            assert isinstance(wasm, int) and wasm > 0, sample
            self.gc(worker)
            heap = worker.send('Runtime.getHeapUsage')
            isolate = worker.send('Runtime.getIsolateId')['id']
        return {'target_id': target['targetId'], 'isolate_id': isolate, 'heap': heap, 'wasm_memory_byte_length': wasm}

    def point(self, label, cycle, *, active=False):
        worker = self.worker_measure() if active else None
        self.gc(self.pcdp)
        data = {'label': label, 'cycle': cycle, 'elapsed_seconds': round(time.monotonic() - self.started, 3),
                'page_heap': self.pcdp.send('Runtime.getHeapUsage'),
                'dom': self.pcdp.send('Memory.getDOMCounters'),
                'live_worker_target_count': len(self.workers()),
                'page_state': self.page.evaluate("""() => ({created: __pswbRetention.created, held: __pswbRetention.held.length,
                    ready: document.querySelector('[data-ui-pylab]').dataset.pylabReady ?? null,
                    busy: document.querySelector('[data-ui-pylab]').getAttribute('aria-busy'),
                    status: document.querySelector('[data-pylab-status]').textContent,
                    step_disabled: document.querySelector('[data-pylab-step]').disabled,
                    run_disabled: document.querySelector('[data-pylab-run]').disabled})"""), 'worker': worker}
        assert data['live_worker_target_count'] == (1 if active else 0), data
        self.result['checkpoints'].append(data)
        self.flush()
        return data

    def snapshot(self, name):
        self.gc(self.pcdp)
        path = self.output / f'{name}.heapsnapshot'
        with path.open('w', encoding='utf-8') as stream:
            listener = lambda event: stream.write(event['chunk'])
            self.pcdp.on('HeapProfiler.addHeapSnapshotChunk', listener)
            try:
                self.pcdp.send('HeapProfiler.takeHeapSnapshot', {'reportProgress': False})
            finally:
                self.pcdp.remove_listener('HeapProfiler.addHeapSnapshotChunk', listener)
        info = parse_snapshot(path)
        self.result['snapshots'].append(info)
        self.flush()
        print(json.dumps({'snapshot': name, 'marked_worker_wrappers': info['marked_worker_wrappers']}), flush=True)
        return info

    def apply(self):
        self.page.locator('[data-pylab-text]').fill('valid')
        self.page.locator('[data-pylab-load]').click()
        self.ready()

    def ready(self):
        expect(self.page.locator('[data-ui-pylab]')).to_have_attribute('data-pylab-ready', 'true', timeout=60_000)
        expect(self.page.locator('[data-ui-pylab]')).to_have_attribute('aria-busy', 'false')
        expect(self.page.locator('[data-pylab-status]')).to_have_text('tick 0: valid')
        expect(self.page.locator('[data-pylab-figures] .point')).to_have_count(1)
        self.wait_workers(1)

    def run_ticks(self, seconds):
        self.page.locator('[data-pylab-step]').click()
        expect(self.page.locator('[data-pylab-status]')).to_have_text('tick 1: valid')
        self.page.locator('[data-pylab-run]').click()
        self.page.wait_for_timeout(seconds * 1000)
        self.page.locator('[data-pylab-run]').click()
        expect(self.page.locator('[data-ui-pylab]')).to_have_attribute('aria-busy', 'false')
        status = self.page.locator('[data-pylab-status]').text_content()
        ticks = int(status.split(':')[0].split()[1])
        assert ticks >= 2, status
        self.page.wait_for_function("""n => document.querySelector('[data-pylab-figures] > div').data[0].y[0] === n""", arg=ticks)
        return ticks

    def stop(self, mode):
        if mode == 'synthetic-pagehide':
            self.page.evaluate("dispatchEvent(new PageTransitionEvent('pagehide', {persisted: false}))")
        elif mode == 'python-load-error':
            self.page.locator('[data-pylab-text]').fill('invalid')
            self.page.locator('[data-pylab-load]').click()
            expect(self.page.locator('[data-pylab-status]')).to_contain_text('initial definition rejected')
        elif mode == 'worker-uncaught-error':
            target = self.wait_workers(1)[0]
            with WorkerCDP(self.bcdp, self.page, target['targetId']) as worker:
                worker.send('Runtime.evaluate', {'expression': "setTimeout(() => { throw new Error('RETENTION_EXPECTED_WORKER_FAULT') }, 100); void 0",
                                                'returnByValue': True})
            expect(self.page.locator('[data-pylab-status]')).to_contain_text('RETENTION_EXPECTED_WORKER_FAULT')
        else:
            raise ValueError(mode)
        expect(self.page.locator('[data-ui-pylab][data-pylab-ready]')).to_have_count(0)
        expect(self.page.locator('[data-ui-pylab]')).to_have_attribute('aria-busy', 'false')
        expect(self.page.locator('[data-pylab-step]')).to_be_disabled()
        expect(self.page.locator('[data-pylab-run]')).to_be_disabled()
        self.wait_workers(0)

    def cycle(self, number, *, warmup=False, initial=False, seconds=None):
        start = time.monotonic()
        if not initial:
            self.apply()
        ticks = self.run_ticks(self.args.seconds if seconds is None else seconds)
        mode = self.result['conditions']['stop_paths'][(number - 1) % 3]
        sample = not warmup and number % self.args.checkpoint == 0
        if sample:
            self.point('active', number, active=True)
        self.stop(mode)
        if warmup:
            self.point('warmup-stopped', number)
        elif sample:
            self.point('stopped', number)
        row = {'cycle': number, 'warmup': warmup, 'stop_path': mode, 'ticks': ticks,
               'elapsed_seconds': round(time.monotonic() - start, 3), 'worker_targets_after_stop': len(self.workers())}
        self.result['cycles'].append(row)
        self.flush()
        print(json.dumps(row), flush=True)

    def verify(self):
        points = self.result['checkpoints']
        baseline = next(p for p in points if p['label'] == 'baseline-stopped')
        stopped = [p for p in points if p['label'] == 'stopped']
        active = [p for p in points if p['label'] == 'active']
        warmup = [p['page_heap']['usedSize'] for p in points if p['label'] == 'warmup-stopped'][-3:]
        span = max(warmup) - min(warmup)
        budget = max(2 * 1024 * 1024, 8 * span)
        before, held, released = (next(p for p in points if p['label'] == label) for label in
                                  ('before-negative', 'negative-held', 'negative-released'))
        n = self.args.negative
        checks = {}
        checks['normal_no_live_workers_after_stop'] = all(p['live_worker_target_count'] == 0 for p in stopped)
        checks['normal_page_js_growth_bound'] = max(p['page_heap']['usedSize'] for p in stopped) - baseline['page_heap']['usedSize'] <= budget
        checks['normal_page_backing_growth_bound'] = max(p['page_heap']['backingStorageSize'] for p in stopped) - baseline['page_heap']['backingStorageSize'] <= 262144
        checks['normal_page_embedder_growth_bound'] = max(p['page_heap']['embedderHeapUsedSize'] for p in stopped) - baseline['page_heap']['embedderHeapUsedSize'] <= 1048576
        checks['normal_document_count'] = all(p['dom']['documents'] == 1 for p in stopped)
        checks['normal_stopped_listener_count'] = all(p['dom']['jsEventListeners'] == baseline['dom']['jsEventListeners'] for p in stopped)
        checks['normal_dom_nodes_bound'] = all(p['dom']['nodes'] <= baseline['dom']['nodes'] + 8 for p in stopped)
        for name, bound in [('usedSize', 1048576), ('backingStorageSize', 262144)]:
            values = [p['worker']['heap'][name] for p in active]
            checks['fresh_worker_' + name + '_span_bound'] = max(values) - min(values) <= bound
        wasm = [p['worker']['wasm_memory_byte_length'] for p in active]
        checks['fresh_worker_wasm_capacity_invariant'] = all(v == wasm[0] and v > 0 for v in wasm)
        checks['fresh_worker_isolates_are_distinct'] = len({p['worker']['isolate_id'] for p in active}) == len(active)
        checks['negative_backing_detected'] = held['page_heap']['backingStorageSize'] - before['page_heap']['backingStorageSize'] >= n * 4194304 - 65536
        checks['negative_js_detected'] = held['page_heap']['usedSize'] - before['page_heap']['usedSize'] >= n * 409600
        checks['negative_js_released'] = held['page_heap']['usedSize'] - released['page_heap']['usedSize'] >= n * 409600
        checks['negative_backing_released'] = held['page_heap']['backingStorageSize'] - released['page_heap']['backingStorageSize'] >= n * 4194304 - 65536
        checks['released_near_precontrol_js'] = released['page_heap']['usedSize'] - before['page_heap']['usedSize'] <= 524288
        checks['released_near_precontrol_backing'] = released['page_heap']['backingStorageSize'] - before['page_heap']['backingStorageSize'] <= 65536
        x = [0] + [p['cycle'] for p in stopped]
        y = [baseline['page_heap']['usedSize']] + [p['page_heap']['usedSize'] for p in stopped]
        xm, ym = statistics.mean(x), statistics.mean(y)
        slope = sum((a-xm)*(b-ym) for a,b in zip(x,y)) / sum((a-xm)**2 for a in x)
        self.result['verification'] = {'checks': checks, 'warmup_usedSize_span': span, 'page_js_growth_budget': budget,
                                       'stopped_page_js_growth': y[-1] - y[0], 'stopped_page_js_ols_bytes_per_cycle': slope,
                                       'all_passed': all(checks.values())}
        self.flush()
        assert all(checks.values()), self.result['verification']

    def execute(self):
        config = fixture(self.args.repo)
        sys.path.insert(0, str(self.args.repo))
        import pysaiyanweboo as ui
        website = self.output / 'fixture'
        website.mkdir(exist_ok=True)
        document = ui.component_document('pylab', sources='python.json', module='lab', pyodide=config['RUNTIME'],
                                        renderer='./plotly.min.mjs', renderer_options=config['RENDERER_OPTIONS'],
                                        presets=[{'label': 'Recovery', 'text': 'valid'}], interval_ms=100)
        renderer = self.args.repo / 'build/browser-modules/plotly.min.mjs'
        (website / 'plotly.min.mjs').write_bytes(renderer.read_bytes())
        (website / 'lab.html').write_text(document, encoding='utf-8')
        # Version-scoped measurement only: public fixture behavior is unchanged.
        # A scalar copy of the real Emscripten heap length avoids holding a
        # WebAssembly.Memory/ArrayBuffer/PyProxy through a debugger remote handle.
        # Runtime.queryObjects(WebAssembly.Memory.prototype) crashed the 153
        # headless-shell renderer during calibration, so do not use it here.
        lab = config['LAB'] + '''
_retention_original_view = view
def view(*args):
    from js import globalThis
    import pyodide_js
    globalThis.__pswbWasmBytes = pyodide_js._module.HEAP8.buffer.byteLength
    return _retention_original_view(*args)
'''
        json_write(website / 'python.json', {'lab.py': lab})
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(website)))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.result['assets'] = {str(p.relative_to(self.args.mirror)): {'bytes': p.stat().st_size,
                                'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                                for p in self.args.mirror.rglob('*') if p.is_file()} if self.args.mirror else {}
        self.result['runtime_url'] = config['RUNTIME']
        self.result['renderer_sha256'] = hashlib.sha256(renderer.read_bytes()).hexdigest()
        self.result['fixture_original_sha256'] = hashlib.sha256(config['LAB'].encode()).hexdigest()
        self.result['wasm_measurement'] = 'Test-only view wrapper copies pyodide_js._module.HEAP8.buffer.byteLength to Worker global scalar; CDP returns it by value'
        requests = {}
        types = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm'}

        def record_asset(url):
            if url.split('?')[0] == f'http://127.0.0.1:{server.server_port}/plotly.min.mjs':
                relative = Path('plotly.min.mjs')
            elif url.startswith(config['RUNTIME']):
                relative = Path('pyodide') / url.removeprefix(config['RUNTIME']).split('?')[0]
            else:
                return None
            requests[str(relative)] = requests.get(str(relative), 0) + 1
            return relative

        def asset(route):
            relative = record_asset(route.request.url)
            if relative is None:
                return route.abort('blockedbyclient')
            return route.fulfill(path=str(self.args.mirror / relative), content_type=types.get(relative.suffix, 'application/octet-stream'),
                                 headers={'Access-Control-Allow-Origin': '*'})

        try:
            with sync_playwright() as pw:
                browser = ui.launch_chromium(pw, chrome=str(self.args.chrome) if self.args.chrome else None)
                self.result['browser_version'] = browser.version
                self.bcdp = browser.new_browser_cdp_session()
                self.result['protocol_browser'] = self.bcdp.send('Browser.getVersion')
                self.bcdp.on('Target.targetCreated', lambda e: self.events['created'].append(e['targetInfo']['targetId']) if e['targetInfo']['type'] == 'worker' else None)
                self.bcdp.on('Target.targetDestroyed', lambda e: self.events['destroyed'].append(e['targetId']) if e['targetId'] in self.events['created'] else None)
                self.bcdp.send('Target.setDiscoverTargets', {'discover': True})
                context = browser.new_context(viewport={'width': 640, 'height': 960})
                if self.args.mirror:
                    context.route('https://**/*', asset)
                    context.on('request', lambda request: record_asset(request.url)
                               if request.url.startswith('http://127.0.0.1:') else None)
                else:
                    # Routing disables Chromium's HTTP cache. Keep ordinary CDN
                    # caching during a soak; count requests without retaining them.
                    context.on('request', lambda request: record_asset(request.url))
                context.add_init_script(INIT)
                self.page = context.new_page()
                self.page.on('pageerror', lambda e: self.result['errors'].append(str(e)))
                self.pcdp = context.new_cdp_session(self.page)
                self.page.goto(f'http://127.0.0.1:{server.server_port}/lab.html')
                self.ready()
                self.result['plotly_version'] = self.page.evaluate('import("./plotly.min.mjs").then(module => module.default.version)')
                assert self.page.evaluate('typeof globalThis.Plotly') == 'undefined'
                self.result['runtime_python'] = self.page.evaluate('__pswbRetention.python')
                self.page.locator('details').filter(has=self.page.locator('[data-pylab-load]')).locator('summary').click()
                for n in range(1, self.args.warmup + 1):
                    self.cycle(n, warmup=True, initial=n == 1)
                self.point('baseline-stopped', 0)
                baseline = self.snapshot('baseline-stopped')
                assert baseline['marked_worker_wrappers'] == 0, baseline
                for n in range(1, self.args.cycles + 1):
                    self.cycle(n)
                final = self.snapshot('final-stopped')
                assert final['marked_worker_wrappers'] == 0, final
                self.point('before-negative', self.args.cycles)
                self.page.evaluate('__pswbRetention.hold = true')
                for n in range(self.args.negative):
                    self.apply()
                    self.run_ticks(0.3)
                    self.stop('synthetic-pagehide')
                self.page.evaluate('__pswbRetention.hold = false')
                negative = self.point('negative-held', self.args.cycles)
                held = self.snapshot('negative-held')
                assert held['marked_worker_wrappers'] == self.args.negative, held
                assert all(p['strong_path_found'] for p in held['marked_worker_paths']), held
                self.page.evaluate('__pswbRetention.held.length = 0')
                self.point('negative-released', self.args.cycles)
                released = self.snapshot('negative-released')
                assert released['marked_worker_wrappers'] == 0, released
                self.result['network_requests'] = requests
                self.result['unexpected_page_errors'] = [e for e in self.result['errors'] if 'RETENTION_EXPECTED_WORKER_FAULT' not in e]
                assert not self.result['unexpected_page_errors'], self.result['unexpected_page_errors']
                self.verify()
                self.result['completed'] = True
                self.flush()
                browser.close()
        except BaseException as error:
            self.result['failure'] = repr(error)
            self.flush()
            raise
        finally:
            server.shutdown()
            server.server_close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--mirror', type=Path, default=os.environ.get('CHAT_MIRROR'))
    parser.add_argument('--chrome', type=Path, default=os.environ.get('PSWB_CHROME'))
    parser.add_argument('--output', type=Path, default=Path('build/gradio-dom/pylab/retention'))
    parser.add_argument('--warmup', type=int, default=6)
    parser.add_argument('--cycles', type=int, default=60)
    parser.add_argument('--checkpoint', type=int, default=5)
    parser.add_argument('--seconds', type=float, default=5)
    parser.add_argument('--negative', type=int, default=3)
    args = parser.parse_args()
    if args.warmup < 1 or args.cycles < 1 or args.checkpoint < 1 or args.negative < 1 or args.seconds < 0.2:
        parser.error('positive counts and at least 0.2 seconds dwell are required')
    if args.cycles % args.checkpoint:
        parser.error('cycles must be a multiple of checkpoint so the final stop is sampled')
    Probe(args).execute()


if __name__ == '__main__':
    main()
