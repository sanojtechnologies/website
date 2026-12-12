import os
import tempfile
import unittest

from support import REPO, copy_tool, run_tool, write


def build_tree(test):
    d = tempfile.TemporaryDirectory()
    test.addCleanup(d.cleanup)
    copy_tool(d.name, "check-assets.py")
    write(os.path.join(d.name, "styles.css"), "")
    write(os.path.join(d.name, "index.html"), '<link rel="stylesheet" href="styles.css">')
    return d.name


class CliTests(unittest.TestCase):
    def test_passes_on_consistent_tree(self):
        root = build_tree(self)
        write(os.path.join(root, "logo.svg"), "")
        write(os.path.join(root, "press", "index.html"), '<img src="/logo.svg"><a href="../index.html">h</a>')
        r = run_tool(root, "check-assets.py")
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(r.stdout, "Asset check passed (2 pages, 3 references scanned).\n")

    def test_every_kind_of_reference_in_one_tree(self):
        root = build_tree(self)
        for f in ("a.png", "b/c.png", "d/index.html"):
            write(os.path.join(root, f), "")
        write(os.path.join(root, "p", "page.html"), "".join([
            '<img src="/a.png?v=1#x">', '<img src="../b/c.png">', '<a href="/d/">d</a>',
            '<a href="#top">t</a>', '<a href="mailto:a@b.c">m</a>', '<a href="https://example.com/z.png">e</a>',
            '<a href="http://example.com/z.png">e</a>', '<a href="?only=query">q</a>',
            '<meta content="https://sanojtechnologies.com/a.png">',
            '<meta content="https://www.sanojtechnologies.com">',
            '<meta content="https://elsewhere.example/missing.png">']))
        write(os.path.join(root, "node_modules", "x", "bad.html"), '<img src="/nope.png">')
        r = run_tool(root, "check-assets.py")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("(3 pages, 9 references scanned)", r.stdout)

    def test_failures_exit_one_and_list_every_problem(self):
        root = build_tree(self)
        os.remove(os.path.join(root, "styles.css"))
        write(os.path.join(root, "index.html"), "<p>no link</p>")
        write(os.path.join(root, "sub", "bad.html"),
              '<img src="gone.png"><a href="/missing/">x</a><meta content="https://sanojtechnologies.com/ghost.js">'
              '<script src="https://cdn.tailwindcss.com"></script>')
        r = run_tool(root, "check-assets.py")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr, "")
        sub = os.path.join("sub", "bad.html")
        self.assertEqual(r.stdout.splitlines(), [
            "Asset check failed:",
            f"  - {sub}: missing local asset gone.png",
            f"  - {sub}: missing local asset /missing/",
            f"  - {sub}: missing local asset /ghost.js",
            f"  - {sub} references cdn.tailwindcss.com; use the prebuilt styles.css",
            "  - styles.css is missing",
            '  - index.html does not link href="styles.css"',
        ])

    def test_missing_index_html_is_a_crash_not_a_pass(self):
        root = build_tree(self)
        os.remove(os.path.join(root, "index.html"))
        r = run_tool(root, "check-assets.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FileNotFoundError", r.stderr)


class ImportTests(unittest.TestCase):
    def test_importing_the_tool_has_no_side_effects(self):
        import subprocess
        import sys
        root = build_tree(self)
        code = ("import importlib.util as u; "
                "s = u.spec_from_file_location('check_assets', 'tools/check-assets.py'); "
                "m = u.module_from_spec(s); s.loader.exec_module(m); print(callable(m.main))")
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=root, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "True\n", ""))


class RealRepoTests(unittest.TestCase):
    def test_real_repo_passes(self):
        script = os.path.join(REPO, "tools", "check-assets.py")
        import subprocess
        import sys
        r = subprocess.run([sys.executable, script], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        pages = [os.path.join(dp, f) for dp, dns, fns in os.walk(REPO) for f in fns
                 if f.endswith(".html") and "node_modules" not in dp.split(os.sep)
                 and not any(part.startswith(".") for part in os.path.relpath(dp, REPO).split(os.sep) if part != os.curdir)]
        # (the tool's glob does not descend into hidden directories such as .hallmark)
        self.assertTrue(r.stdout.startswith(f"Asset check passed ({len(pages)} pages,"), r.stdout)


if __name__ == "__main__":
    unittest.main()
