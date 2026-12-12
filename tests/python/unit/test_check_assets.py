import contextlib
import io
import os
import runpy
import tempfile
import unittest

from support import REPO, link_tool, load_tool, write

ca = load_tool("check-assets.py", "check_assets_unit")

GOOD_INDEX = '<link rel="stylesheet" href="styles.css">'


class Tree(unittest.TestCase):
    """Each test gets a throwaway repo root with a valid index.html and styles.css."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = d.name
        write(os.path.join(self.root, "styles.css"), "")
        write(os.path.join(self.root, "index.html"), GOOD_INDEX)

    def put(self, rel, text=""):
        write(os.path.join(self.root, rel), text)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ca.main(self.root)
        return code, out.getvalue()


class ResolvesTests(Tree):
    def resolve(self, path, page="index.html"):
        errors = []
        ca.resolves(path, page, self.root, errors)
        return errors

    def test_empty_and_slash_are_ignored(self):
        self.assertEqual(self.resolve(""), [])
        self.assertEqual(self.resolve("/"), [])
        self.assertEqual(self.resolve("?q=1"), [])
        self.assertEqual(self.resolve("#top"), [])

    def test_root_absolute_existing_and_missing(self):
        self.put("img/a.png")
        self.assertEqual(self.resolve("/img/a.png", "sub/page.html"), [])
        self.assertEqual(self.resolve("/img/b.png", "sub/page.html"),
                         ["sub/page.html: missing local asset /img/b.png"])

    def test_relative_resolves_against_page_directory(self):
        self.put("sub/a.png")
        self.assertEqual(self.resolve("a.png", "sub/page.html"), [])
        self.assertEqual(self.resolve("../sub/a.png", "sub/page.html"), [])
        self.assertEqual(self.resolve("a.png", "page.html"), ["page.html: missing local asset a.png"])

    def test_query_and_fragment_are_stripped(self):
        self.put("a.png")
        self.assertEqual(self.resolve("a.png?v=3#x"), [])
        self.assertEqual(self.resolve("a.png#frag"), [])
        self.assertEqual(self.resolve("nope.png?v=3"), ["index.html: missing local asset nope.png"])

    def test_directory_needs_index_html(self):
        self.put("press/index.html")
        self.put("empty/keep.txt")
        self.assertEqual(self.resolve("/press/"), [])
        self.assertEqual(self.resolve("/press"), [])
        self.assertEqual(self.resolve("/empty/"), ["index.html: missing local asset /empty/"])

    def test_root_relative_dir_with_dotdot_is_normalised(self):
        self.put("a/b/c.png")
        self.assertEqual(self.resolve("b/../b/c.png", "a/page.html"), [])


class MainTests(Tree):
    def test_clean_tree_passes_and_counts(self):
        self.put("a.png")
        self.put("sub/page.html", '<img src="/a.png"><a href="../a.png">x</a>')
        code, out = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(out, "Asset check passed (2 pages, 3 references scanned).\n")

    def test_missing_asset_fails_with_listing(self):
        self.put("sub/page.html", '<img src="missing.png"><script src="/gone.js"></script>')
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [
            "Asset check failed:",
            f"  - {os.path.join('sub', 'page.html')}: missing local asset missing.png",
            f"  - {os.path.join('sub', 'page.html')}: missing local asset /gone.js",
        ])

    def test_skipped_schemes_and_external_urls(self):
        self.put("p.html", ''.join(f'<a href="{u}">x</a>' for u in (
            "#top", "mailto:a@b.c", "tel:123", "data:text/plain,hi", "javascript:void(0)",
            "http://example.com/x.png", "https://example.com/y.png")))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_production_urls_map_to_repo_files(self):
        self.put("og.png")
        self.put("p.html",
                 '<meta content="https://sanojtechnologies.com/og.png">'
                 '<meta content="https://www.sanojtechnologies.com/og.png">'
                 '<a href="https://sanojtechnologies.com">home</a>'
                 '<a href="https://sanojtechnologies.com/">home</a>'
                 '<meta content="https://sanojtechnologies.com/nope.png">'
                 '<meta content="https://other.example/nope.png">')
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(out.count("missing local asset"), 1)
        self.assertIn("p.html: missing local asset /nope.png", out)

    def test_production_url_in_text_not_only_attributes(self):
        self.put("p.html", "<p>see https://sanojtechnologies.com/ghost.png please</p>")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("missing local asset /ghost.png", out)

    def test_tailwind_cdn_is_rejected(self):
        self.put("p.html", '<script src="https://cdn.tailwindcss.com"></script>')
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("p.html references cdn.tailwindcss.com; use the prebuilt styles.css", out)

    def test_node_modules_is_not_scanned(self):
        self.put("node_modules/pkg/x.html", '<img src="missing.png">')
        self.put("a/node_modules/x.html", '<img src="missing.png">')
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("(1 pages,", out)

    def test_name_containing_node_modules_is_still_scanned(self):
        self.put("my_node_modules_notes/x.html", '<img src="missing.png">')
        code, _ = self.run_check()
        self.assertEqual(code, 1)

    def test_missing_styles_css(self):
        os.remove(os.path.join(self.root, "styles.css"))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("  - styles.css is missing", out)

    def test_index_must_link_styles(self):
        self.put("index.html", "<p>no stylesheet</p>")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn('  - index.html does not link href="styles.css"', out)

    def test_all_errors_reported_together(self):
        os.remove(os.path.join(self.root, "styles.css"))
        self.put("index.html", '<img src="nope.png">')
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(out.count("\n  - "), 3)

    def test_missing_index_html_raises(self):
        os.remove(os.path.join(self.root, "index.html"))
        with self.assertRaises(FileNotFoundError):
            self.run_check()

    def test_main_guard_exits_with_main_status(self):
        link_tool(self.root, "check-assets.py")
        path = os.path.join(self.root, "tools", "check-assets.py")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as cm:
                runpy.run_path(path, run_name="__main__")
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("Asset check passed", out.getvalue())
        os.remove(os.path.join(self.root, "styles.css"))
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                runpy.run_path(path, run_name="__main__")
        self.assertEqual(cm.exception.code, 1)

    def test_module_constants(self):
        self.assertEqual(ca.ROOT, REPO)
        self.assertIn("sanojtechnologies.com", ca.SITE_HOSTS)


class ToolInventoryTests(unittest.TestCase):
    def test_every_tool_script_has_a_suite(self):
        """Coverage only measures imported files; fail if a new tools/*.py appears untested."""
        from support import TOOLS
        self.assertEqual(sorted(f for f in os.listdir(TOOLS) if f.endswith(".py")),
                         ["build-press.py", "check-assets.py"])


if __name__ == "__main__":
    unittest.main()
