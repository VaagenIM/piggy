"""
Moves the finished static site from https://piggy.iktim.no/ to https://vaagenim.github.io/piggy/ (piggyvisor#158).

The new Piggy has the domain. Every address from the root gets /piggy in front, and every page says where the new site
is. It runs on the finished build, after the build is cached, so the cache keeps the original addresses.

Usage: python move-to-subpath.py <folder> [old host]
"""

import re
import sys
from pathlib import Path

BASE = "/piggy"
SITE = "vaagenim.github.io/piggy"
NEW = "https://piggy.iktim.no/"

folder = Path(sys.argv[1])
old_host = sys.argv[2] if len(sys.argv) > 2 else "piggy.iktim.no"

names = "|".join(sorted({re.escape(p.name.removesuffix(".html")) for p in folder.iterdir()}))
# An address from the root: "/" alone, or one that starts with something the site has.
ROOT = rf"/(?=(?:{names})(?:[./?#\"'`\s>)]|$)|[\"'\s>)]|$)"

tag = re.compile(r"<[a-zA-Z](?:\"[^\"]*\"|'[^']*'|[^>\"'])*>")
attribute = re.compile(rf"(\s(?:href|src|action|poster|data-[\w-]+|content)=[\"']?){ROOT}")
script_or_style = re.compile(r"(<(script|style)\b[^>]*>)(.*?)(</\2>)", re.S)
# In scripts and styles only an address that names something the site has, never a regular expression such as />/g.
in_code = re.compile(rf"([\"'`]|url\()/(?=(?:{names})[/?\"'`])")
body = re.compile(r"<body\b[^>]*>")

NOTICE = (
    '<p style="position:relative;z-index:99999;margin:0;padding:.7rem 1rem;background:#ffd76a;color:#1a1a1a;'
    'font:600 1rem/1.4 system-ui,sans-serif;text-align:center">Dette er gamle Piggy, som ikke oppdateres lenger. '
    f'<a href="{NEW}" style="color:#0b3d91;text-decoration:underline">Gå til nye Piggy</a></p>'
)


def code(text: str) -> str:
    return in_code.sub(rf"\1{BASE}/", text)


def page(html: str) -> str:
    html = html.replace(old_host, SITE)
    html = tag.sub(lambda m: attribute.sub(rf"\1{BASE}/", m[0]), html)
    html = script_or_style.sub(lambda m: m[1] + code(m[3]) + m[4], html)
    return body.sub(lambda m: m[0] + NOTICE, html, count=1)


changed = 0
for path in folder.rglob("*"):
    if not path.is_file() or ".git" in path.parts or path.suffix not in {".html", ".css", ".js", ".xml"}:
        continue
    if "vendor" in path.parts or path.name.endswith(".min.js"):
        continue
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        new = page(text)
    elif path.suffix == ".xml":
        new = text.replace(old_host, SITE)
    else:
        new = code(text)
    if new != text:
        path.write_text(new, encoding="utf-8")
        changed += 1

(folder / "CNAME").unlink(missing_ok=True)
print(f"Moved {changed} files to {BASE}/")
