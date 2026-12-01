"""Offline checks for the native dashboard. No browser or campus login needed."""
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest


WEB = Path(__file__).resolve().parent / "web"


class Markup(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.references = []
        self.assets = set()
        self.scripts = []
        self.main_count = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.append(attrs["id"])
        if tag == "main":
            self.main_count += 1
        for name in ("for", "aria-controls", "aria-labelledby", "aria-describedby"):
            self.references.extend((attrs.get(name) or "").split())
        if tag == "script" and attrs.get("src"):
            self.scripts.append((attrs["src"], "defer" in attrs))
        for name in ("src", "href"):
            value = attrs.get(name) or ""
            if value.startswith("/") and not value.startswith("//"):
                self.assets.add(value.split("?")[0].split("#")[0])


class FrontendTests(unittest.TestCase):
    def setUp(self):
        self.markup = Markup()
        self.markup.feed((WEB / "index.html").read_text(encoding="utf-8"))
        self.manifest = json.loads((WEB / "manifest.webmanifest").read_text())
        self.worker = (WEB / "sw.js").read_text()
        self.shell = set(re.findall(r"['\"](/[^'\"]+)['\"]", self.worker))

    def test_unique_ids_and_main_landmark(self):
        duplicates = [i for i, count in Counter(self.markup.ids).items() if count > 1]
        self.assertEqual(duplicates, [])
        self.assertEqual(self.markup.main_count, 1)

    def test_static_accessibility_references(self):
        missing = set(self.markup.references) - set(self.markup.ids)
        self.assertEqual(missing, set())

    def test_local_assets_and_shell(self):
        assets = self.markup.assets | {icon["src"] for icon in self.manifest["icons"]}
        for asset in sorted(assets | {s for s in self.shell if not s.startswith("/api/")}):
            with self.subTest(asset=asset):
                self.assertTrue((WEB / asset.lstrip("/")).exists())
        self.assertFalse(assets - self.shell)

    def test_script_bootstrap(self):
        self.assertEqual(self.markup.scripts[0], ("/theme.js", False))
        self.assertTrue(all(defer for _, defer in self.markup.scripts[1:]))
        paths = [path for path, _ in self.markup.scripts]
        self.assertEqual(paths[-1], "/app.js")
        self.assertLess(paths.index("/components/preferences.js"), paths.index("/components/tools.js"))
        self.assertLess(paths.index("/components/live.js"), paths.index("/app.js"))
        self.assertLess(paths.index("/ui.js"), paths.index("/home.js"))
        self.assertLess(paths.index("/ui.js"), paths.index("/campus.js"))

    def test_maskable_icon(self):
        self.assertTrue(any("maskable" in icon.get("purpose", "").split()
                            for icon in self.manifest["icons"]))

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional")
    def test_javascript_syntax(self):
        for path in sorted(WEB.rglob("*.js")):
            with self.subTest(path=path.relative_to(WEB)):
                result = subprocess.run(["node", "--check", str(path)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
