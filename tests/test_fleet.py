"""🚢 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): its locked bytes, and scripts."""
import unittest
from pathlib import Path

from support import fleet

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = {"vendor/fleet_check.py", "vendor/cli_args.py"}  # 🔁 locked destinations; they follow main


class VendorLock(unittest.TestCase):
    def test_fleet_check_is_the_accepted_parent_commit(self):
        fleet.check_lock(ROOT)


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
        self.assertFalse((workflows / 'python-result-parity.yml').exists())
        self.assertFalse((workflows / 'actionlint.yml').exists())
        text = (workflows / 'ci.yml').read_text(encoding='utf-8')
        parity = text.split('\n  python-result-parity:\n', 1)[1].split('\n  changes:\n', 1)[0]
        self.assertIn('candidate-versions: "3.12"', parity)
        self.assertIn('compare-python-results@main', parity)
        lint = text.split('\n  actionlint:\n', 1)[1].split('\n  failure-identity:\n', 1)[0]
        self.assertIn("needs.changes.result != 'success'", lint)
        self.assertIn("needs.changes.outputs.workflow_changed != 'false'", lint)
        self.assertIn('reusable-actionlint.yml@main', lint)
        self.assertIn('enforce-rfp: true', lint)
        self.assertIn('candidate-versions: "3.11 3.12"', text)
        self.assertIn('run: python -S scripts/ci_checks.py rich-markdown', text)
        self.assertNotIn('path: .ci-tools/gh-identity', text)
        self.assertIn('vendor/gh_identity.py repo-metadata --repository', text)
        self.assertNotIn('repo-metadata --format v1', text)
        self.assertIn('vendor/gh_identity.py tooling', text)
        self.assertFalse((ROOT / 'tools/repository_metadata.py').exists())
        self.assertNotIn('fetch() {', text)
        smoke = (workflows / 'ui-smoke.yml').read_text(encoding='utf-8')
        for command in ('capture-ui', 'seal-ui', 'check-ui', 'probe-ui'):
            self.assertIn('scripts/ci_checks.py ' + command, smoke)
        self.assertIn('path: screenshot-evidence/web-ui-*.png', smoke)
        studio = (workflows / 'successor-studios.yml').read_text(encoding='utf-8')
        self.assertIn('nano_apt.py --list ci/apt-audio.txt --install --strict', studio)
        self.assertIn('pactl load-module module-native-protocol-tcp listen=127.0.0.1', studio)
        platform = (workflows / 'platform-matrix.yml').read_text(encoding='utf-8')
        self.assertIn('scripts/ci_checks.py install-playwright-deps', platform)
        for command in ('configure-webkit-apt', 'platform-tests', 'platform-probe', 'platform-report', 'follow-main-check'):
            self.assertIn('scripts/ci_checks.py ' + command, platform)
        self.assertIn('needs: [lane, report, follow-main]', platform)
        self.assertIn('needs: [changes, python311-page-contract, vendor-locked, tooling, actionlint, python-result-parity]', text)


    def test_rich_markdown_source_gate_rejects_mismatched_blobs(self):
        from scripts import ci_checks
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        row = ci_checks.RICH_MARKDOWN_PINS[0]
        repo, revision, source, blob = row
        with TemporaryDirectory() as directory:
            root = Path(directory)
            provider = SimpleNamespace(
                public_github_raw_bytes=lambda *args: b"incorrect",
                git_blob_sha=lambda data: "0" * 40,
            )
            with self.assertRaisesRegex(ValueError, "source blob mismatch"):
                ci_checks.stage_rich_sources(root, provider, pins=(row,))
            self.assertFalse((root / repo / source).exists())
            provider.git_blob_sha = lambda data: blob
            ci_checks.stage_rich_sources(root, provider, pins=(row,))
            self.assertEqual((root / repo / source).read_bytes(), b"incorrect")


    def test_platform_adapter_set_and_declared_test_selection(self):
        from scripts import ci_checks
        import pysaiyanweboo as ui
        from unittest.mock import patch
        from types import SimpleNamespace

        adapters = ci_checks.platform_adapter_document()
        self.assertEqual(adapters["schema"], "btk-platform-adapters/1")
        self.assertEqual(adapters["adapters"], {name: ui.btk_adapter(name) for name in sorted(ui.BTK_ADAPTERS)})
        with patch.dict(ci_checks.os.environ, {"TESTS": "PhotoBrowserTests PhotoPageBrowserTests"}):
            with patch.object(
                ci_checks._cli_args,
                "run_command",
                return_value=ci_checks._cli_args.CommandResult((), 7, "", "", True),
            ) as run:
                self.assertEqual(ci_checks.platform_tests(), 7)
                self.assertEqual(list(run.call_args.args[0].argv[-2:]), [
                    "tests.integration.pages_browser.PhotoBrowserTests", "tests.integration.pages_browser.PhotoPageBrowserTests"])
        with patch.dict(ci_checks.os.environ, {"TESTS": "--help"}):
            with self.assertRaises(ValueError):
                ci_checks.platform_tests()
