#!/usr/bin/env python3
"""Fail the build if an HTML page references a local asset that does not exist.

Covers relative paths (favicon.svg), root-absolute paths (/og-image.png) and
absolute URLs on the production domain, all of which map to files in the repo.
Scans every .html file in the repository, including subfolders such as the
press kits, but not node_modules.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_HOSTS = {"sanojtechnologies.com", "www.sanojtechnologies.com"}
SKIP_SCHEMES = ("#", "mailto:", "tel:", "data:", "javascript:")

attr_re = re.compile(r'(?:href|src)="([^"]+)"')
url_re = re.compile(r'https?://([^/"\s]+)(/[^"\s]*)?')


def resolves(path, page, root, errors):
    """Map a URL path to a repo file and report it if missing."""
    path = path.split("?")[0].split("#")[0]
    if not path or path == "/":
        return
    if path.startswith("/"):
        target = os.path.join(root, path.lstrip("/"))
    else:
        target = os.path.normpath(os.path.join(root, os.path.dirname(page), path))
    if os.path.isdir(target):
        target = os.path.join(target, "index.html")
    if not os.path.exists(target):
        errors.append(f"{page}: missing local asset {path}")


def main(root=ROOT):
    pages = sorted(
        p for p in glob.glob(os.path.join(root, "**", "*.html"), recursive=True)
        if "node_modules" not in p.split(os.sep)
    )
    errors = []
    scanned = 0
    for page_path in pages:
        page = os.path.relpath(page_path, root)
        with open(page_path, encoding="utf-8") as fh:
            html = fh.read()
        scanned += len(attr_re.findall(html))

        for ref in attr_re.findall(html):
            if ref.startswith(SKIP_SCHEMES) or ref.startswith("http://") or ref.startswith("https://"):
                continue
            resolves(ref, page, root, errors)

        for host, path in url_re.findall(html):
            if host in SITE_HOSTS:
                resolves(path or "/", page, root, errors)

        # The Tailwind CDN compiler must not come back: the stylesheet is prebuilt.
        if "cdn.tailwindcss.com" in html:
            errors.append(f"{page} references cdn.tailwindcss.com; use the prebuilt styles.css")

    if not os.path.exists(os.path.join(root, "styles.css")):
        errors.append("styles.css is missing")

    with open(os.path.join(root, "index.html"), encoding="utf-8") as fh:
        if 'href="styles.css"' not in fh.read():
            errors.append('index.html does not link href="styles.css"')

    if errors:
        print("Asset check failed:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(f"Asset check passed ({len(pages)} pages, {scanned} references scanned).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
