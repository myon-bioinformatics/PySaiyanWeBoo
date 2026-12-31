"""🚢 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): its locked bytes, and scripts."""
import unittest
from pathlib import Path

from support import fleet
from pswlib import btk_adapters as btkadapterlib  # #710: split out of pysaiyanweboo.py

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = {"vendor/fleet_check.py", "vendor/cli_args.py"}  # 🔁 locked destinations; they follow main


class VendorLock(unittest.TestCase):
    def test_fleet_check_is_the_accepted_parent_commit(self):
        fleet.check_lock(ROOT)

    def test_ci_and_tests_share_one_locked_cli_provider(self):
        import runpy
        import sys
        from support import cli_args
        from scripts import ci_checks, pswb_support

        self.assertIs(ci_checks._cli_args, cli_args)
        self.assertIs(pswb_support._load_cli_args(), cli_args)
        self.assertIs(runpy.run_path(str(ROOT / "scripts/ci_checks.py"))["_cli_args"], cli_args)
        self.assertEqual(Path(cli_args.__file__).resolve(), ROOT / "vendor/cli_args.py")
        self.assertIs(cli_args.load_vendored("pysaiyanweboo_vendor_fleet_check",
                                            ROOT / "vendor/fleet_check.py"), fleet)
        self.assertNotIn("pswb_ci_cli_args", sys.modules)
        self.assertNotIn("_pswb_ci_gh_identity", sys.modules)

    def test_bootstrap_rejects_wrong_source(self):
        import sys
        from types import ModuleType
        from unittest.mock import patch
        from scripts import pswb_support

        foreign = ModuleType(pswb_support._NAME)
        foreign.__file__ = str(ROOT / "not-the-provider.py")
        with patch.dict(sys.modules, {pswb_support._NAME: foreign}):
            with self.assertRaisesRegex(ImportError, "another source"):
                pswb_support._load_cli_args()
        self.assertIs(pswb_support._load_cli_args(), pswb_support.cli_args)

    def test_ci_entry_needs_no_ui_runtime_in_sparse_checkout(self):
        import shutil
        import sys
        from tempfile import TemporaryDirectory
        from support import cli_args

        with TemporaryDirectory(prefix="pswb isolated ") as folder:
            root = Path(folder) / "移設 コード"
            for name in ("scripts/ci_checks.py", "scripts/pswb_support.py", "vendor/cli_args.py"):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)
            cwd = Path(folder) / "別 作業"
            cwd.mkdir()
            result = cli_args.run_cli(root / "scripts/ci_checks.py", "--help",
                                      python_options=("-E", "-S"), cwd=cwd, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("render-market", result.stdout)
            self.assertFalse((root / "pysaiyanweboo.py").exists())


# 🧰 Scripts: 📝 each one describes itself and ⌨️ one that reads sys.argv declares its arguments (argparse /
# cli_args). Read with ast, never run; the portfolio's script catalog reads the same facts.

class ScriptsDescribeThemselves(unittest.TestCase):
    def test_every_script_has_a_description_and_declared_arguments(self):
        fleet.check_scripts(ROOT)

    def test_no_top_level_vendor_package_imports(self):
        # 📦 vendored modules load by path under a repo-unique name (cli_args README: Loading a vendored copy)
        self.assertEqual(fleet.check_no_vendor_package_imports(ROOT), [])

    def test_pull_request_ci_stays_quick(self):
        # ⏱ push limited to branches, superseded PR runs cancelled, every job timed (fleet_check.check_ci)
        fleet.check_ci(fleet.repo_root(__file__))


class CanonicalCI(unittest.TestCase):
    def test_parity_and_actionlint_are_consolidated(self):
        workflows = ROOT / '.github/workflows'
        text = (workflows / 'ci.yml').read_text(encoding='utf-8')
        parity = text.split('\n  python-result-parity:\n', 1)[1].split('\n  changes:\n', 1)[0]
        self.assertIn('candidate-versions: "3.12"', parity)
        self.assertIn('compare-python-results@main', parity)
        lint = text.split('\n  actionlint:\n', 1)[1].split('\n  failure-identity:\n', 1)[0]
        self.assertIn("needs.changes.result != 'success'", lint)
        self.assertIn("needs.changes.outputs.workflow_changed != 'false'", lint)
        self.assertIn('reusable-actionlint.yml@main', lint)
        self.assertIn('enforce-rfp: true', lint)
        self.assertIn('run: python -S scripts/ci_checks.py render-market', text)
        self.assertNotIn('path: .ci-tools/gh-identity', text)
        self.assertIn('vendor/gh_identity.py repo-metadata --repository', text)
        self.assertNotIn('repo-metadata --format v1', text)
        self.assertIn('vendor/gh_identity.py tooling', text)
        self.assertNotIn('fetch() {', text)
        self.assertFalse((workflows / 'auth-contract.yml').exists())
        smoke = (workflows / 'ui-smoke.yml').read_text(encoding='utf-8')
        for command in ('capture-ui', 'seal-ui', 'check-ui', 'probe-ui'):
            self.assertIn('scripts/ci_checks.py ' + command, smoke)
        self.assertIn('uv run --locked --only-group world-test python scripts/ci_checks.py capture-ui', smoke)
        self.assertNotIn('npm ci', smoke)
        self.assertNotIn('check_visual_regression.py', smoke)
        self.assertIn('path: screenshot-evidence/pswb-*.png', smoke)
        for retired in ('package.json', 'package-lock.json', 'tools/check_visual_regression.py',
                        'tools/layout_presets.py', 'docs/flutter-migration-inventory.json',
                        'tests/fixtures/mock_auth_contract.json', 'tests/integration/hosted_modules_browser.py',
                        'tests/test_mock_auth.py', 'docs/local-auth-migration.md',
                        'docs/collection-filtering.md', 'tests/fixtures/collection_filter_cases.json',
                        'tests/integration/pylab_bfcache.py', 'tests/integration/pylab_retention.py',
                        'docs/pylab-lifecycle.md', 'tests/fixtures/contract_golden.json',
                        'tests/fixtures/pattern_golden.json', 'tests/fixtures/screens_asset.json',
                        'tests/fixtures/screen_text_golden.json', 'tests/fixtures/pattern_assets.json',
                        'tests/fixtures/numbered_routes.toml', 'pswlib/junit_history.py',
                        'tests/fixtures/base64_bridge_cases.json'):
            self.assertFalse((ROOT / retired).exists(), retired)
        studio = (workflows / 'successor-studios.yml').read_text(encoding='utf-8')
        self.assertIn('nano_apt.py --list ci/apt-audio.txt --install --strict', studio)
        self.assertIn('pactl load-module module-native-protocol-tcp listen=127.0.0.1', studio)
        self.assertIn('build-audio:', studio)
        self.assertIn('needs: build-audio', studio)
        self.assertNotIn('build/repeat/vendor', studio)
        # The normal pytest lane owns non-browser successor checks; browser lanes
        # only exercise their own acceptance suite.
        self.assertIn('uv run --locked pytest -n auto -v', text)
        self.assertNotIn('--group stagehand', text)
        self.assertNotIn('tests/test_flutter.py', studio)
        self.assertIn('python tests/integration/flutter_browser.py -v', studio)
        platform = (workflows / 'platform-matrix.yml').read_text(encoding='utf-8')
        self.assertIn('scripts/ci_checks.py install-playwright-deps', platform)
        # The platform fixture fetcher uses the vendored canonical GitHub reader.
        pull, push = platform.split("  pull_request:\n", 1)[1].split("  push:\n", 1)
        self.assertIn("      - 'vendor/gh_identity.py'", pull)
        self.assertIn("      - 'vendor/gh_identity.py'", push.split("  schedule:\n", 1)[0])
        for command in ('configure-webkit-apt', 'platform-tests', 'platform-probe', 'platform-report', 'follow-main-check'):
            self.assertIn('scripts/ci_checks.py ' + command, platform)
        self.assertIn('needs: [lane, report, follow-main]', platform)
        self.assertIn('needs: [changes, python-floor-page-contract, vendor-locked, tooling, actionlint, python-result-parity]', text)


    def test_render_market_checkout_requires_current_event_identity(self):
        import os
        from unittest.mock import Mock, patch
        from scripts import ci_checks

        checkout = {
            "schema": "gh-identity-checkout-tree/1",
            "repository": "myon-bioinformatics/PySaiyanWeBoo",
            "commit_sha": "1" * 40,
            "root_tree_sha": "2" * 40,
            "remote": "origin",
            "remote_reason": None,
        }
        event = {"repository": checkout["repository"], "event_sha": checkout["commit_sha"]}
        provider = Mock()
        provider.checkout_tree_identity.return_value = checkout
        provider.actions_environment_identity.return_value = event
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}, clear=True):
            self.assertEqual(ci_checks.render_market_checkout(provider), checkout)
            provider.checkout_tree_identity.assert_called_once_with(ci_checks.ROOT)
            provider.actions_environment_identity.assert_called_once_with()
            for changed in ({"event_sha": "3" * 40}, {"event_sha": None},
                            {"repository": "other/repo"}, {"repository": None}):
                with self.subTest(changed=changed):
                    provider.actions_environment_identity.return_value = dict(event, **changed)
                    with self.assertRaisesRegex(ValueError, "checkout differs"):
                        ci_checks.render_market_checkout(provider)
            provider.actions_environment_identity.return_value = event
            provider.checkout_tree_identity.return_value = dict(checkout, repository=None)
            with self.assertRaisesRegex(ValueError, "checkout differs"):
                ci_checks.render_market_checkout(provider)
        provider.actions_environment_identity.reset_mock()
        provider.checkout_tree_identity.return_value = checkout
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(ci_checks.render_market_checkout(provider), checkout)
        provider.actions_environment_identity.assert_not_called()

    def test_render_market_source_gate_rejects_mismatched_blobs(self):
        from scripts import ci_checks
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        row = ci_checks.RENDER_MARKET_FIXTURE_PINS[0]
        repo, revision, source, blob = row
        with TemporaryDirectory() as directory:
            root = Path(directory)
            provider = SimpleNamespace(
                remote_file_bytes=lambda *args: b"incorrect",
                git_blob_sha=lambda data: "0" * 40,
            )
            with self.assertRaisesRegex(ValueError, "source blob mismatch"):
                ci_checks.stage_render_sources(root, provider, pins=(row,))
            self.assertFalse((root / repo / source).exists())
            provider.git_blob_sha = lambda data: blob
            ci_checks.stage_render_sources(root, provider, pins=(row,))
            self.assertEqual((root / repo / source).read_bytes(), b"incorrect")


    def test_render_source_uses_canonical_short_retry_before_digest_check(self):
        from io import BytesIO
        from tempfile import TemporaryDirectory
        from unittest.mock import patch, MagicMock
        from urllib.error import HTTPError
        from scripts import ci_checks

        provider = ci_checks._gh_identity()
        payload = b"exact source bytes"
        row = ("example", "a" * 40, "component.py", provider.git_blob_sha(payload))
        url = "https://raw.githubusercontent.com/myon-bioinformatics/example/" + "a" * 40 + "/component.py"
        def error():
            return HTTPError(url, 503, "unavailable", {"Retry-After": "0"}, BytesIO())
        response = MagicMock()
        response.__enter__.return_value = response
        response.getcode.return_value = 200
        response.read.return_value = payload
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(provider.urllib.request, "urlopen", side_effect=[error(), response]) as get, patch.object(provider.time, "sleep") as sleep:
                ci_checks.stage_render_sources(root, provider, pins=(row,))
            self.assertEqual(get.call_count, 2)
            sleep.assert_called_once_with(0.25)
            self.assertEqual((root / "example/component.py").read_bytes(), payload)
        import base64
        for body, expected in ((payload, None), (b"wrong bytes", ValueError), (None, provider.Error)):
            with self.subTest(body=body), TemporaryDirectory() as directory:
                root = Path(directory)
                api = {"type": "file", "size": len(body or b""),
                       "sha": provider.git_blob_sha(body or b""),
                       "encoding": "base64", "content": base64.b64encode(body or b"").decode()}
                with patch.object(provider.urllib.request, "urlopen", side_effect=[error(), error(), error()]) as get, \
                     patch.object(provider.time, "sleep"), patch.object(provider, "gh_available", return_value=False), \
                     patch.object(provider, "_url", return_value=api,
                                  side_effect=provider.Error("server_error") if body is None else None) as contents:
                    if expected is None:
                        ci_checks.stage_render_sources(root, provider, pins=(row,))
                        self.assertEqual((root / "example/component.py").read_bytes(), payload)
                    else:
                        with self.assertRaises(expected):
                            ci_checks.stage_render_sources(root, provider, pins=(row,))
                        self.assertFalse((root / "example/component.py").exists())
                self.assertEqual(get.call_count, 3)
                contents.assert_called_once()
                self.assertEqual(contents.call_args.args[1],
                                 "repos/myon-bioinformatics/example/contents/component.py?ref=" + row[1])

    def test_render_source_definition_is_verified_and_host_is_not_fetched(self):
        import hashlib
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
        from ironlib.json_structure import dump_toon
        from scripts import ci_checks

        def blob_sha(data):
            return hashlib.sha1(f"blob {len(data)}\0".encode() + data,
                                usedforsecurity=False).hexdigest()

        source = {
            "schema": "makimono-render-sources/1",
            "providers": {
                "markdown": {"placement": "source", "repository": "myon-bioinformatics/markdown",
                             "commit": "1" * 40,
                             "files": [{"path": "markdown.py", "blob_sha": "2" * 40}]},
                "mathml": {"placement": "host", "repository": "myon-bioinformatics/PySaiyanWeBoo"},
            },
            "recipes": {"rich-markdown": {"required": ["markdown", "mathml"], "optional": []}},
        }
        data = dump_toon(source).encode()
        calls = []
        def fetch(*args):
            calls.append(args)
            return data
        provider = SimpleNamespace(remote_file_bytes=fetch, git_blob_sha=blob_sha)
        repository, revision, path, _ = ci_checks.RENDER_SOURCE_DEFINITION
        with patch.object(ci_checks, "RENDER_SOURCE_DEFINITION",
                          (repository, revision, path, blob_sha(data))):
            pins = ci_checks.render_market_pins(provider)
            self.assertEqual(pins[0], ("markdown", "1" * 40, "markdown.py", "2" * 40))
            self.assertEqual(calls, [(repository, path, revision)])
            self.assertFalse(any(row[0] == "PySaiyanWeBoo" for row in pins))
            dom, = (row for row in json.loads((ROOT / "vendor.lock.json").read_text())["files"]
                    if row["destination"] == "vendor/blueprobe.py")
            self.assertEqual([row for row in pins if row[0] == "BlueProbe"], [
                ("BlueProbe", dom["commit"], dom["source"], dom["blob_sha"])])
            data += b" "
            with self.assertRaisesRegex(ValueError, "definition blob mismatch"):
                ci_checks.render_market_pins(provider)

    def test_platform_adapter_set_and_declared_test_selection(self):
        from scripts import ci_checks
        import pysaiyanweboo as ui
        from unittest.mock import patch
        from types import SimpleNamespace

        adapters = ci_checks.platform_adapter_document()
        self.assertEqual(adapters["schema"], "btk-platform-adapters/1")
        self.assertEqual(adapters["adapters"], {name: btkadapterlib.btk_adapter(name) for name in sorted(btkadapterlib.BTK_ADAPTERS)})
        with patch.dict(ci_checks.os.environ, {"TESTS": "ImageStudioBrowserTests GifBrowserTests"}):
            with patch.object(
                ci_checks._cli_args,
                "run_command",
                return_value=ci_checks._cli_args.CommandResult((), 7, "", "", True),
            ) as run:
                self.assertEqual(ci_checks.platform_tests(), 7)
                self.assertEqual(sorted(call.args[0].argv[-1] for call in run.call_args_list), [
                    "tests.integration.pages_browser.GifBrowserTests", "tests.integration.pages_browser.ImageStudioBrowserTests"])
        # A stand-alone chrome class needs the same verified Markdown source
        # but does not need the unrelated RenderMarket providers.
        pins = (("markdown", "1" * 40, "markdown.py", "2" * 40),
                ("ascii_artist", "3" * 40, "ascii_artist.py", "4" * 40),
                ("toon-format/toon-python", "5" * 40, "src/toon_format/__init__.py", "6" * 40))
        provider = object()
        with patch.dict(ci_checks.os.environ, {"TESTS": "SiteChromeBrowserTests"}):
            with patch.object(ci_checks, "_gh_identity", return_value=provider),                  patch.object(ci_checks, "render_market_pins", return_value=pins),                  patch.object(ci_checks, "stage_render_sources") as stage,                  patch.object(ci_checks._cli_args, "run_command",
                              return_value=ci_checks._cli_args.CommandResult((), 0, "", "", True)) as run:
                self.assertEqual(ci_checks.platform_tests(), 0)
                self.assertEqual(stage.call_args.args[1], provider)
                self.assertEqual(stage.call_args.kwargs["pins"], (pins[0],))
                self.assertEqual(run.call_args.kwargs["env"]["RENDER_MARKET_SOURCE_ROOT"],
                                 str(stage.call_args.args[0]))
                self.assertEqual(run.call_args.args[0].argv[-1],
                                 "tests.integration.pages_browser.SiteChromeBrowserTests")
        with patch.dict(ci_checks.os.environ, {"TESTS": "--help"}):
            with self.assertRaises(ValueError):
                ci_checks.platform_tests()

    def test_capture_ui_uses_python_playwright_and_shared_server(self):
        import sys
        from contextlib import contextmanager
        from tempfile import TemporaryDirectory
        from types import ModuleType
        from unittest.mock import patch
        from scripts import ci_checks

        visits = []

        class FakePage:
            def __init__(self, viewport):
                self.viewport = viewport
                self.closed = False

            def goto(self, url, *, wait_until=None):
                self.url = url
                self.wait_until = wait_until

            def screenshot(self, *, path):
                visits.append((self.viewport, self.url, self.wait_until, path))

            def close(self):
                self.closed = True

        class FakeBrowser:
            def __init__(self):
                self.pages = []
                self.closed = False

            def new_page(self, *, viewport):
                page = FakePage(viewport)
                self.pages.append(page)
                return page

            def close(self):
                self.closed = True

        browser = FakeBrowser()

        @contextmanager
        def fake_playwright():
            class PW:
                class chromium:
                    @staticmethod
                    def launch():
                        return browser

            yield PW()

        @contextmanager
        def fake_serve(directory, *, port=8000):
            self.assertEqual(directory, ci_checks.ROOT / "build/site")
            self.assertEqual(port, 8000)
            yield "http://127.0.0.1:8000"

        fake_btk = ModuleType("btk")
        fake_btk.serve_static = fake_serve
        fake_pw_pkg = ModuleType("playwright")
        fake_pw_sync = ModuleType("playwright.sync_api")
        fake_pw_sync.sync_playwright = fake_playwright
        fake_pw_pkg.sync_api = fake_pw_sync

        with TemporaryDirectory() as directory:
            evidence = Path(directory) / "screenshot-evidence"
            with patch.object(ci_checks, "UI_EVIDENCE", evidence), patch.dict(
                sys.modules,
                {"btk": fake_btk, "playwright": fake_pw_pkg, "playwright.sync_api": fake_pw_sync},
            ):
                ci_checks.capture_ui()
            self.assertTrue(evidence.is_dir())
            self.assertTrue(browser.closed)
            self.assertTrue(all(page.closed for page in browser.pages))
            self.assertEqual(
                visits,
                [
                    (
                        {"width": int(vp.split(",")[0]), "height": int(vp.split(",")[1])},
                        "http://127.0.0.1:8000/" + route,
                        "load",
                        str(evidence / name),
                    )
                    for route, name, vp in ci_checks.UI_CAPTURES
                ],
            )
