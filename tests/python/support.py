"""Shared helpers for the unit and integration suites (stdlib only)."""
import copy
import html.parser
import importlib.util
import json
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True  # never leave __pycache__ in the repo

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(REPO, "tools")


def load_tool(filename, modname):
    """Import a hyphenated tool script as a module (it has no import-time side effects)."""
    spec = importlib.util.spec_from_file_location(modname, os.path.join(TOOLS, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def link_tool(root, filename):
    """Symlink a real tool into <root>/tools/ so ROOT resolves to the temp dir while the
    code that runs (and is measured) is the real file."""
    os.makedirs(os.path.join(root, "tools"), exist_ok=True)
    os.symlink(os.path.join(TOOLS, filename), os.path.join(root, "tools", filename))


def copy_tool(root, filename):
    os.makedirs(os.path.join(root, "tools"), exist_ok=True)
    shutil.copy(os.path.join(TOOLS, filename), os.path.join(root, "tools", filename))


# ---- fixtures -------------------------------------------------------------------------

def make_shots(n=3, prefix="shot", landscape=False):
    shots = []
    for i in range(1, n + 1):
        s = {
            "file": f"{prefix}-{i:02d}.png",
            "thumb": f"{prefix}-{i:02d}-thumb.jpg",
            "tw": 337, "th": 600,
            "alt": f"{prefix} {i} alt",
        }
        if i <= 2:
            s.update({"hero": f"{prefix}-{i:02d}-hero.jpg", "hw": 675, "hh": 1200})
        shots.append(s)
    return shots


def make_app(slug="alpha", **over):
    app = {
        "slug": slug,
        "name": f"{slug.title()} App",
        "h1": f"{slug.title()} headline",
        "package": f"com.example.{slug}",
        "is_game": False,
        "category_schema": "UtilitiesApplication",
        "os": "Android 7.0+",
        "accent": "#112233",
        "accent_ink": "#445566",
        "meta_description": f"Press kit for {slug}.",
        "lead": f"Lead for {slug}.",
        "hub_line": f"Hub line for {slug}.",
        "what_it_is": ["First paragraph.", "Second paragraph."],
        "bullets": ["Bullet one.", "Bullet two."],
        "facts": [["Developer", "Example"], ["Platform", "Android"]],
        "screenshots": make_shots(3),
        "feature_graphic": {"file": "feature-graphic.png", "display": "feature-graphic.jpg", "w": 1024, "h": 500},
        "footer_note": f"Footer for {slug}.",
    }
    app.update(over)
    return app


def variant_apps():
    """Apps that together exercise every conditional in page() and hub()."""
    plain = make_app("plain")
    game = make_app(
        "game-one", is_game=True, genre="Puzzle", name='Game <One> & "Co"', youtube_id="abc123XYZ_-",
        notes=["Note <1> & more.", "Second note."], date_published="2025-01-02", file_size="12 MB",
        content_rating="Everyone", close_shot=2, play_link="https://play.google.com/store/apps/details?id=x&referrer=utm_source%3Dcustom",
    )
    land = make_app(
        "land-two", is_game=True, genre="Arcade", landscape=True, youtube_id="vid22222222",
        name="A very long application name that pushes the title over sixty characters",
        screenshots=make_shots(4, "land"),
        feature_graphic={"file": "fg.webp", "display": "fg.jpg", "w": 1200, "h": 630},
    )
    return [plain, game, land]


def write_apps(root, apps):
    write(os.path.join(root, "tools", "press-apps.json"), json.dumps(apps, ensure_ascii=False, indent=2))


# ---- html parsing ---------------------------------------------------------------------

class Tags(html.parser.HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def find(self, tag, **attrs):
        return [a for t, a in self.tags if t == tag and all(a.get(k.rstrip("_")) == v for k, v in attrs.items())]


def ld_blocks(text):
    return [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">\n(.*?)\n</script>', text, re.S)]


def tree_files(root):
    out = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d != "__pycache__"]
        for fn in fns:
            p = os.path.join(dp, fn)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = fh.read()
    return out


def deep(obj):
    return copy.deepcopy(obj)


def run_tool(root, filename, *, cwd=None):
    """Run <root>/tools/<filename> as a real CLI subprocess (cwd defaults to root)."""
    import subprocess
    return subprocess.run([sys.executable, os.path.join(root, "tools", filename)], cwd=cwd or root,
                          capture_output=True, text=True, encoding="utf-8")
