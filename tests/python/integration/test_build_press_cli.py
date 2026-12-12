import os
import shutil
import tempfile
import unittest

from support import (REPO, Tags, copy_tool, ld_blocks, make_app, run_tool, tree_files, variant_apps,
                     write, write_apps)


def build_tree(test, apps=None, real_json=False):
    d = tempfile.TemporaryDirectory()
    test.addCleanup(d.cleanup)
    copy_tool(d.name, "build-press.py")
    if real_json:
        shutil.copy(os.path.join(REPO, "tools", "press-apps.json"), os.path.join(d.name, "tools", "press-apps.json"))
    elif apps is not None:
        write_apps(d.name, apps)
    return d.name


class FixtureRunTests(unittest.TestCase):
    def test_cli_writes_all_kits_and_hub(self):
        root = build_tree(self, variant_apps())
        r = run_tool(root, "build-press.py")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "wrote 3 kits + hub\n", ""))
        files = tree_files(root)
        self.assertEqual(sorted(files), sorted([
            "tools/build-press.py", "tools/press-apps.json", "press/index.html",
            "plain/press/index.html", "game-one/press/index.html", "land-two/press/index.html"]))

    def test_generated_pages_carry_the_right_structured_data(self):
        root = build_tree(self, variant_apps())
        run_tool(root, "build-press.py")
        with open(os.path.join(root, "game-one", "press", "index.html"), encoding="utf-8") as fh:
            game = fh.read()
        with open(os.path.join(root, "plain", "press", "index.html"), encoding="utf-8") as fh:
            plain = fh.read()
        with open(os.path.join(root, "press", "index.html"), encoding="utf-8") as fh:
            hub = fh.read()
        self.assertEqual(ld_blocks(game)[0]["@type"], ["VideoGame", "MobileApplication"])
        self.assertEqual(ld_blocks(plain)[0]["@type"], "MobileApplication")
        self.assertEqual(len(ld_blocks(hub)[0]["mainEntity"]["itemListElement"]), 3)
        # the hub links to each kit and the kits link back to the hub
        hrefs = {a["href"] for a in Tags(hub).find("a")}
        self.assertTrue({"/plain/press/", "/game-one/press/", "/land-two/press/"} <= hrefs)
        self.assertIn("/press/", {a["href"] for a in Tags(plain).find("a")})

    def test_second_run_is_byte_identical(self):
        root = build_tree(self, variant_apps())
        run_tool(root, "build-press.py")
        first = tree_files(root)
        run_tool(root, "build-press.py")
        self.assertEqual(tree_files(root), first)

    def test_run_from_another_cwd(self):
        root = build_tree(self, [make_app()])
        with tempfile.TemporaryDirectory() as elsewhere:
            r = run_tool(root, "build-press.py", cwd=elsewhere)
            self.assertEqual(os.listdir(elsewhere), [])
        self.assertEqual(r.returncode, 0)
        self.assertTrue(os.path.exists(os.path.join(root, "alpha", "press", "index.html")))


class ImportTests(unittest.TestCase):
    def test_importing_the_tool_writes_nothing(self):
        import subprocess
        import sys
        root = build_tree(self, [make_app()])
        code = ("import importlib.util as u; "
                "s = u.spec_from_file_location('build_press', 'tools/build-press.py'); "
                "m = u.module_from_spec(s); s.loader.exec_module(m); print(callable(m.main))")
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=root, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "True\n", ""))
        self.assertEqual(sorted(tree_files(root)), ["tools/build-press.py", "tools/press-apps.json"])


class FailureTests(unittest.TestCase):
    def test_missing_data_file(self):
        root = build_tree(self)
        r = run_tool(root, "build-press.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FileNotFoundError", r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertEqual(sorted(tree_files(root)), ["tools/build-press.py"])

    def test_invalid_json(self):
        root = build_tree(self)
        write(os.path.join(root, "tools", "press-apps.json"), "{not json")
        r = run_tool(root, "build-press.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("JSONDecodeError", r.stderr)

    def test_app_missing_required_key(self):
        bad = make_app()
        del bad["package"]
        root = build_tree(self, [bad])
        r = run_tool(root, "build-press.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("KeyError: 'package'", r.stderr)
        self.assertNotIn("wrote", r.stdout)


class RealDataTests(unittest.TestCase):
    """The committed kits must be exactly what the generator produces from press-apps.json."""

    def test_regenerated_kits_equal_committed_files(self):
        root = build_tree(self, real_json=True)
        r = run_tool(root, "build-press.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "wrote 6 kits + hub\n")
        generated = {k: v for k, v in tree_files(root).items() if k.endswith(".html")}
        self.assertEqual(len(generated), 7)
        for rel, data in generated.items():
            with open(os.path.join(REPO, rel), "rb") as fh:
                self.assertEqual(fh.read(), data, f"{rel} is stale: run python3 tools/build-press.py")


if __name__ == "__main__":
    unittest.main()
