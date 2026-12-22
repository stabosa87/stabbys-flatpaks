#!/usr/bin/env python3
import datetime
import html
from pathlib import Path
from string import Template

repo = Path("repo")
apps = set()
for ref_file in sorted((repo / "refs").rglob("*")):
    parts = ref_file.relative_to(repo / "refs").parts
    if ref_file.is_file() and "app" in parts:
        index = parts.index("app")
        if len(parts) == index + 4:
            apps.add(parts[index + 1])

updated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
items = "".join(f"<li><code>{html.escape(app_id)}</code></li>" for app_id in sorted(apps))
if not items:
    items = "<li>No apps yet</li>"

template = Template(Path(__file__).with_name("template.html").read_text(encoding="utf-8"))
page = template.substitute(items=items, updated=html.escape(updated))
(repo / "index.html").write_text(page, encoding="utf-8")
print(f"wrote {repo / 'index.html'} with {len(apps)} app(s)")
