import json
import os
import re
import unittest
import xml.etree.ElementTree as ET

from support import REPO

SITE = "https://sanojtechnologies.com"


def apps():
    with open(os.path.join(REPO, "tools", "press-apps.json"), encoding="utf-8") as fh:
        return json.load(fh)


class PressAssetTests(unittest.TestCase):
    def test_every_named_file_exists(self):
        missing = []
        for a in apps():
            d = os.path.join(REPO, a["slug"], "press")
            names = {"icon-128.png", "icon-192.png", "icon-512.png", "feature-graphic-512.jpg",
                     a["feature_graphic"]["file"], a["feature_graphic"]["display"]}
            for s in a["screenshots"]:
                names.update(s[k] for k in ("file", "thumb", "hero") if k in s)
            missing += [f"{a['slug']}/press/{n}" for n in sorted(names) if not os.path.isfile(os.path.join(d, n))]
        self.assertEqual(missing, [])

    def test_first_two_shots_have_heroes_and_dimensions(self):
        for a in apps():
            for i, s in enumerate(a["screenshots"]):
                self.assertEqual("hero" in s, i < 2, f"{a['slug']} shot {i + 1}")
                for k in (("tw", "th") + (("hw", "hh") if "hero" in s else ())):
                    self.assertIsInstance(s[k], int, f"{a['slug']} shot {i + 1} {k}")

    def test_published_screenshot_label_matches_the_files(self):
        for a in apps():
            with open(os.path.join(REPO, a["slug"], "press", "index.html"), encoding="utf-8") as fh:
                label = re.search(r"for the full-size (\w+)\.", fh.read()).group(1)
            self.assertEqual({s["file"].rsplit(".", 1)[1].upper() for s in a["screenshots"]}, {label}, a["slug"])

    def test_slugs_unique_and_close_shot_in_range(self):
        data = apps()
        slugs = [a["slug"] for a in data]
        self.assertEqual(len(slugs), len(set(slugs)))
        for a in data:
            self.assertTrue(1 <= a.get("close_shot", len(a["screenshots"])) <= len(a["screenshots"]), a["slug"])


class SitemapTests(unittest.TestCase):
    def indexable_urls(self):
        urls = set()
        for dp, dns, fns in os.walk(REPO):
            dns[:] = [d for d in dns if d != "node_modules" and not d.startswith(".")]
            for f in fns:
                if not f.endswith(".html"):
                    continue
                with open(os.path.join(dp, f), encoding="utf-8") as fh:
                    text = fh.read()
                if re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', text):
                    continue
                rel = os.path.relpath(os.path.join(dp, f), REPO).replace(os.sep, "/")
                if rel.endswith("index.html"):
                    rel = rel[: -len("index.html")]
                urls.add(f"{SITE}/{rel}")
        return urls

    def test_sitemap_lists_exactly_the_indexable_pages(self):
        tree = ET.parse(os.path.join(REPO, "sitemap.xml"))
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [e.text.strip() for e in tree.getroot().findall("s:url/s:loc", ns)]
        self.assertEqual(len(locs), len(set(locs)), "duplicate sitemap entries")
        self.assertEqual(set(locs), self.indexable_urls())

    def test_noindex_pages_are_not_in_sitemap(self):
        with open(os.path.join(REPO, "sitemap.xml"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("/card/", text)
        self.assertNotIn("404", text)

    def test_robots_points_at_sitemap(self):
        with open(os.path.join(REPO, "robots.txt"), encoding="utf-8") as fh:
            self.assertIn(f"Sitemap: {SITE}/sitemap.xml", fh.read())


if __name__ == "__main__":
    unittest.main()
