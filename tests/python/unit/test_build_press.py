import contextlib
import io
import json
import os
import runpy
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from support import (Tags, REPO, TOOLS, ld_blocks, link_tool, load_tool, make_app, make_shots,
                     tree_files, variant_apps, write_apps)

bp = load_tool("build-press.py", "build_press_unit")
SUFFIX = " for Android: press kit | Sanoj Technologies"


def render(app, apps=None):
    return bp.page(app, apps or [app])


class PlayUrlTests(unittest.TestCase):
    def test_default_url_has_utm_referrer(self):
        u = urlparse(bp.play_url({"package": "com.x.y"}))
        self.assertEqual((u.netloc, u.path), ("play.google.com", "/store/apps/details"))
        q = parse_qs(u.query)
        self.assertEqual(q["id"], ["com.x.y"])
        self.assertEqual(parse_qs(q["referrer"][0]),
                         {"utm_source": ["presskit"], "utm_medium": ["direct"], "utm_campaign": ["launch"]})

    def test_campaign_source_override(self):
        q = parse_qs(urlparse(bp.play_url({"package": "p"}, "other")).query)
        self.assertEqual(parse_qs(q["referrer"][0])["utm_source"], ["other"])

    def test_play_link_wins(self):
        self.assertEqual(bp.play_url({"package": "p", "play_link": "https://x/y"}), "https://x/y")

    def test_empty_play_link_falls_back(self):
        self.assertIn("id=p", bp.play_url({"package": "p", "play_link": ""}))

    def test_clean_play_has_no_referrer(self):
        self.assertEqual(bp.clean_play({"package": "p"}), "https://play.google.com/store/apps/details?id=p")


class PageBasicsTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app("alpha")
        self.text = render(self.app)
        self.tags = Tags(self.text)

    def test_document_shell(self):
        self.assertTrue(self.text.startswith("<!DOCTYPE html>\n<html lang=\"en\">"))
        self.assertTrue(self.text.endswith("</body>\n</html>\n"))
        self.assertIn(bp.BEACON, self.text)
        self.assertIn(bp.CF_TOKEN, self.text)

    def test_canonical_and_og(self):
        url = "https://sanojtechnologies.com/alpha/press/"
        self.assertEqual(self.tags.find("link", rel="canonical")[0]["href"], url)
        og = {a["property"]: a["content"] for a in self.tags.find("meta") if "property" in a}
        self.assertEqual(og["og:url"], url)
        self.assertEqual(og["og:image"], url + "feature-graphic.jpg")
        self.assertEqual(og["og:image:width"], "1024")
        self.assertEqual(og["og:image:height"], "500")
        self.assertEqual(og["og:title"], "Alpha App: press kit")

    def test_short_title_keeps_brand_suffix(self):
        self.assertEqual(self.text.split("<title>")[1].split("</title>")[0], "Alpha App" + SUFFIX)

    def test_title_boundary_at_60(self):
        name60 = "N" * (60 - len(SUFFIX))
        name61 = "N" * (61 - len(SUFFIX))
        t60 = render(make_app(name=name60)).split("<title>")[1].split("</title>")[0]
        t61 = render(make_app(name=name61)).split("<title>")[1].split("</title>")[0]
        self.assertEqual(len(t60), 60)
        self.assertTrue(t60.endswith("Sanoj Technologies"))
        self.assertEqual(t61, name61 + " for Android: press kit")

    def test_non_game_jsonld(self):
        ld_app, crumbs = ld_blocks(self.text)
        self.assertEqual(ld_app["@type"], "MobileApplication")
        self.assertNotIn("gamePlatform", ld_app)
        self.assertNotIn("genre", ld_app)
        for k in ("datePublished", "fileSize", "contentRating"):
            self.assertNotIn(k, ld_app)
        self.assertEqual(ld_app["@id"], "https://sanojtechnologies.com/alpha/press/#app")
        self.assertEqual(ld_app["installUrl"], "https://play.google.com/store/apps/details?id=com.example.alpha")
        self.assertEqual(ld_app["sameAs"], [ld_app["installUrl"]])
        self.assertEqual(ld_app["image"], "https://sanojtechnologies.com/alpha/press/icon-512.png")
        self.assertEqual(ld_app["screenshot"], [f"https://sanojtechnologies.com/alpha/press/shot-0{i}.png" for i in (1, 2, 3)])
        self.assertEqual(ld_app["offers"], {"@type": "Offer", "price": "0", "priceCurrency": "INR"})
        self.assertEqual(crumbs["@type"], "BreadcrumbList")
        self.assertEqual([i["position"] for i in crumbs["itemListElement"]], [1, 2, 3])
        self.assertEqual([i["item"] for i in crumbs["itemListElement"]],
                         ["https://sanojtechnologies.com/", "https://sanojtechnologies.com/press/",
                          "https://sanojtechnologies.com/alpha/press/"])

    def test_optional_sections_absent(self):
        self.assertNotIn('id="trailer"', self.text)
        self.assertNotIn('class="note"', self.text)
        self.assertEqual(self.tags.find("a", **{"data-cta": "press-alpha-trailer"}), [])
        self.assertNotIn(" land", self.text.split("<body>")[1])

    def test_play_buttons_use_utm_referrer(self):
        top = self.tags.find("a", **{"data-cta": "press-alpha-play"})[0]["href"]
        bottom = self.tags.find("a", **{"data-cta": "press-alpha-play-bottom"})[0]["href"]
        self.assertEqual(top, bottom)
        ref = parse_qs(urlparse(top).query)["referrer"][0]
        self.assertEqual(parse_qs(ref)["utm_source"], ["presskit"])
        self.assertIn("&amp;referrer=utm_source%3Dpresskit", self.text)  # ampersand escaped in raw markup

    def test_hero_images_first_two_shots_only(self):
        hero = self.tags.find("div", class_="stage-shots")[0]
        self.assertEqual(hero["class"], "stage-shots")
        imgs = [a for a in self.tags.find("img") if a.get("src", "").endswith("-hero.jpg")]
        self.assertEqual([i["src"] for i in imgs], ["shot-01-hero.jpg", "shot-02-hero.jpg"])
        self.assertEqual(imgs[0]["fetchpriority"], "high")
        self.assertNotIn("fetchpriority", imgs[1])

    def test_rail_lists_every_shot_with_thumb_and_link(self):
        figs = [a for a in self.tags.find("a") if a.get("href", "").startswith("shot-")]
        self.assertEqual([a["href"] for a in figs], ["shot-01.png", "shot-02.png", "shot-03.png"])
        thumbs = [a for a in self.tags.find("img") if a.get("src", "").endswith("-thumb.jpg")]
        self.assertEqual(len(thumbs), 4)  # three in the rail, one in the close
        self.assertEqual(self.tags.find("div", class_="rail")[0]["aria-label"], "Alpha App screenshots")

    def test_facts_table_and_paragraphs(self):
        self.assertIn('<tr><th scope="row">Developer</th><td>Example</td></tr>', self.text)
        self.assertIn("<p>First paragraph.</p>", self.text)
        self.assertIn("<li>Bullet two.</li>", self.text)

    def test_feature_graphic_and_files_list(self):
        self.assertIn('<a href="feature-graphic.png">Feature graphic, 1024x500 PNG</a>', self.text)
        img = [a for a in self.tags.find("img") if a.get("src") == "feature-graphic.jpg"][0]
        self.assertEqual(img["srcset"], "feature-graphic-512.jpg 512w, feature-graphic.jpg 1024w")
        self.assertEqual((img["width"], img["height"]), ("1024", "500"))

    def test_style_substitution(self):
        css = self.text.split("<style>\n")[1].split("</style>")[0]
        self.assertNotIn("__ACCENT__", css)
        self.assertNotIn("__ACCENT_INK__", css)
        self.assertIn("#112233", css)
        self.assertIn("#445566", css)
        self.assertNotIn("url('/fonts/", css)
        self.assertIn("url('../../fonts/", css)

    def test_close_shot_defaults_to_last(self):
        fig = self.text.split('<figure class="close-shot"')[1]
        self.assertIn('src="shot-03-thumb.jpg"', fig.split("</figure>")[0])

    def test_more_apps_excludes_self(self):
        apps = [make_app("alpha"), make_app("beta"), make_app("gamma")]
        t = Tags(render(apps[0], apps))
        more = [a["href"] for a in t.find("a") if a.get("href", "").startswith("/") and a["href"].endswith("/press/")
                and a["href"] not in ("/press/",)]
        self.assertEqual(more, ["/beta/press/", "/gamma/press/"])
        self.assertEqual([a["src"] for a in t.find("img") if a.get("src", "").startswith("../../")],
                         ["../../beta/press/icon-128.png", "../../gamma/press/icon-128.png"])


class PageVariantTests(unittest.TestCase):
    def setUp(self):
        self.plain, self.game, self.land = variant_apps()
        self.apps = variant_apps()
        self.gtext = bp.page(self.apps[1], self.apps)
        self.gtags = Tags(self.gtext)
        self.gld = ld_blocks(self.gtext)[0]

    def test_game_jsonld(self):
        self.assertEqual(self.gld["@type"], ["VideoGame", "MobileApplication"])
        self.assertEqual(self.gld["gamePlatform"], "Android")
        self.assertEqual(self.gld["genre"], "Puzzle")
        self.assertEqual(self.gld["datePublished"], "2025-01-02")
        self.assertEqual(self.gld["fileSize"], "12 MB")
        self.assertEqual(self.gld["contentRating"], "Everyone")

    def test_each_optional_field_is_independent(self):
        for key, ld_key in (("date_published", "datePublished"), ("file_size", "fileSize"), ("content_rating", "contentRating")):
            ld = ld_blocks(render(make_app(**{key: "v"})))[0]
            self.assertEqual(ld[ld_key], "v")
            self.assertEqual({k for k in ("datePublished", "fileSize", "contentRating") if k in ld}, {ld_key})

    def test_play_link_override_used_in_both_buttons_not_jsonld(self):
        link = self.game["play_link"]
        for cta in ("press-game-one-play", "press-game-one-play-bottom"):
            self.assertEqual(self.gtags.find("a", **{"data-cta": cta})[0]["href"], link)
        self.assertEqual(self.gld["installUrl"], "https://play.google.com/store/apps/details?id=com.example.game-one")
        self.assertIn("id=x&amp;referrer", self.gtext)

    def test_trailer(self):
        t = self.gtags
        self.assertEqual(t.find("a", **{"data-cta": "press-game-one-trailer"})[0]["href"], "#trailer")
        yt = t.find("a", class_="yt")[0]
        self.assertEqual(yt["href"], "https://www.youtube.com/watch?v=abc123XYZ_-")
        self.assertEqual(yt["data-yt"], "abc123XYZ_-")
        self.assertEqual(yt["data-cta"], "press-game-one-trailer-play")
        self.assertEqual(t.find("section", id="trailer")[0]["class"], "sec")
        poster = [a for a in t.find("img") if "ytimg" in a.get("src", "")][0]
        self.assertEqual(poster["src"], "https://i.ytimg.com/vi/abc123XYZ_-/maxresdefault.jpg")

    def test_empty_youtube_id_means_no_trailer(self):
        text = render(make_app(youtube_id=""))
        self.assertEqual(Tags(text).find("a", class_="yt"), [])
        self.assertNotIn('id="trailer"', text)

    def test_notes_rendered_and_escaped(self):
        self.assertIn('<p class="note">Note &lt;1&gt; &amp; more.</p>', self.gtext)
        self.assertIn('<p class="note">Second note.</p>', self.gtext)

    def test_html_escaping_of_name(self):
        self.assertIn("Game &lt;One&gt; &amp; &quot;Co&quot;", self.gtext)
        markup = self.gtext.split("</script>\n<style>")[1]  # everything after the JSON-LD blocks
        self.assertNotIn("Game <One>", markup)
        self.assertNotIn("Game <One>", self.gtext.split("<script")[0])
        # JSON-LD keeps the raw characters (it is data, not markup)
        self.assertEqual(self.gld["name"], 'Game <One> & "Co"')
        self.assertEqual(self.gtags.find("meta", property="og:title")[0]["content"], 'Game <One> & "Co": press kit')

    def test_close_shot_index_is_one_based(self):
        close = self.gtext.split('<figure class="close-shot"')[1].split("</figure>")[0]
        self.assertIn('src="shot-02-thumb.jpg"', close)
        self.assertIn("shot 2 alt", close)

    def test_landscape_classes(self):
        text = bp.page(self.apps[2], self.apps)
        t = Tags(text)
        self.assertEqual(t.find("div", **{"data-kind": "product"})[0]["class"], "stage-shots land")
        self.assertEqual(t.find("div", class_="rail land")[0]["role"], "region")
        self.assertEqual(len(t.find("figure", class_="close-shot land")), 1)

    def test_landscape_long_title_and_feature_graphic_ext(self):
        text = bp.page(self.apps[2], self.apps)
        title = text.split("<title>")[1].split("</title>")[0]
        self.assertEqual(title, f"{self.land['name']} for Android: press kit")
        self.assertIn('<a href="fg.webp">Feature graphic, 1200x630 WEBP</a>', text)
        self.assertEqual(Tags(text).find("meta", property="og:image:height")[0]["content"], "630")
        self.assertEqual(ld_blocks(text)[0]["screenshot"][-1], "https://sanojtechnologies.com/land-two/press/land-04.png")

    def test_non_landscape_has_no_land_class(self):
        self.assertEqual(self.gtags.find("div", class_="rail")[0]["tabindex"], "0")
        self.assertEqual(self.gtags.find("figure", class_="close-shot")[0]["data-kind"], "product")

    def test_single_screenshot_app(self):
        app = make_app(screenshots=make_shots(1))
        t = Tags(render(app))
        heroes = [a for a in t.find("img") if a.get("src", "").endswith("-hero.jpg")]
        self.assertEqual(len(heroes), 1)


class HubTests(unittest.TestCase):
    def setUp(self):
        self.apps = variant_apps()
        self.text = bp.hub(self.apps)
        self.tags = Tags(self.text)

    def test_itemlist_jsonld(self):
        ld = ld_blocks(self.text)[0]
        self.assertEqual(ld["@type"], "CollectionPage")
        items = ld["mainEntity"]["itemListElement"]
        self.assertEqual([i["position"] for i in items], [1, 2, 3])
        self.assertEqual([i["url"] for i in items], [f"https://sanojtechnologies.com/{s}/press/" for s in ("plain", "game-one", "land-two")])
        self.assertEqual(items[1]["name"], 'Game <One> & "Co"')

    def test_rows_link_to_kit_and_play(self):
        kits = [a["href"] for a in self.tags.find("a") if a.get("href", "").endswith("/press/") and a["href"] != "/press/"]
        self.assertEqual(kits, ["/plain/press/", "/game-one/press/", "/land-two/press/"])
        play = {a["data-cta"]: a["href"] for a in self.tags.find("a") if "data-cta" in a}
        self.assertEqual(set(play), {"presshub-plain-play", "presshub-game-one-play", "presshub-land-two-play"})
        self.assertEqual(play["presshub-game-one-play"], self.apps[1]["play_link"])  # play_link honoured
        ref = parse_qs(urlparse(play["presshub-plain-play"]).query)["referrer"][0]
        self.assertEqual(parse_qs(ref)["utm_campaign"], ["launch"])

    def test_icons_and_escaping(self):
        icons = [a for a in self.tags.find("img") if a["src"].endswith("icon-128.png")]
        self.assertEqual([i["src"] for i in icons], [f"../{s}/press/icon-128.png" for s in ("plain", "game-one", "land-two")])
        self.assertEqual(icons[1]["alt"], 'Game <One> & "Co" icon')
        self.assertIn("<h2>Game &lt;One&gt; &amp; &quot;Co&quot;</h2>", self.text)

    def test_css_variant_and_fonts(self):
        css = self.text.split("<style>\n")[1].split("</style>")[0]
        self.assertIn("#7eb892", css)
        self.assertNotIn("__ACCENT", css)
        self.assertIn("hero: Index", css)
        self.assertNotIn("hero: Stage", css)
        self.assertIn("shape: Index-First (the press hub)", css)
        self.assertIn("url('../fonts/", css)
        self.assertNotIn("url('../../fonts/", css)
        self.assertIn("Hallmark · dismissed 77", css)
        self.assertTrue(css.endswith("}\n"))
        self.assertIn(".hub-hero{", css)

    def test_chrome(self):
        self.assertIn("<title>Press kits: Android apps and games | Sanoj Technologies</title>", self.text)
        self.assertEqual(self.tags.find("link", rel="canonical")[0]["href"], "https://sanojtechnologies.com/press/")
        self.assertIn("mailto:contact@sanojtechnologies.com", self.text)
        self.assertTrue(self.text.endswith("</body>\n</html>\n"))
        self.assertIn(bp.BEACON, self.text)


class MainTests(unittest.TestCase):
    def run_main(self, apps):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        write_apps(d.name, apps)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bp.main(d.name)
        return d.name, out.getvalue()

    def test_writes_every_kit_and_hub(self):
        apps = variant_apps()
        root, out = self.run_main(apps)
        self.assertEqual(out, "wrote 3 kits + hub\n")
        files = tree_files(root)
        self.assertEqual(set(files), {"tools/press-apps.json", "press/index.html",
                                      "plain/press/index.html", "game-one/press/index.html", "land-two/press/index.html"})
        for a in apps:
            self.assertEqual(files[f"{a['slug']}/press/index.html"].decode("utf-8"), bp.page(a, apps))
        self.assertEqual(files["press/index.html"].decode("utf-8"), bp.hub(apps))

    def test_non_ascii_written_as_utf8(self):
        root, _ = self.run_main([make_app(footer_note="Curly ’ quote")])
        with open(os.path.join(root, "alpha", "press", "index.html"), "rb") as fh:
            self.assertIn("’".encode("utf-8"), fh.read())

    def test_overwrites_existing_output(self):
        apps = [make_app()]
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        write_apps(d.name, apps)
        os.makedirs(os.path.join(d.name, "alpha", "press"))
        with open(os.path.join(d.name, "alpha", "press", "index.html"), "w") as fh:
            fh.write("stale")
        with contextlib.redirect_stdout(io.StringIO()):
            bp.main(d.name)
        with open(os.path.join(d.name, "alpha", "press", "index.html"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), bp.page(apps[0], apps))

    def test_main_guard_runs_main_for_script_root(self):
        with tempfile.TemporaryDirectory() as d:
            write_apps(d, [make_app()])
            link_tool(d, "build-press.py")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                runpy.run_path(os.path.join(d, "tools", "build-press.py"), run_name="__main__")
            self.assertEqual(out.getvalue(), "wrote 1 kits + hub\n")
            self.assertTrue(os.path.exists(os.path.join(d, "alpha", "press", "index.html")))

    def test_screenshot_label_names_the_real_file_type(self):
        for ext, label in (("png", "PNG"), ("jpg", "JPG")):
            app = make_app()
            for shot in app["screenshots"]:
                shot["file"] = shot["file"].rsplit(".", 1)[0] + "." + ext
            self.assertIn(f"Select a screenshot for the full-size {label}.</p>", bp.page(app, [app]))

    def test_module_constants(self):
        self.assertEqual(bp.ROOT, REPO)
        self.assertEqual(bp.ROOT, os.path.dirname(TOOLS))
        with open(os.path.join(TOOLS, "press-apps.json"), encoding="utf-8") as fh:
            self.assertIsInstance(json.load(fh), list)


if __name__ == "__main__":
    unittest.main()
